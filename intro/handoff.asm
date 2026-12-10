; Runs below $0801 while the v1.0 destination overwrites the intro.
cp_src = $f0
cp_dst = $f2
cp_len = $f4
.org $0200
handoff:
    sei
    lda #$34
    sta $01
    lda #<PAYLOAD_LAST
    sta cp_src
    lda #>PAYLOAD_LAST
    sta cp_src+1
    lda #<$fff9
    sta cp_dst
    lda #>$fff9
    sta cp_dst+1
    lda #<PACKED_LENGTH
    sta cp_len
    lda #>PACKED_LENGTH
    sta cp_len+1
copy_back:
    ldy #0
    lda (cp_src),y
    sta (cp_dst),y
    lda cp_src
    bne src_low
    dec cp_src+1
src_low:
    dec cp_src
    lda cp_dst
    bne dst_low
    dec cp_dst+1
dst_low:
    dec cp_dst
    lda cp_len
    bne len_low
    dec cp_len+1
len_low:
    dec cp_len
    lda cp_len
    ora cp_len+1
    bne copy_back
    ldy #<PACKED_START
    ldx #>PACKED_START
    jsr Decrunch
handoff_complete:
    lda #$35
    sta $01
    jmp $0810
.include "build/bb-cpu.asm"
