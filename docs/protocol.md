# protocol and state

what iris says to the controller, when it says it, and what it remembers.

## finding the controller

iris scans for a device whose advertised name is exactly the six bytes `BJ_LED`. similar controllers (`BJ_LED_M`, `ELK-BLEDOM`) speak something close but not the same, so they're skipped. with `BRIDGE_LED_ADDR` set, the address has to match too.

a scan lasts 15 seconds and starts again a second later for as long as the controller is missing. after a dropped connection it waits 3 seconds, and after a failed one 5.

once connected, it looks for the characteristic `0xEE01` and checks that it accepts writes without a response.

## the frames

| what | bytes |
| --- | --- |
| color | `69 96 05 02 RR GG BB` |
| on | `69 96 02 01 01` |
| off | `69 96 02 01 00` |

they live in `main/bj_led_protocol.h`, and a host test checks every byte. some published captures turn the strip on with `69 96 06 01 01`. mine listens to the one above. [THIRD_PARTY.md](../THIRD_PARTY.md) has the people who worked the protocol out first.

the controller never answers. a write without a response only tells iris that its own bluetooth stack took the bytes, so everything iris knows about the strip is what it last said to it.

## who writes

one task does all the writing. every 250 ms it compares what home wants with what it last sent, and if they differ it sends the color, waits 80 ms and sends the on frame. off is a single frame.

if a write is refused, it drops the connection, reconnects and sends the current state again. so a strip that comes back into range catches up by itself.

home sends hue and saturation (or x and y) as separate updates. if the task wakes up between the two, the strip shows a color nobody asked for until the next round.

## what it remembers

the light's state is saved to flash, in the nvs namespace `bj_state`, at most once every 5 seconds. after a restart iris reads it back and applies it once the strip is connected. a brand new board has nothing saved, and leaves the strip alone until home says something.

matter keeps its own things in the same partition: the pairing and the wi-fi.

if you change the strip with the ir remote or mohuanled, neither iris nor home finds out. the next change from home wins.

## exact colors

the console's `rgb R G B` skips [the whole color conversion](color.md) and sends those three bytes through the same task. it holds until `resume`, a change from home or a restart, and it's never saved.

it ends with the on frame like any other color. `rgb 0 0 0` did leave my strip dark, but as far as the controller knows it's on and showing black.
