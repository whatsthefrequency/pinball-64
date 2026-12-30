; ---------------------------------------------------------------------------
; Multiball: with Ragnarok the giant spits out more balls. The physics, the bridge and all the rest know one ball, in the zero page.
; Each of the others is put there for a moment in its turn, and the flippers do the same steps again. A ball that gets on the
; bridge stays there, and the one that was there takes its place. The first is silver and has two sprites, a second is gold and
; has two as well; if there is a third, both of those have one.
EXTRA = 2                       ; at most
.ifndef MORE
MORE  = 2                       ; so many
.endif

.segment "LOW"
multi:    .res 1                ; 1 = there are more balls, or will be
glow:     .res 1                ; 1 = they are drawn that way
queue:    .res 1                ; so many are still in the giant
spit_in:  .res 1                ; frames until the next
ex:       .res 1                ; the one whose turn it is
ex_on:    .res EXTRA
ex_lying: .res EXTRA
ex_gate:  .res EXTRA            ; the gate of the lane is closed behind each ball by itself
ex_ball:  .res EXTRA*8          ; as from bx to vy
flip_was: .res 5                ; the flippers at the beginning of the frame
main_lost: .res 1
rail_was: .res 1
was:      .res 5
follow:   .res 1                ; the ball that the camera follows: 0 = the one in the zero page
see_x:    .res 1
see_y:    .res 1
see_v:    .res 2
see_rail: .res 1
early:    .res 1                ; 1 = the flippers have been placed for a new picture already
stride:   .res 1                ; 1 = two long steps instead of four
in_front: .res 1
hidden:   .res 1                ; the ball that is being placed is behind something
shape_at: .res 1
.segment "TITLE"

before: lda multi
        beq :++
        ldx #4
:       lda pose-1,x            ; tick, pose, going
        sta flip_was,x
        dex
        bpl :-
:       lda rail
        bne :+
        jmp nudge
:       rts

after:  jsr unstick
        lda fresh               ; it comes on to the table: from now on it is saved for a while
        beq :+
        lda gate
        beq :+
        lda #0
        sta fresh
        lda #SAVED
        sta save
.ifdef EARLY                    ; only for trying it: Ragnarok with every ball
        lda #14
        sta goals
        lda #3
        sta level
        ldx #0
        lda #M_RUNES
        jsr done
.endif
:       jmp enter

; The ball in the zero page <-> number `ex`
swap:   ldx ex
        lda lying
        ldy ex_lying,x
        sta ex_lying,x
        sty lying
        lda gate
        ldy ex_gate,x
        sta ex_gate,x
        sty gate
        txa
        asl
        asl
        asl
        tax
.repeat 8, K                    ; (quick: it happens four times a frame)
        ldy bx+K
        lda ex_ball+K,x
        sta bx+K
        tya
        sta ex_ball+K,x
.endrepeat
        rts

no_more:                        ; the last one is an ordinary ball again
        lda #0
        sta multi
        sta queue
        sta ex_on
        sta ex_on+1
        sta follow
no_glow:
        lda #0
        sta glow
        ldx #7
:       lda sprite_colour,x
        sta $d027,x
        dex
        bpl :-
        rts

more_balls:
        lda tilted
        bne no_more
        lda state
        cmp #EATEN
        bne :+
        jsr spit                ; no time for that now
:       lda lost
        sta main_lost
        lda #0
        sta lost
        ldx #EXTRA-1
@each:  stx ex
        lda ex_on,x
        bne :+
        jmp @next
:       jsr swap
        ldx #4
:       lda flip_was,x
        sta pose-1,x
        dex
        bpl :-
        jsr far_physics
        jsr collide
        jsr unstick
        lda lost
        bne @gone
        lda rail
        sta rail_was
        beq @free
        lda vy+1                ; somebody is on the bridge already
        bpl @free
        lda by+1
        cmp #IN_Y
        bcs @free
        cmp #IN_Y-22
        bcc @free
        lda bx+1
        cmp #IN_LEFT
        bcc @free
        cmp #IN_RIGHT
        bcs @free
        sec
        lda #0
        sbc vy
        sta vy
        lda #0
        sbc vy+1
        sta vy+1
@free:  jsr enter
        lda state
        cmp #EATEN
        bne :+
        jsr spit
:       lda rail
        cmp rail_was
        beq @back
        lda main_lost           ; it is on the bridge now. The other one is number `ex` from here on
        beq @next
        lda #0
        sta main_lost
        ldx ex
        sta ex_on,x
        beq @next
@gone:  lda #0
        sta lost
        ldx ex
        sta ex_on,x
        lda #FX_LOST
        jsr fx
@back:  jsr swap
@next:  ldx ex
        dex
        bmi :+
        jmp @each
:       lda main_lost
        beq @spit
        ldx #EXTRA-1            ; another one takes its place
:       lda ex_on,x
        bne :+
        dex
        bpl :-
        lda #1                  ; there is none
        sta lost
        jmp no_more
:       stx ex
        lda #0
        sta ex_on,x
        jsr swap
        lda #FX_LOST
        jsr fx
@spit:  lda rail                ; does another one lie on the plunger? Then it is the one that can be launched
        bne @queue
        lda bx+1
        cmp #115
        bcs @queue
        ldx #EXTRA-1
@lane:  lda ex_on,x
        beq :+
        txa
        asl
        asl
        asl
        tay
        lda ex_ball+1,y
        cmp #115
        bcc :+
        lda ex_ball+3,y
        cmp #228
        bcc :+
        stx ex
        jsr swap
        lda #0                  ; and the gate is open for it
        sta gate
        beq @queue
:       dex
        bpl @lane
@queue: lda queue
        beq @count
        dec spit_in
        bne @count
        lda #40
        sta spit_in
        dec queue
        ldx #EXTRA-1
:       lda ex_on,x
        beq :+
        dex
        bpl :-
        bmi @count
:       stx ex
        inc ex_on,x
        jsr swap
        jsr spit
        lda #1
        sta gate
        jsr swap
@count: lda ex_on
        ora ex_on+1
        bne :+
        lda queue
        bne @wait
        jmp no_more
@wait:  lda glow
        beq :++
        jmp no_glow
:       lda #1
        sta glow
:       rts

; ---------------------------------------------------------------------------
; Does the ball in the zero page, number `ex`, touch another? In its own place is the one that is there otherwise; those with
; higher numbers have had their turn. Along the longer way between them they change speeds
TOUCHING = 8
collide:
        ldx ex
@each:  cpx ex
        bne :+
        lda main_lost
        ora rail
        bne @next               ; (over the others, on the bridge)
        beq @look
:       lda ex_on,x
        beq @next
@look:  txa
        asl
        asl
        asl
        tay
        sec                     ; to the right or left of it?
        lda bx+1
        sbc ex_ball+1,y
        sta nxs
        bcs :+
        eor #$ff
        adc #1
:       sta nxa
        cmp #TOUCHING
        bcs @next
        sec
        lda by+1
        sbc ex_ball+3,y
        sta nys
        bcs :+
        eor #$ff
        adc #1
:       cmp #TOUCHING
        bcs @next
        sta nya
        clc
        adc nxa
        cmp #TOUCHING+3
        bcs @next
        lda nya                 ; along y, or x?
        cmp nxa
        bcc :+
        iny
        iny
        lda nys
        sta nxs
        stx p2
        ldx #vy-vx
        bne :++
:       stx p2
        ldx #0
:       sec                     ; do they get nearer?
        lda vx,x
        sbc ex_ball+4,y
        lda vx+1,x
        sbc ex_ball+5,y
        eor nxs
        bpl @past
        lda vx,x
        pha
        lda ex_ball+4,y
        sta vx,x
        pla
        sta ex_ball+4,y
        lda vx+1,x
        pha
        lda ex_ball+5,y
        sta vx+1,x
        pla
        sta ex_ball+5,y
        lda #FX_TAP
        jsr fx
@past:  ldx p2
@next:  inx
        cpx #EXTRA
        beq :+
        jmp @each
:       rts

; ---------------------------------------------------------------------------
; Where they are all seen
place_all:
        lda #0
        sta ball_on
        sta ball_hi
        sta in_front
        lda logo_due            ; (are its shapes being loaded again?)
        beq :+
        rts
:       jsr in_view
        bcs :+
        ldx #0
        lda #11
        ldy #1
        jsr put
        ldx #1
        lda #15
        ldy #2
        jsr put
:       ldx #4                  ; the others: only their places
:       lda bx-1,x
        sta was-1,x
        dex
        bne :-
        lda rail
        sta was+4
        stx rail
@each:  stx ex
        lda ex_on,x
        beq @next
        txa
        asl
        asl
        asl
        tay
        lda ex_ball,y
        sta bx
        lda ex_ball+1,y
        sta bx+1
        lda ex_ball+2,y
        sta by
        lda ex_ball+3,y
        sta by+1
        jsr in_view
        bcs @next
        lda ex_on
        and ex_on+1
        bne :+
        ldx #2                  ; gold
        lda #8
        ldy #1
        jsr put
        ldx #7
        lda #7
        ldy #2
        jsr put
        jmp @next
:       ldx #2                  ; two of them: one sprite each
        lda ex
        beq :+
        ldx #7
:       lda frames
        and #4
        beq :+
        lda #<(1-7)
:       clc
        adc #7
        ldy #2
        jsr put
@next:  ldx ex
        inx
        cpx #EXTRA
        bne @each
        ldx #4
:       lda was-1,x
        sta bx-1,x
        dex
        bne :-
        lda was+4
        sta rail
        lda in_front
        sta $d01b
        lda ball_hi
        ora flip_hi
        sta $d010
        rts

; C = 1: out of sight, or so far up that it would be on the score
in_view:
        jsr far_project
        bcs @no
        lda #58
        cmp push
        bcs @no
        ldy size                ; its shape
        ldx v_part
        dex
        bne :+
        lda ball_mid,y
        bne :++
:       tya
        asl
        asl
        adc #BALL_SHAPE         ; (carry is clear)
:       sta shape_at
        ldx #0
        lda rail
        bne @seen
        ldy #BEHINDS-1          ; behind something high?
@high:  lda by+1
        cmp behind_y0,y
        bcc :+
        cmp behind_y1,y
        bcs :+
        lda bx+1
        cmp behind_x0,y
        bcc :+
        cmp behind_x1,y
        bcs :+
        inx
        bne @seen
:       dey
        bpl @high
@seen:  stx hidden
        clc
@no:    rts

; Sprite X = part Y of the ball that in_view has worked out, in colour A
put:    sta $d027,x
        txa
        asl
        sty p2
        tay
        lda sx
        sta $d000,y
        lda push
        sta $d001,y
        lda bit_x,x
        ora ball_on
        sta ball_on
        lda sx+1
        beq :+
        lda bit_x,x
        ora ball_hi
        sta ball_hi
:       lda hidden
        beq :+
        lda bit_x,x
        ora in_front
        sta in_front
:       clc
        lda shape_at
        adc p2
        ALL_SCREENS $43f8, x
        rts
bit_x:  .byte 1, 2, 4, 0, 0, 0, 0, 128

; What the camera follows: of several balls the lowest that is not on the bridge. It stays with one until another is a good deal lower
STAYS = 20
look_at:
        lda by+1
        sta see_y
        lda vy
        sta see_v
        lda vy+1
        sta see_v+1
        lda bx+1
        sta see_x
        lda rail
        sta see_rail
        lda glow
        beq @out
        ldy #0
        lda rail
        eor #1
        beq :+
        lda by+1
        ldx #0
        jsr @stays
:       sta p0
        ldx #1
@each:  lda ex_on-1,x
        beq @next
        lda ex_ball+3
        cpx #1
        beq :+
        lda ex_ball+3+8
:       jsr @stays
        cmp p0
        bcc @next
        sta p0
        txa
        tay
@next:  inx
        cpx #EXTRA+1
        bne @each
        sty follow
        dey
        bmi @out
        tya
        asl
        asl
        asl
        tay
        lda ex_ball+1,y
        sta see_x
        lda ex_ball+3,y
        sta see_y
        lda ex_ball+6,y
        sta see_v
        lda ex_ball+7,y
        sta see_v+1
        lda #0
        sta see_rail
@out:   rts
@stays: cpx follow
        bne @out
        clc
        adc #STAYS
        bcc @out
        lda #255
        rts
