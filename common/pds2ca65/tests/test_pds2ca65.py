#!/usr/bin/env python3
"""Small PDS snippets -> ca65 -> bytes, checking each dialect rule we rely on.  run: python3 -I tests/test_pds2ca65.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import pds2ca65
def _cc65_bin():
    import shutil
    home = os.environ.get('CC65_HOME')
    if home: return os.path.join(os.path.expanduser(home), 'bin')
    w = shutil.which('ca65')
    if not w: sys.exit('needs ca65 / ld65: put them on PATH or set CC65_HOME')
    return os.path.dirname(w)
CC = _cc65_bin()

def assemble(src, defs=()):
    """PDS source -> list of (run address, bytes) per ORG block"""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'T.PDS'); open(p, 'w', newline='').write(src.replace('\n', '\r\n'))
        pds2ca65.WARN.clear(); tr = pds2ca65.Translator([], d); pds2ca65.make_unit(tr, 'U', [p], d)
        r = subprocess.run([f'{CC}/ca65', '-i', '-g'] + [x for kv in defs for x in ('-D', kv)] + ['U.s', '-o', 'U.o'], cwd=d, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr + open(os.path.join(d, 'U.s')).read()
        subprocess.check_call([f'{CC}/ld65', '-C', 'U.cfg', 'U.o', '--dbgfile', 'U.dbg', '-o', os.devnull], cwd=d)
        sym = {}
        for l in open(os.path.join(d, 'U.dbg')):
            if l.startswith('sym\t'):
                f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
                if 'val' in f: sym[f['name'].strip('"')] = int(f['val'], 16)
        out = [(sym[s], open(os.path.join(d, s[4:] + '.bin'), 'rb').read()) for s in sorted(sym) if s.startswith('ORG_') and os.path.exists(os.path.join(d, s[4:] + '.bin'))]
        return out, sym

def code(src, **kw): return assemble('\tORG\t&1000\n' + src, **kw)[0][0][1]
T = []
def test(f): T.append(f); return f

@test
def hilo_swapped():       # PDS '>' = LOW byte, '<' = HIGH byte (START.PDS stores #>RAS_IRQ at $314)
    assert code('L\tLDA\t#>&1234\n\tLDA\t#<&1234\n') == bytes([0xA9, 0x34, 0xA9, 0x12])
@test
def unary_takes_whole_expression():   # PDS: >LABEL-1 is the low byte of (LABEL-1) (the RTS-dispatch tables in Altered Beast's SCOPY2.PDS need it)
    out, _ = assemble('\tORG\t&12FF\nM\tNOP\n\tDB\t>M-1,<M-1,>M+1\n')
    assert out[0][1][1:] == bytes([0xFE, 0x12, 0x00]), out[0][1].hex()
@test
def number_forms():
    assert code("\tDB\t&1F,$20,%101,17,\"A\"\n") == bytes([0x1F, 0x20, 5, 17, 65])
@test
def operators():
    assert code('\tDB\t(&FF00+255) & &FF00>>0 \n'.replace('>>0', '')) == bytes([0x00])    # & after an operand is AND, &FF00 is hex
    assert code('\tDB\t3!4,6~3\n') == bytes([7, 5])                                        # ! = OR, ~ = XOR
@test
def negative_bytes_wrap():
    assert code('\tDB\t-1,-8\n\tLDA\t#-2\n') == bytes([0xFF, 0xF8, 0xA9, 0xFE])
@test
def addressing_modes():
    assert code('\tLDA\t(&80),Y\n\tLDA\t(&80,X)\n\tSTA\t&1234,X\n\tASL\tA\n\tJMP\t(&1234)\n') == bytes([0xB1, 0x80, 0xA1, 0x80, 0x9D, 0x34, 0x12, 0x0A, 0x6C, 0x34, 0x12])
@test
def local_labels_scope():  # !NAME is local to the span between normal labels
    b = code('A1\tLDX\t#1\n!L\tDEX\n\tBNE\t!L\nA2\tLDX\t#2\n!L\tDEX\n\tBNE\t!L\n')
    assert b == bytes([0xA2, 1, 0xCA, 0xD0, 0xFD, 0xA2, 2, 0xCA, 0xD0, 0xFD])
@test
def mnemonic_label_and_register_names():
    b = code('SEC\tINY\n\tBNE\tSEC\nX\tEQU\t&80\n\tLDA\tX+1\n\tLDA\tX,X\n')
    assert b == bytes([0xC8, 0xD0, 0xFD, 0xA5, 0x81, 0xB5, 0x80])
@test
def macros_with_label_param_and_do_until():
    src = ('TABLO\tMACRO\nV\t=\t@2\n@1\tDO\n\tDL\t((V*@4)+@5)\nV\t=\tV+1\n\tUNTIL\tV > @3\n\tENDM\n'
           '\tTABLO\tTAB,0,3,64,&1000\n\tDB\tTAB\n')
    assert code(src) == bytes([0x00, 0x40, 0x80, 0xC0, 0x00])
@test
def macro_if_not_equal():
    src = 'M\tMACRO\n\tIF\t@1<>@2\n\tNOP\n\tENDIF\n\tENDM\n\tM\t1,1\n\tM\t1,2\n'
    assert code(src) == bytes([0xEA])
@test
def repeat_applies_to_next_line():       # [inferred] every use in the sources is 'REPEAT 4 / LSR A'
    assert code('\tREPEAT\t3\n\tLSR\tA\n\tRTS\n') == bytes([0x4A] * 3 + [0x60])
@test
def conditionals_and_query():
    src = 'LEV\tQUERY\t"Level"\n\tIF\tLEV=1 ! LEV=3\n\tDB\t1\n\tELSE\n\tDB\t2\n\tENDIF\n'
    assert code(src, defs=['LEV=3']) == bytes([1]) and code(src, defs=['LEV=2']) == bytes([2])
@test
def org_load_run_and_zero_page_choice():
    out, sym = assemble('\tORG\t&2000,&0500\nZ\tEQU\t&10\nS\tLDA\tZ\n\tLDA\t&1010\n\tJMP\tS\n')
    assert out[0][1] == bytes([0xA5, 0x10, 0xAD, 0x10, 0x10, 0x4C, 0x00, 0x05]) and sym['ORG_S_T_1'] == 0x500 and sym['LOAD_S_T_1'] == 0x2000
@test
def hex_ds_dw_dh_dl():
    assert code('\tHEX\t0A0B 0C\n\tDS\t2,7\n\tDW\t&1234\n\tDH\t&1234,&5678\n\tDL\t&1234\n') == bytes([0xA, 0xB, 0xC, 7, 7, 0x34, 0x12, 0x12, 0x56, 0x34])

if __name__ == '__main__':
    bad = 0
    for f in T:
        try: f(); print('ok  ', f.__name__)
        except Exception as e: bad += 1; print('FAIL', f.__name__, '-', str(e)[:300])
    print(f'{len(T) - bad}/{len(T)} passed'); sys.exit(bad)
