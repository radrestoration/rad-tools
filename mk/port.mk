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

# `make help` lines for a port to print:   @printf '%b\n' "$(RELEASE_HELP)"
RELEASE_HELP = make release    the zip(s) named with the version (git describe) + SHA256SUMS -> build/release/ (committed tree only)\nmake publish TAG=vX.Y.Z  tag, push the tag, GitHub release (gh); notes = that section of CHANGELOG.md; DRY=1 to preview\nmake check-release       the mechanical part of docs/RELEASE-CHECKLIST.md (changelog, README, screenshots, clean tree, remote)
