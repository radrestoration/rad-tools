; 3-pixel-wide glyphs for text on MODE 2, where a C64 character is 4 pixels wide: hand-drawn for the Iridis Alpha BBC port (Dec 2026).
; No ROM font (BBC or C64) is used.  Halving a C64 hires font to 4-pixel cells blurs it; these stay readable and cost nothing per frame.
;
; narrow3_map: C64 screen code $00-$3F (@, A-Z, space, punctuation, 0-9) -> glyph number, 0 for none.  A port with text at other codes
; (its own charset) adds entries.  narrow3_glyphs: 8 bytes a glyph, top line first, in the C64 multicolour layout: 2 bits a pixel, the
; left pixel in bits 7-6; %11 is ink, %00 paper, and the fourth pixel (bits 1-0) is always paper, the gap between letters.
; Packed C64 labels (6 letters in 4 cells) do not fit: shorten them (Iridis: ENERGY -> ENRG).
narrow3_map:
    .byte 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
    .byte 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 0, 0, 0, 0, 0
    .byte 0, 27, 28, 0, 0, 0, 0, 29, 30, 31, 0, 32, 33, 34, 35, 36
    .byte 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 0, 0, 0, 49
narrow3_glyphs:
    .byte $00, $00, $00, $00, $00, $00, $00, $00   ; 0
    .byte $30, $CC, $CC, $FC, $CC, $CC, $CC, $CC   ; 1
    .byte $F0, $CC, $CC, $F0, $CC, $CC, $CC, $F0   ; 2
    .byte $3C, $C0, $C0, $C0, $C0, $C0, $C0, $3C   ; 3
    .byte $F0, $CC, $CC, $CC, $CC, $CC, $CC, $F0   ; 4
    .byte $FC, $C0, $C0, $F0, $C0, $C0, $C0, $FC   ; 5
    .byte $FC, $C0, $C0, $F0, $C0, $C0, $C0, $C0   ; 6
    .byte $3C, $C0, $C0, $C0, $CC, $CC, $CC, $3C   ; 7
    .byte $CC, $CC, $CC, $FC, $CC, $CC, $CC, $CC   ; 8
    .byte $FC, $30, $30, $30, $30, $30, $30, $FC   ; 9
    .byte $0C, $0C, $0C, $0C, $0C, $0C, $CC, $30   ; 10
    .byte $CC, $CC, $CC, $F0, $CC, $CC, $CC, $CC   ; 11
    .byte $C0, $C0, $C0, $C0, $C0, $C0, $C0, $FC   ; 12
    .byte $CC, $FC, $FC, $CC, $CC, $CC, $CC, $CC   ; 13
    .byte $F0, $CC, $CC, $CC, $CC, $CC, $CC, $CC   ; 14
    .byte $30, $CC, $CC, $CC, $CC, $CC, $CC, $30   ; 15
    .byte $F0, $CC, $CC, $F0, $C0, $C0, $C0, $C0   ; 16
    .byte $30, $CC, $CC, $CC, $CC, $CC, $F0, $3C   ; 17
    .byte $F0, $CC, $CC, $F0, $CC, $CC, $CC, $CC   ; 18
    .byte $3C, $C0, $C0, $30, $0C, $0C, $0C, $F0   ; 19
    .byte $FC, $30, $30, $30, $30, $30, $30, $30   ; 20
    .byte $CC, $CC, $CC, $CC, $CC, $CC, $CC, $FC   ; 21
    .byte $CC, $CC, $CC, $CC, $CC, $CC, $30, $30   ; 22
    .byte $CC, $CC, $CC, $CC, $CC, $FC, $FC, $CC   ; 23
    .byte $CC, $CC, $CC, $30, $30, $CC, $CC, $CC   ; 24
    .byte $CC, $CC, $CC, $30, $30, $30, $30, $30   ; 25
    .byte $FC, $0C, $0C, $30, $30, $C0, $C0, $FC   ; 26
    .byte $30, $30, $30, $30, $30, $00, $30, $30   ; 27
    .byte $CC, $CC, $00, $00, $00, $00, $00, $00   ; 28
    .byte $30, $30, $00, $00, $00, $00, $00, $00   ; 29
    .byte $0C, $30, $C0, $C0, $C0, $C0, $30, $0C   ; 30
    .byte $C0, $30, $0C, $0C, $0C, $0C, $30, $C0   ; 31
    .byte $30, $30, $30, $FC, $FC, $30, $30, $30   ; 32
    .byte $00, $00, $00, $00, $00, $00, $30, $C0   ; 33
    .byte $00, $00, $00, $FC, $FC, $00, $00, $00   ; 34
    .byte $00, $00, $00, $00, $00, $00, $30, $30   ; 35
    .byte $0C, $0C, $30, $30, $C0, $C0, $C0, $C0   ; 36
    .byte $FC, $CC, $CC, $CC, $CC, $CC, $CC, $FC   ; 37
    .byte $30, $F0, $30, $30, $30, $30, $30, $FC   ; 38
    .byte $FC, $0C, $0C, $FC, $C0, $C0, $C0, $FC   ; 39
    .byte $FC, $0C, $0C, $3C, $0C, $0C, $0C, $FC   ; 40
    .byte $CC, $CC, $CC, $FC, $0C, $0C, $0C, $0C   ; 41
    .byte $FC, $C0, $C0, $FC, $0C, $0C, $0C, $FC   ; 42
    .byte $FC, $C0, $C0, $FC, $CC, $CC, $CC, $FC   ; 43
    .byte $FC, $0C, $0C, $0C, $0C, $0C, $0C, $0C   ; 44
    .byte $FC, $CC, $CC, $FC, $CC, $CC, $CC, $FC   ; 45
    .byte $FC, $CC, $CC, $FC, $0C, $0C, $0C, $FC   ; 46
    .byte $00, $30, $30, $00, $00, $30, $30, $00   ; 47
    .byte $00, $30, $30, $00, $00, $30, $30, $C0   ; 48
    .byte $30, $CC, $0C, $0C, $30, $30, $00, $00   ; 49
