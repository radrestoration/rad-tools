# Release checklist

For a Rad Restoration port.  `make check-release` (rad-tools `release.mk`) does the mechanical lines marked **auto**; the rest is by hand.
Order matters in two places: the version is tagged only from a clean, committed tree, and **the repository is public before the site entry goes in**.

## 1. Before the tag

- [ ] **Credits** (README, top): "This is an AI port using Claude by Rad Restoration - contact@radrestoration.com."; the original's title, year, publisher and authors; the
      source the port was made from (disassembly, upstream repository, with links); whose code is whose when a port includes someone else's (kept out of the repo when
      it is not ours to redistribute: `upstream/` is fetched, not shipped).  **auto**: the README mentions Rad Restoration.
- [ ] **Copyright and ownership** section (README): how the original's status is described, and what the release zip does and does not contain.  Never change licence text
      that came with upstream code.
- [ ] **Controls text** (README): keyboard and joystick for each machine the port runs on, as a table; matches the in-game help and the key tables in the source (they have
      drifted before).  Mention the joystick port, PAL and NTSC, and the machine needed (BBC Master 128 only, for the BBC ports).  **auto**: the README has a controls/keys section.
- [ ] **Screenshots** (`screenshots/*.png`, 2-3 in the README header): title, play, a late level.  Made from the real build (tests' `shot` output or the emulator you tested
      with), not mock-ups.  **auto**: the folder has PNGs.
- [ ] **Tested on**: what it has been run on (VICE PAL / NTSC, b-em, real hardware) and what has not; the README says so plainly.
- [ ] **CHANGELOG.md**: a `## vX.Y.Z - date` section with what changed for a player (publish uses that section as the release notes).  **auto**: with `TAG=vX.Y.Z`.
- [ ] **Build and zip**: `make clean && make zip` from a clean checkout builds; the zip holds what the README says (disk image, game-only PRG/SSD, README, `run.sh` or
      equivalent), and nothing from `build/` that should not ship.
- [ ] **Clean tree**: everything committed, `build/` and `tools.cfg` ignored, no untracked files.  **auto**.
- [ ] **VERSION**: `make release` names the zips from `git describe` and puts `VERSION.txt` inside; check it.

## 2. Repository

- [ ] A remote called `origin` (`https://github.com/radrestoration/<name>`).  **auto**.
- [ ] Description, topics and the README render on GitHub.
- [ ] **Make the repository public.**  Do this before the site entry (section 4): the site links to it, and a link to a private repository is a broken link.

## 3. Release

- [ ] `make publish TAG=vX.Y.Z DRY=1` and read what it would do (tag, push, `gh release create`, notes).
- [ ] `make publish TAG=vX.Y.Z` (a `-` in the tag makes a pre-release; use `-rc1` for a trial).
- [ ] The GitHub release has the zips and `SHA256SUMS`; download one zip and run it once.

## 4. Site entry (after the repository is public)

The site entry's location and format are not written down here yet; fill this in the first time one is done: where it lives, the fields it needs (title, machine,
year, one-line description, screenshot, download link, repository link), who reviews it.

- [ ] Entry added, linking the **public** repository and the release download.
- [ ] Links checked from a logged-out browser.

## 5. After

- [ ] Note in the port's `NOTES.md` what was released and what is left open (hardware tests, known glitches).
- [ ] Anything learned that applies to the next port goes in `PORTING-NOTES.md`.
