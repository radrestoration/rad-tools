# SPDX-License-Identifier: GPL-3.0-only
"""Build side of running original C64 game logic on the BBC Micro / Master: translate the C64 program, then patch the translation, then link it.

    import translate as T
    T.run_pds2ca65(RAD, include_dir, out_dir, 'a3', files)          # PDS source -> ca65 (rad-tools/pds2ca65)
    T.edit(out_dir, '3.s', lambda s: T.entry(s, 'JOYGET', 'jmp HAL_JOYGET'))
    r = T.link(RAD, f'{out_dir}/a3.s', ['ST_LEVEL=1'])             # -> CompletedProcess; .bin per ORG block + .dbg

The patch helpers work on the text of a translated file.  Each asserts how many places it found, so a change in the original source or in the translator
fails the build instead of silently patching the wrong thing:
    sub(s, old, new, count=1)       replace `old` (exactly `count` places)
    cut(s, first, upto)             drop the lines from label `first` up to (not including) label `upto`
    entry(s, label, code)           the routine at `label` starts with `code` instead (usually `rts` or `jmp HAL_x`): the original body stays, unreached
    setaddr(s, name, value)         `NAME = ...` becomes `NAME = value` (an address, or an expression of the port's labels)
The C64 itself is only named in c64.py; a port's patches are its own data.  See HAL.md for what the 6502 side (hal/) provides."""
import os, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', 'common'))
import toolcfg
_SHIM = globals().get('__shim_file__')


def _env():
    """the environment for the tools we run: CC65_HOME from the port's tools.cfg when it is not in the environment (the translator's linker runs ca65 / ld65)"""
    home = toolcfg.cc65_home(_SHIM)
    return dict(os.environ, CC65_HOME=home) if home else None


def edit(out, name, fn):
    """apply fn(text) -> text to out/name (latin-1 safe: the translator may write bytes that are not UTF-8)"""
    p = os.path.join(out, name); s = open(p, errors='surrogateescape').read(); s = fn(s); open(p, 'w', errors='surrogateescape').write(s)


def sub(s, old, new, count=1):
    n = s.count(old); assert n == count, (old, n)
    return s.replace(old, new)


def cut(s, first, upto):
    a = s.index(f'\n{first}:\n'); b = s.index(f'\n{upto}:\n', a)
    return s[:a] + s[b:]


def entry(s, label, code):
    return sub(s, f'\n{label}:\n', f'\n{label}:\n    {code}\n')


def setaddr(s, name, value):
    v = f'${value:04X}' if isinstance(value, int) else value                 # (or an expression of the port's labels)
    s, n = re.subn(rf'^({name}) = .*$', lambda m: f'{m[1]} = {v}', s, flags=re.M); assert n == 1, (name, n)
    return s


def run_pds2ca65(rad, include, out, unit, files, check=True, quiet=True, capture=False):
    """translate `files` (PDS source) into out/<unit>.s and the per-file .s; include: where the sources' INCLUDEs are"""
    cmd = [sys.executable, '-I', f'{rad}/common/pds2ca65/pds2ca65.py', '-I', include, '-o', out, '--unit', unit] + list(files)
    if capture: return subprocess.run(cmd, capture_output=True, text=True, env=_env())
    kw = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if quiet else {}
    kw['env'] = _env()
    return subprocess.check_call(cmd, **kw) if check else subprocess.call(cmd, **kw)


def link(rad, unit_s, defs=()):
    """assemble and link the unit (pds2ca65's linker: one .bin per ORG block, a .dbg) -> CompletedProcess (returncode, stdout, stderr)"""
    return subprocess.run([sys.executable, '-I', f'{rad}/common/pds2ca65/pds_link.py', unit_s] + [x for d in defs for x in ('-D', d)], capture_output=True, text=True, env=_env())


def load_syms(path, upper=True):
    """name -> value from a cc65 debug file (first definition wins; names upper-cased unless upper=False)"""
    d = {}
    for l in open(path):
        if l.startswith('sym\t'):
            f = dict(kv.split('=', 1) for kv in l.split('\t', 1)[1].strip().split(','))
            if 'val' in f:
                n = f['name'].strip('"'); d.setdefault(n.upper() if upper else n, int(f['val'], 16))
    return d
