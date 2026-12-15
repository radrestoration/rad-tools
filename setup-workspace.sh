#!/bin/bash
# Prepares a new Linux workspace (Ubuntu or Debian, a cloud container included) to build every port in ports.cfg and boot-check it
# headless: cc65, VICE (x64sc, c1541) and its ROMs, Xvfb, beebasm, beebjit (headless build, its ROMs beside it), SjASMPlus, LZSA,
# Python with Pillow.
#
#   ./setup-workspace.sh [--clone [DIR]]
#
# Everything comes from its own project:
#   apt                  build tools, cc65 (gathered for CC65_HOME in RAD_SRC/cc65-home), vice, xvfb, python3-pil
#   github.com           stardot/beebasm, scarybeasts/beebjit (roms/ come in its repository), z00m128/sjasmplus, emmanuel-marty/lzsa,
#                        each at the commit below, built in RAD_SRC (default ~/src) and linked into RAD_BIN (default ~/.local/bin)
#   sourceforge.net      VICE's source release, for the C64 and 1541 ROMs that Debian's vice package leaves out; they go to
#                        ~/.local/share/vice/C64 and DRIVES, where x64sc looks for them
# No ROM, game file or screenshot is put in rad-tools: it is public.
#
# --clone [DIR]: also clone every port in ports.cfg from github.com/radrestoration into DIR (default: the folder rad-tools is in, where
# the ports find it as ../rad-tools and check_ports.py looks), skipping those already there.  A private repository needs access: in a
# Claude cloud session, attach it to the session first.  The ones that can't be cloned are listed at the end.
#
# Run it again at any time: what is already there is left alone.  Then:
#   ./check_ports.py --fetch --vice --beebjit      fetch the public sources ports need (upstream/), build every port, boot the checks
#
# Screens are compared exactly, so the last good screens hold for one emulator version: VICE 3.7.1 (Ubuntu 24.04's package) and the
# beebjit commit below.  On another version, run once with --save and check the pictures.
set -euo pipefail

RAD=$(cd "$(dirname "$0")" && pwd)
SRC=${RAD_SRC:-$HOME/src}
BIN=${RAD_BIN:-$HOME/.local/bin}
VICE_VERSION=3.7.1
BEEBASM=121f588b8e7c1c9789b6e5fc2feb73c79aef36fd     # 2026-11-27
BEEBJIT=80ed51d4a865bc48700af5a817f100fd989896d7     # 2026-12-11
SJASMPLUS=12c8bd573c92e8206c65bd17082d5dfe7af3c439   # 2026-12-05 (v1.24.1)
LZSA=15ee2dfe118eeb8f7683ca44f64821c3a61ca1e5        # 2023-02-27 (1.4.1)

clone=""
case "${1:-}" in
  --clone) clone=${2:-$(dirname "$RAD")} ;;
  "") ;;
  *) echo "usage: $0 [--clone [DIR]]" >&2; exit 2 ;;
esac

say() { printf '%s\n' "== $*"; }
sudo=""; [ "$(id -u)" = 0 ] || sudo=sudo

say "packages"
$sudo apt-get update -qq
$sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential git make cmake curl ca-certificates zip unzip \
    python3 python3-pil cc65 vice xvfb xauth >/dev/null

mkdir -p "$SRC" "$BIN"

# The ports' Makefiles take cc65 from CC65_HOME as one folder: bin/ca65 (bards-tale) and lib/c64.lib (crazeerider).  The apt package
# splits it between /usr/bin and /usr/share/cc65, so make one folder of links that has both.
CC65=$SRC/cc65-home
mkdir -p "$CC65/bin"
for t in ca65 ld65 cl65 cc65 ar65 da65 od65 co65 grc65 sim65; do [ -e /usr/bin/$t ] && ln -sfn /usr/bin/$t "$CC65/bin/$t"; done
for d in asminc cfg include lib target; do [ -e /usr/share/cc65/$d ] && ln -sfn /usr/share/cc65/$d "$CC65/$d"; done

# fetch NAME URL COMMIT: one commit of a repository into $SRC/NAME (submodules too)
fetch() {
    local d=$SRC/$1
    if [ "$(git -C "$d" rev-parse HEAD 2>/dev/null)" = "$3" ]; then return; fi
    rm -rf "${SRC:?}/${1:?}"; git init -q "$d"
    git -C "$d" remote add origin "$2"
    git -C "$d" fetch -q --depth 1 origin "$3"
    git -C "$d" checkout -q FETCH_HEAD
    git -C "$d" submodule -q update --init --depth 1
}

say "beebasm";   fetch beebasm https://github.com/stardot/beebasm "$BEEBASM"
[ -x "$SRC/beebasm/beebasm" ] || make -s -C "$SRC/beebasm/src" code -j"$(nproc)"
say "beebjit";   fetch beebjit https://github.com/scarybeasts/beebjit "$BEEBJIT"
[ -x "$SRC/beebjit/beebjit" ] || (cd "$SRC/beebjit" && ./build_headless_opt.sh)
say "SjASMPlus"; fetch sjasmplus https://github.com/z00m128/sjasmplus "$SJASMPLUS"
[ -x "$SRC/sjasmplus/sjasmplus" ] || make -s -C "$SRC/sjasmplus" -j"$(nproc)"
say "LZSA";      fetch lzsa https://github.com/emmanuel-marty/lzsa "$LZSA"
[ -x "$SRC/lzsa/lzsa" ] || make -s -C "$SRC/lzsa" -j"$(nproc)"
# beebjit reads roms/ beside the real file: bbc/beebjit_check.py follows the link
ln -sf "$SRC/beebasm/beebasm" "$SRC/beebjit/beebjit" "$SRC/sjasmplus/sjasmplus" "$SRC/lzsa/lzsa" "$BIN/"

say "VICE ROMs"
VROM=${XDG_DATA_HOME:-$HOME/.local/share}/vice
if [ ! -f "$VROM/C64/kernal-901227-03.bin" ] || [ ! -f "$VROM/DRIVES/dos1541-325302-01+901229-05.bin" ]; then
    t=$(mktemp -d)
    curl -sSfL -o "$t/vice.tar.gz" "https://downloads.sourceforge.net/project/vice-emu/releases/vice-$VICE_VERSION.tar.gz"
    tar xzf "$t/vice.tar.gz" -C "$t" "vice-$VICE_VERSION/data/C64" "vice-$VICE_VERSION/data/DRIVES"
    for m in C64 DRIVES; do mkdir -p "$VROM/$m"; cp "$t/vice-$VICE_VERSION/data/$m/"*.bin "$VROM/$m/"; done
    rm -rf "$t"
fi

failed=()
if [ -n "$clone" ]; then
    say "ports into $clone"
    mkdir -p "$clone"
    for p in $(sed -n 's/^\[\(.*\)\]$/\1/p' "$RAD/ports.cfg"); do
        if [ -e "$clone/$p/.git" ]; then echo "$p: there"; continue; fi
        if git clone -q https://github.com/radrestoration/"$p" "$clone/$p" 2>/dev/null; then echo "$p: cloned"
        else failed+=("$p"); fi
    done
fi

say "check"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "add $BIN to PATH:  export PATH=\"$BIN:\$PATH\"" ;; esac
for t in ca65 ld65 c1541 x64sc xvfb-run; do command -v "$t" >/dev/null || echo "$t: not on the PATH"; done
for t in beebasm beebjit sjasmplus lzsa; do [ -x "$BIN/$t" ] || echo "$t: not built"; done
python3 -c 'import PIL' 2>/dev/null || echo "python3: no Pillow"
[ ${#failed[@]} = 0 ] || echo "not cloned (no access, or not there): ${failed[*]}"
[ "${CC65_HOME:-}" = "$CC65" ] || echo "for cc65 as the ports' Makefiles look for it:  export CC65_HOME=\"$CC65\""
echo "ready: $RAD/check_ports.py --fetch --vice --beebjit"
