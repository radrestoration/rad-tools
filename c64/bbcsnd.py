#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The pitch tables for c64/bbcsnd.s: the SID frequency register for each BBC SOUND pitch 0-255 (53 = middle C, tuned to 261.63 Hz, 4 a semitone), for the
PAL and the NTSC clock, as ca65 source.  Pitches above the SID's range stay at $FFFF.  c64/bbcsnd_pitch.inc is this script's output, kept in rad-tools so a
port needs no build step for it:

    python3 c64/bbcsnd.py > c64/bbcsnd_pitch.inc

tests/test_c64.py checks the two agree."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'common'))
import soundmap

MIDDLE_C = 261.63           # as the Tutankhamen and Block Blitz ports (and Santa's Sleigh's beeps) were tuned


def regs(clock):
    return [soundmap.sid_reg(soundmap.bbc_pitch_hz(p, MIDDLE_C), clock) for p in range(256)]


def _table(name, values):
    lines = []
    for i in range(0, 256, 16):
        head = f'{name}:'.ljust(14) if i == 0 else ' ' * 14
        lines.append(head + '.byte ' + ','.join(f'${v:02X}' for v in values[i:i + 16]))
    return lines


def pitch_inc():
    out = []
    for std, clock in (('pal', soundmap.CLOCK_PAL), ('ntsc', soundmap.CLOCK_NTSC)):
        r = regs(clock)
        out += _table(f'pitch_{std}_lo', [v & 255 for v in r])
        out += _table(f'pitch_{std}_hi', [v >> 8 for v in r])
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    sys.stdout.write(pitch_inc())
