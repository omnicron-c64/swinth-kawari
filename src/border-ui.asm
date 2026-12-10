; Three raster-multiplexed hires sprite bands. VIC bank 3, pointers $fbf8.
; UI pages: $e000-$e3ff / $e400-$e7ff (top 8 + footer 8 sprites).
; $e800: four opaque black rows, masking raw CP zero page/stack at y=50.
sprites_init:
    lda $dd02
    ora #3
    sta $dd02
    lda $dd00
    and #$fc
    sta $dd00
    lda #$e4
    sta $d018
    lda #0
    sta $d015
    sta $d017
    sta $d01b
    sta $d01c
    sta $d01d
    ; With the vertical border open, legacy pixels must also be black.
    ldx #0
ui_legacy_clear:
    sta $f800,x
    sta $f900,x
    sta $fa00,x
    sta $fb00,x
    sta $d800,x
    sta $d900,x
    sta $da00,x
    sta $db00,x
    inx
    bne ui_legacy_clear
    ldx #63
ui_mask_clear:
    sta $e800,x
    dex
    bpl ui_mask_clear
    lda #$ff
    ldx #11
ui_mask_ink:
    sta $e800,x
    dex
    bpl ui_mask_ink
    jsr update_ui
    rts

ui_irq_dispatch:
    txa
    beq ui_top_irq
    cmp #1
    beq ui_mask_irq
    cmp #2
    beq ui_hires_on
    cmp #4
    beq ui_footer_irq
    cmp #5
    bne ui_restore_border
    ; TC64 keeps fetching hires pixels while the legacy border is open.
    ; Disable only the hires display outside the picture, retaining mode 2.
    lda #$40
    sta $d037
    ; 24-row closing line has passed; bypass the 25-row closing line.
    lda #$13
    sta $d011
    jmp irq_finish
ui_restore_border:
    lda #$1b
    sta $d011
    jmp irq_finish
ui_hires_on:
    lda #$50
    sta $d037
    jmp irq_finish
ui_top_irq:
    lda ui_ready_base
    sta ui_active_base
    sta ui_sprite_base
    lda #27
    sta ui_y
    jsr ui_text_band
    jmp irq_finish
ui_footer_irq:
    lda ui_active_base
    clc
    adc #8
    sta ui_sprite_base
    lda #250
    sta ui_y
    jsr ui_text_band
    jmp irq_finish
ui_mask_irq:
    ; Unrolled so the top text can finish at y=44 and mask DMA starts at 50.
    lda #24
    sta $d000
    lda #72
    sta $d002
    lda #120
    sta $d004
    lda #168
    sta $d006
    lda #216
    sta $d008
    lda #8
    sta $d00a
    lda #56
    sta $d00c
    lda #50
    sta $d001
    sta $d003
    sta $d005
    sta $d007
    sta $d009
    sta $d00b
    sta $d00d
    lda #$a0
    sta $fbf8
    sta $fbf9
    sta $fbfa
    sta $fbfb
    sta $fbfc
    sta $fbfd
    sta $fbfe
    lda #0
    sta $d027
    sta $d028
    sta $d029
    sta $d02a
    sta $d02b
    sta $d02c
    sta $d02d
    lda #$60
    sta $d010
    lda #$7f
    sta $d01d
    sta $d015
    jmp irq_finish
ui_text_band:
    lda #0
    sta $d01d
    lda #$80
    sta $d010
    lda #$ff
    sta $d015
    ldx #7
ui_position:
    txa
    asl a
    tay
    lda ui_x_positions,x
    sta $d000,y
    lda ui_y
    sta $d001,y
    lda #15
    sta $d027,x
    txa
    clc
    adc ui_sprite_base
    sta $fbf8,x
    dex
    bpl ui_position
    rts

; Build only when visible status changes, never overwrite a pending page.
; The top IRQ publishes the completed page atomically for the whole field.
update_ui:
    lda ui_ready_base
    cmp ui_active_base
    beq ui_can_build
    rts
ui_can_build:
    lda ticks+1
    and #3
    sta ui_page
    lda symmetry
    and #4
    ora paused
    sta ui_flags
    lda track
    cmp ui_sig_track
    bne ui_changed
    lda effect
    cmp ui_sig_fx
    bne ui_changed
    lda ui_flags
    cmp ui_sig_flags
    bne ui_changed
    lda speed
    cmp ui_sig_speed
    bne ui_changed
    lda ui_page
    cmp ui_sig_page
    bne ui_changed
    rts
ui_changed:
    lda track
    sta ui_sig_track
    lda effect
    sta ui_sig_fx
    lda ui_flags
    sta ui_sig_flags
    lda speed
    sta ui_sig_speed
    lda ui_page
    sta ui_sig_page
    lda ui_active_base
    eor #$10
    sta ui_build_base
    cmp #$90
    lda #$e0
    bcc ui_page_address
    lda #$e4
ui_page_address:
    sta ui_build_hi
    sta dst+1
    lda #0
    sta dst
    ldx #4
    ldy #0
ui_clear_page:
    sta (dst),y
    iny
    bne ui_clear_page
    inc dst+1
    dex
    bne ui_clear_page
    ldx #23
ui_copy_title:
    lda ui_top_template,x
    sta ui_message,x
    dex
    bpl ui_copy_title
    lda effect
    jsr ui_times24
    tay
    ldx #0
ui_copy_effect:
    lda ui_effect_templates,y
    sta ui_message+24,x
    iny
    inx
    cpx #24
    bcc ui_copy_effect
    lda #45
    ldx symmetry
    txa
    and #4
    beq ui_aa_off
    lda #43
    bne ui_aa_label
ui_aa_off:
    lda #45
ui_aa_label:
    sta ui_message+47
    lda track
    clc
    adc #49
    sta ui_message+41
    lda ui_page
    jsr ui_times24
    tay
    ldx #0
ui_copy_footer:
    lda ui_footer_templates,y
    sta ui_message+48,x
    iny
    inx
    cpx #24
    bcc ui_copy_footer
    lda ui_page
    bne ui_footer_ready
    lda track
    clc
    adc #49
    sta ui_message+48+13
    lda speed
    clc
    adc #48
    sta ui_message+48+22
    lda #32
    ldx paused
    beq ui_pause_label
    lda #80
ui_pause_label:
    sta ui_message+48+23
ui_footer_ready:
    lda #0
    sta ui_char
ui_next_char:
    ldx ui_char
    lda ui_cell_lo,x
    sta dst
    lda ui_cell_hi,x
    clc
    adc ui_build_hi
    sta dst+1
    lda ui_message,x
    sec
    sbc #32
    tax
    lda ui_font_lo,x
    sta src
    lda ui_font_hi,x
    sta src+1
    ldx #0
ui_glyph_row:
    txa
    tay
    lda (src),y
    ldy ui_row_offsets,x
    sta (dst),y
    inx
    cpx #7
    bcc ui_glyph_row
    inc ui_char
    lda ui_char
    cmp #72
    bcc ui_next_char
    lda ui_build_base
    sta ui_ready_base
    rts
ui_times24:
    asl a
    asl a
    asl a
    sta tmp
    asl a
    clc
    adc tmp
    rts
