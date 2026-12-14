# SPDX-License-Identifier: GPL-3.0-only
"""Run a translated C64 game (a pds2ca65 unit) headless on sim6502 and reach its state from tests (from the Alien 3 and Altered Beast ports' c64_sim.py /
logic_sim.py).  The unit's segments are loaded from its .dbg and .bin files; the C64 hardware registers are plain RAM; the routines the port replaced are
traps.

    import logicsim
    class MyGame(logicsim.Game):
        SENT = 0xFFF0                                  # where a called routine returns to (any address nothing uses)
        def __init__(self, build_dir):
            super().__init__(build_dir, 'a3')          # loads build_dir/a3.dbg and the .bin of each ORG_ segment
            self.cpu.traps[self.S['JOYGET']] = self._joyget
    g = MyGame(dir); g.start_level(3, calls=('INIT_NEW', 'INIT_LEV', ...), sets={'ST_LIVES': 3}, entry='ALIVE')    # start at any level
    g.v('LIVES'), g.v('_X', 2), g.set('LEVEL', 4), g.word('PIXEL_XL', 'PIXEL_XH'), g.snapshot(WATCH, SCALARS)

`start_level` is data-driven: a port lists the routines the original runs before its first frame (no title, no disc load, no intro), the variables to set first, and
where the main loop starts.  `equiv.run` below compares two games (the full C64 program, and the BBC build) frame by frame."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bbcos
CPU = bbcos.CPU                                        # rad-tools' sim6502 (by path: a port's own module of that name may be imported)


class Syms(dict):
    """symbol table that finds lower-case names too (ca65 -i writes them upper-case into the debug file)"""
    def __missing__(self, k):
        if k.upper() in self: return dict.__getitem__(self, k.upper())
        raise KeyError(k)
    def __contains__(self, k): return dict.__contains__(self, k) or dict.__contains__(self, k.upper())
    def get(self, k, d=None): return self[k] if k in self else d


def load_syms(path):
    d = Syms()
    for l in open(path):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if 'val' in f: d.setdefault(f['name'].strip('"').upper(), int(f['val'], 16))
    return d


def load_segments(m, S, directory):
    """each ORG_<seg> symbol with a <seg>.bin (any case) beside the debug file: its bytes go to LOAD_<seg> (else the ORG address)"""
    names = {e.upper(): e for e in os.listdir(directory)}
    for k, v in sorted(S.items()):
        if k.startswith('ORG_'):
            p = names.get(k[4:] + '.BIN')
            if p:
                b = open(os.path.join(directory, p), 'rb').read(); a = S.get('LOAD_' + k[4:], v); m[a:a + len(b)] = b


class Game:
    SENT = 0xFFF0
    ZERO_REGS = False                                  # call() starts a routine with A, X, Y = 0 (True) or as they are (False: a test that set them first)

    def __init__(self, directory, unit, cpu=None):
        self.dir = directory; self.cpu = cpu or CPU(); self.m = self.cpu.m
        self.S = load_syms(f'{directory}/{unit}.dbg'); load_segments(self.m, self.S, directory)
        self.image = bytes(self.m)                     # before the program writes to what is I/O on the C64

    # ---- reaching state
    def v(self, name, i=0): return self.m[self.S[name] + i]
    def set(self, name, val, i=0): self.m[self.S[name] + i] = val
    def word(self, lo, hi=None): return self.v(lo) | (self.m[self.S[hi]] if hi else self.v(lo, 1)) << 8
    def snapshot(self, watch, scalars=()):
        """{name: [bytes of the array]} for watch {name: count}, and {name: byte} for scalars: a state to compare"""
        return {n: [self.v(n, i) for i in range(k)] for n, k in watch.items()} | {n: self.v(n) for n in scalars}

    # ---- running
    def run_until(self, name, maxc=20_000_000):
        """step until pc is `name` (a symbol or an address); a trap on the way runs and returns, as the replaced routine would"""
        c = self.cpu; start = c.cycles; a = self.S[name] if isinstance(name, str) else name
        while c.pc != a:
            if c.pc in c.traps: c.traps[c.pc](c); c.rts()
            else: c.step()
            if c.cycles - start > maxc: raise RuntimeError(f'did not reach {name}: at ${c.pc:04X}')
        return c.cycles - start

    def call(self, name, a=None, x=None, y=None, maxc=20_000_000, irq=False):
        """JSR name (or take it as an interrupt, irq=True: ends with RTI) and run until it returns; -> cycles.  A, X, Y as given, else as they are (ZERO_REGS: else 0)"""
        c = self.cpu
        z = (lambda v, old: old if v is None and not self.ZERO_REGS else (0 if v is None else v))
        c.a, c.x, c.y = z(a, c.a), z(x, c.x), z(y, c.y)
        if irq: c.push(self.SENT >> 8); c.push(self.SENT & 0xFF); c.push(c.p()); target = self.SENT
        else: c.push((self.SENT - 1) >> 8); c.push((self.SENT - 1) & 0xFF); target = self.SENT
        c.pc = self.S[name]
        try: return self.run_until(target, maxc)
        except RuntimeError: raise RuntimeError(f'runaway in {name} at ${c.pc:04X}') from None

    def start_level(self, level, level_var='LEVEL', calls=(), sets=None, entry=None, before=None, after=None):
        """what the original does before its first frame, for any level: `sets` ({name: value}, the level goes into `level_var` first), then `before(self)` if given
        (e.g. loading the level's data into the sideways bank), then each routine in `calls`, then `after(self)` (e.g. the chip registers the start-up code sets), then
        the program counter to `entry` (the main loop)"""
        self.set(level_var, level)
        for k, val in (sets or {}).items(): self.set(k, val)
        if before: before(self)
        for fn in calls: self.call(fn)
        if after: after(self)
        if entry: self.cpu.pc = self.S[entry]
