; ---------------------------------------------------------------------------
; A picture is 23 rows of 40 characters, below the two rows of the score, and their colours: 2 KB, 4 to a chunk.
; Six rows to a page, so that no copy crosses one.

ROWS = 23

; Picture n_i, n_j -> src_base = its first page, and the bank is mapped
find_picture:
        ldx n_i
        clc
        lda place_lo,x
        adc n_j
        sta tmp
        lda place_hi,x
        adc #0
        lsr                     ; / 4 = the chunk
        lda tmp
        and #3
        sta src_base
        lda tmp
        ror                     ; (bit 8 of the number is in the carry)
        lsr
        clc
        adc #VIEW
        lsr                     ; / 2 = the bank
        sta bank
        sta $de00
        lda #$10
        bcc :+
        lda #$14
:       ora src_base            ; $80 or $a0, + 8 pages for each
        asl
        asl
        asl
        sta src_base
        rts

; The characters -> the hidden screen
draw_screen:
        lda src_base
        cmp drawn_from
        bne :+
        jmp @to
:        sta drawn_from
        clc
.repeat 4, G
.if G
        lda src_base
        adc #G
.endif
.repeat 6, I
.if G*6+I < ROWS
        sta .ident(.sprintf("scr_src%d", G*6+I)) + 2
.endif
.endrepeat
        adc #4
.repeat 6, I
.if G*6+I < ROWS
        sta .ident(.sprintf("col_src%d", G*6+I)) + 2
.endif
.endrepeat
.endrepeat
        lda src_base
.repeat 4, G
        sta .ident(.sprintf("lamp_a%d", G)) + 2
        sta .ident(.sprintf("lamp_b%d", G)) + 2
.endrepeat
        ora #3
.repeat 4, G
        sta .ident(.sprintf("lamp_d%d", G)) + 2
.endrepeat
        ora #7
.repeat 4, G
        sta .ident(.sprintf("lamp_e%d", G)) + 2
.endrepeat
@to:    lda dst_base
        cmp drawn_to
        beq @go
        sta drawn_to
        clc
.repeat 4, K
.if K
        lda dst_base
        adc #K
.endif
.repeat ROWS, R
.if >((R+2)*40) = K
        sta .ident(.sprintf("scr_dst%d", R)) + 2
.endif
.endrepeat
.endrepeat
@go:    ldx #39
draw_col:
.repeat ROWS, R
.ident(.sprintf("scr_src%d", R)):
        lda $8000 + (R .mod 6)*40,x
.ident(.sprintf("scr_dst%d", R)):
        sta $4000 + <((R+2)*40),x
.endrepeat
        dex
        bmi :+
        jmp draw_col
:       rts

; Its colours, in the wake of the beam: six rows at a time from the top
draw_colors:
.repeat 4, G
        ldx #39
.ident(.sprintf("col_loop%d", G)):
.repeat 6, I
.if G*6+I < ROWS
.ident(.sprintf("col_src%d", G*6+I)):
        lda $8000 + I*40,x
        sta $d800 + (G*6+I+2)*40,x
.endif
.endrepeat
        dex
        bpl .ident(.sprintf("col_loop%d", G))
        jsr .ident(.sprintf("lamps_%d", G))
.endrepeat
        rts

; The lamps in rows 6 G .. 6 G + 5 of the picture get the colours they have now
.repeat 4, G
.ident(.sprintf("lamps_%d", G)):
.ident(.sprintf("lamp_a%d", G)):
        ldy $8000 + 240 + G
        jmp :++
:
.ident(.sprintf("lamp_e%d", G)):
        ldx $8000,y
        lda lamp_col,x
.ident(.sprintf("lamp_d%d", G)):
        ldx $8000,y
        sta $d800 + (G*6+2)*40,x
        iny
:
.ident(.sprintf("lamp_b%d", G)):
        cpy $8000 + 241 + G
        bne :--
        rts
.endrepeat
