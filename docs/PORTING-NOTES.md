# Porting notes

What the ports so far taught, for the next one.  Each point is something one of the ports hit; the port's own `NOTES.md` has the detail.  Starters for a new port are in
`../templates/` (`bbc2c64`, `c642bbc`); the shared code is `common/` (both directions), `c64/` (BBC-to-C64 kit), `bbc/` and `c64-on-bbc/` (C64-to-BBC).

## Rules for every port

These are Peter's standing rules.  They hold for every port and every session, unless he says otherwise for a particular port.

- **Do not keep the original source in the port repo by default.**  Link to where it lives (README "This work was based upon" / "For more on the original").  Keep it
  alongside only when Peter asks for that port.  Do not maintain the original platform's build.
- **Never rely on ROMs from another system.**  No BBC MOS font, BASIC or OS code in a C64 port, no C64 KERNAL or character ROM in a BBC port, at build time or on the disc.
  The target machine's own ROM, used on that machine, is fine.  Fonts and other data are drawn for the port or taken from the game itself.
- **The target platform is top and centre of the repo**, built by a plain Makefile like the other ports (`mk/port.mk`).  No custom Python build system; Python tools may be
  called from Make rules.
- **Git: push work branches freely; never push or merge to `main` or `master` without Peter's explicit yes.**  Where branches conflict, resolve the conflicts on a work branch
  and give him the merge order one step at a time; he does the merges.  A session may delete work branches it made once
  they are merged, without asking.
- **Reworking internal logic to fit memory is fine** (Tutankhamen on an unexpanded VIC-20); say in the README what differs from the original.

## Both directions

- **Find a reference and test against it before drawing anything.**  Every port that went well had an oracle: the original program running headless (Alien 3's translated
  C64 program against its BBC build; Stryker's Run's lockstep against the upstream build; Galaforce 2's `*_equiv` tests of translated routines).  A shared `sim6502`
  with a machine model (`common/simbbc.py`, `common/simc64.py`) is cheap; a divergence found in a test costs minutes, on hardware days.
- **Keep the original's main loop and replace only what touched hardware** (raster IRQ wait, joystick read, sprite copy, sound writes).  Translating a whole program and
  patching it with counted anchors (`c64-on-bbc/translate.py`: a patch that finds two places or none fails the build) survives source changes; cutting spans out of the source
  does not.
- **Conversions go through one table.**  Palettes, pixel packing and the SN76489 <-> SID numbers were rewritten in five or six places; they are now `common/palette.py`,
  `modes.py` and `soundmap.py`.  A new tool imports them.
- **Do not hard-code a path to rad-tools or to cc65.**  Python: the port's generated `tools/radtools.py`; Make: the snippet in `mk/port.mk`.
- **Compare builds, not just tests.**  After moving code, rebuild and compare the output files with the build before (byte for byte; differences explained).  It is cheap and it
  catches what a test suite does not look at.
- **Start-at-any-level hook** (`common/levelselect.py`): late levels have their own palettes, tables and counters; a bug there cannot be seen without starting from there.
- **Do not copy from a port you may not copy from**; read nothing into rad-tools from them.

## BBC to C64 (Galaforce 1 and 2, CrazeeRider, Glider, Stryker's Run)

- **Pixels.**  A BBC MODE 5 byte holds 4 pixels with each pixel's two bits in different nibbles (pixel n: bit 7-n and bit 3-n); the C64 multicolour byte keeps them side by
  side.  Both lay a bitmap out in 8-byte cells, so a conversion is a per-byte bit shuffle with no reordering (`common/modes.py`).  The colour numbers are kept and what they look
  like is chosen (Galaforce 2: colour 1 is the screen matrix high nibble, 2 the low nibble, 3 colour RAM, so a tail and a sprite match).
- **Sprites.**  A C64 multicolour sprite is 12 pixels wide; BBC objects are often 13-14 wide.  Galaforce 2 draws the extra pixels as a one-byte strip XORed into the bitmap and
  keeps a per-line routine for it.  Plan the sprite budget (8 hardware sprites, multiplexed) before porting the object list.
- **Do not touch sprite registers while the beam is on the sprite.**  Galaforce 2 v1.1.0: the ship was drawn twice and moved at different times, giving a doubled ship in about
  7% of frames; the fix is one writer, strip and sprite together, outside the beam's lines.
- **PAL and NTSC.**  Detect the standard once at start-up (`c64/timing.s`: the raster counts past line 271 only on PAL).  A game written for the BBC's 50 Hz runs on PAL as is
  (50.12 Hz); on NTSC (59.8 Hz) every 6th frame must not count, for the game tick, the sound tick and any timer.  Galaforce 2 measured the cost: a wide alien's tail can lag by
  a frame, about 15% of updates on PAL and 25% on NTSC in a busy run, because less of the frame is left for drawing; its sound divisor is also per standard.  Test both
  (`common/simc64.py` takes 'pal' / 'ntsc'); do not trust a PAL-only run.
- **Power-up RAM.**  VICE leaves RAM as 64 bytes of $00 then 64 of $FF, repeating; real machines vary.  A test machine that starts with zeroed RAM hides use of uninitialised
  variables (`simc64.C64(power_up_ram=True)` is the default for that reason).
- **ROM shadows.**  The VIC and the CPU do not always see the same memory: the VIC reads the character ROM at `$1000-$1FFF` / `$9000-$9FFF` where the CPU reads RAM, and the CPU reads
  KERNAL / BASIC ROM at `$A000` / `$E000` (by `$01`) where the VIC reads RAM.  CrazeeRider hit both classes of bug with its graphics in VIC bank 2.  Decide the bank layout on paper first and make
  the sim model the CPU port (`$01`) and the VIC's own view.
- **Sound.**  The SN76489 and the SID are different instruments: tone period `125000 / Hz` against a 16-bit register `Hz * 2^24 / clock` (PAL 985248, NTSC 1022727), noise on one
  channel against a waveform per voice, 2 dB attenuation steps against a 4-bit volume and ADSR.  Convert notes and envelopes with `common/soundmap.py`, play them with
  `c64/sid.s`, and listen: the numbers will be right and the music still needs ears.
- **Keys and joystick.**  BBC INKEY numbers become a CIA 1 matrix table generated from a list (Galaforce 2 `make_keys.py`); the joystick is port 2.
- **Loading.**  Loading screens made from the original disc's screens, a KERNAL loader chain (`c64/loader/kload.s`) and a d64 (`c64/d64.py`, or `c1541`).  There is no fast loader yet.
- **Releases.**  The zip holds the d64, a game-only PRG and the README; `run.sh` starts VICE with the right model for PAL / NTSC.

## C64 to BBC (Alien 3, Altered Beast, Populous)

- **Master only.**  Sideways RAM banks (ROMSEL `$FE30`, and the OS's copy at `$F4`) and shadow RAM (ACCCON `$FE34` bit X pages 20 KB over `$3000-$7FFF`, so code can sit there
  while the screen is in shadow RAM) are what make a C64-sized program fit.  Main RAM is the scarce resource: set a byte budget early and check it at every build.
- **The OS.**  Taking the machine over is fine until a level has to load: then the OS's zero page, `$0200-$0DFF` and the chips' settings must be exactly as it left them.  Save them at
  start and swap around the OSFILE call (`bbc/osload.inc`); test it against a stand-in OS that fills them with a pattern.
- **Disc.**  DFS: 31 files and 800 sectors a side; the catalogue must be in *descending* start-sector order or a file saved at run time lands on sector 2 over `!BOOT` (found on a
  real Master); a double-sided image interleaves the sides track by track and side 2 is `:2.NAME`.  One builder and one loader (`bbc/disc.py`, `bbc/loader.s`) for all of it.
- **C64 zero page.**  The original uses ~250 bytes of zero page; the BBC has far less once the renderer and the OS want theirs.  `c64-on-bbc/zpmap.py` moves variables by trial assembly;
  watch for the `NOW` trick (a `BIT abs` opcode used to skip the next instruction: its length changes when a variable moves).
- **Chips as RAM.**  VIC, SID and CIA accesses go to a block of RAM (`c64-on-bbc/hal/chips.inc`); the renderer reads the sprite registers from it, the sound code the SID's.  The
  original's raster-IRQ work (scroll, sprite placement) runs from the port's own 50 Hz tick (user VIA timer 1, `hal/tick.inc`).
- **Sound.**  SID registers to SN writes once a tick (`c64-on-bbc/hal/sid2sn.s`), with an envelope model; tone periods and attenuation from `common/soundmap.py`.
- **Graphics mode.**  Choose the mode from what the original draws; the ports so far used MODE 2 (8 colours, 20 KB of shadow RAM) where the colour range mattered, at the price of the RAM.  Pixel packing and the
  palette maps are `common/modes.py` and `common/palette.py`.
- **Tests without an emulator.**  Model the Master (`common/simbbc.py`: banks, shadow RAM, 6845 at row granularity, VIA timer interrupts), draw every picture with an independent
  renderer and compare; the model is what catches writes into the OS's memory and into a picture on show.

## Open items (to be written when the details are to hand)

- Galaforce 2: the later-level HUD bug.  (Not recorded in that port's notes yet.)
- A fast loader for the C64 kit.
- The site-entry procedure (see `RELEASE-CHECKLIST.md`, section 4).
