# SPDX-License-Identifier: GPL-3.0-only
"""A 1541 disk image (.d64, 35 tracks) written without c1541: directory, BAM and PRG files.

    d = D64('GALAFORCE 2', 'G2')
    d.add_prg('INTRO', open('intro.prg', 'rb').read())         # the file as it sits on disk: load address first
    d.add_prg('GAME', game_prg)
    open('game.d64', 'wb').write(d.image())
    files = read(open('game.d64', 'rb').read())                # {name: bytes} (PRG and SEQ), for tests

Files are laid out the way the 1541's DOS (and so c1541) lays them out: a file starts on the free track nearest the directory (17, 19, 16, 20 ...), its next
block is 10 sectors on (wrapping one short of the track's length, then the next free one), a full track moves it a track further from the directory.  So
the image is byte for byte what `c1541 -format "name,id" d64 OUT -write FILE name ...` writes (tests/test_c64.py compares them when c1541 is installed).

    d64.py [--interleave N] OUT "name,id" FILE NAME [FILE NAME ...]
                                                        the same disk from the command line (names in ASCII, turned into PETSCII as c1541 does)"""
SECTORS = [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5            # tracks 1-35
OFFSET = [0]
for n in SECTORS: OFFSET.append(OFFSET[-1] + n)
TOTAL = OFFSET[-1]                                              # 683 sectors
DIR_TRACK = 18


def _ofs(t, s): return (OFFSET[t - 1] + s) * 256


class D64:
    def __init__(self, name='DISK', disk_id='00', interleave=10):
        """interleave: the sectors from one block of a file to the next (the 1541's DOS: 10).  A fast loader that takes longer than
        that to send a block misses the next one and waits a whole turn of the disk: give it a wider interleave."""
        self.name, self.id, self.interleave = name, disk_id, interleave; self.files = []
    def add_prg(self, name, data, ftype=0x82): self.files.append((name, bytes(data), ftype))

    def image(self):
        img = bytearray(TOTAL * 256); used = {t: set() for t in range(1, 36)}
        used[DIR_TRACK] |= {0, 1}
        def free(t): return len(used[t]) < SECTORS[t - 1]
        def first_free(t, s):
            n = SECTORS[t - 1]
            for k in range(n):
                if (s + k) % n not in used[t]: return (s + k) % n
        def first_block():                                              # the free track nearest the directory, below it first
            for d in range(1, 35):
                for t in (DIR_TRACK - d, DIR_TRACK + d):
                    if 1 <= t <= 35 and free(t): return t, first_free(t, 0)
            raise ValueError('the disk is full')
        def next_block(t, s):                                           # the interleave (the 1541's 10), on this track or the next one out
            down = t < DIR_TRACK
            for _ in range(70):
                if free(t): break
                if down: t -= 1
                else: t += 1
                if t < 1: t, down = DIR_TRACK + 1, False
                if t > 35: t, down = DIR_TRACK - 1, True
            else: raise ValueError('the disk is full')
            n = SECTORS[t - 1]; s += self.interleave
            if s >= n:
                s -= n
                if s: s -= 1
            return t, first_free(t, s)
        entries = []
        buf = bytearray(256)        # c1541 writes every block from one buffer: past a file's end, its last block keeps what the block before it left there
        for name, data, ftype in self.files:
            chunks = [data[i:i + 254] for i in range(0, len(data), 254)] or [b'']
            secs = []
            for _ in chunks:
                t, s = next_block(*secs[-1]) if secs else first_block()
                used[t].add(s); secs.append((t, s))
            for i, ((t, s), chunk) in enumerate(zip(secs, chunks)):
                buf[0:2] = secs[i + 1] if i + 1 < len(secs) else (0, len(chunk) + 1); buf[2:2 + len(chunk)] = chunk
                img[_ofs(t, s):_ofs(t, s) + 256] = buf
            entries.append((name, ftype, secs[0], len(secs)))
        # directory: sectors 18/1.. chained, 8 entries each
        if len(entries) > 144: raise ValueError('too many files')
        dsecs = [(DIR_TRACK, 1)] + [(DIR_TRACK, s) for s in (4, 7, 10, 13, 16, 2, 5, 8, 11, 14, 17, 3, 6, 9, 12, 15, 18)][:max(0, (len(entries) - 1) // 8)]
        for t, s in dsecs: used[t].add(s)
        for k, (t, s) in enumerate(dsecs):
            o = _ofs(t, s); img[o], img[o + 1] = (dsecs[k + 1] if k + 1 < len(dsecs) else (0, 255))
            for j, (name, ftype, first, blocks) in enumerate(entries[k * 8:k * 8 + 8]):
                e = o + j * 32
                img[e + 2] = ftype; img[e + 3], img[e + 4] = first
                img[e + 5:e + 21] = name.encode('latin1')[:16].ljust(16, b'\xa0'); img[e + 30] = blocks & 255; img[e + 31] = blocks >> 8
        # BAM (18/0)
        b = _ofs(DIR_TRACK, 0); img[b], img[b + 1], img[b + 2] = DIR_TRACK, 1, 0x41
        for t in range(1, 36):
            free = [s for s in range(SECTORS[t - 1]) if s not in used[t]]; bits = 0
            for s in free: bits |= 1 << s
            p = b + 4 * t; img[p] = len(free); img[p + 1:p + 4] = bits.to_bytes(3, 'little')
        img[b + 0x90:b + 0xA0] = self.name.encode('latin1')[:16].ljust(16, b'\xa0'); img[b + 0xA0:b + 0xA2] = b'\xa0\xa0'
        img[b + 0xA2:b + 0xA4] = self.id.encode('latin1')[:2].ljust(2, b' '); img[b + 0xA4] = 0xA0; img[b + 0xA5:b + 0xA7] = b'2A'; img[b + 0xA7:b + 0xAB] = b'\xa0' * 4
        return bytes(img)


def read(image):
    """{name: file bytes} of the PRG / SEQ files on an image (names as latin-1 text without the padding)"""
    out = {}; t, s = DIR_TRACK, 1
    while t:
        o = _ofs(t, s); nt, ns = image[o], image[o + 1]
        for j in range(8):
            e = o + j * 32; ft = image[e + 2]
            if ft & 7 in (1, 2) and ft & 0x80:
                name = bytes(image[e + 5:e + 21]).rstrip(b'\xa0').decode('latin1'); data = bytearray(); ft_, fs = image[e + 3], image[e + 4]
                while ft_:
                    p = _ofs(ft_, fs); n1, n2 = image[p], image[p + 1]
                    if n1: data += image[p + 2:p + 256]; ft_, fs = n1, n2
                    else: data += image[p + 2:p + 1 + n2]; ft_ = 0
                out[name] = bytes(data)
        t, s = nt, ns
    return out


def petscii(name):
    """an ASCII name as c1541 writes it: lower case letters are PETSCII's unshifted capitals, capitals its shifted ones"""
    return ''.join(chr(ord(c) - 0x20) if 'a' <= c <= 'z' else chr(ord(c) + 0x80) if 'A' <= c <= 'Z' else c for c in name)


def main(argv):
    interleave = 10
    if argv[:1] == ['--interleave']: interleave, argv = int(argv[1]), argv[2:]
    if len(argv) < 2 or len(argv) % 2:
        raise SystemExit('usage: d64.py [--interleave N] OUT "name,id" FILE NAME [FILE NAME ...]')
    name, _, disk_id = argv[1].partition(',')
    d = D64(petscii(name), petscii(disk_id), interleave)
    for f, n in zip(argv[2::2], argv[3::2]):
        d.add_prg(petscii(n), open(f, 'rb').read())
    open(argv[0], 'wb').write(d.image())


if __name__ == '__main__':
    import sys
    main(sys.argv[1:])
