# SPDX-License-Identifier: GPL-3.0-only
"""Start a game at any level (or wave), for tests and for hand-checking a late level without playing up to it.  One hook for every harness:

    ls = LevelSelect(level_var='level', calls=('InitLevel', 'DrawScreen'), sets={'lives': 3}, entry='MainLoop', env='LEVEL')
    ls.apply(machine, ls.level(default=1))        # machine: logicsim.Game, simc64.C64 or anything with set / call (and .cpu.pc for `entry`)

`level()` reads the level from the environment variable `env` (so `LEVEL=7 python3 tools/test_game.py` works the same in every port), else `default`.
`defines(level)` gives the ca65 arguments for a build that starts at a level (`-D START_LEVEL=7`): a port's start-up code reads START_LEVEL when it is defined.
A late-level bug (a HUD, a palette table, a counter that wraps) can only be seen from there: use this before reading code for one."""
import os


class LevelSelect:
    def __init__(self, level_var='level', calls=(), sets=None, entry=None, env='LEVEL', define='START_LEVEL', before=None, after=None):
        self.level_var, self.calls, self.sets, self.entry, self.env, self.define, self.before, self.after = level_var, tuple(calls), dict(sets or {}), entry, env, define, before, after
    def level(self, default=1):
        v = os.environ.get(self.env); return int(v) if v not in (None, '') else default
    def defines(self, level): return ['-D', f'{self.define}={level}']
    def apply(self, machine, level):
        machine.set(self.level_var, level)
        for k, v in self.sets.items(): machine.set(k, v)
        if self.before: self.before(machine)
        for fn in self.calls: machine.call(fn)
        if self.after: self.after(machine)
        if self.entry: machine.cpu.pc = machine.sym[self.entry] if hasattr(machine, 'sym') and self.entry in machine.sym else machine.S[self.entry]
