; SPDX-License-Identifier: GPL-3.0-only
; PAL / NTSC for a game written for a 50 Hz machine (the BBC's): detect the video standard, and pace the game at 50 ticks a second on a 60 Hz machine by letting every
; 6th frame not count.  One copy of what Galaforce 1 and 2, Stryker's Run, Glider and CrazeeRider each wrote (from Galaforce 2's detect_ntsc and tick skip).
;
;   c64_detect_ntsc     once at start-up (not inside an interrupt handler that the raster compare drives): watches the raster for about 5 frames; a PAL machine's counts
;                       past line 271 (to 311), an NTSC one's stops at 262.  c64_ntsc = $80 on NTSC, 0 on PAL.  Uses A, X, Y.
;   c64_frame_counts    once per frame, from the frame interrupt: carry set if this frame is a 50 Hz tick, clear on the skipped one (NTSC only).  Uses A.
;   c64_ncnt            the skip counter (reset it with c64_timing_reset when a game restarts)
; Include once; the symbols are exported for linking with ld65, or .include this file into the same unit.
; A port that keeps the two variables where it has them (in zero page, say) defines C64_TIMING_VARS = 1 and c64_ntsc / c64_ncnt as its own before the .include.
.export c64_ntsc, c64_ncnt, c64_detect_ntsc, c64_frame_counts, c64_timing_reset
.ifndef C64_TIMING_VARS
.segment "BSS"
c64_ntsc: .res 1
c64_ncnt: .res 1
.endif
.segment "CODE"
c64_detect_ntsc:
    ldx #0
    stx c64_ntsc
    ldy #$30                ; (about 5 frames)
@o: ldx #0
@l: lda $D011
    bpl @lo                 ; raster line < 256
    lda $D012
    cmp #$10                ; a line >= 272: only PAL has them
    bcs @pal
@lo:
    dex
    bne @l
    dey
    bne @o
    lda #$80                ; none seen in about 4 frames: NTSC
    sta c64_ntsc
@pal:
    rts

c64_frame_counts:
    lda c64_ntsc
    bpl @tick               ; PAL: every frame counts
    inc c64_ncnt
    lda c64_ncnt
    cmp #6
    bcc @tick
    lda #0
    sta c64_ncnt
    clc                     ; the 6th: not a tick
    rts
@tick:
    sec
    rts

c64_timing_reset:
    lda #0
    sta c64_ncnt
    rts
