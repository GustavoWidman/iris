# setup

from an empty board to a light in apple home. plan for an evening, most of it spent downloading sdks.

if your board is already paired, skip to [updating a paired board](#updating-a-paired-board) first. a careless flash can cost you the pairing.

## what you need

- an **esp32-s3 with 16 MB of flash**. the partition table gives the app 5 MB, so a 4 MB board can't hold it. other esp32 variants are untested.
- a strip whose controller advertises itself as exactly `BJ_LED`. any bluetooth scanner app on a phone will show you the name.
- 2.4 GHz wi-fi, usb power, and a mac or linux machine to build on.
- bash. `tools/env.sh` doesn't work in other shells.

nothing gets wired to the strip. the board only has to be in bluetooth range of the controller.

## 1. run the tests

```sh
bash tools/test-host.sh
```

it needs a c++17 compiler and python 3. it doesn't touch a board, and it tells you whether the checkout is healthy before you download anything big.

## 2. get the sdks

ci builds iris against these commits:

| sdk | commit |
| --- | --- |
| esp-idf v5.5.5 | `b774170ff46c393eeb5e495ea37936038d3f4f4f` |
| esp-matter release/v1.5 | `c2eb7108b8a48d9c7f02c2f40ea69a813e9febb7` |
| connectedhomeip, inside esp-matter | `2bb86b0e525d33f375f2aa9fabdc21ad4a1238c5` |

install the system packages from the [esp-idf guide](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32s3/get-started/linux-macos-setup.html) and the [esp-matter guide](https://docs.espressif.com/projects/esp-matter/en/latest/esp32/developing.html). then, from the iris checkout:

```sh
mkdir -p "$HOME/esp"
git clone --branch v5.5.5 --recursive https://github.com/espressif/esp-idf.git "$HOME/esp/esp-idf"
( cd "$HOME/esp/esp-idf" && git checkout b774170ff46c393eeb5e495ea37936038d3f4f4f && git submodule update --init --recursive && ./install.sh esp32s3 )
source "$HOME/esp/esp-idf/export.sh"

git clone --branch release/v1.5 --recursive https://github.com/espressif/esp-matter.git .tools/esp-matter
( cd .tools/esp-matter && git checkout c2eb7108b8a48d9c7f02c2f40ea69a813e9febb7 && git submodule update --init --recursive && ./install.sh )
```

then, in every new terminal:

```sh
source tools/env.sh
```

it looks for esp-idf in `~/esp/esp-idf` and esp-matter in `.tools/esp-matter`. set `IDF_PATH` and `ESP_MATTER_PATH` before it if yours are somewhere else.

and once, after the first time you source it:

```sh
tools/patch-sdk.sh
```

that applies `patches/` to the matter sdk. this version has a bug that can leave the board [unavailable until it restarts](troubleshooting.md#home-says-the-light-is-unavailable), and the patch is the fix from the newer ones. the build stops if it's missing.

## 3. make the private settings

```sh
python3 tools/configure.py
```

it asks for your wi-fi name and password without echoing them, makes up a random setup code, discriminator and salt for this board, and writes all of it to `.private/private_config.h`, readable by you alone. it never overwrites an existing file, because a paired board needs the codes it was paired with.

`--no-wifi` leaves the wi-fi out, for a phone to hand over while pairing. i've only ever paired with the wi-fi built in, so consider that path untested.

if more than one `BJ_LED` is in range, iris takes the first one it hears. to pin it to yours, add its address to the same file, in reverse byte order:

```c
// for a controller shown as 11:22:33:44:55:66
#define BRIDGE_LED_ADDR {0x66, 0x55, 0x44, 0x33, 0x22, 0x11}
```

## 4. build

```sh
source tools/env.sh
idf.py set-target esp32s3
idf.py build
python3 tools/generate_pairing.py
```

the last command writes the setup code and the qr text to `.private/pairing.txt`.

the build has your wi-fi password and the setup code inside it. don't upload `build/`, and don't share a flash backup.

## 5. flash and pair

```sh
idf.py -p /dev/your-serial-device flash
```

close mohuanled on every phone, since the controller takes one bluetooth connection at a time. then add an accessory in apple home and type the code from `.private/pairing.txt`. home will warn you that the accessory isn't certified, and it's right: iris uses matter's test vendor id (`0xFFF1`, product `0x8000`).

turn the light on once and look at the strip.

i paired and controlled mine without a homepod or apple tv at home. using it from outside, or in automations, still needs [a home hub](https://support.apple.com/en-us/102135), like any other accessory.

## updating a paired board

the pairing lives in the `nvs` partition, next to the wi-fi and the last color. an update that only writes the app keeps all of it. these don't:

- `idf.py erase-flash` and the console's `factory-reset` delete the pairing.
- a different `partitions.csv` moves `nvs`, which amounts to the same thing.
- restoring an old full backup brings back the old pairings with it.

so before you flash:

1. take a full backup with `esptool.py read_flash` and keep it private.
2. check that `.private/private_config.h` is the file this board was built with.
3. if you use the color correction, [check that the build has it on](color.md#turning-it-on-and-off).

the app starts at `0x20000` and has `0x500000` bytes to grow into. `idf.py app-flash` writes only that.
