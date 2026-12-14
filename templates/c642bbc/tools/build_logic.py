#!/usr/bin/env python3
"""Translate the C64 original's game logic for the BBC (rad-tools c64-on-bbc): a skeleton.

What is here is the shape of the build; Alien 3 (`tools/build_bbc_logic.py`) and Altered Beast are the worked examples.  `translate` and `c64` are the port's stand-ins for
rad-tools/c64-on-bbc/translate.py and c64.py; `radtools` finds the rad-tools folder.

    1. T.run_pds2ca65(radtools.RAD, include_dir, out, 'unit', files)     PDS source -> ca65   (or your own front end for another source format)
    2. T.edit(out, 'FILE.s', lambda s: T.entry(s, 'JOYGET', 'jmp HAL_JOYGET'))      the patches: counted, so a change in the source fails the build
       c64.retarget_chips(s, 'CHIPS')                                  the VIC / SID / CIA addresses into the RAM block (hal/chips.inc: CHIPS_BLOCK)
    3. T.link(radtools.RAD, f'{out}/unit.s', ['ST_LEVEL=1'])            the .bin per ORG block and the .dbg
The 6502 side (key mask -> joystick variables, the 50 Hz tick, SID -> SN) is rad-tools/c64-on-bbc/hal/*.inc; the test side is c64-on-bbc/sim (logicsim.Game.start_level starts
at any level).  See c64-on-bbc/README.md and HAL.md."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import radtools                                  # RAD: the rad-tools folder
import translate as T                            # noqa: F401  (used once the patches are written)
import c64                                       # noqa: F401


def main():
    src = os.path.join(ROOT, 'upstream')
    if not os.path.isdir(src):
        sys.exit('upstream/ not found: put the C64 original\'s source there (it is not shipped; see NOTES.md), then write the patches in this file')
    print('translate the source in', src, 'with', radtools.RAD, '- write the steps above')


main()
