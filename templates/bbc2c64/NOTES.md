# @TITLE@ - C64 port: notes

Working notes (what was decided and why, what is open).  User-facing text is in README.md; release history in CHANGELOG.md.

## Layout

| | |
|---|---|
| `src/` | the C64 program (ca65 / ld65, `src/c64.cfg`) |
| `tools/` | build tools; `d64.py`, `simc64.py` ... are stand-ins for rad-tools modules (`new-port.py` made them) |
| `tests/` | headless tests on rad-tools' C64 machine |
| `bbc/` | the BBC original (source or disassembly), the read-only reference the port follows |
| `build/` | everything made (ignored) |

Shared code: `rad-tools/common` (palette, pixel packing, sound numbers, screenshots, the test machines), `rad-tools/c64` (PAL / NTSC timing, SID driver, d64, loader).
Lessons from earlier ports: `rad-tools/docs/PORTING-NOTES.md`.  Releasing: `rad-tools/docs/RELEASE-CHECKLIST.md`.

## Decisions

(Write each as it is made: the question, the choice, the reason.  Keep what a later reader cannot get from the code.)

## Open

- Port the BBC game's logic; the PAL / NTSC pacing is already in `src/main.s` (one `ticks` per BBC frame).  A BeebAsm source
  translates to ca65 with `tools/beebasm2ca65.py` (rad-tools common/).
- Graphics conversion: `common/modes.py`, `common/palette.py`.
- Sound conversion: `common/soundmap.py`, `c64/sid.s`, `c64/sidtab.py`.
- Loading screens and the loader chain: `c64/loader/kload.s`.
