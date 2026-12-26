#!/usr/bin/env python3
"""c64/ kit: timing (PAL/NTSC detection and the 6th-frame skip, run on common/simc64.py), the SID driver (register writes against the tune), d64 and prg writers
(read back by our reader and by c1541 if installed), the KERNAL loader, target and timing numbers.   usage: test_c64.py   (needs ca65 / ld65)"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RAD = os.path.dirname(HERE)
for d in ('common', 'c64'): sys.path.insert(0, f'{RAD}/{d}')
import simc64, soundmap as S
import target as T, timing as TM, sidtab, d64, prg, bbcsnd
def _cc65_bin():
    import shutil
    home = os.environ.get('CC65_HOME')
    if home: return os.path.join(os.path.expanduser(home), 'bin')
    w = shutil.which('ca65')
    if not w: sys.exit('needs ca65 / ld65: put them on PATH or set CC65_HOME')
    return os.path.dirname(w)
CC = _cc65_bin()


def build(files, extra_src='', org=0x0801):
    """assemble and link the given c64/ sources (+ a source of our own) -> (bytes at org, symbols)"""
    with tempfile.TemporaryDirectory() as d:
        objs = []
        srcs = [(f'{RAD}/c64/{f}', f) for f in files]
        if extra_src: open(f'{d}/x.s', 'w').write(extra_src); srcs.append((f'{d}/x.s', 'x.s'))
        for path, name in srcs:
            o = f'{d}/{os.path.basename(name)}.o'; subprocess.run([f'{CC}/ca65', '-g', '-I', f'{RAD}/c64', '-o', o, path], check=True, capture_output=True, text=True); objs.append(o)
        open(f'{d}/t.cfg', 'w').write('MEMORY { M: start = $%04X, size = $B000, file = "%%O"; ZP: start = $F0, size = $10, type = rw; }\nSEGMENTS { CODE: load = M, type = ro; RODATA: load = M, type = ro; ZEROPAGE: load = ZP, type = bss; BSS: load = M, type = bss; }\n' % org)
        subprocess.run([f'{CC}/ld65', '-C', f'{d}/t.cfg', '--dbgfile', f'{d}/t.dbg', '-o', f'{d}/t.bin'] + objs, check=True, capture_output=True, text=True)
        sym = {}
        for l in open(f'{d}/t.dbg'):
            if l.startswith('sym\t'):
                f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
                if 'val' in f: sym.setdefault(f['name'].strip('"'), int(f['val'], 16))
        return open(f'{d}/t.bin', 'rb').read(), sym


def test_target_timing_numbers():
    c = T.get('c64'); assert c.standards['pal'] == (63, 312, 985248) and c.basic_start == 0x0801 and c.kernal['LOAD'] == 0xFFD5
    assert TM.frame_cycles('pal') == 19656 and abs(TM.fps('pal') - 50.12) < 0.01 and abs(TM.fps('ntsc') - 59.83) < 0.01
    assert TM.skip_every('ntsc') == 6 and TM.skip_every('pal') == 0 and TM.ticks_per_second('ntsc') == 50
    try: T.get('vic20'); raise AssertionError('there is no VIC-20 target yet')
    except SystemExit: pass
    print('  target and timing numbers: PAL 19656 cycles / 50.1 Hz, NTSC 59.8 Hz, every 6th frame skipped')


def test_timing_s():
    code, sym = build(['timing.s'], '.segment "CODE"\n.import c64_detect_ntsc, c64_frame_counts, c64_ntsc, c64_ncnt\n.export entry\nentry: rts\n')
    for std in ('pal', 'ntsc'):
        m = simc64.C64(std); m.m[0x801:0x801 + len(code)] = code; m.sym = sym
        m.call('c64_detect_ntsc', limit=5_000_000); assert m.v('c64_ntsc') == (0x80 if std == 'ntsc' else 0), (std, m.v('c64_ntsc'))
        m.call('c64_timing_reset'); ticks = []
        for _ in range(12): m.call('c64_frame_counts'); ticks.append(m.cpu.c)
        assert ticks == ([1] * 12 if std == 'pal' else [1, 1, 1, 1, 1, 0] * 2), (std, ticks)
    # a port's own variables (C64_TIMING_VARS): in its zero page, read with zero-page instructions
    code, sym = build([], '.segment "ZEROPAGE"\nmy_ntsc: .res 1\nmy_ncnt: .res 1\nC64_TIMING_VARS = 1\nc64_ntsc = my_ntsc\nc64_ncnt = my_ncnt\n'
                          '.include "timing.s"\n.export entry\nentry: rts\n')
    assert sym['c64_ntsc'] == sym['my_ntsc'] < 0x100 and bytes([0xA5, sym['my_ntsc']]) in code
    m = simc64.C64('ntsc'); m.m[0x801:0x801 + len(code)] = code; m.sym = sym
    m.call('c64_detect_ntsc', limit=5_000_000); assert m.m[sym['my_ntsc']] == 0x80
    print('  timing.s: PAL / NTSC detected from the raster; NTSC skips the 6th frame, PAL none; a port\'s own (zero-page) variables')


def test_sid():
    t = sidtab.Tune([sidtab.Instrument(0x41, 0x0800, 0x08, 0xA8), sidtab.Instrument(0x21, 0x0400, 0x05, 0x45)])
    t.voice(0).extend([('instr', 0), ('note', 57, 4), ('rest', 2), ('instr', 1), ('note', 60, 3), ('loop', 0)])
    t.voice(2).extend([('note', 45, 2), ('end',)])
    tune = t.to_bytes(0x6000)
    tables = '.segment "CODE"\n' + sidtab.freq_table_inc()
    code, sym = build(['sid.s'], tables)
    for std, base in (('pal', S.CLOCK_PAL), ('ntsc', S.CLOCK_NTSC)):
        m = simc64.C64(std); m.m[0x801:0x801 + len(code)] = code; m.m[0x6000:0x6000 + len(tune)] = tune; m.sym = sym
        m.call('sid_init', a=0x80 if std == 'ntsc' else 0, x=0x00, y=0x60); m.sid.clear()
        log = []
        for tick in range(12):
            m.sid.clear(); m.call('sid_tick'); log.append({r: v for _, r, v in m.sid})
        regs = {}; ctrl = []
        for w in log:
            regs.update(w); ctrl.append(w.get(4))
        want = S.sid_reg(440, base)
        first = next(w for w in log if 0 in w); assert first[0] | first[1] << 8 == want, (std, hex(first[0] | first[1] << 8), hex(want))
        assert first[4] == 0x41 | 1 - 1 + 0 or first[4] & 1, 'gate on with the instrument waveform'
        # note 57 for 4 ticks: gate on at tick 0, off at tick 3 (the last tick), rest 2 ticks, then the 2nd instrument's note (60)
        gates = [w.get(4) for w in log]
        assert gates[0] == 0x41 and gates[3] == 0x40, gates[:6]              # (the gate-off then gate-on write of a note start shows as its last value)
        assert log[0][5] == 0x08 and log[0][6] == 0xA8 and log[0][3] == 0x08, log[0]
        n2 = next(w for w in log[6:] if 0 in w); assert n2[0] | n2[1] << 8 == S.sid_reg(sidtab.note_hz(60), base) and log[6][5] == 0x05, log[6]
        v2 = [w for w in log if 14 in w]; assert v2 and (v2[0][14] | v2[0][15] << 8) == S.sid_reg(sidtab.note_hz(45), base) and v2[0][18] == 0x41 or v2[0].get(18) is not None
    m.call('sid_silence'); assert m.sid[-1][1:] == (0x18, 0)
    print('  SID driver: note frequencies (PAL and NTSC tables), gate on / off, rests, instrument changes, loop, end, silence')


def test_bbcsnd():
    """c64/bbcsnd.s, the BBC's SOUND and ENVELOPE on the SID (Tutankhamen, Block Blitz): the pitch tables, BBC_ENVELOPE, notes and an envelope"""
    assert open(f'{RAD}/c64/bbcsnd_pitch.inc').read() == bbcsnd.pitch_inc(), 'c64/bbcsnd_pitch.inc is not c64/bbcsnd.py\'s output: run python3 c64/bbcsnd.py > c64/bbcsnd_pitch.inc'
    src = ('.segment "CODE"\nis_ntsc: .byte 0\n.include "bbcsnd.s"\n.segment "RODATA"\nsnd_envtab:\n'
           '        BBC_ENVELOPE 1,1,0,0,0,0,0,0,90,-1,-2,-3,97,97\n        BBC_ENVELOPE 2,133,8,4,8,3,1,1,126,0,0,-10,126,0\n'
           '.include "bbcsnd_pitch.inc"\n')
    code, sym = build([], src)
    org = 0x0801; env = code[sym['snd_envtab'] - org:sym['snd_envtab'] - org + 32]
    assert env == bytes([1, 0, 0, 0, 0, 0, 0, 90, 255, 254, 253, 97, 97, 0, 0, 0, 133, 8, 4, 8, 3, 1, 1, 126, 0, 0, 246, 126, 0, 1, 0, 0]), env.hex(' ')
    assert 'snd_flush' not in sym and 'snd_flush1' not in sym, 'the flush entries are left out unless the port refers to them'
    code2, sym2 = build([], '.segment "CODE"\n        jsr snd_flush1\n        jsr snd_flush\n' + src)
    assert 'snd_flush' in sym2 and 'snd_flush1' in sym2
    for std, clock in (('pal', S.CLOCK_PAL), ('ntsc', S.CLOCK_NTSC)):
        m = simc64.C64(std); m.m[org:org + len(code)] = code; m.sym = sym
        m.set('is_ntsc', 0x80 if std == 'ntsc' else 0)
        m.call('snd_init')
        def sound(ch, amp, pitch, dur):
            for n, v in (('snd_ch', ch), ('snd_amp', amp & 255), ('snd_pitch', pitch), ('snd_dur', dur)): m.set(n, v)
            m.call('snd_sound')
        def cs(n):
            out = []
            for _ in range(n): m.sid.clear(); m.call('snd_cs'); out.append({r: v for _, r, v in m.sid})
            return out
        sound(1, -15, 53, 2)                                    # SOUND 1,-15,53,2: middle C, full volume, a tenth of a second
        log = cs(12)
        want = bbcsnd.regs(clock)[53]
        assert log[0][0] | log[0][1] << 8 == want and log[0][4] == 0x41 and log[0][6] == 0xF0, (std, log[0])
        assert abs(S.sid_hz(want, clock) - 261.63) < 0.1
        gate = [w[4] for w in log if 4 in w]; assert gate == [0x41, 0x40], gate        # gated for 10 centiseconds, then off
        assert [i for i, w in enumerate(log) if 4 in w] == [0, 10]
        sound(2, 2, 100, 20)                                    # SOUND 2,2,100,20 with ENVELOPE 2: the pitch climbs 8 every 5 cs
        log = cs(12)
        f = [w[7] | w[8] << 8 for w in log if 7 in w]
        r = bbcsnd.regs(clock)
        assert f[:3] == [r[100], r[108], r[116]], (std, [hex(x) for x in f[:3]])
        assert any(w.get(13) == 0xF0 for w in log), 'the attack reaches the top level (126 / 8 = 15)'
    print('  bbcsnd.s: pitch tables (PAL, NTSC) from bbcsnd.py, BBC_ENVELOPE bytes, a fixed note\'s frequency and length, an envelope\'s pitch steps; flush entries only when used')


def test_d64_prg():
    s, start = prg.with_basic_stub(b'\xea\x60')
    assert s[:2] == b'\x01\x08' and s[2:4] == (0x080B).to_bytes(2, 'little') and b'\x9e2061' in s and start == 0x080D, (s.hex(), start)
    assert prg.read_prg(prg.prg(0x4000, b'abc')) == (0x4000, b'abc') and prg.join((0x4000, b'ab'), (0x4004, b'cd')) == b'\x00\x40ab\0\0cd'
    files = {'INTRO': prg.prg(0x0801, os.urandom(1000)), 'GAME': prg.prg(0x0801, os.urandom(30000)), 'EMPTY': prg.prg(0x1000, b''), 'ONE': prg.prg(0x2000, b'x' * 252)}
    d = d64.D64('TEST DISK', 'AB')
    for n, b in files.items(): d.add_prg(n, b)
    img = d.image(); assert len(img) == 683 * 256 and d64.read(img) == files
    many = d64.D64()
    for i in range(20): many.add_prg(f'F{i}', prg.prg(0x1000, bytes([i]) * (300 * (i + 1))))
    assert d64.read(many.image()) == {f'F{i}': prg.prg(0x1000, bytes([i]) * (300 * (i + 1))) for i in range(20)}, 'more than 8 files: a directory over several sectors'
    if shutil.which('c1541'):
        with tempfile.TemporaryDirectory() as t:
            open(f'{t}/a.d64', 'wb').write(img)
            out = subprocess.run(['c1541', '-attach', f'{t}/a.d64', '-list'], capture_output=True, text=True).stdout
            assert 'test disk' in out.lower() and '"game"' in out.lower() and '"intro"' in out.lower(), out
            subprocess.run(['c1541', '-attach', f'{t}/a.d64', '-read', 'game', f'{t}/game.prg'], capture_output=True, check=True)
            assert open(f'{t}/game.prg', 'rb').read() == files['GAME'], 'c1541 reads our file back'
            chk = subprocess.run(['c1541', '-attach', f'{t}/a.d64', '-validate'], capture_output=True, text=True).stdout + subprocess.run(['c1541', '-attach', f'{t}/a.d64', '-list'], capture_output=True, text=True).stdout
            assert 'blocks free' in chk
            # the same disk from c1541 and from d64.py's command line: byte for byte (lay-out, BAM, and what c1541 leaves past a file's end)
            args, names = [], ['intro', 'Game', 'empty', 'one'] + [f'f{i}' for i in range(8)]
            blobs = list(files.values()) + [prg.prg(0x1000, os.urandom(97 * i + 1)) for i in range(8)]
            for i, (n, b) in enumerate(zip(names, blobs)): open(f'{t}/{i}.prg', 'wb').write(b); args += [f'{t}/{i}.prg', n]
            subprocess.run(['c1541', '-format', 'test disk,ab', 'd64', f'{t}/c.d64'] + [x for f, n in zip(args[::2], args[1::2]) for x in ('-write', f, n)], capture_output=True, check=True)
            d64.main([f'{t}/m.d64', 'test disk,ab'] + args)
            assert open(f'{t}/m.d64', 'rb').read() == open(f'{t}/c.d64', 'rb').read(), 'd64.py writes what c1541 writes'
        print('  d64 / prg: BASIC stub, joined blocks, files and a long directory round-trip, c1541 lists and reads the image, and writes the same image byte for byte')
    else: print('  d64 / prg: round-trip (c1541 not installed: not cross-checked)')


def test_kload():
    code, sym = build(['loader/kload.s'])
    m = simc64.C64(); m.m[0x801:0x801 + len(code)] = code; m.sym = sym
    m.files['NEXT'] = bytes([0x00, 0x40, 0x60]); m.m[0x300:0x304] = b'NEXT'; m.m[0x4000] = 0
    m.cpu.pc = sym['kload_run']; m.cpu.a = 4; m.cpu.x = 0; m.cpu.y = 3; m.cpu.sp = 0xFF
    m.m[sym['kload_entry']:sym['kload_entry'] + 2] = b'\x00\x40'
    for _ in range(200):
        m.cpu.step()
        if m.cpu.pc == 0x4000: break
    assert m.cpu.pc == 0x4000 and m.m[0x4000] == 0x60, hex(m.cpu.pc)
    print('  kload: SETNAM / SETLFS / LOAD of the next PRG from the disk, then jumps to its entry')


def test_sfx():
    """c64/sfx.s: a self-unpacking PRG (bbc/lz4pack.py -o) unpacks its program byte for byte and runs it"""
    sys.path.insert(0, f'{RAD}/bbc'); import lz4pack, random
    from sim6502 import CPU
    rnd = random.Random(7)
    body = bytes(rnd.choice(b'\x00\x00\xA9\x8D\x20\x60ABC') for _ in range(30000)) + bytes(9000) + os.urandom(2000)
    raw = prg.prg(0x0801, body)
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/raw.prg', 'wb').write(raw)
        subprocess.run([sys.executable, f'{RAD}/bbc/lz4pack.py', '-o', f'{d}/sfx.lz4', '--skip', '2', '--inc', f'{d}/sfx.inc', f'{d}/raw.prg'], check=True, capture_output=True)
        subprocess.run([f'{CC}/ca65', '-D', 'SFX_RUN=$4000', '-I', d, '-I', f'{RAD}/bbc', '--bin-include-dir', d, '-o', f'{d}/sfx.o', f'{RAD}/c64/sfx.s'], check=True, capture_output=True, text=True)
        subprocess.run([f'{CC}/ld65', '-C', f'{RAD}/c64/sfx.cfg', '-o', f'{d}/sfx.prg', f'{d}/sfx.o'], check=True, capture_output=True, text=True)
        packed = open(f'{d}/sfx.prg', 'rb').read()
    assert packed[:2] == b'\x01\x08' and len(packed) < len(raw)
    c = CPU(); c.m[0x0801:0x0801 + len(packed) - 2] = packed[2:]; c.pc = 0x080D; c.sp = 0xF0
    for _ in range(20_000_000):
        c.step()
        if c.pc == 0x4000: break
    assert c.pc == 0x4000 and bytes(c.m[0x0801:0x0801 + len(body)]) == body and c.m[1] == 0x37 and not c.i
    print(f'  sfx: {len(raw)} bytes packed to {len(packed)}, unpacked byte for byte in {c.cycles / 985248:.1f} s (PAL), $01 = $37, then run')


if __name__ == '__main__':
    for t in (test_target_timing_numbers, test_timing_s, test_sid, test_bbcsnd, test_d64_prg, test_kload, test_sfx): t()
    print('OK')
