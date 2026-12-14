# SPDX-License-Identifier: GPL-3.0-only
"""PAL / NTSC timing numbers for tests and speed checks (the 6502 side is timing.s)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import target as T


def frame_cycles(standard='pal', target='c64'):
    cpl, lines, _ = T.get(target).standards[standard]; return cpl * lines
def fps(standard='pal', target='c64'):
    _, _, clock = T.get(target).standards[standard]; return clock / frame_cycles(standard, target)
def ticks_per_second(standard, rate=50):
    """a port written for a `rate` Hz machine (the BBC's 50): how many of this machine's frames count as a tick: all of them when it runs at `rate`; on NTSC 5 of every 6"""
    return min(fps(standard), rate)
def skip_every(standard='ntsc', rate=50):
    """NTSC at 60 Hz for a 50 Hz game: every this-many-th frame does not count (6); 0 = none (PAL)"""
    f = fps(standard); return round(f / (f - rate)) if f > rate + 1 else 0
