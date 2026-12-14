; @TITLE@ - BBC Master port.  A starting point: prints a line through the OS and waits.  Replace it with the port (the loader, tools/make_disc.py, starts it at $1900).
OSASCI = $FFE3
OSNEWL = $FFE7
.export start

.segment "CODE"
start:
    ldx #0
@l: lda text,x
    beq @done
    jsr OSASCI
    inx
    bne @l
@done:
    jsr OSNEWL
@wait:
    jmp @wait

.segment "RODATA"
text:   .byte "@TITLE@", 0
