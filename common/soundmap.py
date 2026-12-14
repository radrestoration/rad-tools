# SPDX-License-Identifier: GPL-3.0-only
"""The SN76489 <-> SID conversion numbers and tables, for both directions (BBC-to-C64 ports turn the BBC's sound into SID registers, C64-to-BBC ports the SID's
into SN writes).  Before this every port recomputed the clocks and `125000 * 2^24 / clock` itself.

    CLOCK_PAL, CLOCK_NTSC      the SID's (and the C64 CPU's) clock; SN_HZ the SN76489's tone divider: frequency = 125000 / period (4 MHz / 32)
    sid_reg(hz, clock)         SID frequency register for hz (and sid_hz back);  sn_period(hz), sn_hz(period)
    sid_reg_from_sn_period(p, clock), sn_period_from_sid_reg(reg, clock)       the two chips' own numbers, one into the other
    bbc_pitch_hz(p)            the BBC SOUND command's pitch (4 per semitone, 53 = middle C) as Hz
    SN_ATT_DB, sn_att_for_level(level)   attenuation steps (2 dB) for a 0-15 linear level, as the SID-to-SN side uses

tables_inc() is the part used by hal/sid2sn.s (from the Alien 3 port): SID -> SN76489.

    SN period = 125000 / Hz;  SID Hz = register * 985248 / 2^24;  the register is normalised to $8000..$FFFF and looked up in 128 steps.
    SID attack / decay / release times in ms -> an envelope step per 20 ms tick; attenuation in 2 dB steps (0 = loud .. 15 = off).
tables_inc() is the text of the `sndtabs.inc` the sound code includes: r_nlo, r_nhi (period low / high bytes), r_atk, r_dec (envelope steps per tick), r_att."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math

CLOCK_PAL, CLOCK_NTSC = 985248, 1022727
SN_CLOCK = 4_000_000; SN_HZ = SN_CLOCK // 32                  # 125000: the SN76489's tone frequency is SN_HZ / period (10 bit period)
SN_ATT_DB = 2


def sid_reg(hz, clock=CLOCK_PAL): return min(65535, round(hz * 2**24 / clock))
def sid_hz(reg, clock=CLOCK_PAL): return reg * clock / 2**24
def sn_period(hz): return max(1, min(1023, round(SN_HZ / hz)))
def sn_hz(period): return SN_HZ / period
def sid_reg_from_sn_period(period, clock=CLOCK_PAL): return min(65535, round(SN_HZ / period * 2**24 / clock))
def sn_period_from_sid_reg(reg, clock=CLOCK_PAL): return max(1, min(1023, round(SN_HZ * 2**24 / clock / reg))) if reg else 1023
def bbc_pitch_hz(p, middle_c=261.626): return middle_c * 2 ** ((p - 53) / 48)        # (a port that tuned to another middle C passes it)
def sn_att_for_level(level):
    """SN attenuation (0 loud .. 15 off) for a linear 0-15 level: 2 dB a step, 0 is off"""
    return 15 if level <= 0 else min(15, round(-10 * math.log10(level / 15)))       # (20 log10 ratio dB, 2 dB a step)

ATTACK_MS = (2, 8, 16, 24, 38, 56, 68, 80, 100, 250, 500, 800, 1000, 3000, 5000, 8000)      # SID attack times


def _row(v): return '    .byte ' + ', '.join(f'${x:02X}' for x in v) + '\n'
def _rows(n, v): return f'{n}:\n' + ''.join(_row(v[i:i + 16]) for i in range(0, len(v), 16))


def tables_inc():
    period = [round(SN_HZ * 2**24 / CLOCK_PAL * 256 / (0x8000 + i * 256 + 128)) for i in range(128)]
    step = lambda t: max(1, min(255, round(255 * 20 / t)))
    att = [15] + [min(15, round(-10 * math.log10(v / 15))) for v in range(1, 16)]       # 2 dB a step
    return (_rows('r_nlo', [p & 255 for p in period]) + _rows('r_nhi', [p >> 8 for p in period])
            + _rows('r_atk', [step(t) for t in ATTACK_MS]) + _rows('r_dec', [step(3 * t) for t in ATTACK_MS]) + _rows('r_att', att))
