; SPDX-License-Identifier: GPL-3.0-only
; BBC Master: calling the OS (OSFILE: DFS) from a program that has taken the machine over, and copying what it loaded into a
; sideways RAM bank.  From the Alien 3 BBC port (Rad Restoration); ca65.
;
; The OS is kept alive for this: its memory ($0200-$0DFF) is never touched, and at start its zero page and the chips' settings are
; saved (r_os_save).  r_osfile swaps the OS's zero page and settings back in, calls OSFILE with the destination in the shadow screen
; RAM (ACCCON bit X on, so a file loaded at $FFFF3000 lands in the shadow RAM), and swaps the game's back.  r_bank_in copies pages
; from there into a sideways bank.  All of it that pages the shadow RAM over $3000-$7FFF must run below $3000.
;
; The port defines before including this file:
;   OSL_ACCCON    = $FE34    the ACCCON register (the Master's; X is bit 2)
;   OSL_OSIMG     = $2F00    256 bytes: the OS's zero page, saved at start (below $3000)
;   OSL_LOGIMG    = $7F00    256 bytes of shadow RAM: the game's zero page, kept there during an OS call (the screen is off)
;   OSL_STAGE     = $3000    where loaded files appear (the shadow RAM; r_bank_in copies from here)
;   OSL_HOMEBANK  = 7        the sideways bank to switch back to after r_bank_in
;   OSL_HWINIT               a routine that sets the chips up for the game again (the ROM latch, interrupts ...), jumped to at the end
;                            of every OS call
; then expands the macros in the segments it chooses:
;   OSLOAD_VARS      the variables (r_fname: the file name, ended by RETURN; r_cb: the control block ...)
;   OSLOAD_RESIDENT  r_osfile, r_bank_in   (below $3000)
;   OSLOAD_SAVE      r_os_save: call once at start, before the game changes anything
;   OSLOAD_LOAD      hal_load: load the file named in r_fname at OSL_STAGE; returns the length in pages (A)

.macro OSLOAD_VARS
r_osimg   = OSL_OSIMG
r_logimg  = OSL_LOGIMG
r_os_acc: .res 1
r_osier:  .res 2                    ; interrupt enable of the system and user VIA
r_osvia:  .res 8                    ; DDRB, DDRA, ACR, PCR of both
r_viareg: .byte $42, $43, $4B, $4C, $62, $63, $6B, $6C
r_oa:     .res 1
r_ox:     .res 1
r_oy:     .res 1
r_npg:    .res 1
r_cb:     .res 18                   ; the OSFILE control block
r_fname:  .res 8                    ; file name, ended by RETURN
.endmacro

.macro OSLOAD_RESIDENT

; A, X, Y as OSFILE's (A = $FF: load the file named in the control block at X, Y)
r_osfile:
    sta r_oa
    stx r_ox
    sty r_oy
    sei
    cld
    lda r_os_acc
    ora #%00000100                  ; (the OS's own settings, but with the shadow RAM paged in)
    sta OSL_ACCCON
    ldx #0
:   lda $00,x
    sta r_logimg,x
    lda r_osimg,x
    sta $00,x
    inx
    bne :-
    lda $F4                         ; the OS's copy of the ROM latch
    sta $FE30
    ldx #7
:   ldy r_viareg,x
    lda r_osvia,x
    sta $FE00,y
    dex
    bpl :-
    lda r_osier                     ; (as read: bit 7 set, so this enables those and no others)
    sta $FE4E
    lda r_osier+1
    sta $FE6E
    lda r_oa
    ldx r_ox
    ldy r_oy
    cli
    jsr $FFDD
    sei
    cld
    lda #$7F
    sta $FE4E
    sta $FE6E
    ldx #0
:   lda r_logimg,x
    sta $00,x
    inx
    bne :-
    lda r_os_acc
    and #%11111011
    sta OSL_ACCCON
    jmp OSL_HWINIT                 ; our settings of the chips, the ROM latch ...

; copy A pages from the shadow RAM at $3000 up into sideways bank X, from page Y up
r_bank_in:
    sta r_npg
    sty @store+2
    lda #>OSL_STAGE
    sta @load+2
    stx $FE30
    lda OSL_ACCCON
    ora #%00000100
    sta OSL_ACCCON
    ldy #0
@load:
    lda $3000,y
@store:
    sta $8000,y
    iny
    bne @load
    inc @load+2
    inc @store+2
    dec r_npg
    bne @load
    lda OSL_ACCCON
    and #%11111011
    sta OSL_ACCCON
    lda #OSL_HOMEBANK
    sta $FE30
    rts
.endmacro

.macro OSLOAD_SAVE
r_os_save:
    ldx #0
:   lda $00,x
    sta r_osimg,x
    inx
    bne :-
    lda OSL_ACCCON
    sta r_os_acc
    lda $FE4E
    sta r_osier
    lda $FE6E
    sta r_osier+1
    ldx #7
:   ldy r_viareg,x
    lda $FE00,y
    sta r_osvia,x
    dex
    bpl :-
    rts
.endmacro

.macro OSLOAD_LOAD
; load the file named in r_fname at $3000 of the shadow RAM; returns the length in pages
hal_load:
    lda #0
    ldx #17
:   sta r_cb,x
    dex
    bpl :-
    lda #<r_fname
    sta r_cb
    lda #>r_fname
    sta r_cb+1
    lda #>OSL_STAGE                ; load address $FFFF3000: the host, and (shadow RAM paged in) the screen RAM
    sta r_cb+3
    lda #$FF
    sta r_cb+4
    sta r_cb+5
    lda #$FF
    ldx #<r_cb
    ldy #>r_cb
    jsr r_osfile
    lda r_cb+10                    ; the length, back in the control block
    cmp #1
    lda r_cb+11
    adc #0
    rts
.endmacro
