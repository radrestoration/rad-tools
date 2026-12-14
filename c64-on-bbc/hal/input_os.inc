; SPDX-License-Identifier: GPL-3.0-only
; Keyboard through the OS (from the Altered Beast port): OSBYTE 129 (INKEY(-n)) per key, for ports that run with the OS alive.  Slower than scanning the
; keyboard hardware, which Alien 3 does (input.inc takes the mask either way).  The numbers are internal key numbers (INKEY(-n) is the number + 1).
;   TESTKEY keynum         X = $FF if that key is down (Z set then)
;   KEYS key1, key2, var   var = 1 if either key is down, else 0
; The port's JOYGET is a list of KEYS lines (a key table) and then clears the second-port bytes.
OSBYTE = $FFF4
.macro TESTKEY keynum           ; X = $FF if that key is down
    ldx #(keynum ^ $FF)
    ldy #$FF
    lda #$81                    ; OSBYTE 129: INKEY(-n)
    jsr OSBYTE
    cpx #$FF
.endmacro
.macro KEYS key1, key2, var     ; var = 1 if either key is down
    .local yes, done
    TESTKEY key1
    beq yes
    TESTKEY key2
    beq yes
    lda #0
    beq done
yes:
    lda #1
done:
    sta var
.endmacro
