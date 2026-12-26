# Porting notes

What the ports so far taught, for the next one.  Each point is something one of the ports hit; the port's own `NOTES.md` (or the file named) has the detail.  Starters for a new port are in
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
- **Compare discs file by file when changing a build.**  Moving Iridis Alpha from a Python build to its Makefile showed the old build had left 6 KB of sprite and graphics data as
  zeros (an `--org` change that `make_disc.py` did not follow); only a file-by-file compare of the two discs found it.
- **Shared addresses without generated files.**  When runtime code needs a game variable's address, put a constant in an include (`abi.inc`) and `.assert label = CONST` in the
  game source, so a move fails the build (Iridis Alpha).  With `ca65 -i` the constant needs a different name from the label.
- **`cld` in interrupt handlers.**  The NMOS 6502 keeps D set into an interrupt: if the main code uses `sed` (BCD scores), an IRQ that adds (timers) gets wrong sums unless it
  starts with `cld` (Tutankhamen).
- **Zero BSS at start.**  Marks a renderer left in memory from LOAD changed the screens whenever code moved (Tutankhamen).  The `bbc2c64` template's `main.s` does it:
  zero page and BSS, with `lda #0` / `tay` right before the loop (Block Blitz loaded A with the pointer's high byte and filled BSS with that).
- **One game, a small interface per machine.**  Keep the game in one file and put each machine behind a few calls and constants (Tutankhamen: `plat_init`, `key`, `joy`, `cls`,
  the render box, a `TEXT_COLUMN` macro, `KEY_*` in `c64.inc` / `vic20.inc`).  The VIC-20 port then needed no change to game logic.
- **Removing a machine's conditionals from shared code.**  Strip the `.ifdef X / .else / .endif` blocks with a script, then check the other machine's PRG is byte for byte the
  same (`cmp`).

## Testing in VICE and beebjit

`c64/vice_check.py` and `bbc/beebjit_check.py` boot the real disc in a headless emulator from a short script kept in the port (`checks/boot.vice`, `checks/boot.bbj`);
`check_ports.py --vice` / `--beebjit` runs them all.  The command list is at the top of each file.

- **Pass `--model` only for NTSC.**  An older `vice_check` put `-model` before `-default`, which put it back, so "NTSC" runs were PAL; screens kept from before that fix may be
  PAL ones.  `--model pal` is not the same as no model: its palette differs, so every pixel differs from screens taken without it.  The VIC-20 is `machine vic20 24k`.
- **`poke` values are hex.**  Scripts written for an older decimal `poke` write the wrong values with no error (Tutankhamen's boulder check went to a black screen).  Write every
  value with `$`.
- **Hold a key across a game tick.**  Hold it for more than one tick (5 frames at Imogen's 10 ticks a second): a 4-frame press was missed now and then.  A slowed
  main loop needs longer still (Iridis Alpha: 3 s).  Some menu choices do nothing in a level's opening seconds, on the original too.  beebjit's `-fast` drops keys, so `beebjit_check`
  runs at real speed when a script presses keys.
- **A test hook beats poking state.**  The port ORs a `test_keys` table into its key scan each frame, so a script can press any key with `poke` (Imogen); a `test_at` table
  read while the title waits starts a test at a set place (Tutankhamen).  `until LABEL` after `frames` can stop thousands of instructions late, so do not poke state there that
  must be set before that code runs.
- **Fix random seeds.**  Games that seed from timers start differently after any code change: stop just after the seed is set and poke a fixed one (Imogen).
- **Timed shots move; shots at a label do not.**  Shots taken N frames after a load or a key change when code or loading speed changes (a scroll, animated creatures); look,
  then accept them.  Frame counts tuned on the C64 do not carry to the VIC-20 either; write those scripts with `until` on game labels.
- **Wait before a shot.**  A shot right after `until` can show a half-drawn frame; `frames 2` first (Tutankhamen).  A room shot with a moving sprite varied between runs with
  nothing random in the game and no cause found: check the game state with `peek` as well as the picture.
- **Keep each check's screens apart** (Imogen: `build/screens/CHECK`); one shared store let two checks' "end" shots overwrite each other.
- **Test the `.d64` boot, not just the `.prg`.**  `vice_check` puts a `.prg` straight into memory (`-autostartprgmode 1`; headless disk-image autostart was unreliable when Iridis Alpha
  added it), which is quick, but it types RUN like a real load: on the unexpanded VIC-20 that landed in a screen the game had loaded into and looked like corrupt VIC registers.
  Boot the disc players will use as well.
- **Finding a fault.**  `store ADDR` runs until a write (who corrupts a variable); `regs` after `until` can show the main thread when the stop is inside an IRQ (the stopped PC is
  printed beside it); `hold DIR` / `release` keep the joystick down while `until` waits, to catch code that runs during a press; `labels FILE` then `LABEL+N` anywhere;
  `dpeek` / `dregs` read drive 8's memory and registers (they found a fast-loader upload sending the wrong command bytes).
- **Listening without VICE sound.**  VICE makes no samples in warp mode.  Write the SID through a 25-byte shadow copied once a frame; `sidlog ADDR N FILE` saves it each frame and
  `c64/sidwav.py` renders a rough WAV (Imogen).  WAV recording in xvic needs `-sound` and no `-warp`.
- **Test saves on a copy of the `.d64`**: true drive emulation writes into the image (Imogen `checks/save_load.vice`).
- **VICE checkpoints at one address drift.**  Several `break` / `until` checkpoints on the same PC misalign their ignore counts (frames 151-153 all came out as one), and a
  checkpoint enabled while its address is being hit fires at once.  Chain them: the checkpoint at the end of a frame enables the next frame's with `ignore N` and deletes
  itself (Stryker's Run).  A checkpoint's command line takes only one quoted file name.
- **x64sc 3.7.1 headless**: `xvfb-run -a x64sc -default -console +saveres -sounddev dummy -warp -model pal|ntsc -limitcycles N -moncommands F -virtualdev8 +drive8truedrive
  +autostart-handle-tde -autostart X.d64`.  There is no `-refresh`; `-refreshonbreak` keeps screenshots current at a break.
- **Reference shots without changing timing.**  To see what a sprite adds, do not clear `$D015` (sprite DMA changes the cycle count and the scroll moves): put those sprites' X in
  the left border (`$D00x = 0`, clear the `$D010` bit) and mask the border and the player's own sprites out of the compare (Stryker's Run `tools/vice_craft.py`, on its
  `sprite-rework-cloud` branch).
- **Simulated IRQ code needs the IRQ side's state.**  A Python test that calls one IRQ routine must reset the flags the real chain clears elsewhere, or the routine quietly does
  nothing (Stryker's Run `sprites_place` and `top_done`).  Its `make test` also needs `build/redux-oracle/bin/baron`, which a fresh clone lacks (`redux_oracle.py` copies
  `UPSTREAM/bin/baron`).
- **beebjit by hand**: `-debug -run -commands "breakat CYCLES;c;b ADDR;c;savemem FILE 0 10000;q"` saves memory at a breakpoint; `keydown 131` / `keyup 131` press Return.  A
  software renderer's first full screen can take 20+ emulated seconds, so a black early shot may be timing, not a bug (Iridis Alpha).  `swram BANK` gives a Model B game
  sideways RAM.

## BBC to C64 (Galaforce 1 and 2, CrazeeRider, Glider, Stryker's Run, Imogen, Tutankhamen, Castle Quest)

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
- **Loading.**  Loading screens made from the original disc's screens, a KERNAL loader chain (`c64/loader/kload.s`) and a d64 (`c64/d64.py`).  The fast loader is in
  Imogen, not the kit yet; see Loading (C64) below.
- **A BBC disc's intro on the C64** (Castle Quest `tools/intro_convert.py`, `src/c64/intro.s`).  Read the files off the .ssd and work out
  each screen from the BASIC (`bbc/detok.py`) rather than screenshots.  MODE 7 pages become text screens in the C64's own characters
  (teletext colours mapped; change key names such as ESCAPE to the C64's).  A MODE 1 title with a palette split is a hires bitmap: each cell
  takes its commonest colour, and the colours that lose go in hardware sprites, multiplexed in bands at raster lines (Castle Quest: 46
  sprites, 8 pixels lost).  A tune fed to the BBC's sound queues from an event handler plays at times the queues set (4 notes a channel,
  sync, a stall when full): run that model in Python and store each note's start, then play them with `bbcsnd.s`.  Run the intro before
  the game's segments are copied and put it where the game's data goes later, so it costs no memory.
- **Releases.**  The zip holds the d64, a game-only PRG and the README; `run.sh` starts VICE with the right model for PAL / NTSC.
- **A BBC MOS layer for beebasm games.**  Keep the upstream build, add a `--target c64` flag, build in a copy of the tree so the BBC image stays byte-identical, and answer
  OSBYTE / OSWORD / OSWRCH / OSFILE / IRQ1V from a small MOS (Imogen's at `&6200`; its `mos.asm` is the model).  MODE 4 is the C64 hires layout, so screen code needs only
  base-address changes.  With `$01 = $35`, the game's CRTC writes (`&FE00` / `&FE01`) land in RAM, where the MOS can read them back (register 10 for the text cursor).
- **Saving through the KERNAL.**  OSFILE 0 is SAVE after `S0:name` scratches the old file; OSFILE 5 (info) has no KERNAL call, so open the file and count bytes for the load
  address and length.  Strip a DFS `:d.` drive prefix (Imogen).
- **No BBC ROM font.**  Build the 96 ASCII glyphs from the C64's own character ROM at boot (`sei`, `$01 = $33`, read set 2 at `$D800` through a 96-entry table, draw `@ [ ] ^ £`
  by hand) and keep them in RAM under the I/O for OSWORD 10 (Imogen `src/c64/boot.asm`, `make_font`).
- **Hard-coded screen ends.**  BBC games clear or bound-check up to `&8000` or the screen base; grep for `#&80` and screen-base loops when the screen moves.  Code that writes
  the screen itself (Imogen's epilogue scrolls `&5D20-&7FFF`) can keep running with a fixed offset on its screen addresses, so the rows land in a spare 8K-aligned area the
  VIC is pointed at; rows the BBC has beyond the C64's 24 just sit off screen.
- **Pop-ups that share rows with text.**  A game that draws dialogs at the top of the play area needs a pop-up toolbar held while text is printed, or the dialog is hidden
  under it (Imogen).
- **beebasm scope trap.**  A local label inside `{ }` silently shadows a global of the same name (a loop called `.test_keys` turned `ora test_keys,x` into code bytes).  Check
  for duplicates between locals and globals.
- **The SID's level only falls while a note sounds.**  Its attack always peaks at full volume, then decays to the sustain level, so a BBC envelope that swells to a quiet level
  comes out loud.  Start such notes at their level, and lower the sustain level for decays and releases (Imogen).
- **Raster split before a bad line.**  On a bad line the CPU stops from cycle 12, so a `cmp $d012` loop cannot write `$D018` in time; wait for the line before and delay to about
  cycle 56 (Imogen).
- **SYS entry.**  With `SYS 2061` the first byte of CODE runs, so keep `start` (or a `jmp start`) ahead of any `.include` (Tutankhamen).
- **BBC BASIC type-ins.**  `bbc/tok.py` tokenises BBC BASIC II byte for byte (round-trips with `detok.py`), so a listing can be kept as text and built into an `.ssd`;
  replacing numbered lines gives a test disc of the original that starts in any room, for side-by-side screens with the port (Tutankhamen).  `bbcmicro.co.uk` turns away
  curl and plain fetches; read a game's page and hex dump in a browser.
- **POINT-based games.**  Keep a scene buffer of BBC logical colours (a nibble a pixel) and draw the C64 screen from it; the game's POINT logic then ports line for line
  (Tutankhamen).
- **The game's SOUND and ENVELOPE as they are.**  `c64/bbcsnd.s` queues BBC SOUND calls on the SID and steps the listing's envelopes; a port copies its
  ENVELOPE lines into `BBC_ENVELOPE` lines and keeps its SOUND calls (Tutankhamen, Block Blitz).  The VIC-20 sides stay per game: one volume for three voices
  and no room on the unexpanded machine for a general driver, so each plays just the game's few sounds (see VIC-20 below).
- **BBC BASIC quirks to copy.**  `LEFT$` with a negative count gives the whole string (a six-digit score prints with "00000" in front); a missing array match ends the original
  with an error, so guard it and say so in the notes.

- **A MODE 2 game in character mode (Castle Quest).**  A hardware-scrolled MODE 2 game can run unchanged on its own BBC screen at $3000, with
  its 8-byte drawing loops swapped for calls that draw the same bytes and queue the pair of cells they changed.  Two byte columns by
  8 lines are one multicolour character; a screen needs 25-70 different ones, so a 255-character cache keyed by the 16 bytes works.
  Hash with a Pearson table (a rotate-and-XOR hash cancels a cell against an identical twin: most bricks), sweep the characters no
  matrix shows when it fills (a full flush costs about 45 frames to rebuild), and give the empty pair a fixed character.  Column 39
  is always under the border in 38-column mode: never work it out.
- **Mark the pair the 8 bytes end in too.**  A drawing loop at `(addr),y` for y = 0-7 runs into the next pair when `addr & 15` is 9 or
  more.
- **OSWRCH must not keep X / Y where the drawing code works.**  Castle Quest's text routine reused the temporaries OSWRCH saved the
  caller's registers in, so `write_string` printed garbage and never ended; and an interrupt that reads keys needs its own
  temporaries too, or it changes an OSBYTE caller's X / Y.
- **Two OSBYTE &13 calls a loop.**  A BBC game that waits for the sync at the top of its loop and again before it moves the CRTC start
  (25 frames a second) wastes most of a frame twice when each wait is a C64 frame.  Pace the loop at its top (two syncs since the last
  loop began) and make the second call not wait (Castle Quest `present_loop` / `present_nowait`); keep plain OSBYTE &13 waiting for
  the next sync for a game's own delays.
- **Scrolling a character-mode presenter (Castle Quest, 10 to 13.5 frames a second).**  The edge a scrolling game draws lands under the
  right border: draw it with no compare or mark and work that column out when the view moves onto it.  Hand the matrix swap, XSCROLL
  and the colour RAM move to the frame interrupt in one go (set them with `sei`), so the main code never waits for it.  Move colour
  RAM eight bytes a pass.  A loop profile in `sim6502` with the interrupt run each frame and the joystick held was the only
  measure that agreed with VICE.
- **A 1 MHz C64 runs a 2 MHz BBC game's drawing at half speed.**  Castle Quest scrolls at about 13.5 frames a second against 25: the
  game's own edge plotting and mover replot take most of a loop before any C64 work.  Measure with a loop profile in the simulator
  (dump at the loop label, run `sim6502` to the next, with the frame waits and the CIA timer modelled) before guessing.
- **The player as hardware sprites over a character presenter (Castle Quest, 13.5 to 15.5 frames a second).**  Hook the game's
  plot and unplot; know the player by its frame (chunk list) pointers, not by X, which other callers use for other things.  Send the
  chunks drawn in front to the sprites and keep the ones drawn behind the scenery in the BBC screen, where they show through the
  sprites' empty pixels.  Place the sprites from the top left chunk's screen address against the CRTC start, and set them in the
  frame interrupt with the matrix and XSCROLL, so they move with the characters.  Make each frame's image once and keep it (two
  stores cover walking): building it every loop cost more than the sprites saved.  Several sprite layers give more colours
  (Castle Quest: three layers, six sprites, for green, red, purple, white and black edges).
- **Once the player is a sprite, its unplot is mostly wasted.**  Castle Quest put the tiles back under the player every loop (a third of
  the game's work in a loop); with only the chunks drawn behind the scenery in the BBC screen, the unplot hook returns at once when
  there are none (17 to 19 frames a second).  Time each loop in VICE before moving work from one to another: only a loop that waits
  has room, and Castle Quest's busy loop already used the quiet one's spare time.
- **The game's I/O writes land in C64 RAM.**  Castle Quest writes the CRTC at `$FE00`/`$FE01`; C64 code that grew past `$FDFF` was
  overwritten.  List every `sta $FExx` (and other BBC I/O) in the game and keep those bytes out of the C64 side's memory map.  Keep
  OS ROM tables the game reads at their BBC addresses (`$C375`: the 640 multiplication table).

## VIC-20 (Tutankhamen)

- **Running it.**  `vice_check` `machine vic20 24k` runs xvic with BLK1-3; PAL or NTSC is the KERNAL's origin byte at `$EDE4` (12 is PAL).
- **Sound, measured in xvic.**  f = clock / (D * (127 - n)), D = 256 bass, 128 alto, 64 soprano (PAL clock 1108405, NTSC 1022727).  One volume (`$900E`) for all voices: use the
  loudest channel's.
- **Keys and joystick.**  Take the matrix from the KERNAL's own table at `$EC5E` on the machine (index = column * 8 + row); several values written from memory were wrong.
  Column mask to `$9120`, rows from `$9121`.  Joystick: `$9111` bits 2-5 (up, down, left, fire); right is `$9120` bit 7 with `$9122 = $7F`.
- **50 Hz timer IRQ.**  VIA2 T1 latched to clock / 50 through `$0314` (the KERNAL has pushed A, X, Y), NMI at `$0318` to an `rti`.
- **+24K layout with a mover.**  BASIC starts at `$1201` with BLK1 in, so the PRG loads there and `10 SYS4621` copies the payload to `$2000` a page at a time, top page first
  (they overlap).  Characters at `$1000` and the screen at `$1E00` stay in the VIC's view (`src/vic20.cfg`, the MOVER segment in `main.s`).
- **A cell renderer for colour-poor machines.**  From a BBC logical-colour scene, each VIC 8x16 cell gets one colour on black, picked from the colours present by a fixed
  priority (sprites, then text and objects highest first, then the room colour).  Highest first gives BBC double-height text its shadow colour (`src/render_vic.s`); the same
  would fit a C16 / Plus/4 or a hires C64 port.
- **Unexpanded (3.5K).**  Working walls and ladders out from the room records instead of a screen copy and drawing rooms in characters took the game from about 26K to 4K.
  Code and tables that run in low RAM (`$0100-$01CF`, `$0290-$02FF`, `$0334-$03FF`, zero page) load into the character and screen space and are copied out at INIT from a table
  made by a ca65 macro from ld65 `define = yes` symbols (`src/vic20u.cfg`, RELOC in `src/tut20.s`).  One overlay routine draws every shape, direction tables merge mirrored
  code, and a BCD bonus counted up saved its conversion.  Compression did not help: on 4K of code and data, byte LZ reached 94% and zlib 82%.
- **Nothing loaded may live in the screen** (`$1E00-$1FF9` unexpanded): after LOAD, BASIC prints READY. there, the typed RUN lands there and the screen can scroll.  A small first
  file whose `SYS` copies a stub to `$0200` that loads the code file (SETLFS device `$BA`, secondary address 1, no messages) and jumps to it (`src/tut20boot.s`).

## Loading (C64)

Imogen took RUN-to-first-room from 64 s to 27 s.  None of this is in the kit yet (Open items); Imogen's files are the reference.

- **The cheap step: pack the PRG.**  With no fast loader, `c64/sfx.s` (see c64/README) makes the linked PRG self-unpacking: Castle Quest's
  43K (the filled gaps between its segments included) went to 28.7K, 171 blocks to 113, about 80 s to 53 s to the first screen in VICE,
  plus 3 s to unpack.  Link the whole image raw first (fill the gaps), then pack; data that is already LZ4 (Castle Quest's intro) does not shrink again.

- **A 1-bit fast loader with no cycle counting.**  The C64 owns CLK, the drive owns DATA; each bit moves on a C64 CLK edge, the drive answers within about 15 cycles and the C64
  reads after a fixed 20-cycle gap, so bad lines and C64 timing do not matter.  Detect the drive with M-R `$E5C6` ('4' 1541, '7' 1570/1571), else fall back to the KERNAL.  Upload with
  M-W 32-byte chunks to `$0500`, then M-E; the drive finds the file from 18/1 itself and reads through the job queue (buffer 0 `$0300`, job `$80`).  327 bytes of drive code.
  Imogen `src/c64/drive.asm`, `src/c64/fastload.asm`.
- **Fast-load from the boot file, and keep it small.**  Only the first file loads at KERNAL speed (about 0.7 s a block): put the fast loader's C64 side in it, build big tables at
  boot, and pack the loading picture with a tiny run-length packer (Imogen `tools/pack.py`: a control byte below `$80` copies c+1 bytes, `$80` and up repeats one byte c-$7E times;
  about 40 bytes to unpack).
- **Unpack as it loads.**  The C64 clocks every bit, so the drive waits while the C64 unpacks: a streaming byte LZ needs no buffer and no in-place tricks (Imogen `tools/lz.py`,
  literal runs and 1- and 2-byte offsets, optimal parse; `fl_put` in `src/c64/fastload.asm`, about 200 bytes).  Feed the KERNAL fallback through the same routine with TALK / ACPTR.
  Read match sources with `$01 = $34`, or back-references under BASIC read ROM.  A spare token sets a new output address, so one file can carry a second part.
- **The interleave must cover the send time, not the read.**  At interleave 10 a block took 0.25 s (a missed sector each time), at 19 0.18 s; after the unpacker went in, the best
  moved to 21.  `c64/d64.py --interleave N`.  Measure per block with the CIA TOD clock (poke `$DC0B..$DC08` to 00, peek it at two checkpoints).
- **Drive code and the font in the RAM under the I/O.**  Boot copies them to `$D000` up; the upload reads each byte with `$01 = $34` under `sei`.
- **KERNAL loads under a game.**  Swap zero page and pages 2-3 with a snapshot of the KERNAL's, `$01 = $36`, VIC IRQ off, LOAD, swap back.  Turn sprites off (`$D015`) first: a
  sprite left on made KERNAL saves fail and shifted load timing in VICE true-drive runs (Imogen).
- **File names.**  `d64.py` turns ASCII into PETSCII as c1541 does: lower case becomes the KERNAL's capitals, upper case shifted PETSCII that LOAD will not find.

## C64 to BBC (Alien 3, Altered Beast, Populous, Iridis Alpha)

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
- **Decide how to draw before anything else.**  Redrawing the C64 screen in software (characters, colour RAM, multiplexed sprites into MODE 2) suits screens that change
  little.  Iridis Alpha, a scroller with 13 sprites, stopped at about 3 pictures a second on a 2 MHz Master after a week of tuning: a full 1000-cell redraw took about
  340 ms, and the port was retired.  Time a full redraw in the first days; if it is far over a 20 ms field, plan native drawing from the start (CRTC regions with their
  own start addresses for the strips that scroll, shapes converted when a level loads, erase and redraw by region).  `docs/C64-ON-BBC-NATIVE-DRAWING.md` is the worked plan.
- **C64 addresses that are the MOS on the BBC.**  Data the game reads in `$C000-$FFFF` that the port did not move reads the MOS ROM: no crash, only garbage on screen
  (Iridis Alpha's bonus-phase landscape and sprites at C64 `$E000`).  Grep every absolute read and copy loop in that range, and serve the data from a sideways bank
  through a small HAZEL routine that copies or swaps a page with main RAM.
- **Zero page in the phases a test never reaches.**  Iridis Alpha's bonus phase used `$77-$79`, which the renderer owned; pictures stopped finishing there and nothing else
  broke.  Map zero page from the whole source, not from a run, and assert in the build that the game's and the runtime's ranges don't overlap.
- **Sprites moved twice in one interrupt.**  A handler can show sprites and then move them for lower lines before it returns (Iridis Alpha's licker ships at line `$B8`).
  One VIC snapshot per handler misses the first set; give the game a call that takes a snapshot mid-handler.
- **Reaching a rare phase for a check.**  Set the game's own flag (Iridis Alpha: `bonusPhaseEarned`) at a breakpoint in its main loop, and make the same poke in VICE on the
  original for the screens to compare against.  Build the original from its disassembly: a cracked PRG dropped to READY after the bonus phase.  In beebjit, poke at a
  breakpoint in game code: a `writem` while the renderer has shadow RAM paged in lands in the screen.
- **Measuring speed in beebjit.**  Its cycle counts are 2 MHz cycles (100 million is 50 s, not 10; a field is 40000): check any rate against that before reporting it.
  `bbc/beebjit_prof.py` samples the PC and sideways bank and counts by label, which shows where the time goes better than timing one routine.
- **Tests without an emulator.**  Model the Master (`common/simbbc.py`: banks, shadow RAM, 6845 at row granularity, VIA timer interrupts), draw every picture with an independent
  renderer and compare; the model is what catches writes into the OS's memory and into a picture on show.
- **C64 I/O as plain RAM in HAZEL.**  On a Master, `$D000-$DDFF` of HAZEL can hold the VIC, SID and CIA registers and colour RAM untranslated; the game's own reads and
  writes then need no patching, and the runtime reads them to draw (Iridis Alpha).
- **Raster splits without a raster.**  From the BBC vsync interrupt, call the game's IRQ handler (`$0314`) with a fake KERNAL frame (return address, P, A, X, Y; `$D019 = $81`)
  once per split until `$D012` stops moving forward, snapshotting the VIC registers after each.  Patch exits to `$EA31` to a stub that pulls Y, X, A and does `rti`.
- **Sprites per band.**  Draw each sprite row with the snapshot of the band it falls in, and do not restart a sprite whose 21 lines are still showing (multiplexed star sprites).
  Snap the VIC registers only in a picture's first field; plot sprite rows from per-byte pixel codes with the clipping worked out once.
- **Budgeted software renderer.**  Start the user VIA's T1 at vsync, work in small units (a cell row, one sprite) and stop when T1 runs out, so the game keeps its share.  A unit
  must stay well under the budget: bands of 8 sprites left the game 4% of the CPU on the title, one sprite per unit 8-23% (Iridis Alpha).
- **Fine scroll in a MODE 2 cell renderer.**  Round `$D016`'s 0-7 to whole bytes (`(xs + 2) >> 2`), add it to the row's base and its row key, and clip cells to the visible byte
  columns (38-column mode hides bytes 0-1 and 78-79).  Precompute each row's first and last whole column: a per-cell test cost about 20% of the frame rate.
- **Charset rewrites.**  A game that draws by rewriting character shapes changes no screen cell; watch its own flag for that phase and redraw cells with those codes while set.
- **Bank-switch trap.**  Code running in a sideways bank must not page that bank out under itself; keep the paging and the jump into the game in HAZEL or main RAM.  A big runtime
  can be split across banks, each its own ld65 link sharing a `common.inc` for zero page and entry points, with a HAZEL stub paging banks around calls.
- **MOS zero page.**  The MOS writes `$FC` (A at an interrupt) and `$F4` (ROMSEL copy) even with IRQ1V taken over: move game variables off them.  When moving a pointer, move its
  high byte too and grep for both names (a split pair `$F2` / `$FD` broke a swap and no enemies ever came).
- **No NMI.**  Code that waits for a CIA NMI (`cli / jmp *`) waits for ever on the BBC: jump to the NMI's target.
- **Sound with the SID as plain RAM.**  Include `hal/sidsn.s` with `SIDSH` = the RAM SID and `SIDSN_NO_GOFF = 1`, generate `build/sidsn.inc` from `c64-on-bbc/sidsn.py`
  `write_tables` in a Makefile rule, and call `MUS_CONVERT` once a field after the game's IRQ work; about 1600 cycles a field, state in spare sideways RAM via `SIDSN_STATE_SEG`.
- **Text in MODE 2.**  Halving a C64 hires font to 4-pixel cells is hard to read; a small table of hand-drawn 3-pixel glyphs keyed by character code
  (`c64-on-bbc/fonts/narrow3.inc`, from Iridis Alpha) costs nothing per frame.  Packed C64 labels (6 letters in 4 cells) need shortening.
- **64tass sources** (mwenge's Llamasoft disassemblies): `common/tass2ca65.py` turns them into the pds2ca65 unit layout; `--check` compares with 64tass's PRGs.
- **Repo shape for a c64-on-bbc port.**  Translate the original once, commit the result as `src/game/*.s`, and edit it there with `BBC:` comments, not counted Python patches.
  Link the C64 program into one 64 KB picture (an ld65 MEMORY area `$0000-$FFFF` with `fill = yes`, segments with `start =` in address order), cut the disc files with
  `dd bs=256 skip= count=`, assemble `bbc/loader.s` with a committed `loaderparams.inc` and `bootscript.inc`, and write the `.ssd` with
  `bbc/dfs.py OUT.ssd --title T --boot 2 NAME=PATH@LOAD[@EXEC] ...` (Iridis Alpha).

## Open items

- Galaforce 2: the later-level HUD bug.  (Not recorded in that port's notes yet.)
- A fast loader for the C64 kit: move Imogen's (drive code, C64 side, the streaming LZ and its packer `tools/lz.py`) into `c64/` and `pack/`, keeping the KERNAL fallback.
- The `c642bbc` template should take the shape in "Repo shape for a c64-on-bbc port": a plain Makefile with no `tools/make_disc.py`, `build_logic.py` or stand-ins, and no `upstream/`.
- The `bbc2c64` template should follow Stryker's Run's Makefile: the whole build in ca65 / ld65 and `$(RAD_D64)`, data a script made once committed as `.inc` in `src/`, no
  `tools/make_d64.py`, stand-ins or simulator smoke test, `make test` running the VICE checks, and no `bbc/` folder for the original.
- BBC SOUND / ENVELOPE on the SID: `c64/bbcsnd.s` (ca65) serves Tutankhamen and Block Blitz.  Imogen's `src/c64/sound.asm` is a second, different driver (beebasm,
  OSWORD 7/8 entry, four channels, envelopes set at run time, the SID's attack timed from the BBC's, a SID shadow for `sidlog`).  Bringing those into `bbcsnd.s` would
  change how both type-ins sound, so it waits for a port that needs them; a beebasm port can't `.include` the ca65 file as it is.
- A template layout for multi-machine ports (one game file, a small interface per machine), from Tutankhamen.
- The site-entry procedure (see `RELEASE-CHECKLIST.md`, section 4).
