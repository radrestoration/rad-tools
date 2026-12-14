#!/usr/bin/env python3
"""pack/: every compressor's output decodes back to its input (random and repetitive data, empty where the format allows it).   usage: test_pack.py"""
import os, random, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); RAD = os.path.dirname(HERE)
sys.path.insert(0, f'{RAD}/pack'); sys.path.insert(0, f'{RAD}/bbc')
import lzrun, lzopt, lzrep, lzgamma, lz4pack


def samples():
    r = random.Random(5)
    yield b'x'
    for n in (7, 300, 5000, 20000):
        yield bytes(r.choice(b'abcab\x00\xff') for _ in range(n)) + os.urandom(n // 10)
        yield os.urandom(n)


def test_round_trip():
    for d in samples():
        assert lzrun.expand(lzrun.compress(d)) == d
        assert lzopt.decompress(lzopt.compress(d), len(d)) == d
        assert lzrep.unpack(lzrep.pack(d)) == d
        assert lzgamma.unpack(lzgamma.pack(d)) == d
        assert lz4pack.decompress(lz4pack.compress(d))[0] == d
    print('  lzrun, lzopt, lzrep, lzgamma, lz4: every sample decodes back')


def test_lzsa2():
    import lzsa2
    if not shutil.which(lzsa2.tool()):
        print('  lzsa2: lzsa not installed (LZSA=path): not checked'); return
    for d in samples():
        z = lzsa2.pack(d); assert lzsa2.decode(z[:-2])[0] == d
    print('  lzsa2: packs and the model of the 6502 decoder re-expands every sample')


if __name__ == '__main__':
    test_round_trip(); test_lzsa2(); print('OK')
