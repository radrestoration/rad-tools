# SPDX-License-Identifier: GPL-3.0-only
"""The tables for hal/sid2sn.s (from the Alien 3 port): SID -> SN76489.

    SN period = 125000 / Hz;  SID Hz = register * 985248 / 2^24;  the register is normalised to $8000..$FFFF and looked up in 128 steps.
    SID attack / decay / release times in ms -> an envelope step per 20 ms tick; attenuation in 2 dB steps (0 = loud .. 15 = off).
tables_inc() is the text of the `sndtabs.inc` the sound code includes: r_nlo, r_nhi (period low / high bytes), r_atk, r_dec (envelope steps per tick), r_att."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math

ATTACK_MS = (2, 8, 16, 24, 38, 56, 68, 80, 100, 250, 500, 800, 1000, 3000, 5000, 8000)      # SID attack times


def _row(v): return '    .byte ' + ', '.join(f'${x:02X}' for x in v) + '\n'
def _rows(n, v): return f'{n}:\n' + ''.join(_row(v[i:i + 16]) for i in range(0, len(v), 16))


def tables_inc():
    period = [round(125000 * 2**24 / 985248 * 256 / (0x8000 + i * 256 + 128)) for i in range(128)]
    step = lambda t: max(1, min(255, round(255 * 20 / t)))
    att = [15] + [min(15, round(-10 * math.log10(v / 15))) for v in range(1, 16)]       # 2 dB a step
    return (_rows('r_nlo', [p & 255 for p in period]) + _rows('r_nhi', [p >> 8 for p in period])
            + _rows('r_atk', [step(t) for t in ATTACK_MS]) + _rows('r_dec', [step(3 * t) for t in ATTACK_MS]) + _rows('r_att', att))
