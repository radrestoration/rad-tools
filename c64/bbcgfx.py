#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""BBC pictures and sprites -> C64 data, for BBC-to-C64 ports (from the Polymer Picker port).

Library (the port's own one-off script calls these; the results are committed to the port as .inc / .bin):
  mode2_shape(data, cols, depth)       a MODE 2 sprite stored column by column (the plotshape layout: `cols` 2-pixel byte columns, `depth` bytes each)
                                       -> rows of BBC logical colours 0-15, (2 * cols) pixels across
  mode1_picture(data)                  a MODE 1 screen dump (640 bytes a cell row) -> rows of logical colours 0-3, 320 across
  mode2_glyph(bits, colour)            an 8 x 8 character (8 bytes, VDU 23 order) -> rows of colour / 0
  mc_shape(rows, cmap)                 rows of BBC colours -> a software sprite for the C64 multicolour bitmap, pre-shifted:
                                       (w0, bytes0, w1, bytes1): w bytes across, stored byte column by byte column (each `len(rows)` bytes);
                                       variant 1 starts 2 pixels (half a byte) to the right, for odd 2-pixel X positions.
                                       cmap: BBC colour -> 2-bit code (missing colours are 0, the background)
  mc_sprites(rows, cmap, overlay=())   rows (up to 21) -> 64-byte multicolour sprite blocks, 12 pixels each, left to right; colours in `overlay`
                                       go to one X-expanded hires sprite (24 pixels across, one bit a pixel) as the last block, or None if there are none
  hires_picture(rows, colours, y0, h)  a 320-wide picture -> C64 hires bitmap (8000 bytes for h=200) and screen RAM (fg << 4 | bg): in each 8 x 8 cell the
                                       two commonest colours are kept and the others go to the nearer of the two by `order` (darkest to lightest)

CLI:  bbcgfx.py show-mode2 FILE COLS DEPTH       print a MODE 2 sprite as hex digits, one per pixel
      bbcgfx.py show-mode1 FILE OUT.png          a MODE 1 dump as a PNG (black, blue, cyan, white)"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'common'))
from modes import mode2_unpack, mode5_unpack, mc_pack   # noqa: E402


def mode2_shape(data, cols, depth):
    rows = [[0] * (2 * cols) for _ in range(depth)]
    for c in range(cols):
        for y in range(depth):
            left, right = mode2_unpack(data[c * depth + y])
            rows[y][2 * c], rows[y][2 * c + 1] = left, right
    return rows


def mode1_picture(data):
    nrows = len(data) // 640
    rows = [[0] * 320 for _ in range(nrows * 8)]
    for r in range(nrows):
        for c in range(80):
            for l in range(8):
                for p, v in enumerate(mode5_unpack(data[r * 640 + c * 8 + l])):
                    rows[r * 8 + l][c * 4 + p] = v
    return rows


def mode2_glyph(bits, colour):
    return [[colour if (b >> (7 - x)) & 1 else 0 for x in range(8)] for b in bits]


def _mc_bytes(rows, cmap, shift):
    width = len(rows[0]) + shift
    w = (width + 3) // 4
    out = bytearray()
    for bc in range(w):
        for row in rows:
            px = []
            for k in range(4):
                x = bc * 4 + k - shift
                px.append(cmap.get(row[x], 0) if 0 <= x < len(row) else 0)
            out.append(mc_pack(px))
    return w, bytes(out)


def mc_shape(rows, cmap):
    w0, b0 = _mc_bytes(rows, cmap, 0)
    w1, b1 = _mc_bytes(rows, cmap, 2)
    return w0, b0, w1, b1


def mc_sprites(rows, cmap, overlay=()):
    assert len(rows) <= 21
    width = len(rows[0])
    blocks = []
    for x0 in range(0, width, 12):
        blk = bytearray(64)
        for y, row in enumerate(rows):
            for b in range(3):
                px = [cmap.get(row[x], 0) if x < width else 0 for x in range(x0 + 4 * b, x0 + 4 * b + 4)]
                blk[y * 3 + b] = mc_pack(px)
        blocks.append(bytes(blk))
    ov = None
    if overlay:
        assert width <= 24
        blk = bytearray(64)
        for y, row in enumerate(rows):
            for x, v in enumerate(row):
                if v in overlay: blk[y * 3 + x // 8] |= 0x80 >> (x % 8)
        ov = bytes(blk)
    return blocks, ov


def hires_picture(rows, colours, y0, h, order=None):
    """colours: logical -> C64 colour; order: logical colours darkest first (default 0, 1, 2, ...)"""
    order = list(order or range(len(colours)))
    rank = {c: i for i, c in enumerate(order)}
    bitmap, screen = bytearray(), bytearray()
    for r in range(h // 8):
        for c in range(40):
            cnt = {}
            for l in range(8):
                for p in range(8):
                    v = rows[y0 + r * 8 + l][c * 8 + p]
                    cnt[v] = cnt.get(v, 0) + 1
            top = sorted(cnt, key=lambda k: (-cnt[k], rank[k]))
            a, b = top[0], top[1] if len(top) > 1 else top[0]
            if rank[a] > rank[b]: a, b = b, a          # a the darker (background), b the lighter (foreground)
            for l in range(8):
                v = 0
                for p in range(8):
                    q = rows[y0 + r * 8 + l][c * 8 + p]
                    fg = q == b if q in (a, b) else abs(rank[q] - rank[b]) < abs(rank[q] - rank[a])
                    v = v << 1 | fg
                bitmap.append(v)
            screen.append(colours[b] << 4 | colours[a])
    return bytes(bitmap), bytes(screen)


def main():
    a = sys.argv[1:]
    if a and a[0] == 'show-mode2':
        for row in mode2_shape(open(a[1], 'rb').read(), int(a[2]), int(a[3])):
            print(''.join('%x' % v if v else '.' for v in row))
    elif a and a[0] == 'show-mode1':
        from PIL import Image
        rows = mode1_picture(open(a[1], 'rb').read())
        im = Image.new('RGB', (320, len(rows)))
        rgb = ((0, 0, 0), (0, 0, 255), (0, 255, 255), (255, 255, 255))
        for y, row in enumerate(rows):
            for x, v in enumerate(row): im.putpixel((x, y), rgb[v])
        im.save(a[2])
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
