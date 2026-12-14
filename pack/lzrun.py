#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""LZ with literal runs and 16-bit offsets (CrazeeRider's attract pictures; the 6502 side is CrazeeRider's src-c64 unpacker).

Stream of items, ended by $FF 0 0:
  0nnnnnnn                n + 1 literal bytes follow (1-128)
  1lllllll lo hi          copy l + 3 bytes (4-129, $FF excepted) from lo + hi * 256 bytes back (a copy may overlap the bytes being written)
usage: lzrun.py in out        (library: compress(data) -> bytes, expand(bytes) -> bytes)"""
import sys

MAX_MATCH = 127 + 3 - 1     # $FF is kept for the end mark


def compress(data):
    out, literals, seen, i = bytearray(), bytearray(), {}, 0

    def flush():
        if literals:
            out.append(len(literals) - 1)
            out.extend(literals)
            literals.clear()

    while i < len(data):
        best, offset = 0, 0
        for j in reversed(seen.get(data[i:i + 3], [])[-256:]):
            n = 0
            while n < MAX_MATCH and i + n < len(data) and data[j + n] == data[i + n]:
                n += 1
            if n > best:
                best, offset = n, i - j
        if best >= 4:
            flush()
            out.extend((0x80 + best - 3, offset & 255, offset >> 8))
        else:
            best = 1
            literals.append(data[i])
            if len(literals) == 128:
                flush()
        for k in range(i, i + best):
            seen.setdefault(data[k:k + 3], []).append(k)
        i += best
    flush()
    out.extend((0xFF, 0, 0))
    return bytes(out)


def expand(packed):
    out, i = bytearray(), 0
    while packed[i] != 0xFF:
        n = packed[i]
        if n < 128:
            out += packed[i + 1:i + 2 + n]
            i += 2 + n
        else:
            offset = packed[i + 1] | packed[i + 2] << 8
            for _ in range((n & 127) + 3):
                out.append(out[-offset])
            i += 3
    return bytes(out)


if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); z = compress(d); assert expand(z) == d
    open(sys.argv[2], 'wb').write(z)
