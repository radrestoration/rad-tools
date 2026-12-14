#!/usr/bin/env python3
"""common/beebasm2ca65.py: the translations, and (with ca65 installed) the bytes ca65 makes of them against the bytes beebasm makes."""
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'common'))
import beebasm2ca65 as b

SRC = r"""
\ a comment
base = &1900
zp = &70
ORG base
.start  LDA #base MOD 256:LDX #base DIV 256   ; low and high byte
        LDA (zp),Y : STA (zp,X) : STA table+1,X
        EQUB &12 OR &21 AND &0F               \ beebasm: OR binds loosest, so 12 OR (21 AND 0F) = &13
        EQUB 1 + 2 EOR 4 + 8                  \ (1+2) EOR (4+8) = &0F
        EQUB -8, start - start - 2
        EQUW start, &1234
        EQUD &11223344
        EQUB INT(120/16), LO(start), HI(start)
MAPCHAR 'A', 'Z', 1
        EQUS "AZ", 0, "!"
MAPCHAR '!', 100
        EQUS "!"
.table  SKIP 2
FOR i, 0, 2, 1 : EQUB i * 2 : NEXT
FOR i, 3, 1, -1 : EQUB i : NEXT
MACRO TWO n
        EQUB n, n + 1
ENDMACRO
        TWO 7
IF base > &1000
        EQUB 1
ELSE
        EQUB 2
ENDIF
"""
WANT = bytes([0xA9, 0x00, 0xA2, 0x19, 0xB1, 0x70, 0x81, 0x70, 0x9D, 0x00, 0x00,
              0x13, 0x0F, 0xF8, 0xFE, 0x00, 0x19, 0x34, 0x12, 0x44, 0x33, 0x22, 0x11, 7, 0x00, 0x19,
              1, 26, 0, 0x21, 100, 0, 0, 0, 2, 4, 3, 2, 1, 7, 8, 1])


def test_text():
    t = b.translate(SRC, org=True)
    assert 'lda #<base' in t.replace('LDA', 'lda') and '#>base' in t, t
    assert '$12 .bitor ($21 .bitand $0F)' in t, t
    assert '(1 + 2) .bitxor (4 + 8)' in t, t
    assert 'sta (zp,X)' in t and 'lda (zp),Y' in t, t
    assert '.byte 1, 26, 0, 33' in t, t                     # MAPCHAR applies to the strings, '!' is not in A-Z
    assert '.macro TWO n' in t and '.endmacro' in t and '.if base > $1000' in t, t
    assert '.repeat 3, i' in t, t
    try: b.translate('EQUB 2^3')
    except SystemExit as e: assert 'cannot translate' in str(e)
    else: raise AssertionError('^ translated')
    assert 'BEEBASM2CA65 REVIEW' in b.translate('FROB 3', lenient=True)
    bss = b.translate('.v EQUB 1, 2 : EQUW 3 : EQUS "ab"', bss=True)
    assert '.res 2' in bss and '.res 2' in bss.split('.res 2', 1)[1], bss
    assert b.translate('x = 1', zp=True).startswith('.zeropage')


def test_bytes():
    """ca65's bytes of the translation are beebasm's (WANT is what beebasm saves for SRC)"""
    if not shutil.which('ca65') or not shutil.which('ld65'):
        print('  (no ca65: bytes not checked)'); return
    d = tempfile.mkdtemp()
    s = os.path.join(d, 't.s')
    open(s, 'w').write(b.translate(SRC, org=True))
    cfg = os.path.join(d, 't.cfg')
    open(cfg, 'w').write('MEMORY { M: start = $1900, size = $100, file = %O; }\nSEGMENTS { CODE: load = M, type = rw; }\n')
    subprocess.run(['ca65', s, '-o', d + '/t.o'], check=True)
    subprocess.run(['ld65', '-C', cfg, d + '/t.o', '-o', d + '/t.bin'], check=True)
    got = open(d + '/t.bin', 'rb').read()
    want = bytearray(WANT); want[9:11] = (0x1900 + 31 + 1).to_bytes(2, 'little')     # STA table+1,X: table is 31 bytes in
    want = bytes(want)
    assert got[:len(want)] == want, '\n%s\n%s' % (got[:len(want)].hex(' '), want.hex(' '))


if __name__ == '__main__':
    test_text(); test_bytes(); print('OK')
