# c64-on-bbc

Running original C64 game logic on the BBC Micro / Master: the build side (translate, patch, link), the 6502 hardware layer, and test support for the sim6502
harness.  Taken from the Alien 3 and Altered Beast BBC ports, which each did this in their own way.  The contract is in [HAL.md](HAL.md).

| | |
|---|---|
| [`translate.py`](translate.py) | `run_pds2ca65`, `link`, the counted patch helpers `sub` / `cut` / `entry` / `setaddr` / `edit`, `load_syms`. |
| [`c64.py`](c64.py) | The C64 itself: the chip block layout, `retarget_chips`, the joystick variable names. |
| [`zpmap.py`](zpmap.py) | `ZpRemap`: fit the original's zero-page variables into the BBC's (trial-assembly discovery, long branches, the `NOW`-skip check, per-level layout union). Optional. |
| [`snd.py`](snd.py) | The SID -> SN76489 tables. |
| [`hal/chips.inc`](hal/chips.inc) | `CHIPS_BLOCK`: the stand-in VIC / SID / CIA registers in RAM. |
| [`hal/input.inc`](hal/input.inc), [`hal/input_os.inc`](hal/input_os.inc) | Key mask -> the original's joystick variables; OSBYTE 129 key macros. |
| [`hal/tick.inc`](hal/tick.inc) | The 50 Hz clock (user VIA timer 1). |
| [`hal/sid2sn.s`](hal/sid2sn.s) | SID -> SN76489 conversion with an envelope model, once per tick (Alien 3's: the player writes the stand-in SID). |
| [`hal/sidsn.s`](hal/sidsn.s), [`sidsn.py`](sidsn.py) | The fuller SID -> SN76489 converter (PETSCII Robots, Altered Beast): 16-bit envelopes, exact pitch, gates off within a frame, mute and fade, and as options a gain, channels a sound effect owns, begin/end hooks and the segments it uses (see the file's header); `sidsn.py` is its reference model (a port's tests check the 6502 write for write) and writes its tables (`write_tables(dir)` -> `sidsn.inc`). |
| [`fonts/narrow3.inc`](fonts/narrow3.inc) | Hand-drawn 3-pixel glyphs for text in MODE 2 (C64 screen codes $00-$3F), from Iridis Alpha; no ROM font. |
| [`sim/bbcos.py`](sim/bbcos.py) | `Master` (banks, shadow RAM, ULA palette, 6845, VIA timers and the OS IRQ entry, keyboard) and `LightMaster` (banks, shadow, CRTC registers, INKEY, the clock). |
| [`sim/logicsim.py`](sim/logicsim.py) | `Game`: load a translated unit, `v` / `set` / `call` / `run_until`, `start_level(level, calls, sets, before, after, entry)` to start at any level, `snapshot`. |
| [`sim/equiv.py`](sim/equiv.py) | Compare two builds of a game (the full C64 program and the BBC one) frame by frame. |
| [`sim/chain.py`](sim/chain.py) | Level-by-level runs against a disc image: `os_run`, `Disc.serve` (`*LOAD` / `*RUN`), `Carry`, `Watchdog`. |
| [`tests/test_c64_on_bbc.py`](tests/test_c64_on_bbc.py) | Tests of all of the above (needs ca65 / ld65). |

A port keeps its own game data and settings: the source file list, its patch list, the memory map, the key table, the level table.  It reaches this folder like
the other shared modules: a stand-in file made with `make_shim.py c64-on-bbc/translate.py tools/translate.py` (the Python modules), and an absolute path from
`radtools.RAD` for the `.inc` / `.s` files.

Not here: the disc builders, loaders and OS-call code (`../bbc/`), and the pds2ca65 translator itself (`../pds2ca65/`).
