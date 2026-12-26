; SPDX-License-Identifier: GPL-3.0-only
; bbcsnd.s - the BBC's SOUND and ENVELOPE on the SID, for BBC-to-C64 ports (BASIC type-ins above all).  From the Tutankhamen port; Block Blitz
; was the second to use it.  ca65: .include it (the Makefile passes -I $(RAD_TOOLS)/c64), it is not a separate object.
;
; BBC channels 1 and 2 (square tones) are SID voices 1 and 2 (pulse, 50%); channel 0 (noise) is voice 3 (noise).  Each channel has a queue of 16 notes
; (the BBC's holds 4 and SOUND waits when it is full; Tutankhamen's closing tune queues 10).  A note is amplitude (-15..0 fixed, or envelope 1-n),
; pitch (BBC units: 53 middle C, 4 a semitone) and duration (twentieths of a second).  snd_cs runs once a centisecond (twice per 50 Hz tick) and steps
; the envelopes as the MOS does: pitch sections, then attack / decay / sustain / release in amplitude units 0-126 (SN76489 volume = amplitude / 8).
; The SID has no per-voice volume, so the amplitude is the voice's sustain level: lowering it lets the envelope fall to it, raising it re-gates the voice.
;
;   snd_init         once
;   snd_sound        snd_ch (BBC channel byte: &10 = flush, low 2 bits the channel), snd_amp, snd_pitch, snd_dur
;   snd_flush_all    *FX 15: every queue emptied, every voice silent
;   snd_flush        X = channel: that queue emptied and the voice silent                      } assembled only when the port refers to
;   snd_flush1       SOUND &0011,0,0,0: channel 1 emptied and silent (Block Blitz)              } them before this file is included
;   snd_cs           from the interrupt, once per centisecond
;   snd_mute         nonzero = sound off (*FX 210,1)
;   snd_wave         channel 0's SID waveform: $80 noise (the default); a port whose tune uses three tone channels and no noise (Castle Quest's
;                    title music) writes $40 here and puts the BBC's channel 3 on channel 0: a pulse voice with the tone pitches.  Write $80
;                    back after (snd_init leaves it)
;
; The port supplies:
;   is_ntsc          bit 7 set on NTSC (the C64 ports use rad-tools c64/timing.s: is_ntsc = c64_ntsc)
;   snd_envtab       its envelopes, 16 bytes each, envelope 1 first: one BBC_ENVELOPE line per ENVELOPE statement of the original (the macro is
;                    defined here, so put the table after the .include; right after it, in RODATA, it lands where the driver's own table was)
;   pitch_pal_lo/hi, pitch_ntsc_lo/hi   the SID frequency for each BBC pitch 0-255: .include "bbcsnd_pitch.inc" (c64/bbcsnd.py makes it)
; Uses ZEROPAGE (7 bytes), BSS (213 bytes), RODATA and CODE.

; ENVELOPE N,T,PI1,PI2,PI3,PN1,PN2,PN3,AA,AD,AS,AR,ALA,ALD as the listing has it (signed values as written): 16 bytes of snd_envtab
.macro BBC_ENVELOPE n, t, pi1, pi2, pi3, pn1, pn2, pn3, aa, ad, as, ar, ala, ald
        .assert * = snd_envtab + ((n) - 1) * 16, error, "BBC_ENVELOPE: list the envelopes in order, 1 first, right after snd_envtab"
        .byte <(t), <(pi1), <(pi2), <(pi3), <(pn1), <(pn2), <(pn3), <(aa), <(ad), <(as), <(ar), <(ala), <(ald)
        .byte ((pn1) <> 0 .and (pi1) <> 0) .or ((pn2) <> 0 .and (pi2) <> 0) .or ((pn3) <> 0 .and (pi3) <> 0), 0, 0   ; has-pitch, spare
.endmacro

.segment "ZEROPAGE"
snd_ch:     .res 1
snd_amp:    .res 1
snd_pitch:  .res 1
snd_dur:    .res 1
snd_t:      .res 1
snd_d:      .res 1
snd_e:      .res 1              ; envelope table offset during env_step

.segment "BSS"
snd_mute:   .res 1
qa:         .res 48
qp:         .res 48
qd:         .res 48
qhead:      .res 3
qcount:     .res 3
s_active:   .res 3
s_rel:      .res 3              ; past its duration (envelope release)
s_env:      .res 3              ; 0 fixed amplitude, else envelope offset + 1
s_amp:      .res 3
s_pitch:    .res 3
s_durlo:    .res 3
s_durhi:    .res 3
s_step:     .res 3
s_phase:    .res 3
s_psec:     .res 3
s_pcnt:     .res 3
s_vol:      .res 3              ; the level last given to the SID (0-15)

.segment "RODATA"
qbase:      .byte 0, 16, 32
voff:       .byte 14, 0, 7      ; SID register offset of BBC channel 0, 1, 2
wave:       .byte $80, $40, $40 ; noise, pulse, pulse (channel 0: see snd_wave)
snd_wave = wave
noise_hi:   .byte $50, $28, $14 ; BBC noise "high", "medium", "low"
; snd_envtab (the port's): T, PI1-3, PN1-3, AA, AD, AS, AR, ALA, ALD, has-pitch, 2 spare
E_T = 0
E_PI = 1
E_PN = 4
E_AA = 7
E_AD = 8
E_AS = 9
E_AR = 10
E_ALA = 11
E_ALD = 12
E_HASP = 13

.segment "CODE"
snd_init:
        ldx #$18
        lda #0
:       sta $D400,x
        dex
        bpl :-
        lda #$08
        sta $D403
        sta $D40A
        sta $D411               ; (voice 3 too, for snd_wave)
        lda #$0F
        sta $D418
        ldx #2
:       lda #0
        sta qcount,x
        sta qhead,x
        sta s_active,x
        sta s_vol,x
        dex
        bpl :-
        sta snd_mute
        rts

snd_sound:
        lda snd_ch
        and #3
        tax
        sei
        lda snd_ch
        and #$10
        beq @q
        jsr flush_ch
@q:     lda qcount,x
        cmp #16
        bcs @out
        clc
        adc qhead,x
        and #15
        ora qbase,x
        tay
        lda snd_amp
        sta qa,y
        lda snd_pitch
        sta qp,y
        lda snd_dur
        sta qd,y
        inc qcount,x
@out:   cli
        rts

.ifref snd_flush1
snd_flush1:
        sei
        ldx #1
        jsr flush_ch
        cli
        rts
.endif

.ifref snd_flush
snd_flush:                      ; X = channel
        sei
        jsr flush_ch
        cli
        rts
.endif

snd_flush_all:
        sei
        ldx #2
:       jsr flush_ch
        dex
        bpl :-
        cli
        rts

flush_ch:                       ; X = channel
        lda #0
        sta qcount,x
        sta s_active,x
        jmp voice_off

voice_off:
        ldy voff,x
        lda wave,x
        sta $D404,y
        lda #0
        sta s_vol,x
        rts

snd_cs:
        lda snd_mute
        beq :+
        lda #0
        .byte $2C
:       lda #$0F
        sta $D418
        ldx #2
@ch:    jsr chan
        dex
        bpl @ch
        rts

chan:
        lda s_active,x
        beq @next
        lda s_rel,x
        beq @run
        lda qcount,x            ; in its release: a waiting note takes over
        beq @run
        bne @start
@next:  lda qcount,x
        bne @start
        rts
@start: jmp start_note
@run:   lda s_rel,x
        bne @env
        lda s_durlo,x           ; the note's duration
        bne :+
        dec s_durhi,x
:       dec s_durlo,x
        lda s_durlo,x
        ora s_durhi,x
        bne @env
        lda s_env,x
        bne @rel
        lda #0                  ; a fixed-amplitude note just stops
        sta s_active,x
        jmp voice_off
@rel:   lda #1
        sta s_rel,x
        lda #3
        sta s_phase,x
@env:   lda s_env,x
        beq @done
        dec s_step,x
        bne @done
        jmp env_step
@done:  rts

start_note:
        lda qhead,x
        ora qbase,x
        tay
        lda qhead,x
        clc
        adc #1
        and #15
        sta qhead,x
        dec qcount,x
        lda qp,y
        sta s_pitch,x
        lda qd,y                ; duration * 5 centiseconds
        sta s_durlo,x
        lda #0
        sta s_durhi,x
        sta s_rel,x
        sta s_phase,x
        sta s_psec,x
        sta s_pcnt,x
        sta s_amp,x
        asl s_durlo,x
        rol s_durhi,x
        asl s_durlo,x
        rol s_durhi,x
        lda s_durlo,x
        clc
        adc qd,y
        sta s_durlo,x
        bcc :+
        inc s_durhi,x
:       lda #1
        sta s_active,x
        sta s_step,x
        lda #0
        sta s_vol,x             ; so the first level gates the voice
        lda qa,y
        beq @fixed
        bmi @fixed
        sec                     ; envelope n: table offset (n-1)*16, kept + 1
        sbc #1
        asl a
        asl a
        asl a
        asl a
        clc
        adc #1
        sta s_env,x
        jmp set_freq            ; the first envelope step comes on the next centisecond
@fixed: eor #$FF                ; -amp
        clc
        adc #1
        and #$0F
        pha
        lda #0
        sta s_env,x
        jsr set_freq
        pla
        jmp set_vol

; one envelope step for channel X
env_step:
        lda s_env,x
        sec
        sbc #1
        tay                     ; Y = envelope table offset
        lda snd_envtab+E_T,y
        and #$7F
        sta s_step,x
        ; pitch
        lda snd_envtab+E_HASP,y
        beq @amp
        lda s_psec,x
        cmp #3
        bcs @amp
        sty snd_e
        clc
        adc snd_e
        tay
        lda s_pitch,x
        clc
        adc snd_envtab+E_PI,y
        sta s_pitch,x
        inc s_pcnt,x
        lda s_pcnt,x
        cmp snd_envtab+E_PN,y
        bcc @pdone
        lda #0
        sta s_pcnt,x
        inc s_psec,x
        ldy snd_e
        lda s_psec,x
        cmp #3
        bcc @pdone
        lda snd_envtab+E_T,y
        bmi @pdone
        lda #0
        sta s_psec,x
@pdone: ldy snd_e
        jsr set_freq
        ldy snd_e
@amp:   lda s_phase,x
        beq @att
        cmp #1
        beq @dec
        cmp #2
        beq @sus
        lda snd_envtab+E_AR,y   ; release
        jsr amp_add
        bne @out
        lda #0                  ; reached 0: the note is over
        sta s_active,x
        jmp voice_off
@att:   lda snd_envtab+E_AA,y
        jsr amp_add
        cmp snd_envtab+E_ALA,y
        bcc @out
        lda snd_envtab+E_ALA,y
        sta s_amp,x
        lda #1
        sta s_phase,x
        bne @out
@dec:   lda snd_envtab+E_AD,y
        beq @out
        bmi @dneg
        jsr amp_add
        cmp snd_envtab+E_ALD,y
        bcc @out
        bcs @dend
@dneg:  jsr amp_add
        cmp snd_envtab+E_ALD,y
        beq @dend
        bcs @out
@dend:  lda snd_envtab+E_ALD,y
        sta s_amp,x
        lda #2
        sta s_phase,x
        bne @out
@sus:   lda snd_envtab+E_AS,y
        jsr amp_add
@out:   lda s_amp,x
        lsr a
        lsr a
        lsr a
        jmp set_vol

; s_amp,x += A (signed), kept in 0..126; returns the new amplitude in A (Z set when 0)
amp_add:
        sta snd_d
        lda s_amp,x
        clc
        adc snd_d
        bit snd_d
        bmi @neg
        bcs @top
        cmp #127
        bcc @ok
@top:   lda #126
        bne @ok
@neg:   bcs @ok
        lda #0
@ok:    sta s_amp,x
        rts

; the SID frequency for channel X's pitch (channel 0: the noise rate)
set_freq:
        ldy voff,x
        cpx #0
        bne @tone
        bit wave                ; channel 0 made a tone voice (snd_wave $40)?
        bvs @tone
        lda s_pitch,x
        and #3
        cmp #3
        beq @link
        sty snd_t
        tay
        lda noise_hi,y
        ldy snd_t
        sta $D401,y
        lda #0
        sta $D400,y
        rts
@link:  lda $D400               ; "linked to channel 1": its frequency
        sta $D400,y
        lda $D401
        sta $D401,y
        rts
@tone:  sty snd_t
        lda s_pitch,x
        tay
        bit is_ntsc
        bmi @ntsc
        lda pitch_pal_lo,y
        sta snd_d
        lda pitch_pal_hi,y
        bne @put
@ntsc:  lda pitch_ntsc_lo,y
        sta snd_d
        lda pitch_ntsc_hi,y
@put:   ldy snd_t
        sta $D401,y
        lda snd_d
        sta $D400,y
        rts

; channel X's level := A (0-15)
set_vol:
        cmp s_vol,x
        beq @out
        ldy voff,x
        cmp #0
        bne :+
        sta s_vol,x
        lda wave,x
        sta $D404,y             ; gate off
@out:   rts
:       pha
        asl a
        asl a
        asl a
        asl a
        sta $D406,y             ; sustain = level, release fast
        pla
        cmp s_vol,x
        sta s_vol,x
        bcc @out                ; lower: the envelope falls to it
        lda wave,x              ; higher: gate again (attack 0)
        sta $D404,y
        ora #1
        sta $D404,y
        rts
