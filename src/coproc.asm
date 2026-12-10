; Raw VRAM CPU. The two 32000-byte frames leave $7d00-$7fff and
; $fd00-$ffff free. No I/O is accessible from this CPU.
;
; Each line is set up once, then drawn by one of four specialised loops:
; X-major or Y-major, crisp or antialiased. Reflections are extra passes
; over the packet with mirrored endpoints (x'=319-x, y'=199-y), which give
; exactly the mirrored pixels. Within a byte the two pixels are "slot A"
; (first in drawing direction) and "slot B"; the loops are unrolled per slot
; so nibble masks and inks are per-line constants. The column step between
; slots adds cdir (+1 or -1) to the column in Y. The program never modifies itself.
flags = $10
mpass = $11
ci = $12
x0l = $13
x0h = $14
y0 = $15
x1l = $16
x1h = $17
y1 = $18
colour = $19
dxl = $1a
dxh = $1b
dy = $1c
sxneg = $1d
syneg = $1e
nl = $1f
nh = $20
minor = $21
el = $22
eh = $23
cl = $24
ch = $25
ptr = $26
ptr2 = $28
d160l = $2a
d160h = $2b
sela = $2c
keepa = $2d
selb = $2e
keepb = $2f
ql = $30
qh = $31
hl = $32
hh = $33
tl = $34
th = $35
cur = $36
tmp = $37
inkpa = $38
inksa = $3d
inkpb = $42
inksb = $47
cdir = $4c
.org $7d00
cp_start:
    sei
    cld
cp_wait:
    lda $fff0
    beq cp_wait
    ldx #$ff
    txs
    lda $fff3
    sta flags
    lda #0
    sta mpass
; Pass bit 0 = mirror X, bit 1 = mirror Y; only passes enabled by the flags run.
cp_pass:
    lda flags
    eor #3
    and mpass
    bne cp_next_pass
    lda #0
    sta ci
cp_command:
    ldx ci
    cpx $fff2
    beq cp_next_pass
    lda $fea0,x
    sta x0l
    lda $fea1,x
    sta x0h
    lda $fea2,x
    sta y0
    lda $fea3,x
    sta x1l
    lda $fea4,x
    sta x1h
    lda $fea5,x
    sta y1
    lda $fea6,x
    sta colour
    txa
    clc
    adc #7
    sta ci
    lda mpass
    lsr a
    bcc cp_no_hmirror
    lda #<319
    sec
    sbc x0l
    sta x0l
    lda #>319
    sbc x0h
    sta x0h
    lda #<319
    sec
    sbc x1l
    sta x1l
    lda #>319
    sbc x1h
    sta x1h
cp_no_hmirror:
    lda mpass
    and #2
    beq cp_no_vmirror
    lda #199
    sec
    sbc y0
    sta y0
    lda #199
    sec
    sbc y1
    sta y1
cp_no_vmirror:
    jsr cp_line
    jmp cp_command
cp_next_pass:
    inc mpass
    lda mpass
    cmp #4
    bcc cp_pass
    lda #0
    sta $fff0
    jmp cp_wait

; ---- Per-line setup ----
cp_line:
    lda x1l
    sec
    sbc x0l
    sta dxl
    lda x1h
    sbc x0h
    sta dxh
    ldx #0
    bcs cp_dx_pos
    lda #0
    sec
    sbc dxl
    sta dxl
    lda #0
    sbc dxh
    sta dxh
    ldx #1
cp_dx_pos:
    stx sxneg
    lda y1
    sec
    sbc y0
    ldx #0
    bcs cp_dy_pos
    eor #$ff
    adc #1
    ldx #1
cp_dy_pos:
    sta dy
    stx syneg
    ldx y0
    lda $fd00,x
    sta ptr
    lda $fdc8,x
    clc
    adc $fff1
    sta ptr+1
    lda #$a0
    ldx #0
    ldy syneg
    beq cp_rowdir
    lda #$60
    ldx #$ff
cp_rowdir:
    sta d160l
    stx d160h
    clc
    adc ptr
    sta ptr2
    txa
    adc ptr+1
    sta ptr2+1
    ; Slot A is the high nibble when drawing rightwards, low when leftwards.
    ldx #$0f
    ldy #1
    lda sxneg
    beq cp_slots_right
    lda #$0f
    ldx #$f0
    ldy #$ff
    bne cp_slots_set
cp_slots_right:
    lda #$f0
cp_slots_set:
    sta sela
    sta keepb
    stx keepa
    stx selb
    sty cdir
    ; Inks for coverage bins 0-3 and full (index 4), in each slot's nibble.
    ldx #4
cp_inks:
    lda colour
    sec
    sbc cp_pdec,x
    bcs cp_p_ok
    lda #0
cp_p_ok:
    jsr cp_split
    sta inkpa,x
    sty inkpb,x
    lda colour
    sec
    sbc cp_sdec,x
    bcs cp_s_ok
    lda #0
cp_s_ok:
    jsr cp_split
    sta inksa,x
    sty inksb,x
    dex
    bpl cp_inks
    ; Column in Y; tmp = 1 when the first pixel is in slot B.
    lda x0h
    lsr a
    lda x0l
    ror a
    sta tmp
    lda x0l
    and #1
    eor sxneg
    ldy tmp
    sta tmp
    lda dxh
    bne cp_xmajor
    lda dxl
    cmp dy
    bcs cp_xmajor
    jmp cp_ymajor
cp_xmajor:
    lda dxl
    sta nl
    lda dxh
    sta nh
    lda dy
    sta minor
    ldx nl
    inx
    stx cl
    lda nh
    sta ch
    lsr a
    sta hh
    lda nl
    ror a
    sta hl
    lda hh
    lsr a
    sta qh
    lda hl
    ror a
    sta ql
    lda nl
    sec
    sbc ql
    sta tl
    lda nh
    sbc qh
    sta th
    lda flags
    and #4
    bne cp_xa_init
    ; Crisp error is kept as d = e - n (negative); it steps when d reaches 0.
    lda hl
    sec
    sbc nl
    sta el
    lda hh
    sbc nh
    sta eh
    lda tmp
    bne cp_xc_b
    jmp xc_a
cp_xc_b:
    jmp xc_b
cp_xa_init:
    lda #0
    sta el
    sta eh
    lda tmp
    bne cp_xa_b
    jmp xa_a
cp_xa_b:
    jmp xa_b
cp_ymajor:
    lda dy
    sta nl
    lda dxl
    sta minor
    ldx dy
    inx
    stx cl
    lda nl
    lsr a
    sta hl
    lsr a
    sta ql
    lda nl
    sec
    sbc ql
    sta tl
    lda flags
    and #4
    bne cp_ya_init
    lda hl
    sta el
    lda tmp
    bne cp_yc_b
    jmp yc_a
cp_yc_b:
    jmp yc_b
cp_ya_init:
    lda #0
    sta el
    lda tmp
    bne cp_ya_b
    jmp ya_a
cp_ya_b:
    jmp ya_b
; A = value 0-15 -> A = ink for slot A, Y = ink for slot B.
cp_split:
    sta cur
    asl a
    asl a
    asl a
    asl a
    ldy sela
    bmi cp_split_ahi
    tay
    lda cur
    rts
cp_split_ahi:
    ldy cur
    rts
cp_pdec:
.byte 0,2,4,6,0
cp_sdec:
.byte 6,4,2,0,255

; ---- X-major, crisp ----
xc_a:
    lda (ptr),y
    and sela
    cmp inkpa+4
    bcs xc_a_next
    lda (ptr),y
    and keepa
    ora inkpa+4
    sta (ptr),y
xc_a_next:
    dec cl
    bne xc_a_err
    dec ch
    bmi xc_done
xc_a_err:
    lda el
    clc
    adc minor
    sta el
    bcc xc_b
    inc eh
    bne xc_b
    jsr xc_minor
xc_b:
    lda (ptr),y
    and selb
    cmp inkpb+4
    bcs xc_b_next
    lda (ptr),y
    and keepb
    ora inkpb+4
    sta (ptr),y
xc_b_next:
    dec cl
    bne xc_colstep
    dec ch
    bmi xc_done
xc_colstep:
    tya
    clc
    adc cdir
    tay
    lda el
    clc
    adc minor
    sta el
    bcc xc_a
    inc eh
    bne xc_a
    jsr xc_minor
    jmp xc_a
xc_done:
    rts
xc_minor:
    lda el
    sec
    sbc nl
    sta el
    lda eh
    sbc nh
    sta eh
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    rts

; ---- X-major, antialiased: neighbour is the next row (ptr2) ----
xa_a:
    lda el
    ora eh
    bne xa_a_bin
    ldx #4
    bne xa_a_plot
xa_a_bin:
    lda el
    cmp hl
    lda eh
    sbc hh
    bcs xa_a_upper
    lda el
    cmp ql
    lda eh
    sbc qh
    ldx #0
    bcc xa_a_plot
    inx
    bne xa_a_plot
xa_a_upper:
    lda el
    cmp tl
    lda eh
    sbc th
    ldx #2
    bcc xa_a_plot
    inx
xa_a_plot:
    lda inkpa,x
    beq xa_a_sec
    sta cur
    lda (ptr),y
    and sela
    cmp cur
    bcs xa_a_sec
    lda (ptr),y
    and keepa
    ora cur
    sta (ptr),y
xa_a_sec:
    lda inksa,x
    beq xa_a_next
    sta cur
    lda (ptr2),y
    and sela
    cmp cur
    bcs xa_a_next
    lda (ptr2),y
    and keepa
    ora cur
    sta (ptr2),y
xa_a_next:
    dec cl
    bne xa_a_err
    dec ch
    bpl xa_a_err
    rts
xa_a_err:
    lda el
    clc
    adc minor
    sta el
    bcc xa_a_cmp
    inc eh
xa_a_cmp:
    cmp nl
    lda eh
    sbc nh
    bcc xa_b
    jsr xa_minor
xa_b:
    lda el
    ora eh
    bne xa_b_bin
    ldx #4
    bne xa_b_plot
xa_b_bin:
    lda el
    cmp hl
    lda eh
    sbc hh
    bcs xa_b_upper
    lda el
    cmp ql
    lda eh
    sbc qh
    ldx #0
    bcc xa_b_plot
    inx
    bne xa_b_plot
xa_b_upper:
    lda el
    cmp tl
    lda eh
    sbc th
    ldx #2
    bcc xa_b_plot
    inx
xa_b_plot:
    lda inkpb,x
    beq xa_b_sec
    sta cur
    lda (ptr),y
    and selb
    cmp cur
    bcs xa_b_sec
    lda (ptr),y
    and keepb
    ora cur
    sta (ptr),y
xa_b_sec:
    lda inksb,x
    beq xa_b_next
    sta cur
    lda (ptr2),y
    and selb
    cmp cur
    bcs xa_b_next
    lda (ptr2),y
    and keepb
    ora cur
    sta (ptr2),y
xa_b_next:
    dec cl
    bne xa_colstep
    dec ch
    bmi xa_done
xa_colstep:
    tya
    clc
    adc cdir
    tay
    lda el
    clc
    adc minor
    sta el
    bcc xa_b_cmp
    inc eh
xa_b_cmp:
    cmp nl
    lda eh
    sbc nh
    bcc xa_a_jump
    jsr xa_minor
xa_a_jump:
    jmp xa_a
xa_done:
    rts
xa_minor:
    lda el
    sec
    sbc nl
    sta el
    lda eh
    sbc nh
    sta eh
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    lda ptr2
    clc
    adc d160l
    sta ptr2
    lda ptr2+1
    adc d160h
    sta ptr2+1
    rts

; ---- Y-major, crisp: every step changes row; minor steps change slot ----
yc_a:
    lda (ptr),y
    and sela
    cmp inkpa+4
    bcs yc_a_next
    lda (ptr),y
    and keepa
    ora inkpa+4
    sta (ptr),y
yc_a_next:
    dec cl
    beq yc_done
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    lda el
    clc
    adc minor
    bcs yc_a_step
    cmp nl
    bcc yc_a_keep
yc_a_step:
    sbc nl
    sta el
    jmp yc_b
yc_a_keep:
    sta el
    jmp yc_a
yc_done:
    rts
yc_b:
    lda (ptr),y
    and selb
    cmp inkpb+4
    bcs yc_b_next
    lda (ptr),y
    and keepb
    ora inkpb+4
    sta (ptr),y
yc_b_next:
    dec cl
    beq yc_done
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    lda el
    clc
    adc minor
    bcs yc_b_step
    cmp nl
    bcc yc_b_keep
yc_b_step:
    sbc nl
    sta el
yc_colstep:
    tya
    clc
    adc cdir
    tay
    jmp yc_a
yc_b_keep:
    sta el
    jmp yc_b

; ---- Y-major, antialiased: neighbour is the next pixel in X ----
ya_a:
    lda el
    bne ya_a_bin
    ldx #4
    bne ya_a_plot
ya_a_bin:
    cmp hl
    bcs ya_a_upper
    cmp ql
    ldx #0
    bcc ya_a_plot
    inx
    bne ya_a_plot
ya_a_upper:
    cmp tl
    ldx #2
    bcc ya_a_plot
    inx
ya_a_plot:
    lda inkpa,x
    beq ya_a_sec
    sta cur
    lda (ptr),y
    and sela
    cmp cur
    bcs ya_a_sec
    lda (ptr),y
    and keepa
    ora cur
    sta (ptr),y
ya_a_sec:
    lda inksb,x
    beq ya_a_next
    sta cur
    lda (ptr),y
    and selb
    cmp cur
    bcs ya_a_next
    lda (ptr),y
    and keepb
    ora cur
    sta (ptr),y
ya_a_next:
    dec cl
    beq ya_done
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    lda el
    clc
    adc minor
    bcs ya_a_step
    cmp nl
    bcc ya_a_keep
ya_a_step:
    sbc nl
    sta el
    jmp ya_b
ya_a_keep:
    sta el
    jmp ya_a
ya_done:
    rts
ya_b:
    lda el
    bne ya_b_bin
    ldx #4
    bne ya_b_plot
ya_b_bin:
    cmp hl
    bcs ya_b_upper
    cmp ql
    ldx #0
    bcc ya_b_plot
    inx
    bne ya_b_plot
ya_b_upper:
    cmp tl
    ldx #2
    bcc ya_b_plot
    inx
ya_b_plot:
    lda inkpb,x
    beq ya_b_sec
    sta cur
    lda (ptr),y
    and selb
    cmp cur
    bcs ya_b_sec
    lda (ptr),y
    and keepb
    ora cur
    sta (ptr),y
ya_b_sec:
    lda inksa,x
    beq ya_b_next
    sta cur
ya_nbstep:
    sty tmp
    tya
    clc
    adc cdir
    tay
    lda (ptr),y
    and sela
    cmp cur
    bcs ya_nbback
    lda (ptr),y
    and keepa
    ora cur
    sta (ptr),y
ya_nbback:
    ldy tmp
ya_b_next:
    dec cl
    beq ya_done
    lda ptr
    clc
    adc d160l
    sta ptr
    lda ptr+1
    adc d160h
    sta ptr+1
    lda el
    clc
    adc minor
    bcs ya_b_step
    cmp nl
    bcc ya_b_keep
ya_b_step:
    sbc nl
    sta el
ya_colstep:
    tya
    clc
    adc cdir
    tay
    jmp ya_a
ya_b_keep:
    sta el
    jmp ya_b
cp_end:
