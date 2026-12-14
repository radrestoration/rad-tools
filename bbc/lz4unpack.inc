; SPDX-License-Identifier: GPL-3.0-only
; LZ4 block decompressor (the blobs bbc/lz4pack.py writes): LZSRC -> blob (2-byte block length, then the block), LZDST -> destination.
; Used by loader.s's UNPACK step, and included by a port that unpacks for itself (Altered Beast's attract sequence).
;
; Before including, define the zero page words LZSRC, LZDST, LZEND, LZMP, LZLEN, LZOFF and the byte LZTOK.  The code starts where it is included
; (no label of its own): put a label just before the .include and JSR to it, or fall into it.  It ends with RTS.  LZSRC and LZDST are left just past
; the blob and the output.  Optional: a macro HOOK, run before each token (Altered Beast checks for a new frame there); without one, nothing is run.
.ifndef LZ4_UNPACK_INC
LZ4_UNPACK_INC = 1
.macro LZ4_INC16 v
        inc v
        bne :+
        inc v+1
:
.endmacro
.macro LZ4_HOOK
.if .definedmacro(HOOK)
        HOOK
.endif
.endmacro
.endif
        ldy #0
        lda (LZSRC),y
        sta LZEND
        iny
        lda (LZSRC),y
        sta LZEND+1
        clc                     ; LZSRC += 2; LZEND += LZSRC
        lda LZSRC
        adc #2
        sta LZSRC
        bcc :+
        inc LZSRC+1
:       clc
        lda LZEND
        adc LZSRC
        sta LZEND
        lda LZEND+1
        adc LZSRC+1
        sta LZEND+1
@tok:   LZ4_HOOK
        ldy #0
        lda (LZSRC),y
        sta LZTOK
        LZ4_INC16 LZSRC
        lsr a
        lsr a
        lsr a
        lsr a
        sta LZLEN
        lda #0
        sta LZLEN+1
        lda LZLEN
        cmp #15
        bne @lits
@ext:   ldy #0
        lda (LZSRC),y
        tax
        LZ4_INC16 LZSRC
        txa
        clc
        adc LZLEN
        sta LZLEN
        bcc :+
        inc LZLEN+1
:       cpx #255
        beq @ext
@lits:  lda LZLEN
        ora LZLEN+1
        beq @after
@lc:    ldy #0
        lda (LZSRC),y
        sta (LZDST),y
        LZ4_INC16 LZSRC
        LZ4_INC16 LZDST
        lda LZLEN
        bne :+
        dec LZLEN+1
:       dec LZLEN
        lda LZLEN
        ora LZLEN+1
        bne @lc
@after: lda LZSRC
        cmp LZEND
        bne @more
        lda LZSRC+1
        cmp LZEND+1
        beq @done
@more:  ldy #0
        lda (LZSRC),y
        sta LZOFF
        LZ4_INC16 LZSRC
        lda (LZSRC),y
        sta LZOFF+1
        LZ4_INC16 LZSRC
        sec                     ; LZMP = LZDST - offset
        lda LZDST
        sbc LZOFF
        sta LZMP
        lda LZDST+1
        sbc LZOFF+1
        sta LZMP+1
        lda LZTOK
        and #15
        clc
        adc #4
        sta LZLEN
        lda #0
        sta LZLEN+1
        lda LZTOK
        and #15
        cmp #15
        bne @mc
@mext:  ldy #0
        lda (LZSRC),y
        tax
        LZ4_INC16 LZSRC
        txa
        clc
        adc LZLEN
        sta LZLEN
        bcc :+
        inc LZLEN+1
:       cpx #255
        beq @mext
@mc:    ldy #0
        lda (LZMP),y
        sta (LZDST),y
        LZ4_INC16 LZMP
        LZ4_INC16 LZDST
        lda LZLEN
        bne :+
        dec LZLEN+1
:       dec LZLEN
        lda LZLEN
        ora LZLEN+1
        bne @mc
        jmp @tok
@done:  rts
