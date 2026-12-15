#!/usr/bin/env python3
"""Make a new port from a template (bbc2c64: a C64 port of a BBC game; c642bbc: a BBC Master port of a C64 game).

    new-port.py bbc2c64 ~/retro/ports/Foo --title "Foo" [--name Foo] [--zipname Foo] [--publisher "Acme"] [--year 1987] [--authors "A B"] [--source "..."] [--link "..."]

Copies the template, fills in the @NAME@ @TITLE@ ... placeholders (a README is meant to be edited: whatever is left as @PLACEHOLDER@ shows what to write), and
writes the stand-ins in tools/ for the shared modules the template uses (make_shim.py: they find rad-tools like every other port: RAD_TOOLS in the environment or
tools.cfg, else a tools/rad-tools folder beside the ports) and tools/radtools.py.  It does not run git: `git init` and the first commit are yours."""
import argparse, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAD = os.path.dirname(HERE)
SHIMS = {   # template -> [(module in rad-tools, name of the stand-in, extra line)]
    'bbc2c64': [('c64/d64.py', 'd64.py', None), ('c64/prg.py', 'prg.py', None), ('c64/sidtab.py', 'sidtab.py', None), ('c64/timing.py', 'timing.py', None), ('c64/target.py', 'target.py', None),
                ('common/simc64.py', 'simc64.py', None), ('common/sim6502.py', 'sim6502.py', 'CPU = PlatformCPU'), ('common/soundmap.py', 'soundmap.py', None),
                ('common/palette.py', 'palette.py', None), ('common/modes.py', 'modes.py', None), ('common/shot.py', 'shot.py', None), ('common/levelselect.py', 'levelselect.py', None),
                ('common/beebasm2ca65.py', 'beebasm2ca65.py', None)],
    'c642bbc': [('bbc/disc.py', 'disc.py', None), ('bbc/disctest.py', 'disctest.py', None), ('bbc/lz4pack.py', 'lz4pack.py', None), ('c64-on-bbc/translate.py', 'translate.py', None),
                ('c64-on-bbc/c64.py', 'c64.py', None), ('c64-on-bbc/zpmap.py', 'zpmap.py', None), ('c64-on-bbc/sidsn.py', 'sidsn.py', None), ('c64-on-bbc/sim/logicsim.py', 'logicsim.py', None),
                ('c64-on-bbc/sim/chain.py', 'chain.py', None), ('c64-on-bbc/sim/equiv.py', 'equiv.py', None), ('common/simbbc.py', 'simbbc.py', None),
                ('common/sim6502.py', 'sim6502.py', 'CPU = PlatformCPU'), ('common/soundmap.py', 'soundmap.py', None), ('common/palette.py', 'palette.py', None),
                ('common/modes.py', 'modes.py', None), ('common/shot.py', 'shot.py', None), ('common/levelselect.py', 'levelselect.py', None)],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('template', choices=sorted(SHIMS)); ap.add_argument('dest')
    ap.add_argument('--title', required=True); ap.add_argument('--name'); ap.add_argument('--zipname')
    ap.add_argument('--publisher', default='@PUBLISHER@'); ap.add_argument('--year', default='@YEAR@'); ap.add_argument('--authors', default='@AUTHORS@')
    ap.add_argument('--source', default='@SOURCE@'); ap.add_argument('--link', default='@LINK@')
    a = ap.parse_args()
    dest = os.path.abspath(os.path.expanduser(a.dest))
    if os.path.exists(dest) and os.listdir(dest): sys.exit(f'{dest} exists and is not empty')
    name = a.name or os.path.basename(dest); zipname = a.zipname or name.replace(' ', '')
    subst = {'@NAME@': name, '@TITLE@': a.title, '@ZIPNAME@': zipname, '@PUBLISHER@': a.publisher, '@YEAR@': a.year, '@AUTHORS@': a.authors, '@SOURCE@': a.source, '@LINK@': a.link}
    src = os.path.join(HERE, a.template)
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        rel = os.path.relpath(root, src); os.makedirs(os.path.join(dest, rel), exist_ok=True)
        for f in files:
            data = open(os.path.join(root, f), 'rb').read()
            try:
                text = data.decode('utf-8')
                for k, v in subst.items(): text = text.replace(k, v)
                data = text.encode('utf-8')
            except UnicodeDecodeError: pass
            open(os.path.join(dest, rel, f), 'wb').write(data)
    tools = os.path.join(dest, 'tools'); os.makedirs(tools, exist_ok=True)
    shim = os.path.join(RAD, 'make_shim.py')
    subprocess.check_call([sys.executable, shim, '--bootstrap', os.path.join(tools, 'radtools.py')])
    for rel, out, extra in SHIMS[a.template]:
        subprocess.check_call([sys.executable, shim, rel, os.path.join(tools, out)] + ([extra] if extra else []))
    print(f'{dest}: new {a.template} port "{a.title}" (no git repository made).  Next: edit README.md and NOTES.md, copy tools.cfg.tmpl to tools.cfg, `make`.')


main()
