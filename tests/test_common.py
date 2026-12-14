#!/usr/bin/env python3
"""common/: palettes, pixel packing and screenshots, sound numbers, the C64 test machine and the BBC OS stubs, the level-select hook.   usage: test_common.py
(needs ca65 / ld65 for the machine test: CC65_HOME, else on PATH)"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RAD = os.path.dirname(HERE)
sys.path.insert(0, f'{RAD}/common')
import numpy as np
import palette as P, modes as M, soundmap as S, shot, simc64, simbbc, sim6502, levelselect
def _cc65_bin():
    import shutil
    home = os.environ.get('CC65_HOME')
    if home: return os.path.join(os.path.expanduser(home), 'bin')
    w = shutil.which('ca65')
    if not w: sys.exit('needs ca65 / ld65: put them on PATH or set CC65_HOME')
    return os.path.dirname(w)
CC = _cc65_bin()


def test_palette_modes():
    assert len(P.BBC_TO_C64) == 8 and len(P.C64_TO_BBC) == 16 and len(P.C64_RGB) == 16 and len(P.C64_PEPTO) == 16
    for b in range(8): assert P.nearest_bbc(P.BBC_RGB[b]) == b
    assert all(P.C64_TO_BBC[P.BBC_TO_C64[b]] == b for b in range(8)), 'the hue match round-trips'
    assert P.nearest_c64((255, 255, 255)) == 1 and P.nearest_c64((0, 0, 0)) == 0
    for b in range(256):
        assert M.mode5_pack(M.mode5_unpack(b)) == b and M.mc_pack(M.mc_unpack(b)) == b and M.c64mc_to_bbc5(M.bbc5_to_c64mc(b)) == b
        assert M.mode2_pack(*M.mode2_unpack(b)) == b
    assert M.bbc5_to_c64mc(0x88) == 0xC0 and M.bbc5_to_c64mc(0x22) == 0x0C and M.bbc5_to_c64mc(0x07) == 0x15       # Galaforce 2's bbcpix checks
    assert M.mode2_unpack(M.mode2_pack(5, 12)) == (5, 12) and M.cell_offset(3, 9, 320) == 320 + 24 + 1
    assert M.vic_bank(3) == 0 and M.vic_bank(0) == 0xC000 and M.vic_matrix(0x18, 0) == 0x400 and M.vic_bitmap(0x18, 0) == 0x2000
    assert M.vic_d018(0x400, bitmap=0x2000) == 0x18 and M.vic_dd00(0xC000) & 3 == 0
    print('  palettes and pixel packing: maps round-trip, MODE 5 / MODE 2 / multicolour packing, VIC helpers')


def test_shot():
    mem = bytearray(0x10000); mem[0x5800] = M.mode5_pack((1, 2, 3, 0))
    px = shot.bbc_pixels(mem, 5); assert tuple(px[0, :4]) == (1, 2, 3, 0)
    rgb = shot.bbc_rgb(px); assert tuple(rgb[0, 0]) == (255, 0, 0) and tuple(rgb[0, 2]) == (255, 255, 255)
    with tempfile.TemporaryDirectory() as d:
        img = shot.bbc_shot(f'{d}/a.png', mem, 5); assert img.shape == (256, 320, 3) and open(f'{d}/a.png', 'rb').read(8) == b'\x89PNG\r\n\x1a\n'
        c = bytearray(0x10000); c[0xD011] = 0x3B; c[0xD016] = 0x18; c[0xD018] = 0x18; c[0xDD00] = 3; c[0xD021] = 0
        c[0x2000] = 0b01101100; c[0x400] = 0x21; c[0xD800] = 3                        # pixels 1, 2, 3, 0: matrix high / low nibble, colour RAM
        i = shot.c64_bitmap_shot(f'{d}/b.png', c); assert tuple(i[0, 0]) == P.C64_RGB[2] and tuple(i[0, 2]) == P.C64_RGB[1] and tuple(i[0, 4]) == P.C64_RGB[3] and tuple(i[0, 6]) == P.C64_RGB[0], i[0, :8]
    print('  screenshots: BBC MODE 5 pixels and colours, PNG writer, C64 multicolour bitmap')


def test_soundmap():
    assert S.sid_reg(440) == 7493 and S.sn_period(440) == 284 and abs(S.sid_hz(S.sid_reg(440)) - 440) < 0.1 and abs(S.sn_hz(284) - 440.14) < 0.01
    for p in (40, 100, 284, 1000): assert abs(S.sn_period_from_sid_reg(S.sid_reg_from_sn_period(p)) - p) <= 1
    assert S.sid_reg(440, S.CLOCK_NTSC) < S.sid_reg(440, S.CLOCK_PAL) and abs(S.bbc_pitch_hz(53) - 261.63) < 0.01 and S.bbc_pitch_hz(101) > 520
    assert S.sn_att_for_level(15) == 0 and S.sn_att_for_level(0) == 15
    t = S.tables_inc(); assert t.count('.byte') == 8 + 8 + 1 + 1 + 1
    print('  sound numbers: both directions agree, tables as before')


def assemble(src, org=0x0801, extra=()):
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/t.s', 'w').write(src)
        open(f'{d}/t.cfg', 'w').write('MEMORY { M: start = $%04X, size = $B000, file = "%%O"; ZP: start = $F0, size = $10, type = rw; }\nSEGMENTS { CODE: load = M, type = ro; ZEROPAGE: load = ZP, type = bss; BSS: load = M, type = bss, define = yes; }\n' % org)
        run = lambda *a: subprocess.run(a, check=True, cwd=d, capture_output=True, text=True)
        run(f'{CC}/ca65', '-g', '-o', 't.o', 't.s'); run(f'{CC}/ld65', '-C', 't.cfg', '--dbgfile', 't.dbg', '-o', 't.bin', 't.o')
        sym = {}
        for l in open(f'{d}/t.dbg'):
            if l.startswith('sym\t'):
                f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
                if 'val' in f: sym.setdefault(f['name'].strip('"'), int(f['val'], 16))
        return open(f'{d}/t.bin', 'rb').read(), sym


def test_c64_machine():
    # a raster interrupt counts frames; the main loop spins; PAL and NTSC differ in frames and lines
    src = '''.segment "CODE"
start:  sei
        lda #<irq
        sta $0314
        lda #>irq
        sta $0315
        lda #$7F
        sta $DC0D
        lda #1
        sta $D01A
        lda #100
        sta $D012
        lda #0
        sta $D011
        cli
loop:   jmp loop
irq:    inc frames
        lda #1
        sta $D019
        lda $DC00       ; the joystick read, so a test sees it
        sta joy
        rti
frames: .byte 0
joy:    .byte 0
'''
    code, sym = assemble(src)
    for std, cpl, lines in (('pal', 63, 312), ('ntsc', 65, 263)):
        m = simc64.C64(std); m.m[0x801:0x801 + len(code)] = code; m.m[0x0314:0x0316] = b'\0\0'; m.m[0xFFFE:0x10000] = b'\x14\x03'
        m.m[0x0314:0x0316] = bytes([sym['irq'] & 255, sym['irq'] >> 8])
        m.cpu.pc = sym['start']; m.cpu.sp = 0xFF; m.joy(0x10, 3, 6)
        m.m[0x314] = 0; m.m[0x315] = 0                                         # (the hardware vector at $FFFE: the test aims it at the handler)
        m.m[0xFFFE], m.m[0xFFFF] = sym['irq'] & 255, sym['irq'] >> 8
        m.sym = {'frames': sym['frames'], 'joy': sym['joy']}
        m.run_frames(10); n = m.v('frames')
        assert 8 <= n <= 11, (std, n); assert m.frame_cycles == cpl * lines and m.irqs == n
    m.run_until(0); m.joy_sched = [(0x10, 0, 100)]; m.run_frames(2); assert m.v('joy') == 0xEF, hex(m.v('joy'))
    # KERNAL LOAD from `files`
    m = simc64.C64(); m.files['PIC'] = bytes([0x00, 0x40, 1, 2, 3]); m.m[0x200:0x203] = b'PIC'
    c = m.cpu; c.a = 3; c.x = 0; c.y = 2; c.pc = 0xFFBD; c.push(0xFF); c.push(0xFE); c.step(); c.y = 1; c.pc = 0xFFBA; c.step()
    c.x = 0; c.y = 0; c.pc = 0xFFD5; c.step(); assert bytes(m.m[0x4000:0x4003]) == b'\x01\x02\x03' and c.c == 0 and (c.x, c.y) == (3, 0x40)
    print('  C64 machine: raster IRQ, PAL / NTSC frame length, joystick, KERNAL LOAD from files')


def test_levelselect():
    class M:
        def __init__(self): self.log = []; self.sym = {'Main': 0x1234}; self.cpu = type('C', (), {'pc': 0})()
        def set(self, n, v, i=0): self.log.append(('set', n, v))
        def call(self, n): self.log.append(('call', n))
    ls = levelselect.LevelSelect('level', calls=('Init', 'Draw'), sets={'lives': 3}, entry='Main', env='TESTLEVEL')
    m = M(); os.environ['TESTLEVEL'] = '7'; ls.apply(m, ls.level(1)); del os.environ['TESTLEVEL']
    assert m.log == [('set', 'level', 7), ('set', 'lives', 3), ('call', 'Init'), ('call', 'Draw')] and m.cpu.pc == 0x1234 and ls.level(4) == 4 and ls.defines(7) == ['-D', 'START_LEVEL=7']
    print('  level select: level from the environment, sets, start-up calls, entry, ca65 define')


def test_os_stubs():
    c = sim6502.CPU(); o = simbbc.OsStubs(c, keynums={'UP': 0x39}); o.keys = {'UP'}
    def call(addr, **regs):
        for k, v in regs.items(): setattr(c, k, v)
        c.pc = addr; c.push(0xFE); c.push(0xFF); c.step()
    call(0xFFF4, a=0, x=1); assert c.x == 3
    call(0xFFF4, a=0x81, x=0x39 ^ 0xFF, y=0xFF); assert c.x == 0xFF
    c.cycles = 100000; c.m[0x70:0x75] = b'\0' * 5; call(0xFFF1, a=1, x=0x70, y=0); assert c.m[0x70] == 5
    c.m[0x80:0x88] = bytes([1, 0, 2, 0, 3, 0, 4, 0]); call(0xFFF1, a=7, x=0x80, y=0); assert o.sounds == [(1, 2, 3, 4)]
    c.m[0x90:0x96] = b'*LOAD\r'; call(0xFFF7, x=0x90, y=0); assert o.commands == ['*LOAD']
    call(0xFFEE, a=65); assert o.vdu == [65]
    print('  BBC OS stubs: machine, INKEY, clock, SOUND, OSCLI, VDU')


if __name__ == '__main__':
    for t in (test_palette_modes, test_shot, test_soundmap, test_c64_machine, test_levelselect, test_os_stubs): t()
    print('OK')
