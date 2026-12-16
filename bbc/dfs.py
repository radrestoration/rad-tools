#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""BBC DFS disc images: .ssd and double-sided .dsd writers, the placement of files on the two sides, and a reader.

Format reverse-derived from b-em's utils/makedfs.py (a
real, working DFS implementation, ported here from its Python 2
read/write logic to a small Python 3 write-only subset - just enough
for this project's own flat-binary programs + data files, not general
disk authoring):
  - 200KB disk (800 sectors x 256 bytes), single-sided single-density.
  - Sector 0: disk title (bytes 0-7) + up to 31 filenames (7 chars +
    directory-prefix byte), 8 bytes/entry starting at offset 8.
  - Sector 1: title bytes 8-11, disk cycle, catalog byte count
    (entries*8), sector count, then per-file load/exec/length/start-
    sector (8 bytes/entry, same ordering as sector 0's entries).
  - File data follows sequentially from sector 2.
Standard 10-sectors-per-track layout (sector_size=256, 10 sectors/track).

From a Makefile (a single-sided .ssd, files in the order given):
    python3 dfs.py OUT.ssd [--title T] [--boot N] NAME=PATH@LOAD[@EXEC] ...     (LOAD, EXEC in hex; EXEC defaults to LOAD)
"""
import sys


def build_ssd(files, title="", boot_option=0):
    """files: list of (name, load_addr, exec_addr, data) tuples. name
    is up to 7 chars, no directory prefix needed (defaults to '$').

    boot_option: DFS *OPT 4,n value baked into the catalogue - 0=None,
    1=LOAD, 2=RUN, 3=EXEC. Options 1-3 all act on a file named exactly
    "!BOOT" (not "the first file" - a real, easy-to-get-wrong DFS
    convention), which SHIFT+BREAK (or an emulator's command-line
    autoboot, e.g. `beebem disk.ssd` - see beebem-0.0.13/src/
    beebwin.cpp's HandleCommandLineFile, which does exactly a
    shift+break after mounting) then runs/loads/feeds automatically -
    if you want hands-off autoboot, name your entry point file "!BOOT"
    and pass boot_option=2 here."""
    if len(files) > 31:
        raise ValueError("too many files for one DFS catalogue (max 31)")
    if boot_option not in (0, 1, 2, 3):
        raise ValueError("boot_option must be 0-3")

    SECTOR = 256
    disk = bytearray(800 * SECTOR)

    title_bytes = title.encode("ascii")[:12].ljust(12, b"\x00")
    disk[0:8] = title_bytes[0:8]
    disk[0x100:0x104] = title_bytes[8:12]

    disk[0x104] = 1               # disk cycle (arbitrary, non-zero)
    disk[0x105] = len(files) * 8  # catalogue byte count
    total_sectors = 800
    disk[0x106] = ((total_sectors >> 8) & 0x03) | (boot_option << 4)
    disk[0x107] = total_sectors & 0xff

    next_sector = 2   # sector 0/1 are the catalogue itself
    p = 8
    for name, load_addr, exec_addr, data in files:
        name_padded = name.encode("ascii").ljust(7, b" ")[:7]
        disk[p:p+7] = name_padded
        disk[p+7] = ord("$")   # directory prefix, no locked bit

        length = len(data)
        # Low 16 bits only here - the full value can exceed 65535 (a
        # real file this project built, bbc_images.blob, is 77357
        # bytes), with the overflow carried in the "extra" byte's
        # bits 4-5 below, not here.
        disk[0x100+p:0x100+p+2]   = (load_addr & 0xFFFF).to_bytes(2, "little")
        disk[0x100+p+2:0x100+p+4] = (exec_addr & 0xFFFF).to_bytes(2, "little")
        disk[0x100+p+4:0x100+p+6] = (length & 0xFFFF).to_bytes(2, "little")

        # Bit positions verified against makedfs.py's READ side (a real,
        # working implementation), not re-derived from scratch: for a
        # field whose low bit lands at extra's bit B, the read side
        # does `(extra & mask) << (16-B)` to put it back at bit 16 of
        # the real value - so the write side must do the inverse,
        # `(value >> (16-B)) & mask`. A mismatched shift here (found
        # 2026-xx: length used >>10 and exec used >>12, swapped - only
        # length actually mattered since our addresses never have bits
        # above 15 set) silently writes a CORRUPTED length into the
        # catalogue for any file above a few KB, e.g. 20480 came out
        # inflated to ~86016 - OSFILE's load trusts that catalogue
        # length (we never supply one ourselves), so it would keep
        # copying well past the real file's end, wrapping the 16-bit
        # address space and overwriting our own code/zero page/screen
        # memory a second time with whatever followed on disk.
        extra = ((next_sector >> 8) & 0x03)        # bit0-1: sector bits 8-9
        extra |= ((load_addr >> 14) & 0x0c)        # bit2-3: load bits 16-17
        extra |= ((length >> 12) & 0x30)           # bit4-5: length bits 16-17
        extra |= ((exec_addr >> 10) & 0xc0)        # bit6-7: exec bits 16-17
        disk[0x100+p+6] = extra
        disk[0x100+p+7] = next_sector & 0xff

        start = next_sector * SECTOR
        disk[start:start+length] = data

        sectors_used = (length + SECTOR - 1) // SECTOR
        next_sector += sectors_used
        p += 8

    if next_sector > 800:
        raise ValueError(f"disk overflow: needs {next_sector} sectors, have 800")

    _dfs_order(disk, len(files))
    return bytes(disk)


def _dfs_order(disk, n):
    """Acorn DFS keeps the catalogue in DESCENDING start-sector order and finds free space for a new file by that
    order; written ascending (as the loop above lays the files out), a file saved at run time lands on sector 2,
    over !BOOT and what follows (found on a real Master, Glider port, 2026-11-29).  Re-sort the entries in place:
    names in sector 0, addresses in sector 1, 8 bytes each from offset 8."""
    ents = [(bytes(disk[8 + i * 8:16 + i * 8]), bytes(disk[0x108 + i * 8:0x110 + i * 8])) for i in range(n)]
    ents.sort(key=lambda e: e[1][7] | (e[1][6] & 3) << 8, reverse=True)
    for i, (name, info) in enumerate(ents):
        disk[8 + i * 8:16 + i * 8] = name
        disk[0x108 + i * 8:0x110 + i * 8] = info


def build_dsd(side0, side2, title="", title2=None, boot_option=0):
    """A double-sided 80-track image (.dsd): the two sides' tracks interleaved (track 0 of side 0, track 0 of side 2, track 1 of
    side 0, ...; b-em SDF_SIDES_INTERLEAVED).  side0 / side2: lists of (name, load, exec, data) as build_ssd takes; side 2 is
    drive 2 of a double-sided drive, named :2.NAME.  boot_option is for side 0 (side 2's is 0)."""
    a = build_ssd(side0, title=title, boot_option=boot_option)
    b = build_ssd(side2, title=title if title2 is None else title2, boot_option=0)
    T = 10 * 256
    return b"".join(a[t * T:(t + 1) * T] + b[t * T:(t + 1) * T] for t in range(80))


def sectors(data):
    return -(-len(data) // 256)


def place(fixed, files, first=None, side_sectors=800, side_files=31, fixed2=()):
    """Which files go on which side of a .dsd (DFS: 31 files and 800 sectors a side, two sectors of them the catalogue).
    `fixed`: [(name, data)] that must be on side 0 (the boot side), then `files` [(name, data)] in order as far as they fit,
    the rest on side 2.  `first` names the file of `files` that goes first (it has to be on side 0).
    -> {0: [(name, data)], 2: [(name, data)]} (fixed included); raises if the files do not fit on the two sides."""
    files = sorted(files, key=lambda f: f[0] != first)           # (stable: only `first` moves, to the front)
    sides = {0: list(fixed), 2: list(fixed2)}
    for side in (0, 2):
        if sum(sectors(f[1]) for f in sides[side]) + 2 > side_sectors or len(sides[side]) > side_files:
            raise ValueError(f"the files fixed to side {side} do not fit on it")
    used = lambda side: sum(sectors(f[1]) for f in sides[side]) + 2
    fits = lambda side, d: used(side) + sectors(d) <= side_sectors and len(sides[side]) < side_files
    for name, d in files:
        side = 0 if fits(0, d) else 2
        if side == 2 and not fits(2, d):
            raise ValueError("the files do not fit on two sides")
        sides[side].append((name, d))
    if first is not None and first in dict(files) and first not in [n for n, _ in sides[0]]:
        raise ValueError(f"{first} is not on side 0")
    return sides


def dfs_path(side, name):
    """a file name as the program passes it to OSFILE: ':2.NAME' for side 2, NAME for the current drive, ended by RETURN"""
    return (":2." if side == 2 else "") + name + "\r"


def read_image(path):
    """Read an image: {(side, name): (load, exec, data)}; side 0 / 1 for a .dsd's two sides (1 is drive 2)."""
    img = open(path, "rb").read()
    T = 2560
    dsd = path.endswith(".dsd")
    out = {}
    for side in ((0, 1) if dsd else (0,)):
        def sector(k):
            t, s = divmod(k, 10)
            o = ((t * 2 + side) if dsd else t) * T + s * 256
            return img[o:o + 256]
        cat0, cat1 = sector(0), sector(1)
        for i in range(cat1[5] // 8):
            nm = cat0[8 + 8 * i:15 + 8 * i].decode("ascii").rstrip()
            inf = cat1[8 + 8 * i:16 + 8 * i]
            load = inf[0] | inf[1] << 8 | (inf[6] >> 2 & 3) << 16
            ex = inf[2] | inf[3] << 8 | (inf[6] >> 6 & 3) << 16
            ln = inf[4] | inf[5] << 8 | (inf[6] >> 4 & 3) << 16
            st = inf[7] | (inf[6] & 3) << 8
            data = b"".join(sector(st + k) for k in range((ln + 255) // 256))[:ln]
            out[(side, nm)] = (load, ex, data)
    return out


def lookup(fs, name, cur=0):
    """a DFS file spec as a game writes it: ':n.NAME' (drive 0 or 2 = side 0 or 1) or NAME on the current drive"""
    if name.startswith(":"):
        d, name = name[1:].split(".", 1)
        side = {"0": 0, "2": 1}[d]
    else:
        side = cur
    return fs[(side, name.rstrip("\r"))]


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description='write a single-sided DFS .ssd from files: NAME=PATH@LOAD[@EXEC] (hex addresses)')
    ap.add_argument('out'); ap.add_argument('files', nargs='+')
    ap.add_argument('--title', default=''); ap.add_argument('--boot', type=int, default=0, help='*OPT 4 value (2 = *RUN !BOOT)')
    a = ap.parse_args(argv)
    files = []
    for f in a.files:
        name, rest = f.split('=', 1)
        path, *addr = rest.split('@')
        load = int(addr[0], 16) if addr else 0
        files.append((name, load, int(addr[1], 16) if len(addr) > 1 else load, open(path, 'rb').read()))
    open(a.out, 'wb').write(build_ssd(files, title=a.title, boot_option=a.boot))
    used = sum((len(f[3]) + 255) // 256 for f in files) + 2
    print(f'wrote {a.out}: {len(files)} files, {used} of 800 sectors')


if __name__ == "__main__" and len(sys.argv) > 1:
    main(sys.argv[1:])
elif __name__ == "__main__":
    # Smoke test: build a tiny disk with one dummy file and verify the
    # catalogue bytes come back out the way read_catalogue (makedfs.py's
    # proven read path) expects.
    data = bytes(range(256)) * 2  # 512 bytes, 2 sectors
    img = build_ssd([("TEST", 0x1900, 0x1900, data)], title="TESTDISK")
    assert len(img) == 800*256
    assert img[0:8] == b"TESTDISK"
    assert img[8:15] == b"TEST   "
    two = build_ssd([("A", 0, 0, b"x" * 300), ("B", 0, 0, b"y")])
    assert two[8:9] == b"B" and two[0x10F] == 4 and two[16:17] == b"A" and two[0x117] == 2, "catalogue order"
    print("OK:", len(img), "bytes, catalogue looks right")
