; ---------------------------------------------------------------------------
; Raster interrupts
;   line 251          flip screens, game, scrolling, sprites
;   lines 97/145/193  band edges: new characters for the band below
;
; A band edge has to be written between the last character fetch of one line and
; the first of the next, about 20 cycles. So the interrupt is made cycle-exact
; with a CIA timer that counts 63 cycles (NTSC: 65), one raster line, and never drifts.

.if NTSC
T_REF = 42
.else
T_REF = 40                      ; $dd04 when it is read in EDGE with no delay (calibrated). At least 32: the timer
                                ; shows the same number twice when it starts over, so it must not do that here
.endif
.ifndef EDGE_MORE               ; NTSC lines are longer: wait so many times 2 cycles more
EDGE_MORE = 2 * NTSC
.endif

; Branches in here must not cross a page: that would cost an extra cycle.
.segment "INIT"
.align 256
; Start CIA2 timer A at a fixed place in the raster line. Screen must be off.
sync_timer:
        lda #0
        sta $d015
        lda #<(LINE_CYCLES-1)
        sta $dd04
        lda #>(LINE_CYCLES-1)
        sta $dd05
:       lda $d011               ; wait for a clean stretch of lines
        bpl :-
:       lda $d011
        bmi :-
        ldx #$20
:       cpx $d012
        bne :-
        ; Now 0-6 cycles past the start of a line. Compare once per line: while the
        ; new line has already begun, take 62 cycles instead of 63 and so creep back,
        ; until the compare lands exactly one cycle before the line starts, and stay.
.repeat 10
        inx                     ; 2
        ldy #9                  ; 2
:       dey                     ; 9*5-1 = 44
        bne :-
        nop                     ; 8
        nop
        nop
        nop
.if NTSC                        ; 64 instead of 65
        nop
.endif
        cpx $d012               ; 4
        bne *+2                 ; 2 if the line has begun, else 3
.endrepeat
        ldy #6                  ; 33 cycles: decides T_REF
:       dey
        bne :-
        nop
        lda #%00010001
        sta $dd0e
        rts

.assert >* = >sync_timer, error, "sync_timer crosses a page"
.segment "CODE"
.align 256
; Enter with the interrupt taken two lines above the edge. Sprites steal up to 19 cycles at the end of
; every line they are on. So the delay is measured after the last of those that can come before the edge.
; With all eight sprites and a long instruction in the way it is 36 cycles or so
.macro EDGE B, NEXT
        ldx d018+B
        ldy frames
        cld                     ; the game may be adding to the score
.repeat 5
        nop
.endrepeat
        bit d018
        lda #T_REF              ; 0..39 = how late we are
        sec
        sbc $dd04
        sta *+4
        bpl *+2                 ; jump that many bytes into the slide: 41 - n cycles. (Even later: not at all)
.repeat 38
        .byte $a9
.endrepeat
        .byte $a5,$ea
.repeat EDGE_MORE
        nop
.endrepeat
        stx $d018
        jmp NEXT
.endmacro

irq_1:  EDGE 1, next_2
irq_2:  EDGE 2, next_3
irq_3:  EDGE 3, next_flip

.assert >* = >irq_1, error, "band edge code crosses a page"

next_2: ldx #LINE_LOW
        lda #<irq_2
        ldy #>irq_2
        bne next
next_3: lda low_on              ; between the upper and the lower flippers: the same sprites again
        beq :++
        bmi :+
        jsr lower_flippers
        jmp :++
:       jsr title_low
:       ldx #193
        lda #<irq_3
        ldy #>irq_3
        bne next
next_flip:
        bit low_on
        bpl :+
        ldx #LINE_CREDIT
        lda #<irq_credit
        ldy #>irq_credit
        bne next
:       ldx #LINE_FLIP
        lda #<irq_flip
        ldy #>irq_flip
next:   stx $d012
        sta $0314
        sty $0315
        lda #1
        sta $d019
        jmp $ea81

.segment "RODATA"               ; (there is room)
irq_credit:                     ; 24 rows, too late for them: so the border does not begin, and sprites can be seen there
        lda $d011
        and #%01110111
        sta $d011
        lda busy                ; (a very long frame has another bank mapped)
        bne :+
        lda #TITLES/2
        sta $de00
        jsr title_credit
        lda bank
        sta $de00
:       lda $d012
        cmp #LINE_FLIP
        bcc :-
        jmp irq_flip
.segment "CODE"

irq_flip:
.if NTSC                        ; 60 pictures a second: in every sixth the game stands still, so it goes at PAL's speed
        ldx #0
        dec sixth
        bpl :+
        lda flip_req            ; (the next one, if a picture is waiting: then the sprites must move with it)
        bne :+
        lda sixth
        clc
        adc #6
        sta sixth
        inx
:       stx still
        txa
        bne @same
.endif
        inc frames
        bne :+
        inc frames+1
:       lda busy                ; (the last frame has not finished and needs its bank: a new picture can wait)
        bne @same
        lda flip_req
        beq @same
        lda n_i
        sta v_i
        sec                     ; VIC bank 1, 2 or 3
        lda #2
        sbc n_part
        sta $dd00
        lda n_part
        sta v_part
        lda n_j
        sta v_j
        lda n_scr
        sta v_scr
        ldx #3
:       lda band_set,x          ; character set of each band
        ora v_scr
        sta d018,x
        dex
        bpl :-
        lda dst_base            ; $40, $44, $80 .. $c4: where the sprites' shapes are chosen
        ora #3
.repeat 4, K
        sta .ident(.sprintf("ptr_u%d", K))+2
        sta .ident(.sprintf("ptr_l%d", K))+2
        sta ball_ptr+2+4*K
.endrepeat
        lda #0
        sta flip_req
@same:  ldx #0                  ; the colours of the floor and the walls
        lda level
        cmp #4
        bcc :+
        lda frames              ; Ragnarok runs through eight others, three a second
        lsr
        lsr
        lsr
        lsr
        and #7
        tax
        inx
:       lda shade_1,x
        sta $d022
        lda shade_2,x
        sta $d023
        lda d018                ; band 0
        sta $d018
        lda #97                 ; the band edges can interrupt the game, if it takes long
        sta $d012
        lda $d011
        and #$7f
        sta $d011
        lda #<irq_1
        sta $0314
        lda #>irq_1
        sta $0315
        lda #1
        sta $d019
.if NTSC
        lda still
        bne @still
.endif
        lda busy                ; the last frame has not finished (the ball on two moving flippers): this one is left out.
        bne @skip               ; The game must not begin again inside itself
        inc busy
        cli                     ; and also at the end: a band edge cannot wait
        jsr game_frame
        lda #0
        sta busy
        lda bank                ; the main program goes on where it was
        sta $de00
        ldx $d012               ; for testing: the latest line this ever finished at
        lda $d011
        bmi :+
        cpx #LINE_FLIP
        bcs :+
        cpx worst
        bcc :+
        stx worst
:       jmp $ea81
@skip:  inc skipped
.if NTSC
        lda sixth               ; it has stood still now: the next time is put off
        clc
        adc #6
        sta sixth
        jmp @again
@still: lda low_on              ; only what the lower half of the screen has changed must be put back
        beq @out
        bpl @again
        lda #TITLES/2
        sta $de00
        jsr title_top
        lda bank
        sta $de00
@out:   jmp $ea81
.endif
@again: jsr upper_flippers
        jmp $ea81

.segment "RODATA"
band_set: .byte $08, $0a, $0c, $0e
shade_1:  .byte SHADE_LIST_1
shade_2:  .byte SHADE_LIST_2
.segment "CODE"

.segment "BSS"
worst:    .res 1
owed:     .res 1                ; what the main program has to do of the frame: 0 nothing, OWED_REST game_rest, OWED_ALL all from game_go on
skipped:  .res 1                ; for testing: frames left out
busy:     .res 1
.if NTSC
sixth:    .res 1                ; frames until the game stands still for one
still:    .res 1
.endif
.segment "CODE"
