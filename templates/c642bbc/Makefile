# @TITLE@ - C64 original and BBC Micro Master port.   `make help` lists the targets.   (from rad-tools/templates/c642bbc)
#
# upstream/  the C64 original's source (not shipped; see NOTES.md)
# src/       the BBC port (ca65 / ld65), built into build/
# tools/     build tools and test helpers; disc.py, disctest.py, translate.py ... are stand-ins that find rad-tools (RAD_TOOLS in tools.cfg, or a tools/rad-tools folder
#            beside the ports)
# tests/     headless tests (no emulator)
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
BEM    ?= b-em
RAD_TOOLS ?= $(firstword $(wildcard ../tools/rad-tools ../../tools/rad-tools ../../../tools/rad-tools ../rad-tools))
override RAD_TOOLS := $(call tilde,$(RAD_TOOLS))

B    := build
# the kit's 6502 includes: rad-tools bbc/ (lz4unpack.inc ...) and c64-on-bbc/hal/ (sidsn.s or sid2sn.s, tick.inc ...), so src/ can .include them by name
ASFLAGS := -g -I src -I $(RAD_TOOLS)/bbc -I $(RAD_TOOLS)/c64-on-bbc/hal
GAME := $(B)/GAME
SSD  := $(B)/@ZIPNAME@.ssd
ZIP  := $(B)/@ZIPNAME@-BBC.zip

.PHONY: all help disc zip run test logic clean
all: disc

help:
	@echo "make disc       $(SSD): the Master disc (shared loader and disc builder: rad-tools bbc/disc.py)"
	@echo "make zip        $(ZIP): the disc image and README.md"
	@echo "make run        start it in b-em (Master 128; paths in tools.cfg)"
	@echo "make test       the headless tests (tests/)"
	@echo "make logic      translate the C64 original's logic (rad-tools c64-on-bbc; needs upstream/)"
	@printf '%b\n' "$(RELEASE_HELP)"
	@echo "make clean      remove build/"

$(GAME).bin: src/game.s src/bbc.cfg
	@mkdir -p $(B)
	$(CA65) $(ASFLAGS) -o $(B)/game.o src/game.s
	$(LD65) -C src/bbc.cfg -m $(B)/game.map --dbgfile $(B)/game.dbg -o $@ $(B)/game.o

disc: $(SSD)
$(SSD): $(GAME).bin tools/make_disc.py
	$(PYTHON) -I tools/make_disc.py $(GAME).bin $@

logic:
	$(PYTHON) -I tools/build_logic.py

zip: $(ZIP)
$(ZIP): $(SSD) README.md
	@d=$$(mktemp -d $(B)/zip.XXXXXX) && cp $(SSD) $$d/@ZIPNAME@-BBC.ssd && cp README.md $$d/ && \
	  (cd $$d && zip -q new.zip @ZIPNAME@-BBC.ssd README.md) && mv -f $$d/new.zip $@
	@unzip -l $@

run: $(SSD)
	cd $(call tilde,$(BEM_DIR)) && $(BEM) -m10 -disc $(CURDIR)/$(SSD) -autoboot

test: $(SSD)
	$(PYTHON) -I tests/test_disc.py $(SSD)

# --- releases: rad-tools release.mk (make release, make publish TAG=vX.Y.Z, make check-release) ---
RELEASE_NAME := @ZIPNAME@-BBC
RELEASE_ZIPS  = $(ZIP)
RELEASE_BUILD_CMD = $(MAKE) -B zip
-include $(RAD_TOOLS)/mk/port.mk
ifndef RAD_PORT_MK
release publish check-release:
	@echo "$@: needs rad-tools (RAD_TOOLS=/path/to/rad-tools in tools.cfg, or a tools/rad-tools folder beside the ports)" >&2; exit 1
endif

clean:
	rm -rf build
