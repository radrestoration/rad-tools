; SPDX-License-Identifier: GPL-3.0-only
; A self-unpacking PRG: a BASIC line, this stub and an LZ4 blob (bbc/lz4pack.py -o).  RUN moves the blob to the top of memory, unpacks it
; to SFX_DEST and jumps to SFX_RUN with the machine as BASIC's SYS leaves it ($01 = $37, interrupts on).  A port packs its linked PRG with it
; so that the 1541 has fewer blocks to send (the KERNAL's load takes about a second for 2 or 3 blocks).
;
;   ca65 -D SFX_DEST=$0801 -D SFX_RUN=$080D --bin-include-dir build -o build/sfx.o $(RAD_TOOLS)/c64/sfx.s
;   ld65 -C $(RAD_TOOLS)/c64/sfx.cfg -o build/game.prg build/sfx.o
;
; The blob is build/sfx.lz4 and its sizes build/sfx.inc (from the -I / --bin-include-dir):
;   lz4pack.py -o build/sfx.lz4 --skip 2 --inc build/sfx.inc build/game-raw.prg       (--skip 2: the PRG's load address)
; The blob is unpacked where it lies, at the top of memory, ending at $FE00: the .assert checks that the output never catches up with it
; (lz4pack.py's LZ_AHEAD is how far the output can run ahead of the input).  The unpacker sits at $FE00 (RAM under the KERNAL) and the last
; steps at $02A7 while it runs; it uses the zero page $22-$2A and $FB-$FE (BASIC's and free).
; In all, about 3 seconds for 28K packed into 43K.
        .include "sfx.inc"
.ifndef SFX_DEST
SFX_DEST = $0801
.endif
.ifndef SFX_RUN
        .error "sfx.s: define SFX_RUN (the unpacked program's entry)"
.endif
LZSRC = $FB
LZDST = $FD
LZEND = $22
LZMP  = $24
LZLEN = $26
LZOFF = $28
LZTOK = $2A
UNPACK = $FE00                  ; the unpacker's home while it runs
LAST   = $02A7                  ; the last steps' (free RAM)
TOP    = UNPACK                 ; the blob ends here
NPAGES = (LZ_PACKED + 255) / 256

.segment "LOADADDR"
        .word $0801
.segment "CODE"
        .word @end
        .word 1
        .byte $9E, "2061", 0    ; 1 SYS 2061
@end:   .word 0
        sei
        lda #$34                ; RAM everywhere (the blob runs through $D000-$DFFF)
        sta $01
        ldx #0                  ; (two pages: a little of what follows it too)
:       lda unpack_load,x
        sta UNPACK,x
        lda unpack_load+256,x
        sta UNPACK+256,x
        inx
        bne :-
        ldx #last_end - last - 1
:       lda last,x
        sta LAST,x
        dex
        bpl :-
        ; the blob to end at TOP, a page at a time from its end down (whole pages: up to 255 bytes before it go along, below its new start)
        lda #<(blob_end - NPAGES * 256)
        sta LZSRC
        lda #>(blob_end - NPAGES * 256)
        clc
        adc #NPAGES - 1
        sta LZSRC+1
        lda #<(TOP - NPAGES * 256)
        sta LZDST
        lda #>(TOP - NPAGES * 256) + NPAGES - 1
        sta LZDST+1
        ldx #NPAGES
@pg:    ldy #255
:       lda (LZSRC),y
        sta (LZDST),y
        dey
        cpy #255
        bne :-
        dec LZSRC+1
        dec LZDST+1
        dex
        bne @pg
        lda #<(TOP - (blob_end - blob))
        sta LZDST
        lda #>(TOP - (blob_end - blob))
        sta LZDST+1
        ; LZDST is the blob's new start; unpack it
        lda LZDST
        sta LZSRC
        lda LZDST+1
        sta LZSRC+1
        lda #<SFX_DEST
        sta LZDST
        lda #>SFX_DEST
        sta LZDST+1
        jmp LAST

last:                           ; (runs at LAST)
        jsr UNPACK
        lda #$37
        sta $01
        cli
        jmp SFX_RUN
last_end:

unpack_load:
        .org UNPACK                     ; (runs there)
unpack: .include "lz4unpack.inc"
unpack_end:
        .reloc
        .assert unpack_end - unpack <= $1FA, error, "sfx.s: the unpacker is too big for $FE00-$FFF9"
        .assert last_end - last <= $59, error, "sfx.s: the last steps are too big for $02A7-$02FF"

blob:   .incbin "sfx.lz4"
blob_end:
        .assert SFX_DEST + LZ_AHEAD + 2 <= TOP - (blob_end - blob), error, "sfx.s: the output would catch up with the blob: too big to pack this way"
        .assert blob_end - blob = LZ_PACKED, error, "sfx.s: sfx.inc is not sfx.lz4's"
        .assert TOP - blob_end >= 256, error, "sfx.s: the blob's move needs it to move up at least a page"
        .assert SFX_DEST + LZ_RAW <= UNPACK, error, "sfx.s: the program would unpack over the unpacker"
