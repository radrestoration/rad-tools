#!/usr/bin/env python3
"""The built PRG runs on rad-tools' C64 machine: the raster interrupt counts frames, PAL and NTSC are told apart, the border steps once a tick.
usage: test_smoke.py [build dir]    (`import simc64` is the port's stand-in for rad-tools/common/simc64.py)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import simc64

B = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'build', 'c64')


def main():
    for std in ('pal', 'ntsc'):
        m = simc64.C64(std)
        m.load_prg(f'{B}/game.prg')
        for line in open(f'{B}/game.lbl'):                    # ld65 -Ln: "al 000812 .start"
            p = line.split()
            if len(p) == 3 and p[0] == 'al': m.sym[p[2].lstrip('.')] = int(p[1], 16)
        m.cpu.pc = m.sym['start']; m.cpu.sp = 0xFF
        m.run_frames(120)
        ticks = m.v('ticks')
        want = 120 * (50 / 60 if std == 'ntsc' else 1.0)
        assert abs(ticks - want) <= 8 and m.v('c64_ntsc') == (0x80 if std == 'ntsc' else 0), (std, ticks, want, m.v('c64_ntsc'))
        print(f'  {std}: {m.irqs} frames, {ticks} ticks (a BBC game would have had {round(want)})')
    print('OK')


main()
