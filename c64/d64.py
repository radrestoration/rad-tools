# SPDX-License-Identifier: GPL-3.0-only
"""A 1541 disk image (.d64, 35 tracks) written without c1541: directory, BAM and PRG files.

    d = D64('GALAFORCE 2', 'G2')
    d.add_prg('INTRO', open('intro.prg', 'rb').read())         # the file as it sits on disk: load address first
    d.add_prg('GAME', game_prg)
    open('game.d64', 'wb').write(d.image())
    files = read(open('game.d64', 'rb').read())                # {name: bytes} (PRG and SEQ), for tests

Files are laid out on tracks 17 down to 1 then 19 up to 35 with the usual interleave of 10 (3 on track 18's neighbours is not used), the directory on track 18.  The
result is what c1541 reads: tests/test_c64.py checks it with `c1541 -list` and `-read` when c1541 is installed."""
SECTORS = [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5            # tracks 1-35
OFFSET = [0]
for n in SECTORS: OFFSET.append(OFFSET[-1] + n)
TOTAL = OFFSET[-1]                                              # 683 sectors
DIR_TRACK = 18


def _ofs(t, s): return (OFFSET[t - 1] + s) * 256


class D64:
    def __init__(self, name='DISK', disk_id='00'):
        self.name, self.id = name, disk_id; self.files = []
    def add_prg(self, name, data, ftype=0x82): self.files.append((name, bytes(data), ftype))

    def image(self):
        img = bytearray(TOTAL * 256); used = {t: set() for t in range(1, 36)}
        used[DIR_TRACK] |= {0, 1}
        def alloc(t_hint):
            order = list(range(17, 0, -1)) + list(range(19, 36))
            for t in order:
                if len(used[t]) < SECTORS[t - 1]:
                    s = 0
                    while s in used[t]: s = (s + 1) % SECTORS[t - 1]
                    return t, s
            raise ValueError('the disk is full')
        entries = []
        for name, data, ftype in self.files:
            chunks = [data[i:i + 254] for i in range(0, len(data), 254)] or [b'']
            secs = []; last = None
            for _ in chunks:
                t, s = alloc(None)
                if last is not None and last[0] == t:                      # interleave 10 from the previous sector of this track
                    cand = (last[1] + 10) % SECTORS[t - 1]
                    for k in range(SECTORS[t - 1]):
                        c2 = (cand + k) % SECTORS[t - 1]
                        if c2 not in used[t]: s = c2; break
                used[t].add(s); secs.append((t, s)); last = (t, s)
            for i, ((t, s), chunk) in enumerate(zip(secs, chunks)):
                o = _ofs(t, s)
                if i + 1 < len(secs): img[o], img[o + 1] = secs[i + 1]; img[o + 2:o + 2 + len(chunk)] = chunk
                else: img[o] = 0; img[o + 1] = len(chunk) + 1; img[o + 2:o + 2 + len(chunk)] = chunk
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
