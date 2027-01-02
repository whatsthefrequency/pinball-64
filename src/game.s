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
HARD    = 12                    ; a wall that is hit faster than this is heard better
OVER_TIME = 150                 ; "game over", 1/12 second each. Then the title

game_init:
        lda #FX_START
        jsr fx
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

.if NTSC                        ; in the pictures before this one the flippers are placed before the game: American frames are so short
EARLY    = UP_PLACES            ; that the upper ones alone can be too late as well
.else
EARLY    = LOW_PLACES
.endif
.ifndef LATE_ALL
LATE_ALL = 5 + 25 * NTSC
.endif
.ifndef LATE_UP                 ; (see in_time) four shapes to copy take about 100 lines, two 50
LATE_UP  = 0
.endif
.ifndef LATE_LOW
LATE_LOW = 50
.endif
game_frame:
        lda v_i
        cmp #NONE
        bne :+
        rts
:       lda state
        cmp #TITLE
        bne gf_game
        jsr keys
        jsr title_frame
        lda state               ; a game has just begun?
        bne gf_quiet
        jmp gf_on
gf_game:
        lda glow                ; several balls: they come first, where they were at the end of the last frame, while the beam is
        beq :+                  ; below the picture
        lda omen                ; (not under Ragnarok's name)
        cmp #OMEN_BACK
        bcs :+
        jsr map_title
        jsr place_all
:       lda low_on
        ora glow
        bne :+
        lda omen                ; (its big letters are these sprites)
        bne gf_moved
        lda v_i                 ; low_on is still the last picture's: can the lower ones be seen now?
        cmp #EARLY
        bcs gf_moved
:       jsr new_view            ; the camera has moved: the upper flippers have to be there before the beam, the ball can take longer than that
        beq :+
        jsr draw_up
        jsr upper_flippers      ; (not after the lower ones' shapes: the beam may be there by then)
        jsr draw_low
        jmp gf_moved
:       jsr upper_flippers
gf_moved:
        lda painting            ; and if the main program still has colours to write, all the rest is done after them
        beq game_go
        lda omen
        bne game_go
        lda glow
        bne gf_owe
        lda $d011               ; with one ball only if the flippers were moving, so that their shapes had to be copied: that takes
        bmi game_go             ; so long that the beam would get to the colours first
        lda $d012
        cmp #LINE_FLIP
        bcs game_go
        cmp #LATE_ALL
        bcc game_go
        jsr map_title
        jsr place_ball          ; where it was, but in this picture
        ldx #LINE_LOW-4         ; (not over the lower flippers)
        jsr above
        bcc gf_owe
        jsr upper_flippers
gf_owe: lda #OWED_ALL
        sta owed
        rts
gf_quiet:
        jsr shaking
        jmp game_sound
game_go:
        jsr keys                ; (the title's bank, from here until the flippers are drawn: who maps another one puts it back)
        lda #0
        sta hit
        sta hard
        lda omen                ; Ragnarok begins
        beq :+
        jsr omen_frame
        bcs gf_quiet
        jmp gf_on                 ; the ball and the flippers are there again, but nothing moves yet
:       lda state
        bne gf_paused
        jsr before
        lda rail
        beq :+
        jsr ride
        jmp gf_held
:       jsr nudge
        lda tilted
        bne gf_held
        jsr plunger
        bcs gf_held               ; the ball lies on the plunger, and that is pulled
        jsr far_physics
        jsr after
gf_held:
        lda multi
        beq :+
        jsr more_balls
:       lda lost
        beq gf_wait
        lda tilted
        bne gf_wait
        lda #WAIT
        sta state
        lda #70
        sta timer
        lda #FX_LOST
        jsr fx
        lda save
        beq gf_wait
        lda #1
        sta saving
        lda #M_SAVED
        ldx #75
        jsr say
        jmp gf_on
gf_paused:
        lda #1                  ; no ball, but the flippers still move
        sta lost
        jsr physics_flippers
        lda state
        cmp #OVER
        beq gf_again
        bcs gf_name
        dec timer
        bne gf_wait
        cmp #EATEN
        bne :+
        jsr spit
gf_wait:
        jmp gf_on
:       lda saving
        bne :+
        dec ball_no
        beq gf_end
:       lda #FX_SERVE
        jsr fx
        jsr new_ball
        jmp gf_on
gf_name:
        jsr name_frame
        jmp gf_on
gf_end: jsr last_ball           ; one of the best scores?
        lda #0
        sta tilted
        lda state
        cmp #OVER
        bne gf_wait
        lda #OVER_TIME
        sta timer
        lda #M_OVER
        ldx #255
        jsr say
        jmp gf_on
gf_again:
        lda fire_new            ; fire: another game. Holding it since the last ball does not count
        bne gf_new
        lda frames              ; or after a while the title
        and #3
        bne gf_wait
        dec timer
        bne gf_wait
        jsr title_start
        jmp game_sound
gf_new: jsr game_init
gf_on:  jsr shaking
        jsr new_view            ; do the flippers have to be placed anew?
        lda jolt
        cmp last_jolt
        beq :+
        sta last_jolt
        inc view_new
:       jsr place_balls         ; the sprites at the top of the screen first: the beam is on its way
        ldx #LATE_UP
        jsr in_time
        bcc :+
        jsr draw_up
:
        ldx #LINE_LOW-4         ; not if the beam is at the lower ones: those are the same sprites. Then at the beginning of the next frame
        jsr above
        bcc :+
        jsr upper_flippers
:       ldx #LATE_LOW
        jsr in_time
        bcc :+
        jsr draw_low
:       ldx #LINE_LOW-1         ; a very long frame: the interrupt at LINE_LOW was here before them. They begin after line 150
        jsr above
        bcs :+
        jsr lower_flippers
:       lda painting            ; (0 or OWED_REST) the main program has the last rows' colours left, in a race with the beam: it does the rest after them
        sta owed
        beq game_rest
        rts
; Is there another picture than in the frame before? -> view_new and Z = 0
new_view:
        ldy #0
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
:       sty view_new
        tya
        rts
; C = 0: the main program still has colours to write, and the beam is below line X. The flippers were already placed in this
; picture at the beginning of the frame, so their new positions can wait for the next: or the beam gets to the colours first
in_time:
        sec
        lda painting
        beq above_end
        lda view_new
        beq above_line
        rts
; C = 0: the beam is below line X, and there are lower flippers in this picture
above:  sec
        lda low_on
        beq above_end
above_line:
        lda $d011
        bmi above_end
        cpx $d012
above_end:
        rts
game_rest:
        jsr map_title
        jsr camera
        jsr glare
        jsr events
game_sound:
        jsr goals_frame
        jsr sound_frame         ; (the title's bank is mapped)
        jmp music_frame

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
.segment "TITLE"              ; (game_rest has mapped it)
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
.segment "CODE"

; ---------------------------------------------------------------------------
keys:   jsr controls
        jsr map_title
        jmp music_key
controls:
        lda $dc00
        eor #$1f
        and #$1f
        sta joy
        ldy #$ff                ; the shift keys
        sty $dc02
        ldx #0
        lda #$2d                ; all the lines at once: mostly nobody holds a key
        sta $dc00
        lda $dc01
        sta m_line
        and #$90
        cmp #$90
        beq @none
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
:       lda #$ef                ; M
        sta $dc00
        lda $dc01
        sta m_line
        sty $dc00
        lda $dc01               ; no line at all: this is fire on a joystick in port 1, and not M
        and #$10
        bne @none
        sty m_line
@none:  sty $dc00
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
        cmp button
        beq :+
        sta button
        jsr clacks
:       lda joy
        lsr
        lda joy
        bcc :+
        ora #8
:       and #8
        cmp button+1
        beq :+
        sta button+1
        jsr clacks
:       rts
; A flipper has begun to move: up, or back
clacks: cmp #1
        lda #FX_FLIP
        bcs :+
        lda #FX_DROP            ; (it has no steps with music)
:       jmp fx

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
        lda charge
        and #3
        bne :+
        lda #FX_TICK
        jsr fx
:       jsr show_power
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

; The routines in the cartridge use these: the others map another bank
far_physics:
        jsr physics
        jmp map_title
far_project:
        jsr project
map_title:                      ; (keeps the carry)
        lda #TITLES/2
        sta $de00
        rts

; ---------------------------------------------------------------------------
; Where the ball is seen in the picture that is on screen: 4 sprites
place_balls:
        lda glow
        beq place_ball
        rts                     ; (at the beginning of the frame)
place_ball:
        lda lost
        bne @hide
        jsr project
        bcs @hide
        jmp ball_seen
@hide:  lda #0
        sta ball_on
        rts
; The place on the screen of the ball at bx, by: sx, push, size. C = 1: out of sight
project:
        lda rail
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
        bcc @off
        cmp #250
        bcs @off
        tya
        clc
        adc #127
        tay
        lda (goal),y
        jmp @scale
@off:   sec
        rts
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
        sec
        rts
:       clc
        rts
ball_seen:
        ldx #0                  ; the ball's three, then the shadow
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
:       jsr behind
@seen:  stx $d01b
        lda logo_due            ; (are its shapes being loaded again?)
        beq :+
        ldy #0
:       sty ball_on
        rts
; Is the ball behind something high? -> X = the sprites that are then, or 0. Keeps Y
behind: ldx #BEHINDS-1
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
        rts
:       dex
        bpl @high
        ldx #0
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
draw_low:
        ldx #2
        bne :+
draw_up:
        ldx #0
:       jsr draw_flipper
        inx
draw_flipper:                   ; flipper X. Keeps X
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
        cmp #HARD
        lda #FX_TAP
        bcc :+
        lda #FX_KNOCK
:       jsr fx
@other: lda hit
        and #%0010
        beq @no_bumper
        ldx #FX_BUMPER          ; each has a chime of its own
        .assert FX_BUMPER_2 = FX_BUMPER+1 .and FX_BUMPER_3 = FX_BUMPER+2, error
        lda hit_y
        cmp #BUMPER_Y1
        bcc @chime
        inx
        cmp #BUMPER_Y2
        bcc @chime
        inx
@chime: txa
        jsr fx
        lda #$01
        jsr add_hundreds
@no_bumper:
        lda hit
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
