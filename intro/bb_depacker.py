"""Labelled adaptation of HCL's supplied 2003 ByteBoozer depacker.

CPU version preserves the original format. VRAM version replaces the two
output loops with Kawari port writes and reads copy matches from port 2.
"""


def source(vram=False):
    setup='''    lda #5
    sta $d03f
    lda #0
    sta $d035
    sta $d036
    lda put
    sta $d039
    lda put+1
    sta $d03a
''' if vram else ''
    plain='    sta $d03b' if vram else '    sta (put),y'
    copysetup='''    lda cps
    sta $d03c
    lda cps+1
    sta $d03d
''' if vram else ''
    copy='    lda $d03e\n    sta $d03b' if vram else '    lda (cps),y\n    sta (put),y'
    return '''cpl = $02
cur = $03
zp = $04
put = $04
get = $06
cps = $08
Decrunch:
    sty get
    stx get+1
    ldy #2
bb_header:
    lda (get),y
    sta cur,y
    dey
    bpl bb_header
'''+setup+'''    clc
    lda #3
    adc get
    sta get
    bcc D_loop
    inc get+1
D_loop:
    jsr D_get
Dl_1:
    php
    lda #1
Dl_2:
    jsr D_get
    bcc Dl_2e
    jsr D_get
    rol a
    bpl Dl_2
Dl_2e:
    plp
    bcs D_copy
D_plain:
    sta cpl
    ldy #0
bb_literal:
    lda (get),y
'''+plain+'''
    iny
    cpy cpl
    bne bb_literal
    ldx #2
    jsr D_add
    iny
    bne bb_implicit
    jmp D_loop
bb_implicit:
    sec
    jmp Dl_1
D_copy:
    adc #0
    bne bb_match
    rts
bb_match:
    sta cpl
    cmp #3
    lda #0
    sta cps
    sta cps+1
    rol a
    jsr D_get
    rol a
    jsr D_get
    rol a
    tax
Dc_1s:
    ldy Tab,x
Dc_1:
    jsr D_get
    rol cps
    rol cps+1
    dey
    bne Dc_1
    txa
    dex
    and #3
    beq Dc_1e
    inc cps
    bne Dc_1s
    inc cps+1
    bne Dc_1s
Dc_1e:
    sec
    lda put
    sbc cps
    sta cps
    lda put+1
    sbc cps+1
    sta cps+1
'''+copysetup+'''bb_copy:
'''+copy+'''
    iny
    cpy cpl
    bne bb_copy
    ldx #0
    jsr D_add
    jmp D_loop
D_get:
    asl cur
    bne Dg_end
    pha
    tya
    pha
    ldy #0
    lda (get),y
    inc get
    bne bb_get_page
    inc get+1
bb_get_page:
    sec
    rol a
    sta cur
    pla
    tay
    pla
Dg_end:
    rts
D_add:
    clc
    tya
    adc zp,x
    sta zp,x
    bcc bb_add_page
    inc zp+1,x
bb_add_page:
    dex
    dex
    bpl D_add
    rts
Tab: .byte 4,2,2,2,5,2,2,3
'''
