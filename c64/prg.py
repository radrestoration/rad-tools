# SPDX-License-Identifier: GPL-3.0-only
"""PRG files: the 2-byte load address and the data; the BASIC stub that makes a machine-code program start with RUN."""


def prg(addr, data): return bytes([addr & 255, addr >> 8]) + bytes(data)


def read_prg(b):
    """(load address, data)"""
    return b[0] | b[1] << 8, bytes(b[2:])


def basic_stub(sys_addr, line=10, base=0x0801):
    """the tokenised BASIC line `<line> SYS<sys_addr>` as it sits at `base` (without the load address): 12 bytes for a 4-digit address"""
    digits = str(sys_addr).encode()
    body = bytes([0x9E]) + digits + b'\0'                               # SYS token, the number, end of line
    nxt = base + 4 + len(body)
    return nxt.to_bytes(2, 'little') + line.to_bytes(2, 'little') + body + b'\0\0'


def with_basic_stub(code, base=0x0801, line=10):
    """a PRG that loads at $0801 and runs `code` (machine code, placed right after the stub) with RUN"""
    stub = basic_stub(0, line, base); start = base + len(stub) - 1          # (length does not depend on the digits' value: fix it up with the real start)
    for _ in range(2):
        stub = basic_stub(start, line, base); start = base + len(stub)
    return prg(base, stub + bytes(code)), start


def join(*parts):
    """one PRG from several (addr, data) blocks laid out with gaps filled with zeros, starting at the lowest address"""
    lo = min(a for a, _ in parts); hi = max(a + len(d) for a, d in parts); out = bytearray(hi - lo)
    for a, d in parts: out[a - lo:a - lo + len(d)] = d
    return prg(lo, out)
