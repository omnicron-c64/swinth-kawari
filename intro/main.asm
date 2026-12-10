; Kawari intro: Christmas-style save/restore blits, shared palette, smooth SID.
; No IRQ remains installed when v1.0 takes over. Logical clock is always 50 Hz.
rec = $f0
pp = $f2
mptr = $fb
LUM_TAB = $cf00
.org $0801
.word $080b
.word 10
.byte $9e
.text "2064"
.byte 0
.word 0
.org $0810
entry:
    sei
    cld
    ldx #$ff
    txs
    lda #$2f
    sta $00
    lda #$36
    sta $01
    lda #$7f
    sta $dc0d
    sta $dd0d
    lda $dc0d
    lda $dd0d
    lda #0
    sta $d01a
    sta $d015
    sta $d011
    sta $d020
    sta $d021
    sta $d418
    ldx #0
unlock:
    lda magic,x
    sta $d03f
    inx
    cpx #4
    bne unlock
    lda #$20
    sta $d03f
    lda #0
    sta $d03a
    lda #$83
    sta $d039
    lda $d03b
    cmp #1
    beq check_version
    jmp skip_intro
check_version:
    lda #$84
    sta $d039
    lda $d03b
    cmp #20
    bcs supported
    jmp skip_intro
supported:
    ldx #0
save_palette:
    txa
    clc
    adc #$40
    sta $d039
    lda $d03b
    sta saved_palette,x
    inx
    cpx #64
    bne save_palette
    ldx #0
save_composite:
    txa
    clc
    adc #$a0
    sta $d039
    lda $d03b
    sta saved_palette+64,x
    inx
    cpx #48
    bne save_composite
    jsr comp_init
    lda #60
    sta video_rate
detect_high:
    bit $d011
    bpl detect_high
detect_length:
    bit $d011
    bpl detected
    lda $d012
    cmp #32
    bcc detect_length
    lda #50
    sta video_rate
detected:
    lda video_rate
    cmp #50
    beq frequency_ready
    ldx #0
ntsc_frequency:
    lda ntsc_freq_lo,x
    sta freq_lo,x
    lda ntsc_freq_hi,x
    sta freq_hi,x
    inx
    cpx #128
    bne ntsc_frequency
frequency_ready:
    ldy #<scene_packed
    ldx #>scene_packed
    jsr Decrunch
    lda #0
    sta $d038
    lda #$50
    sta $d037
    lda #0
    sta pal_phase
    sta anim_phase
    sta anim_count
    sta pal_count
    sta tick_acc
    sta have_actors
    lda #0
    sta colour_index
    lda #16
    sta colour_count
    jsr write_palette
    jsr animate
    lda #0
    jsr music_init
    lda #$1b
    sta $d011
wait_line:
    lda $d012
    cmp #251
    bne wait_line
    lda #$7f
    sta $dc00
    lda $dc01
    and #$10
    bne no_space
    jmp exit_intro
no_space:
    lda tick_acc
    clc
    adc #50
    cmp video_rate
    bcc store_acc
    sec
    sbc video_rate
    sta tick_acc
logical_tick:
    inc pal_count
    lda pal_count
    cmp #5
    bne palette_ready
    lda #0
    sta pal_count
    inc pal_phase
    lda pal_phase
    cmp #24
    bne pal_no_wrap
    lda #0
    sta pal_phase
pal_no_wrap:
    lda #10
    sta colour_index
    lda #6
    sta colour_count
    jsr write_palette
palette_ready:
    inc anim_count
    lda anim_count
    cmp #5
    bne actors_ready
    lda #0
    sta anim_count
    inc anim_phase
    lda anim_phase
    cmp #48
    bne anim_no_wrap
    lda #0
    sta anim_phase
anim_no_wrap:
    jsr animate
actors_ready:
    jsr music_tick
frame_complete:
    jmp leave_line
store_acc:
    sta tick_acc
leave_line:
    lda $d012
    cmp #251
    beq leave_line
    jmp wait_line

exit_intro:
    lda #0
    sta $d011
    sta $d01a
    sta $d404
    sta $d40b
    sta $d412
    sta $d418
wait_release:
    lda $dc01
    and #$10
    beq wait_release
    lda #$ff
    sta $dc00
    lda #$20
    sta $d03f
    lda #0
    sta $d03a
    ldx #0
restore_rgb:
    txa
    clc
    adc #$40
    sta $d039
    lda saved_palette,x
    sta $d03b
    inx
    cpx #64
    bne restore_rgb
    ldx #0
restore_yuv:
    txa
    clc
    adc #$a0
    sta $d039
    lda saved_palette+64,x
    sta $d03b
    inx
    cpx #48
    bne restore_yuv
    lda #0
    sta $d037
skip_intro:
    ldx #0
copy_handoff:
    lda handoff_image,x
    sta $0200,x
    inx
    bne copy_handoff
    ldx #0
copy_handoff_tail:
    lda handoff_image+256,x
    sta $0300,x
    inx
    bne copy_handoff_tail
    jmp $0200

; Every overlay is restored in reverse order, then saved/drawn forward.
; All actors are redrawn together, so overlapping save-under regions are valid.
animate:
    lda have_actors
    beq no_old
    ldx #5
restore_actor:
    stx actor_slot
    jsr dimensions
    lda #0
    sta desc+2
    sta desc+5
    sta desc+6
    sta desc+7
    sta desc+8
    sta desc+9
    sta desc+14
    lda buffer_hi,x
    sta desc+3
    lda #32
    sta desc+4
    lda #160
    sta desc+10
    lda old_xlo,x
    sta desc+11
    lda old_xhi,x
    sta desc+12
    lda old_y,x
    sta desc+13
    jsr blit
    ldx actor_slot
    dex
    bpl restore_actor
no_old:
    ldy anim_phase
    lda actor_lo,y
    sta rec
    lda actor_hi,y
    sta rec+1
    ldx #0
new_actor:
    stx actor_slot
    jsr dimensions
    ldy #0
    lda (rec),y
    sta image_lo
    iny
    lda (rec),y
    sta image_hi
    iny
    lda (rec),y
    sta old_xlo,x
    sta desc+5
    iny
    lda (rec),y
    sta old_xhi,x
    sta desc+6
    iny
    lda (rec),y
    sta old_y,x
    sta desc+7
    lda #0
    sta desc+2
    sta desc+3
    sta desc+8
    sta desc+11
    sta desc+12
    sta desc+13
    sta desc+14
    lda #160
    sta desc+4
    lda buffer_hi,x
    sta desc+9
    lda #32
    sta desc+10
    jsr blit
    ldx actor_slot
    lda image_lo
    sta desc+2
    lda image_hi
    sta desc+3
    lda actor_w,x
    lsr a
    sta desc+4
    lda #0
    sta desc+5
    sta desc+6
    sta desc+7
    sta desc+8
    sta desc+9
    lda #160
    sta desc+10
    lda old_xlo,x
    sta desc+11
    lda old_xhi,x
    sta desc+12
    lda old_y,x
    sta desc+13
    lda #8
    sta desc+14
    jsr blit
    lda rec
    clc
    adc #5
    sta rec
    bcc next_actor
    inc rec+1
next_actor:
    ldx actor_slot
    inx
    cpx #6
    beq actors_done
    jmp new_actor
actors_done:
    lda #1
    sta have_actors
    rts
dimensions:
    lda actor_w,x
    sta desc
    lda actor_h,x
    sta desc+1
    rts

write_palette:
    ldy pal_phase
    lda palette_lo,y
    sta pp
    lda palette_hi,y
    sta pp+1
    lda #$21
    sta $d03f
    lda #0
    sta $d035
    sta $d03a
    lda colour_index
    asl a
    clc
    adc colour_index
    asl a
    tay
colour_loop:
    lda colour_index
    asl a
    asl a
    clc
    adc #$40
    sta $d039
    lda (pp),y
    sta $d03b
    iny
    lda (pp),y
    sta $d03b
    iny
    lda (pp),y
    sta $d03b
    iny
    lda comp_on
    beq no_composite
    lda colour_index
    ora #$a0
    sta $d039
    lda (pp),y
    tax
    lda LUM_TAB,x
    sta $d03b
    iny
    lda colour_index
    ora #$b0
    sta $d039
    lda (pp),y
    sta $d03b
    iny
    lda colour_index
    ora #$c0
    sta $d039
    lda (pp),y
    sta $d03b
    iny
    jmp colour_next
no_composite:
    iny
    iny
    iny
colour_next:
    inc colour_index
    dec colour_count
    bne colour_loop
    rts

magic: .text "VIC2"
video_rate: .byte 50
tick_acc: .byte 0
pal_phase: .byte 0
anim_phase: .byte 0
pal_count: .byte 0
anim_count: .byte 0
colour_index: .byte 0
colour_count: .byte 0
have_actors: .byte 0
actor_slot: .byte 0
image_lo: .byte 0
image_hi: .byte 0
old_xlo: .byte 0,0,0,0,0,0
old_xhi: .byte 0,0,0,0,0,0
old_y: .byte 0,0,0,0,0,0
buffer_hi: .byte $c4,$ca,$d0,$d6,$dc,$e2
desc: .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
saved_palette:
.incbin "build/zero112.bin"
.include "build/blit.asm"
.include "build/comp-init.asm"
.include "build/bb-vram.asm"
.include "assets/music/player.asm"
.include "assets/music/tables-pal.asm"
.include "build/intro-data.asm"
handoff_image:
.incbin "build/handoff.bin"
scene_packed:
.incbin "build/scene.prg.bb-stream"
payload_packed:
.incbin "build/swinth-kawari.prg.bb-stream"
intro_end:
