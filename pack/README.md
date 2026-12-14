# pack - the compressors, one copy of each

Each format has a 6502 unpacker in a port's loader, so the formats stay different; the packers live here once and the ports' tools import them
(a stand-in made by `make_shim.py`, or `radtools.use('pack')`).

| Module | Format | Unpacker (6502) | Used by |
|---|---|---|---|
| [`../bbc/lz4pack.py`](../bbc/lz4pack.py) | LZ4 block, 2-byte length first | [`bbc/loader.s`](../bbc/loader.s) | Alien 3, Altered Beast |
| [`lzsa2.py`](lzsa2.py) | LZSA2 raw block + 2-byte length after it (runs Emmanuel Marty's `lzsa`: LZSA in tools.cfg or the environment) | Glider `source/core/lzsa2.s` | Glider (BBC and C64 discs) |
| [`lzrep.py`](lzrep.py) | LZ with a repeat offset and Elias gamma numbers | 1541 diagnostic `src/rom/unpack.inc` | 1541 diagnostic (16 KB ROM) |
| [`lzgamma.py`](lzgamma.py) | LZ, bit flags, gamma lengths, 2-byte length first | Bard's Tale `source/unpack.s` | Bard's Tale (boot files) |
| [`lzrun.py`](lzrun.py) | literal runs and 3-byte copies, $FF end | CrazeeRider C64 attract | CrazeeRider (attract pictures) |
| [`lzopt.py`](lzopt.py) | optimal parse, 2-byte and 3-byte copies | Codename Droid `hal/c64/intro` | Codename Droid (loading screens) |

Each has `python3 pack/NAME.py IN OUT` and a decoder for checking.  Tests: `tests/test_pack.py`.
