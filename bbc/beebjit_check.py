#!/usr/bin/env python3
"""Boots a BBC port's disc in beebjit with no window, drives it from a small script, and compares screens with the last good run.

    beebjit_check.py SCRIPT [--dir PORT_DIR] [--store DIR] [--save] [--quiet]

The BBC side of c64/vice_check.py: the whole machine (CRTC, video ULA, VIAs, the floppy controller and the disc, the OS and DFS), so a disc
that doesn't boot, a file that doesn't load or a screen that comes out wrong shows up, which the 6502 simulator can't see.  It doesn't
replace a run on real hardware.

Everything happens at emulated times the script names, from power-on, in beebjit's accurate mode, so a run is the same each time with the
same beebjit: screens are compared exactly (common/shotcmp.py).

The script (one command a line, '#' starts a comment; paths are in the port's folder):
    machine master                master (default: Master 128, MOS 3.20), mos35, compact, or b (Model B)
    swram BANK                    make ROM bank BANK (hex) sideways RAM (a Model B game that needs it; once a bank)
    writeable [keep]              the disc is not write protected (a game that saves to it); keep: what it writes goes into the disc image
                                  file too (use a copy), so a later run can read it
    boot build/game.ssd           the disc in drive 0, booted with Shift+Break
    at SECONDS                    run until SECONDS after power-on
    wait SECONDS                  run SECONDS more
    key NAME [SECONDS]            hold a key (default 0.1 s), then let go: A-Z, 0-9, SPACE, RETURN, ESCAPE, SHIFT, CTRL, TAB, DELETE,
                                  UP, DOWN, LEFT, RIGHT, F0-F9, or one character; KEY+KEY holds both
    down NAME / up NAME           press a key and leave it held (a shot can be taken while it is down), then let it go
    poke ADDR BYTE...             write bytes (hex) into memory as the CPU sees it now (e.g. a game's variable, to reach a state sooner)
    dump FILE ADDR LEN            save memory (hex address and length) as the CPU sees it now into FILE (e.g. a screen, for a tool to read)
    shot NAME [dots N]            run to the end of the frame, take the screen and compare it with NAME from the last good run (dots: see
                                  common/shotcmp.py)

beebjit: BEEBJIT in the environment or the port's tools.cfg, else beebjit on the PATH; build it headless with its build_headless_opt.sh.
It reads its ROMs from roms/ beside it (beside the real file, when beebjit on the PATH is a link to it), so none are kept here.  The last
good screens are kept in STORE/NAME.png (default: rad-tools build/check_ports/beebjit/PORT/; not committed: they are the game's pictures).  Exit status: 0 same or new, 1 different or failed.
"""
import argparse, os, shutil, subprocess, sys, tempfile, time

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAD, 'common'))
import shotcmp

HZ = 2_000_000
KEYS = {'ESCAPE': 128, 'DELETE': 129, 'TAB': 130, 'RETURN': 131, 'CTRL': 132, 'SHIFT': 133, 'CAPSLOCK': 135, 'SPACE': 32,
        'UP': 146, 'DOWN': 147, 'LEFT': 148, 'RIGHT': 149, **{f'F{i}': 136 + i for i in range(10)}}
MACHINES = {'master': ['-master'], 'mos35': ['-mos35'], 'compact': ['-compact'], 'b': []}
W, H = 768, 640                                         # beebjit's frame: 640x512 and a 64-pixel border


def key_codes(name):
    out = []
    for k in name.split('+'):
        if k.upper() in KEYS: out.append(KEYS[k.upper()])
        elif len(k) == 1: out.append(ord(k.upper()))
        else: raise ValueError(f'{k}: not a key name')
    return out


def beebjit_path(folder):
    """BEEBJIT from the environment, else the port's tools.cfg, else beebjit on the PATH"""
    x = os.environ.get('BEEBJIT')
    try:
        for line in ([] if x else open(os.path.join(folder, 'tools.cfg'))):
            k, _, v = line.split('#', 1)[0].partition('=')
            if k.strip() == 'BEEBJIT' and v.strip(): x = v.strip()
    except OSError: pass
    x = os.path.expanduser(x or 'beebjit')
    return os.path.realpath(x if os.sep in x else (shutil.which(x) or x))    # realpath: beebjit finds roms/ beside the real file, not a symlink


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('script')
    ap.add_argument('--dir', default='.', help="the port's folder (paths in the script are in it; default: here)")
    ap.add_argument('--store', help='where the last good screens are (default: rad-tools build/check_ports/beebjit/<port folder name>)')
    ap.add_argument('--save', action='store_true', help='make this run the last good one')
    ap.add_argument('--timeout', type=float, default=300, help='real seconds before beebjit is stopped (default 300)')
    ap.add_argument('--quiet', action='store_true', help='one line of result')
    a = ap.parse_args()
    folder = os.path.abspath(a.dir)
    store = a.store or os.path.join(RAD, 'build', 'check_ports', 'beebjit', os.path.basename(folder))
    os.makedirs(store, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='beebjit_check.')
    args, cmds, shots, t, machine, disc, extra = [], [], [], 0, 'master', None, []
    try:
        for n, line in enumerate(open(a.script), 1):
            f = line.split('#', 1)[0].split()
            if not f: continue
            op = f[0]
            def run_to(new):
                nonlocal t
                if new <= t: raise ValueError(f'line {n}: {line.strip()}: that time has passed (now {t / HZ:.2f} s)')
                cmds.extend([f'breakat {new}', 'c']); t = new
            if op == 'machine':
                if f[1] not in MACHINES: raise ValueError(f'line {n}: machine {f[1]}: one of {", ".join(MACHINES)}')
                machine = f[1]
            elif op == 'swram': extra += ['-swram', f[1]]
            elif op == 'writeable': extra += ['-writeable'] + (['-mutable'] if f[1:2] == ['keep'] else [])
            elif op == 'boot': disc = os.path.join(folder, f[1])
            elif op == 'at': run_to(int(float(f[1]) * HZ))
            elif op == 'wait': run_to(t + int(float(f[1]) * HZ))
            elif op == 'key':
                codes = key_codes(f[1])
                cmds.extend(f'keydown {c}' for c in codes)
                run_to(t + int(float(f[2] if len(f) > 2 else 0.1) * HZ))
                cmds.extend(f'keyup {c}' for c in codes)
            elif op in ('down', 'up'): cmds.extend(f'key{op} {c}' for c in key_codes(f[1]))
            elif op == 'poke': cmds.append('writem ' + ' '.join(f[1:]))     # poke ADDR BYTE... (hex): into memory as the CPU sees it
            elif op == 'dump':                                  # dump FILE ADDR LEN (hex): memory as the CPU sees it now, into a file
                cmds.append(f'savemem {os.path.join(folder, f[1])} {f[2]} {f[3]}')
            elif op == 'shot':
                dots = int(f[3]) if len(f) > 3 and f[2] == 'dots' else None
                path = os.path.join(tmp, f'{len(shots)}.bgra')
                cmds.extend(['framestop 1', 'c', f'saveframe {path}', 'framestop 0'])
                t += HZ // 25                                    # (the frame's end is at most a frame on: later times stay ahead of it)
                shots.append((f[1], path, dots))
            else: raise ValueError(f'line {n}: {op}: not a command')
        if not disc: raise ValueError('the script boots no disc (boot FILE)')
        if not os.path.exists(disc): raise ValueError(f'{disc}: not there (build the port first)')
        cmds.append('q')
        exe = beebjit_path(folder)
        if not os.path.exists(exe): raise ValueError(f'{exe}: no beebjit (BEEBJIT= in tools.cfg)')
        fast = [] if any(c.startswith('keydown') for c in cmds) else ['-fast']    # beebjit's -fast drops keys (checked: the title never sees SPACE), so a script that presses keys runs at real speed
        args = [exe, '-headless'] + MACHINES[machine] + extra + fast + ['-accurate', '-0', disc, '-autoboot', '-commands', ';'.join(cmds)]
        t0 = time.time()
        with open(os.path.join(store, 'beebjit.log'), 'w') as log:
            subprocess.run(args, cwd=os.path.dirname(os.path.realpath(exe)), stdout=log, stderr=subprocess.STDOUT, timeout=a.timeout)
        secs = time.time() - t0
        from PIL import Image
        results, bad = [], 0
        for name, path, dots in shots:
            if not os.path.exists(path):
                results.append((name, 'FAILED: no frame (see beebjit.log)')); bad += 1; continue
            im = Image.frombytes('RGBA', (W, H), open(path, 'rb').read(), 'raw', 'BGRA').convert('RGB')
            r = shotcmp.compare(store, name, im, dots, a.save)
            results.append((name, r.text))
            if not r.ok: bad += 1
    except subprocess.TimeoutExpired:
        results, bad, secs = [('', f'FAILED: beebjit still running after {a.timeout:.0f} s')], 1, a.timeout
    except (ValueError, OSError) as e:
        results, bad, secs = [('', f'FAILED: {e}')], 1, 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if a.quiet:
        print(('; '.join(f'{n} {r}' if n else r for n, r in results if r != 'same') or f'{len(results)} screens the same') + f' ({secs:.0f} s)')
    else:
        for n, r in results: print(f'  {n:12} {r}' if n else '  ' + r)
        print(f'  {secs:.1f} s; screens in {store}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
