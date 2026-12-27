<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/eye-dark.webp">
  <img src="docs/img/eye-light.webp" width="880" alt="an eye drawn in characters. everything is grey except the iris, which goes through every color of the rainbow.">
</picture>

# iris

bring your bluetooth lights home.

[![tests](https://github.com/GustavoWidman/iris/actions/workflows/host-tests.yml/badge.svg)](https://github.com/GustavoWidman/iris/actions/workflows/host-tests.yml)
[![runs on an esp32-s3](https://img.shields.io/badge/runs_on-esp32--s3-5d6675)](#setting-it-up)
[![license: mit](https://img.shields.io/badge/license-mit-5d6675)](LICENSE)

</div>

i have a cheap led strip that only talks to its own app. iris puts it in apple home, with on and off, brightness and color, next to everything else.

it's firmware for an esp32-s3, a small board you leave plugged in somewhere near the strip. the strip, its controller and its remote stay exactly as they are, and nothing gets soldered.

```mermaid
flowchart LR
  a["<b>apple home</b><br>you tap a color"] -->|"matter,<br>over wi-fi"| b["<b>iris</b><br>turns it into<br>seven bytes"]
  b -->|bluetooth| c["<b>the strip</b><br>lights up, usually<br>in that color"]
```

it works with controllers that show up over bluetooth as `BJ_LED`, the ones that come with an app called mohuanled. i've run it on one board and one strip, both mine.

named after the greek messenger who used the rainbow as a road. this one carries `69 96 05 02 RR GG BB`, but it's the same job.

## why

the strip was already on the wall and worked fine. the app was the problem, because i had to open it every single time.

you can buy a strip that speaks matter, but then you're throwing out a working one to replace its software. bluetooth and wi-fi both fit on one small chip, so the chip can do the talking.

everything stays in the house. home talks to the board over your own network, and iris has no account, no cloud and no app.

## what a tap does

1. home tells iris the new color over matter, as a hue, a point on a color diagram or a temperature.
2. iris turns it into red, green and blue.
3. within a quarter of a second, the one task that's allowed to write to the strip notices the difference. it sends the color, waits 80 ms and sends "on".
4. a few seconds later the color is saved to flash, so it's still there after a power cut.

if the strip is unplugged or out of range, iris keeps looking for it. once it's back it gets whatever home last asked for.

[docs/protocol.md](docs/protocol.md) has the bytes and the timings.

## it never hears back

the controller doesn't answer. iris sends the bytes, its own bluetooth stack says "sent", and that's all anybody knows.

so home shows what you asked for, which is usually what the strip is doing. change the color with the remote and home won't notice. and once, home said off while the strip stayed on.

## the colors are strange

send this controller pure red, green or blue and you get that. mix them and the numbers stop meaning what they mean on a screen:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/looks-dark.svg">
  <img src="docs/img/looks-light.svg" alt="the same three numbers on a screen and on the strip. 128,0,0 is dark red on a screen and red on the strip. 128,0,1 is the same dark red on a screen and bright pink on the strip. 128,8,0 is dark red on a screen and rich orange on the strip. 120,18,0 is dark red-brown on a screen and yellow on the strip. 128,16,4 is dark red on a screen and creamy white on the strip. 0,0,1 is black on a screen and deep ocean blue on the strip.">
</picture>

in the middle is the color those numbers really are. on the right is what i saw on my wall. one step of blue, out of 255, is enough to turn red into pink.

so there's a correction you can switch on. where there's red, it turns green and blue down:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/correction-dark.svg">
  <img src="docs/img/correction-light.svg" alt="what home asks for and what iris sends with the correction on, at level 128. red 128,0,0 stays. orange 128,64,0 becomes 128,10,0. yellow 128,128,0 becomes 128,19,0. white 128,128,128 becomes 128,19,4. magenta 128,0,128 becomes 128,0,4. cyan 0,128,128 stays.">
</picture>

i tuned it by eye until yellow was yellow. it's fitted to my strip, so it's off by default and yours may want something else. [docs/color.md](docs/color.md) has the formula, everything i saw, and how to try your own numbers.

## setting it up

you need an esp32-s3 with 16 MB of flash, a `BJ_LED` controller and 2.4 GHz wi-fi. there's no firmware to download, because each build has your wi-fi password and your pairing code inside it. you build your own:

```sh
# check the code. no board needed
git clone https://github.com/GustavoWidman/iris.git && cd iris
bash tools/test-host.sh

# asks for your wi-fi and makes up a pairing code
python3 tools/configure.py

# once the sdks are installed
source tools/env.sh
tools/patch-sdk.sh
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/your-serial-device flash

# writes the code to .private/pairing.txt. type it into apple home
python3 tools/generate_pairing.py
```

the part that takes an evening is installing esp-idf and esp-matter. [docs/setup.md](docs/setup.md) goes through it, and through updating a board that's already paired without losing the pairing.

## talking to the board

there's a console on the serial port:

```text
status            is the strip connected, and did the board restart itself
on, off, dim      the same as doing it from home
rgb 120 18 0      send these exact numbers, with no conversion
resume            go back to what home wants
pair              let another controller pair, for 15 minutes
factory-reset     forget the pairing
```

opening the port can restart the board. [docs/troubleshooting.md](docs/troubleshooting.md) has the rest of the commands, and what to check when the strip doesn't react.

## sharp edges

- **it can get stuck as unavailable.** the matter sdk has a bug that does this. iris patches it, but that patch hasn't been proven on a board. if it happens to you, [run the check](docs/troubleshooting.md#home-says-the-light-is-unavailable) before you restart anything.
- **the first `BJ_LED` it hears wins.** in a building full of the same strip, that might be your neighbor's. [give iris your controller's address](docs/setup.md#3-make-the-private-settings) and it ignores the others.
- **one bluetooth connection at a time.** while mohuanled is open on somebody's phone, iris can't reach the strip, and the other way around.
- **away from home you need a hub.** at home the phone talks to iris directly. from outside, or in automations, apple wants [a homepod or an apple tv](https://support.apple.com/en-us/102135) in between.
- **no updates over the air.** new firmware goes in through the usb cable.
- **it's not certified.** iris uses matter's test ids, so home warns you when you add it.

## file structure

```text
.
├── main/                     # the firmware
│   ├── app_main.cpp          # the matter light, the bluetooth side, the console
│   ├── bj_led_protocol.h     # the bytes the controller understands
│   ├── color_math.h          # hue, xy and temperature to rgb
│   ├── led_calibration.h     # the correction
│   ├── led_profile_config.h  # the switch for it
│   ├── console_command.h     # parses the rgb command
│   ├── self_check.h          # decides when the board has to restart itself
│   └── pairing_provider.h    # gives matter the pairing code
├── tools/                    # private settings, pairing codes, the reachability check
├── patches/                  # a fix the matter sdk needs
├── tests/                    # everything that runs without a board
├── docs/                     # setup, protocol, color, troubleshooting
├── examples/                 # what the private settings look like
├── diagnostic/               # a separate bluetooth-only firmware
├── partitions.csv            # how the 16 MB are split up
└── sdkconfig.defaults        # which parts of the sdks get built
```

## hacking on it

```sh
bash tools/test-host.sh               # with your compiler
CXX=clang++ bash tools/test-host.sh   # ci runs both
```

that covers the color math, the frames, the console and the tools. the correction is checked on all 16,777,216 colors, which takes a few seconds. none of it opens a serial port or needs an sdk.

ci also builds the firmware with throwaway settings, and uploads nothing. that only proves it compiles, so a change in `app_main.cpp` still needs a real strip. [CONTRIBUTING.md](CONTRIBUTING.md) has what to write down when you try something on hardware.

the controller's protocol was worked out by other people, mostly [8none1/bj_led](https://github.com/8none1/bj_led). [THIRD_PARTY.md](THIRD_PARTY.md) has everybody's licenses.

---

that's a dual-core computer with wi-fi and bluetooth, and its whole job is turning a light off.
