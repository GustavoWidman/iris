# troubleshooting

## home says the light is unavailable

if you can, don't restart the board yet, because that erases the evidence. on a computer in the same network, run:

```sh
python3 tools/reach.py
```

it only asks questions, and it ends by naming the first thing that didn't answer:

- **it can't be found.** the board doesn't announce itself, or your network drops multicast between the two of you.
- **no ping.** it isn't on the network. look at its power, the wi-fi and the router.
- **matter is silent.** it's on the network and ignores new connections. a bug in the matter sdk does this: a handshake whose last message can't be sent keeps its slot, and there are four slots. [the patch in `patches/`](setup.md#2-get-the-sdks) fixes that one.

if everything answers, the board is fine from where you're sitting, and the trouble is between it and the phone or the home hub.

run it with `--remember` once while everything works. it stores the board's addresses in `.private/`, so it can still ask the board directly when it can't be found.

the board also checks itself. once a minute it sends its own matter server a message. after five in a row without an answer it saves the reason to flash and restarts. without a network it asks for the wi-fi again after a minute and restarts after ten. if that doesn't help it waits twice as long each time, up to four hours.

a restart brings the light back and explains nothing, so the log says when it happened. `status` on [the console](#the-console) prints it too:

```text
Health uptime=86400s boot=software wifi_drops=2 last_drop=8 unanswered=0
Forced restarts=1; last was deaf after 518400s, wifi_drops=11 last_drop=200 min_heap=61440
```

the second line is only there if the board has restarted itself. `deaf` means matter went silent, `offline` means the network was gone.

## home works, the strip doesn't

- is the strip powered, and is the board near it?
- is mohuanled open on some phone? the controller takes one bluetooth connection at a time, and the app grabs it.
- does the controller advertise exactly `BJ_LED`? close isn't enough.
- are there two of them in range? iris takes the first one it hears. [pin it to yours](setup.md#3-make-the-private-settings).

`status` on the console says `BLE ready=1` when iris is connected and found the right characteristic. it can't tell you that the strip lit up.

## home says off, the strip is on

it happened to me once, with an ordinary `off`. home was sure of itself, and the strip stayed lit. i never found out why, and since the controller doesn't answer, iris can't notice.

use the ir remote. sending `rgb 0 0 0` from the console also darkened mine.

## the colors are off

pure red, green and blue should look right. mixtures might not, and that's the controller. [color.md](color.md) has what i saw and the correction i use.

white will never be great. it's an rgb strip pretending.

## it doesn't build or doesn't pair

- use bash, and run `source tools/env.sh` in every new terminal.
- check that the sdks are on the commits in [setup.md](setup.md#2-get-the-sdks). a newer one may not compile.
- run `tools/configure.py` before building. the file in `examples/` refuses to compile on purpose.
- the phone and the board have to be on the same network, and the network has to let mdns through. guest networks usually don't.

## the console

the board has a console on its serial port, at 115200 baud. **opening the port can restart the board**, so don't do it while you're trying to catch a problem in the act.

| command | what it does |
| --- | --- |
| `status` | the bluetooth connection, write counts, free memory and the last restart |
| `on`, `off` | the same as pressing it in home |
| `dim` | a very dim white |
| `rgb R G B` | send [an exact color](#sending-exact-colors) |
| `resume` | go back to what home wants |
| `disconnect` | drop the bluetooth connection. it reconnects by itself |
| `reboot` | restart, and apply the last saved state |
| `pair` | let another controller pair, for 15 minutes |
| `factory-reset` | **forget the pairing and the wi-fi** |

`tools/serial_session.py` records the console to a file for a limited time and can send commands on a schedule:

```sh
python3 -m pip install pyserial
python3 tools/serial_session.py --port /dev/your-serial-device --seconds 30 --output evidence/status.log --command '5:status'
```

the log is readable by you alone and ignored by git. read it before you share it: sdk logs can contain network names and pairing details.

## sending exact colors

opening the port for every color would restart the board every time. so open one session and feed it through a file:

```sh
umask 077
mkdir -p evidence
: > evidence/rgb.queue
python3 tools/serial_session.py --port /dev/your-serial-device --seconds 300 --output evidence/rgb.log --command-queue evidence/rgb.queue
```

and from another terminal:

```sh
echo 'rgb 128 0 0' >> evidence/rgb.queue
# look at the strip, then hand it back to home
echo 'resume' >> evidence/rgb.queue
```

the file only takes `rgb`, `resume` and `status`. the color outlives the session, so send `resume` before it ends.

## the other firmware

`diagnostic/` is a separate program that only does bluetooth. it lists the devices around it and sends raw frames. flashing it replaces iris, and it isn't covered by the tests.
