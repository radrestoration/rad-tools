# SPDX-License-Identifier: GPL-3.0-only
"""Colours for both directions of a BBC <-> C64 port.

BBC physical colours 0-7 are the eight corners of the RGB cube (bit 0 red, 1 green, 2 blue); the C64 has 16 fixed ones.
BBC_TO_C64 is the hue match used by the BBC-to-C64 ports (Galaforce 2's `bbc_col`): black, red, green, yellow, blue, magenta (C64 purple), cyan, white.
C64_TO_BBC is the nearest BBC colour of each C64 one, used by the C64-to-BBC ports (Alien 3's `C2B`): the greys and browns have no match and go to the
closest bright or dark colour.  `C64_RGB` is VICE's PAL palette as its screenshots show it (what c64shot.py draws); `C64_PEPTO` is Pepto's PAL measurement."""

BBC_RGB = ((0, 0, 0), (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 0, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255))
BBC_NAMES = ('black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white')
C64_NAMES = ('black', 'white', 'red', 'cyan', 'purple', 'green', 'blue', 'yellow', 'orange', 'brown', 'light red', 'dark grey', 'grey', 'light green',
             'light blue', 'light grey')
C64_RGB = ((0, 0, 0), (255, 255, 255), (175, 60, 88), (126, 243, 214), (170, 64, 245), (98, 213, 50), (44, 61, 236), (255, 255, 70), (111, 79, 37),
           (67, 57, 0), (154, 103, 89), (68, 68, 68), (108, 108, 108), (154, 210, 132), (108, 94, 181), (149, 149, 149))
C64_PEPTO = ((0, 0, 0), (255, 255, 255), (0x68, 0x37, 0x2B), (0x70, 0xA4, 0xB2), (0x6F, 0x3D, 0x86), (0x58, 0x8D, 0x43), (0x35, 0x28, 0x79), (0xB8, 0xC7, 0x6F),
             (0x6F, 0x4F, 0x25), (0x43, 0x39, 0x00), (0x9A, 0x67, 0x59), (0x44, 0x44, 0x44), (0x6C, 0x6C, 0x6C), (0x9A, 0xD2, 0x84), (0x6C, 0x5E, 0xB5), (0x95, 0x95, 0x95))
BBC_TO_C64 = (0, 2, 5, 7, 6, 4, 3, 1)
C64_TO_BBC = (0, 7, 1, 6, 5, 2, 4, 3, 3, 1, 1, 4, 7, 2, 4, 7)


def nearest(rgb, palette):
    """index of the colour of `palette` closest to rgb (squared distance)"""
    return min(range(len(palette)), key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb, palette[i])))


def nearest_bbc(rgb): return nearest(rgb, BBC_RGB)
def nearest_c64(rgb, palette=C64_RGB): return nearest(rgb, palette)
