# SPDX-License-Identifier: GPL-3.0-only
"""Everything about the source machine being a C64: where the chips sit in the translated code, and the original's names for them.
A port of another machine would add a sibling of this file (its own chips, its own names) and keep translate.py and the hal/ contract (HAL.md).

The C64's VIC-II, SID and CIAs are not on the BBC: the translated logic's accesses to them go to a block of RAM (hal/chips.inc, CHIPS_BLOCK) that the port's
renderer and sound code read.  CHIP_OFFSETS is the layout of that block (hal/chips.inc has the same numbers; tests/test_c64_on_bbc.py checks they agree)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translate import setaddr, sub

CHIP_LEN = 102
CHIP_OFFSETS = (('VIC', 0x00), ('SID', 0x30), ('CIA1', 0x4A), ('CIA1ICR', 0x57), ('CIA1CRA', 0x58), ('CIA1CRB', 0x59), ('BANK', 0x5A),
                ('CIA2ICR', 0x5B), ('CIA2CRA', 0x5C), ('CIA2CRB', 0x5D), ('SPRITE0', 0x5E))
JOY_VARS = ('UP', 'DOWN', 'LEFT', 'RIGHT', 'FIRE', 'SELECT')          # the original's joystick variables, in the order of the bits of the key mask (hal/input.inc)
VIC_SPRITE_COLOUR0 = 0x27                                              # VIC registers $27-$2E: sprite colours; $25/$26: the two shared colours


def retarget_chips(s, base='R_STAND', sprite_pointers_at='SCREEN1 + $3F8'):
    """in the translated hardware-definitions file (C64.s): the chip addresses become `base` + offset, and the sprite pointers (which the C64 kept at the end of
    the text screen) move to the block too"""
    for name, off in CHIP_OFFSETS:
        if name == 'SPRITE0': s = sub(s, f'SPRITE0 = {sprite_pointers_at}', f'SPRITE0 = {base}+${off:02X}')
        else: s = setaddr(s, name, base if off == 0 else f'{base}+${off:02X}')
    return s
