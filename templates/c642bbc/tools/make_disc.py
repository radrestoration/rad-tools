#!/usr/bin/env python3
"""make_disc.py GAME.bin OUT.ssd: the Master disc, from a description of files and loader steps (rad-tools bbc/disc.py builds it).
`import disc` is the port's stand-in for rad-tools/bbc/disc.py (made by rad-tools/templates/new-port.py).

A bigger game adds files (side=2 for a double-sided disc: disc.Disc('NAME', sides=2)), sideways RAM banks ('srload'), LZ4 ('unpack') and the shadow-screen copy
('shadow') as loader steps; every step and option is listed at the top of rad-tools/bbc/disc.py, with a worked example in rad-tools/tests/test_disc.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import disc

LOAD = 0x1900


def main():
    game, out = sys.argv[1], sys.argv[2]
    d = disc.Disc('@TITLE@', boot_option=2, sides=1)
    d.add('GAME', open(game, 'rb').read(), load=LOAD)
    d.loader('!BOOT', [('load', 'GAME', LOAD)], org=0x0900, start=LOAD, mode=135, hello='@TITLE@ - loading...', limit=0x0B00)
    open(out, 'wb').write(d.build())
    print(f'wrote {out}: {d.summary()}')


main()
