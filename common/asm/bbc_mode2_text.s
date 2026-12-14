; SPDX-License-Identifier: GPL-3.0-only
; Text on a BBC MODE 2 shadow screen with the port's own font, no OS text (from the Populous BBC port; the font is the port's: tools/font.py there).
; A character cell is 2 byte columns x 8 lines = 16 bytes: byte column 0 at the cell's address, column 1 eight bytes on.
;   set_colour    A = a colour 0..7 (physical, as MODE 2 shows it): tcol for it.  Keeps X, Y.
;   put_char      the character in A at cell (tx, ty) in the colour byte tcol, then tx + 1.  Keeps X and Y.
;   put_str       the zero-terminated string at A (low) / X (high), from the cell (tx, ty)
; The port provides (include path: -I <its src>): `defs.inc` with SCREEN (the screen's start address in shadow RAM, 640 bytes a character row) and ACCCON ($FE34); and from
; its own data: font_data (8 bytes a glyph from ' ' for 64 glyphs: 3 pixel bits a row, bit 2 the left pixel), pm0 / pm1 (256 bytes each: a glyph row's bits -> the left /
; right byte of the cell).  Zero page: tx ty tcol gp dp dq sx sy sa (10 bytes).
.include "defs.inc"
.import font_data, pm0, pm1
.export put_char, put_str, set_colour, rowlo, rowhi
.exportzp tx, ty, tcol

.segment "ZEROPAGE"
tx:     .res 1                      ; the cell: 0..39, 0..31
ty:     .res 1
tcol:   .res 1                      ; both pixels of a byte in the colour: see tools/font.py colour_byte
gp:     .res 2
dp:     .res 2
dq:     .res 2
sx:     .res 1
sy:     .res 1
sa:     .res 1

.segment "CODE"
; A = a colour 0..7 (physical, as MODE 2 shows it): tcol for it
set_colour:
    stx sx
    tax
    lda coltab,x
    sta tcol
    ldx sx
    rts

; the string at (A = low, X = high) up to a zero byte
put_str:
    sta gp
    stx gp+1
    sty sy
    ldy #0
:   lda (gp),y
    beq :+
    sty sa
    jsr put_char
    ldy sa
    iny
    bne :-
:   ldy sy
    rts

put_char:
    stx sx
    sty sy
    sec
    sbc #32
    cmp #64
    bcc :+
    lda #0                          ; not in the font: a space
:   sta gp                          ; glyph address = font_data + 8 * A
    lda #0
    sta gp+1
    asl gp
    rol gp+1
    asl gp
    rol gp+1
    asl gp
    rol gp+1
    clc
    lda gp
    adc #<font_data
    sta gp
    lda gp+1
    adc #>font_data
    sta gp+1
    lda tx                          ; screen address = SCREEN + 640 * ty + 16 * tx
    sta dp
    lda #0
    sta dp+1
    asl dp
    rol dp+1
    asl dp
    rol dp+1
    asl dp
    rol dp+1
    asl dp
    rol dp+1
    ldx ty
    clc
    lda dp
    adc rowlo,x
    sta dp
    lda dp+1
    adc rowhi,x
    sta dp+1
    clc
    lda dp
    adc #8
    sta dq
    lda dp+1
    adc #0
    sta dq+1
    php
    sei
    lda ACCCON
    ora #4
    sta ACCCON                      ; the shadow screen over $3000-$7FFF (only the zero page and the sideways ROM are used meanwhile)
    ldy #7
:   lda (gp),y
    tax
    lda pm0,x
    and tcol
    sta (dp),y
    lda pm1,x
    and tcol
    sta (dq),y
    dey
    bpl :-
    lda ACCCON
    and #$FB
    sta ACCCON
    plp
    inc tx
    ldx sx
    ldy sy
    rts

.segment "RODATA"
; MODE 2 colour bytes for 0..7 (black, red, green, yellow, blue, magenta, cyan, white)
coltab: .byte $00,$03,$0C,$0F,$30,$33,$3C,$3F
rowlo:  .repeat 32, r
        .byte <(SCREEN + r * 640)
        .endrepeat
rowhi:  .repeat 32, r
        .byte >(SCREEN + r * 640)
        .endrepeat
