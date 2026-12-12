#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""pds_link - assemble and link a pds2ca65 unit, list its segments, and build a memory image.

  pds_link.py UNIT.s [-D NAME=val]... [--image out.bin] [--base 0] [--ca65 PATH --ld65 PATH]

Runs ca65 (-i, ignore case) and ld65 with UNIT.cfg (one output file per ORG block), then reads the linker's debug file for the symbols
ORG_<segment> (run address) and LOAD_<segment> (stored-at address of `ORG a,b`).  Prints one line per segment:  load address, run address, size.
--image writes a 64 KB memory image with every segment placed at its load address (overlaps are reported, later blocks win)."""
import argparse, os, re, subprocess, sys

def tool(name, hint):
    for p in (hint, os.path.join(os.environ.get('CC65_HOME', ''), 'bin', name), os.path.expanduser(f'~/retro/emulators/cc65/bin/{name}'), name):
        if p and (os.path.isfile(p) or subprocess.run(['which', p], capture_output=True).returncode == 0): return p
    sys.exit(f'{name} not found (set CC65_HOME or use --{name})')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('unit'); ap.add_argument('-D', action='append', default=[]); ap.add_argument('--image'); ap.add_argument('--ca65'); ap.add_argument('--ld65')
    a = ap.parse_args(); d = os.path.dirname(os.path.abspath(a.unit)); name = os.path.splitext(os.path.basename(a.unit))[0]
    ca65, ld65 = tool('ca65', a.ca65), tool('ld65', a.ld65)
    subprocess.check_call([ca65, '-i', '-g'] + [x for kv in a.D for x in ('-D', kv)] + [f'{name}.s', '-o', f'{name}.o'], cwd=d)
    subprocess.check_call([ld65, '-C', f'{name}.cfg', f'{name}.o', '--dbgfile', f'{name}.dbg', '-o', os.devnull], cwd=d)
    sym = {}
    for l in open(os.path.join(d, name + '.dbg')):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if 'val' in f: sym[f['name'].strip('"')] = int(f['val'], 16)
    img = bytearray(0x10000); owner = [None] * 0x10000; rows = []
    for key in sorted(k for k in sym if k.startswith('ORG_')):
        seg = key[4:]; p = os.path.join(d, seg + '.bin')
        if not os.path.exists(p):                                      # ca65 -i upper-cases symbol names: find the file case-insensitively
            hit = next((e for e in os.listdir(d) if e.lower() == (seg + '.bin').lower()), None)
            if not hit: continue
            p = os.path.join(d, hit)
        data = open(p, 'rb').read(); run = sym[key]; load = sym.get('LOAD_' + seg, run); rows.append((load, run, len(data), seg))
        for i, b in enumerate(data):
            if load + i < 0x10000:
                if owner[load + i] and owner[load + i] != seg: print(f'overlap at ${load+i:04X}: {owner[load+i]} / {seg}', file=sys.stderr)
                img[load + i] = b; owner[load + i] = seg
    for load, run, n, seg in sorted(rows): print(f'${load:04X}  run ${run:04X}  {n:6d} bytes  {seg}')
    if a.image: open(a.image, 'wb').write(img); print('wrote', a.image)
if __name__ == '__main__': main()
