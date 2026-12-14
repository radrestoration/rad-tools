#!/usr/bin/env python3
"""The disc (build/*.ssd): the catalogue, and the loader run headless against the files read back from the image: it must check for a Master, load GAME and start it.
usage: test_disc.py DISC.ssd     (`import disctest` is the port's stand-in for rad-tools/bbc/disctest.py)"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import disctest

LOAD = 0x1900


def main():
    img = disctest.Image(sys.argv[1])
    print('  ', disctest.check_catalogue(img, boot_option=2, sides=1, files={'!BOOT': (0x0900, 0x0900), 'GAME': (LOAD, LOAD)}))
    m = disctest.Master(img, banks=(4, 5, 6, 7))
    m.run_loader('!BOOT', until=LOAD)
    game = img.files[(0, 'GAME')][2]
    assert m.commands == ['*LOAD GAME 1900'] and bytes(m.m[LOAD:LOAD + len(game)]) == game and m.vdu[:2] == [22, 135], (m.commands, m.vdu[:2])
    print('  loader: Master check, MODE 135, GAME loaded at $1900, started')
    print('OK')


main()
