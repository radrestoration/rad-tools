#!/usr/bin/env python3
"""Builds every port against this rad-tools and compares what it makes with the last good build, so a change here that alters a port shows up.

    check_ports.py [PORT ...] [--ports DIR ...] [--quick] [--save] [--list] [--fetch] [--vice] [--beebjit]

The ports are listed in ports.cfg (how each builds, which original files it needs).  Each is found as a git repository, by folder name or by its origin
remote's name, up to two folders down in: every --ports DIR, else RAD_PORTS (environment, or RAD_PORTS= in rad-tools' tools.cfg; folders separated
by ':'), else the ports folder beside the tools folder this is in (~/retro/ports for ~/retro/tools/rad-tools) and the folders beside rad-tools.

For each port: what ports.cfg names under clean (default build/) is removed, `make TARGETS` runs with RAD_TOOLS set to this rad-tools, and every file the
build wrote (anything in the port's folder changed during the build, not .o and .dbg files, which carry paths and times) is hashed.  The port's working
tree is built as it is, uncommitted changes and all, and its build/ is made again from nothing.

  same        every file the same as the last good build
  DIFFERENT   files changed, added or gone (listed); check them, then --save to make this the last good build
  new         no last good build yet: this one is saved as it
  FAILED      make failed; the end of its log is shown (the whole log: build/check_ports/PORT.log here)
  skipped     the original files it needs are not there (ports.cfg: needs), or it was not found

--vice: a port with a VICE script (checks/boot.vice in the port; ports.cfg: vice = another path in the port) is then booted in VICE, with
no window, and its screens are compared with the last good run's (c64/vice_check.py; needs x64sc 3.6 or later, and xvfb-run where there is no display).  A port whose
files are DIFFERENT can still show the same screens: a layout change that the game doesn't show.
--beebjit: the same for a BBC port with a beebjit script (checks/boot.bbj in the port, or ports.cfg: beebjit; bbc/beebjit_check.py; needs a
headless beebjit build, BEEBJIT= in the port's tools.cfg or the environment).  The scripts are kept with each port; rad-tools has the checkers.
--fetch: a port whose needs are not there and that has a fetch command (ports.cfg: fetch, e.g. cloning the original's public source into
upstream/) runs it first, in its folder.  Files that are not public (disc images, a game's data) have no fetch and stay skipped.
--save saves every port that built as its last good build.  --quick leaves out the slow ones (Altered Beast).  --list shows where each port was found.
The last good builds are kept in build/check_ports/ here (not committed).  Exit status: 1 when a port is DIFFERENT or FAILED."""
import argparse, configparser, fnmatch, hashlib, json, os, re, shutil, subprocess, sys, time

RAD = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(RAD, 'build', 'check_ports')
SKIP_FILES = ('*.o', '*.dbg', '*.pyc')
SKIP_DIRS = ('.git', '__pycache__')


def cfg_value(folder, name):
    """NAME= in folder/tools.cfg (as the ports' Makefiles and stand-ins read it), or None"""
    try:
        for line in open(os.path.join(folder, 'tools.cfg')):
            k, _, v = line.split('#', 1)[0].partition('=')
            if k.strip() == name and v.strip(): return v.strip()
    except OSError: pass
    return None


def load_ports():
    c = configparser.ConfigParser(interpolation=None)
    c.read(os.path.join(RAD, 'ports.cfg'))
    return {n: dict(c[n]) for n in c.sections()}


def search_dirs(args):
    if args.ports: return [os.path.expanduser(d) for d in args.ports]
    env = os.environ.get('RAD_PORTS') or cfg_value(RAD, 'RAD_PORTS')
    if env: return [os.path.expanduser(d) for d in env.split(':') if d]
    return [os.path.join(os.path.dirname(os.path.dirname(RAD)), 'ports'), os.path.dirname(RAD)]


def origin_name(d):
    try:
        url = subprocess.run(['git', '-C', d, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
    except OSError: return None
    return re.sub(r'\.git$', '', url.rstrip('/').rsplit('/', 1)[-1].rsplit(':', 1)[-1]) if url else None


def find_ports(names, dirs):
    """name -> folder, for the names found: the first search folder that has it, the shallowest, a folder named like the port before one whose origin is"""
    best = {}
    def visit(d, rank, depth):
        try: entries = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError: return
        for e in entries:
            if not e.is_dir() or e.name.startswith('.'): continue
            if os.path.exists(os.path.join(e.path, '.git')):
                for n, how in ((e.name, 0), (origin_name(e.path), 1)):
                    if n in names and (rank, depth, how) < best.get(n, ((9,), e.path))[0]: best[n] = ((rank, depth, how), e.path)
            elif depth < 2: visit(e.path, rank, depth + 1)
    for i, d in enumerate(dirs):
        if os.path.isdir(d): visit(d, i, 1)
    return {n: p for n, (_, p) in best.items()}


def expand(folder, p):
    """$NAME (environment, else the port's tools.cfg) and ~ in a ports.cfg path; None when a $NAME is not set"""
    def var(m):
        v = os.environ.get(m.group(1)) or cfg_value(folder, m.group(1))
        if v is None: raise KeyError
        return v
    try: p = re.sub(r'\$(\w+)', var, p.strip())
    except KeyError: return None
    return os.path.join(folder, os.path.expanduser(p))


def missing_needs(folder, spec):
    """the first group in needs of which nothing is there, or None"""
    for group in filter(None, (g.strip() for g in (spec or '').split(';'))):
        if not any(p and os.path.exists(p) for p in (expand(folder, a) for a in group.split('|'))): return group
    return None


def outputs(folder, since):
    """{path: sha256} of the files in folder written at or after since"""
    out = {}
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            p = os.path.join(root, f)
            if any(fnmatch.fnmatch(f, s) for s in SKIP_FILES) or os.path.islink(p): continue
            try:
                if os.stat(p).st_mtime < since: continue
                out[os.path.relpath(p, folder)] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            except OSError: pass
    return out


def build(name, folder, port):
    for c in (port.get('clean') or 'build').split():
        p = os.path.normpath(os.path.join(folder, c))
        if not p.startswith(folder + os.sep): sys.exit(f'ports.cfg [{name}] clean = {c}: outside the port')
        if os.path.isdir(p) and not os.path.islink(p): shutil.rmtree(p)
        elif os.path.lexists(p): os.remove(p)
    os.makedirs(STORE, exist_ok=True)
    log = os.path.join(STORE, name + '.log')
    env = dict(os.environ, RAD_TOOLS=RAD)
    since = time.time() - 1                             # (a file system that keeps whole seconds)
    t = time.time()
    with open(log, 'w') as f:
        r = subprocess.run(['make'] + port['make'].split(), cwd=folder, env=env, stdout=f, stderr=subprocess.STDOUT)
    return r.returncode, outputs(folder, since), log, time.time() - t


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('only', nargs='*', metavar='PORT', help='build only these ports (ports.cfg names)')
    ap.add_argument('--ports', action='append', metavar='DIR', help='look for the ports in DIR (more than once for more folders)')
    ap.add_argument('--quick', action='store_true', help='leave out the slow ports')
    ap.add_argument('--save', action='store_true', help='save each build that worked as its last good build')
    ap.add_argument('--list', action='store_true', help='show where each port was found, and build nothing')
    ap.add_argument('--fetch', action='store_true', help="run a port's fetch command (ports.cfg: fetch) when what it needs is not there")
    ap.add_argument('--vice', action='store_true', help='boot the ports that have a VICE script (ports.cfg: vice) and compare their screens')
    ap.add_argument('--beebjit', action='store_true', help='boot the ports that have a beebjit script (ports.cfg: beebjit) and compare their screens')
    a = ap.parse_args()
    ports = load_ports()
    for n in a.only:
        if n not in ports: sys.exit(f'{n}: not in ports.cfg ({", ".join(ports)})')
    names = a.only or list(ports)
    found = find_ports(set(names), search_dirs(a))
    w = max(len(n) for n in names)
    if a.list:
        for n in names: print(f'{n:{w}}  {found.get(n) or "not found"}')
        return 0
    bad, built = 0, set()
    for n in names:
        port, folder = ports[n], found.get(n)
        head = f'{n:{w}}  '
        if not folder:
            print(head + 'skipped: not found (--ports DIR, or RAD_PORTS)'); continue
        if a.quick and port.get('slow', '').lower() in ('yes', 'true', '1'):
            print(head + 'skipped: slow (--quick)'); continue
        miss = missing_needs(folder, port.get('needs'))
        if miss and a.fetch and port.get('fetch'):
            print(head + 'fetching ...', end='', flush=True)
            os.makedirs(STORE, exist_ok=True)
            with open(os.path.join(STORE, n + '.fetch.log'), 'w') as f:
                subprocess.run(port['fetch'], shell=True, cwd=folder, stdout=f, stderr=subprocess.STDOUT)
            print('\r', end='')
            time.sleep(1.1)                             # so what was fetched is older than the build's start (build: since)
            miss = missing_needs(folder, port.get('needs'))
        if miss:
            print(head + 'skipped: needs ' + (port.get('missing') or miss)); continue
        print(head + 'building ...', end='', flush=True)
        rc, out, log, secs = build(n, folder, port)
        print('\r' + head, end='')
        if rc:
            bad += 1
            print(f'FAILED (make exit {rc}, {secs:.0f} s); the end of {log}:')
            for line in open(log, errors='replace').read().splitlines()[-8:]: print('    ' + line)
            continue
        built.add(n)
        good_file = os.path.join(STORE, n + '.json')
        good = json.load(open(good_file))['files'] if os.path.exists(good_file) else None
        record = {'files': out, 'port_commit': subprocess.run(['git', '-C', folder, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip(),
                  'rad_tools_commit': subprocess.run(['git', '-C', RAD, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip(),
                  'when': time.strftime('%Y-%m-%d %H:%M')}
        if good is None:
            json.dump(record, open(good_file, 'w'), indent=1, sort_keys=True)
            print(f'new: {len(out)} files saved as the last good build ({secs:.0f} s)'); continue
        changed = sorted(p for p in out if p in good and good[p] != out[p])
        added = sorted(p for p in out if p not in good)
        gone = sorted(p for p in good if p not in out)
        if not (changed or added or gone):
            print(f'same ({len(out)} files, {secs:.0f} s)')
        else:
            bad += 1
            print(f'DIFFERENT ({len(changed)} changed, {len(added)} new, {len(gone)} not made; {secs:.0f} s)')
            for tag, ps in (('changed', changed), ('new', added), ('not made', gone)):
                for p in ps[:12]: print(f'    {tag:9} {p}')
                if len(ps) > 12: print(f'    {tag:9} ... and {len(ps) - 12} more')
        if a.save:
            json.dump(record, open(good_file, 'w'), indent=1, sort_keys=True)
            print(f'{"":{w}}  saved as the last good build')
    runs = (([('VICE', 'vice', 'c64/vice_check.py', 'checks/boot.vice')] if a.vice else [])
            + ([('beebjit', 'beebjit', 'bbc/beebjit_check.py', 'checks/boot.bbj')] if a.beebjit else []))
    for label, key, tool, default in runs:
        for n in names:
            port = ports[n]
            if n not in built: continue
            script = os.path.join(found[n], port.get(key) or default)    # kept in the port's own repository
            if not os.path.isfile(script):
                if port.get(key): bad += 1; print(f'{n:{w}}  {label}: FAILED: no {port[key]} in the port')
                continue
            for model in [None] + port.get(key + '_models', '').split():
                tag = f'{n + (" " + model if model else ""):{w}}  {label}'
                print(tag + ' ...', end='', flush=True)
                r = subprocess.run([sys.executable, os.path.join(RAD, tool), script, '--dir', found[n], '--quiet']
                                   + (['--model', model] if model else []) + (['--save'] if a.save else []), capture_output=True, text=True)
                print('\r' + tag + ': ' + (r.stdout.strip() or (r.stderr.strip().splitlines() or ['FAILED'])[-1]))
                if r.returncode: bad += 1
    return 1 if bad else 0


sys.exit(main())
