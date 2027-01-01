; ---------------------------------------------------------------------------
; Jotun Pinball - a table in 3D and a camera that follows the ball (PAL C64, EasyFlash)
;
; The camera can be in 64 places along the table and 7 to the side. Every one has a picture in the cartridge, made of one
; of three sets of characters: for the near, the middle and the far part. The ball and the flippers are sprites.
;
; Memory   $0400 variables   $0500 tables (draw.s), low.inc   $0800 code and tables
;          $4000 screen 0   $4400 screen 1   $4800 the flippers, 3 x 4   $4e00 the ball   $6000 four 256-character sets, one per screen band
;          $8000 the same for the pictures of the middle part, under the cartridge's ROM; it has the ball in 5 sizes only, see ball_mid
;          $c000 the same for the far part
;          $8000/$a000 cartridge ROM
;
; The interrupt runs the game 50 times a second: it reads the joystick, moves the flippers, the ball and the camera,
; and places the sprites for the picture that is on screen. This main program only draws the next picture, 25 a second:
;   1. characters  to the hidden screen, any time
;   2. colours     to colour RAM in the beam's wake; meanwhile the interrupt flips the screens
; ---------------------------------------------------------------------------
.ifndef NTSC                    ; for American and Japanese machines
NTSC = 0
.endif
LINE_CYCLES = 63 + 2 * NTSC
.include "data.inc"

LINE_FLIP  = 251
LINE_CREDIT = LINE_FLIP-3       ; on the title: who made it, in the border
LINE_LOW   = 145                ; between the upper and the lower flippers
OWED_REST  = 1
OWED_ALL   = 2
FLIPPERS   = $4800              ; 12 slots of 2 sprites: 3 for each flipper. One is on screen, one may be being loaded, one is free
FLIP_SHAPE = (FLIPPERS - $4000) / 64
BALL_SHAPE = $38
NONE       = $ff
COLOR_FROM = 98                 ; the colours are written from between these lines: the first three rows are done. Later,
.ifndef COLOR_TO
COLOR_TO   = 128 - 20 * NTSC    ; and a frame with much to do lets the beam win. American frames are shorter
.endif
.ifndef MULTI_TO
MULTI_TO   = 145 - 20 * NTSC   ; the same with several balls: they wait for the colours
.endif

.segment "ZEROPAGE"
.include "vars.s"
tmp:        .res 1              ; only for the main program
view_bank:  .res 1
drawn_to:   .res 1
m_ptr:      .res 2
m_shape:    .res 1
m_pose:     .res 1
m_k:        .res 1

.segment "CODE"
start:  jmp init

.segment "INIT"
        .res 128
.segment "CODE"
.include "irq.s"
.include "draw.s"
.include "physics.s"
.include "sound.s"
.include "music.s"
.include "game.s"
.include "goals.s"
.include "title.s"
.include "multi.s"

; ---------------------------------------------------------------------------
; This is where the first picture's characters will be, and is needed only once. (Not in its first lines: they are cleared here)
.segment "INIT"
init:   sei
        ldx #0                  ; clear our variables
        txa
:       sta $0400,x
        inx
        bne :-
        ldx #zp_end - irq_tmp
:       sta irq_tmp-1,x
        dex
        bne :-
        lda #$7f
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #0
        sta $dc02
        sta $dc03
        sta $d020
        sta $d021
        lda #$0b
        sta $d011               ; screen off while we set up
        jsr sync_timer
        lda #BALLS              ; the ball
        ldx #BALL_PAGES
        ldy #$4e
        jsr load
        lda #CHARS
        ldx #32
        ldy #$60
        jsr load
        lda #CHARS+1            ; this to the RAM under the cartridge
        ldx #32
        ldy #$a0
        jsr load
        lda #CHARS+2            ; and this to that under the KERNAL
        ldx #32
        ldy #$e0
        jsr load
        lda #$34                ; the ball again, to the RAM under the VIC
        sta $01
        ldx #BALL_PAGES
        ldy #0
@page:  lda $4e00,y
@to:    sta $ce00,y
        iny
        bne @page
        inc @page+2
        inc @to+2
        dex
        bne @page
        lda #$37
        sta $01
        lda #2                  ; VIC bank 1
        sta $dd00
        lda #$18
        sta $d016
        ldx #0                  ; the rows of the score: black, white characters
:       lda #0
        ALL_SCREENS $4000, x
        lda #1
        sta $d800,x
        inx
        cpx #80
        bne :-
        ldx #0
:       txa
        lsr
        lsr
        lsr
        lsr
        sta SHR4,x
        inx
        bne :-
        lda #%01111000          ; the flippers have several colours
        sta $d01c
        lda #BLADE_1
        sta $d025
        lda #BLADE_2
        sta $d026
        ldx #7
:       lda sprite_colour,x
        sta $d027,x
        lda sprite_shape,x
        ALL_SCREENS $43f8, x
        dex
        bpl :-
        lda #NONE
        sta v_i                 ; nothing on screen yet
        sta drawn_to
        sta last_i
        lda #$10
        sta v_scr
        ldx #11                 ; the flippers' slots are empty
        lda #NONE
        sta loading
:       sta slot_shape,x
        pha
        lda #62
        sta slot_rows,x
        sta slot_rows+12,x
        sta slot_rows+24,x
        pla
        dex
        bpl :-
        jsr physics_init
        jsr game_init
        lda #TITLES/2
        sta $de00
        jsr title_boot
        jsr sound_init
        lda #<irq_flip
        sta $0314
        lda #>irq_flip
        sta $0315
        lda #LINE_FLIP
        sta $d012
        lda #1
        sta $d01a
        sta $d019
        cli
        jmp loop
.segment "CODE"

; ---------------------------------------------------------------------------
loop:   lda logo_due            ; the title screen begins
        beq :+
        lda bank
        pha
        lda #TITLES/2
        sta bank
        sta $de00
        jsr load_logo
        pla
        sta bank
        sta $de00
:       lda frames              ; both read in the same frame
        ldx w_i
        ldy w_j
        cmp frames
        bne loop
        cpx v_i
        bne @draw
        cpy v_j
        bne @draw
        lda lamp_dirty          ; the same picture, but a lamp has changed
        beq loop
        lda #0
        sta lamp_dirty
        jsr lamps_0
        jsr lamps_1
        jsr lamps_2
        jsr lamps_3
        jmp loop
@draw:  stx n_i
        sty n_j
        jsr find_picture
        ldx n_i
        lda v_scr               ; the other screen
        eor #$10
        sta n_scr
        lsr
        lsr
        ora #$40
        ldy #0
        cpx #PART_1
        bcc :+
        adc #$3f                ; (carry is set)
        iny
        cpx #PART_2
        bcc :+
        adc #$3f
        iny
:       sty n_part
        sta dst_base
        jsr draw_screen         ; (and leaves the bank of its colours)
        lda logo_on             ; are big letters in the flippers' place?
        bne @beam
        lda bank
        pha
        jsr preload_flippers    ; as late as this: then they are still in these positions when the picture comes
        pla
        sta bank
        sta $de00
@beam:  lda $d011
        bmi @beam
        lda $d012
        cmp #COLOR_FROM
        bcc @beam
        ldx glow                ; (with more balls the interrupt waits for them, so there is time later too)
        cmp colour_to,x
        bcs @beam
        lda #1
        sta flip_req
        sta painting            ; the interrupt puts off what can wait
        jsr draw_colors
        lda #0
        sta painting
        lda owed
        beq :+
        jsr rest_now
:       lda flip_req
        bne :-
        lda $d011               ; the first picture switches the screen on
        ora #$10
        and #$7f
        sta $d011
        jmp loop

; X pages of chunk A -> page Y
load:   sty @d+2
        ldy #$80
        lsr
        bcc :+
        ldy #$a0
:       sty @s+2
        sta bank
        sta $de00
        ldy #0
@s:     lda $8000,y
@d:     sta $4000,y
        iny
        bne @s
        inc @s+2
        inc @d+2
        dex
        bne @s
        rts

sprite_colour: .byte 1, 11, 15, BLADE_OWN, BLADE_OWN, BLADE_OWN, BLADE_OWN, 0
colour_to:     .byte COLOR_TO, MULTI_TO
sprite_shape:  .byte BALL_SHAPE, BALL_SHAPE+1, BALL_SHAPE+2, 0, 0, 0, 0, BALL_SHAPE+3

.segment "ZEROPAGE"
zp_end:
