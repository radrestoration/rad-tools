"""External tool names for the Python build tools and tests - the same
rule as the Makefile and the run-*.sh scripts: an environment variable,
else tools.cfg at the top of the port's tree (tools.cfg.tmpl explains it),
else the plain name from PATH. A leading ~/ is expanded.

    import toolcfg
    CA65, LD65 = toolcfg.tool("CA65"), toolcfg.tool("LD65")

Importing it also puts CC65_HOME (if set either way) into the
environment, so ca65/ld65 run from here find cc65's includes and
libraries (c64.lib by name)."""
import os, sys

def _root():
    """the port's top folder: walk up from the folder of the module that imported this (the port's shim), or of the running script,
    to the first one holding tools.cfg / tools.cfg.tmpl (else .git)"""
    start = os.path.dirname(os.path.abspath(globals().get("__shim_file__") or __file__))
    d = start
    while True:
        if any(os.path.exists(os.path.join(d, n)) for n in ("tools.cfg", "tools.cfg.tmpl", ".git")):
            return d
        if os.path.dirname(d) == d:
            return start
        d = os.path.dirname(d)


ROOT = _root()
DEFAULTS = {"CA65": "ca65", "LD65": "ld65", "MERLIN32": "merlin32", "MERLIN_LIB": "",
            "C1541": "c1541", "PYTHON": "python3"}


def _read_cfg():
    values = {}
    path = os.path.join(ROOT, "tools.cfg")
    if os.path.exists(path):
        for line in open(path):
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                name, value = line.split("=", 1)
                values[name.strip()] = value.strip()
    return values


_CFG = _read_cfg()


def value(name, default=""):
    v = os.environ.get(name) or _CFG.get(name) or default
    return os.path.expanduser(v) if v else v


def tool(name):
    if name in ("CA65", "LD65") and not (os.environ.get(name) or _CFG.get(name)) and value("CC65_HOME"):
        return os.path.join(value("CC65_HOME"), "bin", name.lower())
    return value(name, DEFAULTS.get(name, name.lower()))


if value("CC65_HOME"):
    os.environ["CC65_HOME"] = value("CC65_HOME")


def cc65_home(start=None):
    """cc65's folder for tools that are not run from the port's own folder (a shared module called from a stand-in): CC65_HOME in the environment, else CC65_HOME= in a
    tools.cfg in `start` or any folder above it (default: the running script's folder), else None (ca65 / ld65 are found on PATH)"""
    if os.environ.get("CC65_HOME"): return os.path.expanduser(os.environ["CC65_HOME"])
    d = os.path.dirname(os.path.abspath(start or sys.argv[0] or "."))
    while True:
        try:
            for line in open(os.path.join(d, "tools.cfg")):
                line = line.split("#", 1)[0].strip()
                if line.startswith("CC65_HOME") and "=" in line and line.split("=", 1)[1].strip(): return os.path.expanduser(line.split("=", 1)[1].strip())
        except OSError: pass
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)
