# SPDX-License-Identifier: GPL-3.0-only
"""Screen -> PNG for both machines, from memory (no emulator): what a headless test or a build tool can show.

    write_png(path, rgb)                       rgb: (height, width, 3) uint8 array (numpy), no PIL needed
    bbc_pixels(mem, mode, start, ...)          -> (height, width) logical colours of a BBC screen in memory (MODE 0-5, wrap at the top of RAM)
    bbc_rgb(px, palette=None, mode=5)          logical colours -> RGB through a logical -> physical palette (default: the mode's power-on one)
    bbc_shot(path, mem, mode, start, ...)      both, with the pixels doubled across for the modes whose pixels are twice as wide as high (MODE 2 and 5)
    c64_bitmap_shot(path, mem, ...)            the C64 multicolour or hires bitmap as the VIC-II shows it from mem (bank, matrix, bitmap, colour RAM, border, background)
    c64shot                                    the full model with sprites from a log of VIC writes (module c64shot, needs PIL): render(mem, events, first_line, lines, cpl, path)

Pixel packing and geometry are modes.py's; colours palette.py's."""
import os, struct, sys, zlib
HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import modes as M, palette as P


def write_png(path, rgb):
    rgb = np.ascontiguousarray(rgb, dtype=np.uint8); h, w = rgb.shape[:2]
    raw = b''.join(b'\0' + rgb[y].tobytes() for y in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


# power-on logical -> physical colours of the modes
DEFAULT_BBC_PALETTE = {0: (0, 7), 3: (0, 7), 4: (0, 7), 1: (0, 1, 3, 7), 5: (0, 1, 3, 7), 2: tuple(range(8)) * 2}


def bbc_pixels(mem, mode, start=None, size=None, wrap_at=0x8000):
    """logical colours of the screen at `start` (default: the mode's usual start), `size` bytes (default: the mode's), wrapping at wrap_at as the hardware does"""
    width, rows, bpp, cellrow = M.BBC_MODES[mode]
    total = size or cellrow * rows
    if start is None: start = wrap_at - (0x5000 if mode in (0, 1, 2) else 0x2800)
    px_per_byte = 8 // bpp
    out = np.zeros((rows * 8, width), np.uint8)
    for i in range(total):
        a = start + i
        while a >= wrap_at: a -= (total if total else 1)
        b = mem[a]; cell, line = divmod(i, 8); row, col = divmod(cell, cellrow // 8)
        if bpp == 2: px = M.mode5_unpack(b)
        elif bpp == 4: px = M.mode2_unpack(b)
        else: px = M.mode4_unpack(b)
        x = col * px_per_byte
        if x + px_per_byte <= width and row * 8 + line < rows * 8: out[row * 8 + line, x:x + px_per_byte] = px
    return out


def bbc_rgb(px, palette=None, mode=5):
    pal = palette or DEFAULT_BBC_PALETTE[mode]
    lut = np.array([P.BBC_RGB[pal[i] & 7] for i in range(len(pal))], np.uint8)
    return lut[np.minimum(px, len(pal) - 1)]


def bbc_shot(path, mem, mode=5, start=None, palette=None, size=None, scale=1):
    rgb = bbc_rgb(bbc_pixels(mem, mode, start, size), palette, mode)
    if mode in (2, 5): rgb = rgb.repeat(2, 1)                       # pixels are twice as wide as high
    if scale > 1: rgb = rgb.repeat(scale, 0).repeat(scale, 1)
    write_png(path, rgb); return rgb


def c64_bitmap_shot(path, mem, colours=P.C64_RGB, border=None, scale=1):
    """$D011 bit 5 bitmap mode, $D016 bit 4 multicolour: 320x200 (multicolour pixels doubled across); sprites are not drawn (c64shot has them)"""
    d011, d016, d018, dd00 = mem[0xD011], mem[0xD016], mem[0xD018], mem[0xDD00]
    assert d011 & 0x20, 'not a bitmap mode'
    mc = bool(d016 & 0x10); bank = M.vic_bank(dd00); matrix = M.vic_matrix(d018, bank); bitmap = M.vic_bitmap(d018, bank)
    bg = mem[0xD021] & 15; img = np.zeros((200, 320, 3), np.uint8)
    for cy in range(25):
        for cx in range(40):
            m = mem[matrix + cy * 40 + cx]; col = mem[0xD800 + cy * 40 + cx] & 15
            for line in range(8):
                b = mem[bitmap + cy * 320 + cx * 8 + line]
                if mc:
                    cs = (bg, m >> 4, m & 15, col)
                    for n, v in enumerate(M.mc_unpack(b)): img[cy * 8 + line, cx * 8 + 2 * n:cx * 8 + 2 * n + 2] = colours[cs[v]]
                else:
                    for n in range(8): img[cy * 8 + line, cx * 8 + n] = colours[(m & 15) if (b >> (7 - n)) & 1 == 0 else (m >> 4)]
    if scale > 1: img = img.repeat(scale, 0).repeat(scale, 1)
    write_png(path, img); return img
