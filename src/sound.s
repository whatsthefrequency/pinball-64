; ---------------------------------------------------------------------------
; Sound effects on two voices: voice 1 the flippers, voice 3 everything else. The music has them when they are quiet.
;
; Effect: attack/decay, sustain/release, then steps of 4 bytes:
;   waveform (0 = end), pitch, change of pitch per frame, frames

.enum
        FX_NONE                 ; a higher number is not interrupted by a lower one
        FX_TAP
        FX_SLING
        FX_BUMPER
        FX_STONE
        FX_LAUNCH
        FX_NUDGE
        FX_RAIL
        FX_GROWL
        FX_THUNDER
        FX_GOAL
        FX_LOST
        FX_ROAR
.endenum
.segment "ZEROPAGE"
fx_ptr:    .res 2
fx_no:     .res 1               ; effect playing, 0 = none
fx_t:      .res 1               ; frames left of this step
fx_freq:   .res 1
fx_slide:  .res 1
fx_wave:   .res 1
clack:     .res 1               ; frames left of the flippers' sound
.segment "CODE"

sound_init:
        ldx #$18
        lda #0
:       sta $d400,x
        dex
        bpl :-
        lda #15
        sta $d418
        rts

flipper_sound:                  ; a short knock
        lda #0
        sta $d404
        sta $d406
        lda #$02
        sta $d405
        lda #$0a
        sta $d401
        lda #$81
        sta $d404
        lda #3
        sta clack
        rts

; Start effect A
fx:     cmp fx_no
        bcc @no
        sta fx_no
        tax
        lda fx_lo-1,x
        sta fx_ptr
        lda fx_hi-1,x
        sta fx_ptr+1
        lda #0                  ; silence first, so that the attack starts afresh
        sta $d400+18
        ldy #0
        lda (fx_ptr),y
        sta $d400+19
        iny
        lda (fx_ptr),y
        sta $d400+20
        lda fx_ptr
        clc
        adc #2
        sta fx_ptr
        bcc :+
        inc fx_ptr+1
:       lda #1
        sta fx_t
@no:    rts

sound_frame:
        lda clack
        beq :+
        dec clack
        bne :+
        lda #$80
        sta $d404
:       lda fx_no
        bne :+
        rts
:       dec fx_t
        bne @run
        ldy #0
        lda (fx_ptr),y
        beq @end
        sta fx_wave
        iny
        lda (fx_ptr),y
        sta fx_freq
        iny
        lda (fx_ptr),y
        sta fx_slide
        iny
        lda (fx_ptr),y
        sta fx_t
        lda fx_ptr
        clc
        adc #4
        sta fx_ptr
        bcc @run
        inc fx_ptr+1
@run:   lda fx_freq
        sta $d400+15
        clc
        adc fx_slide
        sta fx_freq
        lda #8
        sta $d400+17
        lda fx_wave
        sta $d400+18
        rts
@end:   sta fx_no
        sta $d400+18
        rts

.define EFFECTS fx_tap, fx_sling, fx_bumper, fx_stone, fx_launch, fx_nudge, fx_rail, fx_growl, fx_thunder, fx_goal, fx_lost, fx_roar
fx_lo:  .lobytes EFFECTS
fx_hi:  .hibytes EFFECTS
fx_tap:    .byte $00, $42,  $11, $1c, <-4, 2,   $10, $14, 0, 3,   0
fx_sling:  .byte $00, $86,  $81, $50, 0, 1,     $41, $20, 6, 4,   $40, $38, 0, 5,   0
fx_bumper: .byte $00, $a8,  $81, $60, 0, 1,     $11, $50, <-3, 5, $11, $64, <-2, 5,  $10, $58, 0, 8,   0
fx_stone:  .byte $00, $a9,  $11, $3c, 0, 4,     $11, $4b, 0, 4,   $11, $5a, 0, 4,    $10, $78, 0, 14,  0
fx_launch: .byte $00, $a8,  $81, $18, 5, 10,    $80, $50, <-3, 12, 0
fx_lost:   .byte $00, $ba,  $21, $20, <-1, 14,  $21, $16, <-1, 14, $81, $06, 0, 6,   $80, $05, 0, 24,  0
fx_nudge:  .byte $00, $a6,  $81, $08, 0, 2,     $11, $08, <-1, 5, $80, $04, 0, 8,    0
fx_rail:   .byte $28, $a9,  $11, $18, 1, 16,    $11, $28, 1, 16,  $11, $38, <-1, 30, $10, $1a, 0, 10,  0
fx_thunder: .byte $00, $da, $81, $60, 0, 2,     $81, $0c, 0, 4,   $81, $1c, <-2, 8,  $81, $07, 0, 10,  $80, $05, 0, 30, 0
fx_goal:   .byte $00, $c8,  $21, $22, 0, 6,     $21, $2b, 0, 6,   $21, $33, 0, 6,    $21, $44, 0, 12,  $20, $44, 0, 16, 0
fx_growl:  .byte $28, $a9,  $21, $04, 0, 5,     $81, $07, 0, 3,   $21, $05, 0, 5,    $81, $06, 0, 3,   $20, $04, 0, 10, 0
fx_roar:   .byte $48, $cb,  $21, $05, 1, 8,     $21, $0d, 0, 6,   $81, $10, 0, 4,    $21, $0c, 0, 8,   $81, $0e, 0, 4,  $21, $0a, 0, 12,  $81, $0b, 0, 6,   $21, $08, 0, 12, $81, $09, <-1, 6,  $20, $06, 0, 40,  0
