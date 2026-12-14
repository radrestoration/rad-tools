# c64 - the kit for BBC-to-C64 ports

What a port to the C64 needs that is not the game: all of it behind `target.py` (the C64 is the only Target; a VIC-20 or C16 / Plus/4 would be another, not built).

| | |
|---|---|
| [`target.py`](target.py) | The Target description: video standards (cycles a line, lines, clock), BASIC start, sound chip, disk format, KERNAL entries. |
| [`timing.s`](timing.s), [`timing.py`](timing.py) | PAL / NTSC detection and the 50 Hz pacing (every 6th NTSC frame is not a tick); the same numbers for tests (`fps`, `skip_every`). |
| [`sid.s`](sid.s), [`sidtab.py`](sidtab.py) | A three-voice SID driver with a stream format, the frequency tables (PAL and NTSC, from `common/soundmap.py`'s clocks) and the tune builder. |
| [`d64.py`](d64.py), [`prg.py`](prg.py) | A .d64 writer / reader and PRG helpers (the BASIC stub, joining blocks). `d64.py OUT "name,id" FILE NAME ...` (in a Makefile: `$(RAD_D64)`, from `mk/port.mk`) writes the image c1541 writes, byte for byte, so a port needs no c1541. |
| [`loader/kload.s`](loader/kload.s) | The KERNAL loader (load the next PRG from device 8, run it). There is no fast loader yet; the slot is `kload`. |

The 6502 side links with ld65 (symbols are exported) or is `.include`d.  Tests: `tests/test_c64.py` (needs ca65 / ld65; checks d64 with c1541 when installed).
The common test machine is `common/simc64.py`; palettes, pixel packing and screenshots are `common/`.  The standalone 1541 tool lives in `~/retro/tools/1541-diagnostic`.
