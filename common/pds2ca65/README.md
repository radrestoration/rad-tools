# pds2ca65

Translates **PDS** (P.D.Systems "PDS" 6502 cross assembler, PC, c.1985-89) source to **ca65**, so Michael J Archer's published C64 sources
(Alien 3, Altered Beast: github.com/milkeybabes) can be assembled and reused. Built for those two corpora; written from the sources themselves,
not from PDS documentation (we have none). Anything inferred rather than proven is marked **[inferred]**.

    pds2ca65.py [-I dir]... [-o outdir] [--unit NAME] [--strict] file.PDS...
    pds_link.py  UNIT.s [-D NAME=val]... [--image mem.bin]

`--unit NAME` writes `NAME.s` (includes the translated files in the order given: PDS projects are sequences of files) and `NAME.cfg`.
`pds_link.py` runs ca65 (`-i`, ignore case) + ld65 and prints every ORG block as `load address / run address / size`, optionally as a 64 KB image.
ca65/ld65: `$CC65_HOME/bin` or `~/retro/emulators/cc65/bin` or PATH. `python3 -I tests/test_pds2ca65.py` runs the unit tests (14, all pass).

## What it handles
| PDS | ca65 |
|---|---|
| `&FF` `$FF` `%101` `"A"` | `$FF` `$FF` `%101` `'A'` |
| unary `<x` / `>x` | `>x` / `<x` -- **swapped**: PDS `>` is the low byte (START.PDS: `LDA #>RAS_IRQ : STA $314`) |
| binary `&` `!` `~` `=` `<>` | `&` `\|` `^` (xor **[inferred]** from `EOR #GS~-GS`) `=` `<>` |
| `IF A=1 ! A=3`, `UNTIL ..` | each side of a top-level `&`/`!` is parenthesised (ca65 binds `\|` tighter than `=`) |
| `!NAME` local labels | `@NAME` (same scope rule: ends at the next normal label); `!0`, `!5` too |
| `NAME EQU e` / `NAME = e` | `NAME = e` / `NAME .set e` (re-assignable) |
| `ORG a` / `ORG a,b` | new segment `S_<file>_<line>` + `.org`; symbols `ORG_<seg>` (run) and `LOAD_<seg>` (stored-at, for `a,b`) |
| `DB DW DL DH DS HEX` | `.byte .word` (DL/DH = low/high byte of each item) `.res` `.byte`; `DB`/`#imm` values wrap to a byte (`DB -8`) unless `--strict` |
| `MACRO`/`ENDM`, `@1..@9`, `@1 DO` (label from a parameter) | `.macro` with `_p1..`; macro names found by pre-scanning every file |
| `DO`..`UNTIL c` | `.repeat 1024` guarded by a "done" flag (ca65 has no while) |
| `REPEAT n` | repeats the **next line** n times **[inferred]**: every use is `REPEAT 4 / LSR A` |
| `QUERY` | needs `-D NAME=value` on the ca65 command line (pds_link `-D`) |
| `INCLUDE` / `INCBIN` | `.include` of the translated file / `.incbin` of the real file (`\` separators, any case, relative to the source) |
| column-0 macro calls (`TILE1 0,0`), labels named like mnemonics (`SEC`), variables named `X` `Y` `A` | detected / renamed (`SEC_`, `_X`) |
| old-format sources (Altered Beast) | CR-only lines, NULs, binary header, stale editor text before a `F0F1..F9` ruler line, `0x93` end marker: stripped |
| `SEND END LIST LISTOPT SKIP FREE` | comments (PDS monitor / listing directives; `FREE` semantics **[inferred]**: space report) |

## Evidence it is right
- **Alien 3** `0.PDS`..`7.PDS` (+ MACROS C64 VARS BLOCK REST MAPCODE PLOTX PLOTY MUSIC PDS) assemble as one unit with **0 errors and no unresolved
  symbols**, apart from 6 `INCBIN`s the upstream repo does not contain (`THROW/TUMBLE/TURN .SPR/.REV`).
  The 31 KB main code block matches the shipped C64 binaries (`DEMO/`, `MAKEUP/`) in **92%** of its 16-byte windows (85% over all blocks, dummy
  stand-ins for the missing sprites included); the first ~20 differing ranges I inspected were data tables and load addresses
  (`DB 10,10,10` against `02 04 0A`, `$EF00` against `$F280`), i.e. the shipped binaries come from a slightly different source/config, not
  encoding differences. I did not inspect every range.
- **Altered Beast** `X0..X5` + `LEVEL1..5` + `ENEMYn` assemble with 0 errors (no binaries exist to compare); the intro `X0..X5` also.
- Standalone files that fail do so only for symbols that live in other files.

## Known gaps / to verify
- **Operator precedence** is assumed ca65's, **except** unary `<`/`>`, which take the whole rest of the expression (`>WACKER-1` = low byte of `(WACKER-1)`).
  This was wrong at first (they bound to the next primary only): Altered Beast's `SPRITECOPY` dispatches through `RTS` using tables built that way, and the wrong high byte
  sent it $100 bytes off, so the man's sprites were built from the wrong pieces. Found by looking at the picture, not by the assembler; the default byte-wrapping of `DB`/`#`
  had been hiding the symptom (`#<X+$500` overflowing a byte). With `--strict` the remaining range errors are all negative literals (`DB -8`).
- **`DT`/`DEFM` text** is emitted as plain ASCII; PDS may convert it (screen codes? high bit?). Unverified. Warned on every use.
- `DO`..`UNTIL` is capped at 1024 iterations. A macro-defined label used before its macro is defined is not supported (same as PDS, presumably).
- ca65 chooses zero page vs absolute by what it knows at that point; PDS resolved forward references in a later pass. Matches so far (byte compare above).
- Not handled: `.BAK`/`.COL` editor copies (ignore them), PC-side utilities in `UTILS/` that target the PDS host.
