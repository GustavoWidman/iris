#!/usr/bin/env python3
"""The reachability check against a pretend bridge on loopback."""

import pathlib
import socket
import struct
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import reach


def dns_name(name):
    return b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0"


def record(name, kind, data):
    return dns_name(name) + struct.pack("!2HIH", kind, 0x8001, 120, len(data)) + data


class PretendBridge(threading.Thread):
    """Answers as the firmware does, or stays as silent as a stuck one."""

    def __init__(self, sessions=True, status=1):
        super().__init__(daemon=True)
        self.sessions, self.status = sessions, status
        self.acknowledgements = []
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.port = self.socket.getsockname()[1]
        self.start()

    def run(self):
        while True:
            try:
                packet, sender = self.socket.recvfrom(2048)
            except OSError:
                return
            node = struct.unpack_from("<Q", packet, 8)[0]
            message = reach.parse_message(packet)
            if message["opcode"] == reach.OPCODE_ACK:
                self.acknowledgements.append(message["acknowledged"])
                continue
            if not self.sessions:
                continue
            self.reply(sender, node, message, 0x02, reach.OPCODE_ACK, 500, b"")
            if message["opcode"] == reach.OPCODE_SIGMA1:
                body = struct.pack("<HIH", 1, 0, self.status)
                self.reply(sender, node, message, 0x06, reach.OPCODE_STATUS, 501, body)

    def reply(self, sender, node, message, flags, opcode, counter, body):
        header = struct.pack("<BHBIQ", 0x01, 0, 0, counter, node)
        header += struct.pack("<BBHH", flags, opcode, message["exchange"], 0)
        self.socket.sendto(header + struct.pack("<I", message["counter"]) + body, sender)


class Matter(unittest.TestCase):
    def ask(self, bridge, opcode, body=b""):
        self.addCleanup(bridge.socket.close)
        return reach.exchange("127.0.0.1", bridge.port, opcode, body, tries=2, wait=0.3)

    def test_healthy_bridge_acknowledges(self):
        self.assertEqual(self.ask(PretendBridge(), reach.OPCODE_UNUSED), "ack")

    def test_session_request_is_refused_and_the_refusal_acknowledged(self):
        bridge = PretendBridge()
        self.assertEqual(self.ask(bridge, reach.OPCODE_SIGMA1, reach.sigma1()), "status 1")
        for _ in range(50):
            if bridge.acknowledgements:
                break
            threading.Event().wait(0.01)
        self.assertEqual(bridge.acknowledgements, [501])

    def test_bridge_without_free_sessions_stays_silent(self):
        self.assertIsNone(self.ask(PretendBridge(sessions=False), reach.OPCODE_UNUSED))

    def test_session_request_is_well_formed(self):
        request = reach.sigma1()
        self.assertEqual(len(request), 1 + 35 + 4 + 35 + 68 + 1)
        self.assertEqual((request[0], request[-1]), (0x15, 0x18))


class Dns(unittest.TestCase):
    HOST = "0123456789AB.local"
    NAME = "FABRIC-NODE._matter._tcp.local"

    def answer(self):
        records = [
            record(reach.SERVICE, reach.PTR, dns_name(self.NAME)),
            record(self.NAME, reach.SRV, struct.pack("!3H", 0, 0, 5540) + dns_name(self.HOST)),
            record(self.HOST, reach.A, socket.inet_aton("192.0.2.7")),
            record(self.HOST, reach.AAAA, socket.inet_pton(socket.AF_INET6, "2001:db8::7")),
        ]
        return struct.pack("!6H", 0, 0x8400, 0, 1, 0, 3) + b"".join(records)

    def test_answer_names_the_bridge_and_its_addresses(self):
        found = {}
        reach.merge(found, reach.parse_records(self.answer()), ("192.0.2.7", 5353))
        self.assertEqual(
            found,
            {
                self.HOST: {
                    "port": 5540,
                    "names": [self.NAME],
                    "addresses": ["192.0.2.7", "2001:db8::7"],
                }
            },
        )

    def test_questions_are_not_answers(self):
        self.assertEqual(reach.parse_records(reach.encode_question(reach.SERVICE, reach.PTR)), [])

    def test_compression_loop_is_refused(self):
        with self.assertRaises(ValueError):
            reach.read_name(b"\xc0\x00", 0)


class Verdict(unittest.TestCase):
    HEALTHY = {"ping": 5, "direct": True, "ack": "ack", "multicast": True, "sigma": "status 1"}

    def test_each_silent_layer_has_its_own_verdict(self):
        cases = {
            "every layer answers": {},
            "can't be found": {"multicast": False},
            "slot for an unauthenticated session": {"ack": None, "sigma": None},
            "handshake is still in progress": {"sigma": "status 4"},
            "not a request to open": {"sigma": None},
            "matter is silent": {"ack": None, "direct": False, "multicast": False},
            "off the network": {"ping": 0, "ack": None, "direct": False, "multicast": False},
        }
        for expected, change in cases.items():
            with self.subTest(expected):
                self.assertIn(expected, reach.verdict({**self.HEALTHY, **change}))


class Memory(unittest.TestCase):
    def test_addresses_are_stored_for_the_owner_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "private" / "reach.json"
            reach.write_private(path, {"host": "x"})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
