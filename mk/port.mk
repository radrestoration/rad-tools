# Shared Makefile pieces for the ports.  A port's Makefile finds rad-tools, includes this, and sets its release variables (see release.mk):
#
#     -include tools.cfg
#     tilde = $(patsubst ~%,$(HOME)%,$(1))
#     RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
#     override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))
#     RELEASE_NAME := MyPort-C64
#     RELEASE_ZIPS  = $(ZIP)
#     -include $(RAD_TOOLS)/mk/port.mk
#     ifndef RAD_PORT_MK
#     release publish check-release:
#     	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
#     endif
#
# That is the whole of the rad-tools plumbing: the same search the Python stand-ins do (RAD_TOOLS in the environment or tools.cfg, else a tools/rad-tools or rad-tools
# folder beside any folder above), so no port has a path to rad-tools in it.  Everything else of this file is `make release`, `make publish`, `make check-release`.
RAD_PORT_MK := 1
tilde ?= $(patsubst ~%,$(HOME)%,$(1))
include $(RAD_TOOLS)/release.mk

# Tools of the kit for a port's recipes (rad-tools is found by then, so no recipe names a path to it):
#   $(RAD_D64) OUT "name,id" FILE NAME [FILE NAME ...]     c64/d64.py: the .d64 that `c1541 -format "name,id" d64 OUT -write FILE NAME ...` writes, byte for byte
#   $(RAD_C64)                                              the c64/ folder, for `--asm-include-dir $(RAD_C64)` and `.include "timing.s"` (ca65 looks for an
#                                                           .include given as a full path beside the source, so name the folder this way)
RAD_PYTHON ?= $(or $(PYTHON),python3)
RAD_D64 = $(RAD_PYTHON) $(RAD_TOOLS)/c64/d64.py
RAD_C64 = $(RAD_TOOLS)/c64

# `make help` lines for a port to print:   @printf '%b\n' "$(RELEASE_HELP)"
RELEASE_HELP = make release    the zip(s) named with the version (git describe) + SHA256SUMS -> build/release/ (committed tree only)\nmake publish TAG=vX.Y.Z  tag, push the tag, GitHub release (gh); notes = that section of CHANGELOG.md; DRY=1 to preview\nmake check-release       the mechanical part of docs/RELEASE-CHECKLIST.md (changelog, README, screenshots, clean tree, remote)
