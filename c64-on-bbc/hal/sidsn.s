; SPDX-License-Identifier: GPL-3.0-only
; SID -> SN76489, once per 50 Hz frame: SIDSH (the 25 registers the player wrote) and GOFF (gates switched off during the
; frame) in, SN writes out through SN_OUT.  From the PETSCII Robots BBC port, by way of Altered Beast; model: c64-on-bbc/sidsn.py,
; which also writes sidsn.inc (write_tables(dir)).  The fuller of the two converters here: a 16-bit envelope per voice, exact pitch
; (notes under 122 Hz folded up), gates switched off within a frame, per-voice mute (MUS_MUTE) and fade.  sid2sn.s (Alien 3's) is
; the lighter one, for a port whose player writes the stand-in SID directly.
; Wants: SIDSH, GOFF (not with SIDSN_NO_GOFF), SN_OUT (A = byte; keeps X), and sidsn.inc (on the include path: the port's build directory).
;
; A port can set these before the .include (each is optional; with none, the converter is the one Altered Beast uses):
;   SIDSN_GAIN = 1      MUS_GAIN (attenuation steps taken off every voice that is sounding) in place of MUS_MUTE.  Model: Conv(gain).
;   SIDSN_OWN = 1       MT_OWN: channels a sound effect owns this frame (bit n = tone n, bit 3 = noise); the converter leaves them
;                       alone and rewrites them once they are free.  The port sets MT_OWN in SIDSN_FRAME_BEGIN.
;   SIDSN_NO_GOFF = 1   no GOFF: a gate switched off and on within one frame does not restart the note (the model's off=(0, 0, 0)).
; and these macros (.macro ... .endmacro before the .include):
;   SIDSN_FRAME_BEGIN   run at the start of MUS_CONVERT (for example jsr SN_BEGIN, and setting MT_OWN)
;   SIDSN_FRAME_END     ends MUS_CONVERT in place of rts (for example jmp SN_END)
;   SIDSN_STATE_SEG     the segment for the converter's state (default BSS)
;   SIDSN_TEMP_SEG      a segment for its temporaries, MT_* (default: the same as the state)
.pushseg
.if .definedmacro(SIDSN_STATE_SEG)
        SIDSN_STATE_SEG
.else
.segment "BSS"
.endif
MUS_LVL_L: .res 3               ; envelope level (16 bit) per voice
MUS_LVL_H: .res 3
MUS_PH:    .res 3               ; 0 attack, 1 decay, 2 sustain, 3 release
MUS_GATE:  .res 3
MUS_LN_L:  .res 3               ; period last written to the SN (high byte $FF = unknown)
MUS_LN_H:  .res 3
MUS_LA:    .res 3               ; attenuation last written ($FF = unknown)
MUS_CF_L:  .res 3               ; SID frequency last converted ...
MUS_CF_H:  .res 3
MUS_N_L:   .res 3               ; ... and its period
MUS_N_H:   .res 3
MUS_LR:    .res 1
MUS_LNA:   .res 1
.ifdef SIDSN_GAIN
MUS_GAIN:  .res 1               ; attenuation steps taken off (0 = as the model has it)
.else
MUS_MUTE:  .res 1               ; bit n: voice n silenced
.endif
MUS_NATT:  .res 1
MUS_RATE:  .res 1
.if .definedmacro(SIDSN_TEMP_SEG)
        SIDSN_TEMP_SEG
.endif
MT_CTRL:   .res 1
MT_AD:     .res 1
MT_SR:     .res 1
MT_FL:     .res 1
MT_FH:     .res 1
MT_ATT:    .res 1
MT_TG:     .res 1
MT_S:      .res 1
MT_V:      .res 1
.ifdef SIDSN_OWN
MT_OWN:    .res 1               ; channels a sound effect owns: bit n = tone n, bit 3 = noise
.endif
MT_M:      .res 2
MT_Q:      .res 2
MT_P:      .res 2
MT_D:      .res 1
MT_F5:     .res 1
MT_N:      .res 2
.popseg
        .include "sidsn.inc"

MVOFF:  .byte 0, 7, 14
MCH:    .byte $80, $A0, $C0     ; SN latch bytes: tone period
MCA:    .byte $90, $B0, $D0     ;                 attenuation
MBIT:   .byte 1, 2, 4

; reset the converter (new song): all channels unknown, envelopes idle
MUS_RESET:
        ldx #2
        lda #0
:       sta MUS_LVL_L,x
        sta MUS_LVL_H,x
        sta MUS_GATE,x
        sta MUS_CF_L,x
        sta MUS_CF_H,x
        lda #3
        sta MUS_PH,x
        lda #$FF
        sta MUS_LN_H,x
        sta MUS_LA,x
        lda #0
        dex
        bpl :-
        lda #$FF
        sta MUS_LR
        sta MUS_LNA
        rts

; SN period for the SID frequency in MT_FL/MT_FH (non-zero) -> MT_N.  See tools/music_conv.py period().
MC_PERIOD:
        stx MT_V
        lda MT_FL
        sta MT_M
        lda MT_FH
        sta MT_M+1
        ldy #0
:       lda MT_M+1              ; shift F up until bit 15 is set; Y = number of shifts
        bmi @n
        asl MT_M
        rol MT_M+1
        iny
        bne :-
@n:     sty MT_S
        lda MT_M+1
        and #$7F
        tax                     ; index into the reciprocal table
        lda MT_M
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_F5               ; interpolation fraction, 0-7
        sec
        lda MCQ_LO,x
        sbc MCQ_LO+1,x
        sta MT_D
        lda #0
        sta MT_P
        sta MT_P+1
        ldy MT_F5
        beq @pd
@pl:    clc
        lda MT_P
        adc MT_D
        sta MT_P
        bcc :+
        inc MT_P+1
:       dey
        bne @pl
@pd:    lsr MT_P+1              ; (d * fraction) >> 3
        ror MT_P
        lsr MT_P+1
        ror MT_P
        lsr MT_P+1
        ror MT_P
        lda MCQ_LO,x
        sec
        sbc MT_P
        sta MT_Q
        lda MCQ_HI,x
        sbc MT_P+1
        sta MT_Q+1
        lda #8                  ; r = max(4, 8 - s): shifts down to a period of at most 10 bits (lower notes fold up octaves)
        sec
        sbc MT_S
        bcc @r4
        cmp #4
        bcs @rok
@r4:    lda #4
@rok:   tay
        dey                     ; q >> (r - 1) ...
:       lsr MT_Q+1
        ror MT_Q
        dey
        bne :-
        jsr @half               ; ... + 1, >> 1  =  rounded q >> r
        lda MT_N+1
        cmp #4
        bcc @ok
        lsr MT_Q+1              ; over 1023: one more octave up
        ror MT_Q
        jsr @half
@ok:    ldx MT_V
        rts
@half:  lda MT_Q
        clc
        adc #1
        sta MT_N
        lda MT_Q+1
        adc #0
        lsr a
        sta MT_N+1
        ror MT_N
        rts

; envelope step of voice X (MT_AD, MT_SR set up)
MC_ENV:
        lda MT_SR               ; sustain level target (high byte; the low byte is 0)
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_S
        asl a
        asl a
        asl a
        asl a
        ora MT_S
        sta MT_TG
        lda MUS_PH,x
        bne @p1
        lda MT_AD               ; attack
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        lda MUS_LVL_L,x
        clc
        adc MCATK_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        adc MCATK_HI,y
        sta MUS_LVL_H,x
        bcc @x1
        lda #$FF
        sta MUS_LVL_L,x
        sta MUS_LVL_H,x
        lda #1
        sta MUS_PH,x
@x1:    rts
@p1:    cmp #1
        bne @p2
        lda MT_AD               ; decay
        and #15
        tay
        lda MUS_LVL_L,x
        sec
        sbc MCDR_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        sbc MCDR_HI,y
        sta MUS_LVL_H,x
        bcc @settg
        cmp MT_TG
        bcc @settg
        bne @x2
        lda MUS_LVL_L,x
        bne @x2
@settg: lda MT_TG
        sta MUS_LVL_H,x
        lda #0
        sta MUS_LVL_L,x
        lda #2
        sta MUS_PH,x
@x2:    rts
@p2:    cmp #2
        bne @p3
        lda MUS_LVL_H,x         ; sustain: follow the level down if SR was lowered
        cmp MT_TG
        bcc @x3
        bne @clip
        lda MUS_LVL_L,x
        beq @x3
@clip:  lda MT_TG
        sta MUS_LVL_H,x
        lda #0
        sta MUS_LVL_L,x
@x3:    rts
@p3:    lda MT_SR               ; release
        and #15
        tay
        lda MUS_LVL_L,x
        sec
        sbc MCDR_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        sbc MCDR_HI,y
        sta MUS_LVL_H,x
        bcs @x4
        lda #0
        sta MUS_LVL_L,x
        sta MUS_LVL_H,x
@x4:    rts

; one frame of conversion: SIDSH -> SN writes
MUS_CONVERT:
.if .definedmacro(SIDSN_FRAME_BEGIN)
        SIDSN_FRAME_BEGIN
.endif
        lda #15
        sta MUS_NATT
        ldx #0
@voice: ldy MVOFF,x
        lda SIDSH,y
        sta MT_FL
        lda SIDSH+1,y
        sta MT_FH
        lda SIDSH+4,y
        sta MT_CTRL
        lda SIDSH+5,y
        sta MT_AD
        lda SIDSH+6,y
        sta MT_SR
        lda MT_CTRL             ; gate edges restart the envelope
        and #1
        cmp MUS_GATE,x
        beq @ng
        sta MUS_GATE,x
        lda MUS_GATE,x
        beq @rel
        lda #0
        beq @ph
@rel:   lda #3
@ph:    sta MUS_PH,x
@ng:
.ifndef SIDSN_NO_GOFF
        lda MUS_GATE,x          ; gate off and on again within the frame: the note restarts
        beq @ng2
        ldy MVOFF,x
        lda GOFF,y
        beq @ng2
        lda #0
        sta MUS_PH,x
.endif
@ng2:   jsr MC_ENV
        lda MT_CTRL             ; attenuation from the level; silent without a waveform or a frequency
        and #$F0
        beq @off
        lda MT_FL
        ora MT_FH
        beq @off
        ldy #0
:       lda MUS_LVL_H,x
        cmp MCTHR,y
        bcs @got
        iny
        cpy #15
        bne :-
@got:   sty MT_ATT
        bcs @gt                 ; (always: the carry is set here)
@off:   lda #15
        sta MT_ATT
.ifdef SIDSN_GAIN
@gt:    lda MT_ATT              ; louder by MUS_GAIN (a silent voice stays silent)
        cmp #15
        beq @gd
        sec
        sbc MUS_GAIN
        bcs :+
        lda #0
:       sta MT_ATT
.else
@gt:    lda MBIT,x              ; muted from the keyboard (the test program)
        and MUS_MUTE
        beq @gd
        lda #15
        sta MT_ATT
.endif
@gd:    lda MT_CTRL
        bpl @tone
        ldy #0                  ; Y = 1: this noise voice goes through the low-pass filter (a low thump on the C64, not hiss)
        lda SIDSH+23
        and MBIT,x
        beq :+
        lda SIDSH+24
        and #$10
        beq :+
        iny
:       lda MT_ATT              ; noise waveform: the noise channel takes it, the louder voice wins
        cpy #0
        beq @nf
        cmp #15
        beq @nf
        clc
        adc #MC_FILT_ATT
        cmp #15
        bcc @nf
        lda #14
@nf:    cmp MUS_NATT
        bcs @nn
        sta MUS_NATT
        cpy #0
        bne @r2
        lda MT_FH
        bmi @r0
        cmp #$40
        bcs @r1
@r2:    lda #2
        bne @rs
@r1:    lda #1
        bne @rs
@r0:    lda #0
@rs:    sta MUS_RATE
@nn:    lda #15
        sta MT_ATT
@tone:
.ifdef SIDSN_OWN
        lda MBIT,x              ; this tone channel belongs to a sound effect: leave it, forget what we wrote
        and MT_OWN
        beq @mine
        lda #$FF
        sta MUS_LA,x
        sta MUS_LN_H,x
        bne @next
@mine:
.endif
        lda MT_ATT
        cmp #15
        beq @att
        lda MT_FL               ; period, converted again only when the frequency changed
        cmp MUS_CF_L,x
        bne @conv
        lda MT_FH
        cmp MUS_CF_H,x
        beq @have
@conv:  jsr MC_PERIOD
        lda MT_FL
        sta MUS_CF_L,x
        lda MT_FH
        sta MUS_CF_H,x
        lda MT_N
        sta MUS_N_L,x
        lda MT_N+1
        sta MUS_N_H,x
@have:  lda MUS_N_L,x
        cmp MUS_LN_L,x
        bne @wn
        lda MUS_N_H,x
        cmp MUS_LN_H,x
        beq @att
@wn:    lda MUS_N_L,x
        sta MUS_LN_L,x
        and #15
        ora MCH,x
        jsr SN_OUT
        lda MUS_N_L,x
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_S
        lda MUS_N_H,x
        sta MUS_LN_H,x
        asl a
        asl a
        asl a
        asl a
        ora MT_S
        jsr SN_OUT
@att:   lda MT_ATT
        cmp MUS_LA,x
        beq @next
        sta MUS_LA,x
        ora MCA,x
        jsr SN_OUT
@next:  inx
        cpx #3
        beq :+
        jmp @voice
.ifdef SIDSN_OWN
:       lda MT_OWN              ; the noise channel
        and #8
        bne @ninv
        lda MUS_NATT
.else
:       lda MUS_NATT            ; the noise channel
.endif
        cmp #15
        beq @na
        lda MUS_RATE
        cmp MUS_LR
        beq @na
        sta MUS_LR
        ora #$E4                ; white noise, shift rate 0-2
        jsr SN_OUT
@na:    lda MUS_NATT
        cmp MUS_LNA
        beq @end
        sta MUS_LNA
        ora #$F0
        jsr SN_OUT
.ifdef SIDSN_OWN
        jmp @end
@ninv:  lda #$FF                ; a sound effect has the noise channel: forget what we wrote
        sta MUS_LNA
        sta MUS_LR
.endif
@end:
.ifndef SIDSN_NO_GOFF
        lda #0                  ; the gate-off marks are for one frame
        sta GOFF
        sta GOFF+7
        sta GOFF+14
.endif
.if .definedmacro(SIDSN_FRAME_END)
        SIDSN_FRAME_END
.else
        rts
.endif
