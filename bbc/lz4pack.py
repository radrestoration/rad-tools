#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""LZ4 block compressor / reference decompressor for the BBC loader (bbc/loader.s has the 6502 decompressor).
Blob = 2-byte little-endian length of the block, then the LZ4 block (token, literals, 2-byte offset, ...; the last sequence has literals only)."""
import struct
def compress(data):
    n = len(data); out = bytearray(); table = {}; i = 0; anchor = 0
    def emit(lits_end, mlen, off):
        lit = data[anchor:lits_end]; ll = len(lit)
        tok = (min(ll, 15) << 4) | (min(mlen - 4, 15) if mlen else 0); out.append(tok)
        if ll >= 15:
            r = ll - 15
            while r >= 255: out.append(255); r -= 255
            out.append(r)
        out.extend(lit)
        if mlen:
            out.extend(struct.pack('<H', off))
            if mlen - 4 >= 15:
                r = mlen - 4 - 15
                while r >= 255: out.append(255); r -= 255
                out.append(r)
    while i + 4 <= n - 5:                      # LZ4 rule: the last 5 bytes are literals
        key = data[i:i+4]; cand = table.get(key); table[key] = i
        if cand is not None and i - cand <= 65535:
            m = 4
            while i + m < n - 5 and data[cand + m] == data[i + m]: m += 1
            emit(i, m, i - cand); i += m; anchor = i
            for k in range(max(anchor - m + 1, 0), min(i, n - 4)): table[data[k:k+4]] = k      # keep the table fresh inside the match
        else: i += 1
    emit(n, 0, 0)
    return struct.pack('<H', len(out)) + bytes(out)
def decompress(blob, track=None):
    ln = struct.unpack('<H', blob[:2])[0]; src = blob[2:2 + ln]; out = bytearray(); i = 0; worst = 0
    while i < len(src):
        tok = src[i]; i += 1; ll = tok >> 4
        if ll == 15:
            while True:
                b = src[i]; i += 1; ll += b
                if b != 255: break
        out.extend(src[i:i+ll]); i += ll
        worst = max(worst, len(out) - i)
        if i >= len(src): break
        off = src[i] | (src[i+1] << 8); i += 2; ml = (tok & 15) + 4
        if (tok & 15) == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        for _ in range(ml): out.append(out[-off])
        worst = max(worst, len(out) - i)
    return bytes(out), worst                    # worst = the most the output ever runs ahead of the input (for in-place unpacking)
if __name__ == '__main__':
    # lz4pack.py FILE ...                     report each file's packed size
    # lz4pack.py -o OUT [--skip N] [--inc INC] FILE   pack FILE (less its first N bytes: 2 for a PRG's load address) into OUT; INC: a ca65
    #                                                  include with the sizes (LZ_RAW, LZ_PACKED, LZ_AHEAD), for c64/sfx.s's check
    import sys
    a = sys.argv[1:]
    if a[:1] == ['-o']:
        out = a[1]; a = a[2:]; skip = 0
        inc = None
        while a[:1] in (['--skip'], ['--inc']):
            if a[0] == '--skip': skip = int(a[1])
            else: inc = a[1]
            a = a[2:]
        d = open(a[0], 'rb').read()[skip:]; z = compress(d); back, w = decompress(z); assert back == d
        open(out, 'wb').write(z)
        if inc: open(inc, 'w').write(f'; {a[0]} packed by lz4pack.py\nLZ_RAW = {len(d)}\nLZ_PACKED = {len(z)}\nLZ_AHEAD = {w}\n')
        print(a[0], len(d), '->', out, len(z), f'(runs ahead by up to {w})')
    else:
        for f in a:
            d = open(f, 'rb').read(); z = compress(d); back, w = decompress(z); assert back == d; print(f, len(d), '->', len(z), f'(runs ahead by up to {w})')
