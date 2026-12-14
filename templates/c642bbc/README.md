# @TITLE@

**@TITLE@** (@PUBLISHER@, @YEAR@, by @AUTHORS@) for the Commodore 64, and a **BBC Micro Master port**.

This is an AI port using Claude by Rad Restoration - contact@radrestoration.com.

Tested in b-em (Master 128). It has not been tested on real hardware.

<p align="center">
  <img src="screenshots/title.png" alt="The title screen" width="30%">
  <img src="screenshots/play1.png" alt="Game play" width="30%">
  <img src="screenshots/play2.png" alt="Game play, a later level" width="30%">
</p>

## Copyright and Ownership

Like many games of its time, this software is considered abandonware, and the copyright status is unclear.

This work was based upon: @SOURCE@

For more on the original, see here: @LINK@

## Download

`make zip` builds the release zip (see Building). Published releases are available on
[GitHub Releases](https://github.com/radrestoration/@NAME@/releases).

## BBC Micro Port Notes

The game aims to be a faithful port of the original, but there are some concessions:

 - Machine - a BBC Master 128 is needed: the game uses sideways RAM and shadow screen RAM.
 - Graphics - which BBC mode, how the C64's colours map, what was lost.
 - Music and sound - the SID's sound is converted for the BBC's SN76489 chip; what that changes.
 - Loading - the disc layout (one side or two), and what loads when.

Otherwise the game play follows the original.

## Running the BBC version

With b-em (Master 128): `make run`. On a real Master 128: write the `.ssd` / `.dsd` to a disc and SHIFT+BREAK.

### Controls

| | keyboard |
|---|---|
| left / right | Z / X |
| up / down | `:` / `/` |
| fire | RETURN |
| pause | P |

## Building

You need cc65 (`ca65`, `ld65`) and Python 3 with numpy. Copy `tools.cfg.tmpl` to `tools.cfg` if cc65 is not on your path, and point `RAD_TOOLS` at the
rad-tools folder if it is not beside the ports. The C64 original's source is not shipped: put it in `upstream/` (see NOTES.md).

    make          build/@ZIPNAME@.ssd
    make zip      the release zip
    make test     the headless checks (no emulator)
    make help
