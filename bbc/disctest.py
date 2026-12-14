# SPDX-License-Identifier: GPL-3.0-only
"""Headless tests for BBC Master discs: the catalogue, and a loader run against the files read back from the image.

    import disctest
    img = disctest.Image('build/GAME.dsd')
    disctest.check_catalogue(img, boot_option=2, sides=1, files={'!BOOT': (0x0900, 0x0900), 'GAME': (0x8000, None)})
    m = disctest.Master(img, banks=(4, 5))            # a Master with junk in RAM and every bank
    m.run_loader('!BOOT', until=0x8000)                # stand-in OS: *LOAD, *SRLOAD, *RUN served from the image; OSBYTE 0 says 'Master'
    m.cpu.m[...], m.banks[4], m.shadow(), m.commands   # what is there afterwards, and the commands the loader issued

The stand-in OS serves `*LOAD name [addr]` (the catalogue's load address if none), `*SRLOAD name addr bank [Q]` (into the bank's image) and `*RUN name`
(`m.on_run(name, load, exec, data)`, default: load it and jump to its exec address, as the OS does); names are `NAME` (the side `m.cur`) or `:0.NAME` / `:2.NAME`.
Anything else the port needs (OSBYTE, OSWORD, a key wait) it adds with m.cpu.traps[addr] = f(cpu); OSBYTE 0 (the machine) is answered by m.osbyte0 (3 = Master 128).
Needs rad-tools/sim/sim6502.py (PlatformCPU: the Master's shadow RAM, ACCCON)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dfs
import importlib.util
def _shared_sim():
    """rad-tools' sim6502 by its path (a port may have its own module of that name already imported)"""
    spec = importlib.util.spec_from_file_location('rad_sim6502', os.path.join(HERE, '..', 'sim', 'sim6502.py')); m = importlib.util.module_from_spec(spec)
    sys.modules['rad_sim6502'] = m; spec.loader.exec_module(m); return m
PlatformCPU = _shared_sim().PlatformCPU
OSBYTE, OSCLI, OSWRCH, OSASCI = 0xFFF4, 0xFFF7, 0xFFEE, 0xFFE3


class Image:
    """a disc image read back: .files {(side, name): (load, exec, data)}, .raw, .boot_option, .path"""
    def __init__(self, path):
        self.path = path; self.raw = open(path, 'rb').read(); self.files = dfs.read_image(path); self.dsd = path.endswith('.dsd')
        self.boot_option = (self.raw[0x106] >> 4) & 3
        self.sides = sorted({s for s, _ in self.files} | {0})
    def lookup(self, spec, cur=0): return dfs.lookup(self.files, spec, cur)
    def names(self, side): return sorted(n for s, n in self.files if s == side)


def check_catalogue(img, boot_option=None, sides=None, files=None, title=None):
    """DFS limits (31 files and 800 sectors a side, no overlap, catalogue in descending sector order) and what the port expects:
    boot_option, sides (1 or 2), files {name: (load, exec-or-None)} ((side, name) for a file on side 1 = drive 2), title.  -> a summary line; raises AssertionError"""
    raw = img.raw; T = 2560
    assert len(raw) == (2 if img.dsd else 1) * 80 * T, f'image size {len(raw)}'
    if boot_option is not None: assert img.boot_option == boot_option, f'boot option {img.boot_option}, expected {boot_option}'
    if sides is not None: assert (2 if img.dsd else 1) == sides, f'{2 if img.dsd else 1} sides, expected {sides}'
    if title is not None: assert raw[:8].rstrip(b'\0').decode() == title[:8], raw[:8]
    out = []
    for side in range(2 if img.dsd else 1):
        def sector(k):
            t, s = divmod(k, 10); o = ((t * 2 + side) if img.dsd else t) * T + s * 256; return raw[o:o + 256]
        cat0, cat1 = sector(0), sector(1); n = cat1[5] // 8; assert n <= 31, n
        spans = []; starts = []
        for i in range(n):
            inf = cat1[8 + 8 * i:16 + 8 * i]; ln = inf[4] | inf[5] << 8 | (inf[6] >> 4 & 3) << 16; st = inf[7] | (inf[6] & 3) << 8
            spans.append((st, st + -(-ln // 256), cat0[8 + 8 * i:15 + 8 * i].decode().rstrip())); starts.append(st)
        assert starts == sorted(starts, reverse=True), f'side {side}: the catalogue is not in descending sector order'
        spans.sort()
        assert not spans or spans[0][0] >= 2, f'side {side}: a file starts inside the catalogue'
        for (a0, a1, an), (b0, b1, bn) in zip(spans, spans[1:]): assert a1 <= b0, f'side {side}: {an} and {bn} overlap'
        assert not spans or spans[-1][1] <= 800, f'side {side}: the files run past sector 800'
        out.append(f'side {side}: {n} files, {spans[-1][1] if spans else 2} of 800 sectors')
    if files is not None:
        want = {(k if isinstance(k, tuple) else (0, k)): v for k, v in files.items()}
        assert set(want) == set(img.files), f'files differ: missing {sorted(set(want) - set(img.files))}, unexpected {sorted(set(img.files) - set(want))}'
        for k, (load, ex) in want.items():
            l, e, _ = img.files[k]
            assert l == load and (ex is None or e == ex), f'{k}: load/exec ${l:04X}/${e:04X}, expected ${load:04X}/{"?" if ex is None else f"${ex:04X}"}'
    return '; '.join(out)


class Master:
    """a BBC Master model with a stand-in OS (see the module doc).  Sideways banks hold junk (0xA5) and so does main RAM $0E00-$7FFF unless junk=None."""
    def __init__(self, img, banks=(4, 5, 6, 7), junk=0xA5, cur=0, model=3):
        self.img, self.cur, self.osbyte0 = img, cur, model
        self.cpu = PlatformCPU(); self.m = self.cpu.m
        self.banks = {b: bytearray([junk if junk is not None else 0]) * 0x4000 for b in banks}; self.rom = min(banks) if banks else 0
        if junk is not None: self.m[0x0E00:0x8000] = bytes([junk]) * 0x7200
        if banks: self.m[0x8000:0xC000] = self.banks[self.rom]
        self.commands = []; self.vdu = []; self.text = []; self.latch = []; self.on_run = self._run
        c = self.cpu; c.write_hooks.append(self._hook)
        c.traps[OSBYTE] = self._osbyte; c.traps[OSCLI] = self._oscli
        c.traps[OSWRCH] = lambda cpu: self.vdu.append(cpu.a); c.traps[OSASCI] = lambda cpu: self.text.append(cpu.a)
    def _hook(self, a, v):
        if a == 0xFE30:
            self.latch.append(v)
            if self.rom in self.banks: self.banks[self.rom][:] = self.m[0x8000:0xC000]
            self.rom = v & 15
            self.m[0x8000:0xC000] = self.banks.get(self.rom, bytearray(0x4000))
    def _osbyte(self, cpu):
        if cpu.a == 0: cpu.x = self.osbyte0
    def bank(self, b):
        """a bank's current contents (the paged-in one is in main memory)"""
        if b == self.rom: self.banks[b][:] = self.m[0x8000:0xC000]
        return self.banks[b]
    def _cstr(self, a):
        s = bytearray()
        while self.m[a] != 13: s.append(self.m[a]); a += 1
        return s.decode('ascii')
    def _oscli(self, cpu):
        s = self._cstr(cpu.x | cpu.y << 8); self.commands.append(s); w = s.split(); cmd = w[0].lstrip('*').upper()
        if cmd == 'LOAD':
            load, ex, d = self.img.lookup(w[1], self.cur); a = int(w[2], 16) if len(w) > 2 else load
            self.m[a:a + len(d)] = d
        elif cmd == 'SRLOAD':
            load, ex, d = self.img.lookup(w[1], self.cur); a = int(w[2], 16); b = int(w[3]); assert 0x8000 <= a and a - 0x8000 + len(d) <= 0x4000, s
            if b == self.rom: self.m[a:a + len(d)] = d
            else: self.banks[b][a - 0x8000:a - 0x8000 + len(d)] = d
        elif cmd == 'RUN':
            load, ex, d = self.img.lookup(w[1], self.cur); self.on_run(w[1], load, ex, d)
        else: raise AssertionError(f'the stand-in OS does not know {s!r}')
    def _run(self, name, load, ex, data):
        self.m[load:load + len(data)] = data
        self.cpu.push(((ex - 1) >> 8) & 255); self.cpu.push((ex - 1) & 255)         # the OS runs it: the trap's return goes there
    def shadow(self, a=0x3000, b=0x8000):
        """the shadow screen RAM $3000-$7FFF, whichever way ACCCON is set"""
        return bytes(self.cpu.scr[a:b])
    def run(self, until, entry=None, limit=400_000_000, sp=0xFF):
        """run from `entry` (or where the CPU is) until pc == `until` (an address or a list of them); -> the pc reached"""
        c = self.cpu; ends = {until} if isinstance(until, int) else set(until)
        if entry is not None: c.pc = entry
        c.sp = sp; c.cycles = 0
        while c.pc not in ends:
            c.step(); assert c.cycles < limit, f'runaway at ${c.pc:04X}'
        return c.pc
    def run_loader(self, name, until, **kw):
        """put loader file `name` at its load address and run it from its exec address until `until`"""
        load, ex, d = self.img.lookup(name, self.cur); self.m[load:load + len(d)] = d
        return self.run(until, entry=ex, **kw)
