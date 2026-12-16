# c64 - the kit for BBC-to-C64 ports

What a port to the C64 needs that is not the game: all of it behind `target.py` (the C64 is the only Target; a VIC-20 or C16 / Plus/4 would be another, not built).

| | |
|---|---|
| [`target.py`](target.py) | The Target description: video standards (cycles a line, lines, clock), BASIC start, sound chip, disk format, KERNAL entries. |
| [`timing.s`](timing.s), [`timing.py`](timing.py) | PAL / NTSC detection and the 50 Hz pacing (every 6th NTSC frame is not a tick); the same numbers for tests (`fps`, `skip_every`). |
| [`sid.s`](sid.s), [`sidtab.py`](sidtab.py) | A three-voice SID driver with a stream format, the frequency tables (PAL and NTSC, from `common/soundmap.py`'s clocks) and the tune builder. |
| [`d64.py`](d64.py), [`prg.py`](prg.py) | A .d64 writer / reader and PRG helpers (the BASIC stub, joining blocks). `d64.py OUT "name,id" FILE NAME ...` (in a Makefile: `$(RAD_D64)`, from `mk/port.mk`) writes the image c1541 writes, byte for byte, so a port needs no c1541. `--interleave N` (default 10, c1541's) spaces a file's blocks for a fast loader: N should cover the sectors that pass while one block is sent (Imogen's 1-bit loader: 19, then 21 once it unpacked as it loaded). |
| [`vice_check.py`](vice_check.py) | Boots a port in VICE with no window (x64sc 3.6+, under xvfb-run where there is no display), drives it from a short script (`until LABEL`, `frames N`, `press fire N`, `shot NAME`; `dpeek $ADDR N` and `dregs` read drive 8's memory and registers) through VICE's binary monitor, and compares each screen with the last good run's, exactly, or allowing moved star dots. Catches what `common/sim6502.py` can't: the disk through a true-drive 1541, the VIC-II, raster splits. Each port keeps its script as `checks/boot.vice` (labels and frame counts only); the last good screens stay in `build/` (they are the game's pictures), and the ROMs come with VICE. `check_ports.py --vice` runs them. |
| [`loader/kload.s`](loader/kload.s) | The KERNAL loader (load the next PRG from device 8, run it). There is no shared fast loader yet; the slot is `kload`. Imogen's (radrestoration/Imogen, `src/c64/drive.asm` and `src/c64/fastload.asm`) is a small 1-bit one to start from; see `docs/PORTING-NOTES.md`, Loading (C64). |

The 6502 side links with ld65 (symbols are exported) or is `.include`d.  Tests: `tests/test_c64.py` (needs ca65 / ld65; checks d64 with c1541 when installed).
The common test machine is `common/simc64.py`; palettes, pixel packing and screenshots are `common/`.  The standalone 1541 tool lives in `~/retro/tools/1541-diagnostic`.
