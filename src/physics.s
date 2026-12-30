; ---------------------------------------------------------------------------
; The ball and the flippers. tools/physics.py does exactly the same, number by number.
; Runs in the interrupt.

; A = one factor, kept for several MULs with Y = the other. -> A = high byte, p0 = low byte
.macro FACTOR
        sta sq1l
        sta sq1h
        eor #$ff
        sta sq2l
        sta sq2h
.endmacro
.macro MUL
        lda (sq1l),y
        sec
        sbc (sq2l),y
        sta p0
        lda (sq1h),y
        sbc (sq2h),y
.endmacro

physics_init:
        lda #>sq_lo
        sta sq1l+1
        lda #>sq_hi
        sta sq1h+1
        lda #>ms_lo
        sta sq2l+1
        lda #>ms_hi
        sta sq2h+1
        rts

; One frame of the ball
physics:
        clc                     ; gravity
        lda vy
        adc #GRAVITY
        sta vy
        bcc :+
        inc vy+1
:       ldx #0                  ; friction: v - v / 256
        jsr slow
        ldx #vy-vx
        jsr slow
        lda gate
        bne :+
        lda bx+1
        cmp #108
        bcs :+
        inc gate
:       lda #0
        sta moved
        sta stride
        ldx #4
        lda glow                ; several balls: those that are not fast, and not where a flipper moves, take two long steps
        beq @four
        clc
        lda vx+1
        adc #>(FASTEST/2)
        cmp #>FASTEST
        bcs @four
        lda vy+1
        adc #>(FASTEST/2)
        cmp #>FASTEST
        bcs @four
        ldy by+1
        cpy #FLIP_Y-4
        bcs @flips
        cpy #HANG_Y-4
        bcc @two
        cpy #UP_Y+36
        bcs @two
@flips: lda button
        ora button+1
        ora pose
        ora pose+1
        bne @four
@two:   inc stride
        ldx #2
@four:  stx steps
@step:  jsr step
        lda lost
        bne @done
        dec steps
        bne @step
@done:  rts

slow:   ldy #0
        lda vx+1,x
        bpl :+
        dey
:       sta p0
        sty p1
        sec
        lda vx,x
        sbc p0
        sta vx,x
        lda vx+1,x
        sbc p1
        sta vx+1,x
        rts

.macro SIXTEENTH V, D
        lda V
        sta D
        lda V+1
.repeat 4
        cmp #$80
        ror
        ror D
.endrepeat
        sta D+1
.endmacro

step:   jsr move_flippers
        lda stride
        beq :+
        jsr move_flippers
:       lda moved
        bne :++
        SIXTEENTH vx, dx
        SIXTEENTH vy, dy
        inc moved
        lda stride
        beq :+
        asl dx
        rol dx+1
        asl dy
        rol dy+1
:
:       clc
        lda bx
        adc dx
        sta bx
        lda bx+1
        adc dx+1
        sta bx+1
        clc
        lda by
        adc dy
        sta by
        lda by+1
        adc dy+1
        sta by+1
        cmp #LAVA
        bcc :+
        inc lost
        rts
:       tay                     ; the table: 128 cells a row, 64 rows a bank
        rol
        rol
        rol
        and #3
        clc
        adc #MAPB
        sta $de00
        tya
        lsr
        and #$1f
        ora #$80
        sta map+1
        lda #0
        ror
        ora bx+1
        sta map
        ldy #0
        lda (map),y
        beq @flippers
        sta near
        lda map+1
        ora #$20
        sta map+1
        lda (map),y
        sta face
        rol
        rol
        rol
        and #3
        sta kind
        tax
        cpx #3                  ; the gate is only there when the ball has come through
        bne :+
        lda gate
        beq @flippers
:       lda bounce,x
        sta bnc
        lda kick_lo,x
        sta kck
        lda kick_hi,x
        sta kck+1
        lda from_lo,x
        sta frm
        lda from_hi,x
        sta frm+1
        lda #0
        sta surf
        sta surf+1
        sta flipd
        jsr touch

@flippers:
        lda by+1
        sec
        sbc #FLIP_Y
        cmp #32
        bcs @upper
        sta flip_row            ; the row it was in before either flipper touched it
        ldx #0
        stx pair
        lda bx+1
        sec
        sbc #FLIP_X
        jsr flipper
        ldx #1
        lda #MIRROR-FLIP_X
        sec
        sbc bx+1
        jmp flipper
@upper: ldx #3
        stx pair
        lda by+1
        sbc #UP_Y               ; (carry is set)
        sta flip_row
        cmp #32
        bcs @hangs
        ldx #1
        lda #MIRROR-UP_X+1      ; (carry is clear)
        sbc bx+1
        jsr flipper
@hangs: lda bx+1                ; the upper left one: the right one's maps with x and y swapped, and the positions from the other end
        sec
        sbc #HANG_X
        sta flip_row
        cmp #32
        bcs @out
        lda #$83
        sta pair
        ldx #0
        lda by+1
        sbc #HANG_Y-1           ; (carry is clear)
        jmp flipper
@out:   rts

; Flipper X, A = the ball's x in its map, flip_row = its y, pair: 0 = a lower one, 3 = upper right, $83 = upper left
flipper:
        cmp #32
        bcc @near
        rts
@near:  sta p0
        stx side
        lda pose,x
        bit pair
        bpl :+
        eor #$ff
        clc
        adc #POSES              ; POSES - 1 - pose
:       sta p1
        lsr
        lsr
        clc
        adc pair
        and #7
        tay
        lda flip_bank,y
        sta $de00
        lda p1
        and #3
        asl
        asl
        ora flip_page,y
        sta map+1
        lda flip_row
        lsr
        lsr
        lsr
        ora map+1
        sta map+1
        lda flip_row
        and #7
        asl
        asl
        asl
        asl
        asl
        ora p0
        sta map
        ldy #0
        lda (map),y
        beq @no
        sta near
        lda map+1
        ora #$10
        sta map+1
        lda (map),y
        bit pair
        bpl :+
        eor #$ff
        clc
        adc #17                 ; 16 - direction
:       sta face
        sty surf
        sty surf+1
        lda going,x
        beq @still
        lda p1
        lsr
        lsr
        clc
        adc #FLIPB
        sta $de00
        lda map+1
        ora #$30                ; $b0 for the upper ones, $a0 for the lower
        ldy pair
        bne :+
        eor #$10
:       sta map+1
        ldy #0
        lda (map),y             ; x 64
        bit pair
        bpl :+
        eor #$ff
        clc
        adc #1
:       cmp #$80
        ror
        ror surf
        cmp #$80
        ror
        ror surf
        sta surf+1
@still: lda #0
        sta kck
        sta kck+1
        cpx #1
        bcc :+
        lda #$ff
:       sta flipd
        lda #$ff
        sta frm
        lda #$7f
        sta frm+1
        lda #FLIP_BOUNCE
        sta bnc
        lda #4
        sta kind
        jmp touch
@no:    rts

; One step of the flippers: up at once, down half as fast
move_flippers:
        lda tick
        eor #1
        sta tick
        lda button
        ora button+1
        ora pose
        ora pose+1
        beq @rest
        ldx #1
@flip:  lda #0
        sta going,x
        lda button,x
        beq @down
        lda pose,x
        cmp #POSES-1
        bcs @next
        inc pose,x
        inc going,x
        bne @next
@down:  lda pose,x
        beq @next
        lda tick
        beq @next
        dec pose,x
@next:  dex
        bpl @flip
@rest:  rts

; ---------------------------------------------------------------------------
.macro PRODUCT V, SIGN          ; 16 bit speed V x the FACTOR, / 128 -> A = high byte, p1 = low byte, signed
.local pos, up, plus, done
        lda V+1
        eor SIGN
        sta p2                  ; the result's sign
        lda V+1
        bpl pos
        sec
        lda #0
        sbc V
        sta push
        lda #0
        sbc V+1
        sta push+1
        jmp up
pos:    sta push+1
        lda V
        sta push
up:     ldy push
        MUL
        sta p1
        lda p0
        asl                     ; the bit that is shifted in from the lowest byte
        php
        ldy push+1
        MUL
        tay
        clc
        lda p0
        adc p1
        sta p1
        tya
        adc #0
        plp
        rol p1
        rol
        ldy p2
        bpl done
        eor #$ff
        tay
        sec
        lda #0
        sbc p1
        sta p1
        tya
        adc #0
done:
.endmacro

; A surface near the ball: near, face, bnc, kck, frm, surf, flipd, kind
touch:  lda face
        and #63
        tax
        lda nx_abs,x
        sta nxa
        lda nx_neg,x
        eor flipd
        sta nxs
        lda ny_abs,x
        sta nya
        lda ny_neg,x
        sta nys

        ; how far from the surface: the cell's own distance, and where in the cell
        lda nxa
        FACTOR
        lda bx
        eor #$80
        tax
        eor nxs
        sta p2
        txa
        bpl :+
        eor #$ff
        clc
        adc #1
:       tay
        MUL
        ldy p2
        bpl :+
        eor #$ff
        clc
        adc #1
:       sta p1
        lda nya
        FACTOR
        lda by
        eor #$80
        tax
        eor nys
        sta p2
        txa
        bpl :+
        eor #$ff
        clc
        adc #1
:       tay
        MUL
        ldy p2
        bpl :+
        eor #$ff
        clc
        adc #1
:       clc
        adc p1
        cmp #$80
        ror
        cmp #$80
        ror
        bmi @inner
        clc
        adc near
        bcs @far
        cmp #128
        bcc @deep
@far:   rts
@inner: clc
        adc near
        bcc @most
        cmp #128
        bcs @far
@deep:  sta p1                  ; it is in: 128 - A deep
        lda #128
        sec
        sbc p1
        bpl :+
@most:  lda #127
:
        ; out again. The factor is still the direction's y
        sta near
        tay
        MUL
        ldx #by-bx
        ldy nys
        jsr shove
        lda nxa
        FACTOR
        ldy near
        MUL
        ldx #0
        ldy nxs
        jsr shove

        ; how fast is it going in? speed = -(v . direction - surface)
        PRODUCT vx, nxs
        sta speed+1
        lda p1
        sta speed
        lda nya
        FACTOR
        PRODUCT vy, nys
        tax
        clc
        lda speed
        adc p1
        sta speed
        txa
        adc speed+1
        sta speed+1
        sec
        lda surf
        sbc speed
        sta speed
        lda surf+1
        sbc speed+1
        sta speed+1
        bmi @away
        ora speed
        bne @in
@away:  rts
@in:
        ldx kind                ; for the sounds and the score
        lda hit
        ora bits,x
        sta hit
        lda speed+1
        cmp hard
        bcc @quiet
        sta hard
        lda bx+1
        sta hit_x
        lda by+1
        sta hit_y
@quiet:
        ; speed that it gets = speed + speed x bounce, + kick
        lda speed
        sta sx
        cmp #<SOFT
        lda speed+1
        sta sx+1
        sbc #>SOFT
        bcc @kick               ; slow: it rolls
        lda bnc
        FACTOR
        ldy speed
        MUL
        sta p1
        ldy speed+1
        MUL
        tay
        clc
        lda p0
        adc p1
        bcc :+
        iny
:       clc
        adc sx
        sta sx
        tya
        adc sx+1
        sta sx+1
@kick:  lda speed
        cmp frm
        lda speed+1
        sbc frm+1
        bcc @give
        clc
        lda sx
        adc kck
        sta sx
        lda sx+1
        adc kck+1
        sta sx+1
@give:  lda nxa
        FACTOR
        PRODUCT sx, nxs
        ldx #0
        jsr faster
        lda nya
        FACTOR
        PRODUCT sx, nys
        ldx #vy-vx
        jsr faster
        lda #0
        sta moved
        rts

; A, p0 = product; / 16, with the sign in Y, added to place X
shove:  lsr
        ror p0
        lsr
        ror p0
        lsr
        ror p0
        lsr
        ror p0
        cpy #0
        bmi @minus
        tay
        clc
        lda bx,x
        adc p0
        sta bx,x
        tya
        adc bx+1,x
        sta bx+1,x
        rts
@minus: sta p1
        sec
        lda bx,x
        sbc p0
        sta bx,x
        lda bx+1,x
        sbc p1
        sta bx+1,x
        rts

; A, p1 added to speed X, but no more than FASTEST
faster: tay
        clc
        lda vx,x
        adc p1
        sta vx,x
        tya
        adc vx+1,x
        sta vx+1,x
        bmi @back
        cmp #>FASTEST
        bcc @ok
        bne @max
        lda vx,x
        cmp #<FASTEST
        bcc @ok
@max:   lda #<FASTEST
        sta vx,x
        lda #>FASTEST
        sta vx+1,x
@ok:    rts
@back:  cmp #>-FASTEST
        bcc @min
        bne @ok
        lda vx,x
        cmp #<-FASTEST
        bcs @ok
@min:   lda #<-FASTEST
        sta vx,x
        lda #>-FASTEST
        sta vx+1,x
        rts

bits:   .byte 1, 2, 4, 8, 16
