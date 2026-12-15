#!/usr/bin/env python3
"""common/tass2ca65.py: a small 64tass source, translated, assembled and linked (with ca65 installed), against the bytes 64tass makes of it."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'common'))
import tass2ca65 as t

SRC = """; a 64tass source in the style of mwenge's disassemblies
*=$1000
Start   LDA #<Table+1
        LDX #>Table+1        ; 64tass: > of the whole expression
        STA zpVar
        STA Patch
Patch   =*+1
        LDA $1234
        JMP Start
        .include "data.asm"
zpVar = $FB
"""
DATA = """Table
        .BYTE $01,$02
        .FILL 2,$EA
        .enc "screen"
        .cdef "AZ", $01
        .TEXT "AZ"
*=$0FF0
        .BYTE $FF
"""
# what 64tass makes: Table is at $100F, so #<Table+1 and #>Table+1 are $10 and $10
WANT = {0x1000: bytes.fromhex('A9 10 A2 10 85 FB 8D 0A 10 AD 34 12 4C 00 10 01 02 EA EA 01 1A'), 0x0FF0: b'\xFF'}


def main():
    d = tempfile.mkdtemp()
    try:
        open(os.path.join(d, 'main.asm'), 'w').write(SRC); open(os.path.join(d, 'data.asm'), 'w').write(DATA)
        tr = t.Tass(os.path.join(d, 'main.asm')); tr.file(os.path.join(d, 'main.asm')); t.write_unit(tr, d, 'u')
        s = open(os.path.join(d, 'u.s'), encoding='latin-1').read()
        assert 'zpVar = $FB' in s.split('.segment')[0], 'a zero-page constant defined late goes to the top'
        assert '<(Table+1)' in s and '>(Table+1)' in s, 'low/high byte of the whole expression'
        assert len(tr.segments) == 2, tr.segments
        if not shutil.which('ca65'):
            print('OK (no ca65: translation only)'); return
        subprocess.run(['ca65', '-o', os.path.join(d, 'u.o'), os.path.join(d, 'u.s')], check=True)
        subprocess.run(['ld65', '-C', os.path.join(d, 'u.cfg'), '-o', os.path.join(d, 'none'), os.path.join(d, 'u.o')], check=True, cwd=d)
        for seg, (a, want) in zip(tr.segments, sorted(WANT.items(), key=lambda kv: kv[0] != 0x1000)):
            got = open(os.path.join(d, seg + '.bin'), 'rb').read()   # one segment's bytes, from its .org
            assert got == want, (seg, got.hex(), want.hex())
        print('OK')
    finally:
        shutil.rmtree(d)


main()
