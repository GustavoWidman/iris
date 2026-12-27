#!/usr/bin/env python3
"""Find out how far a bridge can still be reached from this computer.

Apple Home shows one word, "Unavailable", for very different faults. This asks
the bridge the same questions a phone does, one layer at a time, and names the
first layer that stays silent. It only sends pings, DNS questions and two kinds
of unauthenticated Matter message. It cannot change the light, the pairing or
the firmware, and it prints no address, name or identifier.

Run it once with --remember while everything works: a bridge that has gone
quiet can't be looked up, so its addresses have to be known beforehand.
"""

import argparse
import datetime
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import time

MDNS_PORT = 5353
MDNS_V4 = "224.0.0.251"
MDNS_V6 = "ff02::fb"
SERVICE = "_matter._tcp.local"
MEMORY = pathlib.Path(__file__).resolve().parent.parent / ".private" / "reach.json"

A, PTR, AAAA, SRV = 1, 12, 28, 33

SECURE_CHANNEL = 0x0000
OPCODE_ACK = 0x10
OPCODE_SIGMA1 = 0x30
OPCODE_STATUS = 0x40
OPCODE_UNUSED = 0xF0  # No Matter stack handles it, so only the acknowledgement comes back.
FLAG_INITIATOR, FLAG_ACK, FLAG_RELIABLE = 0x01, 0x02, 0x04
STATUS_BUSY = 4


# --- dns ---------------------------------------------------------------------


def encode_question(name: str, kind: int) -> bytes:
    labels = b"".join(bytes([len(part)]) + part.encode() for part in name.split("."))
    return struct.pack("!6H", 0, 0, 1, 0, 0, 0) + labels + b"\0" + struct.pack("!2H", kind, 1)


def read_name(packet: bytes, offset: int):
    """Return a possibly compressed name and the offset just after it."""
    labels, end, jumps = [], None, 0
    while True:
        length = packet[offset]
        if length & 0xC0 == 0xC0:
            end = end if end is not None else offset + 2
            offset = (length & 0x3F) << 8 | packet[offset + 1]
            jumps += 1
            if jumps > 32:
                raise ValueError("compression loop")
        elif length == 0:
            return ".".join(labels), end if end is not None else offset + 1
        else:
            labels.append(packet[offset + 1 : offset + 1 + length].decode("utf-8", "replace"))
            offset += 1 + length


def parse_records(packet: bytes):
    """Return (name, type, value) for every record this tool understands."""
    _, flags, questions, answers, authority, additional = struct.unpack_from("!6H", packet)
    if not flags & 0x8000:
        return []
    offset, records = 12, []
    for _ in range(questions):
        _, offset = read_name(packet, offset)
        offset += 4
    for _ in range(answers + authority + additional):
        name, offset = read_name(packet, offset)
        kind, _, _, size = struct.unpack_from("!2HIH", packet, offset)
        offset += 10
        data = packet[offset : offset + size]
        if kind == PTR:
            records.append((name, kind, read_name(packet, offset)[0]))
        elif kind == SRV:
            port = struct.unpack_from("!H", data, 4)[0]
            records.append((name, kind, (read_name(packet, offset + 6)[0], port)))
        elif kind == A and size == 4:
            records.append((name, kind, socket.inet_ntop(socket.AF_INET, data)))
        elif kind == AAAA and size == 16:
            records.append((name, kind, socket.inet_ntop(socket.AF_INET6, data)))
        offset += size
    return records


def ask(family: int, destinations, wanted=None, tries: int = 3, wait: float = 1.2):
    """Send the service question and collect answers as {host: bridge}."""
    question = encode_question(SERVICE, PTR)
    found = {}
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.bind(("::" if family == socket.AF_INET6 else "", 0))
        for _ in range(tries):
            for destination in destinations:
                try:
                    sock.sendto(question, destination)
                except OSError:
                    continue
            deadline = time.monotonic() + wait
            while (left := deadline - time.monotonic()) > 0:
                sock.settimeout(left)
                try:
                    packet, sender = sock.recvfrom(9000)
                    merge(found, parse_records(packet), sender)
                except TimeoutError:
                    break
                except (ValueError, IndexError, struct.error):
                    continue
            if wanted in found if wanted else found:
                break
    return found


def merge(found: dict, records, sender) -> None:
    for name, kind, value in records:
        if kind == SRV and name.endswith(SERVICE):
            host, port = value
            bridge = found.setdefault(host, {"port": port, "names": [], "addresses": []})
            if name not in bridge["names"]:
                bridge["names"].append(name)
    for name, kind, value in records:
        if kind in (A, AAAA) and name in found:
            if value.lower().startswith("fe80"):
                scope = sender[3] if len(sender) == 4 else 0
                if not scope:
                    continue
                value = f"{value}%{socket.if_indextoname(scope)}"
            if value not in found[name]["addresses"]:
                found[name]["addresses"].append(value)


def everywhere_v6():
    return [(MDNS_V6, MDNS_PORT, 0, index) for index, _ in socket.if_nameindex()]


def browse(wanted=None):
    """Return what multicast alone finds, separately for IPv4 and IPv6."""
    return (
        ask(socket.AF_INET, [(MDNS_V4, MDNS_PORT)], wanted),
        ask(socket.AF_INET6, everywhere_v6(), wanted),
    )


# --- matter ------------------------------------------------------------------


def encode_message(counter, node, exchange, flags, opcode, body=b"", acknowledged=None):
    header = struct.pack("<BHBIQ", 0x04, 0, 0, counter, node)
    header += struct.pack("<BBHH", flags, opcode, exchange, SECURE_CHANNEL)
    if acknowledged is not None:
        header += struct.pack("<I", acknowledged)
    return header + body


def parse_message(packet: bytes):
    flags, session, security, counter = struct.unpack_from("<BHBI", packet)
    if session or security & 0x03:
        raise ValueError("not an unauthenticated message")
    offset = 8 + (8 if flags & 0x04 else 0) + {0: 0, 1: 8, 2: 2}[flags & 0x03]
    kind, opcode, exchange, protocol = struct.unpack_from("<BBHH", packet, offset)
    offset += 6
    acknowledged = None
    if kind & FLAG_ACK:
        acknowledged = struct.unpack_from("<I", packet, offset)[0]
        offset += 4
    return {
        "counter": counter,
        "reliable": bool(kind & FLAG_RELIABLE),
        "opcode": opcode,
        "exchange": exchange,
        "protocol": protocol,
        "acknowledged": acknowledged,
        "body": packet[offset:],
    }


def sigma1() -> bytes:
    """A well-formed request for a fabric that doesn't exist.

    The bridge looks the fabric up, finds nothing and says so. That is the
    answer every device gives a stranger, and it comes before any key exchange.
    """
    return b"".join(
        (
            b"\x15",
            b"\x30\x01\x20" + secrets.token_bytes(32),
            b"\x25\x02" + struct.pack("<H", 1 + secrets.randbelow(0xFFFE)),
            b"\x30\x03\x20" + secrets.token_bytes(32),
            b"\x30\x04\x41\x04" + secrets.token_bytes(64),
            b"\x18",
        )
    )


def resolve(address: str, port: int):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    return family, socket.getaddrinfo(address, port, family, socket.SOCK_DGRAM)[0][4]


def exchange(address: str, port: int, opcode: int, body: bytes = b"", tries=4, wait=1.0):
    """Send one Matter message and return "ack", "status N", or None."""
    family, destination = resolve(address, port)
    node, number, counter = secrets.randbits(63) | 1, secrets.randbits(16), secrets.randbits(28)
    message = encode_message(counter, node, number, FLAG_INITIATOR | FLAG_RELIABLE, opcode, body)
    acknowledged = False
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        for _ in range(tries):
            try:
                sock.sendto(message, destination)
            except OSError:
                return None
            deadline = time.monotonic() + wait
            while (left := deadline - time.monotonic()) > 0:
                sock.settimeout(left)
                try:
                    reply = parse_message(sock.recvfrom(2048)[0])
                except TimeoutError:
                    break
                except (KeyError, ValueError, struct.error):
                    continue
                except OSError:  # The host answered that nothing listens on the port.
                    break
                if reply["exchange"] != number or reply["protocol"] != SECURE_CHANNEL:
                    continue
                if reply["reliable"]:
                    # Otherwise the bridge repeats itself and holds the slot meanwhile.
                    counter += 1
                    sock.sendto(
                        encode_message(
                            counter,
                            node,
                            number,
                            FLAG_INITIATOR | FLAG_ACK,
                            OPCODE_ACK,
                            acknowledged=reply["counter"],
                        ),
                        destination,
                    )
                if reply["opcode"] == OPCODE_STATUS and len(reply["body"]) >= 8:
                    return f"status {struct.unpack_from('<HIH', reply['body'])[2]}"
                acknowledged = True
                if opcode != OPCODE_SIGMA1:
                    return "ack"
    return "ack" if acknowledged else None


# --- the check ---------------------------------------------------------------


def ping(address: str, count: int = 5):
    """Return (received, sent, average milliseconds)."""
    command = "ping6" if ":" in address and shutil.which("ping6") else "ping"
    try:
        result = subprocess.run(
            [command, "-c", str(count), "-i", "0.5", address],
            capture_output=True,
            text=True,
            timeout=count + 12,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0, count, None
    received = re.search(r"(\d+) (?:packets )?received", result.stdout)
    average = re.search(r"= [\d.]+/([\d.]+)/", result.stdout)
    return (
        int(received.group(1)) if received else 0,
        count,
        float(average.group(1)) if average else None,
    )


def label(address: str) -> str:
    if ":" not in address:
        return "ipv4"
    if address.lower().startswith("fe80"):
        return "ipv6 link-local"
    return "ipv6 local" if address.lower()[:2] in ("fc", "fd") else "ipv6 global"


def verdict(seen: dict) -> str:
    """Name the first layer that stays silent."""
    if not seen["ping"] and not seen["ack"] and not seen["direct"] and not seen["multicast"]:
        return "off the network: nothing answers, so the wi-fi link or the whole board is down"
    if not seen["ack"] and not seen["direct"] and not seen["multicast"]:
        return (
            "on the network, but matter is silent: the matter task is stuck or its sockets are gone"
        )
    if not seen["ack"]:
        return (
            "announced, but no new conversation gets an answer: "
            "every slot for an unauthenticated session is taken"
        )
    if seen["sigma"] == f"status {STATUS_BUSY}":
        return "matter answers, but reports that a handshake is still in progress: run this again in a minute"
    if not seen["sigma"] or not seen["sigma"].startswith("status"):
        return "matter answers simple messages, but not a request to open a session"
    if not seen["multicast"]:
        return "matter works, but the bridge can't be found: multicast questions get no answer"
    return "every layer answers from here"


def check(bridge: dict, out=print) -> dict:
    host, port = bridge["host"], bridge["port"]
    by_v4, by_v6 = browse(host)
    multicast = {"ipv4": host in by_v4, "ipv6": host in by_v6}
    addresses = list(bridge["addresses"])
    for found in (by_v4, by_v6):
        for address in found.get(host, {}).get("addresses", []):
            if address not in addresses:
                addresses.append(address)
    report = {"multicast": multicast, "addresses": []}
    out(f"found by multicast   ipv4 {yes(multicast['ipv4'])}   ipv6 {yes(multicast['ipv6'])}")
    sigma = None
    for address in addresses:
        received, sent, average = ping(address)
        family, destination = resolve(address, MDNS_PORT)
        direct = host in ask(family, [destination], host)
        ack = exchange(address, port, OPCODE_UNUSED)
        if ack and not (sigma and sigma.startswith("status")):
            sigma = exchange(address, port, OPCODE_SIGMA1, sigma1())
        timing = f" {average:.0f} ms" if average is not None else ""
        out(
            f"{label(address):<20} ping {received}/{sent}{timing}   "
            f"dns {yes(direct)}   matter {yes(ack)}"
        )
        report["addresses"].append(
            {"kind": label(address), "ping": received, "ms": average, "dns": direct, "matter": ack}
        )
    if sigma:
        known = {"status 1": "refused, as it should be", f"status {STATUS_BUSY}": "busy"}
        out(f"request for a session: {known.get(sigma, sigma)}")
    report["sigma"] = sigma
    report["verdict"] = verdict(
        {
            "ping": any(a["ping"] for a in report["addresses"]),
            "direct": any(a["dns"] for a in report["addresses"]),
            "ack": any(a["matter"] for a in report["addresses"]),
            "multicast": any(multicast.values()),
            "sigma": sigma,
        }
    )
    out(f"\n{report['verdict']}")
    return report


def yes(value) -> str:
    return "yes" if value else "NO"


def remember(path: pathlib.Path) -> dict:
    merged = {}
    for found in browse():
        for host, bridge in found.items():
            known = merged.setdefault(host, {"port": bridge["port"], "names": [], "addresses": []})
            for key in ("names", "addresses"):
                known[key] += [value for value in bridge[key] if value not in known[key]]
    if not merged:
        raise SystemExit("no matter device answered. is this computer on the bridge's network?")
    if len(merged) > 1:
        raise SystemExit(
            f"{len(merged)} matter devices answered and this can't tell which one is iris. "
            "unplug the others for a moment, or write the file by hand."
        )
    ((host, bridge),) = merged.items()
    bridge = {"host": host, **bridge}
    write_private(path, bridge)
    return bridge


def write_private(path: pathlib.Path, value) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as file:
        os.fchmod(file.fileno(), 0o600)
        json.dump(value, file, indent=2)
        file.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find out how far a bridge can still be reached from this computer."
    )
    parser.add_argument(
        "--remember", action="store_true", help="look the bridge up and store its addresses first"
    )
    parser.add_argument("--memory", type=pathlib.Path, default=MEMORY, help="default: %(default)s")
    parser.add_argument("--save", type=pathlib.Path, help="also write the result to this file")
    arguments = parser.parse_args()

    if arguments.remember:
        bridge = remember(arguments.memory)
        print(f"remembered one bridge with {len(bridge['addresses'])} addresses\n")
    else:
        try:
            bridge = json.loads(arguments.memory.read_text())
        except FileNotFoundError:
            raise SystemExit("run this once with --remember while the bridge works") from None

    report = check(bridge)
    if arguments.save:
        report["time"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        write_private(arguments.save, report)
    return 0 if report["verdict"].startswith("every layer") else 1


if __name__ == "__main__":
    sys.exit(main())
