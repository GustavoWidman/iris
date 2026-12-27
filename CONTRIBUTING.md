# contributing

small changes that come with evidence are the easiest to say yes to. run the host tests before you send one:

```sh
bash tools/test-host.sh
```

## changing the code

- a change to the color math, the frames or the console needs a test. those never open a serial port, download an sdk or contain a real credential.
- the color correction stays off by default. a new profile needs measurements that somebody else can repeat, not a color name.
- a change in `main/app_main.cpp` needs a local build and a try on a real strip. ci only runs the host tests. say in the pull request what you didn't get to test.

## reporting what a strip does

"sent" isn't "seen", so look at the strip and write down:

- the board, the controller's advertised name and the sdk commits.
- what you asked for, and the rgb numbers iris logged.
- what it looked like.

try one color at a time, and leave the pairing alone. keep addresses, network names, setup codes, raw logs and flash backups out of it.

## formatting

four spaces, 100 columns. the settings for each formatter are in the repository:

```sh
clang-format -i main/*.h main/*.cpp diagnostic/main/*.c tests/*.cpp tools/*.cpp examples/private_config.h.example
ruff format docs tests tools
shfmt -w -i 4 tools/*.sh
cmake-format -i CMakeLists.txt main/CMakeLists.txt diagnostic/CMakeLists.txt diagnostic/main/CMakeLists.txt
prettier --write --tab-width 2 --print-width 100 .github/workflows/*.yml
```
