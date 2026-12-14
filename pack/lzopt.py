#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""LZ77 parsed for the smallest result, with short and long copies (Codename Droid's loading screens; the 6502 side is its hal/c64/intro unpacker).
The format is in compress()'s description.
usage: lzopt.py in out        (library: compress(data) -> bytes, decompress(bytes, size) -> bytes)"""
import sys


def compress(data):
    """LZ77, parsed for the smallest result:
         0nnnnnnn          n + 1 literal bytes follow (1-128)
         100lllll oooooooo copy l + 3 bytes (3-34) from o + 1 bytes back (1-256)
         11llllll lo hi    copy l + 4 bytes (4-67) from lo + hi * 256 bytes back
       (a copy may overlap the bytes being written)"""
    n = len(data)
    heads = {}
    near = [None] * n               # at each position: {length: nearest offset}
    for i in range(n):
        best = {}
        for j in reversed(heads.get(bytes(data[i:i + 3]), [])[-300:]):
            ln = 0
            while i + ln < n and ln < 67 and data[j + ln] == data[i + ln]:
                ln += 1
            for l in range(3, ln + 1):
                best.setdefault(l, i - j)
        near[i] = best
        heads.setdefault(bytes(data[i:i + 3]), []).append(i)
    inf = float("inf")
    # M[i], L[i]: the cheapest way to have written the first i bytes ending with a copy, or with a run of literals
    M, L = [inf] * (n + 1), [inf] * (n + 1)
    fromM, fromL = [None] * (n + 1), [None] * (n + 1)
    M[0] = 0
    for i in range(n):
        base = min(M[i], L[i])
        if base == inf:
            continue
        for k in range(1, min(128, n - i) + 1):                # a run of k literals: a token and k bytes
            c = base + 1 + k
            if c < L[i + k]:
                L[i + k], fromL[i + k] = c, (i, k)
        for l, off in near[i].items():
            if off <= 256 and l <= 34:
                c = base + 2
            elif l >= 4:
                c = base + 3
            else:
                continue
            if c < M[i + l]:
                M[i + l], fromM[i + l] = c, (i, l, off)
    steps = []
    i, last = n, ("M" if M[n] <= L[n] else "L")
    while i > 0:
        if last == "M":
            j, l, off = fromM[i]
            steps.append((l, off))
            i = j
        else:
            j, k = fromL[i]
            steps.extend([None] * k)
            i = j
        last = "M" if M[i] <= L[i] else "L"
    steps.reverse()
    out, lit, i = bytearray(), bytearray(), 0

    def flush():
        k = 0
        while k < len(lit):
            m = min(128, len(lit) - k)
            out.append(m - 1)
            out.extend(lit[k:k + m])
            k += m
        lit.clear()
    for h in steps:
        if h is None:
            lit.append(data[i])
            i += 1
            continue
        flush()
        l, off = h
        if off <= 256 and l <= 34:
            out.append(0x80 | (l - 3))
            out.append(off - 1)
        else:
            out.append(0xc0 | (l - 4))
            out.append(off & 255)
            out.append(off >> 8)
        i += l
    flush()
    return bytes(out)


def decompress(comp, size):
    out = bytearray()
    i = 0
    while len(out) < size:
        t = comp[i]
        i += 1
        if t < 128:
            out.extend(comp[i:i + t + 1])
            i += t + 1
            continue
        if t & 0x40:
            ln, off = (t & 63) + 4, comp[i] | comp[i + 1] << 8
            i += 2
        else:
            ln, off = (t & 31) + 3, comp[i] + 1
            i += 1
        for _ in range(ln):
            out.append(out[-off])
    assert len(out) == size
    return bytes(out)


if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); z = compress(d); assert decompress(z, len(d)) == d
    open(sys.argv[2], 'wb').write(z)
