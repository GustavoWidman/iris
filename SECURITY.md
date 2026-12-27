# security

iris is a hobby bridge for lights. don't put anything behind it that matters if it fails or if somebody else controls it.

anybody in bluetooth range can control the strip. that's how the controller works, with or without iris. in the other direction, iris picks the controller by its name (and its address, if you set one), and both can be faked.

## what to keep private

- `.private/`: the wi-fi password and the pairing codes.
- anything you built. the firmware contains both.
- flash backups. they also hold the keys of every home the board is paired with.
- raw serial logs, which can contain network names and device addresses.

git ignores all of these, but an ignore rule won't stop you from attaching one to an issue. if something does get out, deleting it isn't enough: change the wi-fi password, make new private settings and pair the board again.

## reporting a problem

use [a private report](https://github.com/GustavoWidman/iris/security/advisories/new) if github offers you the button. if it doesn't, open an issue that asks for a private channel and leave the details out of it.
