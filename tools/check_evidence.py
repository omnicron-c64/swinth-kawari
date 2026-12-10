"""Check real emulator pixels/palettes against independent references."""
from pathlib import Path
import hashlib
import json
import re
from PIL import Image
from build import BUILD, palette, composite
from validate import ref_line
from effects import lines_for
from border_font import font


def check_border_text(folder, raw, symbols, standard, prefix='', aa=True):
    sprite_ram=(folder/f'{prefix}ui.bin').read_bytes()
    base=raw[symbols['ui_active_base']-0x800]
    offset=(base-0x80)*64
    image=Image.open(folder/f'{prefix}screen.png').convert('RGB')
    top=35 if standard=='pal' else 23
    glyphs={}
    for i in range(64): glyphs.setdefault(tuple(font()[i*8:i*8+7]),chr(i+32))
    def decode(row_offset,bank_offset):
        result=''
        for char in range(24):
            pos=offset+bank_offset+(char//3)*64+row_offset*3+char%3
            rows=tuple(sprite_ram[pos+3*r] for r in range(7))
            assert rows in glyphs, 'Sprite text does not use the hires font'
            result+=glyphs[rows]
        return result
    title=decode(3,0)
    status=decode(11,0)
    footer=decode(0,512)
    assert title == ' '*24 and ('AA+' if aa else 'AA-') in status, (title,status)
    # Inspect the whole border, including outside the sprite text rectangle.
    outside=image.copy()
    for box in ((32,top,672,top+200),(160,top-12,544,top-5),
                (160,top+200,544,top+207)):
        outside.paste((0,0,0),box)
    assert outside.getbbox() is None, (standard,'Unexpected border pixels')
    for bank,y_start,rows in ((0,top-23,21),(512,top+200,7)):
        for sprite in range(8):
            for row in range(rows):
                packed=sprite_ram[offset+bank+sprite*64+row*3:offset+bank+sprite*64+row*3+3]
                for bit in range(24):
                    expected=bool(packed[bit//8]&(128>>(bit%8)))
                    x=160+48*sprite+bit*2
                    for sub in (0,1):
                        actual=image.getpixel((x+sub,y_start+row))!=(0,0,0)
                        assert actual==expected, (standard,'border sprite mismatch',sprite,row,bit,sub)
    return {'title':title.rstrip(),'status':status.rstrip(),'footer':footer.rstrip(),
            'hires_unexpanded_pixels':'PASS'}


def main():
    symbols = json.loads((BUILD/'symbols.json').read_text())
    manifest = json.loads((BUILD/'manifest.json').read_text())
    report = {}
    for standard in ('pal', 'ntsc'):
        for media in ('prg', 'd64', 'crt'):
            folder = BUILD/f'vice-{standard}-{media}'
            result = json.loads((folder/'results.json').read_text())
            assert result['accepted'], result
            log = (folder/'vice.log').read_text()
            assert 'cycle limit reached' not in log and 'Wrong syntax' not in log
            # Every presentation is outside the picture: lines 253-311 or 0-11.
            lines = [int(v) for v in re.findall(r'\(Stop on  exec [0-9a-f]+\)\s+(\d+)/', log)]
            if (folder/'vram-0.bin').is_file():
                # The seventeen audit helpers jump back to the same breakpoint;
                # those returns do not present a new frame.
                initial_frames = result['initial']['frames']+1
                lines = lines[:initial_frames] + lines[initial_frames+17:]
            assert lines and all(0 <= v < 50 or v >= 251 for v in lines), (standard, media, lines)
            report[f'{standard}-{media}'] = {'accepted': True, 'presentations': len(lines),
                                              'latest_flip_raster_line': max(lines)}
            run_ram = (folder/'ram.bin').read_bytes()
            current_prg = (BUILD/'swinth-kawari.prg').read_bytes()
            a, z = symbols['entry'], symbols['back']
            assert run_ram[a-0x800:z-0x800] == current_prg[2+a-0x801:2+z-0x801], 'Stale host executable'
            report[f'{standard}-{media}']['border_text']=check_border_text(folder,run_ram,symbols,standard)
            for effect in range(6):
                effect_ram=(folder/f'effect-{effect+1}.bin').read_bytes()
                def effect_byte(name): return effect_ram[symbols[name]-0x800]
                n=effect_byte('packet_idx')
                pos=symbols['packet']-0x800
                saved=effect_ram[pos:pos+n]
                expected_packet=[]
                for x,y,xx,yy,ink in lines_for(effect,effect_byte('phase'),effect_byte('tail_length')):
                    expected_packet.extend((x&255,x>>8,y,xx&255,xx>>8,yy,ink))
                assert saved==bytes(expected_packet), (standard,media,effect,'host geometry mismatch')
            if media != 'prg':
                continue
            for prefix,enabled in [('aa-off-',False),('aa-on-',True)]:
                toggle_raw=(folder/f'{prefix}ram.bin').read_bytes()
                assert bool(toggle_raw[symbols['symmetry']-0x800]&4)==enabled
                check_border_text(folder,toggle_raw,symbols,standard,prefix,enabled)
            raw = (folder/'ram.bin').read_bytes()
            def byte(name): return raw[symbols[name]-0x800]
            vram = b''.join((folder/f'vram-{i}.bin').read_bytes() for i in range(16))
            assert len(vram) == 65536
            cp = (BUILD/'coproc.bin').read_bytes()
            assert vram[0x7d00:0x7d00+len(cp)] == cp, 'Installed CP code differs'
            assert vram[0xfd00:0xfdc8] == bytes((y*160)&255 for y in range(200))
            assert vram[0xfdc8:0xfe90] == bytes((y*160)>>8 for y in range(200))
            packet = raw[symbols['packet']-0x800:symbols['packet']-0x800+byte('packet_idx')]
            assert vram[0xfea0:0xfea0+len(packet)] == packet
            assert vram[0xfff0:0xfff4] == bytes([0, byte('back'), byte('packet_idx'), byte('symmetry')])
            actual = []
            base = byte('back') << 8
            for packed in vram[base:base+32000]:
                actual.extend((packed >> 4, packed & 15))
            expected = [0]*64000
            for i in range(0, len(packet), 7):
                x,xh,y,xx,xxh,yy,ink=packet[i:i+7]
                ref_line(expected, (x+256*xh,y,xx+256*xxh,yy,ink), byte('symmetry'))
            assert actual[4*320:200*320] == expected[4*320:200*320], f'{standard}: actual pixels differ'
            overlay = (folder/'overlay.bin').read_bytes()
            colours = palette(byte('last_palette'))
            for i, rgb in enumerate(colours):
                assert list(overlay[0x40+4*i:0x43+4*i]) == list(rgb), (standard, i, 'RGB')
                y, ph, amp = composite(rgb)
                gamma = round(255*(y/63)**.45)
                luma = byte('black') + ((gamma*byte('white_range')+127)>>8)
                assert (overlay[0xa0+i], overlay[0xb0+i], overlay[0xc0+i]) == (luma, ph, amp), (standard, i, 'YUV')
            report[f'{standard}-{media}'].update(native_pixels='PASS: all 62,720 picture pixels',
                                               rgb_and_yuv='PASS: all 16 colours',
                                               cp_program_and_mailbox='PASS')
    report['output_hashes'] = manifest['outputs']
    for name, item in manifest['outputs'].items():
        assert hashlib.sha256((BUILD/name).read_bytes()).hexdigest() == item['sha256']
    for standard in ('pal','ntsc'):
        folder = BUILD/f'scanout-{standard}'
        raw = (folder/'ram.bin').read_bytes()
        live = (folder/'vram-0.bin').read_bytes()
        assert raw[0xd038] == 0 and raw[symbols['back']] == 0x80
        assert raw[0xd015] == 0x7f and raw[0xd01d] == 0x7f
        assert raw[0xe800:0xe80c] == b'\xff'*12 and raw[0xe80c:0xe840] == bytes(52)
        assert any(live[:640]), 'Test did not expose live CP scratch pixels'
        image = Image.open(folder/'screen.png').convert('RGB')
        top = 35 if standard=='pal' else 23
        assert image.crop((32,top,672,top+4)).getbbox() is None, 'Scratch pixels visible during scanout'
        report[f'{standard}-workspace-mask'] = {'accepted': True,
            'nonzero_hidden_scratch_bytes': sum(v != 0 for v in live[:640]),
            'masked_display_pixels': 2560}
    (BUILD/'evidence-validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
