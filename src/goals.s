; ---------------------------------------------------------------------------
; What there is to do on the table: six rune stones, the rainbow bridge, Thor's hammer and Jotun's mouth. Each lights a lamp of
; the shield in the middle. All four: Ragnarok, everything counts five times for a while. Then it starts over.

THREE    = 3                    ; so many times over the bridge, or on the hammer
SAVED    = 200                  ; a ball that is lost so soon is given back; 25 a second
FURY     = 1000                 ; Ragnarok, 25 a second

.segment "BSS"
lamp_col:   .res LAMPS          ; colour of each lamp now
lamp_new:   .res LAMPS
painting:   .res 1              ; 1 = the main program writes colours, in a race with the beam
say_due:    .res 1              ; 1 = has to be shown
score_due:  .res 1
lamps_due:  .res 1
lamp_dirty: .res 1              ; 1 = one has changed: for the main program
runes:      .res 1              ; a bit for each stone
crossed:    .res 1
struck:     .res 1
goals:      .res 1              ; bits: runes, bridge, hammer, giant
fury:       .res 2              ; time left of Ragnarok
save:       .res 1              ; time left in which a lost ball is given back
saving:     .res 1              ; 1 = this one is
fresh:      .res 1              ; 1 = the ball has not been in play yet
rail:       .res 1              ; 1 = the ball is on the bridge ...
rs:         .res 2              ; ... at this point, 1/256 first
rv:         .res 2              ; so fast: 1024 = a point a frame
said:       .res 1              ; time that a message still stays
hint:       .res 1
.segment "CODE"

goals_init:                     ; a new game
        lda #0
        sta fury
        sta fury+1
        sta said
goals_again:
        lda #0
        sta runes
        sta crossed
        sta struck
        sta goals
        rts

goals_ball:                     ; a new ball
        lda saving              ; one that was given back is not saved again
        eor #1
        sta fresh
        lda #0
        sta rail
        sta save
        sta saving
        lda #M_START
        ldx #250
        jmp say

; ---------------------------------------------------------------------------
; Once a frame
goals_frame:
        lda frames
        and #1
        bne @lamps
        lda save
        beq :+
        dec save
:       lda tilt
        beq :+
        dec tilt
:       lda fury
        ora fury+1
        beq :+
        lda fury
        bne @low
        dec fury+1
@low:   dec fury
        lda fury
        ora fury+1
        bne :+
        jsr goals_again
        jsr next_hint
:       lda said                ; a message has been there long enough: a hint
        beq @lamps
        dec said
        bne @lamps
        jsr next_hint
@lamps: lda frames
        and #7
        cmp #1
        bne :+
        sta lamps_due           ; (A = 1)
:       lda painting
        bne @later
        lda say_due
        beq :+
        lda #0
        sta say_due
        jmp show_message
:       lda score_due
        beq :+
        lda #0
        sta score_due
        jmp show_score
:       lda lamps_due
        beq @later
        lda #0
        sta lamps_due
        jmp show_lamps
@later: rts

next_hint:
        lda state               ; the game is over
        cmp #OVER
        bne :+
        lda #M_OVER
        ldx #255
        jmp say
:       lda fury
        ora fury+1
        beq :+
        lda #M_RAGNAROK
        ldx #255
        jmp say
:       ldx hint                ; the next thing that has not been done
        ldy #4
@look:  inx
        txa
        and #3
        tax
        lda bit_of,x
        and goals
        beq @this
        dey
        bne @look
@this:  stx hint
        txa                     ; M_HINT .. M_HINT_GIANT are 0..3
        ldx #100
        jmp say

; ---------------------------------------------------------------------------
show_lamps:
        ldx #LAMPS-1
:       lda lamp_off,x
        sta lamp_new,x
        dex
        bpl :-
        lda state               ; nobody plays
        cmp #OVER
        bcs @chase
        lda fury
        ora fury+1
        beq @each
@chase: lda frames              ; all of them, one after the other
        lsr
        lsr
        lsr
        and #3
        sta p0
        ldx #LAMPS-1
:       txa
        and #3
        cmp p0
        beq :+
        jsr lamp_on
:       dex
        bpl :--
        jmp @saved
@each:  ldx #5
:       lda runes
        and bit_of,x
        beq :+
        jsr lamp_on
:       dex
        bpl :--
        lda crossed
        ldx #6
        jsr count_lamps
        lda struck
        ldx #9
        jsr count_lamps
        ldy #3
:       lda goals
        and bit_of,y
        beq :+
        ldx shield_of,y
        jsr lamp_on
:       dey
        bpl :--
        lda goals
        and #8
        bne :+
        lda frames
        and #16
        beq @saved
:       ldx #12
        jsr lamp_on
@saved: lda save
        beq @compare
        lda frames
        and #8
        beq @compare
        ldx #17
        jsr lamp_on
@compare:
        ldx #LAMPS-1
:       lda lamp_new,x
        cmp lamp_col,x
        beq :+
        sta lamp_col,x
        lda #1
        sta lamp_dirty
:       dex
        bpl :--
        rts
lamp_on:
        lda lamp_lit,x
        sta lamp_new,x
        rts
; A of the three lamps from X are on, and the next one blinks
count_lamps:
        sta p0
        ldy #0
@next:  cpy p0
        bcc @on
        bne @no
        lda frames
        and #16
        beq @no
@on:    jsr lamp_on
@no:    inx
        iny
        cpy #THREE
        bcc @next
        rts
bit_of:    .byte 1, 2, 4, 8, 16, 32
shield_of: .byte 13, 14, 15, 16

; ---------------------------------------------------------------------------
; Something is done: bit X of the shield, message A
done:   pha
        lda goals
        ora bit_of,x
        sta goals
        lda #1
        sta lamps_due
        lda #FX_GOAL
        jsr fx
        lda #$50
        jsr add_hundreds
        pla
        ldx goals
        cpx #15
        bne :+
        lda #<FURY
        sta fury
        lda #>FURY
        sta fury+1
        lda #FX_ROAR
        jsr fx
        lda #M_RAGNAROK
:       ldx #75
; Message A for X / 25 seconds
say:    stx said
        tax
        lda text_lo,x
        sta goal_ptr
        lda text_hi,x
        sta goal_ptr+1
        lda #1
        sta say_due
        rts
show_message:
        ldy #13
@first: lda (goal_ptr),y
        ALL_SCREENS $4000+26, y
        dey
        bpl @first
        ldy #27
@second:
        lda (goal_ptr),y
        ALL_SCREENS $4000+40+26-14, y
        dey
        cpy #14
        bcs @second
        rts

; Rune stone X was hit
stone_hit:
        stx p2
        lda #FX_STONE
        jsr fx
        ldx p2
        lda runes
        and bit_of,x
        bne @old
        lda runes
        ora bit_of,x
        sta runes
        ldx #1
        stx lamps_due
        cmp #63
        php
        lda #$10
        jsr add_hundreds
        plp
        bne :+
        lda goals
        and #1
        bne :+
        ldx #0
        lda #M_RUNES
        jmp done
:       rts
@old:   lda #$02
        jmp add_hundreds

hammer_hit:
        lda #FX_THUNDER
        jsr fx
        lda #4                  ; the table trembles
        sta shake
        lda #$20
        jsr add_hundreds
        ldx #2
; Over the bridge (X = 1) or on the hammer (X = 2) once more: the third time it is a goal
once_more:
        lda goals
        and bit_of,x
        bne @say
        inc crossed-1,x
        lda #1
        sta lamps_due
        lda crossed-1,x
        cmp #THREE
        bcc @say
        lda goal_text-1,x
        jmp done
@say:   lda more_text-1,x
        ldx #50
        jmp say
goal_text: .byte M_BRIDGE, M_HAMMER
more_text: .byte M_CROSSED, M_THUNDER

; ---------------------------------------------------------------------------
; Does the ball get on the bridge now, or into Jotun's mouth?
enter:  lda by+1
        cmp #MOUTH_LINE
        bcs :+
        jmp @mouth
:       cmp #IN_Y
        bcs @no
        cmp #IN_Y-22
        bcc @no
        lda bx+1
        cmp #IN_LEFT
        bcc @no
        cmp #IN_RIGHT
        bcs @no
        lda vy+1
        bmi @in
@no:    rts
@in:    inc rail
        sec                     ; its speed, in points of the bridge
        lda #0
        sbc vy
        sta p2
        lda #0
        sbc vy+1
        FACTOR
        ldy #RAIL_IN
        MUL
        sta rv+1
        lda p0
        sta rv
        sec                     ; and how far in it is already
        lda #0
        sbc by
        sta p2
        lda #IN_Y
        sbc by+1
        tay
        lda #RAIL_IN
        FACTOR
        MUL
        sta rs+1
        lda p0
        sta rs
        ldy p2
        MUL
        clc
        adc rs
        sta rs
        bcc :+
        inc rs+1
:       lda #0
        sta vx
        sta vx+1
        sta vy
        sta vy+1
        ldx rs+1
        jsr on_road
        lda #FX_RAIL
        jmp fx
@mouth: lda #EATEN
        sta state
        lda #110
        sta timer
        lda #FX_GROWL
        jsr fx
        lda goals
        and #8
        bne :+
        ldx #3
        lda #M_EATEN
        jsr done
        jmp @more
:       lda #M_EATEN
        ldx #60
        jsr say
@more:  lda #$10
        jmp add_hundreds

; It spits the ball out
spit:   lda #<MOUTH_X
        sta bx
        lda #>MOUTH_X
        sta bx+1
        lda #<MOUTH_Y
        sta by
        lda #>MOUTH_Y
        sta by+1
        lda #0
        sta lost
        sta state
        sta vy
        sta vx
        lda #>2800
        sta vy+1
        lda score               ; to the side a little, who knows how much
        lsr
        lsr
        lsr
        lsr
        eor frames
        and #7
        sec
        sbc #4
        asl
        sta vx+1
        lda #FX_LAUNCH
        jmp fx

; A frame on the bridge
ride:   jsr physics_flippers
        ldx rs+1
        ldy #0
        lda slope,x
        bpl :+
        dey
:       clc
        adc rv
        sta rv
        tya
        adc rv+1
        sta rv+1
        cpx #TOP_OF_ROAD        ; downhill it does not get too fast
        bcc @move
        cmp #>RAIL_FASTEST
        bcc @move
        bne @most
        lda rv
        cmp #<RAIL_FASTEST
        bcc @move
@most:  lda #<RAIL_FASTEST
        sta rv
        lda #>RAIL_FASTEST
        sta rv+1
@move:  lda rv+1                ; + speed / 4
        cmp #$80
        ror
        sta p1
        lda rv
        ror
        sta p0
        lda p1
        cmp #$80
        ror
        sta p1
        ror p0
        clc
        lda rs
        adc p0
        sta rs
        lda rs+1
        adc p1
        sta rs+1
        bpl @there
        cmp #$c0                ; back out at the bottom, or beyond the end?
        bcs @back
@end:   lda #0
        sta rail
        sta vx
        sta vx+1
        ldx #127                ; the end of the road
        jsr on_road
        lda rv
        sta vy
        lda rv+1
        sta vy+1
        lda #$30
        jsr add_hundreds
        ldx #1
        jmp once_more
@back:  lda #0
        sta rail
        sta vx
        sta vx+1
        sta rs                  ; its beginning
        tax
        jsr on_road
        sec                     ; the speed turned round, x 2
        lda #0
        sbc rv
        sta vy
        lda #0
        sbc rv+1
        asl vy
        rol
        sta vy+1
        rts
@there: cmp #127
        bcs @end
        tax
; Where point X, rs is: half way to the next if it is beyond that
on_road:
        lda road_x_lo,x
        sta bx
        lda road_x_hi,x
        sta bx+1
        lda road_y_lo,x
        sta by
        lda road_y_hi,x
        sta by+1
        lda rs
        bpl :+
        clc
        lda bx
        adc road_x_lo+1,x
        sta bx
        lda bx+1
        adc road_x_hi+1,x
        ror
        sta bx+1
        ror bx
        clc
        lda by
        adc road_y_lo+1,x
        sta by
        lda by+1
        adc road_y_hi+1,x
        ror
        sta by+1
        ror by
:       rts
