#!/usr/bin/env python3
"""templates/: new-port.py makes each template into a new port, which builds and passes its own tests (make all test); the stand-ins it writes load
their shared modules, and a c642bbc port's source can .include the kit's 6502 pieces (lz4unpack.inc, sidsn.s) by name.
usage: test_templates.py   (needs make, ca65 / ld65)"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RAD = os.path.dirname(HERE)
if not shutil.which('make') or not (shutil.which('ca65') or os.environ.get('CC65_HOME')): sys.exit('needs make and ca65 / ld65: put them on PATH or set CC65_HOME')

PROBE = '''LZSRC = $70
LZDST = $72
LZEND = $74
LZMP  = $76
LZLEN = $78
LZOFF = $7A
LZTOK = $7C
.segment "CODE"
unpack:
.include "lz4unpack.inc"
SIDSH: .res 25
GOFF:  .res 21
SN_OUT: rts
.include "sidsn.s"
'''


def run(cmd, cwd, env):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(f'FAIL: {" ".join(cmd)} in {cwd}\n{r.stdout}{r.stderr}')
    return r.stdout


def main():
    env = dict(os.environ, RAD_TOOLS=RAD)
    t = tempfile.mkdtemp()
    try:
        for tpl in ('bbc2c64', 'c642bbc'):
            d = os.path.join(t, tpl)
            run([sys.executable, os.path.join(RAD, 'templates', 'new-port.py'), tpl, d, '--title', 'Test ' + tpl], t, env)
            left = [f for f in ('Makefile', 'tools.cfg.tmpl') if '@ZIPNAME@' in open(os.path.join(d, f)).read() or '@TITLE@' in open(os.path.join(d, f)).read()]
            assert not left, f'{tpl}: placeholders left in {left}'
            run(['make', 'all', 'test'], d, env)
            shims = sorted(f[:-3] for f in os.listdir(os.path.join(d, 'tools')) if f.endswith('.py') and f != 'radtools.py'
                           and open(os.path.join(d, 'tools', f)).read().startswith('# Stand-in for rad-tools/'))
            run([sys.executable, '-c', 'import sys; sys.path.insert(0, "tools"); import radtools\nfor m in sys.argv[1:]: __import__(m)'] + shims, d, env)
            print(f'  {tpl}: made, built, its tests pass; {len(shims)} stand-ins load')
            if tpl == 'c642bbc':
                run([sys.executable, '-c', 'import sys; sys.path.insert(0, "tools"); import sidsn; sidsn.write_tables("build")'], d, env)
                open(os.path.join(d, 'src', 'probe.s'), 'w').write(PROBE)
                mk = 'include Makefile\nprobe:\n\t$(CA65) $(ASFLAGS) -I build -o build/probe.o src/probe.s\n'
                open(os.path.join(d, 'probe.mk'), 'w').write(mk)
                run(['make', '-f', 'probe.mk', 'probe'], d, env)
                print('  c642bbc: src/ includes lz4unpack.inc and sidsn.s by name')
    finally:
        shutil.rmtree(t)
    print('OK')


main()
