#!/usr/bin/env python3
"""bbc/dfs.py: write -> read round trip, catalogue order, big files, the 31-file / 800-sector limits, the placement.   usage: test_dfs.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bbc'))
import dfs
def rnd(n, seed):
    x = seed; out = bytearray()
    for _ in range(n): x = (x * 1103515245 + 12345) & 0x7FFFFFFF; out.append(x >> 16 & 255)
    return bytes(out)
def main():
    # a .ssd round trip, including a file over 64 KB (the catalogue's extra bits) and load/exec above $FFFF
    f = [('!BOOT', 0, 0, b'*RUN GAME\r'), ('GAME', 0x1100, 0x1100, rnd(9000, 1)), ('BIG', 0x30000 + 0x3000, 0x30000 + 0x3000, rnd(70000, 2)), ('E', 0, 0, b'')]
    ssd = dfs.build_ssd(f, title='TESTTITLE', boot_option=3)
    assert ssd[0:8] == b'TESTTITL' and ssd[0x100:0x104] == b'E\0\0\0' and ssd[0x106] >> 4 == 3
    with tempfile.TemporaryDirectory() as d:
        p = f'{d}/t.ssd'; open(p, 'wb').write(ssd); got = dfs.read_image(p)
        assert set(got) == {(0, n[0]) for n in f}, set(got)
        for name, l, e, data in f: assert got[(0, name)] == (l, e, data), name
        # the catalogue is in descending start-sector order (DFS saves a new file after the last one by that order)
        starts = [ssd[0x100 + 8 * i + 15] | (ssd[0x100 + 8 * i + 14] & 3) << 8 for i in range(1, 5)]
        assert starts == sorted(starts, reverse=True), starts
        print('  .ssd round trip, 70000-byte file, load/exec above 64 KB, catalogue in descending sector order')
        # a .dsd: the sides are interleaved track by track, and both read back
        s0 = [('!BOOT', 0, 0, b'x'), ('A', 0x3000, 0x3000, rnd(5000, 3))]; s2 = [('B', 0x3000, 0x3000, rnd(777, 4)), ('C', 0, 0, rnd(256, 5))]
        dsd = dfs.build_dsd(s0, s2, title='SIDE0', title2='SIDE2', boot_option=3); assert len(dsd) == 2 * 204800
        q = f'{d}/t.dsd'; open(q, 'wb').write(dsd); g = dfs.read_image(q)
        assert {k for k in g} == {(0, '!BOOT'), (0, 'A'), (1, 'B'), (1, 'C')}, set(g)
        assert g[(0, 'A')][2] == s0[1][3] and g[(1, 'B')][2] == s2[0][3]
        assert dsd[0:8] == b'SIDE0\0\0\0' and dsd[2560:2568] == b'SIDE2\0\0\0' and dsd[0x106] >> 4 == 3 and dsd[2560 + 0x106] >> 4 == 0
        assert dfs.lookup(g, ':2.B\r')[2] == s2[0][3] and dfs.lookup(g, 'A', 0)[2] == s0[1][3] and dfs.lookup(g, 'B', 1)[2] == s2[0][3]
        assert dfs.dfs_path(2, 'B') == ':2.B\r' and dfs.dfs_path(0, 'A') == 'A\r'
        print('  .dsd: sides interleaved by track, both read back, :2. names resolve to side 2')
    # limits of one side
    try: dfs.build_ssd([(f'F{i}', 0, 0, b'x') for i in range(32)]); raise SystemExit('32 files accepted')
    except ValueError: pass
    try: dfs.build_ssd([('F', 0, 0, bytes(799 * 256))]); raise SystemExit('a file over 798 sectors accepted')
    except ValueError: pass
    # placement: fixed files and `first` on side 0, the rest in order as far as they fit, then side 2
    fixed = [('!BOOT', b'x'), ('GAME', bytes(300 * 256))]
    lv = [(f'L{i}', bytes(100 * 256)) for i in range(10)]
    sd = dfs.place(fixed, lv, first='L7')
    names0 = [n for n, _ in sd[0]]; names2 = [n for n, _ in sd[2]]
    assert names0[:2] == ['!BOOT', 'GAME'] and names0[2] == 'L7', names0
    assert names0 == ['!BOOT', 'GAME', 'L7', 'L0', 'L1', 'L2'] and names2 == ['L3', 'L4', 'L5', 'L6', 'L8', 'L9'], (names0, names2)
    used = lambda s: sum(dfs.sectors(d) for _, d in sd[s]) + 2
    assert used(0) <= 800 and used(2) <= 800
    many = dfs.place([('!BOOT', b'x')], [(f'F{i}', b'y') for i in range(40)])
    assert len(many[0]) == 31 and len(many[2]) == 10, (len(many[0]), len(many[2]))
    try: dfs.place([], [(f'B{i}', bytes(500 * 256)) for i in range(4)]); raise SystemExit('too much accepted')
    except ValueError: pass
    try: dfs.place([('GAME', bytes(799 * 256 - 2 * 256))], [('T', bytes(10 * 256))], first='T'); raise SystemExit('first not on side 0 accepted')
    except ValueError: pass
    print('  placement: fixed + first on side 0, 31-file and 800-sector limits, overflow to side 2, refusal when nothing fits')
    print('dfs.py: all passed')
main()
