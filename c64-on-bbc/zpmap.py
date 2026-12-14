# SPDX-License-Identifier: GPL-3.0-only
"""Fitting a C64 program's variables into the BBC's much smaller zero page, for ports whose renderer needs zero page too (from the Altered Beast port).

The original allocates ~250 bytes of zero page with a ZP macro from address 1 (PDS source, in the definitions file).  The BBC has far less: ZpRemap.remap moves
a group (alias names + the sized variable) to a fixed zero-page address if one of its names is in `extra` (stored with STX/STY zp,index or used as an 8-bit
value: found by trial assembly, see discover) or is a pointer used as (name),Y / (name,X) and the group is at least 2 bytes; everything else is allocated from
`var_base` by the original macro.  Variables that are not in zero page make some instructions a byte longer: LONGBRANCH has the long-branch macros, `relax`
holds the branches (file, line) that no longer reach, and check_skips checks the original's `NOW` trick (the opcode of BIT abs, which skips the next
instruction, which must still be 2 bytes).

A level change keeps the variables in place, so every level must put each variable at the same address: `layout` (a JSON file with the union of `extra` and `ptr`
over all levels) is read at start and written by save_layout.

    zp = ZpRemap(layout='build/layout.json', extra={'X', 'LIVES'})
    x0 = zp.remap(x0_lines, other_source_line_lists)
    while ...: build; if not zp.discover(out, ca65): break      # until no more variables have to go back to zero page
    zp.check_skips(out, ca65)"""
import json, os, re, subprocess

LONGBRANCH = '''; long branches: the original's short branches that stop reaching when zero-page variables become absolute (instructions grow by a byte)
.macro lbcc t
    bcs :+
    jmp t
:
.endmacro
.macro lbcs t
    bcc :+
    jmp t
:
.endmacro
.macro lbeq t
    bne :+
    jmp t
:
.endmacro
.macro lbne t
    beq :+
    jmp t
:
.endmacro
.macro lbmi t
    bpl :+
    jmp t
:
.endmacro
.macro lbpl t
    bmi :+
    jmp t
:
.endmacro
.macro lbvc t
    bvs :+
    jmp t
:
.endmacro
.macro lbvs t
    bvc :+
    jmp t
:
.endmacro
'''


class ZpRemap:
    def __init__(self, layout=None, extra=(), zp_base=0x20, zp_limit=0x60, var_base=0x0400):
        self.zp_base, self.zp_limit, self.var_base = zp_base, zp_limit, var_base
        self.layout = {'extra': set(), 'ptr': set()}
        if layout and os.path.exists(layout):
            j = json.load(open(layout)); self.layout = {'extra': set(j['extra']), 'ptr': set(j['ptr'])}
        self.extra = set(extra); self.relax = set(); self.ptrs = set(); self.moved = []

    def remap(self, x0, others, extra=None):
        """x0: the definitions' lines; others: the other source files' line lists (to find the pointers); -> x0's lines with the variables placed"""
        extra = self.extra if extra is None else extra
        code = '\n'.join('\n'.join(L) for L in others)
        ptr = set(x.upper() for m in re.finditer(r'\((\w+)(?:\+\d+)?\)\s*,\s*Y|\((\w+)(?:\+\d+)?\s*,\s*X\)', code, re.I) for x in m.groups() if x)
        self.ptrs = ptr; ptr = ptr | self.layout['ptr']          # (the layout: the union over all levels, so every level has the same variable addresses)
        extra = set(x.upper() for x in extra) | self.layout['extra']
        out = []; zp = self.zp_base; moved = []; pend = []
        def take(n):
            nonlocal zp
            a = zp; zp += n; assert zp <= self.zp_limit, 'zero page region full'; return a
        for l in x0:
            m = re.match(r'^\s+ZP\s+(\w+)\s*,\s*(\d+)', l)
            if m and int(m.group(2)) == 0: pend.append((l, m.group(1))); continue
            if m:
                size = int(m.group(2)); group = [n for _, n in pend] + [m.group(1)]
                if any(n.upper() in extra for n in group) or (size >= 2 and any(n.upper() in ptr for n in group)):
                    a = take(size)
                    for n in group: out.append(f'{n}\tEQU\t&{a:02X}\t; zero page')
                    moved.append((tuple(group), a))
                else:
                    pn = [n for n in group if n.upper() in ptr]
                    if pn:                                              # pointer overlaying a variable that is too small: private pair
                        a = take(2)
                        for n in pn: out.append(f'{n}\tEQU\t&{a:02X}\t; zero page pointer (private pair)')
                        moved.append((tuple(pn), a))
                    out.extend(f'{ln}' for ln, n in pend if n not in pn); out.append(l)
                pend = []; continue
            out.extend(x for x, _ in pend); pend = []
            if re.match(r'^VARS\s*=\s*1\s*$', l.split(';')[0].rstrip()): out.append(f'VARS\t=\t&{self.var_base:04X}')
            else: out.append(l)
        self.moved = moved
        return out

    def discover(self, out, ca65):
        """assemble out/bbclogic.s and look at 'Range error' / 'Illegal addressing mode' lines: names of moved variables on them go back to zero page (extra), and
        branches that no longer reach are relaxed.  -> True if anything new was found (build again)"""
        ca = subprocess.run([ca65, '-i', 'bbclogic.s', '-o', os.devnull], cwd=out, capture_output=True, text=True)
        before = (len(self.extra), len(self.relax))
        x0 = open(f'{out}/X0DEFS.PDS', encoding='latin1').read(); names = set(re.findall(r'^\s+ZP\s+(\w+)', x0, re.M)); new = set()
        for l in ca.stdout.split('\n') + ca.stderr.split('\n'):
            mb = re.match(r'^(\S+)\((\d+)\): Error: Range error \(-?\d+ not in \[-128\.\.127\]\)', l)
            if mb: self.relax.add((mb.group(1), int(mb.group(2)))); new.add('__relax')
            m = re.match(r'^(\S+)\((\d+)\): Error: (Range error|Illegal addressing)', l)
            if not m or mb: continue
            try: line = open(f'{out}/{m.group(1)}').read().split('\n')[int(m.group(2)) - 1]
            except OSError: continue
            new |= {i for i in re.findall(r'[A-Za-z_]\w*', line.split(';')[0]) if i in names}
        self.extra |= (new - {'__relax'}); return (len(self.extra), len(self.relax)) != before

    def apply_relax(self, out):
        """the branches in `relax` become long branches (lbcc ...) in the generated files"""
        for (fn, ln) in sorted(self.relax):
            path = f'{out}/{fn}'; lines = open(path).read().split('\n')
            lines[ln - 1] = re.sub(r'^(\s*)(b(?:cc|cs|eq|ne|mi|pl|vc|vs))\b', r'\1l\2', lines[ln - 1]); open(path, 'w').write('\n'.join(lines))

    def check_skips(self, out, ca65):
        """the original's NOW is the opcode of BIT abs: it skips the next instruction, which therefore must be 2 bytes.  A variable moved out of zero page makes that
        instruction 3 bytes and the skip lands inside it (add the variable to `extra`)"""
        lst = f'{out}/bbclogic.lst'
        subprocess.run([ca65, '-i', 'bbclogic.s', '-o', os.devnull, '-l', lst, '--list-bytes', '16'], cwd=out, check=True)
        rows = [re.match(r'^[0-9A-F]{6}r?\s+\d\s\s((?:[0-9A-Frx]{2} )*) *(.*)$', l) for l in open(lst, encoding='latin1').read().split('\n')]
        rows = [(len(m.group(1).split()), m.group(2).strip()) for m in rows if m]
        used = 0; bad = []
        for i, (n, text) in enumerate(rows):
            if not (re.match(r'NOW\b', text) and n): continue
            used += 1
            size, what = next((k, t) for k, t in rows[i + 1:] if k)
            if size != 2: bad.append(what)
        assert used and not bad, f'NOW would skip into the middle of: {bad}'

    @staticmethod
    def save_layout(path, extra, ptr):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump({'extra': sorted(extra), 'ptr': sorted(ptr)}, open(path, 'w'))
