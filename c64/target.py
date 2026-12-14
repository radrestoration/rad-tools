# SPDX-License-Identifier: GPL-3.0-only
"""The C64 as a target for a BBC-to-C64 port, behind one description, so a VIC-20 or a C16 / Plus/4 could be added as another Target later (not built now).

A port names its target in tools.cfg (TARGET=c64, the default); the kit's tools and the templates ask the Target for the facts that differ between machines instead of
writing them in: the video standards (cycles a line, lines a frame, CPU clock: timing.s / timing.py use these), the load address of a BASIC-started program, the sound
chip (the sound tables module and driver for it), the disk format, the KERNAL entry points, the memory the program may use.  `get(name)` returns the Target."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Target:
    name: str
    standards: dict                      # name -> (cycles a line, lines a frame, CPU clock Hz)
    basic_start: int                     # where a BASIC program starts (the load address of a PRG started with RUN)
    sound: str                           # 'sid': c64/sid.s and common/soundmap.py
    disk: str                            # 'd64': c64/d64.py
    screen_modes: tuple                  # names understood by common/modes.py C64_MODES
    kernal: dict = field(default_factory=dict)       # name -> entry address
    free_ram: tuple = (0x0801, 0xCFFF)   # what a game may use with the KERNAL and BASIC ROMs banked out as it likes


C64 = Target(
    name='c64',
    standards={'pal': (63, 312, 985248), 'ntsc': (65, 263, 1022727)},
    basic_start=0x0801, sound='sid', disk='d64', screen_modes=('hires', 'multicolour'),
    kernal=dict(SETLFS=0xFFBA, SETNAM=0xFFBD, OPEN=0xFFC0, CLOSE=0xFFC3, CHKIN=0xFFC6, CHKOUT=0xFFC9, CLRCHN=0xFFCC, CHRIN=0xFFCF, CHROUT=0xFFD2, LOAD=0xFFD5, SAVE=0xFFD8,
                SETTIM=0xFFDB, RDTIM=0xFFDE, STOP=0xFFE1, GETIN=0xFFE4, CLALL=0xFFE7, SCNKEY=0xFF9F, READST=0xFFB7),
)
TARGETS = {'c64': C64}


def get(name='c64'):
    try: return TARGETS[name]
    except KeyError: raise SystemExit(f'unknown target {name!r}: this kit has {sorted(TARGETS)}')
