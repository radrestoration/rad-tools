# SPDX-License-Identifier: GPL-3.0-only
"""Screen modes of both machines and the pixel packing between them.

BBC: a byte holds its pixels with each pixel's colour bits spread over the byte (MODE 5 / 1, 2 bits a pixel: pixel n is bit 7-n (high) and bit 3-n (low); MODE 2,
4 bits a pixel: the left pixel is bits 7 5 3 1, the right 6 4 2 0, high bit first; MODE 4 / 0 are 1 bit a pixel).  C64 multicolour and hires keep a pixel's bits side
by side (multicolour: pixel n is bits 7-2n, 6-2n).  Both machines lay a bitmap out in cells: 8 consecutive bytes are one cell's 8 pixel rows, so a BBC MODE 5 screen
and a C64 multicolour bitmap have the same shape (CrazeeRider's and Galaforce 2's conversions are a per-byte bit shuffle and nothing else)."""

# BBC modes: (pixels across, rows of 8 lines, bits per pixel, bytes per cell row)   (text rows x 8 lines; MODE 7 is teletext, not here)
BBC_MODES = {0: (640, 32, 1, 640), 1: (320, 32, 2, 640), 2: (160, 32, 4, 640), 3: (640, 25, 1, 640), 4: (320, 32, 1, 320), 5: (160, 32, 2, 320)}
# C64 bitmap modes: pixels across, rows, bits per pixel, bytes per cell row
C64_MODES = {'hires': (320, 25, 1, 320), 'multicolour': (160, 25, 2, 320)}


def mode5_unpack(b):
    """BBC MODE 5 / 1 byte -> 4 pixel values 0-3, left to right"""
    return tuple((((b >> (7 - n)) & 1) << 1) | ((b >> (3 - n)) & 1) for n in range(4))


def mode5_pack(px):
    b = 0
    for n, v in enumerate(px): b |= ((v >> 1) & 1) << (7 - n) | (v & 1) << (3 - n)
    return b


def mode2_unpack(b):
    """BBC MODE 2 byte -> (left, right) pixel values 0-15"""
    left = sum(((b >> s) & 1) << k for k, s in zip((3, 2, 1, 0), (7, 5, 3, 1)))
    right = sum(((b >> s) & 1) << k for k, s in zip((3, 2, 1, 0), (6, 4, 2, 0)))
    return left, right


def mode2_pack(left, right):
    b = 0
    for k, s in zip((3, 2, 1, 0), (7, 5, 3, 1)): b |= ((left >> k) & 1) << s
    for k, s in zip((3, 2, 1, 0), (6, 4, 2, 0)): b |= ((right >> k) & 1) << s
    return b


def mode4_unpack(b): return tuple((b >> (7 - n)) & 1 for n in range(8))


def mc_unpack(b):
    """C64 multicolour byte -> 4 pixel values 0-3"""
    return tuple((b >> (6 - 2 * n)) & 3 for n in range(4))


def mc_pack(px):
    b = 0
    for n, v in enumerate(px): b |= (v & 3) << (6 - 2 * n)
    return b


def bbc5_to_c64mc(b):
    """one BBC MODE 5 byte -> the C64 multicolour byte of the same four pixel values (Galaforce 2's bbcpix.conv)"""
    return mc_pack(mode5_unpack(b))


def c64mc_to_bbc5(b): return mode5_pack(mc_unpack(b))


def convert_bytes(data, f=bbc5_to_c64mc): return bytes(f(b) for b in data)


def cell_offset(x_byte, y, cell_row_bytes):
    """offset in a cell-ordered bitmap of byte column x_byte, pixel row y (8 bytes a cell, cells across a row, rows of cells): the same for both machines"""
    return (y >> 3) * cell_row_bytes + x_byte * 8 + (y & 7)


# ---- VIC-II ----
def vic_bank(dd00): return (3 - (dd00 & 3)) * 0x4000
def vic_matrix(d018, bank=0): return bank + (d018 >> 4) * 0x400
def vic_bitmap(d018, bank=0): return bank + ((d018 >> 3) & 1) * 0x2000
def vic_charset(d018, bank=0): return bank + ((d018 >> 1) & 7) * 0x800
def vic_d018(matrix, bitmap=None, charset=None, bank=0):
    """$D018 for a screen matrix at `matrix` and a bitmap at `bitmap` (or a charset at `charset`), addresses within the 16 KB bank"""
    v = ((matrix - bank) >> 10) << 4
    if bitmap is not None: v |= (((bitmap - bank) >> 13) & 1) << 3
    if charset is not None: v |= (((charset - bank) >> 11) & 7) << 1
    return v


def vic_dd00(bank_base, port=3): return (port & ~3) | (3 - (bank_base >> 14))
