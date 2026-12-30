; ---------------------------------------------------------------------------
; The game, 50 times a second in the interrupt.
;
; Left and right move the flippers, up both; so do the two shift keys. Down or fire pulls the plunger, letting go launches.
; Fire while the ball is on the table nudges it. Too much of that wakes Jotun.

; A to all six screens
.macro ALL_SCREENS AT, INDEX
.repeat 6, K
    .ifblank INDEX
        sta AT + K .mod 2 * $400 + K / 2 * $4000
    .else
        sta AT + K .mod 2 * $400 + K / 2 * $4000,INDEX
    .endif
.endrepeat
.endmacro

.enum
        PLAY                    ; the ball rolls, or lies in the starting lane
        WAIT                    ; it is lost: a moment's pause
        EATEN                   ; it is in Jotun's mouth
        OVER
        NAME                    ; one of the best: which name? These two are in title.s
        TITLE
.endenum
BALLS_EACH = 3
PULL    = 26                    ; frames of a full pull; each adds EACH to the speed, WEAKEST
NUDGE   = 100                   ; how much a nudge adds to the tilt: 256 is too much, 25 a second are forgotten
WARNING = 150
OVER_TIME = 150                 ; "game over", 1/12 second each. Then the title

game_init:
        lda #BALLS_EACH
        sta ball_no
        lda #0
        sta score
        sta score+1
        sta score+2
        sta saving
        jsr goals_init
new_ball:
        lda #0
        ldx #lost-vx
:       sta vx,x
        dex
        bpl :-
        sta charge
        sta state
        sta tilt
        sta tilted
        jsr goals_ball
        jsr in_lane
        lda started             ; the camera is there at once only for the first ball
        bne :+
        lda #6
        sta cam_j+1
        sta w_j
        inc started
:       lda #1
        sta score_due
        rts
in_lane:
        lda #<START_X
        sta bx
        lda #>START_X
        sta bx+1
        lda #<START_Y
        sta by
        lda #>START_Y
        sta by+1
        rts

game_frame:
        lda v_i
        cmp #NONE
        bne :+
        rts
:       lda state
        cmp #TITLE
        bne @game
        jsr controls
        lda #TITLES/2
        sta $de00
        jsr title_frame
        lda state               ; a game has just begun?
        bne @quiet
        jmp @on
@quiet: jsr shaking
        jmp game_sound
@game:  lda low_on
        beq @moved
        lda v_i                 ; the camera has moved: the upper flippers have to be there before the beam, the ball can take longer than that
        eor last_i
        sta view_new
        lda v_j
        eor last_j
        ora view_new
        sta view_new
        beq :+
        ldx #0
        jsr draw_flipper
        ldx #1
        jsr draw_flipper
:       jsr upper_flippers
@moved: jsr controls
        lda #0
        sta hit
        sta hard
        lda omen                ; Ragnarok begins
        beq :+
        lda #TITLES/2
        sta $de00
        jsr omen_frame
        bcs @quiet
        jmp @on                 ; the ball and the flippers are there again, but nothing moves yet
:       lda state
        bne @paused
        lda rail
        beq :+
        jsr ride
        jmp @held
:       jsr nudge
        lda tilted
        bne @held
        jsr plunger
        bcs @held               ; the ball lies on the plunger, and that is pulled
        jsr physics
        jsr unstick
        lda fresh               ; it comes on to the table: from now on it is saved for a while
        beq :+
        lda gate
        beq :+
        lda #0
        sta fresh
        lda #SAVED
        sta save
:       jsr enter
@held:  lda lost
        beq @wait
        lda tilted
        bne @wait
        lda #WAIT
        sta state
        lda #70
        sta timer
        lda #FX_LOST
        jsr fx
        lda save
        beq @wait
        lda #1
        sta saving
        lda #M_SAVED
        ldx #75
        jsr say
        jmp @on
@paused:
        lda #1                  ; no ball, but the flippers still move
        sta lost
        jsr physics_flippers
        lda state
        cmp #OVER
        beq @again
        bcs @name
        dec timer
        bne @wait
        cmp #EATEN
        bne :+
        lda #TITLES/2
        sta $de00
        jsr spit
@wait:  jmp @on
:       lda saving
        bne :+
        dec ball_no
        beq @end
:       jsr new_ball
        jmp @on
@name:  lda #TITLES/2
        sta $de00
        jsr name_frame
        jmp @on
@end:   lda #TITLES/2           ; one of the best scores?
        sta $de00
        jsr last_ball
        lda #0
        sta tilted
        lda state
        cmp #OVER
        bne @wait
        lda #OVER_TIME
        sta timer
        lda #M_OVER
        ldx #255
        jsr say
        jmp @on
@again: lda fire_new            ; fire: another game. Holding it since the last ball does not count
        bne @new
        lda frames              ; or after a while the title
        and #3
        bne @wait
        dec timer
        bne @wait
        lda #TITLES/2
        sta $de00
        jsr title_start
        jmp game_sound
@new:   jsr game_init
@on:    jsr shaking
        ldy #0                  ; do the flippers have to be placed anew?
        lda v_i
        cmp last_i
        beq :+
        sta last_i
        iny
:       lda v_j
        cmp last_j
        beq :+
        sta last_j
        iny
:       lda jolt
        cmp last_jolt
        beq :+
        sta last_jolt
        iny
:       sty view_new
        jsr place_ball          ; the sprites at the top of the screen first: the beam is on its way
        ldx #0
        jsr draw_flipper
        ldx #1
        jsr draw_flipper
        jsr upper_flippers
        ldx #2
        jsr draw_flipper
        ldx #3
        jsr draw_flipper
        lda low_on              ; a very long frame: the interrupt at line 145 was here before them. They begin after line 150
        beq :+
        lda $d011
        bmi :+
        lda $d012
        cmp #145
        bcc :+
        jsr lower_flippers
:       lda painting            ; the main program has the last rows' colours left, in a race with the beam: it does the rest after them
        sta owed
        beq game_rest
        rts
game_rest:
        jsr camera
        jsr glare
        jsr events
game_sound:
        jsr goals_frame
        jsr sound_frame
        jmp music_frame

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

; The picture jolts to the side with a nudge, and trembles while Jotun roars
shaking:
        lda tilted
        beq :+
        lda timer
        cmp #40
        bcc :+
        cmp #100
        bcs :+
        and #3
        bpl @set
:       ldx shake
        beq :+
        dec shake
:       lda jolts,x
@set:   sta jolt
        ora #$18
        sta $d016
        rts
jolts:  .byte 0, 1, 0, 2, 0, 4, 1, 5, 2

; Its eyes burn when the camera has arrived
glare:  lda tilted
        bne :+
        lda state               ; or its mouth is full
        cmp #EATEN
        bne @no
:       lda v_i
        cmp #ALONG-1
        bne @no
        lda v_j
        cmp #ASIDE/2
        bne @no
        lda painting            ; (the next picture's colours are on their way)
        bne @no
        lda timer
        lsr
        lsr
        and #3
        tax
        lda burn,x
        ldy #EYES-1
:       ldx eye_at,y
        sta $d800+80,x
        dey
        bpl :-
@no:    rts
burn:   .byte 9, 10, 15, 10

; ---------------------------------------------------------------------------
controls:
        lda $dc00
        eor #$1f
        and #$1f
        sta joy
        ldy #$ff                ; the shift keys
        sty $dc02
        ldx #0
        lda #$fd
        sta $dc00
        lda $dc01
        bmi :+
        ldx #4
:       lda #$bf
        sta $dc00
        lda $dc01
        and #$10
        bne :+
        txa
        ora #8
        tax
:       lda #$7f                ; space = fire
        sta $dc00
        lda $dc01
        and #$10
        bne :+
        txa
        ora #16
        tax
:       sty $dc00
        lda #0
        sta $dc02
        txa
        ora joy
        sta joy
        and #$12
        tax
        eor fire_old
        stx fire_old
        and fire_old
        sta fire_new
        lda tilted              ; Jotun holds the flippers
        beq :+
        lda #0
        sta joy
        sta button
        sta button+1
        rts
:       lda joy
        ldy #0                  ; up = both
        lsr
        bcc :+
        ldy #12
:       tya
        ora joy
        and #4
        tax
        lda button
        bne :+
        txa
        beq :+
        jsr flipper_sound
        ldx #4
:       stx button
        lda joy
        lsr
        lda joy
        bcc :+
        ora #8
:       and #8
        tax
        lda button+1
        bne :+
        txa
        beq :+
        jsr flipper_sound
        ldx #8
:       stx button+1
        rts

; -> carry set: the ball is held
plunger:
        lda bx+1
        cmp #115
        bcc @no
        lda by+1
        cmp #228
        bcc @no
        lda vy+1                ; it has come to rest there, or nearly
        bpl :+
        eor #$ff
:       cmp #3
        bcs @no
        lda joy
        and #$12
        beq @let_go
        lda charge
        cmp #PULL
        bcs :+
        inc charge
:       lda #TITLES/2
        sta $de00
        jsr show_power
        jsr in_lane             ; it goes down with the plunger
        lda charge
        lsr
        lsr
        lsr
        clc
        adc by+1
        sta by+1
        lda #0
        sta vx
        sta vx+1
        sta vy
        sta vy+1
        sta gate
        jsr physics_flippers
        sec
        rts
@let_go:
        lda charge
        bne :+
        lda vy+1                ; nothing happens: it just lies there
        bne @no
        jsr in_lane
        lda #0
        sta vy
        jsr physics_flippers
        sec
        rts
:
        jsr in_lane
        lda #<-WEAKEST
        sta vy
        lda #>-WEAKEST
        sta vy+1
:       sec
        lda vy
        sbc #EACH
        sta vy
        bcs :+
        dec vy+1
:       dec charge
        bne :--
        lda #FX_LAUNCH
        jsr fx
@no:    clc
        rts

; Only the flippers, one frame
physics_flippers:
        lda #4
        sta steps
:       jsr move_flippers
        dec steps
        bne :-
        rts

; ---------------------------------------------------------------------------
; Where the ball is seen in the picture that is on screen: 4 sprites
place_ball:
        lda lost
        beq :+
@hide:  lda #0
        sta ball_on
        rts
:       lda rail
        beq @flat
        lda v_i                 ; on the bridge: other tables, 32 places to a chunk
        and #31
        ora #$80
        sta goal+1
        lda v_i
        cmp #32
        lda #0
        sta goal
        adc #RAIL
        lsr
        sta $de00
        bcc :+
        lda goal+1
        ora #$20
        sta goal+1
:       ldy rs+1
        lda (goal),y
        sta push
        iny
        lda rs
        bpl :+
        lda (goal),y
        clc
        adc push
        ror
        sta push
:       lda push
        cmp #30
        bcc @hide
        cmp #250
        bcs @hide
        tya
        clc
        adc #127
        tay
        lda (goal),y
        jmp @scale
@off:   jmp @hide
@flat:  lda v_i                 ; its tables: 16 places to a chunk
        lsr
        lsr
        lsr
        lsr
        clc
        adc #PROJ
        lsr
        sta $de00
        lda v_i
        and #15
        ora #$40
        bcc :+
        ora #$10
:       asl
        sta goal+1              ; y on screen
        lda #0
        sta goal
        ldy by+1
        lda (goal),y
        sta sx+1
        iny                     ; and between here and the next
        lda (goal),y
        sec
        sbc sx+1
        bcs :+
        lda #0
:       FACTOR
        ldy by
        MUL
        clc
        adc sx+1
        sta push                ; y
        cmp #30
        bcc @off
        cmp #250
        bcs @off
        inc goal+1
        ldy by+1
        lda (goal),y            ; 1/64 pixels a unit
@scale: tax
        lda size_of,x
        sta size
        txa
        FACTOR
        ldx v_j                 ; x from the middle of the picture
        lda #0
        sta side
        lda bx
        sta p2
        lda bx+1
        sec
        sbc cam_x,x
        bcs :+
        dec side
        eor #$ff
        sta p1
        sec
        lda #0
        sbc p2
        sta p2
        lda p1
        adc #0
:       tay
        MUL                     ; x scale / 256, 16 bits
        sta sx+1
        lda p0
        sta sx
        ldy p2
        MUL
        clc
        adc sx
        sta sx
        bcc :+
        inc sx+1
:       lda #0                  ; / 64
        asl sx
        rol sx+1
        rol
        asl sx
        rol sx+1
        rol
        tax                     ; X, sx+1
        lda side
        bne @left
        clc
        lda sx+1
        adc #172
        sta sx
        txa
        adc #0
        jmp @have
@left:  sec
        lda #172
        sbc sx+1
        sta sx
        stx sx+1
        lda #0
        sbc sx+1
        bmi @hide_far
@have:  sta sx+1
        beq :+
        lda sx
        cmp #90
        bcc :+
@hide_far:
        jmp @hide
:       ldx #0                  ; the ball's three, then the shadow
        stx p1                  ; bits beyond 255
        lda push
        sta $d001
        sta $d003
        sta $d005
        lda sx
        sta $d000
        sta $d002
        sta $d004
        lda sx+1
        beq :+
        lda #7
        sta p1
:       ldx size
        clc
        lda push
        adc shade_y,x
        sta $d00f
        clc
        lda sx
        adc shade_x,x
        sta $d00e
        lda sx+1
        adc #0
        beq :+
        lda p1
        ora #$80
        sta p1
:       lda p1
        sta ball_hi
        ora flip_hi
        sta $d010
        ldy v_part              ; 4 sprites for each size, from $4e00
        dey
        bne :+
        ldy ball_mid,x          ; under the cartridge are only 5 of them
        bne ball_ptr
:       txa
        asl
        asl
        clc
        adc #BALL_SHAPE
        tay
ball_ptr:
.repeat 3, K
        sty $43f8+K
        iny
.endrepeat
        sty $43ff
        ldy #%10000111
        ldx #0
        lda rail
        beq :+
        ldy #%00000111          ; up there without its shadow
        bne @seen
:       ldx #BEHINDS-1          ; behind something high?
@high:  lda bx+1
        cmp behind_x0,x
        bcc :+
        cmp behind_x1,x
        bcs :+
        lda by+1
        cmp behind_y0,x
        bcc :+
        cmp behind_y1,x
        bcs :+
        ldx #%10000111
        bne @seen
:       dex
        bpl @high
        ldx #0
@seen:  stx $d01b
        lda logo_due            ; (are its shapes being loaded again?)
        beq :+
        ldy #0
:       sty ball_on
        rts

; ---------------------------------------------------------------------------
; The shape of flipper X -> slot Y. 128 bytes, four at a time
.macro COPY_SHAPE SHAPE, POSE, PTR
.scope
        lda POSE
        sta slot_pose,y
        lda SHAPE               ; 8 to a chunk
        lsr
        lsr
        lsr
        clc
        adc #SHAPES
        lsr
.if .xmatch({PTR}, {m_ptr})
        sta bank
.endif
        sta $de00
        lda #$80
        bcc :+
        lda #$a0
:       sta PTR+1
        lda SHAPE               ; + 1 KB each, + 512 for the right one, + 128 for each position
        and #7
        asl
        asl
        ora PTR+1
        sta PTR+1
        txa
        and #1
        asl
        ora PTR+1
        sta PTR+1
        lda POSE
        lsr
        ora PTR+1
        sta PTR+1
        sta from+2
        sta from+8
        sta from+14
        sta from+20
        lda #0
        ror
        sta PTR
        sta from+1
        ora #1
        sta from+7
        eor #65
        sta from+13
        ora #1
        sta from+19
        lda slot_hi,y           ; the parts of the table are in different VIC banks
        ldx SHAPE
        cpx #SHAPE_1
        bcc :+
        adc #$3f                ; (carry is set)
        cpx #SHAPE_2
        bcc :+
        adc #$3f
:       sta from+5
        sta from+11
        sta from+17
        sta from+23
        lda slot_lo,y
        sta from+4
        ora #1
        sta from+10
        eor #65
        sta from+16
        ora #1
        sta from+22
        tya
        pha
        cpx #SHAPE_1            ; (the slot is another place in each bank)
        bcc :+
        adc #11
        cpx #SHAPE_2
        bcc :+
        adc #11
:       pha
        lda rows_of,x
        sta new+1
        pla
        tax
        lda slot_rows,x         ; what was there has to go too
        pha
new:    lda #0
        sta slot_rows,x
        pla
        cmp new+1
        bcs :+
        lda new+1
:       tay
from:   lda $8000,y
        sta FLIPPERS,y
        lda $8000,y
        sta FLIPPERS,y
        lda $8000,y
        sta FLIPPERS,y
        lda $8000,y
        sta FLIPPERS,y
        dey
        dey
        bpl from
        pla
        tax
        ldy #63                 ; the spare bytes: y
        lda (PTR),y
        sta slot_y0,x
        ldy #127
        lda (PTR),y
        sta slot_y1,x
        lda SHAPE
        sta slot_shape,x
        txa
        tay
.if .xmatch({PTR}, {m_ptr})
        ldx m_k
.else
        ldx side
.endif
.endscope
.endmacro

; Flipper X: 0, 1 the upper left and right one, 2, 3 the lower ones. Gets its shape for this picture and position, if it has
; changed, and works out where its two sprites are
draw_flipper:
        stx side                ; most of the time nothing has changed
        txa
        and #1
        tay
        lda pose,y
        tay
        lda shown_of,y
        cmp last_pose,x
        bne :+
        ldy view_new
        bne :+
        rts
:       sta last_pose,x
        lda v_i
        cmp places,x
        bcs @hide
        tay                     ; where along x
        lda place_lo,y
        clc
        adc v_j
        sta p0
        lda place_hi,y
        adc #0
        ldy p0
        cpx #2
        bcs @low
        lsr                     ; from picture 256 on, the second half of the tables
        bcs @far
        lda up_xl,y
        cpx #0
        beq @x
        lda up_xr,y
        jmp @x
@far:   lda up_xl+256,y
        cpx #0
        beq @x
        lda up_xr+256,y
        jmp @x
        ; too far away
@hide:  txa
        asl
        tay
        lda #255
        sta at_y,y
        sta at_y+1,y
        rts
@low:   lda low_xl,y
        cpx #3
        bcc @x
        lda low_xr,y
@x:     cmp #0
        beq @hide               ; out of the picture to the side
        ldy #0
        asl
        bcc :+
        iny
        clc
:       adc jolt
        bcc :+
        iny
:       sty p1                  ; bit 8 of the left sprite
        sta p0
        txa
        asl
        tay
        lda p0
        sta at_x,y
        clc
        adc #24
        sta at_x+1,y
        lda p1
        adc #0
        asl
        ora p1                  ; bit 0 the left, bit 1 the right one
        tay
        lda bits_l,y
        cpx #1                  ; the right flippers' sprites are two further
        beq @two
        cpx #3
        bne :+
@two:   lda bits_r,y
:       sta p2
        ldy which,x
        lda flip_hi,y
        and keep,x
        ora p2
        sta flip_hi,y

        ldy v_i                 ; which shape?
        lda shape_up,y
        cpx #2
        bcc :+
        lda shape_low,y
        clc
:       ldy v_j
        adc third_of,y
        sta shape
        txa
        and #1
        tay
        lda pose,y
        tay
        lda shown_of,y
        sta shown
        txa                     ; is it in one of the three slots?
        tay
:       lda slot_shape,y
        cmp shape
        bne :+
        lda slot_pose,y
        cmp shown
        bne :+
        jmp flip_have
:       tya
        clc
        adc #4
        tay
        cpy #12
        bcc :--
        txa                     ; no: into one that is not on screen, and that the main program is not writing to
        tay
:       tya
        cmp front,x
        beq :+
        cmp loading
        bne flip_load
:       clc
        adc #4
        tay
        bne :--
flip_load:  COPY_SHAPE shape, shown, ptr
flip_have:  tya
        sta front,x
        asl
        adc #FLIP_SHAPE
        sta p0
        lda slot_y0,y
        sta p1
        lda slot_y1,y
        sta p2
        ldy v_i                 ; its shape is for a few places along: so much lower from this one
        lda drop_1,y
        cpx #1
        beq :+
        lda drop_0,y
        bcc :+
        lda drop_2,y
:       sta drop
        txa
        asl
        tay
        clc
        lda p2
        adc drop
        bcc :+
        lda #255
        clc
:       sta at_y+1,y
        lda p1
        adc drop
        bcc :+
        lda #255
:       sta at_y,y
        lda p0
        sta at_shape,y
        clc
        adc #1
        sta at_shape+1,y
        rts

; The main program does this for the next picture before it is shown: then the interrupt finds the shapes ready
preload_flippers:
        ldx #3
pre_each:  stx m_k
        ldy n_i
        tya
        cmp places,x
        bcc :+
        jmp pre_next
:       lda shape_up,y
        cpx #2
        bcc :+
        lda shape_low,y
        clc
:       ldy n_j
        adc third_of,y
        sta m_shape
        txa
        and #1
        tay
        lda pose,y
        tay
        lda shown_of,y
        sta m_pose
        txa                     ; there already?
        tay
:       lda slot_shape,y
        cmp m_shape
        bne :+
        lda slot_pose,y
        cmp m_pose
        bne :+
        jmp pre_next
:       tya
        clc
        adc #4
        tay
        cpy #12
        bcc :--
        txa                     ; into one that is not on screen. From now on the interrupt keeps away from it
:       cmp front,x
        bne :+
        clc
        adc #4
:       tay
        sty loading
        lda #NONE
        sta slot_shape,y
        tya
        cmp front,x             ; unless it has just taken this one: then the next. (No SEI: the band edges cannot wait)
        beq :--
        COPY_SHAPE m_shape, m_pose, m_ptr
        lda #NONE
        sta loading
pre_next:  ldx m_k
        dex
        bmi :+
        jmp pre_each
:       rts
places:   .byte UP_PLACES, UP_PLACES, LOW_PLACES, LOW_PLACES
which:    .byte 0, 0, 1, 1
keep:     .byte %01100000, %00011000, %01100000, %00011000
bits_l:   .byte 0, %00001000, %00010000, %00011000
bits_r:   .byte 0, %00100000, %01000000, %01100000
slot_lo:  .byte 0, 128, 0, 128, 0, 128, 0, 128, 0, 128, 0, 128
slot_hi:
.repeat 12, S
          .byte >FLIPPERS + S/2
.endrepeat

; Four sprites are the upper flippers at the top of the screen, and from the middle down the lower ones
.macro PAIR FIRST, HI, L
.repeat 4, K
        lda at_x+FIRST+K
        sta $d006+K*2
        lda at_y+FIRST+K
        sta $d007+K*2
        lda at_shape+FIRST+K
.ident(.sprintf("%s%d", L, K)):
        sta $43fb+K
.endrepeat
        lda ball_hi
        ora HI
        sta $d010
        rts
.endmacro
upper_flippers:
        lda v_i
        cmp #LOW_PLACES
        lda #0
        bcs :+
        lda #1
:       sta low_on
        lda ball_on
        ora #%01111000
        sta $d015
        PAIR 0, flip_hi, "ptr_u"
lower_flippers:                 ; from the interrupt at line 145
        PAIR 4, flip_hi+1, "ptr_l"

; The second line of the title. Also from that interrupt, so it cannot be in the cartridge
title_low:
        lda #0
        sta $d017
        sta $d01d
        ldx #7
        ldy #14
:       lda #TITLE_LOW_Y
        sta $d001,y
        lda small_x,x
        sta $d000,y
        lda #1                  ; white
        sta $d027,x
        txa
        clc
        adc #LOGO_SHAPE+LOGO_WIDE
        ALL_SCREENS $43f8, x
        dey
        dey
        dex
        bpl :-
        lda #%10000000
        sta $d010
        lda #$ff
        sta $d015
        rts
TITLE_LOW_Y = 162
small_x: .byte 88, 112, 136, 160, 184, 208, 232, <256

.segment "BSS"
at_x:     .res 8
at_y:     .res 8
at_shape: .res 8
front:    .res 4              ; the slot of each flipper that is on screen
slot_shape: .res 12
slot_pose:  .res 12
slot_y0:    .res 12
slot_y1:    .res 12
slot_rows:  .res 36             ; last byte that is used in a slot, in each of the three VIC banks
lying:      .res 1              ; frames that the ball has not moved
view_new:   .res 1              ; not 0 = another picture or jolt than in the frame before
last_i:     .res 1
last_j:     .res 1
last_jolt:  .res 1
last_pose:  .res 4
.segment "CODE"

; ---------------------------------------------------------------------------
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
:       lda rail                ; on the rails: far enough ahead that the ball stays in the picture
        beq @roll
        ldx rs+1
        cpx #TOP_OF_ROAD-14
        bcc @roll
        clc
        lda by+1
        adc #34
        bcc @there
        lda #255
        bcs @there
@roll:  lda vy+1                ; 8 frames ahead: speed / 128
        sta p1
        lda vy
        asl
        rol p1
        lda p1
        bmi @up
        clc
        adc by+1
        bcc @there
        lda #255
        bne @there
@up:    clc
        adc by+1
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
        ldx bx+1                ; aside: a little with the ball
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

; ---------------------------------------------------------------------------
; What the ball hit -> sounds, score
events: lda hit
        bne :+
        rts
:       lsr                     ; a wall?
        bcc @other
        ldx #TARGETS-1          ; or a rune stone or the hammer
@which: lda hit_x
        cmp target_x0,x
        bcc :+
        cmp target_x1,x
        bcs :+
        lda hit_y
        cmp target_y0,x
        bcc :+
        cmp target_y1,x
        bcc @target
:       dex
        bpl @which
        bmi @wall
@target:
        lda hard
        cmp #4
        bcc @wall
        cpx #TARGETS-1          ; the last one is the hammer
        bcs :+
        jsr stone_hit
        jmp @other
:       jsr hammer_hit
        jmp @other
@wall:  lda hard
        cmp #5
        bcc @other
        lda #FX_TAP
        jsr fx
@other: lda hit
        and #%0010
        beq :+
        lda #FX_BUMPER
        jsr fx
        lda #$01
        jsr add_hundreds
:       lda hit
        and #%0100
        beq @no
        lda hard
        cmp #>900
        bcc @no
        lda #FX_SLING
        jsr fx
        lda #$10
        ldx #0
        beq add
@no:    rts

add_hundreds:
        tax
        lda #0
; A = tens, X = hundreds, both BCD. Five times that in Ragnarok
add:    ldy fury
        bne @five
        ldy fury+1
        beq @once
@five:  ldy #4
        sty p0
        sta p1
@again: jsr @add
        lda p1
        dec p0
        bne @again
@once:  jsr @add
        lda #1
        sta score_due
        rts
@add:   sed
        clc
        adc score
        sta score
        txa
        pha
        adc score+1
        sta score+1
        lda score+2
        adc #0
        sta score+2
        cld
        pla
        tax
        rts
; Six digits in the middle, the balls that are left on the left. A digit is two characters above each other, from 224
show_score:
        ldy #0
        ldx #2
:       lda score,x
        lsr
        lsr
        lsr
        lsr
        jsr digit
        lda score,x
        and #15
        jsr digit
        dex
        bpl :-
        ldy #<-16
        lda ball_no
digit:  asl
        ora #224
        cpy #0
        bmi @left
        ALL_SCREENS $4011, y
        ora #1
        ALL_SCREENS $4011+40, y
        iny
        rts
@left:  ALL_SCREENS $4002
        ora #1
        ALL_SCREENS $4002+40
        rts
