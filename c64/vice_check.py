#!/usr/bin/env python3
"""Boots a C64 port in VICE with no window, drives it from a small script, and compares screens with the last good run.

    vice_check.py SCRIPT [--dir PORT_DIR] [--store DIR] [--save] [--keep]

The 6502 simulator (common/sim6502.py) runs the code alone; this runs the whole machine: VIC-II, SID, CIAs, the 1541 with true drive
emulation, the KERNAL.  It catches what the simulator can't see: a disk that doesn't load, a layout change that breaks the display, a
raster split in the wrong place, a crash on a real CPU path.  It doesn't replace a run on real hardware.

Everything happens at points the script names (a checkpoint hit, a number of frames after it), so a run is the same each time on the
same VICE: screens are compared exactly, pixel by pixel (palette indices, so the palette and filters don't matter).

The script (one command a line, '#' starts a comment; paths are in the port's folder):
    machine vic20 [MEM]           run xvic, a VIC-20 with MEM expansion (none, 3k, 8k, 16k, 24k, all; default 24k) and its one joystick
                                  (first line; default: the C64).  Its screens are kept apart (STORE-vic20)
    model ntsc                    VICE's -model (before boot; default: VICE's own, PAL); its screens are kept apart (STORE-ntsc)
    boot build/c64/game.d64       autostart a .d64 (true drive emulation) or a .prg (put straight into memory: -autostartprgmode 1,
                                  so a 60 KB PRG that also fills $E000-$FFFF under the KERNAL is in place at once)
    cart game.crt                 start with this cartridge in (before boot, or instead of it: the machine starts from the cartridge)
    labels FILE.lbl               the label file for the lines after it (ADDR may then be a label, LABEL+N too)
    until LABEL [FILE.lbl] [N]    run until the CPU executes LABEL (a VICE label file from ld65 -Ln, or $hex), the N'th time (default 1)
    frames N                      run until N more frames have started (50 a second PAL, 60 NTSC)
    run N                         run N more instructions
    press fire|up|down|left|right N   hold joystick 2 for N frames, then let go (fire+left for both)
    type TEXT                     put TEXT into the KERNAL's keyboard buffer, as if typed (for a program that reads keys with GETIN)
    shot NAME                     run on to the bottom border (so the whole screen is one frame), take the screen and compare it with
                                  NAME from the last good run.  "shot NAME dots N": up to N changed dots (4 pixels or fewer each: a star moved a line)
                                  still count as the same: a starfield whose phase moves when the code before it changes
    hold DIR / release            hold the joystick until a later "release" (hold fire, then "until LABEL": catch code that runs during the press)
    peek ADDR [FILE.lbl] [N]      print N bytes (default 1) of C64 memory, for writing scripts
    dump FILE ADDR LEN            save LEN bytes (decimal, or $hex) of C64 memory as the CPU sees it into FILE in the store, for a tool to read
    poke ADDR [FILE.lbl] BYTE ... write bytes (hex, with or without $) into memory from ADDR: a test hook, e.g. a key the port's own scan ORs
                                  in each frame, or a test started in a set place
    dpeek $ADDR [N]               the same in drive 8's memory (true drive emulation), for a fast loader's drive code
    dregs                         drive 8's CPU registers
    store ADDR [END] [N]          run until the CPU writes to ADDR (..END), the N'th time; then regs shows the writer (PC is after it)
    regs                          print the CPU's registers (PC, A, X, Y, SP, flags), for finding where a port has stopped
    pc                            print the PC alone
    sidlog ADDR N FILE            save 25 bytes at ADDR (a port's copy of the SID registers) once a frame for N frames, into FILE in the
                                  store; c64/sidwav.py makes a WAV of it to listen to (VICE makes no sound in warp mode)

VICE: x64sc (VICE 3.6 or later, for the binary monitor), X64SC in the environment or tools.cfg.  The ROMs come with VICE (or your own
copies in ~/.local/share/vice); none are kept here.  With no display (a cloud build), x64sc is run under xvfb-run.
The last good screens are kept in STORE/NAME.png (default: rad-tools build/check_ports/vice/PORT/; not committed: they are the game's
pictures).  --save makes this run the last good one.  Exit status: 0 same or new, 1 different or failed.
"""
import argparse, os, shutil, socket, struct, subprocess, sys, time

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAD, 'common'))
import shotcmp
from PIL import Image
JOY = {'up': 1, 'down': 2, 'left': 4, 'right': 8, 'fire': 16}


class Mon:
    """VICE's binary monitor (docs: 'Binary monitor' in vice.texi).  Any command stops the machine; go() lets it run again."""
    def __init__(self, port, proc, timeout=60):
        t0 = time.time()
        while True:
            try:
                self.s = socket.create_connection(('127.0.0.1', port), timeout=timeout); break
            except OSError:
                if proc.poll() is not None: raise RuntimeError('x64sc stopped before its monitor could be reached')
                if time.time() - t0 > timeout: raise
                time.sleep(0.05)
        self.rid, self.events = 0, []

    def _recv(self, n):
        b = b''
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c: raise EOFError
            b += c
        return b

    def read(self):
        _, _, ln, typ, err, rid = struct.unpack('<BBIBBI', self._recv(12))
        return typ, err, rid, self._recv(ln)

    def cmd(self, typ, body=b''):
        self.rid += 1
        self.s.sendall(struct.pack('<BBIIB', 2, 2, len(body), self.rid, typ) + body)
        while True:
            t, err, rid, b = self.read()
            if rid == self.rid:
                if err: raise RuntimeError('monitor command %02x: error %02x' % (typ, err))
                return b
            self.events.append((t, b))

    def next_event(self):
        return self.events.pop(0) if self.events else (lambda r: (r[0], r[3]))(self.read())

    def until(self, addr, times=1, op=4, end=None):
        """run until the CPU executes addr (op 4; op 2: writes to addr..end) the times'th time from here"""
        for _ in range(times - 1): self.until(addr, 1, op, end); self.run(1)
        self.events.clear()
        n = struct.unpack('<I', self.cmd(0x12, struct.pack('<HHBBBB', addr, addr if end is None else end, 1, 1, op, 1))[:4])[0]
        self.cmd(0xaa)
        hit = False
        while True:
            t, b = self.next_event()
            if t == 0x11 and struct.unpack('<I', b[:4])[0] == n and b[4]: hit = True
            elif t == 0x62 and hit:
                self.stopped_pc = struct.unpack('<H', b[:2])[0]; return
            elif t == 0x61: raise RuntimeError('the CPU jammed at $%04X' % struct.unpack('<H', b[:2])[0])

    def run(self, n):
        while n > 0:
            k = min(n, 65535); n -= k
            self.events.clear()
            self.cmd(0x71, struct.pack('<BH', 0, k))
            while self.next_event()[0] != 0x62: pass

    def regs(self, space=0):
        """the CPU's registers: {'PC': .., 'A': .., 'X': .., 'Y': .., 'SP': .., 'FL': ..} (space 1: drive 8's)"""
        b, out = self.cmd(0x31, bytes([space])), {}
        names = {0: 'A', 1: 'X', 2: 'Y', 3: 'PC', 4: 'SP', 5: 'FL'}
        for i in range(struct.unpack('<H', b[:2])[0]):
            _, rid, val = struct.unpack('<BBH', b[2 + i * 4:6 + i * 4])
            if rid in names: out[names[rid]] = val
        return out

    def raster(self):
        """the VIC-II's raster line (the monitor's LIN register)"""
        b = self.cmd(0x31, b'\x00')
        for i in range(struct.unpack('<H', b[:2])[0]):
            _, rid, val = struct.unpack('<BBH', b[2 + i * 4:6 + i * 4])
            if rid == 0x35: return val
        raise RuntimeError("VICE's monitor gives no raster line")

    def frames(self, n):
        """run until the raster has started n new frames (steps of 2000 instructions: under one frame)"""
        last = self.raster()
        while n > 0:
            self.run(2000)
            r = self.raster()
            if r < last: n -= 1
            last = r

    def to_line(self, first, end):
        """run until the raster is in first..end-1 (steps of 40 instructions: a few lines at most)"""
        while not first <= self.raster() < end: self.run(40)

    def type(self, text): self.cmd(0x72, bytes([len(text)]) + text.encode('ascii'))
    def joy(self, port, value): self.cmd(0xa2, struct.pack('<HH', port, value))
    def poke(self, start, data): self.cmd(0x02, struct.pack('<BHHBH', 0, start, start + len(data) - 1, 0, 0) + bytes(data))
    def pc(self):
        b = self.cmd(0x31, b'\x00'); n = struct.unpack('<H', b[:2])[0]
        regs = {b[2 + i * 4 + 1]: struct.unpack('<H', b[2 + i * 4 + 2:2 + i * 4 + 4])[0] for i in range(n)}
        return regs.get(3)
    def mem(self, start, n, space=0): return self.cmd(0x01, struct.pack('<BHHBH', 0, start, start + n - 1, space, 0))[2:]

    def autostart(self, path, run=True):
        f = path.encode()
        self.cmd(0xdd, struct.pack('<BHB', 1 if run else 0, 0, len(f)) + f)

    def display(self, settle=True):
        """(width, height, pixels as palette indices), cropped to the screen and 32 pixels of border round it.  settle: first run on
        until the raster is below that, so every line shown is from the same frame"""
        b = self.cmd(0x84, b'\x01\x00')
        dh, yo, h = struct.unpack('<H', b[6:8])[0], struct.unpack('<H', b[10:12])[0], struct.unpack('<H', b[14:16])[0]
        if settle:
            self.to_line(min(yo + h + 32, dh - 8), dh)
            b = self.cmd(0x84, b'\x01\x00')
        hl = struct.unpack('<I', b[:4])[0]
        dw, dh, xo, yo, w, h, _ = struct.unpack('<HHHHHHB', b[4:17])
        o = 4 + hl if 8 + hl <= len(b) and struct.unpack('<I', b[4 + hl:8 + hl])[0] == len(b) - 8 - hl else hl
        buf = b[o + 4:o + 4 + struct.unpack('<I', b[o:o + 4])[0]]
        x0, y0 = max(0, xo - 32), max(0, yo - 32)
        x1, y1 = min(dw, xo + w + 32), min(dh - 8, yo + h + 32)
        return x1 - x0, y1 - y0, b''.join(buf[y * dw + x0:y * dw + x1] for y in range(y0, y1))

    def palette(self):
        b = self.cmd(0x91, b'\x01')
        p, o = [], 2
        for _ in range(struct.unpack('<H', b[:2])[0]):
            p.append(tuple(b[o + 1:o + 4])); o += 1 + b[o]
        return p

    def quit(self):
        try: self.cmd(0xbb)
        except (EOFError, OSError): pass


def labels(path):
    out = {}
    for line in open(path):
        f = line.split()
        if len(f) >= 3 and f[0] == 'al': out[f[2].lstrip('.')] = int(f[1], 16)
    return out


def address(word, lbl, folder):
    """$hex, 0xhex or a label (with +N or +$hex after it), from lbl or the script's labels file"""
    base, plus, off = word.partition('+')
    off = (int(off[1:], 16) if off.startswith('$') else int(off, 0)) if plus else 0
    if base.startswith('$'): return int(base[1:], 16) + off
    if base.lower().startswith('0x'): return int(base, 16) + off
    lbl = lbl or DEFAULT_LABELS[0]
    if not lbl: raise ValueError(f'{word}: a label needs its .lbl file (until LABEL FILE.lbl, or a labels line)')
    a = labels(os.path.join(folder, lbl)).get(base)
    if a is None: raise ValueError(f'{base}: not in {lbl}')
    return a + off


DEFAULT_LABELS = [None]


def x64sc_cmd(folder, name='X64SC'):
    """X64SC (or XVIC) from the environment, else the port's tools.cfg, else x64sc (xvic)"""
    x = os.environ.get(name)
    try:
        for line in ([] if x else open(os.path.join(folder, 'tools.cfg'))):
            k, _, v = line.split('#', 1)[0].partition('=')
            if k.strip() == name and v.strip(): x = v.strip()
    except OSError: pass
    x = os.path.expanduser(x or name.lower())
    if not os.environ.get('DISPLAY') and shutil.which('xvfb-run'): return ['xvfb-run', '-a', x]
    return [x]


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('script')
    ap.add_argument('--dir', default='.', help="the port's folder (paths in the script are in it; default: here)")
    ap.add_argument('--store', help='where the last good screens are (default: rad-tools build/check_ports/vice/<port folder name>)')
    ap.add_argument('--save', action='store_true', help='make this run the last good one')
    ap.add_argument('--limit', type=float, default=600, help='stop after this many emulated seconds (default 600): a step that never happens')
    ap.add_argument('--model', help="VICE's -model for this run (ntsc, pal ...), over the script's; the screens are kept apart (STORE-MODEL)")
    ap.add_argument('--quiet', action='store_true', help='one line of result')
    a = ap.parse_args()
    folder = os.path.abspath(a.dir)
    store = a.store or os.path.join(RAD, 'build', 'check_ports', 'vice', os.path.basename(folder))
    steps = []
    for n, line in enumerate(open(a.script), 1):
        f = line.split('#', 1)[0].split()
        if f: steps.append((n, f))
    model = a.model or next((f[1] for _, f in steps if f[0] == 'model'), None)
    if model: store += '-' + model                 # a model's screens are kept apart, from --model or the script's own line
    mach = next((f[1:] for _, f in steps if f[0] == 'machine'), ['c64'])
    vic = mach[0] == 'vic20'
    if vic:
        store += '-vic20'
        if model in ('pal', 'ntsc'): model = 'vic20' + model
    os.makedirs(store, exist_ok=True)
    port, t0 = free_port(), time.time()
    log = open(os.path.join(store, 'vice.log'), 'w')
    pre = x64sc_cmd(folder, 'XVIC' if vic else 'X64SC')
    args = pre + ['-default', '-silent', '-sounddev', 'dummy', '-warp', '+autostart-delay-random', '-drive8truedrive', '-autostartprgmode', '1',
                  *(['-controlport1device', '37', '-memory', mach[1] if len(mach) > 1 else '24k'] if vic else ['-controlport2device', '37']),
                          '-limitcycles', str(int(a.limit * 1_000_000)), '-binarymonitor', '-binarymonitoraddress', f'ip4://127.0.0.1:{port}']
    if model: args[len(pre) + 1:len(pre) + 1] = ['-model', model]       # after -default, which would put the model back to PAL
    for _, f in steps:
        if f[0] == 'cart': args += ['-cartcrt', os.path.join(folder, f[1])]
    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT)
    results, bad, where = [], 0, None
    say = (lambda s: None) if a.quiet else print
    try:
        m = Mon(port, proc)
        m.cmd(0x81)
        jp = 0 if vic else 1                             # the VIC-20's one joystick port, the C64's port 2
        m.joy(jp, 0x1f)                                   # port 2 is VICE's I/O simulation device: line levels, 1 = not pressed
        pal = None
        for n, f in steps:
            where = f'line {n}: {" ".join(f)}'
            op = f[0]
            if op in ('model', 'machine', 'cart'): continue
            elif op == 'labels': DEFAULT_LABELS[0] = f[1]
            elif op == 'boot': m.autostart(os.path.join(folder, f[1]))
            elif op == 'until':
                times = int(f.pop()) if f[-1].isdigit() else 1
                m.until(address(f[1], f[2] if len(f) > 2 else None, folder), times)
            elif op == 'store':
                times = int(f.pop()) if len(f) > 2 and f[-1].isdigit() else 1
                m.until(address(f[1], None, folder), times, 2, address(f[2], None, folder) if len(f) > 2 else None)
            elif op == 'frames': m.frames(int(f[1]))
            elif op == 'type': m.type(' '.join(f[1:]))
            elif op == 'run': m.run(int(f[1]))
            elif op == 'press':
                m.joy(jp, 0x1f & ~sum(JOY[d] for d in f[1].split('+'))); m.frames(int(f[2])); m.joy(jp, 0x1f)
            elif op == 'hold': m.joy(jp, 0x1f & ~sum(JOY[d] for d in f[1].split('+')))
            elif op == 'release': m.joy(jp, 0x1f)
            elif op == 'pc': say(f'PC: ${m.pc():04X}')
            elif op == 'sidlog':                                           # sidlog ADDR FRAMES FILE: 25 bytes (a SID register copy) a frame
                a0, n = address(f[1], None, folder), int(f[2])
                with open(os.path.join(store, f[3]), 'wb') as out:
                    for _ in range(n): m.frames(1); out.write(m.mem(a0, 25))
                say(f'{f[3]}: {n} frames (make a WAV with c64/sidwav.py)')
            elif op == 'peek':
                lbl = f[2] if len(f) > 2 and f[2].endswith('.lbl') else None
                n = f[3:] if lbl else f[2:]
                say(f'{f[1]}: ' + m.mem(address(f[1], lbl, folder), int(n[0]) if n else 1).hex(' '))
            elif op == 'dump':                                             # dump FILE ADDR LEN: memory as the CPU sees it, into FILE in the store
                a0, n = address(f[2], None, folder), int(f[3].lstrip('$'), 16) if f[3].startswith('$') else int(f[3])
                data = b''.join(m.mem(a, min(0x1000, a0 + n - a)) for a in range(a0, a0 + n, 0x1000))
                open(os.path.join(store, f[1]), 'wb').write(data)
                say(f'{f[1]}: {len(data)} bytes from ${a0:04X}')
            elif op == 'dpeek':                                            # drive 8's memory (true drive emulation)
                say(f'drive {f[1]}: ' + m.mem(int(f[1].lstrip('$'), 16), int(f[2]) if len(f) > 2 else 1, 1).hex(' '))
            elif op == 'dregs':
                say('drive  ' + '  '.join(f'{k} ${v:0{4 if k == "PC" else 2}X}' for k, v in m.regs(1).items()))
            elif op == 'regs':
                say('  '.join(f'{k} ${v:0{4 if k == "PC" else 2}X}' for k, v in m.regs().items()) + f'   (stopped at ${getattr(m, "stopped_pc", 0):04X})')
            elif op == 'poke':
                lbl = f[2] if len(f) > 3 and f[2].endswith('.lbl') else None
                m.poke(address(f[1], lbl, folder), [int(v.lstrip('$'), 16) for v in (f[3:] if lbl else f[2:])])
            elif op == 'shot':
                dots = int(f[3]) if len(f) > 3 and f[2] == 'dots' else None
                pal = pal or m.palette()
                w, h, pix = m.display()
                im = Image.frombytes('P', (w, h), pix)
                im.putpalette([c for rgb in pal for c in rgb] + [0] * (768 - 3 * len(pal)))
                r = shotcmp.compare(store, f[1], im, dots, a.save)
                results.append((f[1], r.text))
                if not r.ok: bad += 1
            else: raise ValueError(f'{op}: not a command')
        where = None
    except EOFError:
        bad += 1; results.append(('', f'FAILED at {where}: VICE stopped (the {a.limit:.0f} s limit: it never happened?)'))
    except Exception as e:
        bad += 1; results.append(('', f'FAILED at {where}: {e}'))
    finally:
        try: m.quit()
        except Exception: pass
        try: proc.wait(timeout=20)
        except subprocess.TimeoutExpired: proc.kill()
    secs = time.time() - t0
    if a.quiet:
        print(('; '.join(f'{n} {r}' if n else r for n, r in results if not r.startswith('same')) or f'{len(results)} screens the same') + f' ({secs:.0f} s)')
    else:
        for n, r in results: print(f'  {n:12} {r}' if n else '  ' + r)
        print(f'  {secs:.1f} s; screens in {store}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
