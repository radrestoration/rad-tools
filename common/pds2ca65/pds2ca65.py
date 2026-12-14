#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""pds2ca65 - translate PDS (P.D.Systems "PDS" 6502 cross assembler, c.1985-89, PC) source into ca65.

Written for Michael J Archer's published C64 sources (Alien 3, Altered Beast).  Everything here is derived from those sources
(syntax census of ~42,000 lines), not from PDS documentation, which we do not have.  Facts that are inferred rather than proven are
marked  [inferred]  below and in README.md.

Dialect handled
  fields      [label] [op [operand]] [;comment]   label in column 0, '*' in column 0 = comment line
  numbers     &HEX  $HEX  %BIN  decimal  "c" (one-character string = its ASCII code)
  operators   + - * /  &(and)  !(or)  ~(xor) [inferred]  =  <>  < >(compare, after an operand)   unary < = HIGH byte, unary > = LOW byte
              (the opposite of ca65 - seen in START.PDS: LDA #>RAS_IRQ : STA $314)
  locals      !NAME  (scope ends at the next normal label)  ->  ca65 cheap local @NAME (same scope rule)
  directives  EQU  =(re-assignable)  ORG a[,b]  DB DW DL DH(low/high bytes) DS HEX DT/DEFM(text) INCLUDE INCBIN  IF/ELSE/ENDIF  MACRO/ENDM (@1..@9)
              DO/UNTIL (assembly-time loop)  REPEAT n (repeats the NEXT line n times) [inferred from every use: 'REPEAT 4 / LSR A']
              QUERY (interactive value -> ca65 -D NAME=value)  ERROR  and ignored: SEND END LIST LISTOPT FREE SKIP
  ORG         every ORG starts a new ca65 segment with .org, so each block assembles to its own file at its own address;
              ORG a,b = stored at a, runs at b (the load address is recorded in the symbol LOAD_<segment>).
              Segments carry the symbols ORG_<segment> (run address); pds_link.py builds the memory image from the linker's debug file.
Usage
  pds2ca65.py [-I dir]... [-o outdir] [--unit NAME] file.PDS...     translate (includes are translated too)
  --unit NAME   write NAME.s that .include's the translated files in the order given (PDS projects are sequences of files) and NAME.cfg
"""
import argparse, os, re, sys

MNEMONICS = set("ADC AND ASL BCC BCS BEQ BIT BMI BNE BPL BRK BVC BVS CLC CLD CLI CLV CMP CPX CPY DEC DEX DEY EOR INC INX INY JMP JSR LDA LDX LDY LSR NOP ORA PHA PHP PLA PLP ROL ROR RTI RTS SBC SEC SED SEI STA STX STY TAX TAY TSX TXA TXS TYA".split())
IMPLIED_A = {'ASL', 'LSR', 'ROL', 'ROR'}
DIRECTIVES = set("EQU ORG DB DW DL DH DS HEX DT DEFM INCLUDE INCBIN IF ELSE ENDIF MACRO ENDM DO UNTIL REPEAT QUERY ERROR SEND END LIST LISTOPT FREE SKIP".split())
RESERVED_SYMS = {'A': '_A', 'X': '_X', 'Y': '_Y', 'S': '_S'}     # ca65 reads these as registers
STRICT = False                                                  # --strict: do not wrap DB / # values to a byte
DO_MAX = 1024                                                   # assembly-time DO/UNTIL loops: upper bound on iterations

class Warn(list):
    def add(self, where, msg): self.append(f'{where}: {msg}')
WARN = Warn()

# ---------------------------------------------------------------------------- source loading
BAD = re.compile(r'[\x01-\x08\x0b-\x1f\x7f-\xff]')
def load_text(path):
    """lines of a PDS source.  Plain files are CRLF.  The older PDS (Altered Beast) wrote CR-only lines, NUL padding and a binary header
    that ends in control bytes right before the first real text; any line with control bytes keeps only what follows the last one."""
    b = open(path, 'rb').read().replace(b'\x00', b'').replace(b'\r\n', b'\n').replace(b'\r', b'\n')
    raw = b.decode('latin1').split('\n'); out = []; old = any(BAD.search(l) for l in raw[:1])
    head = 0
    while head < len(raw) and BAD.search(raw[head]): head += 1               # the binary header spills over the first line(s)
    for n, l in enumerate(raw):
        if BAD.search(l):
            if old and n >= head: break                                       # a control byte after the header (0x93) = end of the real text
            l = BAD.split(l)[-1]
            if n == 0: l = l.lstrip('&')                                      # a length byte that happens to be printable
        out.append(l)
    for n, l in enumerate(out):                      # the old format starts with stale editor-buffer text, up to a tab ruler line
        if 'F0F1F2F3F4F5F6F7F8F9' in l:
            out = [l.split('F0F1F2F3F4F5F6F7F8F9', 1)[1]] + out[n + 1:]; break
    while out and not out[-1].strip(): out.pop()
    return out

def split_comment(s):
    """(code, comment) honouring double quotes"""
    q = False
    for i, c in enumerate(s):
        if c == '"': q = not q
        elif c == ';' and not q: return s[:i], s[i:]
    return s, ''

def split_args(s):
    """split on top-level commas (not inside parens or quotes)"""
    out, d, q, cur = [], 0, False, ''
    for c in s:
        if c == '"': q = not q
        if not q:
            if c == '(': d += 1
            elif c == ')': d -= 1
            elif c == ',' and d == 0: out.append(cur); cur = ''; continue
        cur += c
    out.append(cur)
    return [x.strip() for x in out]

# ---------------------------------------------------------------------------- expressions
class Ctx:
    def __init__(self, where): self.where = where

TOK = re.compile(r'''\s*(?:
    (?P<str>"[^"]*"?)
  | (?P<hex>[$][0-9A-Fa-f]+)
  | (?P<bin>%[01]+)
  | (?P<dec>[0-9]+)
  | (?P<param>@[1-9])
  | (?P<local>![A-Za-z_0-9][A-Za-z_0-9]*)
  | (?P<id>[A-Za-z_][A-Za-z_0-9]*)
  | (?P<ampx>&[0-9A-Fa-f]+)
  | (?P<op><>|<=|>=|[-+*/&!~=<>()^#|])
)''', re.X)

def lex(s, ctx):
    pos, toks, prev_operand = 0, [], False
    while pos < len(s):
        if not s[pos:].strip(): break
        m = TOK.match(s, pos)
        if not m:
            WARN.add(ctx.where, f'cannot lex expression at {s[pos:pos+12]!r}'); toks.append(('raw', s[pos:])); break
        pos = m.end(); k = m.lastgroup; v = m.group(k)
        if k == 'ampx':
            if prev_operand: toks.append(('op', '&')); pos -= len(v) - 1; prev_operand = False; continue
            toks.append(('num', '$' + v[1:])); prev_operand = True; continue
        if k == 'op':
            if v == '!' :
                toks.append(('op', '|')); prev_operand = False; continue            # binary OR (a '!NAME' local is lexed as 'local')
            toks.append(('op', v)); prev_operand = v == ')'; continue
        if k == 'local' and prev_operand:                                          # 'A !B' : OR followed by an identifier
            toks.append(('op', '|')); toks.append(('id', v[1:])); prev_operand = True; continue
        toks.append((k, v)); prev_operand = k in ('str', 'hex', 'bin', 'dec', 'param', 'local', 'id')
    return toks

def sym(name):
    if len(name) == 1: return RESERVED_SYMS.get(name.upper(), name)
    if name.upper() in MNEMONICS: return name + '_'                           # PDS allows a label called SEC, ca65 does not
    return name

def tr_expr(s, ctx, allow_str=False, cond=False):
    """PDS expression -> ca65 expression"""
    toks = lex(s, ctx); out = []; i = 0
    def primary(i):
        """translate one primary starting at toks[i]; returns (text, next index)"""
        k, v = toks[i]
        if k == 'op' and v in ('<', '>'):
            inner, j = seq(i + 1)                                                    # unary < > take the WHOLE rest of the expression:  >WACKER-1 = low byte of (WACKER-1)
            return ('(>(' if v == '<' else '(<(') + inner + '))', j                  # PDS '<' = high byte, '>' = low byte
        if k == 'op' and v in ('-', '+', '~'):
            inner, j = primary(i + 1); return ('(' + {'~': '.bitnot', '-': '-', '+': '+'}[v] + inner + ')' if v != '~' else '(~' + inner + ')'), j
        if k == 'op' and v == '(':
            txt, j = seq(i + 1); return '(' + txt + ')', j + 1
        if k == 'op' and v == '*': return '*', i + 1
        if k == 'str':
            body = v.strip('"')
            if len(body) == 1 and not allow_str: return "'" + body + "'", i + 1
            return v if v.endswith('"') else v + '"', i + 1
        if k == 'num': return v, i + 1
        if k in ('hex', 'dec', 'bin'): return v, i + 1
        if k == 'param': return '_p' + v[1], i + 1
        if k == 'local': return '@' + v[1:], i + 1
        if k == 'id': return sym(v), i + 1
        if k == 'raw': return v, i + 1
        WARN.add(ctx.where, f'unexpected token {v!r} in {s!r}'); return v, i + 1
    BINOPS = ('+', '-', '*', '/', '&', '|', '^', '=', '<>', '<=', '>=', '<', '>')
    def seq(i):
        parts = []; last_operand = False
        while i < len(toks):
            k, v = toks[i]
            if k == 'op' and v == ')': break
            if last_operand and k == 'op' and (v in BINOPS or v == '~'):
                parts.append('^' if v == '~' else v); i += 1; last_operand = False; continue   # binary operator; PDS '~' = xor [inferred: EOR #GS~-GS]
            txt, i = primary(i); parts.append(txt); last_operand = True
        return ' '.join(parts), i
    if cond:
        # IF / UNTIL: '&' and '!' combine whole comparisons ('A=1 ! A=3'); ca65 binds '|' tighter than '=', so parenthesise each side
        OPERAND = ('str', 'hex', 'bin', 'dec', 'param', 'local', 'id', 'num')
        pieces, cur, depth, last_operand = [], [], 0, False
        for k, v in toks:
            if k == 'op' and v == '(': depth += 1
            if k == 'op' and v == ')': depth -= 1
            if depth == 0 and last_operand and k == 'op' and v in ('&', '|'):
                pieces.append((cur, v)); cur = []; last_operand = False; continue
            cur.append((k, v)); last_operand = k in OPERAND or (k == 'op' and v == ')')
        pieces.append((cur, None))
        if len(pieces) > 1:
            res = []
            for cur, op in pieces:
                toks[:] = cur; t, _ = seq(0); res.append('(' + t + ')')
                if op: res.append(op)
            return ' '.join(res)
    txt, _ = seq(0)
    return txt

# ---------------------------------------------------------------------------- instruction operands
def tr_operand(mn, opr, ctx):
    o = opr.strip()
    if not o: return ''
    if o.upper() == 'A' and mn in IMPLIED_A: return 'a'
    if o.startswith('#'): return '#' + ('<(' + tr_expr(o[1:], ctx) + ')' if not STRICT else tr_expr(o[1:], ctx))
    a = split_args(o)
    if len(a) == 2 and a[1].upper() in ('X', 'Y'):
        base = a[0]
        if base.startswith('(') and base.endswith(')') and a[1].upper() == 'X':                       # (zp,X) is written (zp,X)
            return tr_expr(base, ctx)
        return tr_expr(base, ctx) + ',' + a[1].lower()
    # (zp),Y   : the comma is outside the parens, so split_args gave 2 parts: handled above only for X/Y suffix on a non-paren base
    if len(a) == 2 and a[0].startswith('(') and a[0].endswith(')') and a[1].upper() == 'Y':
        return tr_expr(a[0], ctx) + ',y'
    m = re.match(r'^\((.*),\s*[Xx]\)$', o)
    if m: return '(' + tr_expr(m.group(1), ctx) + ',x)'
    if o.startswith('(') and o.endswith(')') and mn == 'JMP': return tr_expr(o, ctx)
    if o.startswith('(') and o.endswith(')') and mn != 'JMP': return '0+' + tr_expr(o, ctx)          # a parenthesised value, not an indirect
    return tr_expr(o, ctx)

# ---------------------------------------------------------------------------- the translator
class Translator:
    def __init__(self, incdirs, outdir):
        self.incdirs = incdirs; self.outdir = outdir; self.done = {}; self.macros = set(); self.segments = []; self.order = []; self.dn = 0
        self.scanning = set()
    # -- include/incbin path resolution (Windows separators, any case)
    def find(self, name, base):
        name = name.replace('\\', '/')
        parts = [p for p in name.split('/') if p not in ('', '.')]
        for d in [os.path.dirname(base)] + self.incdirs:
            for cand in (parts, parts[-1:]):
                p = d
                for part in [x for x in cand if x != '..'] if False else cand:
                    if part == '..': p = os.path.dirname(p) if p else p; continue
                    try: hit = next((e for e in os.listdir(p or '.') if e.lower() == part.lower()), None)
                    except OSError: hit = None
                    if hit is None: p = None; break
                    p = os.path.join(p, hit)
                if p and os.path.exists(p): return p
        return None
    def prescan_macros(self, path):
        if path in self.scanning: return
        self.scanning.add(path)
        for l in load_text(path):
            code = split_comment(l)[0]; t = code.split()
            if len(t) >= 2 and t[1].upper() == 'MACRO' and l[:1] not in ' \t': self.macros.add(t[0].upper())
            if len(t) >= 2 and t[0].upper() == 'INCLUDE':
                p = self.find(t[1], path)
                if p: self.prescan_macros(p)
    def stem(self, path): return re.sub(r'\W', '_', os.path.splitext(os.path.basename(path))[0])
    def translate(self, path):
        path = os.path.abspath(path)
        if path in self.done: return self.done[path]
        self.prescan_macros(path)
        out_name = os.path.basename(path).rsplit('.', 1)[0] + '.s'
        self.done[path] = out_name
        lines = load_text(path); out = [f'; translated by pds2ca65 from {os.path.basename(path)}', '']
        st = self.stem(path); macro_depth = None; macro_params = 0; ifs = 0; dos = []; repeat = 0; first_label_org = False
        i = 0
        while i < len(lines):
            raw = lines[i]; i += 1; where = f'{os.path.basename(path)}:{i}'; ctx = Ctx(where)
            code, comment = split_comment(raw)
            if not code.strip():
                out.append(raw.strip() if raw.strip().startswith(';') else ''); continue
            if raw.startswith('*'): out.append(';' + raw); continue
            label = ''; rest = code
            if code[0] not in ' \t':
                m = re.match(r'^(\S+)\s*(.*)$', code); label, rest = m.group(1), m.group(2)
                t2 = rest.split(None, 1); first_up = label.upper()
                known = MNEMONICS | DIRECTIVES | self.macros
                if first_up in known and not (t2 and t2[0].upper() in (known | {'=', 'EQU'})) and not (t2 and t2[0].startswith('=')):
                    label, rest = '', code                                   # column-0 op (macro call or mnemonic), not a label
            rest = rest.strip()
            rest = re.sub(r'^\.BYTE\b', 'DB', rest, flags=re.I); rest = re.sub(r'^\.WORD\b', 'DW', rest, flags=re.I)   # (MUSIC.PDS / EFFECTS.PDS spell it this way; it was silently dropped)
            m = re.match(r'^(=|[A-Za-z_][A-Za-z_0-9]*)\s*(.*)$', rest) if rest else None
            op, opr = (m.group(1), m.group(2).strip()) if m else ('', rest)
            if rest.startswith('='): op, opr = '=', rest[1:].strip()
            up = op.upper()
            lab = ''
            if label:
                lab = ('_p' + label[1]) if re.match(r'^@[1-9]$', label) else ('@' + label[1:]) if label.startswith('!') else sym(label)
            def emit(s, cm=comment):
                out.append((s + ' ' + cm).rstrip() if cm else s)
            def emit_label():
                if lab: out.append(lab + ':')
            # ---- repeat: the next line n times
            if repeat:
                n, repeat = repeat, 0
                for _ in range(n): self._line(out, lab, up, opr, label, comment, ctx, st, path)   # (handled below via recursion helper)
                continue
            if up == 'MACRO':
                body = []; j = i
                while j < len(lines) and 'ENDM' not in split_comment(lines[j])[0].upper().split():
                    body.append(lines[j]); j += 1
                nparam = max([int(x) for b in body for x in re.findall(r'@([1-9])', split_comment(b)[0])] + [0])
                out.append(f'.macro {label} ' + ', '.join(f'_p{k}' for k in range(1, nparam + 1)))
                macro_depth = j
                self.macros.add(label.upper())
                continue
            if up == 'ENDM': out.append('.endmacro'); macro_depth = None; continue
            if up == 'REPEAT':
                repeat = int(re.sub(r'[^0-9]', '', opr) or 1); emit_label(); continue
            self._line(out, lab, up, opr, label, comment, ctx, st, path, dos=dos)
        out.append('')
        open(os.path.join(self.outdir, out_name), 'w').write('\n'.join(out))
        return out_name
    # -- one statement
    def _line(self, out, lab, up, opr, label, comment, ctx, st, path, dos=None):
        where = ctx.where
        def emit(s):
            out.append((('    ' + s) + ('  ' + comment if comment else '')).rstrip())
        def emit_label():
            if lab: out.append(lab + ':')
        if up == '':
            emit_label()
            if comment and not lab: out.append(comment)
            elif comment: out[-1] += ' ' + comment
            return
        if up in MNEMONICS:
            emit_label(); emit(up.lower() + (' ' + tr_operand(up, opr, ctx) if opr.strip() else '')); return
        if up == 'EQU': out.append(f'{lab} = {tr_expr(opr, ctx)}' + (' ' + comment if comment else '')); return
        if up == '=': out.append(f'{lab} .set {tr_expr(opr, ctx)}' + (' ' + comment if comment else '')); return
        if up == 'ORG':
            emit_label()                                                    # a label on an ORG line is the address before the ORG
            a = split_args(opr); seg = f'S_{st}_{where.split(":")[1]}'
            self.segments.append(seg)
            out.append(f'.segment "{seg}"')
            run = tr_expr(a[-1], ctx); out.append(f'.org {run}')
            out.append(f'ORG_{seg} = {run}')
            if len(a) > 1: out.append(f'LOAD_{seg} = {tr_expr(a[0], ctx)}')   # ORG a,b: stored at a, runs at b
            return
        if up in ('DB', 'DW', 'DL', 'DH', 'DT', 'DEFM'):
            emit_label(); args = split_args(opr); d = '.byte' if up in ('DB', 'DL', 'DH', 'DT', 'DEFM') else '.word'
            if up == 'DL': args = ['<(' + a + ')' for a in map(lambda x: tr_expr(x, ctx), args)]    # DL = low byte of each expression
            elif up == 'DH': args = ['>(' + a + ')' for a in map(lambda x: tr_expr(x, ctx), args)]
            else:
                args = [tr_expr(a, ctx, allow_str=True) if a.strip() else '0' for a in args]
                if d == '.byte' and not STRICT: args = [x if x.startswith('"') else '<(' + x + ')' for x in args]   # PDS wraps to a byte (e.g. DB -8)
            if up in ('DT', 'DEFM'): WARN.add(where, f'{up}: text emitted as plain ASCII; PDS text encoding unverified')
            emit(d + ' ' + ', '.join(args)); return
        if up == 'DS':
            emit_label(); a = split_args(opr); emit(f'.res {tr_expr(a[0], ctx)}' + (f', {tr_expr(a[1], ctx)}' if len(a) > 1 and a[1] else ', 0')); return
        if up == 'HEX':
            emit_label(); h = re.sub(r'[^0-9A-Fa-f]', '', opr); emit('.byte ' + ', '.join('$' + h[k:k+2] for k in range(0, len(h) - len(h) % 2, 2))); return
        if up == 'INCLUDE':
            emit_label(); p = self.find(opr.strip().strip('"'), path)
            if not p: WARN.add(where, f'INCLUDE not found: {opr}'); emit(f'; INCLUDE {opr} (not found)'); return
            emit(f'.include "{self.translate(p)}"'); return
        if up == 'INCBIN':
            emit_label(); p = self.find(opr.strip().strip('"'), path)
            if not p: WARN.add(where, f'INCBIN not found: {opr}'); emit(f'.incbin "{opr.replace(chr(92), "/")}"'); return
            emit(f'.incbin "{p}"'); return
        if up == 'IF': emit_label(); out.append(f'.if {tr_expr(opr, ctx, cond=True)}'); return
        if up == 'ELSE': out.append('.else'); return
        if up == 'ENDIF': out.append('.endif'); return
        if up == 'QUERY':
            self.queries = getattr(self, 'queries', []) + [lab]
            out.append(f'; {lab} QUERY {opr}: give the value with  ca65 -D {lab}=n'); out.append(f'.ifndef {lab}'); out.append(f'.error "define {lab} (-D {lab}=n)"'); out.append('.endif'); return
        if up == 'ERROR': out.append('.error ' + (opr if opr.count('"') % 2 == 0 else opr + '"')); return      # PDS lets the closing quote go
        if up == 'DO':
            self.dn += 1; n = self.dn; emit_label(); dos.append(n)
            out.append(f'_do{n}_done .set 0'); out.append(f'.repeat {DO_MAX}'); out.append(f'.if _do{n}_done = 0'); return
        if up == 'UNTIL':
            n = dos.pop(); out.append(f'    .if {tr_expr(opr, ctx, cond=True)}'); out.append(f'    _do{n}_done .set 1'); out.append('    .endif'); out.append('.endif'); out.append('.endrepeat'); return
        if up in ('SEND', 'END', 'LIST', 'LISTOPT', 'SKIP'):
            emit_label(); out.append(f'; {up} {opr}'.rstrip() + '   (PDS monitor/listing directive, ignored)'); return
        if up == 'FREE':
            emit_label(); out.append(f'; FREE {opr}   (PDS free-space report, ignored: semantics inferred, not verified)'); return
        if up in self.macros:
            emit_label(); args = [tr_expr(a, ctx, allow_str=True) for a in split_args(opr)] if opr.strip() else []
            emit(up + (' ' + ', '.join(args) if args else '')); return
        WARN.add(where, f'unknown operation {up!r}: {opr!r}')
        emit_label(); out.append(f'; ?? {up} {opr}')

def make_unit(tr, name, files, outdir):
    names = [tr.translate(f) for f in files]
    if name + '.s' in names: sys.exit(f'unit name {name!r} collides with a translated file {name}.s; pick another --unit name')
    with open(os.path.join(outdir, name + '.s'), 'w') as f:
        f.write(f'; unit {name}: ' + ' '.join(names) + '\n.autoimport -\n')
        for n in names: f.write(f'.include "{n}"\n')
    segs = tr.segments
    with open(os.path.join(outdir, name + '.cfg'), 'w') as f:
        f.write('MEMORY {\n' + ''.join(f'    M{k}: start = $0000, size = $10000, type = rw, file = "{s}.bin";\n' for k, s in enumerate(segs)) + '}\nSEGMENTS {\n'
                + ''.join(f'    {s}: load = M{k}, type = rw, optional = yes;\n' for k, s in enumerate(segs)) + '}\n')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+'); ap.add_argument('-I', action='append', default=[]); ap.add_argument('-o', default='.')
    ap.add_argument('--unit'); ap.add_argument('--strict', action='store_true', help='do not wrap #imm / DB values to a byte (ca65 then reports out-of-range values)'); a = ap.parse_args()
    global STRICT; STRICT = a.strict
    os.makedirs(a.o, exist_ok=True); tr = Translator(a.I, a.o)
    for f in a.files: tr.prescan_macros(os.path.abspath(f))          # macro names are global across the files given
    if a.unit: make_unit(tr, a.unit, a.files, a.o)
    else:
        for f in a.files: tr.translate(f)
    for w in WARN: print('warning:', w, file=sys.stderr)
    print(f'translated {len(tr.done)} file(s) into {a.o}; {len(WARN)} warning(s)')
if __name__ == '__main__': main()
