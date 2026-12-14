; SPDX-License-Identifier: GPL-3.0-only
; The C64's chips as a block of RAM on the BBC (the layout is c64.py CHIP_OFFSETS: tests/test_c64_on_bbc.py checks they agree).  The translated logic writes the
; VIC-II (sprite positions, colours, pointers), SID and CIA registers here; the port's renderer reads the sprite registers, its sound code reads the SID.
;   CHIPS_BLOCK name      reserves the block (in the segment you are in) and defines name_LEN
CHIP_LEN         = 102
CHIP_VIC         = $00        ; VIC-II: $00-$2E (x/y pairs, MSBs, enable, colours $25-$2E)
CHIP_SID         = $30        ; SID: 25 registers
CHIP_CIA1        = $4A
CHIP_CIA1ICR     = $57
CHIP_CIA1CRA     = $58
CHIP_CIA1CRB     = $59
CHIP_BANK        = $5A        ; CIA 2 port A (the VIC bank)
CHIP_CIA2ICR     = $5B
CHIP_CIA2CRA     = $5C
CHIP_CIA2CRB     = $5D
CHIP_SPRITE0     = $5E        ; the sprite pointers
.macro CHIPS_BLOCK name
name:  .res CHIP_LEN
.endmacro
