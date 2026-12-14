# SPDX-License-Identifier: GPL-3.0-only
"""A C64 for headless tests, on sim6502 (the machine the five BBC-to-C64 ports' tests each rebuilt: Galaforce 1 and 2, Glider, Stryker's Run):

    m = C64('pal')                                   # or 'ntsc': 63 x 312 / 65 x 263 cycles a line x lines
    m.load_prg('build/game.prg'); m.load_labels('build/game.lbl')       # VICE label file ("al C:0810 .name")
    m.press(col, row, f0, f1); m.joy(0x10, f0, f1)                       # a key (CIA 1 matrix) or joystick bits (port 2, active low) held for frames f0 <= f < f1
    m.stops[m.sym['loop']] = f(cpu)                                      # called when execution reaches an address
    m.run_frames(50); m.frame, m.irqs, m.events (VIC writes: (cycle, addr, value)), m.sid (SID writes: (frame, reg, value))
    m.call('routine') -> cycles;  m.v(name, i) / m.set(name, value, i) / m.word(lo)    (the same names as logicsim.Game, so LevelSelect applies to both)

Modelled: the raster counter from the cycle count ($D011 bit 7 / $D012), the VIC raster interrupt ($D012 compare, $D01A mask, $D019 acknowledge), CIA 1 timer A
interrupt, the keyboard matrix and joystick, VICE's power-up RAM pattern, the KERNAL: CHROUT / GETIN / STOP / SETNAM / SETLFS / LOAD served from `files` ({name: prg bytes}),
and the pseudo-ROM of sim6502.PlatformCPU.  Not modelled: badlines, sprite DMA, the SID itself (its writes are logged), sound, the text screen."""
import os, sys
HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
import sim6502

STANDARDS = {'pal': (63, 312, 985248), 'ntsc': (65, 263, 1022727)}         # cycles a line, lines a frame, CPU clock


class C64:
    def __init__(self, standard='pal', power_up_ram=True):
        self.cpl, self.lines, self.clock = STANDARDS[standard]; self.standard = standard
        self.cpu = c = sim6502.PlatformCPU(); self.m = c.m; self.sym = {}; self.files = {}; self.stops = {}
        if power_up_ram:                                 # RAM as VICE leaves it: 64 bytes $00, 64 bytes $FF
            for a in range(0, 0x10000, 128): self.m[a + 64:a + 128] = bytes([255]) * 64
        self.m[1] = 0x37
        self.sched = []; self.joy_sched = []; self.events = []; self.sid = []; self.text = []; self.typed = []
        self.pending = False; self.irqs = 0; self._last_line = -1; self.cia_next = None; self.cia_latch = 0xFFFF; self.cia_icr_mask = 0; self.cia_icr = 0
        self._name = b''; self._sa = 0
        c.write_hooks.append(self._wr); self._raw_rd = c.rd; c.rd = self._rd
        t = c.traps
        t[0xFFD2] = lambda cp: self.text.append(cp.a); t[0xFFE4] = self._getin; t[0xFFE1] = lambda cp: (setattr(cp, 'z', 0))
        t[0xFFBD] = self._setnam; t[0xFFBA] = lambda cp: setattr(self, '_sa', cp.y); t[0xFFD5] = self._load

    # ---- loading
    @property
    def frame_cycles(self): return self.cpl * self.lines
    @property
    def frame(self): return self.cpu.cycles // self.frame_cycles
    def load_prg(self, prg, run_at=None):
        if isinstance(prg, str): prg = open(prg, 'rb').read()
        a = prg[0] | prg[1] << 8; self.m[a:a + len(prg) - 2] = prg[2:]
        if run_at is not None: self.cpu.pc, self.cpu.sp = run_at, 0xFF
        return a
    def load_labels(self, path):
        for line in open(path):
            p = line.split()
            if len(p) == 3 and p[0] == 'al': self.sym[p[2].lstrip('.')] = int(p[1].lstrip('C:'), 16)
    # ---- input
    def press(self, col, row, f0, f1): self.sched.append((col, row, f0, f1))
    def joy(self, mask, f0, f1): self.joy_sched.append((mask, f0, f1))
    # ---- chips
    def line(self): return (self.cpu.cycles // self.cpl) % self.lines
    def _rd(self, a):
        a &= 0xFFFF; c = self.cpu
        if a == 0xD012: return self.line() & 255
        if a == 0xD011: return (self.m[0xD011] & 0x7F) | ((self.line() >> 8) << 7)
        if a == 0xDC01:
            sel = self.m[0xDC00]; v = 0xFF; f = self.frame
            for col, row, f0, f1 in self.sched:
                if f0 <= f < f1 and not sel & (1 << col): v &= ~(1 << row)
            return v
        if a == 0xDC00:
            v = 0xFF; f = self.frame
            for mask, f0, f1 in self.joy_sched:
                if f0 <= f < f1: v &= ~mask
            return v
        if a == 0xDC04: return c.cycles & 255
        if a == 0xDC05: return (c.cycles >> 8) & 255
        if a == 0xDC0D: v = self.cia_icr | (0x80 if self.cia_icr & self.cia_icr_mask else 0); self.cia_icr = 0; return v
        return self._raw_rd(a)
    def _wr(self, a, v):
        c = self.cpu
        if a == 0xD019 and v & 1: self.pending = False
        if 0xD000 <= a <= 0xD02E or 0x43F8 <= a <= 0x43FF or 0x07F8 <= a <= 0x07FF: self.events.append((c.cycles, a, v))
        if 0xD400 <= a <= 0xD418: self.sid.append((self.frame, a - 0xD400, v))
        if a == 0xDC04: self.cia_latch = (self.cia_latch & 0xFF00) | v
        elif a == 0xDC05: self.cia_latch = (self.cia_latch & 0xFF) | v << 8
        elif a == 0xDC0E and v & 1: self.cia_next = c.cycles + self.cia_latch + 1
        elif a == 0xDC0D: self.cia_icr_mask = (self.cia_icr_mask | v & 0x1F) if v & 0x80 else (self.cia_icr_mask & ~v & 0x1F)
    # ---- KERNAL
    def _getin(self, c): c.a = self.typed.pop(0) if self.typed else 0
    def _setnam(self, c):
        n = c.a; a = c.x | c.y << 8; self._name = bytes(c.m[a:a + n])
    def _load(self, c):
        name = self._name.decode('latin1'); prg = self.files.get(name) or self.files.get(name.upper())
        if prg is None: c.c = 1; c.a = 4; return
        at = (c.x | c.y << 8) if self._sa == 0 else prg[0] | prg[1] << 8; n = len(prg) - 2
        c.m[at:at + n] = prg[2:]; end = at + n; c.x, c.y = end & 255, end >> 8; c.c = 0
    # ---- running
    def _irq(self, c):
        c.push(c.pc >> 8); c.push(c.pc & 255); c.push(c.p() & ~0x10); c.i = 1; c.pc = c.rw(0xFFFE); c.cycles += 7; self.irqs += 1
    def run_until(self, limit):
        c = self.cpu
        while c.cycles < limit:
            if c.pc in self.stops: self.stops[c.pc](c)
            c.step(); line = (c.cycles // self.cpl) % self.lines
            if line != self._last_line:
                self._last_line = line
                if line == (self.m[0xD012] | ((self.m[0xD011] & 0x80) << 1)): self.pending = True
            if self.pending and not c.i and self.m[0xD01A] & 1: self.pending = False; self._irq(c)
            if self.cia_next is not None and c.cycles >= self.cia_next:
                self.cia_next = (self.cia_next + self.cia_latch + 1) if not self.m[0xDC0E] & 8 else None; self.cia_icr |= 1
                if self.cia_icr_mask & 1 and not c.i: self._irq(c)
    def run_frames(self, n): self.run_until((self.frame + n) * self.frame_cycles + self.cpu.cycles % self.frame_cycles)
    def call(self, name, a=None, x=None, y=None, limit=20_000_000):
        """JSR to a label and run until it returns (to $FFFF); -> cycles"""
        c = self.cpu
        if a is not None: c.a = a
        if x is not None: c.x = x
        if y is not None: c.y = y
        c.sp = 0xFF; c.push(0xFF); c.push(0xFE); c.pc = self.sym[name]; start = c.cycles
        while c.pc != 0xFFFF:
            c.step(); assert c.cycles - start < limit, f'runaway in {name} at ${c.pc:04X}'
        return c.cycles - start
    # ---- state by name (the logicsim.Game interface)
    def v(self, name, i=0): return self.m[self.sym[name] + i]
    def set(self, name, val, i=0): self.m[self.sym[name] + i] = val
    def word(self, lo, hi=None): return self.v(lo) | (self.m[self.sym[hi]] if hi else self.v(lo, 1)) << 8
