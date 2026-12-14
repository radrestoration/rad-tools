#!/usr/bin/env python3
"""bbc/disc.py (the builder), bbc/loader.s (the loader it assembles) and bbc/disctest.py (the stand-in OS), against each other:
a single-sided disc with the shadow copy, a call into a bank and a bank start; a double-sided one with pinned and filled sides, drive-qualified names, an LZ4 unpack
into RAM and a bank, a chained loader run with *RUN, and the refusals (not a Master).   needs ca65/ld65 (CC65_HOME, else ~/retro/emulators/cc65).   usage: test_disc.py"""
import os, random, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'bbc'))
import disc, disctest, dfs, lz4pack


def rnd(n, seed):
    r = random.Random(seed); return bytes(r.randrange(256) for _ in range(n))


def image(d, name):
    p = os.path.join(tmp.name, name); open(p, 'wb').write(d.build()); return disctest.Image(p)


def test_single():
    pic = rnd(0x5000, 1)
    bank4 = bytes([0x4C, 0x00, 0x80, 0xA9, 0x00, 0x85, 0x7D, 0x85, 0x7E, 0x60]); gfx = rnd(9000, 2); mapd = rnd(777, 3)
    d = disc.Disc('POPTEST', boot_option=2)
    d.add('PIC', pic, load=0x3000); d.add('CODE', bank4, load=0x8000); d.add('GFX', gfx, load=0x8000); d.add('MAP', mapd, load=0x0E00)
    steps = [('load', 'PIC', 0x3000), ('shadow',), ('load', 'MAP', 0x0E00), ('srload', 'GFX', 5, 0x8000, ''), ('srload', 'CODE', 4, 0x8000, ''), ('call', 0x8003, 4), ('load', 'PIC', 0x3000)]
    d.loader('!BOOT', steps, org=0x0900, start=0x8000, start_bank=4, mode=130, cursor_off=True, buf=0x0B00)
    img = image(d, 'single.ssd')
    print('  ', disctest.check_catalogue(img, boot_option=2, sides=1, files={'!BOOT': (0x0900, 0x0900), 'PIC': (0x3000, None), 'CODE': (0x8000, None), 'GFX': (0x8000, None), 'MAP': (0x0E00, None)}))
    m = disctest.Master(img, banks=(4, 5)); m.cpu.m[0x7D] = 0x55
    m.run_loader('!BOOT', until=0x8000)
    assert m.commands == ['*LOAD PIC 3000', '*LOAD MAP 0E00', '*SRLOAD GFX 8000 5', '*SRLOAD CODE 8000 4', '*LOAD PIC 3000'], m.commands
    assert m.vdu[:2] == [22, 130] and m.vdu[2:12] == [23, 1, 0, 0, 0, 0, 0, 0, 0, 0], m.vdu
    assert m.shadow() == pic and bytes(m.m[0x3000:0x8000]) == pic, 'the picture is on the shadow screen and still in main RAM'
    assert bytes(m.m[0x0E00:0x0E00 + len(mapd)]) == mapd and m.bank(5)[:len(gfx)] == gfx
    assert m.rom == 4 and m.latch[-1] == 4 and bytes(m.m[0x8000:0x800A]) == bank4, 'bank 4 is in at the start'
    assert m.cpu.cycles and m.m[0xF4] == 4, 'the OS copy of the ROM latch follows'
    # a machine that is not a Master: refused, nothing loaded
    m = disctest.Master(img, banks=(4, 5), model=1); m.m[0x0300:0x0303] = bytes([0x20, 0x00, 0x09]); m.m[0x0303:0x0306] = bytes([0x4C, 0x03, 0x03])
    load, ex, data = img.lookup('!BOOT'); m.m[load:load + len(data)] = data; m.run(until=0x0303, entry=0x0300)
    assert not m.commands and bytes(m.text).startswith(b'This version needs a BBC Master'), (m.commands, bytes(m.text))
    print('  single-sided: loads, shadow copy, SRLOAD, call (step pointer kept), start in bank 4; refuses a Model B')


def test_double():
    blobs = {k: rnd(n, i) for i, (k, n) in enumerate({'A': 3000, 'B': 12000, 'C': 5000, 'D': 40000, 'E': 160000, 'F': 15000}.items())}
    z = lz4pack.compress(bytes(range(256)) * 12 + rnd(500, 9) + bytes(2000)); raw = lz4pack.decompress(z)[0]
    d = disc.Disc('TWOSIDE', boot_option=2, sides=2, title2='SIDE2')
    d.add('MAIN', blobs['A'], load=0x2000, side=0)
    for k in 'BCDE': d.add('L' + k, blobs[k], load=0x3000)                    # filled: side 0 until it is full, then side 2
    d.add('ONE2', blobs['F'], load=0x3000, side=2)                            # pinned to side 2
    d.add('PACK', z, side=0)
    d.add('NAMES', lambda disc: b''.join(disc.name_entry(n) for n in ('LB', 'LC', 'LD', 'LE', 'ONE2')), load=0x0900, size=40)
    d.loader('!BOOT', [('load', 'PACK', 0x5000), ('unpack', 0x5000, 0x3000, 0), ('srload', 'LB', 6), ('unpack', 0x5000, 0x8000, 7), ('run', 'X2')], org=0x2D00, start=0x1900, mode=135,
             hello='LOADING', lostflag=0x0A02, limit=0x3000)
    d.loader('X2', [('load', 'ONE2', 0x3000)], org=0x2D00, start=0x1A00, check=False, limit=0x3000, side=2)
    d.add('TAIL', b'tail', side=0)
    img = image(d, 'two.dsd')
    print('  ', disctest.check_catalogue(img, boot_option=2, sides=2))
    sd = {n: s for (s, n) in img.files}
    assert sd['MAIN'] == sd['PACK'] == sd['!BOOT'] == sd['TAIL'] == 0 and sd['ONE2'] == 1 and sd['X2'] == 1 and 1 in (sd['LD'], sd['LE']), sd
    names = img.files[(0, 'NAMES')][2]
    for i, n in enumerate(('LB', 'LC', 'LD', 'LE', 'ONE2')):
        e = names[i * 8:i * 8 + 8].rstrip(b'\0'); want = (':2.' if sd[n] == 1 else '') + n + '\r'; assert e.decode() == want, (n, e)
    m = disctest.Master(img, banks=(4, 5, 6, 7)); m.m[0x0A02] = 9
    m.on_run = lambda name, load, ex, data: (_ for _ in ()).throw(StopIteration)
    try: m.run_loader('!BOOT', until=0x1900)
    except StopIteration: pass
    assert m.commands[0] == '*LOAD PACK 5000' and m.commands[-1].startswith('*RUN ') and (':2.X2' in m.commands[-1]), m.commands
    assert m.m[0x0A02] == 0 and m.vdu == [22, 135] and bytes(m.text) == b'LOADING\r\n'
    assert bytes(m.m[0x3000:0x3000 + len(raw)]) == raw, 'unpacked into main RAM'
    print('  double-sided: pinned and filled sides, drive-qualified names, LZ4 into RAM, *RUN of a loader on side 2')
    # the second loader: no check, no mode change, no text; ends at its start
    m = disctest.Master(img, banks=(4, 5, 6, 7), model=1); m.cur = 1
    m.run_loader('X2', until=0x1A00)
    assert m.commands == ['*LOAD :2.ONE2 3000'] and not m.vdu and not m.text and bytes(m.m[0x3000:0x3000 + len(blobs['F'])]) == blobs['F']
    print('  a silent loader (no check, no mode, no text) on side 2 runs on a Model B and loads by drive-qualified name')


def test_unpack_bank():
    data = bytes(range(256)) * 20; z = lz4pack.compress(data)
    d = disc.Disc('LZ', boot_option=2); d.add('Z', z, load=0x4000)
    d.loader('!BOOT', [('load', 'Z', 0x4000), ('unpack', 0x4000, 0x8000, 5)], org=0x2D00, start=0x1900, check=False, limit=0x3000)
    img = image(d, 'lz.ssd'); m = disctest.Master(img, banks=(4, 5)); m.run_loader('!BOOT', until=0x1900)
    assert m.bank(5)[:len(data)] == data and m.rom == 5
    print('  LZ4 into sideways bank 5')


def test_limits():
    d = disc.Disc('BIG', sides=2); d.add('A', bytes(300 * 256), side=0); d.add('B', bytes(300 * 256)); d.add('C', bytes(300 * 256)); d.add('D', bytes(10), side=2)
    d.build(); assert {f[0] for f in d.sides[0]} == {'A', 'B'} and {f[0] for f in d.sides[2]} == {'C', 'D'}, (d.sides[0], d.sides[2])
    d = disc.Disc('BIG'); d.add('A', bytes(500 * 256)); d.add('B', bytes(400 * 256))
    try: d.build(); raise SystemExit('too many sectors for one side not noticed')
    except ValueError: pass
    d = disc.Disc('FIRST', sides=2); d.add('A', bytes(10)); d.add('B', bytes(10)); d.build(first='B'); assert [f[0] for f in d.sides[0]] == ['B', 'A']
    print('  placement: the fill order, pinned files, the side limits, first=')


tmp = tempfile.TemporaryDirectory()
if __name__ == '__main__':
    for t in (test_single, test_double, test_unpack_bank, test_limits): t()
    print('OK')
