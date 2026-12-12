#!/usr/bin/env python3
"""Writes a port's stand-in for a shared module, so scripts that `import sim6502` keep working unchanged while the real
module lives here in rad-tools.

    make_shim.py REL OUT [EXTRA]        e.g.  make_shim.py sim/sim6502.py ports/foo/tools/sim6502.py "CPU = PlatformCPU"

REL is the module's path inside rad-tools, OUT the shim to write, EXTRA one line added after the module's names are in
(a port's choice of variant).  The shim finds rad-tools via RAD_TOOLS=/path (environment, else a tools.cfg above it),
else a `tools/rad-tools` or `rad-tools` folder beside any folder above it (~/retro/tools/rad-tools for a port in ~/retro/ports/NAME).  Run as a script, it runs the shared one."""
import sys
TEMPLATE = '''# Stand-in for rad-tools/{rel} (shared by the ports; the real module is there - edit it there).
# Where rad-tools is: RAD_TOOLS in the environment, else RAD_TOOLS= in a tools.cfg above this file, else a tools/rad-tools or
# rad-tools folder beside any folder above it.
import os, sys
def _cfg(d):
    try:
        for l in open(os.path.join(d, "tools.cfg")):
            k, _, v = l.split("#", 1)[0].partition("=")
            if k.strip() == "RAD_TOOLS" and v.strip(): return [os.path.normpath(os.path.join(d, os.path.expanduser(v.strip())))]
    except OSError: pass
    return []
def _find(rel):
    here = os.path.dirname(os.path.abspath(__file__)); c = [os.environ["RAD_TOOLS"]] if os.environ.get("RAD_TOOLS") else []
    d = here
    while True:
        c += _cfg(d) + [os.path.join(d, "..", "tools", "rad-tools"), os.path.join(d, "..", "rad-tools")]
        if os.path.dirname(d) == d: break
        d = os.path.dirname(d)
    for x in c:
        if os.path.isfile(os.path.join(x, rel)): return os.path.abspath(os.path.join(x, rel))
    sys.exit("rad-tools not found (needs " + rel + "): set RAD_TOOLS=/path/to/rad-tools in tools.cfg or the environment")
_f = _find("{rel}")
if __name__ == "__main__":
    import runpy; runpy.run_path(_f, run_name="__main__"); sys.exit()
import importlib.util
_s = importlib.util.spec_from_file_location(__name__ + "_shared", _f); _m = importlib.util.module_from_spec(_s)
_m.__shim_file__ = os.path.abspath(__file__)
sys.modules[_s.name] = _m; _s.loader.exec_module(_m)
globals().update({{k: v for k, v in vars(_m).items() if not k.startswith("__")}})
{extra}'''
if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    rel, out = sys.argv[1], sys.argv[2]
    open(out, "w").write(TEMPLATE.format(rel=rel, extra=(sys.argv[3] + "\n") if len(sys.argv) > 3 else ""))
