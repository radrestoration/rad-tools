# @TITLE@ - BBC port: notes

Working notes (what was decided and why, what is open).  User-facing text is in README.md; release history in CHANGELOG.md.

## Layout

| | |
|---|---|
| `upstream/` | the C64 original's source (not shipped; where it came from and how to fetch it goes here) |
| `src/` | the BBC program (ca65 / ld65, `src/bbc.cfg`) |
| `tools/` | build tools; `disc.py`, `disctest.py`, `translate.py`, `c64.py` ... are stand-ins for rad-tools modules (`new-port.py` made them); `radtools.py` finds rad-tools |
| `tests/` | headless tests |
| `build/` | everything made (ignored) |

Shared code: `rad-tools/bbc` (disc builder, loader, OS-call code), `rad-tools/c64-on-bbc` (translate and patch the C64 logic, the hardware layer, test support),
`rad-tools/common` (palette, pixel packing, sound numbers, screenshots, the test machines).
Lessons from earlier ports: `rad-tools/docs/PORTING-NOTES.md`.  Releasing: `rad-tools/docs/RELEASE-CHECKLIST.md`.

## Decisions

(Write each as it is made: the question, the choice, the reason.  Memory budget first: what the original needs, what the Master has.)

## Open

- Decide the BBC mode and the memory map (main RAM, shadow RAM, the four sideways banks).
- Translate the logic (`make logic`, `tools/build_logic.py`), write the renderer and the hardware layer.
- Sound: SID -> SN (`c64-on-bbc/hal/sid2sn.s`).
- The disc: files, sides, loader steps (`tools/make_disc.py`).
