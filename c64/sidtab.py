# SPDX-License-Identifier: GPL-3.0-only
"""Build the tables and tunes for sid.s (the SID driver) from music written as notes: the PAL and NTSC frequency tables (common/soundmap.py's clocks) and the tune
bytes.  A BBC-to-C64 port's converter (SN notes and envelopes -> this) writes `Tune` objects; sid.s plays them.

    t = Tune(instruments=[Instrument(waveform=0x41, pulse=0x0800, ad=0x08, sr=0xA8)])
    t.voice(0).extend([('instr', 0), ('note', 57, 12), ('rest', 4), ('note', 60, 12), ('loop', 0)])      # note 57 = A4 (440 Hz); durations in 50 Hz ticks
    open('tune.bin', 'wb').write(t.to_bytes(base=0x4000))                                                  # header + streams + instruments, addresses for `base`
    inc = freq_table_inc()                                                                                # sid_freq_pal / sid_freq_ntsc for the driver

Stream commands: ('note', n, ticks)  ('rest', ticks)  ('instr', k)  ('loop', offset-of-command)  ('end',).  Notes are equal-tempered with n = 57 as A4 (0-95 = C0 .. B7)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', 'common'))
import soundmap as S

NOTES = 96
def note_hz(n, a4=440.0): return a4 * 2 ** ((n - 57) / 12)


def freq_table(clock):
    """SID frequency registers of notes 0-95: (low bytes, high bytes)"""
    regs = [S.sid_reg(note_hz(n), clock) for n in range(NOTES)]
    return bytes(r & 255 for r in regs), bytes(r >> 8 for r in regs)


def freq_table_inc():
    """ca65 text of the two tables (96 PAL notes, then 96 NTSC ones): sid_freq_lo, sid_freq_hi (exported)"""
    plo, phi = freq_table(S.CLOCK_PAL); nlo, nhi = freq_table(S.CLOCK_NTSC)
    row = lambda d: ''.join('    .byte ' + ', '.join(f'${b:02X}' for b in d[i:i + 16]) + '\n' for i in range(0, len(d), 16))
    return '.export sid_freq_lo, sid_freq_hi\nsid_freq_lo:\n' + row(plo + nlo) + 'sid_freq_hi:\n' + row(phi + nhi)


class Instrument:
    def __init__(self, waveform=0x41, pulse=0x0800, ad=0x08, sr=0xA8): self.waveform, self.pulse, self.ad, self.sr = waveform, pulse, ad, sr
    def to_bytes(self): return bytes([self.waveform & 0xFE, self.pulse & 255, self.pulse >> 8, self.ad, self.sr])        # (gate bit is the driver's)


class Tune:
    def __init__(self, instruments=()): self.instruments = list(instruments) or [Instrument()]; self.voices = [[], [], []]
    def voice(self, v): return self.voices[v]
    def to_bytes(self, base):
        """header: 3 x (stream address) , instrument table address (all 16 bit, for `base`); then the streams and the instruments"""
        parts = []
        for v in self.voices:
            data = bytearray(); starts = []; fix = []
            for c in v:
                starts.append(len(data)); k = c[0]
                if k == 'note': assert 0 <= c[1] < NOTES and 1 <= c[2] <= 255; data += bytes([c[1], c[2]])
                elif k == 'rest': assert 1 <= c[1] <= 255; data += bytes([0x60, c[1]])
                elif k == 'instr': data += bytes([0x61, c[1]])
                elif k == 'loop': fix.append((len(data), c[1])); data += bytes([0xFE, 0, 0])
                elif k == 'end': data += bytes([0xFF])
                else: raise ValueError(c)
            if not v or v[-1][0] not in ('end', 'loop'): data += bytes([0xFF])
            parts.append((data, starts, fix))
        addr = base + 8; heads = []; body = bytearray()
        for data, starts, fix in parts:
            heads.append(addr + len(body)); start_at = addr + len(body)
            for at, target in fix: data[at + 1:at + 3] = (start_at + starts[target]).to_bytes(2, 'little')
            body += data
        inst_at = addr + len(body); body += b''.join(i.to_bytes() for i in self.instruments)
        hdr = b''.join(h.to_bytes(2, 'little') for h in heads) + inst_at.to_bytes(2, 'little')
        return hdr + bytes(body)
