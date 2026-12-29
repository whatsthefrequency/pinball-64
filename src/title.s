; ---------------------------------------------------------------------------
; The title screen, and the names of the three best players. This part stays in the cartridge, at $8000 in its own bank: the interrupt
; and the main program map it before they call it. Nothing in here may map another one.
;
; The camera sails over the table. The name of the game is 14 sprites: six wide ones, and below line 145 eight others (title_low,
; in game.s). They are in the flippers' slots, so there are no flippers on the title screen.

LOGO_SHAPE = FLIP_SHAPE
LOGO_WIDE  = 6
LOGO_SMALL = 8
LOGO_Y     = 96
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
title_start:
        lda #0
        sta $d015
        sta ball_on
        sta low_on
        sta logo_on
        sta tilted
        sta shake
        sta said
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
        lda #0                  ; play: the sprites are the ball's and the flippers' again
        sta $d015
        sta $d017
        sta $d01d
        sta $d010
        sta low_on
        sta logo_on
        lda #%01111000
        sta $d01c
        lda #NONE
        sta last_i
        ldx #7
:       lda sprite_colour,x
        sta $d027,x
        dex
        bpl :-
        lda #0                  ; the same key pulls the plunger, but not yet
        sta joy
        jmp game_init
title_top:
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

; Player number `page` of the best: place, score and name at the top of the screen
show_best:
        ldx #27
:       lda text_best,x
        sta text_buf,x
        dex
        bpl :-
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
        cpx #BEST
        bcc :+
        ldx #0
:       stx page
        lda #1
        sta score_due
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
        ldx #27
:       lda text_name,x
        sta text_buf,x
        dex
        bpl :-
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
:
.repeat 4, K
        lda logo + K*224,x
        sta FLIPPERS + K*224,x
        sta FLIPPERS + OTHER*256 + K*224,x
.endrepeat
        inx
        cpx #224
        bne :-
        ldx #11
:       lda #NONE
        sta slot_shape,x
        lda #62
        sta slot_rows,x
        sta slot_rows+12,x
        dex
        bpl :-
        lda #0
        sta logo_due
        lda #1
        sta logo_on
        rts

first_scores: .byte $00,$00,$03, $00,$00,$02, $00,$00,$01
.include "title.inc"
.segment "CODE"
