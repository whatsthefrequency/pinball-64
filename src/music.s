; ---------------------------------------------------------------------------
; Music. tools/music.py has worked out what the sound chip gets in each frame, 16 bytes; here they are only copied, so it costs
; the same few cycles all the time. Voice 1 is the bass, and the flippers. Voice 2 the melody. Voice 3 chords and drums, and the effects.

.segment "ZEROPAGE"
mus_ptr:   .res 2               ; the page being played
.segment "BSS"
song:      .res 1               ; which tune
mus_bank:  .res 1
mus_at:    .res 1               ; next frame in the page
mus_page:  .res 1
mus_left:  .res 1               ; pages left of the bar
mus_bar:   .res 1               ; in the list of all tunes' bars
.segment "CODE"

.macro MUS_VOICE V
        lda (mus_ptr),y
        sta $d400+V
        iny
        lda (mus_ptr),y
        sta $d401+V
        iny
        iny                     ; (attack and decay: always 0)
        lda (mus_ptr),y
        sta $d406+V
        iny
        lda (mus_ptr),y
        sta $d404+V
        iny
.endmacro

music_frame:
        lda quiet
        beq :+
        rts
:       lda frames              ; which one should it be? Every fourth frame, or when there is none
        and #3
        beq :+
        ldx song
        bpl @play
:       lda level               ; faster, when two things are done
        lsr
        tax
        .assert SONG_KING = 0 .and SONG_KING_2 = 1 .and SONG_RAGNAROK_2 = SONG_RAGNAROK+1, error
        lda fury
        ora fury+1
        beq :+
        ldx #SONG_RAGNAROK
        lda fury+1
        cmp #2                  ; and faster still: about 20 seconds are left
        bcs :+
        inx
:       lda state
        cmp #OVER
        beq @over
        cmp #NAME
        bne :+
@over:  ldx #SONG_OVER
:       lda tilted              ; nobody plays when Jotun roars
        beq :+
        ldx #SONG_SILENCE
:       cpx song
        beq @play
        stx song
        lda song_first,x
        jsr mus_go
@play:  lda mus_bank
        sta $de00
        ldy mus_at
        lda v_what              ; (an effect has it)
        bne @no_1
        MUS_VOICE 0
        jmp @v2
@no_1:  tya
        ora #5
        tay
@v2:    MUS_VOICE 7
        lda v_what+14
        bne @no_3
        MUS_VOICE 14
        jmp @width
@no_3:  tya
        ora #15
        tay
@width: lda (mus_ptr),y
        sta $d400+10
        lsr
        lsr
        lsr
        lsr
        sta $d400+3
        iny
        sty mus_at
        bne mus_out
        dec mus_left            ; next page
        beq @bar
        inc mus_page
        jmp mus_map
@bar:   ldx mus_bar
        inx
        lda song_bars,x
        cmp #NONE
        bne :+
        ldx song                ; from the beginning, or some way into it
        lda song_again,x
        tax
:       txa
mus_go: sta mus_bar             ; bar A
        tax
        lda song_bars,x
        sta mus_page
        ldx song
        lda song_pages,x
        sta mus_left
        lda #0
        sta mus_at
        sta mus_ptr
mus_map:
        lda mus_page            ; 32 pages to a chunk
        lsr
        lsr
        lsr
        lsr
        lsr
        clc
        adc #MUSIC
        lsr
        sta mus_bank
        lda mus_page
        and #31
        ora #$80
        bcc :+
        ora #$20
:       sta mus_ptr+1
mus_out: rts
.include "songs.inc"
