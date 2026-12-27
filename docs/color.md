# color

how iris turns a color from home into three bytes, what those bytes looked like on one real strip, and the opt-in correction that came out of it.

## from home to three bytes

home can describe a color three ways, and matter's `ColorMode` says which one counts: hue and saturation, a point on the cie xy diagram, or a color temperature. iris converts whichever it is to rgb:

- **hue and saturation** become rgb with the usual hsv formula. matter counts hue, saturation and level from 0 to 254.
- **xy** goes through the standard D65 matrix to linear srgb. channels that come out negative are clipped, the srgb curve is applied, and the result is scaled to the brightness you asked for.
- **color temperature** uses [tanner helland's approximation](https://tannerhelland.com/2012/09/18/convert-temperature-rgb-algorithm-code.html). it's a curve fit, so don't expect the kelvin number to mean much on an rgb strip.

`tests/color_math_test.cpp` checks that math against the srgb primaries and neutral white. it can only check numbers. what the strip does with them is the next section.

## what the strip does with them

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/looks-dark.svg">
  <img src="img/looks-light.svg" alt="the same three numbers on a screen and on the strip. 128,0,0 is dark red on a screen and red on the strip. 128,0,1 is the same dark red on a screen and bright pink on the strip. 128,8,0 is dark red on a screen and rich orange on the strip. 120,18,0 is dark red-brown on a screen and yellow on the strip. 128,16,4 is dark red on a screen and creamy white on the strip. 0,0,1 is black on a screen and deep ocean blue on the strip.">
</picture>

all of these were sent as exact rgb, with no conversion in the way, and described by one person looking at one strip:

| sent | looked like |
| --- | --- |
| `(128,0,0)` | red |
| `(255,0,0)` | red |
| `(128,0,1)` | bright pink |
| `(128,0,4)` | bright pink |
| `(0,0,1)` | deep ocean blue |
| `(0,0,128)` | the same blue, much brighter |
| `(128,8,0)` | rich orange |
| `(120,18,0)` | yellow, the best one at this brightness |
| `(128,19,0)` | yellow, very slightly green |
| `(128,21,0)` | slightly greenish yellow |
| `(128,16,4)` | creamy white |
| `(128,16,1)` to `(128,16,8)` | warm to creamy white |
| `(128,16,10)` to `(128,16,12)` | pale rose gold, a washed pink |
| `(128,20,10)` | greenish, with some rose gold under it |
| `(0,0,0)` | dark |

red, green and blue each come out as themselves, so the channels aren't swapped. mixtures are where it goes wrong: a little green or blue next to red counts for far more than its number says. mohuanled, the controller's own app, had trouble with mixed colors too, so the bridge isn't the only suspect.

i don't know why it happens. a lookup curve in the controller, coarse pwm steps, unbalanced leds or my own eyes would all look like this. telling them apart takes a light meter.

i did point a webcam at the wall, with exposure, focus and white balance locked. it was good at catching mistakes: one yellow was reported as sent while the wall still showed the blue before it. it was bad at naming colors, and called my favorite yellow orange. none of the numbers above come from it.

## the correction

`IRIS_EXPERIMENTAL_RELATIVE_BALANCE` turns green and blue down when red is on, by how much red there is:

```text
p  = max(R, G, B)
R' = R
G' = round(G * (1 - 17/20 * R / p))
B' = round(B * (1 - 31/32 * R / p))
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/correction-dark.svg">
  <img src="img/correction-light.svg" alt="what home asks for and what iris sends with the correction on, at level 128. red 128,0,0 stays. orange 128,64,0 becomes 128,10,0. yellow 128,128,0 becomes 128,19,0. white 128,128,128 becomes 128,19,4. magenta 128,0,128 becomes 128,0,4. cyan 0,128,128 stays.">
</picture>

the two strengths were picked so that `(120,120,0)` lands on `(120,18,0)`, the yellow i like, and so that blue nearly disappears next to red. they come from taste, not from a measurement.

it has a few properties that hold for every one of the 16,777,216 inputs, and the host tests check all of them:

- without red, nothing changes. that includes cyan, which nobody complained about.
- no channel ever comes out higher than it went in.
- changing one input channel by 1 changes no output channel by more than 1, so a slider can't make the color jump.

the last one is why the result isn't scaled back up to its old peak. doing that would turn `(1,0,32)` into `(32,0,32)`: one step of red in, 32 steps out. the price is that mixtures with red get dimmer.

rounding also eats very small channels. `(1,1,1)` becomes `(1,0,0)`, so the dimmest white goes out as pure red.

i run it at home and like it: not perfect, but pretty damn good. that's one strip and one pair of eyes, and nobody has checked purple, color temperature or dim mixtures one by one.

## turning it on and off

it's off by default. it's a build option, so it takes a rebuild to change:

```sh
source tools/env.sh
idf.py -D IRIS_EXPERIMENTAL_RELATIVE_BALANCE=ON reconfigure
idf.py build
```

cmake remembers the option between builds. to go back, pass `=OFF` the same way, because leaving it out keeps the old value.

to see which one a build has before you flash it:

```sh
grep -ao 'iris colors: [a-z ]*' build/bj_led_matter_bridge.bin
```

it says `relative balance` or `unchanged`, and the board logs the same line when it starts.

to see what it does to a list of colors, no board needed:

```sh
c++ -std=c++17 tools/show-color-profile.cpp -o /tmp/iris-profile
/tmp/iris-profile
```

## making your own

`main/led_calibration.h` also has a gain, a gamma and a channel order, all neutral. if you want to fit them to your strip, use [the `rgb` command](troubleshooting.md#sending-exact-colors), which skips every conversion on this page. try one color at a time at a fixed brightness, and write down the numbers next to what you see.
