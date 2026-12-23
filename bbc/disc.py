# SPDX-License-Identifier: GPL-3.0-only
"""BBC Master disc builder, driven by a small description in the port (its files, sides, load steps), so a port keeps its own data and not its own copy of the code.

    import disc
    d = disc.Disc('MYGAME', boot_option=2, sides=1, qualify='never')
    d.add('GAME', game_bytes, load=0x8000)                           # exec defaults to load
    d.add('MAP', lambda disc: map_bytes(disc))                       # bytes, or f(disc) called once the files are placed (it may ask disc.name_entry)
    d.loader('!BOOT', [('load', 'GAME', 0x3000), ('shadow',), ('call', 0x8003, 4), ('srload', 'GFX', 5)],
             org=0x0900, start=0x8000, start_bank=4, mode=130, cursor_off=True, buf=0x0B00)
    open('out.ssd', 'wb').write(d.build())                           # .dsd when sides=2

Files: add(name, data, load=0, exec=None, side=None, size=None): `side` 0 or 2 pins the file to that side, None lets the builder fill side 0 (after the
pinned files) and then side 2 (dfs.place); `first=` of build() names an unpinned file that has to come first.  A file is 'placed' once, but a loader's text names
the files by path, which depends on the side, so the build repeats until the sides stop changing.

Loader steps (loader.s runs them; a final START is added):
    ('cli', '*COMMAND text')              OSCLI
    ('load', name, addr)                  *LOAD <path> <addr>
    ('srload', name, bank[, addr[, flags]])   *SRLOAD <path> <addr, default 8000> <bank><flags, default ' Q' (quiet); '' for none>
    ('run', name)                         *RUN <path>
    ('unpack', src, dst, bank)            LZ4 block (disc.lz4 format of AB's lz4pack) at src to dst, bank 0 = main RAM   (needs unpack=True)
    ('shadow',)                           main $3000-$7FFF copied into the shadow screen                                 (needs shadow=True)
    ('call', addr, bank)                  JSR addr with `bank` paged in                                                 (needs call=True)
    ('vdu', bytes)                        the bytes (1 to 255) to OSWRCH, e.g. a palette before a loading picture
`<path>` is the file name as the OS needs it: qualify='never' bare names (a single-sided disc), 'other' only ':2.NAME' for side 2, 'always' ':0.NAME' / ':2.NAME'.
The loader options (loader(...)): org, start, start_bank, mode (VDU mode, 0 = none), no_interlace (*TV 0,1 before the mode change: no interlace), cursor_keys (*FX4,1 first: the cursor keys give codes, no copy cursor), cursor_off, check (refuse a non-Master; the message is `nomaster`),
hello (text after the mode change), lostflag (an address set to 0), buf (a page for the shadow copy), zp (15 bytes of zero page, default $70), limit (the loader must end below it).
"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dfs
HERE = os.path.dirname(os.path.abspath(__file__))
_SHIM = globals().get('__shim_file__')          # set when a port's stand-in loaded this module: the port's own folder is found from it


def _cc65():
    """cc65's folder: CC65_HOME in the environment, else CC65_HOME= in a tools.cfg above the port's stand-in (or the running script), else None (ca65 / ld65 from PATH)"""
    sys.path.insert(0, os.path.join(HERE, '..', 'common')); import toolcfg
    return toolcfg.cc65_home(_SHIM)


def step_bytes(step, path):
    """one step as the loader reads it; `path(name)` -> the name as the OS needs it"""
    k = step[0]
    if k == 'cli': return b'\x00' + step[1].encode('ascii') + b'\r'
    if k == 'load': return b'\x00' + f'*LOAD {path(step[1])} {step[2]:04X}'.encode('ascii') + b'\r'
    if k == 'run': return b'\x00' + f'*RUN {path(step[1])}'.encode('ascii') + b'\r'
    if k == 'srload':
        addr = step[3] if len(step) > 3 else 0x8000; flags = step[4] if len(step) > 4 else ' Q'
        return b'\x00' + f'*SRLOAD {path(step[1])} {addr:04X} {step[2]}{flags}'.encode('ascii') + b'\r'
    if k == 'unpack': return b'\x01' + step[1].to_bytes(2, 'little') + step[2].to_bytes(2, 'little') + bytes([step[3]])
    if k == 'start': return b'\x02'
    if k == 'shadow': return b'\x03'
    if k == 'call': return b'\x04' + step[1].to_bytes(2, 'little') + bytes([step[2]])
    if k == 'vdu':
        b = bytes(step[1]); assert 1 <= len(b) <= 255, 'a vdu step takes 1 to 255 bytes'
        return b'\x05' + bytes([len(b)]) + b
    raise ValueError(f'unknown loader step {step!r}')


def _script_inc(steps, path):
    """bootscript.inc: the steps as .byte lines (readable in a listing)"""
    out = []
    for s in steps:
        b = step_bytes(s, path)
        if b[0] == 0: out.append(f'    .byte 0\n    .byte "{b[1:-1].decode()}",13')
        else: out.append('    .byte ' + ', '.join(f'${x:02X}' for x in b))
    return '\n'.join(out) + '\n'


def assemble_loader(steps, path, org, start, start_bank=0, mode=0, no_interlace=False, cursor_keys=False, cursor_off=False, check=True, nomaster='This version needs a BBC Master', hello=None,
                    lostflag=0, buf=0, zp=0x70, limit=None, cc65=None):
    """the loader program for `steps` (a START step is added), assembled at `org`; -> bytes"""
    kinds = {s[0] for s in steps}
    steps = list(steps) + [('start',)]
    unpack, shadow, call, vdu = 'unpack' in kinds, 'shadow' in kinds, 'call' in kinds, 'vdu' in kinds
    if shadow and not buf: raise ValueError('a shadow step needs buf= (a free page)')
    cc = cc65 or _cc65()
    ca65, ld65 = (f'{cc}/bin/ca65', f'{cc}/bin/ld65') if cc else ('ca65', 'ld65')
    text = ['.macro LOADER_TEXTS']
    if check: text.append('nomaster: .byte "%s",13,10,0' % nomaster)
    if hello: text.append('hello: .byte "%s",13,10,0' % hello)
    text.append('.endmacro')
    params = ''.join(f'{k} = {v}\n' for k, v in (('ORG', f'${org:04X}'), ('START', f'${start:04X}'), ('START_BANK', start_bank), ('BUF', f'${buf:04X}'), ('ZP', f'${zp:02X}'),
        ('CHECK', int(bool(check))), ('MODE', mode), ('NO_INTERLACE', int(bool(no_interlace))), ('CURSOR_KEYS', int(bool(cursor_keys))), ('CURSOR_OFF', int(bool(cursor_off))), ('HAVE_HELLO', int(bool(hello))), ('LOSTFLAG', f'${lostflag:04X}'),
        ('HAVE_UNPACK', int(unpack)), ('HAVE_SHADOW', int(shadow)), ('HAVE_CALL', int(call)), ('HAVE_VDU', int(vdu)))) + '\n'.join(text) + '\n'
    size = (limit - org) if limit else 0x400
    with tempfile.TemporaryDirectory() as d:
        open(f'{d}/loaderparams.inc', 'w').write(params)
        open(f'{d}/bootscript.inc', 'w').write(_script_inc(steps, path))
        open(f'{d}/loader.cfg', 'w').write('MEMORY { L: start = $%04X, size = $%04X, file = "%%O"; }\nSEGMENTS { CODE: load = L, type = ro; }\n' % (org, size))
        run = lambda *a: subprocess.run(a, check=True, cwd=d, capture_output=True, text=True)
        try:
            run(ca65, '-I', d, '-o', 'loader.o', os.path.join(HERE, 'loader.s'))
            run(ld65, '-C', 'loader.cfg', '-o', 'loader.bin', 'loader.o')
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f'assembling the loader failed:\n{e.stderr}') from None
        code = open(f'{d}/loader.bin', 'rb').read()
    if buf and shadow and org <= buf < org + len(code): raise ValueError(f'the loader (${org:04X}-${org + len(code) - 1:04X}) runs into its buffer at ${buf:04X}')
    return code


class Disc:
    def __init__(self, title, boot_option=0, sides=1, title2=None, qualify=None, cc65=None):
        assert sides in (1, 2) and boot_option in (0, 1, 2, 3)
        self.title, self.title2, self.boot_option, self.nsides = title, title2, boot_option, sides
        self.qualify = qualify or ('never' if sides == 1 else 'other')
        assert self.qualify in ('never', 'other', 'always')
        self.cc65 = cc65; self.files = []; self.side_of = {}; self.log = []

    # ---- the description
    def add(self, name, data, load=0, exec=None, side=None, size=None):
        assert name not in [f['name'] for f in self.files], f'{name} twice'
        assert side in (None, 0, 2) and (side in (None, 0) or self.nsides == 2), side
        self.files.append(dict(name=name, data=data, load=load, exec=load if exec is None else exec, side=side, size=size))
    def loader(self, name, steps, org, start, side=None, **opts):
        """a file that is a loader program for `steps` (loaded and run at org)"""
        self.add(name, ('loader', list(steps), dict(org=org, start=start, **opts)), load=org, exec=org, side=side)

    # ---- once the files are placed
    def side(self, name): return self.side_of.get(name, 0)
    def path(self, name):
        """the file as the OS needs it (see the module doc); the side must be known: use it from a callable or a loader step, not before build()"""
        s = self.side(name)
        if self.qualify == 'never': return name
        if self.qualify == 'always': return (':2.' if s == 2 else ':0.') + name
        return (':2.' if s == 2 else '') + name
    def name_entry(self, name, width=8):
        """path + RETURN, zero-padded to `width`: a file name for a table the game reads (it passes it to OSFILE)"""
        e = (self.path(name) + '\r').encode('ascii'); assert len(e) <= width, f'{self.path(name)!r} is too long for a table entry of {width}'
        return e.ljust(width, b'\0')

    def _data(self, f):
        d = f['data']
        if isinstance(d, tuple) and d[0] == 'loader':
            kw = dict(d[2]); kw.setdefault('cc65', self.cc65)
            return assemble_loader(d[1], self.path, **kw)
        if callable(d): d = d(self)
        d = bytes(d)
        if f['size'] is not None: assert len(d) == f['size'], f"{f['name']}: {len(d)} bytes, declared {f['size']}"
        return d

    def layout(self, first=None):
        """-> ({0: [(name, load, exec, data)], 2: [...]}, rebuilt until the sides (and so the loaders' text) stop changing"""
        self.side_of = {f['name']: (f['side'] or 0) for f in self.files}
        for _ in range(6):
            data = {f['name']: self._data(f) for f in self.files}
            fixed0 = [(f['name'], data[f['name']]) for f in self.files if f['side'] == 0]
            fixed2 = [(f['name'], data[f['name']]) for f in self.files if f['side'] == 2]
            auto = [(f['name'], data[f['name']]) for f in self.files if f['side'] is None]
            if self.nsides == 1:
                sides = {0: fixed0 + auto, 2: []}
                if len(sides[0]) > 31 or sum(dfs.sectors(x[1]) for x in sides[0]) + 2 > 800: raise ValueError('the files do not fit on one side')
            else:
                sides = dfs.place(fixed0, auto, first=first, fixed2=fixed2)
            new = {n: s for s in sides for n, _ in sides[s]}
            if new == self.side_of:
                meta = {f['name']: f for f in self.files}
                return {s: [(n, meta[n]['load'], meta[n]['exec'], dd) for n, dd in sides[s]] for s in sides}
            self.side_of = new
        raise RuntimeError('the placement of the files does not settle')

    def build(self, first=None):
        sides = self.layout(first)
        self.sides = sides
        if self.nsides == 1: return dfs.build_ssd(sides[0], title=self.title, boot_option=self.boot_option)
        return dfs.build_dsd(sides[0], sides[2], title=self.title, title2=self.title2, boot_option=self.boot_option)
    def summary(self):
        return '; '.join(f"side {s}: {len(f)} files, {sum(dfs.sectors(x[3]) for x in f) + 2} of 800 sectors" for s, f in sorted(self.sides.items()) if f or s == 0)
