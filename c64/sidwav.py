#!/usr/bin/env python3
"""sidwav.py: a rough WAV from a SID register log, to hear what a port plays when VICE runs in warp mode (which makes no sound).

    sidwav.py LOG OUT.wav [--ntsc]

LOG is 25 bytes a frame, the SID's registers $D400-$D418 as a port wrote them that frame (vice_check.py's sidlog command).  Each voice
is synthesised from its frequency, waveform, pulse width, gate and ADSR: enough to tell a jump from a landing and to hear wrong pitches,
gates that never close or envelopes that never sound.  Filters, sync and ring modulation are left out.
"""
import argparse, array, random, wave

CLOCK = {'pal': 985248, 'ntsc': 1022727}
ATTACK = [0.002, 0.008, 0.016, 0.024, 0.038, 0.056, 0.068, 0.080, 0.100, 0.250, 0.500, 0.800, 1.0, 3.0, 5.0, 8.0]     # seconds
DECAY = [t * 3 for t in ATTACK]                                                                                     # decay and release


def render(log, clock, fps, rate=44100):
    frames = [log[i:i + 25] for i in range(0, len(log) - 24, 25)]
    per = rate // fps
    out = array.array('h')
    phase, env, stage, gate, lfsr = [0.0] * 3, [0.0] * 3, ['r'] * 3, [0] * 3, [0x7ffff8] * 3
    noise = [0.0] * 3
    for r in frames:
        vol = (r[0x18] & 15) / 15
        for n in range(per):
            mix = 0.0
            for v in range(3):
                b = r[v * 7:v * 7 + 7]
                freq = (b[0] | b[1] << 8) * clock / 16777216
                ctrl, ad, sr = b[4], b[5], b[6]
                g = ctrl & 1
                if g and not gate[v]: stage[v] = 'a'
                if not g and gate[v]: stage[v] = 'r'
                gate[v] = g
                sus = (sr >> 4) / 15
                if stage[v] == 'a':
                    env[v] += 1 / (ATTACK[ad >> 4] * rate)
                    if env[v] >= 1: env[v], stage[v] = 1.0, 'd'
                elif stage[v] == 'd':
                    env[v] = max(sus, env[v] - 1 / (DECAY[ad & 15] * rate))
                else:
                    env[v] = max(0.0, env[v] - 1 / (DECAY[sr & 15] * rate))
                old = phase[v]
                phase[v] = (phase[v] + freq / rate) % 1.0
                if ctrl & 0x80:
                    if phase[v] < old:                                     # the noise changes at the oscillator's rate
                        noise[v] = random.uniform(-1, 1)
                    s = noise[v]
                elif ctrl & 0x40:
                    pw = ((b[2] | (b[3] & 15) << 8) / 4096) or 0.5
                    s = 1.0 if phase[v] < pw else -1.0
                elif ctrl & 0x20: s = 2 * phase[v] - 1
                elif ctrl & 0x10: s = 4 * abs(phase[v] - 0.5) - 1
                else: s = 0.0
                if ctrl & 8: s = 0.0                                       # test bit
                mix += s * env[v]
            out.append(int(mix / 3 * vol * 24000))
    return out, rate


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('log'); ap.add_argument('out')
    ap.add_argument('--ntsc', action='store_true', help='60 frames a second and the NTSC clock (default PAL: 50)')
    a = ap.parse_args()
    random.seed(1)
    samples, rate = render(open(a.log, 'rb').read(), CLOCK['ntsc' if a.ntsc else 'pal'], 60 if a.ntsc else 50)
    w = wave.open(a.out, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(samples.tobytes()); w.close()
    print(f'{a.out}: {len(samples) / rate:.1f} s')


if __name__ == '__main__':
    main()
