; SPDX-License-Identifier: GPL-3.0-only
; A small SID driver for BBC-to-C64 ports: three voices, each a stream of notes / rests / instrument changes (c64/sidtab.py builds the bytes and the frequency table),
; played once per 50 Hz tick.  The SN76489's tone + envelope music of a BBC game is converted to this by the port's tool (common/soundmap.py has the numbers).
;
;   sid_init     A = $80 for NTSC (c64_ntsc), else 0;  X/Y = the tune's address (low / high).  Sets the volume, clears the voices.  Uses A X Y.
;   sid_tick     call once per tick.  Per voice: a note starts (gate on) and sounds for its duration, the last tick of it gate off (release), the next command is read.
;   sid_silence  all gates off, volume 0.
; Needs: the tables sid_freq_lo / sid_freq_hi (sidtab.freq_table_inc(): 96 PAL notes then 96 NTSC ones in each) exported from the port's data.
; Tune format: sidtab.py.  Commands in a stream: $00-$5F note (then 1 byte: ticks), $60 rest (ticks), $61 instrument (index), $FE loop (16-bit address), $FF end.
.export sid_init, sid_tick, sid_silence
.import sid_freq_lo, sid_freq_hi
SID = $D400
.segment "ZEROPAGE"
sid_p:    .res 2                ; the stream pointer in use
sid_ip:   .res 2                ; the instrument table
.segment "BSS"
sid_splo: .res 3                ; each voice's stream pointer
sid_shi:  .res 3
sid_dur:  .res 3                ; ticks left in the command (0: read the next)
sid_on:   .res 3                ; 0: the voice has ended
sid_wave: .res 3                ; the instrument's waveform (without the gate)
sid_base: .res 1                ; 0 PAL, 96 NTSC: the offset into the frequency tables
sid_v:    .res 1
sid_note: .res 1
.segment "CODE"
sid_voff: .byte 0, 7, 14

sid_init:
    stx sid_p
    sty sid_p+1
    ldy #0
    asl a                   ; bit 7: NTSC
    lda #0
    bcc :+
    lda #96
:   sta sid_base
    ldx #0                  ; the three stream pointers
@h: lda (sid_p),y
    sta sid_splo,x
    iny
    lda (sid_p),y
    sta sid_shi,x
    iny
    lda #0
    sta sid_dur,x
    lda #1
    sta sid_on,x
    lda #$40
    sta sid_wave,x
    inx
    cpx #3
    bne @h
    lda (sid_p),y           ; the instrument table
    sta sid_ip
    iny
    lda (sid_p),y
    sta sid_ip+1
    ldx #$18
    lda #0
:   sta SID,x               ; (registers $00-$18 cleared, top down)
    dex
    bpl :-
    lda #$0F
    sta SID+$18
    rts

sid_silence:
    ldx #2
:   ldy sid_voff,x
    lda sid_wave,x
    sta SID+4,y
    lda #0
    sta sid_on,x
    dex
    bpl :-
    lda #0
    sta SID+$18
    rts

sid_tick:
    ldx #2
@voice:
    stx sid_v
    lda sid_on,x
    beq @next
    lda sid_dur,x
    beq @fetch
    dec sid_dur,x
    beq @fetch
    lda sid_dur,x
    cmp #1
    bne @next
    ldy sid_voff,x          ; the last tick of the note: gate off
    lda sid_wave,x
    sta SID+4,y
@next:
    dex
    bpl @voice
    rts
@fetch:
    jsr sid_fetch
    ldx sid_v
    jmp @next

; read commands of voice sid_v until one takes time
sid_fetch:
    lda sid_splo,x          ; read commands until one takes time
    sta sid_p
    lda sid_shi,x
    sta sid_p+1
@cmd:
    ldy #0
    lda (sid_p),y
    cmp #$60
    bcs @ge
    jmp @note
@ge:
    beq @rest
    cmp #$61
    beq @instr
    cmp #$FE
    beq @loop
    ldx sid_v               ; $FF: the voice ends (gate off)
    lda #0
    sta sid_on,x
    ldy sid_voff,x
    lda sid_wave,x
    sta SID+4,y
    jmp @done
@loop:
    iny
    lda (sid_p),y
    tax
    iny
    lda (sid_p),y
    sta sid_p+1
    stx sid_p
    jmp @cmd
@rest:
    iny
    lda (sid_p),y
    ldx sid_v
    sta sid_dur,x
    ldy sid_voff,x
    lda sid_wave,x          ; (gate off for the rest)
    sta SID+4,y
    lda #2
    jsr @adv
    jmp @done
@instr:
    iny
    lda (sid_p),y           ; instrument number
    sta sid_note
    asl a
    asl a
    clc
    adc sid_note            ; x5
    tay
    ldx sid_v
    lda (sid_ip),y          ; waveform
    sta sid_wave,x
    iny
    lda sid_voff,x
    sta sid_note            ; the voice's register offset
    lda (sid_ip),y          ; pulse width, low
    iny
    ldx sid_note
    sta SID+2,x
    lda (sid_ip),y          ; high
    iny
    sta SID+3,x
    lda (sid_ip),y          ; attack / decay
    iny
    sta SID+5,x
    lda (sid_ip),y          ; sustain / release
    sta SID+6,x
    lda #2
    jsr @adv
    jmp @cmd
@note:
    sta sid_note
    iny
    lda (sid_p),y
    ldx sid_v
    sta sid_dur,x
    lda sid_note
    clc
    adc sid_base
    tay
    lda sid_freq_lo,y
    pha
    lda sid_freq_hi,y
    pha
    lda sid_voff,x
    tay
    pla
    sta SID+1,y
    pla
    sta SID+0,y
    lda sid_wave,x          ; gate off then on: a new attack even after a note that ran straight on
    sta SID+4,y
    ora #1
    sta SID+4,y
    lda #2
    jsr @adv
@done:
    rts

; advance voice sid_v's stream pointer by A and store it
@adv:
    ldx sid_v
    clc
    adc sid_p
    sta sid_p
    sta sid_splo,x
    lda sid_p+1
    adc #0
    sta sid_p+1
    sta sid_shi,x
    rts
