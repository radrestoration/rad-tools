; SPDX-License-Identifier: GPL-3.0-only
; Shared BBC Master disc loader (ca65): runs a step list, each step one of
;   0  OSCLI    a command string ended by CR follows (*LOAD, *SRLOAD, *RUN ...)
;   1  UNPACK   src(2) dst(2) bank(1): an LZ4 block (2-byte length, then the block) to RAM, or into sideways bank `bank` (0 = main RAM)
;   2  START    the end: page START_BANK in (if any) and jump to START
;   3  SHADOW   copy the picture just loaded at $3000-$7FFF into the shadow screen RAM (the Master's ACCCON X)
;   4  CALL     addr(2) bank(1): page the bank in, JSR addr, page the old bank back (the loader's own pointer is kept)
; bbc/disc.py (Disc.loader) writes the step list and the parameters below as `loaderparams.inc` and the linker config, assembles
; this file and puts the result on the disc.  From the Altered Beast loader (steps 0-2, LZ4) and Populous's (3, 4).
;
; loaderparams.inc defines:  ORG (where it runs), START, START_BANK (0 = none), BUF (a page used by SHADOW), ZP (a block of 15 bytes of
; zero page), and the options CHECK (refuse a machine that is not a Master), MODE (a VDU mode to select, 0 = none), CURSOR_OFF,
; HAVE_HELLO, LOSTFLAG (an address that gets a 0, 0 = none), HAVE_UNPACK, HAVE_SHADOW, HAVE_CALL, and the macro LOADER_TEXTS (the strings).
.setcpu "6502"
.include "loaderparams.inc"
OSBYTE    = $FFF4
OSCLI     = $FFF7
OSASCI    = $FFE3
OSWRCH    = $FFEE
ROMSEL    = $FE30
ROMSEL_SH = $F4
ACCCON    = $FE34
SRC   = ZP + 0
DST   = ZP + 2
END   = ZP + 4
MP    = ZP + 6
LEN   = ZP + 8
TOK   = ZP + 10
OFF   = ZP + 11                 ; 2 bytes
PTR   = ZP + 13                 ; step pointer
CALLV = ZP + 15                 ; the address a CALL step jumps to

.if CHECK
        lda #0                  ; OSBYTE 0, X=1: OS version; Master 128 = 3, Master Compact = 5
        ldx #1
        jsr OSBYTE
        cpx #3
        beq ok
        cpx #5
        beq ok
        ldx #0
:       lda nomaster,x
        beq :+
        jsr OSASCI
        inx
        bne :-
:       rts
ok:
.endif
.if LOSTFLAG
        lda #0
        sta LOSTFLAG
.endif
.if MODE
        lda #22
        jsr OSWRCH
        lda #MODE
        jsr OSWRCH
.endif
.if CURSOR_OFF
        ldx #0                  ; VDU 23,1,0;0;0;0; : the text cursor off
:       lda cursoroff,x
        jsr OSWRCH
        inx
        cpx #10
        bne :-
.endif
.if HAVE_HELLO
        ldx #0
:       lda hello,x
        beq :+
        jsr OSASCI
        inx
        bne :-
:
.endif
        lda #<script
        sta PTR
        lda #>script
        sta PTR+1
step:   ldy #0
        lda (PTR),y
        beq do_cli              ; 0 = *command (CR-terminated string follows)
.if HAVE_UNPACK
        cmp #1
        beq do_unpack
.endif
.if HAVE_SHADOW
        cmp #3
        beq do_shadow
.endif
.if HAVE_CALL
        cmp #4
        beq do_call
.endif
.if START_BANK
        lda #START_BANK         ; 2 = done: page the game's bank in (the OS copy of the ROM latch is $F4) and start
        sta ROMSEL_SH
        sta ROMSEL
.endif
        jmp START
do_cli: clc                     ; X/Y -> the string
        lda PTR
        adc #1
        tax
        lda PTR+1
        adc #0
        tay
        jsr OSCLI
        ldy #1                  ; step past the CR
:       lda (PTR),y
        iny
        cmp #13
        bne :-
        tya
adv:    clc                     ; PTR += A
        adc PTR
        sta PTR
        bcc step
        inc PTR+1
        bne step

.if HAVE_UNPACK
do_unpack:
        ldy #1
        lda (PTR),y
        sta SRC
        iny
        lda (PTR),y
        sta SRC+1
        iny
        lda (PTR),y
        sta DST
        iny
        lda (PTR),y
        sta DST+1
        iny
        lda (PTR),y             ; bank (0 = main RAM)
        beq :+
        sta ROMSEL_SH
        sta ROMSEL
:       jsr unpack
        lda #6
        jmp adv
.endif

.if HAVE_CALL
do_call:
        ldy #1
        lda (PTR),y
        sta CALLV
        iny
        lda (PTR),y
        sta CALLV+1
        iny
        lda (PTR),y
        sta TOK                 ; the bank
        lda ROMSEL_SH           ; (the called code may use the same zero page: keep the step pointer and the old bank)
        pha
        lda PTR
        pha
        lda PTR+1
        pha
        lda TOK
        sta ROMSEL_SH
        sta ROMSEL
        jsr callit
        pla
        sta PTR+1
        pla
        sta PTR
        pla
        sta ROMSEL_SH
        sta ROMSEL
        lda #4
        jmp adv
callit: jmp (CALLV)
.endif

.if HAVE_SHADOW
; main $3000-$7FFF -> the shadow screen, one page at a time through BUF
do_shadow:
        lda #0
        sta SRC
        lda #$30
        sta SRC+1
cpage:  ldy #0
:       lda (SRC),y
        sta BUF,y
        iny
        bne :-
        php
        sei
        lda ACCCON
        ora #$04                ; X: $3000-$7FFF is the shadow RAM
        sta ACCCON
:       lda BUF,y
        sta (SRC),y
        iny
        bne :-
        lda ACCCON
        and #$FB
        sta ACCCON
        plp
        inc SRC+1
        lda SRC+1
        cmp #$80
        bne cpage
        lda #1
        jmp adv
.endif

.if HAVE_UNPACK
; ---- LZ4 block decompressor: SRC -> blob (2-byte block length, block), DST -> destination ----
.macro INC16 v
        inc v
        bne :+
        inc v+1
:
.endmacro
unpack: ldy #0
        lda (SRC),y
        sta END
        iny
        lda (SRC),y
        sta END+1
        clc                     ; SRC += 2; END += SRC
        lda SRC
        adc #2
        sta SRC
        bcc :+
        inc SRC+1
:       clc
        lda END
        adc SRC
        sta END
        lda END+1
        adc SRC+1
        sta END+1
@tok:   ldy #0
        lda (SRC),y
        sta TOK
        INC16 SRC
        lsr a
        lsr a
        lsr a
        lsr a
        sta LEN
        lda #0
        sta LEN+1
        lda LEN
        cmp #15
        bne @lits
@ext:   ldy #0
        lda (SRC),y
        tax
        INC16 SRC
        txa
        clc
        adc LEN
        sta LEN
        bcc :+
        inc LEN+1
:       cpx #255
        beq @ext
@lits:  lda LEN
        ora LEN+1
        beq @after
@lc:    ldy #0
        lda (SRC),y
        sta (DST),y
        INC16 SRC
        INC16 DST
        lda LEN
        bne :+
        dec LEN+1
:       dec LEN
        lda LEN
        ora LEN+1
        bne @lc
@after: lda SRC
        cmp END
        bne @more
        lda SRC+1
        cmp END+1
        beq @done
@more:  ldy #0
        lda (SRC),y
        sta OFF
        INC16 SRC
        lda (SRC),y
        sta OFF+1
        INC16 SRC
        sec                     ; MP = DST - offset
        lda DST
        sbc OFF
        sta MP
        lda DST+1
        sbc OFF+1
        sta MP+1
        lda TOK
        and #15
        clc
        adc #4
        sta LEN
        lda #0
        sta LEN+1
        lda TOK
        and #15
        cmp #15
        bne @mc
@mext:  ldy #0
        lda (SRC),y
        tax
        INC16 SRC
        txa
        clc
        adc LEN
        sta LEN
        bcc :+
        inc LEN+1
:       cpx #255
        beq @mext
@mc:    ldy #0
        lda (MP),y
        sta (DST),y
        INC16 MP
        INC16 DST
        lda LEN
        bne :+
        dec LEN+1
:       dec LEN
        lda LEN
        ora LEN+1
        bne @mc
        jmp @tok
@done:  rts
.endif

.if CURSOR_OFF
cursoroff: .byte 23,1,0,0,0,0,0,0,0,0
.endif
LOADER_TEXTS
script:
.include "bootscript.inc"
