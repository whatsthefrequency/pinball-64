; ---------------------------------------------------------------------------
; Sound effects, and the ball that rolls. tools/sounds.py has worked them out: each is a few steps for one or more of the three voices.
;
; With the music on they borrow voice 3 from it, and the flippers voice 1. With the music off they have all three: voice 1 for the
; coils, voice 2 for the chimes, voice 3 for what is hit, and when that is quiet for the ball that rolls, through the filter.
; A chime is two tones multiplied: voice 1 swings along with it, unheard.

CTL_CHIP   = %0010              ; in a step's waveform: the chip's own envelope
CTL_STRIKE = %1000              ; ... and: it starts afresh
ROLL_FROM  = 2                  ; slower than this it is not heard
.ifndef ROLL_LOUD
ROLL_LOUD  = $50
.endif
QUEUE      = 5                  ; at most so many new effects in a frame

.segment "ZEROPAGE"
quiet:     .res 1               ; 1 = no music
asked:     .res 1               ; effects that begin in this frame
asked_x:   .res 1
.segment "LOW"
low_start:                      ; (tools/live.py reads from here to low_end)
ask:       .res QUEUE
; For each voice, 7 bytes apart as the chip's registers are
v_what:    .res 1               ; how important the effect is that it plays, 0 = none
v_left:    .res 1               ; frames left of its step
v_step:    .res 1               ; the next one
v_lo:      .res 1
v_hi:      .res 1
v_slide:   .res 1
v_loud:    .res 1
           .res 14              ; (the other two voices)
v_fade:    .res 1
v_cut:     .res 1
v_by_lo:   .res 1               ; the slide as it is added
v_by_hi:   .res 1
           .res 3               ; (a voice's 7 end here)
           .res 14
rolls:     .res 1               ; how fast the ball was, smoothed
rolling:   .res 1               ; 1 = its envelope is ready
m_line:    .res 1               ; the keyboard's line with M, as `controls` has just read it
keys_old:  .res 1
.segment "CODE"

; Start effect A, at the end of this frame. Any bank may be mapped. Keeps X and Y
fx:     stx asked_x
        ldx asked
        cpx #QUEUE
        bcs :+
        sta ask,x
        inc asked
:       ldx asked_x
        rts
.segment "TITLE"

; Music off or on
music_switch:
        lda quiet
        eor #1
        sta quiet
; Silence, and the tune begins again
sound_init:
        lda #NONE
        sta song
        ldx #$18
        lda #0
:       sta $d400,x
        sta v_what,x            ; (for all three voices, and some of what follows)
        dex
        bpl :-
        sta asked
        sta rolls
        sta rolling
        lda #8                  ; square waves
        sta $d403
        sta $d403+7
        sta $d403+14
        lda #15
        ldx quiet
        beq :+
        ldx #$04                ; voice 3 goes through the low-pass filter
        stx $d417
        ora #$10
:       sta $d418
        rts

; Effect Y from step A (0 = none) on the voice at X, if that is not busy with something more important
begin:  beq @no
        sta p1
        lda fx_weight-1,y
        cmp v_what,x
        bcc @no
        sta v_what,x
        lda p1
        sta v_step,x
        lda #1
        sta v_left,x
@no:    rts

; Once a frame
sound_frame:
        lda asked
        beq @play
        ldx #0
@each:  stx p0
        ldy ask,x
        lda quiet
        bne @alone
        ldx #14                 ; one voice: the third, or for the flippers the first
        cpy #FX_FLIP
        bne :+
        ldx #0
:       lda fx_with-1,y
        jmp @last
@alone: ldx #0
        lda fx_alone_1-1,y
        jsr begin
        ldx #7
        lda fx_alone_2-1,y
        jsr begin
        ldx #14
        lda fx_alone_3-1,y
@last:  jsr begin
        ldx p0
        inx
        cpx asked
        bne @each
        lda #0
        sta asked
@play:  lda v_what+14
        beq :+
        ldx #14
        jsr voice
:       lda v_what
        beq :+
        ldx #0
        jsr voice
:       lda quiet
        bne :+
        rts
:       lda v_what+7
        beq :+
        ldx #7
        jsr voice
:       lda v_what              ; the second tone of the chime
        bne :+
        sta $d400
        lda v_cut+7
        sta $d401
:       lda v_what+14
        beq roll
        lda #0
        sta rolling
        lda v_cut+14
        sta $d416
        rts

; The ball rolls: noise, the faster the higher and the clearer
roll:   lda state
        ora lost
        ora tilted
        ora omen
        beq :+
        lda #0
        beq @speed
:       lda rail
        beq :++
        lda rv+1
        bpl :+
        eor #$ff
:       asl
        adc #ON_RAILS           ; (carry is clear)
        bne @speed
:       lda vx+1
        bpl :+
        eor #$ff
:       sta p0
        lda vy+1
        bpl :+
        eor #$ff
:       clc
        adc p0
@speed: clc                     ; half way there in every frame
        adc rolls
        lsr
        sta rolls
        cmp #ROLL_FROM
        bcs :+
        lda #0                  ; it lies still
        sta rolling
        sta $d406+14
        lda #$80
        sta $d404+14
        rts
:       ldx rolling
        bne :+
        lda #0                  ; first the envelope, which begins with a peak, without a sound
        sta $d404+14
        sta $d405+14
        lda #ROLL_LOUD
        sta $d406+14
        lda #1
        sta $d404+14
        inc rolling
        rts
:       lsr
        clc
        adc #2
        sta $d401+14
        lda rolls
        asl
        adc #7
        bcs :+
        cmp #$60
        bcc :++
:       lda #$60
:       sta $d416
        lda #$81
        sta $d404+14
        rts
ON_RAILS = 14                   ; steel is brighter than wood

; A frame of the voice at X: its registers are at $d400 + X
voice:  dec v_left,x
        beq @step
        lda v_slide,x           ; the pitch slides
        beq @fade
        lda v_lo,x
        clc
        adc v_by_lo,x
        sta v_lo,x
        sta $d400,x
        lda v_hi,x
        adc v_by_hi,x
        sta v_hi,x
        sta $d401,x
@fade:  lda v_fade,x
        beq @out
        lda v_loud,x
        sec
        sbc v_fade,x
        bcs :+
        lda #0
:       sta v_loud,x
        and #$f0
        sta $d406,x
@out:   rts
@end:   tya                     ; (0)
        sta v_what,x
        sta $d404,x
        sta $d405,x
        sta $d406,x
        rts
@step:  ldy v_step,x
        beq @end
        lda step_ctl,y
        and #CTL_CHIP
        beq @own
        lda step_fade,y         ; the chip's envelope: this is its attack and decay
        sta $d405,x
        lda #0
        beq :+
@own:   sta $d405,x
        lda step_fade,y
:       sta v_fade,x
        lda step_sr,y
        sta v_loud,x
        sta $d406,x
        lda step_lo,y
        sta v_lo,x
        sta $d400,x
        lda step_hi,y
        sta v_hi,x
        sta $d401,x
        lda step_cut,y
        sta v_cut,x
        lda step_ctl,y
        and #CTL_STRIKE
        beq :+
        sta $d404,x             ; off, and the wave at its beginning
:       lda step_ctl,y
        and #<~(CTL_STRIKE|CTL_CHIP)
        sta $d404,x
        lda step_slide,y        ; 1/16
        sta v_slide,x
        beq :+
        asl
        asl
        asl
        asl
        sta v_by_lo,x
        lda step_slide,y
        lsr
        lsr
        lsr
        lsr
        eor #8
        sec
        sbc #8
        sta v_by_hi,x
:       inc v_step,x
        lda step_len,y
        bpl :+
        and #$7f                ; the last one
        sta v_left,x
        lda #0
        sta v_step,x
        rts
:       sta v_left,x
        rts
