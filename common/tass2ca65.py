#!/usr/bin/env python3
"""tass2ca65 - translate 64tass source (as in mwenge's Llamasoft disassemblies) to ca65, in the pds2ca65 unit layout.

    tass2ca65.py MAIN.asm -o OUTDIR [--unit NAME] [--org ADDR] [--check FILE.prg ...]

Writes OUTDIR/NAME.s (the whole program, every .include inlined in place) and OUTDIR/NAME.cfg, so common/pds2ca65/pds_link.py (and
c64-on-bbc/translate.link) assemble and link it: one .bin per `*=` block, ORG_<segment> symbols, a memory image with --image.
--check assembles and links, then compares the image with 64tass's PRG(s) byte for byte (a PRG with load address 0 is skipped).

What it knows of 64tass (the subset these sources use):
  *=ADDR                       a new segment at ADDR (blocks may go down as well as up)
  LABEL                        a label at column 0, alone or before an instruction / directive (no colon in 64tass)
  NAME = EXPR, NAME =*+1       constants and self-modified-operand labels
  .BYTE / .TEXT                bytes; .TEXT strings through the current .enc table (.cdef "AZ", $c1 ...; "none" = ASCII)
  .FILL N[, V]                 .res
  .include "FILE"              inlined (relative to the including file, then the main file's folder)
  <EXPR, >EXPR                 low / high byte of the whole expression (64tass) -> <(EXPR) / >(EXPR) (ca65 binds < > tighter)
Anything else on a directive line stops the translation with the file and line, rather than guessing."""
import argparse, os, re, subprocess, sys

DIRECTIVE_OK = {'.byte', '.text', '.fill', '.include', '.enc', '.cdef'}
LABEL_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)')


def split_comment(line):
    """(code, comment) with ';' inside quotes kept"""
    q = None
    for i, c in enumerate(line):
        if q:
            if c == q: q = None
        elif c in '"\'': q = c
        elif c == ';': return line[:i], line[i:]
    return line, ''


def split_args(s):
    out, cur, q, depth = [], '', None, 0
    for c in s:
        if q:
            cur += c
            if c == q: q = None
        elif c in '"\'': q = c; cur += c
        elif c == '(': depth += 1; cur += c
        elif c == ')': depth -= 1; cur += c
        elif c == ',' and depth == 0: out.append(cur.strip()); cur = ''
        else: cur += c
    if cur.strip(): out.append(cur.strip())
    return out


def tr_expr(e):
    """64tass expression -> ca65: a leading < or > takes the whole expression"""
    e = e.strip()
    if e[:1] in '<>' and len(e) > 1: return f'{e[0]}({e[1:].strip()})'
    return e


def tr_operand(op):
    op = op.strip()
    if not op: return ''
    if op.startswith('#'): return '#' + tr_expr(op[1:])
    if op.startswith('(#'): return '#(' + op[2:]                    # 64tass: CMP (#>X) + $10 is immediate
    return op


class Tass:
    def __init__(self, main):
        self.root = os.path.dirname(os.path.abspath(main)); self.out = []; self.segments = []; self.hoist = []; self.base = None
        self.enc = {}; self.encname = 'none'; self.tables = {'none': {}}

    def encode(self, s, where):
        t = self.tables.get(self.encname, {})
        b = []
        for ch in s:
            if ch in t: b.append(t[ch])
            elif ord(ch) < 128: b.append(ord(ch))
            else: sys.exit(f'{where}: {ch!r} has no byte in .enc "{self.encname}"')
        return b

    def data(self, args, where, text):
        vals = []
        for a in split_args(args):
            if a[:1] in '"\'' and a[-1:] == a[:1] and len(a) >= 2:
                vals += [f'${x:02X}' for x in (self.encode(a[1:-1], where) if text else [ord(c) for c in a[1:-1]])]
            else: vals.append(tr_expr(a))
        return vals

    def file(self, path):
        rel = os.path.relpath(path, self.root)
        self.out.append(f'; ---- {rel}')
        for n, raw in enumerate(open(path, encoding='latin-1').read().split('\n'), 1):
            self.line(raw.rstrip('\r'), path, f'{rel}:{n}')

    def line(self, raw, path, where):
        code, comment = split_comment(raw)
        if not code.strip(): self.out.append(comment); return
        s = code.rstrip()
        m = re.match(r'^\*\s*=\s*(.+)$', s.strip())
        if m:
            at = m.group(1).strip() if not self.base else f'{self.base} + {m.group(1).strip()}'
            seg = f'S{len(self.segments):02d}_{m.group(1).strip().lstrip("$")}'
            self.segments.append(seg)
            self.out += [f'.segment "{seg}"', f'.org {at}', f'ORG_{seg} = {at}']
            return
        label = None
        if not s[0].isspace() and s[0] != '.':
            lm = LABEL_RE.match(s)
            if not lm: sys.exit(f'{where}: cannot read {s!r}')
            label = lm.group(1); s = s[lm.end():]
        rest = s.strip()
        if rest.startswith('='):                                       # NAME = EXPR
            if not label: sys.exit(f'{where}: = with no name')
            v = rest[1:].strip()
            if re.fullmatch(r'\$[0-9A-Fa-f]{1,2}|%[01]{1,8}|[0-9]{1,3}', v) and int(v.replace('$', '0x').replace('%', '0b'), 0) < 256:
                self.hoist.append(f'{label} = {v}')                     # a zero-page constant defined after its use: ca65 needs it first
                self.out.append(f'; {label} = {v} (moved to the top) {comment}'.rstrip()); return
            self.out.append(f'{label} = {tr_expr(v)} {comment}'.rstrip()); return
        if label: self.out.append(f'{label}:')
        if not rest: return
        word, _, args = rest.partition(' ')
        if '\t' in word: word, _, more = word.partition('\t'); args = (more + ' ' + args).strip()
        w = word.lower()
        if w.startswith('.'):
            if w not in DIRECTIVE_OK: sys.exit(f'{where}: directive {word} is not handled')
            if w == '.include':
                name = args.strip().strip('"')
                for base in (os.path.dirname(path), self.root):
                    p = os.path.join(base, name)
                    if os.path.exists(p): self.file(p); return
                sys.exit(f'{where}: {name} not found')
            if w == '.enc':
                self.encname = args.strip().strip('"'); self.tables.setdefault(self.encname, {}); return
            if w == '.cdef':
                a = split_args(args); rng = a[0].strip('"'); base = int(a[1].replace('$', '0x'), 0)
                for i in range(ord(rng[0]), ord(rng[1]) + 1): self.tables[self.encname][chr(i)] = base + i - ord(rng[0])
                return
            if w == '.fill':
                a = split_args(args); self.out.append(f'    .res {tr_expr(a[0])}' + (f', {tr_expr(a[1])}' if len(a) > 1 else '') + f' {comment}'.rstrip()); return
            vals = self.data(args, where, w == '.text')
            self.out.append('    .byte ' + ', '.join(vals) + f' {comment}'.rstrip()); return
        self.out.append(f'    {w} {tr_operand(args)} {comment}'.rstrip())


def write_unit(t, outdir, name):
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, name + '.s'), 'w', encoding='latin-1') as f:
        f.write(f'; unit {name}: translated from 64tass by rad-tools common/tass2ca65.py\n.feature labels_without_colons\n')
        f.write('; zero-page constants (ca65 picks zero-page addressing only for a value it already knows)\n' + '\n'.join(t.hoist) + '\n')
        f.write('\n'.join(t.out) + '\n')
    with open(os.path.join(outdir, name + '.cfg'), 'w') as f:
        f.write('MEMORY {\n' + ''.join(f'    M{k}: start = $0000, size = $10000, type = rw, file = "{s}.bin";\n' for k, s in enumerate(t.segments)) + '}\nSEGMENTS {\n'
                + ''.join(f'    {s}: load = M{k}, type = rw, optional = yes;\n' for k, s in enumerate(t.segments)) + '}\n')


def check(outdir, name, prgs, org=None):
    link = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pds2ca65', 'pds_link.py')
    img = os.path.join(outdir, name + '.img')
    subprocess.run([sys.executable, '-I', link, os.path.join(outdir, name + '.s'), '--image', img], check=True, stdout=subprocess.DEVNULL)
    mem = open(img, 'rb').read(); bad = 0
    for p in prgs:
        d = open(p, 'rb').read(); a = d[0] | d[1] << 8
        if a == 0 and org is not None: a = org                             # 64tass with no *=: the build places it (exomizer ...,0xe000)
        if a == 0: print(f'{p}: load address 0, skipped'); continue
        diff = [a + i for i, b in enumerate(d[2:]) if mem[a + i] != b]
        print(f'{p}: ${a:04X}-${a + len(d) - 3:04X} ' + ('same' if not diff else f'{len(diff)} bytes differ, first at ${diff[0]:04X}'))
        bad += bool(diff)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('main'); ap.add_argument('-o', default='.'); ap.add_argument('--org', help='where the source\'s address 0 goes: a source with no *= that its build places (exomizer FILE,0xe000); its own *= are then relative to it'); ap.add_argument('--unit'); ap.add_argument('--check', nargs='*', default=[])
    a = ap.parse_args()
    name = a.unit or os.path.splitext(os.path.basename(a.main))[0]
    t = Tass(a.main)
    if a.org: t.base = a.org; t.line('*=0', a.main, 'command line')
    t.file(os.path.abspath(a.main)); write_unit(t, a.o, name)
    print(f'{a.o}/{name}.s: {len(t.segments)} segments')
    if a.check: sys.exit(1 if check(a.o, name, a.check, int(a.org.replace('$', '0x'), 0) if a.org else None) else 0)


if __name__ == '__main__': main()
