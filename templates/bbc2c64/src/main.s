; @TITLE@ - C64 port.  A starting point: a raster interrupt that counts 50 Hz ticks (PAL and NTSC, rad-tools c64/timing.s), the border showing them.
; Replace it with the port: the BBC game's main loop wants one `tick` per BBC frame (50 Hz).
.import c64_detect_ntsc, c64_frame_counts, c64_timing_reset, c64_ntsc
.import __BSS_RUN__, __BSS_SIZE__
.export start, ticks

.segment "LOADADDR"
    .word $0801
.segment "BASIC"
    .word basic_end
    .word 10
    .byte $9E, "2061", 0         ; 10 SYS2061
basic_end:
    .word 0

.segment "ZEROPAGE"
zptr:   .res 2

.segment "BSS"
ticks:  .res 1

.segment "CODE"
start:
    sei
    lda #$35                     ; RAM everywhere but the I/O
    sta $01
    lda #0                       ; zero page and the BSS start at 0, as a BBC game's variables do (a LOAD leaves anything there)
    ldx #2
:   sta 0,x
    inx
    bne :-
    lda #<__BSS_RUN__
    sta zptr
    lda #>__BSS_RUN__
    sta zptr+1
    lda #0                       ; (A held the pointer's high byte: fill with 0, not that)
    tay
    ldx #>(__BSS_SIZE__ + 255)   ; whole pages: BSS is last in MAIN, so the rest of its last page is free
    .assert __BSS_SIZE__ > 0, error, "the zeroing loop needs some BSS (with none it would clear 64K)"
:   sta (zptr),y
    iny
    bne :-
    inc zptr+1
    dex
    bne :-
    jsr c64_timing_reset
    jsr c64_detect_ntsc          ; before the interrupt is on: it watches the raster
    lda #0
    sta ticks
    lda #<irq
    sta $FFFE
    lda #>irq
    sta $FFFF
    lda #$7F
    sta $DC0D                    ; no CIA interrupts
    sta $DD0D
    lda $DC0D
    lda #250
    sta $D012
    lda #$1B
    sta $D011
    lda #1
    sta $D01A                    ; raster interrupt
    sta $D019
    cli
main:
    jmp main                     ; (the game's main loop goes here)

irq:
    pha
    txa
    pha
    tya
    pha
    lda #1
    sta $D019
    jsr c64_frame_counts         ; carry set: this frame is one of the BBC's 50 Hz ticks
    bcc @out
    inc ticks
    lda ticks
    and #15
    sta $D020                    ; the border steps through the colours once a tick
@out:
    pla
    tay
    pla
    tax
    pla
    rti
