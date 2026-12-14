; SPDX-License-Identifier: GPL-3.0-only
; The 50 Hz tick the C64's raster interrupt gave the game: the user VIA's timer 1 free running at the field period.  The port's frame routine (what the original's
; IRQ did: scroll, sprite placement ...) is its own; these only make the clock.
;   TICK_FREERUN period_us   timer 1 free running, interrupts off (ACR bit 6; writing the high byte starts it)
;   TICK_WAIT                wait for the next tick (timer 1's flag in the user VIA's IFR)
.macro TICK_FREERUN period_us
    lda #$40
    sta $FE6B
    lda #<(period_us - 2)
    sta $FE64
    lda #>(period_us - 2)
    sta $FE65
.endmacro
.macro TICK_WAIT
:   bit $FE6D
    bvc :-
.endmacro
