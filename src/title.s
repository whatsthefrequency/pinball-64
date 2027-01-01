; ---------------------------------------------------------------------------
; The title screen, the names of the three best players, and much of the game that needs no speed. With multi.s this part stays in the cartridge,
; at $8000 in its own bank: map_title before it is called. What it calls may map another one only if that puts it back: far_physics, far_project.
;
; The camera sails over the table. The name of the game is 14 sprites: six wide ones, and below line 145 eight others (title_low,
; in game.s). They are in the flippers' slots, so there are no flippers on the title screen.

LOGO_SHAPE = FLIP_SHAPE
LOGO_WIDE  = 6
LOGO_SMALL = 8
LOGO_Y     = 96
CREDIT     = FLIPPERS + (LOGO_WIDE+LOGO_SMALL)*64      ; two texts of three sprites, in the border below the picture
CREDIT_Y   = 3                  ; the beam is there in line 259 first
SPEED_I    = 94                 ; steps of the two waves the camera follows: 256 = one of 256 a frame
SPEED_J    = 146
NAME_WAIT  = 18                 ; a key that is held: frames until the next letter, and then between them
NAME_AGAIN = 6
BEST       = 3

.segment "BSS"
best_score: .res BEST*3         ; as the score, lowest digits first
best_name:  .res BEST*3         ; letters, 0 = A
name:       .res 3
name_at:    .res 1              ; the letter being chosen
name_hold:  .res 1
best_at:    .res 1              ; the place in the list
logo_due:   .res 1              ; 1 = the main program has to load it
logo_on:    .res 1
wave_i:     .res 2
wave_j:     .res 2
page:       .res 1              ; whose name is shown
text_buf:   .res 28

.segment "TITLE"
; Once, when the machine is switched on
title_boot:
        ldx #BEST*3-1
:       lda first_scores,x
        sta best_score,x
        lda first_names,x
        sta best_name,x
        dex
        bpl :-
        ldx #LOW_SIZE           ; the tables that are in low memory
:       lda low_tables-1,x
        sta LOW_AT-1,x
        dex
        bne :-
title_start:
        lda #0
        sta $d015
        sta ball_on
        sta low_on
        sta logo_on
        sta tilted
        sta shake
        sta said
        sta level
        sta rail
        sta fury
        sta fury+1
        sta save
        sta page
        lda #1
        sta lost
        sta timer
        sta logo_due
        lda #TITLE
        sta state
        rts

; Who made it, and when: in turn, 2.6 seconds each. Called at the last lines of the picture
title_credit:
        lda #0
        sta $d01c
        sta $d010
        lda #%00000111
        sta $d015
        sta $d01d
        lda #CREDIT_SHAPE
        bit frames
        bpl :+
        lda #CREDIT_SHAPE+3
:       ldx #0
        ldy #0
@next:  ALL_SCREENS $43f8, x
        pha
        lda credit_x,x
        sta $d000,y
        lda #CREDIT_Y
        sta $d001,y
        pla
        clc
        adc #1
        iny
        iny
        inx
        cpx #3
        bne @next
        rts
CREDIT_SHAPE = (CREDIT - $4000) / 64
credit_x: .byte 112, 160, 208

; Once a frame, while state = TITLE
title_frame:
        clc                     ; the camera: along and aside in waves of their own
        lda wave_i
        adc #SPEED_I
        sta wave_i
        bcc :+
        inc wave_i+1
        clc
:       lda wave_j
        adc #SPEED_J
        sta wave_j
        bcc :+
        inc wave_j+1
:       ldy wave_i+1
        lda sail_i_lo,y
        sta goal
        lda sail_i_hi,y
        sta goal+1
        ldx #0
        jsr glide
        ldy wave_j+1
        lda sail_j_lo,y
        sta goal
        lda sail_j_hi,y
        sta goal+1
        ldx #cam_j-cam_i
        jsr glide
        jsr pick
        lda frames              ; every 2.6 seconds the next of the best
        and #1
        bne :+
        dec timer
        bne :+
        lda #64
        sta timer
        jsr show_best
:       lda logo_on
        bne :+
        rts
:       lda fire_new
        beq title_top
        jsr own_sprites         ; play
        lda #0                  ; the same key pulls the plunger, but not yet
        sta joy
        jmp game_init
title_top:
:       lda $d011               ; not before the beam is through the credit in the border
        bmi :+
        lda $d012
        cmp #LINE_CREDIT
        bcs :-
.if NTSC                        ; (the last line is 262: it ends at the top)
        cmp #CREDIT_Y+22-7
        bcc :-
        bcs :++
:       bmi :--
.else
        bcc :++
:       lda $d012
        cmp #CREDIT_Y+22         ; and through the empty lines of its sprites
        bcc :--
.endif
:       lda $d011               ; 25 rows: the border closes again
        and #$7f                ; (that bit is the next interrupt's line, not the beam's)
        ora #%00001000
        sta $d011
        ldx #LOGO_WIDE-1
        ldy #LOGO_WIDE*2-2
:       lda wide_x,x
        sta $d000,y
        lda #LOGO_Y
        sta $d001,y
        lda #7
        sta $d027,x
        txa
        clc
        adc #LOGO_SHAPE
        ALL_SCREENS $43f8, x
        dey
        dey
        dex
        bpl :-
        lda #%00100000
        sta $d010
        lda #$ff
        sta $d01c
        lda #%00111111
        sta $d017
        sta $d01d
        sta $d015
        lda #0
        sta $d01b
        lda #$80                ; the others at line 145
        sta low_on
        rts
wide_x: .byte 40, 88, 136, 184, 232, <280

; M, or on the title up with the joystick: the music off, or on again
music_key:
        lda frames              ; (every other frame will do)
        lsr
        bcs @out
        lda m_line
        eor #$ff
        and #$10
        ldx state
        cpx #TITLE
        bne :+
        sta p0
        lda joy
        and #1
        ora p0
:       cmp keys_old
        beq :+
        sta keys_old
        tax                     ; only when it is pressed, not when it is let go
        bne :++
:
@out:   rts
:       jsr music_switch
        lda quiet
        beq :+
        lda #FX_BUMPER          ; this is what it sounds like now
        jsr fx
:       lda state
        cmp #TITLE
        bne :+
        lda #128                ; seen at once
        sta timer
        jmp show_music
:       lda quiet
        clc
        adc #M_MUSIC_ON
        .assert M_MUSIC_OFF = M_MUSIC_ON+1, error
        ldx #40
        jmp say

; The sprites are the ball's and the flippers' again
own_sprites:
        lda $d011
        and #$7f                ; (that bit is the next interrupt's line, not the beam's)
        ora #%00001000
        sta $d011
        lda #0
        sta $d015
        sta $d017
        sta $d01d
        sta $d010
        sta low_on
        sta logo_on
        lda #3                  ; the letters were where the ball is, in the middle part
        sta logo_due
        lda #%01111000
        sta $d01c
        lda #NONE
        sta last_i
        jmp own_colours

; Ragnarok begins: its name is hammered on to the table, a letter four times a second. -> C = 1: the ball and the flippers are away
OMEN_BACK = 25                  ; they come back so long before the game goes on
OMEN_Y    = 101                 ; between two band edges
omen_frame:
        ldx omen
        dec omen
        cpx #OMEN
        bne :+
        lda #2
        sta logo_due
        lda #0
        sta $d015
        sta ball_on
        sta low_on
@big:   sec
        rts
:       cpx #OMEN_BACK
        bcc @out
        bne :+
        jsr own_sprites
        lda #1                  ; and then there are more balls
        sta multi
        lda #MORE
        sta queue
        lda #45
        sta spit_in
        clc
@out:   rts
:       lda logo_on             ; not loaded yet
        beq @big
        lda #0
        sta $d01b
        sta $d01d
        lda #$ff
        sta $d017
        sta $d01c
        lda #%10000000
        sta $d010
        lda frames              ; a glint runs over them
        lsr
        and #31
        sta p0
        ldx #7
        ldy #14
:       lda word_x,x
        sta $d000,y
        lda #OMEN_Y
        sta $d001,y
        lda #7
        sta $d027,x
        txa
        clc
        adc #LOGO_SHAPE
        ALL_SCREENS $43f8, x
        dey
        dey
        dex
        bpl :-
        ldx p0
        cpx #8
        bcs :+
        lda #1
        sta $d027,x
:       lda omen                ; and when they are all there he roars
        cmp #ROAR_AT
        bne :+
        lda #FX_ROAR
        jsr fx
:       sec
        lda #OMEN-8
        sbc omen
        bcs :+
        lda #0
:       tay
        ldx SHR4,y              ; so many letters are there
        .assert LETTER_EACH = 16 .and FX_HAMMER_LAST = FX_HAMMER+1, error
        beq :+
        cpx #9
        bcs :+
        tya
        and #LETTER_EACH-1      ; each is a blow of the hammer, and the last one rings
        bne :+
        cpx #8
        lda #FX_HAMMER
        adc #0
        jsr fx
:       lda letters_on,x
        sta $d015
        sec
        rts
word_x:     .byte 60, 92, 124, 156, 188, 220, 252, <284
letters_on: .byte 0, 1, 3, 7, 15, 31, 63, 127, 255, 255, 255, 255     ; up to (OMEN-8-OMEN_BACK) / LETTER_EACH

; Player number `page` of the best: place, score and name at the top of the screen
show_best:
        lda page
        cmp #BEST
        bcs show_music
        ldy #27
        jsr copy_text
        lda page
        asl
        adc page
        tax
        ldy #0
:       lda best_score,x
        sta score,y
        lda best_name,x
        clc
        adc #LETTER
        sta text_buf+24,y
        inx
        iny
        cpy #3
        bne :-
        ldx page
        inx
        stx ball_no
        stx page
        lda #1
        sta score_due
        bne show_text
; The text that ends at text_best + Y -> text_buf
copy_text:
        ldx #27
:       lda text_best,y
        sta text_buf,x
        dey
        dex
        bpl :-
        rts
        .assert text_name-text_best+27 < 256, error
; After them: is there music, and how to switch it
show_music:
        ldy #text_music-text_best+27
        jsr copy_text
        lda quiet
        beq :+
        lda #LETTER+'F'-'A'     ; ON -> OFF
        sta text_buf+24
        sta text_buf+25
:       lda #0
        sta page
; text_buf -> the screen, soon
show_text:
        lda #<text_buf
        sta goal_ptr
        lda #>text_buf
        sta goal_ptr+1
        lda #1
        sta say_due
        lda #0
        sta said
        rts

; The game is over. One of the best? Then the player's name is asked for
last_ball:
        lda #0
        sta fury
        sta fury+1
        sta level
        ldx #0
        ldy #0                  ; Y: place, X: its score
@place: lda best_score,x        ; less than this score? Equal is not enough
        cmp score
        lda best_score+1,x
        sbc score+1
        lda best_score+2,x
        sbc score+2
        bcc @more
        inx
        inx
        inx
        iny
        cpy #BEST
        bne @place
        lda #OVER
        sta state
        rts
@more:  sty best_at
        lda #FX_KNOCKER
        jsr fx
        lda #NAME
        sta state
        lda #0
        sta name
        sta name+1
        sta name+2
        sta name_at
        sta name_hold
; Name, with the letter that is being chosen blinking
show_name:
        ldy #text_name-text_best+27
        jsr copy_text
        ldx #2
:       lda name,x
        clc
        adc #LETTER
        sta text_buf+25,x
        dex
        bpl :-
        lda frames
        and #16
        beq :+
        ldx name_at
        lda #0
        sta text_buf+25,x
:       jmp show_text

; Once a frame, while state = NAME: left and right choose a letter, fire takes it
name_frame:
        lda frames
        and #15
        bne :+
        jsr show_name
:       lda fire_new
        beq @keys
        inc name_at
        lda name_at
        cmp #3
        bcs :+
        jmp show_name
:
        lda best_at             ; the others move down
        asl
        adc best_at
        sta p0
        ldx #BEST*3-1
:       cpx p0
        bcc @here
        cpx #3
        bcc @here
        lda best_score-3,x
        sta best_score,x
        lda best_name-3,x
        sta best_name,x
        dex
        bpl :-
@here:  ldx p0
        ldy #0
:       lda score,y
        sta best_score,x
        lda name,y
        sta best_name,x
        inx
        iny
        cpy #3
        bne :-
        jmp title_start
@keys:  lda joy
        and #4+8
        beq @none
        cmp #4+8
        beq @none
        tay
        lda name_hold
        beq @step
        dec name_hold
        bne @out
        lda #NAME_AGAIN
        bne @set
@step:  lda #NAME_WAIT
@set:   sta name_hold
        ldx name_at
        tya
        and #4
        bne @left
        inc name,x
        lda name,x
        cmp #26
        bcc @show
        lda #0
        sta name,x
        beq @show
@left:  dec name,x
        bpl @show
        lda #25
        sta name,x
@show:  jsr show_name           ; (seen at once, even if it was in the dark half of its blinking)
        ldx name_at
        lda name,x
        clc
        adc #LETTER
        sta text_buf+25,x
        rts
@none:  lda #0
        sta name_hold
@out:   rts

; The main program: the logo's shapes for both halves of the table, instead of the flippers'
load_logo:
        ldx #0
        lda logo_due
        cmp #2
        beq @word
        bcs @ball
:
.assert CREDIT = FLIPPERS + 14*64, error, "the logo's shapes and who made it are one piece"
.repeat 5, K
        lda logo + K*256,x
        sta FLIPPERS + K*256,x
        sta FLIPPERS + $4000 + K*256,x
        sta FLIPPERS + $8000 + K*256,x
.endrepeat
        inx
        bne :-
        beq @loaded
@ball:
.repeat MID_BALLS, K
        lda $4e00 + (.ident(.sprintf("MID_SIZE_%d", K)))*256,x
        sta $8000 + (.ident(.sprintf("MID_PAGE_%d", K)))*256,x
.endrepeat
        inx
        bne @ball
        stx logo_due
        rts
@word:
.repeat 4, K
        lda word + K*224,x
        sta FLIPPERS + K*224,x
        sta FLIPPERS + $4000 + K*224,x
        sta FLIPPERS + $8000 + K*224,x
.endrepeat
        inx
        cpx #224
        bne @word
@loaded:
        ldx #11
:       lda #NONE
        sta slot_shape,x
        lda #62
        sta slot_rows,x
        sta slot_rows+12,x
        sta slot_rows+24,x
        dex
        bpl :-
        lda #0
        sta logo_due
        lda #1
        sta logo_on
        rts

; The colours of the lamps as they should be now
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
        ldx glow
        beq :+
        lsr                     ; (with several balls half as often, as lamps_each says)
:       lsr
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
shield_of: .byte 13, 14, 15, 16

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

; The ball lies still for 2.5 seconds, balanced on something: the table shakes by itself. Not if a flipper is held, or at the lower ones
unstick:
        lda button
        ora button+1
        bne @moves
        lda gate
        beq @moves
        lda by+1
        cmp #200
        bcs @moves
        ldx vx+1                ; slower than 256 both ways?
        inx
        cpx #2
        bcs @moves
        ldx vy+1
        inx
        cpx #2
        bcs @moves
        inc lying
        bpl @out
        lda #>-2500
        sta vy+1
        lda frames
        and #4
        sec
        sbc #2
        sta vx+1
        lda #8
        sta shake
        lda #FX_NUDGE
        jsr fx
@moves: lda #0
        sta lying
@out:   rts

; ---------------------------------------------------------------------------
; Fire while the ball is on the table: a push up and to the side. Left or right with it says to which side; else away from
; the wall, or in the middle away from the gap between the flippers
nudge:  lda fire_new
        and #16
        beq @no
        lda gate
        beq @no
        lda #8
        sta shake
        lda tilt
        clc
        adc #NUDGE
        sta tilt
        bcs @tilt
        ldx #FX_NUDGE
        cmp #WARNING
        bcc :+
        lda #M_GROWL            ; the next one is too much
        ldx #60
        jsr say
        ldx #FX_GROWL
:       txa
        jsr fx
        lda #<-NUDGE_UP
        sta p1
        lda #>-NUDGE_UP
        ldx #vy-vx
        jsr faster
        ldy #0                  ; 0 = to the right
        lda joy
        and #LEFT_KEY|RIGHT_KEY
        cmp #LEFT_KEY
        beq @left
        cmp #RIGHT_KEY
        beq @right
        lda bx+1
        cmp #MIDDLE-12
        bcc @right
        cmp #MIDDLE
        bcc @left
        cmp #MIDDLE+12
        bcc @right
@left:  lda #<-NUDGE_SIDE
        sta p1
        lda #>-NUDGE_SIDE
        bne @push
@right: lda #<NUDGE_SIDE
        sta p1
        lda #>NUDGE_SIDE
@push:  ldx #0
        jmp faster
@no:    rts
@tilt:  inc tilted              ; Jotun wakes up: the ball is lost, and the camera flies to its face
        inc lost
        lda #WAIT
        sta state
        lda #130
        sta timer
        lda #FX_ROAR
        jsr fx
        lda #M_TILT
        ldx #90
        jmp say
LEFT_KEY   = 4
RIGHT_KEY  = 8
NUDGE_UP   = 1300
NUDGE_SIDE = 1100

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
@in:    lda rail                ; (of several balls one is there already: back)
        beq :+
        sec
        lda #0
        sbc vy
        sta vy
        lda #0
        sbc vy+1
        sta vy+1
        rts
:       inc rail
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
        jsr add_hundreds
        lda multi               ; several balls: no time for that now
        beq :+
        jmp spit
:       rts

; The camera glides after the ball, and looks a little ahead of it
camera: lda state               ; to Jotun's face
        cmp #EATEN
        beq @giant
        lda tilted
        beq :+
@giant:
        lda #0
        sta goal
        lda #ALONG-1
        sta goal+1
        ldx #0
        jsr glide
        lda #0
        sta goal
        lda #ASIDE/2
        sta goal+1
        jmp @aside
:       lda lost
        beq :+
        rts
:       jsr look_at
        lda see_rail            ; on the rails: far enough ahead that the ball stays in the picture
        beq @roll
        ldx rs+1
        cpx #TOP_OF_ROAD-14
        bcc @roll
        clc
        lda see_y
        adc #34
        bcc @there
        lda #255
        bcs @there
@roll:  lda see_v+1              ; 8 frames ahead: speed / 128
        sta p1
        lda see_v
        asl
        rol p1
        lda p1
        bmi @up
        clc
        adc see_y
        bcc @there
        lda #255
        bne @there
@up:    clc
        adc see_y
        bcs @there
        lda #0
@there: tax
        lda cam_of,x            ; 1/4 places
        sta goal+1
        lda #0
        lsr goal+1
        ror
        lsr goal+1
        ror
        sta goal
        ldx #0
        jsr glide
        ldx see_x               ; aside: a little with the ball
        lda aside_of,x          ; 1/32 places
        ldx #0
        stx goal+1
.repeat 3
        asl
        rol goal+1
.endrepeat
        sta goal
@aside: ldx #cam_j-cam_i
        jsr glide
pick:   ; the picture to show: it changes when the camera is well on its way to the next
        lda cam_i
        ldx cam_i+1
        ldy w_i
        jsr choose
        stx w_i
        lda cam_j
        ldx cam_j+1
        ldy w_j
        jsr choose
        stx w_j
        rts

; Camera X: an eighth of the way to the goal
glide:  sec
        lda goal
        sbc cam_i,x
        sta p0
        lda goal+1
        sbc cam_i+1,x
.repeat 3
        cmp #$80
        ror
        ror p0
.endrepeat
        sta p1
        clc
        lda cam_i,x
        adc p0
        sta cam_i,x
        lda cam_i+1,x
        adc p1
        sta cam_i+1,x
        rts

; X.A = place, Y = picture now -> X = picture: the nearest, but stays if it is less than .65 away
choose: sty p0
        cpx p0
        beq @stay_or_next
        bcs @above
        inx                     ; below: X + 1 = Y?
        cpx p0
        bne @near               ; no
        cmp #<(256 - 166)       ; yes: stay while it is less than .65 below
        bcs @done
        dex
        rts
@near:  dex
@above: cmp #128                ; round
        bcc @done
        inx
@done:  rts
@stay_or_next:
        cmp #166
        bcc @done
        inx
        rts


; While the plunger is pulled: how far, next to the score. 13 blocks, two frames each. A soft launch is green, more is yellow
POWER_AT = $4000+26
show_power:
        lda #50                 ; it stays 2 seconds
        sta said
        ldx #13
:       lda text_power,x
        ALL_SCREENS POWER_AT, x
        dex
        bpl :-
        lda charge
        clc
        adc #1
        lsr
        sta p0                  ; blocks
        lda #0
        ALL_SCREENS POWER_AT+40+13
        ldx #12
@block: lda #BLOCK
        ALL_SCREENS POWER_AT+40, x
        lda #6                  ; blue: not yet
        cpx p0
        bcs @set
        lda #7
        cpx #(SOFT_PULL+1)/2
        bcs @set
        lda #5
@set:   sta $d800+40+26,x
        dex
        bpl @block
        rts

first_scores: .byte $00,$00,$03, $00,$00,$02, $00,$00,$01
.include "title.inc"
.segment "CODE"
