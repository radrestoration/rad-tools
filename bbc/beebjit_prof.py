#!/usr/bin/env python3
"""Where a BBC port spends its time: samples the program counter and the sideways bank in beebjit, and counts the samples by label.

    beebjit_prof.py SCRIPT [--dir PORT_DIR] [--samples N] [--every MS] [--labels FILE[@BANK]] ... [--top N]

SCRIPT is a beebjit_check script (machine, swram, boot, at, wait, key; shot lines are skipped): it gets the game to the moment to
measure, and the samples start where it ends.  Each sample stops beebjit at an emulated time, reads the PC and the OS's copy of
ROMSEL ($F4), and goes on.  The times step by MS milliseconds plus a few cycles, so they don't lock to the 50 Hz field.

Labels are ld65 VICE label files (`ld65 -Ln`): FILE@BANK (hex) for code linked into a sideways bank ($8000-$BFFF with that bank
paged in), plain FILE for main RAM, shadow RAM and HAZEL.  A sample counts against the nearest global label at or below its PC
(local labels, with @ in the name, are skipped); with no label it counts as its bank and page.

Iridis Alpha's renderer was profiled this way (300 samples over 60 s of play): the share per routine showed where a picture's
170 ms went, which no single timing could.  A sample costs beebjit a stop and a restart, so 300 samples take a few minutes.
"""
import argparse, bisect, collections, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beebjit_check import HZ, MACHINES, key_codes, beebjit_path


def load_labels(spec):
    path, _, bank = spec.partition('@')
    out = []
    for line in open(path):
        m = re.match(r'al ([0-9A-Fa-f]+) \.(\S+)', line)
        if m and '@' not in m.group(2): out.append((int(m.group(1), 16), m.group(2)))
    return (int(bank, 16) if bank else None), sorted(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('script')
    ap.add_argument('--dir', default='.', help="the port's folder (default: here)")
    ap.add_argument('--samples', type=int, default=300)
    ap.add_argument('--every', type=float, default=100, help='milliseconds between samples (default 100)')
    ap.add_argument('--labels', action='append', default=[], help='FILE or FILE@BANK (repeat)')
    ap.add_argument('--top', type=int, default=25)
    ap.add_argument('--timeout', type=float, default=1200)
    a = ap.parse_args()
    folder = os.path.abspath(a.dir)

    cmds, t, machine, extra, disc = [], 0, 'master', [], None
    def run_to(new):
        nonlocal t
        if new <= t: raise SystemExit(f'{new / HZ:.2f} s: that time has passed (now {t / HZ:.2f} s)')
        cmds.extend([f'breakat {new}', 'c']); t = new
    for n, line in enumerate(open(os.path.join(folder, a.script)), 1):
        f = line.split('#', 1)[0].split()
        if not f: continue
        if f[0] == 'machine': machine = f[1]
        elif f[0] == 'swram': extra += ['-swram', f[1]]
        elif f[0] == 'boot': disc = os.path.join(folder, f[1])
        elif f[0] == 'at': run_to(int(float(f[1]) * HZ))
        elif f[0] == 'wait': run_to(t + int(float(f[1]) * HZ))
        elif f[0] == 'key':
            codes = key_codes(f[1])
            cmds.extend(f'keydown {c}' for c in codes)
            run_to(t + int(float(f[2] if len(f) > 2 else 0.1) * HZ))
            cmds.extend(f'keyup {c}' for c in codes)
        elif f[0] != 'shot': raise SystemExit(f'line {n}: {f[0]}: not a command')
    if not disc: raise SystemExit('the script boots no disc')
    step = int(a.every / 1000 * HZ) + 97                    # +97 cycles: don't sample the same point of every field
    for _ in range(a.samples):
        run_to(t + step)
        cmds.append('m f4 1')
    cmds.append('q')

    exe = beebjit_path(folder)
    fast = [] if any(c.startswith('keydown') for c in cmds) else ['-fast']   # -fast drops keys
    args = [exe, '-headless'] + MACHINES[machine] + extra + fast + ['-accurate', '-debug', '-run', '-0', disc, '-autoboot',
                                                                     '-commands', ';'.join(cmds)]
    out = subprocess.run(args, cwd=os.path.dirname(os.path.realpath(exe)), capture_output=True, text=True,
                         errors='replace', timeout=a.timeout).stdout

    samples, pc = [], None
    for line in out.splitlines():
        m = re.match(r'\[ITRP\] ([0-9A-F]{4}):', line)
        if m: pc = int(m.group(1), 16); continue
        m = re.match(r'^00F4: ([0-9A-F]{2})', line)
        if m and pc is not None: samples.append((pc, int(m.group(1), 16) & 15)); pc = None
    if not samples: raise SystemExit('no samples: see beebjit\'s output (is the script\'s disc built?)')

    tables = [load_labels(s) for s in a.labels]
    def name(pc, bank):
        best = None
        for b, labs in tables:
            if (0x8000 <= pc < 0xC000) != (b is not None) or (b is not None and b != bank): continue
            i = bisect.bisect_right(labs, (pc, '\uffff')) - 1
            if i >= 0 and (best is None or labs[i][0] > best[0]): best = labs[i]
        if best: return best[1]
        return f'bank {bank:X} page {pc >> 8:02X}' if 0x8000 <= pc < 0xC000 else f'page {pc >> 8:02X}'

    c = collections.Counter(name(pc, b) for pc, b in samples)
    print(f'{len(samples)} samples, every {a.every:g} ms from {t / HZ - len(samples) * step / HZ:.1f} s')
    for label, k in c.most_common(a.top):
        print(f'{100 * k / len(samples):5.1f}%  {k:4d}  {label}')


if __name__ == '__main__':
    main()
