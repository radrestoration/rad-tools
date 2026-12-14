#!/usr/bin/env python3
"""make_d64.py GAME.PRG OUT.D64 [TITLE]: the disk image, with rad-tools' c64/d64.py (add the loading-screen programs before the game the same way).
`import d64` is the port's stand-in for rad-tools/c64/d64.py (made by rad-tools/templates/new-port.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import d64


def main():
    prg, out = sys.argv[1], sys.argv[2]
    title = (sys.argv[3] if len(sys.argv) > 3 else 'GAME').upper()
    d = d64.D64(title[:16], 'RD')
    d.add_prg('GAME', open(prg, 'rb').read())
    open(out, 'wb').write(d.image())
    print(f'wrote {out}')


main()
