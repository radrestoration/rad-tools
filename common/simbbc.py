# SPDX-License-Identifier: GPL-3.0-only
"""A BBC Master for headless tests (from the Alien 3 port's game_test.py), for running translated C64 game logic on sim6502 with the BBC hardware around it:
sideways RAM banks (ROMSEL $FE30), the 20 KB shadow screen RAM (ACCCON $FE34 bit X), the video ULA palette ($FE21) and the screen-wrap latch ($FE40), a 6845 at
character-row granularity (Crtc: start address, wrap, vsync), the system VIA's vsync flag, the user VIA's timer 1 with its interrupt through the OS's IRQ entry
(A saved at $FC, then through IRQ1V at $0204), the keyboard through $FE4F, and the microsecond timer (user VIA timer 2).

    import bbcos
    class MyMaster(bbcos.Master):
        def check_write(self, a, v): ...       # a port's own assertions on writes; return True when the write needs nothing else done
    m = MyMaster(banks={4: tile_bank, 7: map_bank}, rom=4)
    m.cpu, m.m (64 KB), m.banks, m.shadow, m.x, m.crt (the 6845), m.held (key numbers held), m.frames(n, held=('FIRE',)), m.press('FIRE'), m.run_to(addr)

Port hooks: check_write(a, v), forbidden() (windows nothing may be drawn into: the port's renderer rule), irq_blocked (a set of pcs where the OS IRQ entry
is not taken: the port's chip set-up), text_frame_pc (frames() runs on to this pc), keynums (a name -> internal key number table for held keys).
For tests that need only the OS calls (INKEY, clock, VDU) and no chip model, OsStubs."""
import os, sys
HERE = os.path.dirname(os.path.realpath(__file__))
import importlib.util
def _shared_sim():
    """rad-tools' sim6502 by its path (a port may have its own module of that name already imported)"""
    spec = importlib.util.spec_from_file_location('rad_sim6502', os.path.join(HERE, 'sim6502.py')); m = importlib.util.module_from_spec(spec)
    sys.modules['rad_sim6502'] = m; spec.loader.exec_module(m); return m
SIM = _shared_sim(); CPU = SIM.CPU


class Crtc:
    """a 6845 at the granularity of a character row (8 lines = 1024 CPU cycles), after b-em/video.c: R4 ends a cycle, R6 ends its display, R7 starts the
    vsync, and the start address (R12/R13) is taken when a cycle ends.  `log` has every displayed row: (cycle it ended, row in its cycle, address, columns)"""
    ROW = 1024
    def __init__(self, master):
        self.mm = master; self.r = {1: 80, 2: 98, 4: 38, 5: 0, 6: 32, 7: 34, 12: 6, 13: 0}
        self.vc = 0; self.disp = True; self.start = (6 << 8) * 8; self.ma = self.start; self.next = self.ROW; self.log = []; self.starts = [(0, self.start)]
        self.writes = []                                               # (cycle, register, value, row in the cycle): what the handler did, for the timing check
    def sync(self, cycles):
        while cycles >= self.next:
            self.row_end(); self.next += self.ROW
    def row_end(self):
        r = self.r
        if self.disp: self.log.append((self.next, self.vc, self.ma, r[1]))
        self.ma += r[1] * 8; old = self.vc; self.vc = (self.vc + 1) & 127
        if self.vc == r[6]: self.disp = False
        if old == r[4]:
            self.vc = 0; self.disp = r[6] != 0; self.start = ((r[12] << 8) | r[13]) * 8; self.ma = self.start; self.starts.append((self.next, self.start))
        if self.vc == r[7]: self.mm.vsync(self.next)

class Master:
    def __init__(self, banks=None, rom=4, keynums=None, text_frame_pc=None):
        self.cpu = c = CPU(); self.m = m = c.m
        self.banks = {n: bytearray(b).ljust(0x4000, b'\0') for n, b in (banks or {}).items()}
        self.rom = rom; self.keynums = keynums or {}; self.text_frame_pc = text_frame_pc; self.irq_blocked = set()
        if self.rom in self.banks: m[0x8000:0xC000] = self.banks[self.rom]
        self.shadow = bytearray(0x5000); self.x = 0; self.crtc = {}; self.sel = 0; self.held = set(); self.ifr = 0; self.shown = None; self.pal = [0] * 16
        self.crt = Crtc(self); self.sys_ifr = 0; self.vsyncs = []; self.latch_bits = {4: 0, 5: 1}          # (the OS's: 20 KB)
        self.t1 = dict(latch=0xFFFF, next=None, ifr=0, ier=0, acr=0); self.irqs = 0; self.irq_cycles = []
        rd0 = c.rd
        def rd(a):
            if a >= 0xFE00:
                if a == 0xFE34: return self.x << 2
                if a == 0xFE4D: return self.sys_ifr | (0x80 if self.sys_ifr & 2 else 0)
                if a == 0xFE6D: t = self.t1; return (t['ifr'] & 0x40) | (0x80 if t['ifr'] & t['ier'] & 0x40 else 0)       # user VIA IFR
                if a == 0xFE64:
                    self.t1['ifr'] &= ~0x40; return self.t1_counter() & 255
                if a == 0xFE65: return (self.t1_counter() >> 8) & 255
                if a == 0xFE4F: return 0x80 if self.key in self.held else 0
                if a in (0xFE68, 0xFE69): return ((0xFFFF - c.cycles // 2) >> (8 * (a & 1))) & 255
            return rd0(a)
        c.rd = rd; self.key = None
        c.write_hooks.append(self._hook)
        step0 = c.step
        def step():
            self.crt.sync(c.cycles); t = self.t1
            if t['next'] is not None and c.cycles >= t['next']:
                t['ifr'] |= 0x40
                if t['acr'] & 0x40: t['next'] += (t['latch'] + 2) * 2
                else: t['next'] = None
            if t['ifr'] & t['ier'] & 0x40 and not c.i and c.pc not in self.irq_blocked:        # the OS's IRQ entry: A to $FC, then through IRQ1V
                c.push(c.pc >> 8); c.push(c.pc & 255); c.push(c.p() & ~0x10); c.i = 1; m[0xFC] = c.a
                c.pc = m[0x204] | m[0x205] << 8; c.cycles += 14; self.irqs += 1; self.irq_cycles.append(c.cycles); return
            step0()
        c.step = step
    def t1_counter(self):
        t = self.t1
        return 0xFFFF if t['next'] is None else max(0, (t['next'] - self.cpu.cycles) // 2 - 2) & 0xFFFF
    def vsync(self, cycle):
        self.sys_ifr |= 2; self.vsyncs.append(cycle)
    def scrlen(self): return {(0, 0): 0x4000, (0, 1): 0x5000, (1, 0): 0x2000, (1, 1): 0x2800}[(self.latch_bits[4], self.latch_bits[5])]
    def check_write(self, a, v):
        """a port's own rules about writes (assertions); return True if the write is not a chip register access and nothing more is to be done"""
        return False
    def forbidden(self): return []
    def _hook(self, a, v):
        m = self.m; c = self.cpu
        if self.check_write(a, v): return
        if a < 0x8000: return
        if a < 0xC000: return
        elif a == 0xFE30:
            self.banks[self.rom][:] = m[0x8000:0xC000]; self.rom = v & 15; m[0x8000:0xC000] = self.banks.setdefault(self.rom, bytearray(0x4000))
        elif a == 0xFE34:
            x = (v >> 2) & 1
            if x != self.x: main = bytes(m[0x3000:0x8000]); m[0x3000:0x8000] = self.shadow; self.shadow[:] = main; self.x = x
        elif a == 0xFE21: self.pal[v >> 4] = (v & 15) ^ 7
        elif a == 0xFE40:
            if (v & 7) in (4, 5): self.latch_bits[v & 7] = (v >> 3) & 1
        elif a == 0xFE00: self.sel = v
        elif a == 0xFE01:
            self.crt.sync(c.cycles); self.crtc[self.sel] = v; self.crt.r[self.sel] = v; self.crt.writes.append((c.cycles, self.sel, v, self.crt.vc))
            if self.sel == 12: self.shown = ((v << 8) | self.crtc.get(13, 0)) * 8
        elif a == 0xFE4D:
            if v & 2: self.sys_ifr &= ~2
        elif a == 0xFE4F: self.key = v & 0x7F
        elif a in (0xFE64, 0xFE66): self.t1['latch'] = (self.t1['latch'] & 0xFF00) | v
        elif a == 0xFE67: self.t1['latch'] = (self.t1['latch'] & 0xFF) | v << 8
        elif a == 0xFE65:
            self.t1['latch'] = (self.t1['latch'] & 0xFF) | v << 8; self.t1['ifr'] &= ~0x40; self.t1['next'] = c.cycles + (self.t1['latch'] + 2) * 2
        elif a == 0xFE6B: self.t1['acr'] = v
        elif a == 0xFE6E: self.t1['ier'] = (self.t1['ier'] | v & 0x7F) if v & 0x80 else (self.t1['ier'] & ~v & 0x7F)
    def frames(self, n, held=()):
        """run for n 50 Hz frames, then on to the wait for the next one (a text screen is complete there)"""
        self.held = {self.keynums[k] for k in held}; c = self.cpu; end = c.cycles + n * 40000
        while c.cycles < end: c.step()
        for _ in range(200_000):                                   # (not every wait loop passes it: DE_BOUNCE does not)
            if c.pc == self.text_frame_pc: break
            c.step()
    def press(self, key):
        self.frames(8, (key,)); self.frames(12)
    def run_to(self, addr, maxc=40_000_000):
        c = self.cpu; start = c.cycles; c.step()
        while c.pc != addr:
            c.step()
            if c.cycles - start > maxc: raise RuntimeError(f'stuck at ${c.pc:04X}')
        return c.cycles - start


class LightMaster:
    """A lighter Master than Master above, for tests that only need the memory model and the few OS calls a game makes, and no chip timing (from the Altered Beast port's
    bbc_sim.py): sideways banks (ROMSEL), the shadow screen RAM (ACCCON bit X), the CRTC's registers in `crtc` (a port reads the start address from R12 / R13),
    OSWRCH into `vdu`, OSBYTE $81 (INKEY(-n): the keys in `keys`, as names of `keynums`) and OSWORD 1 (the clock, from the cycle count: 1 cs = 20000 cycles).
    A port's subclass sets its memory up and overrides on_write(a, v) (return True when it has dealt with the write) for chip registers it wants to model itself."""
    def __init__(self, banks, rom=4, keynums=None):
        self.cpu = c = CPU(); self.m = c.m; self.keynums = keynums or {}
        self.banks = {n: bytearray(b).ljust(0x4000, b'\0') for n, b in banks.items()}; self.rom = rom
        self.m[0x8000:0xC000] = self.banks[rom]
        self.shadow = bytearray(0x5000); self.x = 0
        self.crtc = {12: 0, 13: 0}; self.sel = 0; self.vdu = []; self.keys = set(); self.oslog = []
        c.write_hooks.append(self._hook)
        c.traps[0xFFEE] = lambda cpu: self.vdu.append(cpu.a)
        c.traps[0xFFF4] = self._osbyte; c.traps[0xFFF1] = self._osword
    def on_write(self, a, v): return False
    def _hook(self, a, v):
        m = self.m
        if self.on_write(a, v): return
        if a == 0xFE30:
            self.banks[self.rom][:] = m[0x8000:0xC000]; self.rom = v & 15; m[0x8000:0xC000] = self.banks[self.rom]
        elif a == 0xFE34:
            x = (v >> 2) & 1
            if x != self.x:
                main = bytes(m[0x3000:0x8000]); m[0x3000:0x8000] = self.shadow; self.shadow[:] = main; self.x = x
        elif a == 0xFE00: self.sel = v
        elif a == 0xFE01: self.crtc[self.sel] = v
    def _osbyte(self, cpu):
        if cpu.a == 0x81:
            key = cpu.x ^ 0xFF; pressed = any(self.keynums[k] == key for k in self.keys); cpu.x = 0xFF if pressed else 0; cpu.y = 0xFF if pressed else 0
    def _osword(self, cpu):
        if cpu.a == 1:                                   # read system clock (centiseconds), 5 bytes
            cs = cpu.cycles // 20000; p = cpu.x | (cpu.y << 8)
            for i in range(5): self.m[p + i] = (cs >> (8 * i)) & 255


class OsStubs:
    """The BBC OS calls a game makes, as traps on any CPU (for harnesses that model the chips themselves, or not at all):
    OSWRCH / OSASCI / OSNEWL -> `vdu` (the bytes); OSBYTE: 0 (the machine: `model`, 3 = Master 128), 15 (flush), 19 (wait for vsync: 40000 cycles, `vsyncs` counted),
    $7E (acknowledge escape), $81 (INKEY: -n for a key in `keys`, as names of `keynums`; a positive time reads `typed` bytes in order, else no key); every call logged in
    `osbytes`; OSWORD 1 (the clock from the cycle count, 1 cs = 20000 cycles) and 7 (SOUND: the four 16-bit words go to `sounds`); OSRDCH: the next of `typed`;
    OSCLI: the text in `commands` (and `on_cli(text)` if set).  A port adds its own with cpu.traps[addr] = f(cpu)."""
    def __init__(self, cpu, keynums=None, model=3):
        self.cpu, self.keynums, self.model = cpu, keynums or {}, model
        self.vdu = []; self.sounds = []; self.osbytes = []; self.commands = []; self.keys = set(); self.typed = []; self.vsyncs = 0; self.on_cli = None
        t = cpu.traps
        t[0xFFEE] = t[0xFFE3] = lambda c: self.vdu.append(c.a)
        t[0xFFE7] = lambda c: self.vdu.extend((10, 13))
        t[0xFFF4] = self._osbyte; t[0xFFF1] = self._osword; t[0xFFE0] = self._osrdch; t[0xFFF7] = self._oscli
    def _osbyte(self, c):
        a = c.a; self.osbytes.append((a, c.x, c.y))
        if a == 0: c.x = self.model
        elif a == 19: self.vsyncs += 1; c.cycles += 40000
        elif a == 0x81:
            if c.y == 0xFF or c.y == 0:
                if c.y == 0xFF:                                      # INKEY(-n): is that key down?
                    key = c.x ^ 0xFF; down = any(self.keynums.get(k) == key for k in self.keys); c.x = c.y = 0xFF if down else 0
                elif self.typed: c.x = self.typed.pop(0); c.y = 0
                else: c.y = 0xFF; c.x = 0
    def _osword(self, c):
        p = c.x | c.y << 8; m = c.m
        if c.a == 1:
            cs = c.cycles // 20000
            m[p:p + 5] = bytes([cs & 255, cs >> 8 & 255, cs >> 16 & 255, cs >> 24 & 255, 0])
        elif c.a == 7:
            w = [m[p + 2 * i] | m[p + 2 * i + 1] << 8 for i in range(4)]
            self.sounds.append(tuple(v - 65536 if v >= 32768 else v for v in w))
    def _osrdch(self, c):
        c.a = self.typed.pop(0) if self.typed else 0; c.c = 0
    def _oscli(self, c):
        a = c.x | c.y << 8; s = bytearray()
        while c.m[a] != 13: s.append(c.m[a]); a += 1
        text = s.decode('ascii', 'replace'); self.commands.append(text)
        if self.on_cli: self.on_cli(text)
