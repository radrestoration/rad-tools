# rad-tools

Shared build tools for the Rad Restoration retro ports.

## Layout

| | |
|---|---|
| [`common/`](common/) | For both directions of a BBC <-> C64 port: `palette.py` (BBC 8 <-> C64 16 colour maps), `modes.py` (MODE <-> VIC-II helpers, pixel packing), `soundmap.py` (SN76489 <-> SID numbers and tables), `shot.py` + `c64shot.py` (screen -> PNG for both machines), `sim6502.py` (the CPU; PlatformCPU), `simbbc.py` (BBC Master model, OS stubs), `simc64.py` (C64 test machine: raster IRQ, CIA, KERNAL), `levelselect.py` (start at any level), `toolcfg.py` (tool names: environment, tools.cfg, PATH), `asm/` (6502 routines: the BBC MODE 2 text routine from Populous), `pds2ca65/` (PDS -> ca65 translator). Tests: `tests/test_common.py`. |
| [`c64/`](c64/) | The kit for BBC-to-C64 ports behind `target.py`: PAL/NTSC timing (`timing.s`, `timing.py`), a SID driver (`sid.s`, `sidtab.py`), `.d64` / PRG writers, the KERNAL loader. See its README. Tests: `tests/test_c64.py`. |
| [`bbc/`](bbc/) | For C64-to-BBC ports: disc builder and loader (`disc.py`, `loader.s`, `disctest.py`), OS-call code (`osload.inc`), DFS writer. |
| [`c64-on-bbc/`](c64-on-bbc/) | Running original C64 logic on the BBC: translate and patch, the 6502 hardware layer, test support. |
| [`mk/port.mk`](mk/port.mk), [`release.mk`](release.mk) | The Makefile plumbing: finding rad-tools, `make release` / `publish` / `check-release`. |
| [`docs/`](docs/) | [`RELEASE-CHECKLIST.md`](docs/RELEASE-CHECKLIST.md), [`PORTING-NOTES.md`](docs/PORTING-NOTES.md) (lessons for each direction). |
| [`templates/`](templates/) | Starters for a new port: `bbc2c64`, `c642bbc` (`new-port.py` makes one: wired to the kit, with release.mk, tests, NOTES.md, the README layout). |
| `sim/sim6502.py`, `c64-on-bbc/sim/bbcos.py`, `c64-on-bbc/snd.py`, `pds2ca65` | Symlinks to the moved files in `common/`, so ports and stand-ins that name the old paths keep working. |

`make_shim.py --refresh tools` rewrites a port's stand-ins after a module moves.  Every port finds rad-tools the same way: Python through its generated `tools/radtools.py` (`make_shim.py --bootstrap`) and stand-ins, Make through the snippet at the top of
`mk/port.mk`: `RAD_TOOLS` in the environment or `tools.cfg`, else a `tools/rad-tools` (or `rad-tools`) folder beside any folder above the port.  No path to it is written in a port.

## Files

| | |
|---|---|
| [`release.mk`](release.mk) | `make release` and `make publish TAG=vX.Y.Z` for a port's GitHub releases. Include it from the port's Makefile (variables are listed at the top of the file). |
| [`bbc/dfs.py`](bbc/dfs.py) | BBC DFS `.ssd` / double-sided `.dsd` writer (catalogue in the order DFS expects), placing files on the two sides within DFS's limits (31 files, 800 sectors a side), and a reader for tests. |
| [`bbc/disc.py`](bbc/disc.py) | BBC disc builder driven by a small description in the port (files, load addresses, sides, loader steps): places files on one or two sides, assembles the shared loader for each step list, writes the `.ssd` / `.dsd`, and the name tables a game reads. |
| [`bbc/loader.s`](bbc/loader.s) | The shared boot / level loader (ca65, assembled by `disc.py`): OS commands (`*LOAD`, `*SRLOAD`, `*RUN`), LZ4 unpack into RAM or a sideways bank, copy a picture to the shadow screen, call into a bank, start. |
| [`bbc/disctest.py`](bbc/disctest.py) | Disc tests: catalogue checks (limits, order, boot option, files) and a Master model with a stand-in OS that runs a loader against the files read back from the image. |
| [`bbc/lz4pack.py`](bbc/lz4pack.py) | LZ4 block compressor / reference decompressor for the loader's `unpack` step. |
| [`c64-on-bbc/`](c64-on-bbc/) | Running original C64 game logic on the BBC: translate and patch (`translate.py`, `zpmap.py`, `c64.py`), the 6502 hardware layer (`hal/`: chip block, input, tick, SID -> SN), and sim6502 test support (`sim/`: Master models, `logicsim`, `equiv`, `chain`). From Alien 3 and Altered Beast. See its README and HAL.md. |
| [`bbc/osload.inc`](bbc/osload.inc) | ca65: calling OSFILE from a BBC Master program that has taken the machine over (OS zero page and chip settings swapped back in around the call, shadow-RAM staging) and copying the loaded file into a sideways RAM bank. From the Alien 3 port. |

| [`bbc/detok.py`](bbc/detok.py) | BBC BASIC detokeniser (lists a tokenised program; used to read the originals' front ends). |
| [`sim/sim6502.py`](sim/sim6502.py) | Headless NMOS 6502 interpreter for tests (documented opcodes, cycle counts, traps, write hooks, sideways-RAM banks). `PlatformCPU` adds the C64 (all-RAM, KERNAL, keyboard, jiffy) and BBC Master (shadow RAM) memory models. |
| [`util/toolcfg.py`](util/toolcfg.py) | Tool names for Python build scripts: environment, else the port's `tools.cfg`, else PATH. |
| [`pds2ca65/`](pds2ca65/) | Translator from PDS (P.D.Systems 6502 cross assembler) source to ca65, and its linker. Has its own README and tests. |
| [`make_shim.py`](make_shim.py) | Writes a port's stand-in module (see below). |

A port finds this folder through `RAD_TOOLS`: set in the environment, else `RAD_TOOLS=/path/to/rad-tools` in the port's `tools.cfg` (one setting for its Makefile and its Python scripts; each port's `tools.cfg.tmpl` shows it), else `~/retro/tools/rad-tools`, beside the ports folder.
Without it, `make release` says so and every other target still works.

## Using release.mk

```make
RELEASE_NAME := MyPort-C64          # first line of VERSION.txt
RELEASE_ZIPS := $(ZIP)              # the zips a release ships
RAD_TOOLS ?= ../../tools/rad-tools
-include $(RAD_TOOLS)/release.mk
ifeq ($(wildcard $(RAD_TOOLS)/release.mk),)
release publish:
	@echo "$@: needs the rad-tools folder in ~/retro/tools (or RAD_TOOLS=/path/to/rad-tools)" >&2; exit 1
endif
```

Needs `CHANGELOG.md` with a `## vX.Y.Z` section per release, `build/` (or wherever the build goes) in `.gitignore`, `git`, `zip`, and `gh` (logged in) for `publish`.
`release` refuses a tree with uncommitted changes **or untracked files**; `publish` builds first and tags only after the build worked; `DRY=1` previews.
Optional variables: `RELEASE_BUILD_CMD` (how the zips are built; ports that isolate their release build set it), `RELEASE_DIR`, `RELEASE_ZIPCMD`, `CHANGELOG`.

## Using the BBC pieces

Python: `sys.path.insert(0, '<rad-tools>/bbc'); import dfs` - `dfs.build_ssd`, `dfs.build_dsd(side0, side2, ...)`, `dfs.place(fixed, files, first=)`, `dfs.dfs_path(side, name)` (`:2.NAME` + RETURN), `dfs.read_image(path)`.

Assembler: see the parameter list at the top of `osload.inc` (a port defines six `OSL_*` symbols, then expands `OSLOAD_VARS`, `OSLOAD_RESIDENT` (below $3000), `OSLOAD_SAVE`, `OSLOAD_LOAD` in the segments it chooses). `ports/alien3/bbc/osparams.inc` is a worked example. The level-loading policy (which files, in which bank) stays in the port.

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
`disctest.py` checks the result headless (`Image`, `check_catalogue`, `Master.run_loader`). Needs ca65/ld65 (`CC65_HOME`, else `tools.cfg`, else `~/retro/emulators/cc65`).

## Using the Python modules from a port

A port keeps a small stand-in file with the module's old name (`tools/sim6502.py`, `make_bbc_ssd.py`, `detok.py`, `toolcfg.py`) so its
scripts' `import sim6502` still work. The stand-in finds rad-tools (`RAD_TOOLS`, else a `tools/rad-tools` beside any folder above it)
and loads the real module. Make one with `make_shim.py REL OUT [EXTRA]`; EXTRA is a line added at the end, e.g. `CPU = PlatformCPU` for
a port whose tests use the memory models. Fix the module here, not in a port. Ports that run the translator use
`~/retro/tools/rad-tools/pds2ca65` directly (a symlink at `~/retro/tools/pds2ca65` keeps old paths working).

## Tests

```
tests/test_release.sh     release.mk in a throwaway git repo with a local remote and a stub gh
tests/test_dfs.py         the disc writer, reader and file placement
tests/test_sim6502.py     the simulator, PlatformCPU, and the port stand-ins
pds2ca65/tests/           the translator
```

## Licence

`bbc/dfs.py` and `bbc/osload.inc` carry GPL-3.0-only headers (`dfs.py` follows b-em's `makedfs.py`). `release.mk` and the tests have no licence header yet.
