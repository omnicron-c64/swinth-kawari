; Interpolate animated nodes once, then connect them with effect-specific
; topology. Classic mode instead samples the endpoints at several past times.
make_geometry:
    lda #0
    sta next_idx
    sta tail_idx
    lda effect
    bne geometry_mesh
geometry_trail:
    lda tail_idx
    asl a
    asl a
    clc
    adc tail_idx
    sta tmp
    lda next_phase
    sec
    sbc tmp
    jsr load_nodes
    lda #0
    sta edge_a
    lda #1
    sta edge_b
    lda tail_idx
    lsr a
    sta tmp
    lda #13
    sec
    sbc tmp
    sta edge_ink
    jsr make_edge
    inc tail_idx
    lda tail_idx
    cmp tail_length
    bcc geometry_trail
    rts
geometry_mesh:
    lda next_phase
    jsr load_nodes
    ldx effect
    lda fx_edges_lo,x
    sta pp
    lda fx_edges_hi,x
    sta pp+1
    lda fx_count,x
    sta edge_count
    lda #0
    sta edge_index
geometry_edges:
    ldy edge_index
    lda (pp),y
    sta edge_a
    iny
    lda (pp),y
    sta edge_b
    iny
    lda (pp),y
    sta edge_ink
    iny
    sty edge_index
    jsr make_edge
    dec edge_count
    bne geometry_edges
    rts
make_edge:
    ldx next_idx
    ldy edge_a
    lda nodes_x,y
    sta next_packet,x
    lda nodes_xh,y
    sta next_packet+1,x
    lda nodes_y,y
    sta next_packet+2,x
    ldy edge_b
    lda nodes_x,y
    sta next_packet+3,x
    lda nodes_xh,y
    sta next_packet+4,x
    lda nodes_y,y
    sta next_packet+5,x
    lda edge_ink
    sta next_packet+6,x
    txa
    clc
    adc #7
    sta next_idx
    rts

; A = full 8-bit animation phase. 32 keyframes plus 8 fractional steps.
load_nodes:
    sta sample_phase
    and #7
    sta sample_frac
    asl a
    asl a
    asl a
    asl a
    asl a
    sta frac32
    lda sample_phase
    lsr a
    lsr a
    lsr a
    sta sample_key
    ldx effect
    lda fx_frames_lo,x
    sta path
    lda fx_frames_hi,x
    sta path+1
    lda fx_stride,x
    sta node_stride
    lda fx_nodes,x
    sta node_count
    lda sample_key
    jsr frame_address
    lda $d032
    clc
    adc path
    sta src
    lda $d031
    adc path+1
    sta src+1
    lda sample_key
    clc
    adc #1
    and #31
    jsr frame_address
    lda $d032
    clc
    adc path
    sta dst
    lda $d031
    adc path+1
    sta dst+1
    lda #0
    sta node_index
node_loop:
    jsr tween_coordinate
    tay
    ldx node_index
    lda x_lo,y
    sta nodes_x,x
    lda x_hi,y
    sta nodes_xh,x
    jsr advance_nodes
    jsr tween_coordinate
    ldx node_index
    sta nodes_y,x
    jsr advance_nodes
    inc node_index
    lda node_index
    cmp node_count
    bcc node_loop
    rts
frame_address:
    sta $d030
    lda #0
    sta $d02f
    sta $d031
    lda node_stride
    sta $d032
    lda #0
    sta $d033
    rts
advance_nodes:
    inc src
    bne advance_next
    inc src+1
advance_next:
    inc dst
    bne advance_done
    inc dst+1
advance_done:
    rts
; a + ((b-a)*frac)>>3 (arithmetic). Multiplying by frac*32 puts bits 3-10 of
; (b-a)*frac in the second result byte, so no software shift is needed.
tween_coordinate:
    ldy #0
    lda (src),y
    sta tween_a
    ldx sample_frac
    beq tween_done
    lda (dst),y
    sec
    sbc tween_a
    sta $d030
    lda #0
    sbc #0
    sta $d02f
    lda #0
    sta $d031
    lda frac32
    sta $d032
    lda #2
    sta $d033
    lda $d031
    clc
    adc tween_a
tween_done:
    rts

