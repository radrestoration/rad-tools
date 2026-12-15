# @TITLE@ - BBC Micro original and C64 port.   `make help` lists the targets.   (from rad-tools/templates/bbc2c64)
#
# src/   the C64 port (ca65 / ld65), built into build/c64;  put the BBC original, if you have its source, in bbc/ and read from it
# tools/ build tools and test helpers; the shared modules are stand-ins that find rad-tools (RAD_TOOLS in tools.cfg, or a tools/rad-tools folder beside the ports)
# tests/ headless tests on rad-tools' C64 machine (no emulator)
-include tools.cfg
tilde = $(patsubst ~%,$(HOME)%,$(1))
ifneq ($(strip $(CC65_HOME)),)
CC65_HOME := $(call tilde,$(CC65_HOME))
export CC65_HOME
CA65 ?= $(CC65_HOME)/bin/ca65
LD65 ?= $(CC65_HOME)/bin/ld65
endif
CA65   ?= ca65
LD65   ?= ld65
override CA65 := $(call tilde,$(CA65))
override LD65 := $(call tilde,$(LD65))
PYTHON ?= python3
X64SC  ?= x64sc
RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))

B   := build/c64
PRG := $(B)/game.prg
D64 := $(B)/game.d64
ZIP := $(B)/@ZIPNAME@-C64.zip
OBJS := $(B)/main.o $(B)/timing.o

.PHONY: all help c64 d64 zip run test clean
all: d64

help:
	@echo "make c64        $(PRG)"
	@echo "make d64        $(D64): the 1541 disk image (rad-tools c64/d64.py)"
	@echo "make zip        $(ZIP): the disk image, the game-only PRG and README.md"
	@echo "make run        start it in VICE (make run MODEL=ntsc for NTSC)"
	@echo "make test       the headless tests (tests/)"
	@printf '%b\n' "$(RELEASE_HELP)"
	@echo "make clean      remove build/"

c64: $(PRG)
$(PRG): $(OBJS) src/c64.cfg
	$(LD65) -C src/c64.cfg -m $(B)/game.map -Ln $(B)/game.lbl -o $@ $(OBJS)

$(B)/%.o: src/%.s
	@mkdir -p $(B)
	$(CA65) -g -I src -o $@ $<
# the kit: rad-tools c64/timing.s (PAL / NTSC detection and the 50 Hz pacing); add sid.s, loader/kload.s ... the same way
$(B)/timing.o: $(RAD_TOOLS)/c64/timing.s
	@mkdir -p $(B)
	$(CA65) -g -o $@ $<

d64: $(D64)
$(D64): $(PRG) tools/make_d64.py
	$(PYTHON) -I tools/make_d64.py $(PRG) $@ "@TITLE@"

zip: $(ZIP)
$(ZIP): $(PRG) $(D64) README.md
	@d=$$(mktemp -d $(B)/zip.XXXXXX) && cp $(D64) $$d/@ZIPNAME@-C64.d64 && cp $(PRG) $$d/@ZIPNAME@-C64-game-only.prg && cp README.md $$d/ && \
	  (cd $$d && zip -q new.zip @ZIPNAME@-C64.d64 @ZIPNAME@-C64-game-only.prg README.md) && mv -f $$d/new.zip $@
	@unzip -l $@

run: $(D64)
	$(X64SC) $(if $(filter ntsc,$(MODEL)),-ntsc,-pal) -autostart $(D64)

test: $(PRG)
	$(PYTHON) -I tests/test_smoke.py $(B)

# --- releases: rad-tools release.mk (make release, make publish TAG=vX.Y.Z, make check-release) ---
RELEASE_NAME := @ZIPNAME@-C64
RELEASE_ZIPS  = $(ZIP)
RELEASE_BUILD_CMD = $(MAKE) -B zip
-include $(RAD_TOOLS)/mk/port.mk
ifndef RAD_PORT_MK
release publish check-release:
	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
endif

clean:
	rm -rf build
