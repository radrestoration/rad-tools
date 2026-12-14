; SPDX-License-Identifier: GPL-3.0-only
; The KERNAL loader a BBC-to-C64 port starts with: load the next file from the disk (device 8) and run it.  The common case of the loading-screen programs and the game
; each being a PRG on the same d64.  `kload_run`: A = the file name's length, X/Y = its address; loads it to its own address (SETLFS secondary 1), and jumps to kload_entry
; (default $080D: the code after a BASIC stub).  On a disk error returns with carry set.
;
; A fast loader (a drive-side routine uploaded over the serial bus) would replace the LOAD call here and keep the same interface; there is none yet.
.export kload, kload_run, kload_entry
SETNAM = $FFBD
SETLFS = $FFBA
LOAD   = $FFD5
.segment "CODE"
kload:                          ; A/X/Y as for SETNAM; loads at the file's own address; carry set on error
    jsr SETNAM
    lda #1
    ldx #8
    ldy #1
    jsr SETLFS
    lda #0
    jmp LOAD

kload_run:
    jsr kload
    bcs @err
    jmp (kload_entry)
@err:
    rts

kload_entry: .word $080D        ; where kload_run jumps (a program made by prg.with_basic_stub starts here); change it for another layout
