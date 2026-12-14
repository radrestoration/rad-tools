# SPDX-License-Identifier: GPL-3.0-only
"""Running a game level by level, headless (the reusable parts of the Altered Beast port's chain_test.py): the game asks the OS to run the next stage's or level's loader
(`*RUN name`), the test serves it from the disc image, the loader's own code runs on the model, and the game must carry on: its score, lives and so on kept, no
run-away.  Pieces:

    os_run(cpu, m, load, ex, data)      what the OS does for *RUN: put the program at its load address and send the trap's return to its exec address
    Disc(fs).serve(m, cmd)              a disc image's files (dfs.read_image) answering '*LOAD name addr' and 'RUN name'; `on_run(name, load, ex, data)` decides what *RUN does
                                        (default: os_run); name :0. / :2. selects the side
    Carry(read, names)                  the variables a level change must keep: save() before it, check() after -> [messages]
    Watchdog(budgets)                   `tick(stage)` per picture; raises Over when a stage runs past its budget (no end to the level: a run-away)
    forget_traps(cpu, keep)             drop the traps of the level that is over (its symbols are gone), keeping the OS ones

A port's test composes them with its own per-frame checks and its own list of levels (symbol tables, entry points); start at any level by building that level's disc
files and entering at its loader (see logicsim.Game.start_level for the logic-only way)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
OS_TRAPS = (0xFFF7, 0xFFF4, 0xFFF1, 0xFFEE, 0xFFE3)               # OSCLI, OSBYTE, OSWORD, OSWRCH, OSASCI


def os_run(cpu, m, load, ex, data):
    m[load:load + len(data)] = data
    cpu.push(((ex - 1) >> 8) & 255); cpu.push((ex - 1) & 255)         # the OS runs the program: the trap's return goes there


class Disc:
    def __init__(self, files, on_run=None, cur=0, rad=None):
        """files: {(side, name): (load, exec, data)} (dfs.read_image); `rad`: the rad-tools folder (to find dfs.lookup), default: beside this one"""
        rad = rad or os.path.normpath(os.path.join(HERE, '..', '..'))
        sys.path.insert(0, os.path.join(rad, 'bbc')); import dfs
        self.files, self.lookup, self.cur, self.on_run, self.log = files, dfs.lookup, cur, on_run, []
    def command(self, m, cpu):
        """the text of the OSCLI string at X/Y"""
        a = cpu.x | (cpu.y << 8); s = ''
        while m[a] != 13: s += chr(m[a]); a += 1
        return s
    def serve(self, m, cpu):
        """answer an OSCLI call; -> (command text, words) so a test can see what was asked.  Unknown commands raise"""
        s = self.command(m, cpu); w = s.split(); self.log.append(s)
        if w[0].upper() == '*LOAD':
            data = self.lookup(self.files, w[1], self.cur)[2]; addr = int(w[2], 16); m[addr:addr + len(data)] = data
        elif w[0].upper() == 'RUN':
            load, ex, data = self.lookup(self.files, w[1], self.cur)
            (self.on_run or (lambda name, l, e, d: os_run(cpu, m, l, e, d)))(w[1], load, ex, data)
        else: raise AssertionError(f'the stand-in OS does not know {s!r}')
        return s, w


class Carry:
    def __init__(self, read, names):
        """read(name, i) -> the byte of a variable (i = 0, 1: both players' bytes); names: what a level change keeps"""
        self.read, self.names, self.saved = read, tuple(names), None
    def save(self): self.saved = [(k, self.read(k, 0), self.read(k, 1)) for k in self.names]; return self.saved
    def check(self):
        return [f'{k} was {a},{b} before the level change, {self.read(k, 0)},{self.read(k, 1)} after' for k, a, b in self.saved if (self.read(k, 0), self.read(k, 1)) != (a, b)]


class Over(Exception): pass


class Watchdog:
    def __init__(self, budgets): self.budgets = dict(budgets); self.count = {k: 0 for k in budgets}
    def reset(self, stage=None):
        for k in ([stage] if stage else self.count): self.count[k] = 0
    def tick(self, stage):
        self.count[stage] += 1
        if self.count[stage] > self.budgets[stage]: raise Over(f'stage {stage}: no end after {self.count[stage]} pictures')


def forget_traps(cpu, keep=OS_TRAPS):
    for addr in [a for a in list(cpu.traps) if a not in keep]: del cpu.traps[addr]
