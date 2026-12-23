; SPDX-License-Identifier: GPL-3.0-only
; Proportional text on a BBC MODE 2 shadow screen with the port's own font, no OS text (from the Populous BBC port, whose
; tools/font.py makes the font).  Positions are in pixels across (0..159) and character rows down (8 lines each).
;   set_colour    A = a colour 0..7 (physical, as MODE 2 shows it): tcol for it.  Keeps X, Y.
;   put_char      the character in A at pixel tx of character row ty in the colour byte tcol, then tx moves past it and its
;                 1-pixel gap.  Every column it covers, the gap's too, is set on all 8 lines (the rest black), so text drawn over
;                 text of the same width replaces it.  Keeps X and Y.
;   put_str       the zero-terminated string at A (low) / X (high), from (tx, ty)
;   str_width     A = the pixel width (glyphs and gaps) of the zero-terminated string at A (low) / X (high), for centring
; The port provides (include path: -I <its src>): `defs.inc` with SCREEN (the screen's start address in shadow RAM, 640 bytes a
; character row) and ACCCON ($FE34); and from its own data: font_w (64 glyph widths in pixels, from ' '), font_off (64 offsets into
; font_cols), font_cols (a byte per pixel column of every glyph, bit r = line r; at most 256 bytes).
; Zero page: tx ty tcol gp dp dq sx sy sa (10 bytes).
.include "defs.inc"
.import font_w, font_off, font_cols
.export put_char, put_str, set_colour, str_width, rowlo, rowhi
.exportzp tx, ty, tcol

.segment "ZEROPAGE"
tx:     .res 1                      ; pixel 0..159
ty:     .res 1                      ; character row 0..31
tcol:   .res 1                      ; both pixels of a byte in the colour
gp:     .res 2                      ; put_str: the string; put_char: (gp) the glyph's next column, gp+1 the columns left
dp:     .res 2                      ; the screen byte column being drawn
dq:     .res 2                      ; the pixel's mask, and its colour bits
sx:     .res 1
sy:     .res 1
sa:     .res 1

.segment "CODE"
set_colour:
    stx sx
    tax
    lda coltab,x
    sta tcol
    ldx sx
    rts

put_str:
    sta gp
    stx gp+1
    tya                             ; (Y kept)
    pha
    ldy #0
:   lda (gp),y
    beq :+
    tax
    tya                             ; (put_char uses gp, sa and sy)
    pha
    lda gp
    pha
    lda gp+1
    pha
    txa
    jsr put_char
    pla
    sta gp+1
    pla
    sta gp
    pla
    tay
    iny
    bne :-
:   pla
    tay
    rts

str_width:
    sta gp
    stx gp+1
    sty sy
    ldy #0
    lda #0
    sta sa
:   lda (gp),y
    beq :++
    sec
    sbc #32
    cmp #64
    bcc :+
    lda #0
:   tax
    lda font_w,x
    sec                             ; (+ the gap)
    adc sa
    sta sa
    iny
    bne :--
:   lda sa
    ldy sy
    ldx gp+1
    rts

put_char:
    stx sx
    sty sy
    sec
    sbc #32
    cmp #64
    bcc :+
    lda #0                          ; not in the font: a space
:   tax
    lda font_off,x
    sta gp                          ; gp = the glyph's first column in font_cols
    lda font_w,x
    sta gp+1                        ; gp+1 = its columns, then the gap's
    inc gp+1
    lda tx                          ; dp = SCREEN + 640 * ty + 8 * (tx >> 1)
    lsr
    sta dp
    lda #0
    sta dp+1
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
    php
    sei
    lda ACCCON
    ora #4
    sta ACCCON                      ; the shadow screen over $3000-$7FFF (only the zero page and the sideways ROM are used meanwhile)
pc_col:
    lda tx                          ; the pixel's half of the byte: the left (bits $AA) when tx is even
    and #1
    tax
    lda pmask,x
    sta dq
    and tcol
    sta dq+1
    ldx gp
    lda #0
    dec gp+1                        ; (the last column is the gap)
    beq :+
    lda font_cols,x
:   sta sa
    ldy #0
pc_line:
    lsr sa
    lda (dp),y
    and dq                          ; this pixel off (v xor (v and mask)), then on in the colour if the glyph has it
    eor (dp),y
    bcc :+
    ora dq+1
:   sta (dp),y
    iny
    cpy #8
    bne pc_line
    inc gp
    lda tx                          ; the next pixel: from an odd one on to the next byte column
    inc tx
    and #1
    beq :+
    lda dp
    clc
    adc #8
    sta dp
    bcc :+
    inc dp+1
:   lda gp+1
    bne pc_col
    lda ACCCON
    and #$FB
    sta ACCCON
    plp
    ldx sx
    ldy sy
    rts

.segment "RODATA"
; MODE 2 colour bytes for 0..7 (black, red, green, yellow, blue, magenta, cyan, white)
coltab: .byte $00,$03,$0C,$0F,$30,$33,$3C,$3F
pmask:  .byte $AA,$55               ; the left and the right pixel of a byte
rowlo:  .repeat 32, r
        .byte <(SCREEN + r * 640)
        .endrepeat
rowhi:  .repeat 32, r
        .byte >(SCREEN + r * 640)
        .endrepeat
