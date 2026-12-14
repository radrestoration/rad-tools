# The contract between a translated C64 game and the BBC side

The original game logic (translated by `pds2ca65`, then patched by the port) runs on the BBC unchanged except where it touched C64 hardware.  Those places are
replaced by the following.  A port implements each in its own renderer / sound / loader code; `hal/` supplies the parts that are the same for every port.

| The original ... | on the BBC | supplied by |
|---|---|---|
| writes VIC-II registers (sprite x / y / MSB / enable / colours / pointers) | writes a RAM block (`CHIPS_BLOCK`); the port's renderer reads the sprite registers from it each picture | `hal/chips.inc`, `c64.CHIP_OFFSETS`, `c64.retarget_chips` |
| writes SID registers | writes the block's SID part; once per 50 Hz tick they are converted to SN76489 writes | `hal/sid2sn.s` (+ `snd.tables_inc`); the port's wrapper calls the music player and swaps its zero page.  Or `hal/sidsn.s` (+ `sidsn.py`), the fuller model, from a SID shadow the port's player writes |
| waits for the raster IRQ (`FIFTY`) | the port's replacement waits for its own 50 Hz tick and does what the IRQ did (scroll, sprite placement) | `hal/tick.inc` (the clock); the routine is the port's |
| reads CIA 1 for the joystick (`JOYGET`) | reads the keyboard (hardware scan, or OSBYTE) into a key mask, then the joystick variables | `hal/input.inc` (mask -> variables), `hal/input_os.inc` (OSBYTE keys) |
| copies sprite / character data into the VIC bank | does not; the renderer draws from the game's variables or the virtual registers | the port's patches (`translate.entry(s, 'COPY_IT', ...)`) |
| keeps variables in the C64's zero page | zero page is shared with the renderer and the OS: either kept and swapped around OS calls, or remapped | `zpmap.py` (remap), or the port's own OS-call code (`rad-tools/bbc/osload.inc`) |
| loads the next level from disc | the port's loader | the port (`rad-tools/bbc/`) |

Build side, in order: `translate.run_pds2ca65` -> the port's patches (`translate.sub / cut / entry / setaddr`, `c64.retarget_chips`) -> `translate.link`.

## Other source machines

Only `c64.py` knows the source is a C64 (the chips' names and the layout of the stand-in block, the joystick variable names).  A port from another machine would add its
own sibling of `c64.py` and a translator front end; the patch helpers in `translate.py`, `zpmap.py` (for 6502 sources with a zero page), `sim/` and the `hal/`
contract above do not mention the C64.  Nothing here is built for that yet.
