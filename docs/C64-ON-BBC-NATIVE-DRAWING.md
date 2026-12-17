# Drawing a C64 game natively on a BBC Master: the Iridis Alpha plan

A worked example, not carried out.  The Iridis Alpha BBC port (radrestoration/IridisAlpha) ran the C64 code with a software renderer
and stopped at about 3 pictures a second; this was the plan to replace its drawing (Dec 16, 2026).  The port was then retired (Dec 17)
because another BBC port of the game is under way elsewhere.  The method fits any C64 scroller with a few strips that move and a
dozen sprites: CRTC regions with their own start addresses, columns written into the slot the next row vacates, shapes converted
when a level loads, and erase and redraw by region.  The cycle figures are estimates; stage 0 was to measure them.

## Why

The port ran the C64 game as is, with a software renderer redrawing the C64 screen
(characters, colour RAM and 8 multiplexed sprites) into MODE 2. That tops out at
about 3 pictures a second in play, and sprites flicker over the moving landscape.
Tuning will not get it near playable: a full redraw costs about 340 ms.

The plan keeps the game's logic and replaces the drawing: the planets scroll by
the CRTC, sprites are drawn straight to the screen from shapes converted ahead of
time, and only what changes is drawn.

## How the C64 game draws (main play)

- 25 rows of 40 multicolour characters (4 x 8 pixels each, so 160 x 200), the same
  horizontal resolution as MODE 2.
- **Upper planet:** rows 7-10, four rows of characters copied from the planet's
  four texture layers (each about 990 characters long) by `DrawPlanetSurfaces`.
  Fine scroll is $D016; the coarse scroll moves the texture pointers.
- **Lower planet:** rows 12-15, the same texture mirrored: written right to left,
  rows in reverse order, character code ORed with $C0 (the charset's mirrored
  copies). It scrolls the other way.
- **Sky:** rows 0-6, 11 and 16-18 are black apart from the stars.
- **Status panel:** rows 19-24, text and energy bars; changes are small (digits,
  bars, colours).
- **Sprites:** sprite 0 is the gilby; sprites 1-6 are the six attack ships of the
  upper planet, then reused for the six of the lower planet by a raster split.
  Shapes are 64 slots at $3000-$3FFF ($C0-$FF), 24 x 21 multicolour (12 x 21
  MODE 2 pixels), some expanded. Enemy shapes are copied in per level.
- **Stars:** sprite 7 moved every few lines, a short horizontal line whose length
  follows the gilby's speed; 15 positions moving in two directions.
- **Collisions:** the game reads $D01F (gilby against landscape) and the
  character codes in screen RAM under the gilby (warp gates, land). Ship
  collisions are its own box tests. Screen RAM stays where it is, so those reads
  keep working.
- Per-planet multicolour registers ($D022/$D023) and colour RAM give the colours;
  flashes and the panel colours change registers, not characters.

## The BBC screen

MODE 2 in shadow RAM, 25 character rows, as now. The CRTC is reprogrammed during
the field (vertical rupture) so the screen is four separate CRTC frames, each
with its own start address:

| Region | C64 rows | Lines | Moves? |
|---|---|---|---|
| Top sky | 0-6 | 56 | no |
| Upper planet band | 7-11 | 40 | scrolls by start address |
| Lower planet band | 12-15 | 32 | scrolls the other way |
| Bottom sky and panel | 16-24 | 72 | no |

Row 11 joins the upper band because it is black: scrolling it costs nothing and
saves a one-row region, whose timing would be tight.

Each CRTC register change has a window as long as the region it applies to (32
lines or more, at least 2 ms), so the writes need not be cycle-exact. A timer
interrupt does the writes; the game's raster handlers, replayed at vsync as now,
run with interrupts enabled so they can't delay it.

Memory, all in the 20K of shadow RAM:

| Use | Bytes |
|---|---|
| Static regions (16 rows) | 10,240 |
| Upper band (5 rows + 80 spare columns) | 3,840 |
| Lower band (4 rows + 80 spare columns) | 3,200 |
| Left over | about 3,200 |

## Scrolling the planets

A band is one stretch of memory. Moving its start address on by one CRTC column
(8 bytes) scrolls it 2 MODE 2 pixels; each row's new column is written into the
slot the next row has just scrolled out of. Every column is also written 80
columns away, so when the start address reaches the end of the spare space it
jumps back with the picture unchanged. That is 2 x 4 or 5 columns of 8 bytes a
step a planet, about 2,000 cycles for both planets.

The columns come from the planet charset converted to MODE 2 bytes with the
planet's colours: 256 characters x 16 bytes is 4 KB a planet, 8 KB for both. It is converted when a level starts and when the level entry
rewrites the charsets, about 0.1 s each time.

The step is 2 MODE 2 pixels (4 C64 pixels). The C64 moves the planets 1 to 20
C64 pixels a frame, so at speed the motion is smooth; when the gilby is nearly
still, the BBC moves in visible 2-pixel steps. A 1-pixel version needs a second,
shifted copy of each band, which does not fit in the 20K.

## Sprites

- **Shapes:** when the game copies a level's shapes into $3000-$3FFF, the runtime
  converts the 64 slots to MODE 2 bytes in two pixel phases (even and odd x),
  trimmed to their used rows and columns. That is up to 17.5 KB, in bank 6
  (today used only for staging at boot). Masks are not stored: a 256-byte table
  turns a byte into its mask while drawing.
- **Drawing:** masked (AND the mask, OR the shape), straight to the screen. In
  the sky the erase is a fill with black; over the bands it restores the bytes
  saved before drawing. The stars are drawn after the erase and before the
  ships, as single bytes.
- **Order:** with one screen (main RAM holds the C64 memory, so there is no
  second screen), each region is erased and redrawn while the beam is in
  another region, in the same way the rupture timer already divides the field.
  That keeps flicker to a sprite that crosses a region edge at the wrong moment.
- **Over the bands:** a sprite over a band is drawn in the band's memory, so it
  must be erased before the band's start address moves and redrawn after.
- **$D01F:** the gilby's rectangle against the planet characters under it, from
  screen RAM and the converted charset; the renderer's current test does this
  already and moves over.

## Cost per picture (2 MHz, 40,000 cycles a field)

| Work | Cycles, estimated |
|---|---|
| Game logic | to measure in stage 0 (the C64 needs well under a frame at 1 MHz) |
| Planet steps | 2,000 a step, 1 to 5 steps |
| 13 sprites, erase and draw | 25,000 to 45,000 (less once shapes are trimmed) |
| Stars | 1,000 |
| Panel changes | 1,000 to 3,000 |

That fits 25 pictures a second (two fields a picture) with room to spare, with the
game logic still running every field as on the C64. 50 a second only fits if
the sprites come in at the low end; I'd try it after stage 3, not plan on it.

## Stages

Each stage ends with `make check`
in beebjit and the same moment of play shot in VICE from mwenge's build.

0. **Measure.** The game's logic cycles a field with drawing off; the rows and
   lines each object uses, from VICE. Check: numbers written in NOTES.md.
1. **Screen and planets.** Rupture into four regions, the planet charset
   converted, both bands drawn and scrolled from the game's own scroll
   variables. The old renderer still draws the static regions and sprites.
   Check: planet rows match VICE at the same moment; b-em by eye for the
   rupture.
2. **Panel and sky.** Static regions drawn once, then only cells the game
   changes (found by hooking the panel routines, with a row compare as a
   fallback). Flashes as palette changes. Check: panel matches VICE.
3. **Sprites and stars.** Shape conversion at level start, masked drawing,
   erase and redraw by region, $D01F. The old renderer is no longer used in
   play. Check: positions match VICE; pictures a second measured (target 25);
   frame-by-frame shots for flicker.
4. **Game events.** Level entry (charset rewrites), deaths, warp gates, the
   progress and game-over screens. Check: each one against VICE.
5. **Other screens.** Title, bonus phase, pause game (Made in France) and the
   high-score table first stay on the old renderer, switched in per screen.
   Then the bonus phase gets the same treatment (it scrolls too); the title if
   it is too slow. Check: each against VICE.
6. **Tidy.** Take out what the old renderer no longer does, update NOTES.md and
   README.md, refresh the disc image.

No ROM content anywhere: all characters and shapes come from the game's own
data, and the 3-pixel text font stays this port's own.

## Risks

- **Rupture with the game's interrupts:** if the replayed C64 handlers can't run
  with interrupts enabled, the CRTC writes come late. Fallback: do the writes
  from inside the replay at fixed points.
- **Sprite time:** if 13 sprites don't fit 25 a second, the ships can be drawn on
  alternate fields (12.5 a second each) with the gilby every picture.
- **Bank 6 space:** if trimmed shapes exceed 16 KB, odd-x shapes are shifted while
  drawing instead of stored (slower, about a third more per sprite).
- **Emulators:** rupture works in beebjit and b-em; it has to be checked on a real
  Master before calling it done.
