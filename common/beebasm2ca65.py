#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""beebasm source -> ca65 source, mechanically: the syntax changes, the instructions and data do not.

One translator for the BBC-to-C64 ports (it joins Galaforce 2's bbc2ca65.py and CrazeeRider's beebasm2ca65.py).  It changes
  comments          \\ ... or ; ...            -> ; ...
  labels            .name                      -> name:
  numbers           &FF                        -> $FF
  statements        a : b                      -> one a line
  low / high byte   X MOD 256, X DIV 256       -> <X, >X       (also MOD &100; '#' stays in front)
  LO(x), HI(x)                                 -> .lobyte(x), .hibyte(x)
  INT(a/b)                                     -> the number, or (a/b) (ca65 divides whole numbers)
  MOD, DIV                                     -> .mod, /
  AND, OR, EOR      in expressions             -> .bitand, .bitor, .bitxor, bracketed so that beebasm's order holds (they bind more loosely than + and -
                                                  in beebasm, more tightly in ca65; the two old translators did not bracket them)
  EQUB / EQUW / EQUD / EQUS                    -> .byte / .word / .dword (bytes kept in range, as beebasm does); strings through MAPCHAR
  SKIP n                                       -> .res n
  FOR v, 0, n, 1 ... NEXT                      -> .repeat n + 1, v ... .endrepeat (other counts through an index)
  MACRO / ENDMACRO, and calls of the macro    -> .macro / .endmacro, and the call
  IF / ELIF / ELSE / ENDIF                     -> .if / .elseif / .else / .endif
  MAPCHAR 'a', n  /  MAPCHAR 'a', 'z', n       -> applied to the strings here (ca65 needs no .charmap)
  INCBIN "f"                                   -> .incbin "f"
  P%, name%                                    -> *, name
  ALIGN n                                      -> .align n
  ORG a                                        -> .org a with --org, else a comment (the C64 port places the code with its linker config)
  PRINT SAVE GUARD CLEAR PUTFILE PUTBASIC INCLUDE COPYBLOCK   -> a comment (the build's business, not the code's)
Anything else stops the translation with file:line, or with --lenient is kept as a '; BEEBASM2CA65 REVIEW:' line to look at.

usage: beebasm2ca65.py [--zp] [--bss] [--org] [--lenient] IN OUT [IN OUT ...]
       --zp   the file is zero-page variables (a .zeropage segment line first)
       --bss  a variable area: data lines become .res of the same size (the BBC cleared its workspace too)"""
import re
import sys

MNEM = set("""ADC AND ASL BCC BCS BEQ BIT BMI BNE BPL BRK BVC BVS CLC CLD CLI CLV CMP CPX CPY DEC DEX DEY EOR INC INX INY
JMP JSR LDA LDX LDY LSR NOP ORA PHA PHP PLA PLP ROL ROR RTI RTS SBC SEC SED SEI STA STX STY TAX TAY TSX TXA TXS TYA
BRA PHX PHY PLX PLY STZ TRB TSB""".split())
DROPPED = ('PRINT', 'SAVE', 'GUARD', 'CLEAR', 'PUTFILE', 'PUTTEXT', 'PUTBASIC', 'INCLUDE', 'COPYBLOCK')
BINOP = {'AND': '.bitand', 'OR': '.bitor', 'EOR': '.bitxor'}


class Untranslatable(ValueError):
    pass


def _scan(s):
    """(index, char, depth) of each character outside strings and character constants, with the bracket depth before it"""
    i, depth, q = 0, 0, None
    while i < len(s):
        c = s[i]
        if q:
            if c == q: q = None
            i += 1; continue
        if c == '"': q = '"'; i += 1; continue
        if c == "'" and i + 2 < len(s) and s[i + 2] == "'": i += 3; continue
        if c == ')': depth -= 1
        yield i, c, depth
        if c == '(': depth += 1
        i += 1


def split_comment(line):
    """(code, comment): a backslash or a semicolon outside a string or character constant starts a comment"""
    for i, c, _ in _scan(line):
        if c in '\\;':
            return line[:i], line[i:].lstrip('\\; ').rstrip()
    return line, ''


def split_top(s, sep):
    """s split on the character sep outside strings, character constants and brackets"""
    parts, last = [], 0
    for i, c, d in _scan(s):
        if c == sep and d == 0: parts.append(s[last:i]); last = i + 1
    return parts + [s[last:]]


def _split_words(s, words):
    """s split on the operator words (outside strings and brackets): [operand, op, operand, op, ...]"""
    out, last = [], 0
    for i, c, d in _scan(s):
        if d or not c.isalpha() or (i and (s[i - 1].isalnum() or s[i - 1] in '_%&$')): continue
        m = re.match(r'[A-Za-z]+', s[i:]); w = m.group(0)
        if w.upper() in words and (i + len(w) == len(s) or not (s[i + len(w)].isalnum() or s[i + len(w)] == '_')):
            out += [s[last:i], w.upper()]; last = i + len(w)
    return out + [s[last:]]


def _simple(e):
    """a single term: no operator at the top level"""
    return re.fullmatch(r"[\w$%.]+|'.'|\"[^\"]*\"|[<>]?[\w$]+|\.?\w+\(.*\)|\(.*\)", e) is not None and all(c not in '+-*/|&^<>' for i, c, d in _scan(e) if d == 0 and i)


def expr(e):
    """a beebasm expression -> a ca65 expression of the same value (spacing kept)"""
    lead, e, trail = e[:len(e) - len(e.lstrip())], e.strip(), e[len(e.rstrip()):]
    return lead + _expr(e) + trail if e else lead + trail


def _expr(e):
    for words in (('OR', 'EOR'), ('AND',)):                 # beebasm: OR / EOR bind loosest, then AND, then comparisons, + -, * / DIV MOD
        p = _split_words(e, words)
        if len(p) > 1:
            terms = [_expr(x.strip()) for x in p[0::2]]
            terms = [t if _simple(t) else '(' + t + ')' for t in terms]
            out = terms[0]
            for op, t in zip(p[1::2], terms[1:]): out += ' ' + BINOP[op] + ' ' + t
            return out
    num = lambda t: int(t[1:], 16) if t[0] in '&$' else int(t)
    e = re.sub(r'\bINT\(\s*(&[0-9A-Fa-f]+|\d+)\s*/\s*(&[0-9A-Fa-f]+|\d+)\s*\)', lambda m: str(num(m.group(1)) // num(m.group(2))), e)
    e = re.sub(r'\bINT\s*\(', '(', e)                    # ca65 divides whole numbers already
    # no logical operator at the top: convert the pieces, and what is inside brackets on its own
    out, last, start = [], 0, None
    for i, c, d in _scan(e):
        if c == '(' and d == 0: out.append(_plain(e[last:i + 1])); start = i + 1
        elif c == ')' and d == 0: out.append(expr(e[start:i])); last = i
    out.append(_plain(e[last:]))
    return ''.join(out)


def _plain(t):
    """the operators and numbers of an expression piece without brackets"""
    pieces = re.split(r'("[^"]*"|\'.\')', t)
    for k in range(0, len(pieces), 2):
        p = pieces[k]
        if '^' in p: raise Untranslatable("'^' (a power in beebasm)")
        p = re.sub(r'&([0-9A-Fa-f]+)', r'$\1', p)
        p = re.sub(r'\bP%', '*', p)                        # the assembly address
        p = re.sub(r'\b([A-Za-z_]\w*)%', r'\1', p)          # BASIC-style names (objstrt%) are plain names
        p = re.sub(r'(#?)([\w$]+)\s+MOD\s+(?:256|\$100)\b', r'\1<\2', p)    # the linker cannot take .mod of an address: the low byte instead
        p = re.sub(r'(#?)([\w$]+)\s+DIV\s+(?:256|\$100)\b', r'\1>\2', p)
        p = re.sub(r'\bMOD\b', '.mod', p)
        p = re.sub(r'\bDIV\b', '/', p)
        p = re.sub(r'\bLO\s*\(', '.lobyte(', p)
        p = re.sub(r'\bHI\s*\(', '.hibyte(', p)
        pieces[k] = p
    return ''.join(pieces)


def operand(a):
    """an instruction's operand: '#', the indexing and indirection stay outside the expression"""
    a = a.strip()
    if not a or a.upper() == 'A': return a
    if a.startswith('#'): return '#' + expr(a[1:])
    m = re.fullmatch(r'\((.*),\s*([Xx])\s*\)', a)
    if m: return '(' + expr(m.group(1)) + ',' + m.group(2) + ')'
    m = re.fullmatch(r'\((.*)\)\s*,\s*([Yy])', a)
    if m and len(split_top(a, ',')) == 2 and split_top(a, ',')[0].strip().endswith(')'): return '(' + expr(m.group(1)) + '),' + m.group(2)
    parts = split_top(a, ',')
    if len(parts) == 2 and parts[1].strip().upper() in ('X', 'Y'):
        x = expr(parts[0]).strip(); return ('0+' + x if x.startswith('(') else x) + ',' + parts[1].strip()
    x = expr(a)
    if x.startswith('(') and not a.startswith('('): x = '0+' + x      # (a leading bracket would read as an indirect address)
    return x


class Translator:
    def __init__(self, zp=False, bss=False, org=False):
        self.bss, self.org = bss, org
        self.map = {}                   # MAPCHAR: character code -> byte
        self.macros = set()
        self.loops = 0
        self.out = ['.zeropage'] if zp else []

    def emit(self, s, comment=''):
        self.out.append(s + (('   ; ' + comment) if comment else ''))

    def strbytes(self, s):
        return [self.map.get(ord(c), ord(c)) for c in s]

    def data(self, kw, arg):
        items = [x.strip() for x in split_top(arg, ',')]
        if self.bss:
            n = sum(len(self.strbytes(x[1:-1])) if x.startswith('"') else {'EQUB': 1, 'EQUS': 1, 'EQUW': 2, 'EQUD': 4}[kw] for x in items)
            return '.res %d' % n
        if kw in ('EQUB', 'EQUS'):
            vals = []
            for x in items:
                if x.startswith('"') and x.endswith('"'): vals += [str(v) for v in self.strbytes(x[1:-1])]
                else: e = expr(x); vals.append(e if re.fullmatch(r"[0-9$A-Fa-f]+|'.'", e) else '<(' + e + ')')
            return '.byte ' + ', '.join(vals) if vals else None
        if kw == 'EQUW':
            return '.word ' + ', '.join((e if re.fullmatch(r'[0-9$A-Fa-f]+', e) else '(' + e + ') .bitand $FFFF') for e in map(expr, items))
        return '.dword ' + ', '.join((e if re.fullmatch(r'[0-9$A-Fa-f]+', e) else '(' + e + ') .bitand $FFFFFFFF') for e in map(expr, items))

    def stmt(self, s, comment):
        s = s.strip()
        if not s: return
        m = re.match(r'^\.([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$', s)
        if m:
            self.emit(m.group(1) + ':')
            s = m.group(2).strip()
            if not s: return
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*%?)\s*=\s*(.*)$', s)
        if m:
            self.emit('%s = %s' % (m.group(1).rstrip('%'), expr(m.group(2))), comment); return
        mk = re.match(r'^([A-Za-z]+)(.*)$', s)
        if not mk: raise Untranslatable(s)
        kw, arg = mk.group(1).upper(), mk.group(2).strip()
        if kw in ('EQUB', 'EQUW', 'EQUS', 'EQUD'):
            d = self.data(kw, arg)
            if d: self.emit('  ' + d, comment)
            return
        if kw == 'SKIP': self.emit('  .res ' + expr(arg), comment); return
        if kw == 'ALIGN': self.emit('  .align ' + expr(arg), comment); return
        if kw == 'INCBIN': self.emit('  .incbin ' + arg, comment); return
        if kw == 'MAPCHAR':
            a = [x.strip() for x in split_top(arg, ',')]
            if len(a) == 2: self.map[ord(a[0].strip("'"))] = int(expr(a[1]).replace('$', '0x'), 0) & 255
            else:
                lo, hi, base = ord(a[0].strip("'")), ord(a[1].strip("'")), int(expr(a[2]).replace('$', '0x'), 0)
                for c in range(lo, hi + 1): self.map[c] = (c - lo + base) & 255
            return
        if kw == 'ORG':
            self.emit(('  .org ' + expr(arg)) if self.org else '; (dropped) ' + s, comment if self.org else ''); return
        if kw in DROPPED: self.emit('; (dropped) ' + s); return
        if kw == 'FOR':
            a = [x.strip() for x in split_top(arg, ',')]
            var, lo, hi = a[0], expr(a[1]), expr(a[2])
            step = expr(a[3]) if len(a) > 3 else '1'
            if lo == '0' and step == '1' and hi.isdigit():
                self.emit('  .repeat %d, %s' % (int(hi) + 1, var))
            else:                       # any other count: an index from 0, and the variable worked out from it
                self.loops += 1
                n = '__for%d' % self.loops
                self.emit('  .repeat ((%s) - (%s)) / (%s) + 1, %s' % (hi, lo, step, n))
                self.emit('    %s .set (%s) + %s * (%s)' % (var, lo, n, step))
            return
        if kw == 'NEXT': self.emit('  .endrepeat'); return
        if kw == 'MACRO':
            name, _, params = arg.partition(' ')
            self.macros.add(name.upper())
            self.emit('.macro %s%s' % (name, (' ' + params.strip()) if params.strip() else '')); return
        if kw == 'ENDMACRO': self.emit('.endmacro'); return
        if kw in ('IF', 'ELIF'): self.emit(('.if ' if kw == 'IF' else '.elseif ') + expr(arg), comment); return
        if kw == 'ELSE': self.emit('.else', comment); return
        if kw == 'ENDIF': self.emit('.endif', comment); return
        if kw in self.macros:
            self.emit('  ' + mk.group(1) + ' ' + ', '.join(expr(x) for x in split_top(arg, ',')), comment); return
        if kw in MNEM:
            op = operand(arg)
            self.emit('  ' + kw.lower() + (' ' + op if op else ''), comment); return
        raise Untranslatable(s)

    def line(self, raw, lenient=False):
        code, comment = split_comment(raw.rstrip('\r\n'))
        if not code.strip():
            self.emit(('; ' + comment) if comment else ''); return
        parts = [p for p in split_top(code, ':') if p.strip()]
        for k, p in enumerate(parts):
            try:
                self.stmt(p, comment if k == len(parts) - 1 else '')
            except Untranslatable as e:
                if not lenient: raise
                self.emit('; BEEBASM2CA65 REVIEW (%s): %s' % (e, p.strip()))


def translate(text, zp=False, bss=False, org=False, lenient=False, name='source'):
    t = Translator(zp, bss, org)
    for n, raw in enumerate(text.splitlines(), 1):
        try: t.line(raw, lenient)
        except Untranslatable as e: raise SystemExit('%s:%d: cannot translate: %s' % (name, n, e))
    return '\n'.join(t.out) + '\n'


def main(argv):
    flags = {a for a in argv if a.startswith('--')}
    files = [a for a in argv if not a.startswith('--')]
    unknown = flags - {'--zp', '--bss', '--org', '--lenient'}
    if unknown or not files or len(files) % 2:
        raise SystemExit(__doc__.split('usage:')[1].strip().split('\n')[0] if not unknown else 'unknown option ' + ' '.join(unknown))
    for src, dst in zip(files[0::2], files[1::2]):
        out = translate(open(src, encoding='latin-1').read(), '--zp' in flags, '--bss' in flags, '--org' in flags, '--lenient' in flags, src)
        open(dst, 'w').write(out)


if __name__ == '__main__':
    main(sys.argv[1:])
