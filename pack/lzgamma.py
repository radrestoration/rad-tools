#!/usr/bin/env python3
"""LZ compressor for Bard's Tale's boot files (its own format; the 6502 side is Bard's Tale source/unpack.s).

Stream: 2-byte output length (little endian), then items.  Bits are read MSB first from bytes of the stream (a new bit byte is fetched when the previous
one is used up; literal bytes and the offset's low byte are separate whole bytes of the stream, in order).
  bit 0            -> literal: one whole byte follows
  bit 1            -> match:   gamma(hi+1), then one whole byte lo (offset = hi*256 + lo, 1..65535), then gamma(length-1)   (length >= 2)
gamma(v), v >= 1: value = 1; loop { bit c; if c = 0 stop; bit d; value = value*2 + d }   (1 -> '0', 2,3 -> '1d0', 4..7 -> '1d1d0' ...)
Parsing is optimal for this cost model.
usage: btlz.py in out        (library: pack(data) -> bytes, unpack(bytes) -> bytes)"""
import sys

CHAIN = 600                                      # candidate positions looked at per byte (nearest first) and the longest match: bounds the time on runs
MAXLEN = 1500

def gamma_bits(v):
    return 2 * v.bit_length() - 1

def _cost_match(off, ln):
    return 1 + gamma_bits((off >> 8) + 1) + 8 + gamma_bits(ln - 1)

def pack(d):
    n = len(d)
    assert n < 65536
    index = {}                                   # 2-byte prefix -> positions (ascending)
    cand = [None] * n
    for i in range(n - 1):
        key = d[i] | d[i + 1] << 8
        lst = index.setdefault(key, [])
        best = []                                # (offset, max length), nearest first
        for j in reversed(lst[-CHAIN:]):
            off = i - j
            if off > 65535: break
            l = 2
            while i + l < n and l < MAXLEN and d[j + l] == d[i + l]: l += 1
            if not best or l > best[-1][1]: best.append((off, l))      # (a farther match that is not longer than a nearer one is never better)
            if l >= min(MAXLEN, n - i): break                                     # nothing can be longer
        cand[i] = best
        lst.append(i)
    INF = 1 << 60
    cost = [INF] * (n + 1); cost[0] = 0; how = [None] * (n + 1)
    for i in range(n):
        c = cost[i]
        if c + 9 < cost[i + 1]: cost[i + 1] = c + 9; how[i + 1] = (0, 0)
        if cand[i]:
            for off, l in cand[i]:
                lens = set(range(2, min(l, 10) + 1)); lens.add(l)
                k = 4
                while (1 << k) <= l: lens.add(1 << k); k += 1          # (the largest length of each gamma size)
                for ln in lens:
                    if 2 <= ln <= l:
                        cc = c + _cost_match(off, ln)
                        if cc < cost[i + ln]: cost[i + ln] = cc; how[i + ln] = (off, ln)
    items = []; i = n
    while i > 0:
        off, ln = how[i]
        if off == 0: items.append((0, d[i - 1])); i -= 1
        else: items.append((off, ln)); i -= ln
    items.reverse()
    out = bytearray([n & 255, n >> 8])
    state = {'pos': None, 'mask': 0}
    def bit(b):
        if state['mask'] == 0:
            state['pos'] = len(out); out.append(0); state['mask'] = 0x80
        if b: out[state['pos']] |= state['mask']
        state['mask'] >>= 1
    def gamma(v):
        bits = bin(v)[3:]                        # the bits after the leading 1
        for ch in bits: bit(1); bit(int(ch))
        bit(0)
    for off, x in items:
        if off == 0: bit(0); out.append(x)
        else:
            bit(1); gamma((off >> 8) + 1); out.append(off & 255); gamma(x - 1)
    return bytes(out)

def unpack(z):
    n = z[0] | z[1] << 8; p = 2; out = bytearray()
    # (explicit version of the 6502 loop: the bit buffer holds the unused bits plus a marker 1 below them)
    buf = 0x80
    def gb():
        nonlocal buf, p
        c = (buf >> 7) & 1; buf = (buf << 1) & 0xFF
        if buf == 0:                              # the marker was shifted out: refill
            b = z[p]; p += 1
            c = b >> 7; buf = ((b << 1) | 1) & 0xFF
        return c
    def gam():
        v = 1
        while gb(): v = v * 2 + gb()
        return v
    while len(out) < n:
        if not gb():
            out.append(z[p]); p += 1
        else:
            hi = gam() - 1; lo = z[p]; p += 1; ln = gam() + 1
            off = hi * 256 + lo
            assert 0 < off <= len(out)
            for _ in range(ln): out.append(out[-off])
    assert len(out) == n
    return bytes(out)

def inplace_gap(z):
    """how far above its destination a packed stream may be staged so that unpacking forwards never overwrites bytes not read yet: the smallest g with
    (stage address) >= (destination address) + g; checked at every output byte against the number of stream bytes consumed so far"""
    n = z[0] | z[1] << 8; p = 2; i = 0; buf = 0x80; need = 0
    def gb():
        nonlocal buf, p
        c = (buf >> 7) & 1; buf = (buf << 1) & 0xFF
        if buf == 0:
            b = z[p]; p += 1
            c = b >> 7; buf = ((b << 1) | 1) & 0xFF
        return c
    def gam():
        v = 1
        while gb(): v = v * 2 + gb()
        return v
    while i < n:
        if not gb():
            p += 1; need = max(need, i - p + 1 + 1); i += 1
        else:
            hi = gam() - 1; p += 1; ln = gam() + 1
            for _ in range(ln): need = max(need, i - p + 1 + 1); i += 1
    return need

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read(); z = pack(d)
    assert unpack(z) == d
    open(sys.argv[2], 'wb').write(z)
    print('%s: %d -> %d bytes (%.0f%%)' % (sys.argv[1], len(d), len(z), 100 * len(z) / len(d)))
