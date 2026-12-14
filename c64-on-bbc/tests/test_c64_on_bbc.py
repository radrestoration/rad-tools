#!/usr/bin/env python3
"""c64-on-bbc: the patch helpers, the chip block layout (python and ca65 agree), the zero-page remap, the 6502 side (key mask -> joystick variables, SID -> SN, tick
macros) assembled and run on sim6502, the Master models and the level helpers.   needs ca65/ld65 (CC65_HOME, else on PATH).   usage: test_c64_on_bbc.py"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
for d in ('', 'sim'): sys.path.insert(0, os.path.join(ROOT, d))
import translate as T, c64, snd, zpmap, logicsim, bbcos, chain, equiv
def _cc65_bin():
    import shutil
    home = os.environ.get('CC65_HOME')
    if home: return os.path.join(os.path.expanduser(home), 'bin')
    w = shutil.which('ca65')
    if not w: sys.exit('needs ca65 / ld65: put them on PATH or set CC65_HOME')
    return os.path.dirname(w)
CC = _cc65_bin()
HAL = os.path.join(ROOT, 'hal')


def raises(f, exc=AssertionError):
    try: f()
    except exc: return True
    return False


def test_patches():
    s = 'a:\n    lda #1\n    rts\nb:\n    nop\nc:\n    rts\nVIC = $D000\n'
    assert T.sub(s, 'lda #1', 'lda #2').count('lda #2') == 1
    assert raises(lambda: T.sub(s, 'rts', 'nop')), 'a patch that finds two places must fail'
    assert raises(lambda: T.sub(s, 'jsr x', 'nop')), 'and one that finds none'
    assert T.cut(s, 'b', 'c') == 'a:\n    lda #1\n    rts\nc:\n    rts\nVIC = $D000\n'
    assert T.entry(s, 'b', 'rts').count('b:\n    rts\n    nop') == 1
    assert T.setaddr(s, 'VIC', 0x1234).endswith('VIC = $1234\n') and T.setaddr(s, 'VIC', 'R_STAND+$10').endswith('VIC = R_STAND+$10\n')
    assert raises(lambda: T.setaddr(s, 'SID', 1))
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/x.s', 'w').write(s); T.edit(d, 'x.s', lambda t: T.sub(t, 'nop', 'rts')); assert 'nop' not in open(f'{d}/x.s').read()
        open(f'{d}/u.dbg', 'w').write('sym\tid=0,name="a",val=0x1000\nsym\tid=1,name="b",addrsize=abs\nsym\tid=2,name="a",val=0x2000\n')
        assert T.load_syms(f'{d}/u.dbg') == {'A': 0x1000}, 'first definition wins, symbols without a value are skipped'
    print('  patches: counted sub / cut / entry / setaddr, edit, symbol reader')


def test_chips():
    inc = open(f'{HAL}/chips.inc').read()
    asm = {m[1]: int(m[2].replace('$', '0x'), 0) for m in re.finditer(r'^(CHIP_\w+)\s*=\s*(\$?[0-9A-Fa-f]+)', inc, re.M)}
    assert asm['CHIP_LEN'] == c64.CHIP_LEN
    for name, off in c64.CHIP_OFFSETS: assert asm['CHIP_' + name] == off, (name, off, asm.get('CHIP_' + name))
    s = 'VIC = $D000\nSID = $D400\nCIA1 = $DC00\nCIA1ICR = $DC0D\nCIA1CRA = $DC0E\nCIA1CRB = $DC0F\nBANK = $DD00\nCIA2ICR = $DD0D\nCIA2CRA = $DD0E\nCIA2CRB = $DD0F\nSCREEN1 = $0400\nSPRITE0 = SCREEN1 + $3F8\n'
    t = c64.retarget_chips(s, 'R_STAND')
    assert 'VIC = R_STAND\n' in t and 'SID = R_STAND+$30\n' in t and 'SPRITE0 = R_STAND+$5E\n' in t and 'BANK = R_STAND+$5A\n' in t and '$D' not in t
    assert raises(lambda: c64.retarget_chips(s.replace('SPRITE0 = SCREEN1 + $3F8', ''), 'R_STAND')), 'the sprite pointers must be found'
    print('  chip block: chips.inc and c64.py agree on all', len(c64.CHIP_OFFSETS), 'offsets; the translated hardware file is retargeted')


def test_tables():
    t = snd.tables_inc(); names = re.findall(r'^(r_\w+):', t, re.M)
    assert names == ['r_nlo', 'r_nhi', 'r_atk', 'r_dec', 'r_att'], names
    rows = {n: [int(x, 16) for x in re.findall(r'\$([0-9A-F]{2})', b)] for n, b in re.findall(r'^(r_\w+):\n((?:    \.byte .*\n)+)', t, re.M)}
    assert [len(rows[n]) for n in names] == [128, 128, 16, 16, 16] and rows['r_att'][0] == 15 and rows['r_att'][15] == 0, 'attenuation 15 (off) for level 0, 0 (loud) for 15'
    print('  sound tables: 128 SN periods, 16 envelope steps, 16 attenuations')


def test_zpmap():
    x0 = ['\tZP\tJOY,1', '\tZP\tPTR,0', '\tZP\tBUF,2', '\tZP\tCNT,1', '\tZP\tLIVES,2', 'VARS\t=\t1', '\tZP\tAFTER,1']
    other = ['\tLDA\t(BUF),Y', '\tSTX\tCNT,Y']
    z = zpmap.ZpRemap(extra={'LIVES'})
    out = z.remap(x0, [other])
    assert 'BUF\tEQU\t&20\t; zero page' in out and 'PTR\tEQU\t&20\t; zero page' in out, out         # PTR aliases BUF (size 0 first): both go to the pointer's zero-page pair
    assert 'LIVES\tEQU\t&22\t; zero page' in out and 'VARS\t=\t&0400' in out and '\tZP\tJOY,1' in out, out
    assert z.moved == [(('PTR', 'BUF'), 0x20), (('LIVES',), 0x22)] and z.ptrs == {'BUF'}
    z2 = zpmap.ZpRemap(zp_limit=0x21); assert raises(lambda: z2.remap(x0, [other], extra={'LIVES'}))
    with tempfile.TemporaryDirectory() as d:
        z.extra |= {'CNT'}; zpmap.ZpRemap.save_layout(f'{d}/b/layout.json', z.extra, z.ptrs)
        z3 = zpmap.ZpRemap(layout=f'{d}/b/layout.json'); assert z3.layout == {'extra': {'CNT', 'LIVES'}, 'ptr': {'BUF'}}
        os.makedirs(f'{d}/o'); open(f'{d}/o/a.s', 'w').write('x:\n    beq x\n    bne x\n'); z3.relax = {('a.s', 2)}; z3.apply_relax(f'{d}/o')
        assert open(f'{d}/o/a.s').read() == 'x:\n    lbeq x\n    bne x\n'
    print('  zero-page remap: pointers and indexed variables placed, the rest to RAM, layout round trip, long branches')


def assemble(src, org=0x1000, defs=()):
    """ca65 + ld65 a snippet beside the hal includes; -> (bytes, symbols)"""
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/t.s', 'w').write(src); open(f'{d}/t.cfg', 'w').write('MEMORY { M: start = $%04X, size = $6000, file = "%%O"; }\nSEGMENTS { CODE: load = M, type = ro; BSS: load = M, type = bss; }\n' % org)
        run = lambda *a: subprocess.run(a, check=True, cwd=d, capture_output=True, text=True)
        run(f'{CC}/ca65', '-g', '-I', HAL, '-o', 't.o', 't.s'); run(f'{CC}/ld65', '-C', 't.cfg', '--dbgfile', 't.dbg', '-o', 't.bin', 't.o')
        return open(f'{d}/t.bin', 'rb').read(), T.load_syms(f'{d}/t.dbg', upper=False)


def run_routine(code, org, entry, cpu=None, limit=2_000_000, load=True):
    c = cpu or bbcos.CPU()
    if load: c.m[org:org + len(code)] = code                            # (not again for a routine whose variables live in the code: they are state)
    c.push(0xFF); c.push(0xFE); c.pc = entry; start = c.cycles          # return to $FFFF
    while c.pc != 0xFFFF:
        c.step(); assert c.cycles - start < limit, 'runaway'
    return c


def test_input():
    src = '''.include "input.inc"
JOY = $20
UP = $21
DOWN = $22
LEFT = $23
RIGHT = $24
FIRE = $25
SELECT = $26
MOVE = $27
KEYS = $30
.segment "CODE"
start:
    C64_KEYS_TO_JOY KEYS
    rts
'''
    code, S = assemble(src)
    for mask, want in ((0b000101, dict(UP=1, DOWN=0, LEFT=1, RIGHT=0, FIRE=0, SELECT=0, JOY=0b101, MOVE=0b101)),
                       (0b110010, dict(UP=0, DOWN=1, LEFT=0, RIGHT=0, FIRE=1, SELECT=1, JOY=0b10010, MOVE=0b0010)), (0, dict(UP=0, DOWN=0, LEFT=0, RIGHT=0, FIRE=0, SELECT=0, JOY=0, MOVE=0))):
        c = bbcos.CPU(); c.m[0x30] = mask; c.m[0x21:0x28] = bytes([9] * 7); run_routine(code, 0x1000, S['start'], c)
        got = dict(UP=c.m[0x21], DOWN=c.m[0x22], LEFT=c.m[0x23], RIGHT=c.m[0x24], FIRE=c.m[0x25], SELECT=c.m[0x26], JOY=c.m[0x20], MOVE=c.m[0x27])
        assert got == want, (bin(mask), got, want)
    # the OS keyboard macros: KEYS key1, key2, var
    src2 = '''.include "input_os.inc"
UP = $21
.segment "CODE"
start:
    KEYS $48, $39, UP
    rts
'''
    code, S = assemble(src2)
    for down, want in ((None, 0), (0x48, 1), (0x39, 1), (0x10, 0)):
        c = bbcos.CPU(); c.m[0x21] = 9
        def osbyte(cpu, down=down):
            cpu.x = 0xFF if down is not None and (cpu.x ^ 0xFF) == down else 0; cpu.y = cpu.x
        c.traps[0xFFF4] = osbyte; run_routine(code, 0x1000, S['start'], c); assert c.m[0x21] == want, (down, c.m[0x21])
    print('  input: key mask -> JOY / UP DOWN LEFT RIGHT FIRE SELECT / MOVE; OSBYTE 129 KEYS macro')


def test_sound():
    src = '''.include "chips.inc"
SID = $0E40
.segment "CODE"
MPLAYER: rts
.include "sndtabs.inc"
r_snd_tick:
.include "sid2sn.s"
'''
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/sndtabs.inc', 'w').write(snd.tables_inc())
        s2 = src.replace('r_snd_tick:\n', 'r_snd_tick:\n    ldx #3\n:   dex\n    bpl :-\n')           # (the port's wrapper goes here; the shared code starts with `lda #15`)
        open(f'{d}/t.s', 'w').write(s2); open(f'{d}/t.cfg', 'w').write('MEMORY { M: start = $1000, size = $6000, file = "%O"; }\nSEGMENTS { CODE: load = M, type = ro; BSS: load = M, type = bss; }\n')
        run = lambda *a: subprocess.run(a, check=True, cwd=d, capture_output=True, text=True)
        run(f'{CC}/ca65', '-g', '-I', HAL, '-I', d, '-o', 't.o', 't.s'); run(f'{CC}/ld65', '-C', 't.cfg', '--dbgfile', 't.dbg', '-o', 't.bin', 't.o')
        code = open(f'{d}/t.bin', 'rb').read(); S = T.load_syms(f'{d}/t.dbg', upper=False)
    c = bbcos.CPU(); out = []
    c.write_hooks.append(lambda a, v: out.append(v) if a == 0xFE4F else None)
    c.m[0xFE40] = 0
    sid = 0x0E40
    c.m[sid + 0] = 0x45; c.m[sid + 1] = 0x1D                     # voice 0: 440 Hz (register 7493 = $1D45)
    c.m[sid + 5] = 0x00; c.m[sid + 6] = 0xF0; c.m[sid + 4] = 0x11    # attack 2 ms, sustain 15, triangle, gate on
    c.m[sid + 0x18] = 0x0F                                       # master volume 15
    run_routine(code, 0x1000, S['r_silence'], c); out.clear()             # (the game silences the chip first: the model starts at rest)
    for _ in range(4): run_routine(code, 0x1000, S['r_snd_tick'], c, load=False)
    tones = [v for v in out if v & 0xF0 == 0x80]; vols = [v for v in out if v & 0xF0 == 0x90]
    assert tones and vols, [hex(v) for v in out]
    lo = tones[-1] & 15; hi = out[out.index(tones[-1]) + 1] & 63; period = lo | hi << 4
    assert abs(period - 125000 // 440) <= 2, period                  # SN period for 440 Hz: 125000 / Hz (3.58 MHz / 32 / Hz)
    assert vols[-1] & 15 < 15, 'the voice is audible after the attack'
    c.m[sid + 4] = 0x10                                          # gate off
    for _ in range(40): run_routine(code, 0x1000, S['r_snd_tick'], c, load=False)
    assert [v for v in out if v & 0xF0 == 0x90][-1] & 15 == 15, 'released: attenuation 15 (off)'
    out.clear(); run_routine(code, 0x1000, S['r_silence'], c, load=False); assert [0x9F, 0xBF, 0xDF, 0xFF] == out
    print(f'  SID -> SN: 440 Hz gives SN period {period} (125000/440 = {125000 // 440}), audible after the attack, off after the release; r_silence mutes all four')


def test_tick():
    src = '''.include "tick.inc"
.segment "CODE"
start:
    TICK_FREERUN 19998
    TICK_WAIT
    rts
'''
    code, S = assemble(src); c = bbcos.CPU(); writes = []
    c.write_hooks.append(lambda a, v: writes.append((a, v)) if 0xFE60 <= a < 0xFE70 else None)
    state = {'n': 0}
    def rd_flag(a):                                                # the flag comes after a few polls
        state['n'] += 1; return 0x40 if state['n'] > 3 else 0
    rd0 = c.rd; c.rd = lambda a: rd_flag(a) if a == 0xFE6D else rd0(a)
    run_routine(code, 0x1000, S['start'], c)
    assert writes == [(0xFE6B, 0x40), (0xFE64, (19998 - 2) & 255), (0xFE65, (19998 - 2) >> 8)], writes
    print('  tick: timer 1 free running at the field period; the wait polls IFR bit 6')


def test_master():
    bank = lambda n: bytes([n]) * 16
    m = bbcos.Master(banks={4: bank(4), 7: bank(7)}, rom=4, keynums={'FIRE': 0x49}); c = m.cpu
    assert bytes(c.m[0x8000:0x8010]) == bank(4)
    c.wr(0xFE30, 7); assert bytes(c.m[0x8000:0x8010]) == bank(7) and m.rom == 7
    c.m[0x8000] = 99; c.wr(0xFE30, 4); c.wr(0xFE30, 7); assert c.m[0x8000] == 99, 'a write to a bank survives switching away and back'
    c.m[0x3000] = 5; c.wr(0xFE34, 4); assert c.m[0x3000] == 0 and m.x == 1 and m.shadow[0] == 5, 'ACCCON X pages the shadow RAM over $3000'
    c.wr(0xFE34, 0); assert c.m[0x3000] == 5
    c.wr(0xFE21, 0x37); assert m.pal[3] == (7 ^ 7), 'palette: logical colour 3 is set to physical (value ^ 7)'
    c.wr(0xFE40, 4 | 8); assert m.latch_bits[4] == 1
    m.held = {0x49}; c.wr(0xFE4F, 0x49); assert c.rd(0xFE4F) == 0x80, 'a held key reads as pressed'
    # user VIA timer 1: free running, interrupt enabled: the CPU takes the OS IRQ entry (A to $FC, then IRQ1V) when interrupts are on
    c.m[0x204] = 0x00; c.m[0x205] = 0x30; c.m[0x3000] = 0xEA; c.i = 0
    c.wr(0xFE6B, 0x40); c.wr(0xFE6E, 0xC0); c.wr(0xFE64, 0x10); c.wr(0xFE65, 0x01)         # latch $0110 (4+ cycles of 2 us), starts on the high byte
    c.pc = 0x4000; c.m[0x4000:0x4800] = bytes([0xEA]) * 0x800; c.a = 0x77
    n = 0
    while m.irqs == 0 and n < 2000: c.step(); n += 1
    assert m.irqs == 1 and c.pc == 0x3000 and c.m[0xFC] == 0x77, (m.irqs, hex(c.pc))
    lm = bbcos.LightMaster({4: bank(4), 5: bank(5)}, rom=4, keynums={'UP': 0x39}); lc = lm.cpu
    lm.keys = {'UP'}; lc.a = 0x81; lc.x = 0x39 ^ 0xFF; lc.y = 0xFF; lc.m[0x0400] = 0x20; lc.m[0x0401] = 0x00
    lc.push(0xFE); lc.push(0xFF); lc.pc = 0xFFF4; lc.step(); assert lc.x == 0xFF, 'INKEY says the held key is down'
    lc.cycles = 200_000; lc.a = 1; lc.x = 0x00; lc.y = 0x05; lc.push(0xFE); lc.push(0xFF); lc.pc = 0xFFF1; lc.step(); assert lc.m[0x0500] == 10, 'OSWORD 1: the clock is the cycle count / 20000'
    lc.wr(0xFE30, 5); assert bytes(lc.m[0x8000:0x8010]) == bank(5) and lm.rom == 5
    print('  Master model: banks keep their writes, shadow RAM, palette, latch, keys, timer 1 interrupt through the OS entry; LightMaster: INKEY, clock')


def test_logicsim_chain():
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/toy.dbg', 'w').write('sym\tid=0,name="ORG_S_A",val=0x1000\nsym\tid=1,name="LOAD_S_A",val=0x1000\nsym\tid=2,name="start",val=0x1000\n'
                                        'sym\tid=3,name="LEVEL",val=0x20\nsym\tid=4,name="SCORE",val=0x21\nsym\tid=5,name="ENEMY",val=0x30\nsym\tid=6,name="INITL",val=0x1000\nsym\tid=7,name="MAIN",val=0x1010\n')
        # INITL: LDA LEVEL; STA ENEMY+1; RTS     (the level's start-up routine copies the level number)
        open(f'{d}/S_A.bin', 'wb').write(bytes([0xA5, 0x20, 0x85, 0x31, 0x60]) + bytes(11) + bytes([0xEA]))
        g = logicsim.Game(d, 'toy'); assert g.S['initl'] == 0x1000 and g.m[0x1000] == 0xA5
        g.start_level(3, calls=('INITL',), sets={'SCORE': 7}, entry='MAIN', after=lambda g: g.set('ENEMY', 1)); assert g.v('LEVEL') == 3 and g.v('ENEMY', 1) == 3 and g.v('SCORE') == 7 and g.v('ENEMY') == 1 and g.cpu.pc == 0x1010
        g.start_level(9, calls=('INITL',)); assert g.v('ENEMY', 1) == 9, 'any level'
        assert g.snapshot({'ENEMY': 2}, ['SCORE']) == {'ENEMY': [1, 9], 'SCORE': 7}
        g.cpu.traps[0x1000] = lambda cpu: g.set('SCORE', 99); g.call('INITL'); assert g.v('SCORE') == 99, 'a trapped routine runs as a replacement and returns'
        assert raises(lambda: g.call('NOPE'), KeyError)
        class A(logicsim.Game):
            def frame(self): self.set('SCORE', self.v('SCORE') + 1)
            def snap(self): return self.snapshot({}, ['SCORE'])
        a, b = A(d, 'toy'), A(d, 'toy'); assert equiv.run(a, b, 5, lambda f: {}, A.snap, show=1) == 0
        a.set('LEVEL', 1); b.set('LEVEL', 2)
        assert equiv.run(a, b, 3, lambda f: {}, lambda g: g.snapshot({}, ['LEVEL', 'SCORE']), show=0) == 3, 'games that differ are reported'
    cpu = bbcos.CPU(); m = cpu.m; cpu.sp = 0xFF
    chain.os_run(cpu, m, 0x2D00, 0x2D00, b'\x60\x60'); assert m[0x2D00] == 0x60 and cpu.pull() == 0xFF and cpu.pull() == 0x2C, 'the trap returns into the program'
    carry = chain.Carry(lambda k, i: {'S': [5, 6], 'L': [3, 3]}[k][i], ('S', 'L')); carry.save(); assert carry.check() == []
    carry.read = lambda k, i: {'S': [5, 7], 'L': [3, 3]}[k][i]; assert carry.check() == ['S was 5,6 before the level change, 5,7 after']
    w = chain.Watchdog({'A': 2}); w.tick('A'); w.tick('A'); assert raises(lambda: w.tick('A'), chain.Over)
    cpu.traps[0xFFF7] = 1; cpu.traps[0x1234] = 1; chain.forget_traps(cpu); assert set(cpu.traps) == {0xFFF7}
    print('  logicsim: start at any level (calls, sets, before / after, entry), snapshots, traps, equivalence loop; chain: os_run, carry check, watchdog')


if __name__ == '__main__':
    for t in (test_patches, test_chips, test_tables, test_zpmap, test_input, test_sound, test_tick, test_master, test_logicsim_chain): t()
    print('OK')
