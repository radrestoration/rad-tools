# rad-tools

Shared kit for Rad Restoration's BBC <-> Commodore ports.  Read `README.md` for what is here and `docs/PORTING-NOTES.md` before starting or changing a port.

The "Rules for every port" section at the top of `docs/PORTING-NOTES.md` always applies, in this repo and in every port built with it.  In short:

- Do not keep the original source in a port repo unless Peter asks; link to it.
- Never rely on ROMs from another system (build time or on the disc).
- Target platform top and centre, plain Makefile, no custom Python build system.
- Push work branches freely; never push or merge to main/master without Peter's explicit yes. Once a work branch you made is merged, delete it without asking.

After changing anything here, run `check_ports.py` (see README).
