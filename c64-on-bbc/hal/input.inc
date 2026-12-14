; SPDX-License-Identifier: GPL-3.0-only
; The C64 joystick variables from a key mask.  The original reads CIA port 1 into UP DOWN LEFT RIGHT FIRE (and SELECT, MOVE, JOY); the BBC keyboard is scanned
; by the port (hardware: Alien 3's HAL_SCAN; or the OS: input_os.inc) into a mask: bit 0 up, 1 down, 2 left, 3 right, 4 fire, 5 select.
;   C64_KEYS_TO_JOY keys   keys: the mask's address.  Sets JOY (bits 0-4), UP DOWN LEFT RIGHT FIRE SELECT (0 / 1 each) and MOVE (bits 0-3).  Uses A, X; the flags are
;                          those of the last store, so a caller that needs the original's return value reloads it (see Alien 3's HAL_JOYGET: Z from FIRE).
.macro C64_KEYS_TO_JOY keys
    lda keys
    and #$1F
    sta JOY
    lda keys
    lsr a
    ldx #0
    bcc :+
    inx
:   stx UP
    lsr a
    ldx #0
    bcc :+
    inx
:   stx DOWN
    lsr a
    ldx #0
    bcc :+
    inx
:   stx LEFT
    lsr a
    ldx #0
    bcc :+
    inx
:   stx RIGHT
    lsr a
    ldx #0
    bcc :+
    inx
:   stx FIRE
    lsr a
    ldx #0
    bcc :+
    inx
:   stx SELECT
    lda keys
    and #$0F
    sta MOVE
.endmacro
