# SPDX-License-Identifier: GPL-3.0-only
"""The BBC build of a game's logic must behave exactly like the full C64 program: same inputs, same game state every frame (the idea of both ports' equiv_test.py).

    import equiv
    bad = equiv.run(game_a, game_b, frames, script, snap, show=5)      # script(f) -> joystick input for both; snap(game) -> a comparable state

Each game has .joy (set to script(f)) and .frame() (one 50 Hz frame, or one pass of the main loop).  Prints the first `show` differing frames; -> how many differed."""
def run(a, b, frames, script, snap, show=5, key=None):
    bad = 0
    for f in range(frames):
        for g in (a, b): g.joy = script(f); g.frame()
        sa, sb = snap(a), snap(b)
        if sa != sb:
            bad += 1
            if bad <= show: print(f'frame {f}: differs:', {k: (sa[k], sb[k]) for k in sa if sa[k] != sb[k]})
    print(f'{frames} frames, {bad} frames with a difference' + ('  <- EQUIVALENT' if not bad else ''))
    return bad
