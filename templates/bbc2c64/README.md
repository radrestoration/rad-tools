# @TITLE@

**@TITLE@** (@PUBLISHER@, @YEAR@, by @AUTHORS@) for the BBC Micro, and a **Commodore 64 port**.

This is an AI port using Claude by Rad Restoration - contact@radrestoration.com.

Tested in VICE (PAL and NTSC). It has not been tested on real hardware.

<p align="center">
  <img src="screenshots/title.png" alt="The title screen" width="30%">
  <img src="screenshots/play1.png" alt="Game play" width="30%">
  <img src="screenshots/play2.png" alt="Game play, a later level" width="30%">
</p>

## Copyright and Ownership

Like many BBC Micro games, this software is considered abandonware, and the copyright status is unclear.

This work was based upon: @SOURCE@

For more on the original, see here: @LINK@

## Download

`make zip` builds the release zip (see Building). Published releases are available on
[GitHub Releases](https://github.com/radrestoration/@NAME@/releases).

## Commodore 64 Port Notes

The game aims to be a faithful port of the original, but there are some concessions:

 - Graphics - what was changed for the C64's screen and colours, and why.
 - Music and sound - the BBC's sound chip and the C64's SID are different instruments; what was done about it.
 - Loading screens - how they are made.

Otherwise the game play follows the original.

## Running the C64 version

With VICE (`x64sc`): `make run` (PAL), `make run MODEL=ntsc`. Or load the disk image yourself (`LOAD"GAME",8,1`, `RUN`). The program detects PAL and NTSC itself.

### Controls

| | keyboard | joystick (port 2) |
|---|---|---|
| left / right | Z / X | left / right |
| up / down | `;` / `/` | up / down |
| fire | RETURN | fire |
| pause | P | |

## Building

You need cc65 (`ca65`, `ld65`) and Python 3 with numpy. Copy `tools.cfg.tmpl` to `tools.cfg` if cc65 is not on your path, and point `RAD_TOOLS` at the
rad-tools folder if it is not beside the ports.

    make          build/c64/game.prg and game.d64
    make zip      the release zip
    make test     the headless checks in the 6502 simulator (no emulator)
    make help
