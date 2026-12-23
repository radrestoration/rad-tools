; SPDX-License-Identifier: GPL-3.0-only
; Shared BBC Master disc loader (ca65): runs a step list, each step one of
;   0  OSCLI    a command string ended by CR follows (*LOAD, *SRLOAD, *RUN ...)
;   1  UNPACK   src(2) dst(2) bank(1): an LZ4 block (2-byte length, then the block) to RAM, or into sideways bank `bank` (0 = main RAM)
;   2  START    the end: page START_BANK in (if any) and jump to START
;   3  SHADOW   copy the picture just loaded at $3000-$7FFF into the shadow screen RAM (the Master's ACCCON X)
;   4  CALL     addr(2) bank(1): page the bank in, JSR addr, page the old bank back (the loader's own pointer is kept)
;   5  VDU      n(1), then n bytes to OSWRCH (a palette, a window, text ...)
; bbc/disc.py (Disc.loader) writes the step list and the parameters below as `loaderparams.inc` and the linker config, assembles
; this file and puts the result on the disc.  From the Altered Beast loader (steps 0-2, LZ4) and Populous's (3, 4).
;
; loaderparams.inc defines:  ORG (where it runs), START, START_BANK (0 = none), BUF (a page used by SHADOW), ZP (a block of 15 bytes of
; zero page), and the options CHECK (refuse a machine that is not a Master), MODE (a VDU mode to select, 0 = none), NO_INTERLACE (*TV 0,1 before the mode change), CURSOR_KEYS (*FX4,1: no copy cursor), CURSOR_OFF,
; HAVE_HELLO, LOSTFLAG (an address that gets a 0, 0 = none), HAVE_UNPACK, HAVE_SHADOW, HAVE_CALL, HAVE_VDU, and the macro LOADER_TEXTS (the strings).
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
.if CURSOR_KEYS
        lda #4                  ; *FX4,1: the cursor keys give codes 136-139, so they do not start the MOS's copy cursor on the loading screen
        ldx #1
        jsr OSBYTE
.endif
.if MODE
.if NO_INTERLACE
        lda #144                ; *TV 0,1: interlace off (it takes effect at the mode change below), so one-line detail does not twitter
        ldx #0
        ldy #1
        jsr OSBYTE
.endif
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
.if HAVE_VDU
        cmp #5
        bne :+
        jmp do_vdu              ; (a jump: the steps' code can be out of a branch's reach)
:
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
        cli                     ; interrupts on: the OS calls before this can leave them off, and OSRDCH (a title waiting for a key) gets no key without them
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

.if HAVE_VDU
do_vdu: iny                     ; Y = 1: the count
        lda (PTR),y
        sta LEN
:       iny
        lda (PTR),y
        sty TOK
        jsr OSWRCH
        ldy TOK
        dec LEN
        bne :-
        iny
        tya
        jmp adv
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
; ---- LZ4 block decompressor: SRC -> blob (2-byte block length, block), DST -> destination (lz4unpack.inc) ----
LZSRC = SRC
LZDST = DST
LZEND = END
LZMP  = MP
LZLEN = LEN
LZTOK = TOK
LZOFF = OFF
unpack:
.include "lz4unpack.inc"
.endif

.if CURSOR_OFF
cursoroff: .byte 23,1,0,0,0,0,0,0,0,0
.endif
LOADER_TEXTS
script:
.include "bootscript.inc"
