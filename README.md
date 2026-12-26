# rad-tools

Shared build tools for the Rad Restoration retro ports.

## Layout

| | |
|---|---|
| [`common/`](common/) | For both directions of a BBC <-> C64 port: `palette.py` (BBC 8 <-> C64 16 colour maps), `modes.py` (MODE <-> VIC-II helpers, pixel packing), `soundmap.py` (SN76489 <-> SID numbers and tables), `shot.py` + `c64shot.py` (screen -> PNG for both machines), `sim6502.py` (the CPU; PlatformCPU), `simbbc.py` (BBC Master model, OS stubs), `simc64.py` (C64 test machine: raster IRQ, CIA, KERNAL), `levelselect.py` (start at any level), `toolcfg.py` (tool names: environment, tools.cfg, PATH), `asm/` (6502 routines: the BBC MODE 2 text routine from Populous), `pds2ca65/` (PDS -> ca65 translator), `beebasm2ca65.py` (beebasm -> ca65 translator, for BBC-to-C64 ports), `tass2ca65.py` (64tass -> ca65, for mwenge's C64 disassemblies). Tests: `tests/test_common.py`, `tests/test_beebasm2ca65.py`, `tests/test_tass2ca65.py`. |
| [`c64/`](c64/) | The kit for BBC-to-C64 ports behind `target.py`: PAL/NTSC timing (`timing.s`, `timing.py`), a SID driver (`sid.s`, `sidtab.py`), the BBC's SOUND and ENVELOPE on the SID (`bbcsnd.s`), BBC pictures and sprites as C64 data (`bbcgfx.py`), `.d64` / PRG writers, the KERNAL loader, a self-unpacking PRG (`sfx.s`). See its README. Tests: `tests/test_c64.py`. |
| [`pack/`](pack/) | The compressors, one copy of each format a port's loader unpacks (LZSA2, two gamma-coded LZs, two byte-coded LZs; LZ4 stays in `bbc/`). See its README. Tests: `tests/test_pack.py`. |
| [`bbc/`](bbc/) | For C64-to-BBC ports: disc builder and loader (`disc.py`, `loader.s`, `disctest.py`), OS-call code (`osload.inc`), DFS writer. |
| [`c64-on-bbc/`](c64-on-bbc/) | Running original C64 logic on the BBC: translate and patch, the 6502 hardware layer, test support. |
| [`mk/port.mk`](mk/port.mk), [`release.mk`](release.mk) | The Makefile plumbing: finding rad-tools, `make release` / `publish` / `check-release`. |
| [`docs/`](docs/) | [`RELEASE-CHECKLIST.md`](docs/RELEASE-CHECKLIST.md), [`PORTING-NOTES.md`](docs/PORTING-NOTES.md) (lessons for each direction). |
| [`templates/`](templates/) | Starters for a new port: `bbc2c64`, `c642bbc` (`new-port.py` makes one: wired to the kit, with release.mk, tests, NOTES.md, the README layout; a `c642bbc` port's source can `.include` `lz4unpack.inc`, `sidsn.s`, `sid2sn.s` and `tick.inc` by name). Tests: `tests/test_templates.py`. |
| `sim/sim6502.py`, `util/toolcfg.py`, `c64-on-bbc/sim/bbcos.py`, `c64-on-bbc/snd.py`, `pds2ca65` | Symlinks to the moved files in `common/`, so ports and stand-ins that name the old paths keep working. |

`make_shim.py --refresh tools` rewrites a port's stand-ins after a module moves.  Every port finds rad-tools the same way: Python through its generated `tools/radtools.py` (`make_shim.py --bootstrap`) and stand-ins, Make through the snippet at the top of
`mk/port.mk`: `RAD_TOOLS` in the environment or `tools.cfg`, else a `tools/rad-tools` (or `rad-tools`) folder beside any folder above the port.  No path to it is written in a port.

## Files

| | |
|---|---|
| [`mk/port.mk`](mk/port.mk) | What a port's Makefile includes: `make release`, `make publish`, `make check-release` (through `release.mk`) and `RELEASE_HELP` for `make help`. The snippet a port uses to find rad-tools is at the top of the file. |
| [`release.mk`](release.mk) | `make release` and `make publish TAG=vX.Y.Z` for a port's GitHub releases (variables are listed at the top of the file). Included by `mk/port.mk`. |
| [`check_ports.py`](check_ports.py), [`ports.cfg`](ports.cfg) | Builds every port against this rad-tools and compares what it makes with the last good build: `same`, `DIFFERENT` (the files listed), `FAILED`, or `skipped` when a port's original files are not there. `--save` keeps a checked build as the last good one; `--quick` leaves out Altered Beast. `ports.cfg` says how each port builds and what it needs. Run it after changing anything here. `--vice` also boots the ports that have a VICE script (`checks/boot.vice` in the port, run by `c64/vice_check.py`) and compares their screens; `--beebjit` does the same for BBC ports in beebjit (`checks/boot.bbj`, `bbc/beebjit_check.py`). The scripts are kept with each port. |
| [`make_shim.py`](make_shim.py) | Writes a port's stand-in for a shared module (`make_shim.py REL OUT [EXTRA]`), rewrites a port's stand-ins after a module moves (`--refresh TOOLS_DIR`), and writes its `tools/radtools.py` (`--bootstrap OUT [DIR...]`). |
| [`common/sim6502.py`](common/sim6502.py) | Headless NMOS 6502 interpreter for tests (documented opcodes, cycle counts, traps, write hooks, sideways-RAM banks). `PlatformCPU` adds the C64 (all-RAM, KERNAL, keyboard, jiffy) and BBC Master (shadow RAM) memory models. |
| [`common/simbbc.py`](common/simbbc.py) | BBC Master model for tests: banks, shadow RAM, ULA palette, 6845, VIA timers and the OS IRQ entry, keyboard, OS stubs. |
| [`common/simc64.py`](common/simc64.py) | A C64 for headless tests (PAL or NTSC frame timing, a PRG and VICE labels loaded, keys and joystick held for chosen frames). |
| [`common/toolcfg.py`](common/toolcfg.py) | Tool names for Python build scripts: environment, else the port's `tools.cfg`, else PATH. |
| [`common/soundmap.py`](common/soundmap.py) | SN76489 <-> SID numbers and tables (clocks, frequency conversion). |
| [`common/palette.py`](common/palette.py), [`common/modes.py`](common/modes.py) | BBC 8 <-> C64 16 colour maps; MODE <-> VIC-II helpers and pixel packing. |
| [`common/shot.py`](common/shot.py), [`common/c64shot.py`](common/c64shot.py) | Screen memory -> PNG, BBC and C64. |
| [`common/shotcmp.py`](common/shotcmp.py) | Compares an emulator's screen with the last good one (exactly, or allowing a number of moved star dots) and writes a diff picture; used by `vice_check.py` and `beebjit_check.py`. |
| [`common/tass2ca65.py`](common/tass2ca65.py) | Translator from 64tass source (mwenge's Llamasoft disassemblies) to ca65, in the pds2ca65 unit layout, so `c64-on-bbc/translate` and `pds_link.py` take it. `--check` compares the linked image with 64tass's PRGs: Iridis Alpha's three parts come out byte for byte. |
| [`common/beebasm2ca65.py`](common/beebasm2ca65.py) | Translator from beebasm source to ca65 (Galaforce 2's and CrazeeRider's, merged). Both games' whole BBC builds, translated, assemble to the same bytes as beebasm's. |
| [`common/levelselect.py`](common/levelselect.py) | Start a game at any level. |
| [`common/asm/bbc_mode2_text.s`](common/asm/bbc_mode2_text.s) | ca65: text on a BBC MODE 2 shadow screen in the port's own font, no OS text (from the Populous port). |
| [`common/asm/bbc_mode2_ptext.s`](common/asm/bbc_mode2_ptext.s) | ca65: the same with a proportional font (pixel positions, glyph widths; each glyph clears its columns so text drawn over text of the same width replaces it). |
| [`common/pds2ca65/`](common/pds2ca65/) | Translator from PDS (P.D.Systems 6502 cross assembler) source to ca65, and its linker. Has its own README and tests. |
| [`bbc/dfs.py`](bbc/dfs.py) | BBC DFS `.ssd` / double-sided `.dsd` writer (catalogue in the order DFS expects), placing files on the two sides within DFS's limits (31 files, 800 sectors a side), and a reader for tests.  From a Makefile: `dfs.py OUT.ssd --title T --boot N NAME=PATH@LOAD[@EXEC] ...`. |
| [`bbc/disc.py`](bbc/disc.py) | BBC disc builder driven by a small description in the port (files, load addresses, sides, loader steps): places files on one or two sides, assembles the shared loader for each step list, writes the `.ssd` / `.dsd`, and the name tables a game reads. |
| [`bbc/loader.s`](bbc/loader.s) | The shared boot / level loader (ca65, assembled by `disc.py`): OS commands (`*LOAD`, `*SRLOAD`, `*RUN`), LZ4 unpack into RAM or a sideways bank, copy a picture to the shadow screen, call into a bank, start. |
| [`bbc/disctest.py`](bbc/disctest.py) | Disc tests: catalogue checks (limits, order, boot option, files) and a Master model with a stand-in OS that runs a loader against the files read back from the image. |
| [`bbc/beebjit_check.py`](bbc/beebjit_check.py) | Boots a port's disc in beebjit with no window (a headless build; its ROMs stay beside it), drives it from a short script (`at SECONDS`, `key NAME SECONDS`, `shot NAME`) by emulated time, and compares each screen with the last good run's. The BBC side of `c64/vice_check.py`: the whole machine and the disc, not the simulator. `check_ports.py --beebjit` runs each port's own `checks/boot.bbj`. |
| [`bbc/beebjit_prof.py`](bbc/beebjit_prof.py) | Where a BBC port spends its time: runs a `beebjit_check` script to the moment to measure, then samples the PC and the sideways bank N times and counts the samples by ld65 label (`--labels FILE@BANK`). |
| [`bbc/lz4pack.py`](bbc/lz4pack.py) | LZ4 block compressor / reference decompressor for the loader's `unpack` step. `lz4pack.py -o OUT [--skip N] [--inc INC] FILE` packs a file (`--skip 2`: a PRG's load address; `--inc`: its sizes for `c64/sfx.s`). |
| [`bbc/lz4unpack.inc`](bbc/lz4unpack.inc) | The 6502 LZ4 block decompressor itself (ca65), as the loader includes it; a port that unpacks for itself includes it too (`-I` rad-tools/bbc), with an optional `HOOK` macro run between tokens. |
| [`bbc/osload.inc`](bbc/osload.inc) | ca65: calling OSFILE from a BBC Master program that has taken the machine over (OS zero page and chip settings swapped back in around the call, shadow-RAM staging) and copying the loaded file into a sideways RAM bank. From the Alien 3 port. |
| [`bbc/detok.py`](bbc/detok.py) | BBC BASIC detokeniser (lists a tokenised program; used to read the originals' front ends). |
| [`c64/`](c64/) | `target.py` (the Target description), `timing.s` / `timing.py` (PAL / NTSC detection and 50 Hz pacing), `sid.s` / `sidtab.py` (SID driver, frequency tables, tune builder), `bbcsnd.s` / `bbcsnd.py` (BBC SOUND / ENVELOPE queues on the SID, for BASIC type-ins), `bbcgfx.py` (BBC MODE 1 / 2 pictures and sprites to C64 bitmaps and sprites), `d64.py` / `prg.py` (.d64 and PRG writers), `loader/kload.s` (KERNAL loader), `sfx.s` / `sfx.cfg` (a self-unpacking PRG). See its README. |
| [`c64-on-bbc/`](c64-on-bbc/) | Running original C64 game logic on the BBC: translate and patch (`translate.py`, `zpmap.py`, `c64.py`), the 6502 hardware layer (`hal/`: chip block, input, tick, SID -> SN), and test support (`sim/`: `logicsim`, `equiv`, `chain`). From Alien 3 and Altered Beast. See its README and HAL.md. |
| [`docs/`](docs/) | `PORTING-NOTES.md` (what the ports learned) and `RELEASE-CHECKLIST.md` (what `make check-release` checks, and the rest by hand). |
| [`templates/new-port.py`](templates/new-port.py) | Makes a new port from `templates/bbc2c64` or `templates/c642bbc`, with its stand-ins and `tools/radtools.py`. |

A port finds this folder through `RAD_TOOLS`: set in the environment, else `RAD_TOOLS=/path/to/rad-tools` in the port's `tools.cfg` (one setting for its Makefile and its Python scripts; each port's `tools.cfg.tmpl` shows it), else a `tools/rad-tools` (or `rad-tools`) folder beside any folder above the port.
Without it, `make release` says so and every other target still works.

## Using mk/port.mk

```make
-include tools.cfg
tilde = $(patsubst ~%,$(HOME)%,$(1))
RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))
RELEASE_NAME := MyPort-C64          # first line of VERSION.txt
RELEASE_ZIPS  = $(ZIP)              # the zips a release ships
-include $(RAD_TOOLS)/mk/port.mk
ifndef RAD_PORT_MK
release publish check-release:
	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
endif
```

Needs `CHANGELOG.md` with a `## vX.Y.Z` section per release, `build/` (or wherever the build goes) in `.gitignore`, `git`, `zip`, and `gh` (logged in) for `publish`.
`release` refuses a tree with uncommitted changes **or untracked files**; `publish` builds first and tags only after the build worked; `DRY=1` previews.
Optional variables: `RELEASE_BUILD_CMD` (how the zips are built; ports that isolate their release build set it), `RELEASE_DIR`, `RELEASE_ZIPCMD`, `CHANGELOG`.

## Using the BBC pieces

Python: `radtools.use('bbc'); import dfs` (or `sys.path.insert(0, '<rad-tools>/bbc')`) - `dfs.build_ssd`, `dfs.build_dsd(side0, side2, ...)`, `dfs.place(fixed, files, first=)`, `dfs.dfs_path(side, name)` (`:2.NAME` + RETURN), `dfs.read_image(path)`.

Assembler: see the parameter list at the top of `osload.inc` (a port defines six `OSL_*` symbols, then expands `OSLOAD_VARS`, `OSLOAD_RESIDENT` (below $3000), `OSLOAD_SAVE`, `OSLOAD_LOAD` in the segments it chooses). The Alien 3 port's `bbc/osparams.inc` is a worked example. The level-loading policy (which files, in which bank) stays in the port.

### Building a disc from a port

```python
import disc                                   # via the port's stand-in (make_shim.py bbc/disc.py tools/disc.py)
d = disc.Disc('MYGAME', boot_option=2, sides=2)      # qualify='never' | 'other' (':2.' only) | 'always'
d.add('GAME', data, load=0x8000)                     # side=0 / 2 pins it; data may be f(disc) called once the files are placed
d.loader('!BOOT', [('load', 'PIC', 0x3000), ('shadow',), ('srload', 'GFX', 5), ('call', 0x8003, 4)],
         org=0x0900, start=0x8000, start_bank=4, mode=130, cursor_off=True, buf=0x0B00)
open('GAME.dsd', 'wb').write(d.build())
```

The loader steps and every option are listed at the top of `bbc/disc.py`; `tests/test_disc.py` is a worked example of each.
`disctest.py` checks the result headless (`Image`, `check_catalogue`, `Master.run_loader`). Needs ca65/ld65 (`CC65_HOME` in the environment, else in `tools.cfg`, else `ca65` / `ld65` from PATH).

## Using the Python modules from a port

A port keeps a small stand-in file with the module's old name (`tools/sim6502.py`, `make_bbc_ssd.py`, `detok.py`, `toolcfg.py`) so its
scripts' `import sim6502` still work. The stand-in finds rad-tools the same way as above and loads the real module.
Make one with `make_shim.py REL OUT [EXTRA]` (e.g. `make_shim.py common/sim6502.py tools/sim6502.py "CPU = PlatformCPU"` for a port whose tests
use the memory models); `make_shim.py --refresh tools` rewrites them after a module moves. Fix the module here, not in a port.
Scripts that need a path inside rad-tools (the translator, an `.inc`) import the port's `tools/radtools.py` (`make_shim.py --bootstrap`) and use
`radtools.RAD` / `radtools.path(...)`, e.g. `radtools.path('common', 'pds2ca65', 'pds2ca65.py')`.

## Tests

```
tests/test_release.sh                     release.mk in a throwaway git repo with a local remote and a stub gh
tests/test_common.py                      common/: palette, modes, shots, soundmap, the C64 machine, level select, OS stubs
tests/test_c64.py                         c64/ (needs ca65 / ld65; checks .d64 files with c1541 when installed)
tests/test_pack.py                        pack/ and bbc/lz4pack.py: every compressor decodes back (lzsa2 when lzsa is installed)
tests/test_dfs.py                         the disc writer, reader and file placement
tests/test_disc.py                        the disc builder and the shared loader (needs ca65 / ld65)
tests/test_templates.py                   new-port.py makes each template, which builds and passes its tests; the kit's includes by name (needs make, ca65 / ld65)
tests/test_sim6502.py                     the simulator, PlatformCPU, and the port stand-ins
c64-on-bbc/tests/test_c64_on_bbc.py       c64-on-bbc/ (needs ca65 / ld65)
common/pds2ca65/tests/test_pds2ca65.py    the translator
tests/test_beebasm2ca65.py                the beebasm -> ca65 translator (bytes checked against beebasm's when ca65 is installed)
tests/test_tass2ca65.py                   the 64tass -> ca65 translator (bytes checked when ca65 is installed)
```

## Licence

`bbc/dfs.py` and `bbc/osload.inc` carry GPL-3.0-only headers (`dfs.py` follows b-em's `makedfs.py`). `release.mk` and the tests have no licence header yet.
