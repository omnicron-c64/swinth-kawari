; Bank 0: standard Magic Desk 64KB cartridge. Copy from banks 1..7 to RAM.
.org $8000
.word cold
.word cold
.byte $c3,$c2,$cd,$38,$30
cold:
    sei
    cld
    ldx #$ff
    txs
    lda #$37
    sta $01
    lda #$2f
    sta $00
    jsr $fda3
    lda #$37
    sta $01
    ldx #copier_end-copier
copy_loader:
    lda copier-1,x
    sta $033f,x
    dex
    bne copy_loader
    lda #0
    sta $fb
    sta $fd
    lda #$80
    sta $fc
    lda #8
    sta $fe
    lda #1
    sta $02
    jmp $0340
copier:
    lda $02
    sta $de00
    ldx #PAGES
copier_loop:
    ldy #0
copy_byte:
    lda ($fb),y
    sta ($fd),y
    iny
    bne copy_byte
    inc $fe
    inc $fc
    lda $fc
    cmp #$a0
    bne same_bank
    lda #$80
    sta $fc
    inc $02
    lda $02
    sta $de00
same_bank:
    dex
    bne copier_loop
    lda #$80
    sta $de00
    jmp $0810
copier_end:
