#!/usr/bin/env python3
"""sim/sim6502.py (the plain CPU and PlatformCPU), and the port stand-ins make_shim.py writes.   usage: test_sim6502.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); RAD = os.path.dirname(HERE)
sys.path.insert(0, f'{RAD}/sim')
import sim6502
def run(cpu, code, at=0x2000, steps=50):
    cpu.m[at:at + len(code)] = code; cpu.pc = at
    for _ in range(steps):
        if cpu.pc == at + len(code): break
        cpu.step()
def main():
    c = sim6502.CPU()
    run(c, bytes([0xA9, 0x05, 0x69, 0x03, 0x8D, 0x00, 0x30]))            # LDA #5; ADC #3; STA $3000
    assert c.m[0x3000] == 8 and c.cycles == 8, (c.m[0x3000], c.cycles)
    # the plain CPU has no memory model: $FE34 and $01 are ordinary RAM
    c.wr(0xFE34, 4); c.wr(1, 0); assert not hasattr(c, 'shadow_x') and c.rd(0xE000) == 0
    p = sim6502.PlatformCPU()
    p.wr(0xD000, 0x11); p.wr(1, 0); p.wr(0xD000, 0x22); assert p.rd(0xD000) == 0x22 and p.allram     # all-RAM: a different byte under the I/O
    p.wr(1, 7); assert p.rd(0xD000) == 0x11 and not p.allram                                          # I/O back
    p.m[1] = 2; assert p.rd(0xE123) == ((0xE123 * 7 + 0xE1 * 13) & 255); p.m[1] = 0; assert p.rd(0xE123) == 0
    p.kbd = lambda a: a ^ 0xFF; p.m[0xDC00] = 0x0F; assert p.rd(0xDC01) == 0xF0
    p.jiffy = lambda cyc: 42; assert p.rd(0xA2) == 42
    p.m[0x3000] = 0xAA; p.wr(0xFE34, 4); assert p.m[0x3000] == 0 and p.scr_rd(0x3000) == 0 and p.shadow_x     # the shadow RAM is paged in
    p.scr_wr(0x3001, 0x55); assert p.m[0x3001] == 0x55 and p.scr[0x3001] == 0x55
    p.wr(0xFE34, 0); assert p.m[0x3000] == 0xAA and p.scr_rd(0x3001) == 0x55                              # paged out again, still reachable
    assert p.m[0x3000] == 0xAA and p.scr[0x3001] == 0x55
    run(p, bytes([0xA9, 0x05, 0x69, 0x03, 0x8D, 0x00, 0x40]))
    assert p.m[0x4000] == 8
    print('  CPU runs code; PlatformCPU: all-RAM swap, pseudo-ROM, keyboard, jiffy, shadow RAM; plain CPU has none of it')
    # the stand-ins: a port-like folder with a shim, run through -I as the ports' tests do
    with tempfile.TemporaryDirectory() as d:
        t = f'{d}/ports/demo/tools'; os.makedirs(t); os.makedirs(f'{d}/tools'); os.symlink(RAD, f'{d}/tools/rad-tools')
        subprocess.check_call([sys.executable, f'{RAD}/make_shim.py', 'sim/sim6502.py', f'{t}/sim6502.py', 'CPU = PlatformCPU'])
        subprocess.check_call([sys.executable, f'{RAD}/make_shim.py', 'util/toolcfg.py', f'{t}/toolcfg.py'])
        open(f'{d}/ports/demo/tools.cfg', 'w').write('CA65 = /x/ca65  # c\nPYTHON = pp\n')
        out = subprocess.check_output([sys.executable, '-I', '-c', f"import sys; sys.path.insert(0, {t!r}); import sim6502, toolcfg; "
            "print(sim6502.CPU.__name__, hasattr(sim6502, 'install_sideways_banks'), toolcfg.ROOT, toolcfg.tool('CA65'), toolcfg.tool('PYTHON'), toolcfg.tool('LD65'))"],
            env={k: v for k, v in os.environ.items() if k not in ('RAD_TOOLS', 'CC65_HOME')}).decode().split()
        assert out == ['PlatformCPU', 'True', f'{d}/ports/demo', '/x/ca65', 'pp', 'ld65'], out
        bad = subprocess.run([sys.executable, '-I', '-c', f"import sys; sys.path.insert(0, {t!r}); import sim6502"], env={**os.environ, 'RAD_TOOLS': '/nonexistent'}, capture_output=True)
        assert bad.returncode == 0                                                    # (a bad RAD_TOOLS still finds it by searching up)
        os.unlink(f'{d}/tools/rad-tools'); os.makedirs(f'{d}/elsewhere'); os.symlink(RAD, f'{d}/elsewhere/rt')
        open(f'{d}/ports/demo/tools.cfg', 'a').write('RAD_TOOLS=../../elsewhere/rt   # relative to the cfg file\n')
        ok = subprocess.run([sys.executable, '-I', '-c', f"import sys; sys.path.insert(0, {t!r}); import sim6502; print(sim6502.CPU.__name__)"], env={k: v for k, v in os.environ.items() if k != 'RAD_TOOLS'}, capture_output=True)
        assert ok.returncode == 0 and ok.stdout.split() == [b'PlatformCPU'], ok.stderr                       # found through RAD_TOOLS= in tools.cfg
        open(f'{d}/ports/demo/tools.cfg', 'w').write('CA65 = /x/ca65\n')
        bad = subprocess.run([sys.executable, '-I', '-c', f"import sys; sys.path.insert(0, {t!r}); import sim6502"], env={k: v for k, v in os.environ.items() if k != 'RAD_TOOLS'}, capture_output=True)
        assert bad.returncode != 0 and b'rad-tools not found' in bad.stderr, bad.stderr
    print('  shims: found by searching up from the port, RAD_TOOLS in the environment or tools.cfg, port-specific CPU alias, toolcfg finds the port root + tools.cfg, clear error without rad-tools')
    print('sim6502: all passed')
main()
