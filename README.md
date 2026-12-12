# rad-tools

Shared build tools for the Rad Restoration retro ports.

| | |
|---|---|
| [`release.mk`](release.mk) | `make release` and `make publish TAG=vX.Y.Z` for a port's GitHub releases. Include it from the port's Makefile (variables are listed at the top of the file). |
| [`bbc/dfs.py`](bbc/dfs.py) | BBC DFS `.ssd` / double-sided `.dsd` writer (catalogue in the order DFS expects), placing files on the two sides within DFS's limits (31 files, 800 sectors a side), and a reader for tests. |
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
