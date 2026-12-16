# @TITLE@ port

This port is built with rad-tools.  Read rad-tools' `docs/PORTING-NOTES.md` before working on it; its "Rules for every port" section always applies:

- Do not keep the original source in this repo unless Peter asks; link to it in the README.
- Never rely on ROMs from another system (build time or on the disc).
- The target platform is top and centre, built by the Makefile; no custom Python build system.
- Push work branches freely; never push or merge to main/master without Peter's explicit yes. Once a work branch you made is merged, delete it without asking.

Port-specific findings go in `NOTES.md`.
