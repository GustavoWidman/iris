# troubleshooting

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
| `status` | the bluetooth connection, write counts and free memory |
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
