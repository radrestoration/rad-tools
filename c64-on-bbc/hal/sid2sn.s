; SPDX-License-Identifier: GPL-3.0-only
; SID -> SN76489, once per 50 Hz tick (from the Alien 3 BBC port).  The translated C64 music player writes its registers to the stand-in SID (chips.inc: SID
; in the chip block); this turns the 25 registers into SN writes: a small envelope model per voice (attack / decay / sustain / release from the SID's rate
; registers), the SID frequency normalised into a table lookup for the SN period, three tone voices, and the SID's noise voice on the SN's noise channel.
;
; Wants (the port defines them before including this file):
;   SID                   the stand-in SID's address (from c64.retarget_chips)
;   r_nlo, r_nhi, r_atk, r_dec, r_att    the tables (snd.py tables(): include "sndtabs.inc" first)
;   (r_szp, r_pzp: 4 bytes each are reserved at the end of this file for the port's wrapper, which swaps the player's zero page around the call)
; Entry: the port's `r_snd_tick` calls the player (MPLAYER), then falls through into the code below (the first instruction is `lda #15`); r_silence stops all
; four channels and resets the model.  r_snd_out writes A to the sound chip (keeps X) through the system VIA.
    lda #15
    sta r_natt                     ; loudest noise voice so far: none
    lda SID+$18
    and #15
    tax
    lda r_att,x
    sta r_master
    ldx #2
@voice:
    stx r_v
    ldy r_regs,x                   ; Y = this voice's registers
    ; ---- envelope
    lda SID+4,y
    and #1
    beq @release
    cmp r_gate,x
    beq @held
    lda #1                         ; gate went on: attack
    sta r_stage,x
@held:
    lda #1
    sta r_gate,x
    lda r_stage,x
    cmp #1
    bne @decay
    lda SID+5,y
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda r_level,x
    clc
    adc r_atk,y
    bcc @set
    lda #2
    sta r_stage,x
    lda #255
    bne @set
@decay:
    lda SID+6,y                    ; sustain level
    and #$F0
    sta r_sus
    lsr a
    lsr a
    lsr a
    lsr a
    ora r_sus
    sta r_sus
    lda SID+5,y
    and #15
    tay
    lda r_level,x
    sec
    sbc r_dec,y
    bcc :+
    cmp r_sus
    bcs @set
:   lda r_sus
    jmp @set
@release:
    sta r_gate,x                   ; (0)
    sta r_stage,x
    lda SID+6,y
    and #15
    tay
    lda r_level,x
    sec
    sbc r_dec,y
    bcs @set
    lda #0
@set:
    sta r_level,x
    ; ---- attenuation 0 (loud) .. 15 (off)
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda r_att,y
    clc
    adc r_master
    cmp #15
    bcc :+
    lda #15
:   sta r_a
    ldy r_regs,x
    lda SID+4,y
    and #$08                       ; test bit: silent
    bne @off
    lda SID+4,y
    bmi @noise
    and #$70
    beq @off
    ; ---- tone: SID frequency -> SN period
    lda SID+0,y
    sta r_f
    lda SID+1,y
    sta r_f+1
    ora r_f
    beq @off
    ldx #8                         ; places to shift the table value right
:   lda r_f+1
    bmi @norm
    asl r_f
    rol r_f+1
    dex
    bne :-
@off:                              ; (also: too low to matter)
    ldx r_v
    lda #15
    jmp @vol
@noise:
    lda r_a
    cmp r_natt
    bcs @off
    sta r_natt
    lda SID+1,y                    ; pitch of the noise: one of the SN's three rates
    ldy #$E4
    cmp #$40
    bcs :+
    iny
    cmp #$10
    bcs :+
    iny
:   sty r_nctl
    jmp @off
@norm:
    and #$7F
    tay
    lda r_nlo,y
    sta r_f
    lda r_nhi,y
    sta r_f+1
:   lsr r_f+1                      ; X = 1..8 places
    ror r_f
    dex
    bne :-
    lda r_f                        ; round
    adc #0
    sta r_f
    bcc :+
    inc r_f+1
:   lda r_f+1                      ; 10 bits: go up an octave until it fits
    cmp #4
    bcc :+
    lsr r_f+1
    ror r_f
    jmp :-
:   ldx r_v
    lda r_f
    cmp r_plo,x
    bne @per
    lda r_f+1
    cmp r_phi,x
    beq @same
@per:
    lda r_f
    sta r_plo,x
    and #15
    ora r_tone,x
    jsr r_snd_out
    lda r_f+1
    sta r_phi,x
    sta r_t3
    lda r_f
    .repeat 4
    lsr r_t3
    ror a
    .endrepeat
    jsr r_snd_out
@same:
    lda r_a
@vol:                              ; A = attenuation for tone channel X
    cmp r_vol,x
    beq @next
    sta r_vol,x
    ora r_volc,x
    jsr r_snd_out
@next:
    dex
    bmi :+
    jmp @voice
:   lda r_natt
    cmp #15
    beq :+                         ; keep the noise control (writing it restarts the shift register)
    lda r_nctl
    cmp r_ncur
    beq :+
    sta r_ncur
    jsr r_snd_out
:   lda r_natt
    cmp r_nvol
    beq :+
    sta r_nvol
    ora #$F0
    jsr r_snd_out
:   rts

r_snd_out:                         ; A to the sound chip; keeps X
    ldy #$FF
    sty $FE43
    sta $FE4F
    lda #$00                       ; write enable low for 8 us
    sta $FE40
    ldy #3
:   dey
    bne :-
    lda #$08
    sta $FE40
    lda #$7F                       ; port A as the keyboard wants it
    sta $FE43
    rts

r_silence:                         ; all four channels off, envelopes at rest
    ldx #r_sndclr_end - r_sndclr - 1
    lda #0
:   sta r_sndclr,x
    dex
    bpl :-
    sta r_nctl
    sta r_ncur
    lda #15
    sta r_vol
    sta r_vol+1
    sta r_vol+2
    sta r_nvol
    lda #$9F
    jsr r_snd_out
    lda #$BF
    jsr r_snd_out
    lda #$DF
    jsr r_snd_out
    lda #$FF
    jmp r_snd_out

r_regs:  .byte 0, 7, 14
r_tone:  .byte $80, $A0, $C0
r_volc:  .byte $90, $B0, $D0
r_sndclr:
r_gate:  .res 3
r_stage: .res 3
r_level: .res 3
r_plo:   .res 3
r_phi:   .res 3
r_sndclr_end:
r_vol:   .res 3
r_nvol:  .res 1
r_nctl:  .res 1
r_ncur:  .res 1
r_natt:  .res 1
r_master: .res 1
r_v:     .res 1
r_a:     .res 1
r_sus:   .res 1
r_f:     .res 2
r_t3:    .res 1
r_szp:   .res 4
r_pzp:   .res 4
