; Swinth / Light Fantastic -- Kawari 1.20, PAL and NTSC.
; Host RAM $0801..data_end, original SID $9000..$cd3f.
; VRAM: frames $0000/$8000, renderer $7d00, row tables $fd00,
; command packets $fea0, mailbox $fff0. No persistent register writes.
src = $f0
dst = $f2
pp = $f4
path = $f6
tmp = $f8
tmp2 = $f9
count = $fa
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
    lda #$35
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
    ldx #3
unlock:
    lda magic,x
    sta $d03f
    dex
    bpl unlock
    lda #$83
    jsr ov_read
    cmp #1
    bne unsupported
    lda #$84
    jsr ov_read
    cmp #20
    bcc unsupported
    lda #$88
    jsr ov_read
    and #1
    beq unsupported
    jmp supported
unsupported:
    ; A readable stock C64 screen, including on a locked/non-Kawari VIC.
    lda #0
    sta $d037
    lda #$1b
    sta $d011
    lda #$17
    sta $d018
    lda #8
    sta $d016
    ldx #0
error_text:
    lda error_message,x
    beq error_stop
    sta $0400,x
    lda #1
    sta $d800,x
    inx
    bne error_text
error_stop:
    jmp error_stop
supported:
    lda #$22
    ldx #1
    jsr ov_write
    ldx #0
save_rgb:
    txa
    clc
    adc #$40
    jsr ov_read
    sta saved_rgb,x
    inx
    cpx #64
    bne save_rgb
    ldx #0
save_yuv:
    txa
    clc
    adc #$a0
    jsr ov_read
    sta saved_yuv,x
    inx
    cpx #48
    bne save_yuv
    lda #$80
    jsr ov_read
    and #63
    cmp #8
    bcc black_default
    cmp #48
    bcc black_ok
black_default:
    lda #25
black_ok:
    sta black
    lda #63
    sec
    sbc black
    sta white_range
    ; Measure the upper part of the current raster, without assuming ROM state.
    lda #60
    sta video_rate
detect_high:
    bit $d011
    bpl detect_high
detect_length:
    bit $d011
    bpl detected_ntsc
    lda $d012
    cmp #32
    bcc detect_length
    lda #50
    sta video_rate
detected_ntsc:
    lda #0
    sta back
    sta $d038
    lda #$40
    sta $d037
    jsr sprites_init
    lda #0
    sta dst
    sta dst+1
    lda #$ff
    sta count_lo
    sta count_hi
    jsr fill
    lda #0
    sta $d03f
    lda #$ff
    sta $d039
    sta $d03a
    lda #0
    sta $d03b
    lda #<bg_image
    sta src
    lda #>bg_image
    sta src+1
    lda #1
    sta $d03f
    lda #0
    sta $d039
    sta $d03a
unpack:
    jsr read_byte
    beq unpack_done
    tax
    jsr read_byte
unpack_run:
    sta $d03b
    dex
    bne unpack_run
    jmp unpack
unpack_done:
    ; Blitter duplicates the static picture into the other frame.
    jsr copy_frame
    lda #<cp_image
    sta src
    lda #>cp_image
    sta src+1
    lda #0
    sta dst
    lda #$7d
    sta dst+1
    lda #<CP_LENGTH
    sta count_lo
    lda #>CP_LENGTH
    sta count_hi
    jsr upload
    lda #<row_lo
    sta src
    lda #>row_lo
    sta src+1
    lda #0
    sta dst
    lda #$fd
    sta dst+1
    lda #<400
    sta count_lo
    lda #>400
    sta count_hi
    jsr upload
    ldx #31
install_stub:
    lda stub_image,x
    sta $02da,x
    dex
    bpl install_stub
    lda #$91
    sta $02db
    jsr $02da
    lda #$20
    ldx #0
    jsr ov_write
    lda #$21
    ldx #$7d
    jsr ov_write
    lda #$2b
    ldx #0
    jsr ov_write
    ; Clear request before releasing the coprocessor.
    lda #0
    sta $d03f
    lda #$f0
    sta $d039
    lda #$ff
    sta $d03a
    lda #0
    sta $d03b
    lda #$22
    ldx #0
    jsr ov_write
    lda #<irq
    sta $fffe
    lda #>irq
    sta $ffff
    lda #<nmi
    sta $fffa
    lda #>nmi
    sta $fffb
    lda #16
    sta $d012
    lda #$ff
    sta $d019
    lda #1
    sta $d01a
    lda #$1b
    sta $d011
    lda #$80
    sta back
    cli
    jsr write_palette
    jsr launch
    jsr prepare
main_loop:
    lda quit
    beq main_continue
    jmp exit
main_continue:
    jsr controls
    jsr update_ui
    ; Poll the mailbox once per raster line: every access to $d02f-$d03f
    ; briefly stalls the coprocessor.
    lda $d012
poll_wait:
    cmp $d012
    beq poll_wait
    lda #0
    sta $d03f
    lda #$f0
    sta $d039
    lda #$ff
    sta $d03a
    lda $d03b
    bne main_loop
    ; Flip only outside the picture: from line 253 (after the last border
    ; IRQ stage) through line 11 (before the line-16 sprite stage).
top_border:
    jsr flip_window
    bcc top_border
    ; An IRQ between the high/low raster reads can straddle line 256.
    ; Recheck the commit window atomically, then release immediately.
    sei
    jsr flip_window
    bcs border_locked
    cli
    jmp top_border
border_locked:
    lda back
    bne present
    ; CP zero page / stack share the first 512 bytes of frame zero.
    ; Its idle loop touches neither. Clear the four blank top rows now.
    lda #0
    sta dst
    sta dst+1
    lda #<640
    sta count_lo
    lda #>640
    sta count_hi
    jsr fill
present:
    lda back
    asl a
    lda #0
    rol a
    sta $d038
    cli
frame_presented:
    inc frames
    bne frame_no_carry
    inc frames+1
frame_no_carry:
    lda back
    eor #$80
    sta back
    jsr launch
    ; Palette and next geometry run while the CP draws this frame.
    jsr write_palette
    jsr prepare
    jmp main_loop

; C=1 when the raster is in the flip window: line >= 256, < 12 or >= 253.
; The window is contiguous across 255/256 and the frame wrap, so a line
; change between the two reads cannot give a false yes.
flip_window:
    lda $d011
    bmi flip_yes
    lda $d012
    cmp #12
    bcc flip_yes
    cmp #253
    rts
flip_yes:
    sec
    rts

; Atomic music clock. Tick rate is 50/50 PAL or 50/60 NTSC raster interrupts.
; Graphics never disables IRQs while waiting for the coprocessor or DMA.
irq:
    pha
    txa
    pha
    tya
    pha
    lda #1
    sta $d019
    ldx irq_stage
    inc all_irqs
    bne irq_total_ok
    inc all_irqs+1
irq_total_ok:
    lda $d012
    sec
    sbc ui_expected,x
    cmp #2
    bcc irq_on_time
    inc late_irqs
irq_on_time:
    cpx #3
    beq irq_music
    jmp ui_irq_dispatch
irq_music:
    inc raster_irqs
    bne irq_count_ok
    inc raster_irqs+1
irq_count_ok:
    lda #1
    sta $d019
    lda accumulator
    clc
    adc #50
    cmp video_rate
    bcc irq_no_tick
    sec
    sbc video_rate
    sta accumulator
    inc ticks
    bne irq_tick_ok
    inc ticks+1
irq_tick_ok:
    lda request_track
    beq irq_auto
    sec
    sbc #1
    sta track
    lda #0
    sta request_track
    jsr music_init
    jmp irq_play
irq_auto:
    lda $02db
    bne irq_play
    inc track
    lda track
    cmp #9
    bcc irq_track_ok
    lda #0
    sta track
irq_track_ok:
    jsr music_init
irq_play:
    jsr $02ea
    inc music_ticks
    bne irq_done
    inc music_ticks+1
    jmp irq_done
irq_no_tick:
    sta accumulator
irq_done:
irq_finish:
    ldx irq_stage
    lda ui_times,x
    sta $d012
    inx
    cpx #7
    bcc irq_stage_ok
    ldx #0
irq_stage_ok:
    stx irq_stage
    pla
    tay
    pla
    tax
    pla
nmi:
    rti
music_init:
    ldx #24
    lda #0
music_silence:
    sta $d400,x
    dex
    bpl music_silence
    ldx track
    lda song_select,x
    sta $02db
    jsr $02da
    rts

.include "src/border-ui.asm"

; DMA zero fill of count_hi:count_lo at dst. Wait for BOTH count bytes.
fill:
    lda #15
    sta $d03f
    lda dst
    sta $d039
    lda dst+1
    sta $d03a
    lda count_lo
    sta $d035
    lda count_hi
    sta $d036
    lda #0
    sta $d03c
    lda #4
    sta $d03b
dma_wait:
    lda $d035
    ora $d036
    bne dma_wait
    rts
upload:
    lda #0
    sta $d035
    sta $d036
    lda #1
    sta $d03f
    lda dst
    sta $d039
    lda dst+1
    sta $d03a
upload_loop:
    lda count_lo
    ora count_hi
    beq upload_done
    jsr read_byte
    sta $d03b
    lda count_lo
    bne upload_dec
    dec count_hi
upload_dec:
    dec count_lo
    jmp upload_loop
upload_done:
    rts
read_byte:
    ldy #0
    lda (src),y
    inc src
    bne read_done
    inc src+1
read_done:
    cmp #0
    rts
ov_read:
    pha
    lda #$20
    sta $d03f
    lda #0
    sta $d03a
    pla
    sta $d039
    lda $d03b
    rts
ov_write:
    pha
    lda #$20
    sta $d03f
    lda #0
    sta $d03a
    pla
    sta $d039
    stx $d03b
    rts

; The blitter initializes the second empty framebuffer before CP code upload.
copy_frame:
    lda #0
    sta blit_y
    lda #200
    sta blit_h
    lda #0
    sta blit_src
    lda #$80
    sta blit_dst
    jmp blit
blit:
    lda #15
    sta $d03f
    lda #1
    sta $d02f
    lda #64
    sta $d030
    lda #0
    sta $d031
    lda blit_h
    sta $d032
    lda blit_src
    sta $d035
    lda #0
    sta $d036
    sta $d039
    sta $d03a
    lda blit_y
    sta $d03c
    lda #160
    sta $d03d
    lda #32
    sta $d03b
    lda #0
    sta $d02f
    lda blit_dst
    sta $d035
    lda #160
    sta $d03d
    lda #64
    sta $d03b
blit_wait:
    lda $d03d
    bne blit_wait
    rts

; Geometry is normally prepared while the CP draws the previous frame.
; Rebuild it here if a key or the monitor changed the effect or trail length
; since then, so a packet never disagrees with the visible mode.
launch:
    lda effect
    cmp prep_effect
    bne launch_refresh
    lda tail_length
    cmp prep_tail
    beq launch_fill
launch_refresh:
    jsr prepare
launch_fill:
    ; Rows this frame will touch: packet Y range, +-1 for the AA neighbour,
    ; plus its V mirror, clamped to rows 4-199.
    lda next_ymin
    sec
    sbc #1
    cmp #4
    bcc band_lo_clamp
    cmp #200
    bcc band_lo_ok
band_lo_clamp:
    lda #4
band_lo_ok:
    sta band_lo
    lda next_ymax
    cmp #199
    bcs band_hi_clamp
    adc #1
    bne band_hi_ok
band_hi_clamp:
    lda #199
band_hi_ok:
    sta band_hi
    lda symmetry
    and #2
    beq band_ready
    lda #199
    sec
    sbc band_hi
    sta tmp
    lda #199
    sec
    sbc band_lo
    sta tmp2
    lda tmp
    cmp band_lo
    bcs band_mirror_hi
    sta band_lo
band_mirror_hi:
    lda tmp2
    cmp band_hi
    bcc band_ready
    sta band_hi
band_ready:
    ; Clear only the rows this bank's previous frame touched.
    lda back
    asl a
    lda #0
    rol a
    tax
    ldy drawn_lo,x
    lda row_lo,y
    sta dst
    lda row_hi,y
    sta tmp2
    clc
    adc back
    sta dst+1
    lda #<32000
    sta count_lo
    lda #>32000
    sta count_hi
    ldy drawn_hi,x
    cpy #199
    bcs band_to_end
    iny
    lda row_lo,y
    sta count_lo
    lda row_hi,y
    sta count_hi
band_to_end:
    lda count_lo
    sec
    sbc dst
    sta count_lo
    lda count_hi
    sbc tmp2
    sta count_hi
    lda band_lo
    sta drawn_lo,x
    lda band_hi
    sta drawn_hi,x
    jsr fill
    ; Commit the prepared frame: phase and packet describe what is drawn.
    lda next_phase
    sta phase
    lda next_idx
    sta packet_idx
    ; Packet upload: 1..224 bytes, ~22 cycles/byte. Clear both port index
    ; registers first (the blitter shares them), as upload does.
    lda #0
    sta $d035
    sta $d036
    lda #1
    sta $d03f
    lda #$a0
    sta $d039
    lda #$fe
    sta $d03a
    ldx #0
upload_packet:
    lda next_packet,x
    sta $d03b
    sta packet,x
    inx
    cpx packet_idx
    bne upload_packet
    ; Data first, request last: the coprocessor cannot see a partial packet.
    lda #1
    sta $d03f
    lda #$f1
    sta $d039
    lda #$ff
    sta $d03a
    lda back
    sta $d03b
    lda packet_idx
    sta $d03b
    lda symmetry
    sta $d03b
    lda #0
    sta $d03f
    lda #$f0
    sta $d039
    lda #1
    sta $d03b
    rts

; Sample logical time, apply automatic effect changes and build the next
; packet in next_packet. Uses only C64 RAM and the hardware multiplier.
prepare:
    ; Hardware multiply: phase = (logical time * speed) / 2.
    ; Capture time without tearing when the low byte rolls in the IRQ.
snapshot:
    lda ticks+1
    sta phase_hi
    lda ticks
    sta phase_lo
    lda ticks+1
    cmp phase_hi
    bne snapshot
    lda paused
    bne phase_frozen
    lda phase_hi
    sta $d02f
    lda phase_lo
    sta $d030
    lda #0
    sta $d031
    lda speed
    sta $d032
    lda #0
    sta $d033
    lda $d031
    lsr a
    lda $d032
    ror a
    sta next_phase
phase_frozen:
    ; Automatic effect changes every 768 logical ticks (~15.36 seconds).
    lda auto_fx
    beq effect_ready
    lda phase_hi
    cmp effect_clock
    beq effect_ready
    sta effect_clock
    inc effect_div
    lda effect_div
    cmp #3
    bcc effect_ready
    lda #0
    sta effect_div
    jsr next_effect
effect_ready:
    jsr make_geometry
    ; Y range of the prepared packet, for the band-limited clear.
    lda #255
    sta next_ymin
    lda #0
    sta next_ymax
    ldx #0
band_scan:
    lda next_packet+2,x
    jsr band_add
    lda next_packet+5,x
    jsr band_add
    txa
    clc
    adc #7
    tax
    cpx next_idx
    bne band_scan
    lda effect
    sta prep_effect
    lda tail_length
    sta prep_tail
    rts
band_add:
    cmp next_ymin
    bcs band_add_max
    sta next_ymin
band_add_max:
    cmp next_ymax
    bcc band_add_done
    sta next_ymax
band_add_done:
    rts

write_palette:
    ; Divide logical time by 12: one hue step each 240ms (64-step loop).
    lda ticks+1
    sta $d02f
    lda ticks
    sta $d030
    lda #0
    sta $d031
    lda #12
    sta $d032
    lda #1
    sta $d033
    lda $d032
    clc
    adc palette_offset
    ldx effect
    clc
    adc fx_theme,x
    and #63
    cmp last_palette
    bne palette_changed
    rts
palette_changed:
    sta last_palette
    tax
    lda pal_lo,x
    clc
    adc #<palettes
    sta pp
    lda pal_hi,x
    adc #>palettes
    sta pp+1
    lda #0
    sta pal_index
pal_loop:
    lda pal_index
    asl a
    asl a
    clc
    adc #$40
    sta pal_address
    ldy #0
pal_rgb:
    lda #$20
    sta $d03f
    lda #0
    sta $d03a
    lda pal_address
    sta $d039
    lda (pp),y
    sta $d03b
    inc pal_address
    iny
    cpy #3
    bcc pal_rgb
    ; Gamma-adjust luma using the board black level and hardware multiply.
    lda (pp),y
    tax
    lda gamma,x
    sta $d030
    lda #0
    sta $d02f
    sta $d031
    lda white_range
    sta $d032
    lda #0
    sta $d033
    lda $d032
    clc
    adc #127
    lda $d031
    adc black
    tax
    lda pal_index
    ora #$a0
    jsr ov_write
    iny
    lda (pp),y
    tax
    lda pal_index
    ora #$b0
    jsr ov_write
    iny
    lda (pp),y
    tax
    lda pal_index
    ora #$c0
    jsr ov_write
    lda pp
    clc
    adc #6
    sta pp
    bcc pal_ptr_ok
    inc pp+1
pal_ptr_ok:
    inc pal_index
    lda pal_index
    cmp #16
    bcs palette_done
    jmp pal_loop
palette_done:
    rts

controls:
    lda ticks
    cmp key_tick
    bne scan_keys
    rts
scan_keys:
    sta key_tick
    lda #$ff
    sta $dc02
    lda #0
    sta $dc03
    lda #0
    sta key_code
    ldx #7
scan_row:
    lda key_rows,x
    sta $dc00
    lda $dc01
    eor #$ff
    beq scan_next
    ldy #0
scan_bit:
    lsr a
    bcs key_found
    iny
    bne scan_bit
key_found:
    txa
    asl a
    asl a
    asl a
    sta tmp
    tya
    clc
    adc tmp
    tay
    lda keymap,y
    sta key_code
scan_next:
    dex
    bpl scan_row
    lda #$ff
    sta $dc00
    lda key_code
    cmp last_key
    beq controls_return
    sta last_key
    cmp #0
    beq controls_return
    cmp #10
    bcs special_key
    sta request_track
controls_return:
    rts
special_key:
    cmp #10
    bne key_fx
    lda track
    clc
    adc #2
    cmp #10
    bcc key_track_ready
    lda #1
key_track_ready:
    sta request_track
    rts
key_fx:
    cmp #11
    bne key_palette
    lda #0
    sta auto_fx
    jsr next_effect
    rts
key_palette:
    cmp #12
    bne key_auto
    lda palette_offset
    clc
    adc #16
    and #63
    sta palette_offset
    rts
key_auto:
    cmp #13
    bne key_pause
    lda auto_fx
    eor #1
    sta auto_fx
    rts
key_pause:
    cmp #14
    bne key_fast
    lda paused
    eor #1
    sta paused
    rts
key_fast:
    cmp #15
    bne key_slow
    lda speed
    cmp #4
    bcs controls_done
    inc speed
    rts
key_slow:
    cmp #16
    bne key_tail
    lda speed
    cmp #1
    beq controls_done
    dec speed
    rts
key_tail:
    cmp #17
    bne key_h
    lda tail_length
    clc
    adc #4
    cmp #17
    bcc key_tail_set
    lda #4
key_tail_set:
    sta tail_length
    rts
key_h:
    cmp #18
    bne key_v
    lda symmetry
    eor #1
    sta symmetry
    rts
key_v:
    cmp #19
    bne key_exit
    lda symmetry
    eor #2
    sta symmetry
    rts
key_exit:
    cmp #21
    bne key_stop
    lda symmetry
    eor #4
    sta symmetry
    rts
key_stop:
    cmp #20
    bne controls_done
    lda #1
    sta quit
controls_done:
    rts
next_effect:
    inc effect
    lda effect
    cmp #6
    bcc effect_ok
    lda #0
    sta effect
effect_ok:
    ldx effect
    lda symmetry
    and #4
    ora fx_reflections,x
    sta symmetry
    rts

exit:
    sei
    lda #$22
    ldx #1
    jsr ov_write
    lda #0
    sta $d01a
    sta $d037
    sta $d418
    sta $d015
    ldx #0
restore_rgb:
    txa
    clc
    adc #$40
    sta tmp2
    lda saved_rgb,x
    stx count
    tax
    lda tmp2
    jsr ov_write
    ldx count
    inx
    cpx #64
    bne restore_rgb
    ldx #0
restore_yuv:
    txa
    clc
    adc #$a0
    sta tmp2
    lda saved_yuv,x
    stx count
    tax
    lda tmp2
    jsr ov_write
    ldx count
    inx
    cpx #48
    bne restore_yuv
    lda #$37
    sta $01
    jmp $fce2

magic:
.byte $32,$43,$49,$56
song_select:
.byte $91,2,3,4,5,6,7,8,9
key_rows:
.byte $fe,$fd,$fb,$f7,$ef,$df,$bf,$7f
; 0 = unassigned; 1..9 tracks; 10 SPACE; 11..14 F1/F3/F5/F7.
keymap:
.byte 0,0,0,14,11,12,13,0
.byte 3,0,21,4,0,0,0,0
.byte 5,0,0,6,0,0,17,0
.byte 7,0,0,8,0,18,0,19
.byte 9,0,0,0,0,0,0,0
.byte 15,0,0,16,0,0,0,0
.byte 0,0,0,0,0,0,0,0
.byte 1,0,0,2,10,0,0,20
error_message:
.byte 19,23,9,14,20,8,32,14,5,5,4,19,32,11,1,23,1,18,9,32,49,46,50,48,32,43,32,54,53,48,50,32,3,16,21,0
back: .byte 0
video_rate: .byte 50
accumulator: .byte 0
raster_irqs: .word 0
all_irqs: .word 0
late_irqs: .byte 0
ticks: .word 0
music_ticks: .word 0
frames: .word 0
track: .byte 0
request_track: .byte 0
effect: .byte 0
effect_clock: .byte 0
effect_div: .byte 0
auto_fx: .byte 1
paused: .byte 0
speed: .byte 1
phase: .byte 0
phase_lo: .byte 0
phase_hi: .byte 0
tail_length: .byte 8
tail_idx: .byte 0
packet_idx: .byte 0
symmetry: .byte 5
palette_offset: .byte 0
last_palette: .byte 255
pal_index: .byte 0
pal_address: .byte 0
black: .byte 25
white_range: .byte 38
count_lo: .byte 0
count_hi: .byte 0
blit_src: .byte 0
blit_dst: .byte 0
blit_y: .byte 0
blit_h: .byte 0
lamp_row: .byte 0
key_tick: .byte 255
key_code: .byte 0
last_key: .byte 0
quit: .byte 0
irq_stage: .byte 0
ui_active_base: .byte $80
ui_ready_base: .byte $80
ui_build_base: .byte $90
ui_build_hi: .byte $e4
ui_sprite_base: .byte $80
ui_y: .byte 27
ui_char: .byte 0
ui_page: .byte 0
ui_sig_track: .byte 255
ui_sig_fx: .byte 255
ui_sig_flags: .byte 255
ui_sig_speed: .byte 255
ui_sig_page: .byte 255
ui_flags: .byte 0
ui_message:
.org ui_message+72
node_index: .byte 0
node_count: .byte 0
edge_index: .byte 0
edge_count: .byte 0
edge_a: .byte 0
edge_b: .byte 0
edge_ink: .byte 0
sample_phase: .byte 0
sample_frac: .byte 0
sample_key: .byte 0
node_stride: .byte 0
tween_a: .byte 0
frac32: .byte 0
tween_spare: .byte 0
label_row: .byte 0
nodes_x:
.org nodes_x+32
nodes_xh:
.org nodes_xh+32
nodes_y:
.org nodes_y+32
packet:
.org packet+224
; Geometry built ahead of time by prepare; committed to packet at launch.
next_phase: .byte 0
next_idx: .byte 0
prep_effect: .byte 255
prep_tail: .byte 0
next_ymin: .byte 0
next_ymax: .byte 0
band_lo: .byte 0
band_hi: .byte 0
; Rows touched by the last frame drawn in bank $00 / $80 (full at startup).
drawn_lo: .byte 4,4
drawn_hi: .byte 199,199
next_packet:
.org next_packet+224
saved_rgb:
.org saved_rgb+64
saved_yuv:
.org saved_yuv+48
.include "src/geometry.asm"
.include "build/data.asm"
data_end:
; The CP image is only read once, at startup. It lives above the VICE audit
; scratch area ($6000-$6fff) so it does not count towards data_end.
.org $7000
cp_image:
.incbin "build/coproc.bin"
.org $9000
.incbin "build/music.bin"
