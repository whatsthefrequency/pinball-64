; ---------------------------------------------------------------------------
; A picture is 23 rows of 40 characters, below the two rows of the score: 1 KB, 8 to a chunk. Every character has a colour of its
; own besides the three of the whole table. Two colours to a byte, column X in the low half and X + 20 in the high one: 20 bytes a
; row. The last 5 rows' are behind the characters, and then 3 bytes that say where the list of its lamps is. The other 18 rows' are
; in chunks of their own, 21 pictures each: 6 rows to half a page.
;
; There is only one memory for colours, for the picture on screen. So they are written in the wake of the beam: three rows at a time
; from the top, each when the beam has just left it. The interrupt flips the screens while this goes on.

ROWS   = 23
SHR4   = $0500                  ; X / 16
LAMPS_AT = $0600                ; the lamps of the picture: where each group of 6 rows ends, then for each character its place in the group, which lamp

.segment "BSS"
tmp2:      .res 1
.ifdef RACE
raced:     .res 1
.endif
.segment "CODE"

; Picture n_i, n_j -> src_base = its first page, and the bank is mapped
find_picture:
        ldx n_i
        clc
        lda place_lo,x
        adc n_j
        sta tmp
        lda place_hi,x
        adc #0
        sta tmp2
        lda tmp                 ; 4 pages each
        and #7
        asl
        asl
        sta src_base
        lsr tmp2                ; the number / 8 = the chunk
        lda tmp
        ror
        lsr
        lsr
        clc
        adc #VIEW
; Maps chunk A -> src_base = its page for page src_base in it
map_chunk:
        lsr
        sta bank
        sta $de00
        lda #$80
        bcc :+
        lda #$a0
:       ora src_base
        sta src_base
        rts

; The characters -> the hidden screen
draw_screen:
        clc
.repeat 4, K
        lda src_base
.if K
        adc #K
.endif
.repeat ROWS, R
.if >(R*40) = K
        sta .ident(.sprintf("scr_src%d", R)) + 2
.endif
.endrepeat
.endrepeat
.repeat 5, I                    ; (A = src_base + 3)
        sta .ident(.sprintf("col_src%d", 18+I)) + 2
.endrepeat
        sta m_ptr+1
        lda dst_base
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
        lda $8000 + <(R*40),x
.ident(.sprintf("scr_dst%d", R)):
        sta $4000 + <((R+2)*40),x
.endrepeat
        dex
        bmi :+
        jmp draw_col
:
; The list of its lamps
        lda bank
        sta view_bank
        lda #0
        sta m_ptr
        ldy #<1020
        lda (m_ptr),y
        tax
        iny
        lda (m_ptr),y
        pha
        iny
        lda (m_ptr),y
        sta bank
        sta $de00
        stx m_ptr
        pla
        sta m_ptr+1
        ldy #3
        lda (m_ptr),y           ; the end of the last group
        clc
        adc #3
        tay
:       lda (m_ptr),y
        sta LAMPS_AT,y
        dey
        cpy #$ff
        bne :-
; Where the colours of the first 18 rows are: chunk COLOUR + n_i / 3
        ldx #COLOUR-1
        lda n_i
        sec
:       inx
        sbc #3
        bcs :-
        tay                     ; 253-255: the picture in it, 3 half pages each
        lda n_j
        asl
        adc n_j
        adc third_of_21-253,y
        lsr
        sta src_base
        lda #0
        bcc :+
        lda #120
:       sta tmp2
        txa
        jsr map_chunk
.repeat 3, G
        lda src_base
.repeat 6, I
        sta .ident(.sprintf("col_src%d", G*6+I)) + 2
.endrepeat
        lda tmp2
        clc
.repeat 6, I
        sta .ident(.sprintf("col_src%d", G*6+I)) + 1
.if I < 5
        adc #20
.endif
.endrepeat
.if G < 2
        lda tmp2                ; the next half page
        eor #120
        sta tmp2
        bne :+
        inc src_base
:
.endif
.endrepeat
        rts
third_of_21: .byte 0, 21, 42

; Its colours: three rows at a time, and after six the lamps in them, with the colours they have now
draw_colors:
        lda #0
        sta lamp_dirty
.repeat 8, H
.if H = 6
        lda view_bank
        sta bank
        sta $de00
.endif
        ldx #19
.ident(.sprintf("col_loop%d", H)):
.repeat 3, I
.if H*3+I < ROWS
.ident(.sprintf("col_src%d", H*3+I)):
        lda $8000 + <(920+(H*3+I)*20-360),x
        sta $d800 + (H*3+I+2)*40,x
        tay
        lda SHR4,y
        sta $d800 + (H*3+I+2)*40+20,x
.endif
.endrepeat
        dex
        bpl .ident(.sprintf("col_loop%d", H))
.ifdef RACE                     ; for testing: did the beam win?
.if H > 4
        lda #66+H*24
        jsr race
.endif
.endif
.if H .mod 2
        jsr .ident(.sprintf("lamps_%d", H/2))
.endif
.endrepeat
        rts

.repeat 4, G
.ident(.sprintf("lamps_%d", G)):
.if G
        ldy LAMPS_AT+G-1
.else
        ldy #0
.endif
        jmp :++
:       ldx LAMPS_AT+5,y
        lda lamp_col,x
        ldx LAMPS_AT+4,y
        sta $d800 + (G*6+2)*40,x
        iny
        iny
:       cpy LAMPS_AT+G
        bne :--
        rts
.endrepeat

.segment "RODATA"               ; (there is room)
rest_now:                       ; what the interrupt left to the main program
        inc busy
        lda owed
        ldx #0
        stx owed
        cmp #OWED_ALL
        beq @all
        jsr game_rest
        jmp :+
@all:   jsr game_go
:       lda #0
        sta busy
        lda bank
        sta $de00
        rts
.segment "CODE"

.ifdef RACE
.segment "RODATA"             ; (there is room)
race:   ldx flip_req
        bne :+
        ldx $d011
        bmi :+
        ldx $d012
        cpx #248
        bcs :+
        cmp $d012
        bcs :+
        inc raced
:       rts
.segment "CODE"
.endif
