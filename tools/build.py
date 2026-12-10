"""Build the native Kawari port from the supplied Swinth binary.

Original SID code/data is extracted, not transcribed or resynthesized.
Python/py65/Pillow are build-time dependencies only.
"""
from pathlib import Path
import colorsys
import hashlib
import json
import math
import struct
from PIL import Image, ImageDraw, ImageFont
from assemble import assemble
from formats import disk_image, cartridge_image
from effects import scenes, NAMES
from border_font import font, templates

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
EFFECTS = NAMES


def table(name, values):
    return name + ':\n' + '\n'.join('.byte ' + ','.join(map(str, values[i:i+32]))
                                  for i in range(0, len(values), 32)) + '\n'


def palette(phase):
    colours = [(0, 0, 0)]
    for i in range(1, 14):
        # A slow hue drift; dark violet tails graduate towards a pale head.
        h = (phase/64 + .72 - .34*(i/13)) % 1
        s = .94 - .45*(i/13)**4
        v = .20 + .80*(i/13)**1.25
        colours.append(tuple(round(c*63) for c in colorsys.hsv_to_rgb(h, s, v)))
    colours += [(18, 26, 36), (48, 55, 60)]  # stable UI inks
    return colours


def composite(rgb):
    r, g, b = (c/63 for c in rgb)
    y = .299*r + .587*g + .114*b
    u, v = .492*(b-y), .877*(r-y)
    amp = min(15, round(50*math.hypot(u, v)))
    phase = round(math.atan2(v, u)*256/math.tau) % 256 if amp else 0
    return round(63*y), phase, amp


def compress(raw):
    # (count, value) runs. Count zero terminates; VRAM address is sequential.
    out = bytearray()
    i = 0
    while i < len(raw):
        n = 1
        while i+n < len(raw) and raw[i+n] == raw[i] and n < 255:
            n += 1
        out += bytes((n, raw[i]))
        i += n
    return out + b'\0'


def background():
    return bytes(32000)


def main():
    BUILD.mkdir(exist_ok=True)
    source = ROOT / 'LIGHT FANTASTIC.PRG'
    if not source.is_file():
        raise SystemExit('Missing "LIGHT FANTASTIC.PRG": the original 1985 Swinth program is not part of\n'
                         'this repository. Put your copy (18,617 bytes, see README "Original program")\n'
                         'in the repository root and build again.')
    original = source.read_bytes()
    expected = '76d622e6070fa0d01c32e125d183f3411d9e165621aeff3a3aaed11853e496fb'
    assert hashlib.sha256(original).hexdigest() == expected, \
        f'"LIGHT FANTASTIC.PRG" is not the expected original (SHA-256 {expected})'
    raw = original[2:]
    music = bytearray(raw[0x1378-0x801:])
    # The old IRQ-install/ROM-vector block is replaced by the original return
    # trampoline. Everything else in the player and ALL score bytes survives.
    music[0xaf:0xb2] = bytes.fromhex('4c ee 02')
    (BUILD / 'music.bin').write_bytes(music)
    stub = bytearray(raw[0x1358-0x801:0x1378-0x801])
    # IRQ exit becomes a subroutine return, keeping bank save/restore intact.
    # $02f1: omit CLI; $02f3: PLA; STA $01; RTS (omit KERNAL IRQ chain).
    stub[0x17:0x20] = bytes.fromhex('ea 60 68 85 01 60 ea ea ea')
    (BUILD / 'music-stub.bin').write_bytes(stub)
    origin, cp, cp_symbols = assemble(ROOT / 'src/coproc.asm', ROOT)
    # The program may continue into frame B's four masked top rows
    # ($8000-$827f), which are never cleared or drawn after startup.
    assert origin == 0x7d00 and origin+len(cp) <= 0x8280, 'Coprocessor overlaps frame B picture'
    (BUILD / 'coproc.bin').write_bytes(cp)
    data = f'CP_LENGTH = {len(cp)}\n' + table('row_lo', [(y*160)&255 for y in range(200)])
    data += table('row_hi', [(y*160)>>8 for y in range(200)])
    geometry = scenes()
    for e, scene in enumerate(geometry):
        data += table(f'fx_frames_{e}', [v for frame in scene['frames'] for point in frame for v in point])
        data += table(f'fx_edges_{e}', [v for edge in scene['edges'] for v in edge])
    for kind in ('frames','edges'):
        data+=f'fx_{kind}_lo:\n.byte '+','.join(f'<fx_{kind}_{e}' for e in range(6))+'\n'
        data+=f'fx_{kind}_hi:\n.byte '+','.join(f'>fx_{kind}_{e}' for e in range(6))+'\n'
    data+=table('fx_nodes',[len(s['frames'][0]) for s in geometry])
    data+=table('fx_stride',[len(s['frames'][0])*2 for s in geometry])
    data+=table('fx_count',[len(s['edges']) for s in geometry])
    data+=table('fx_reflections',[s['reflections'] for s in geometry])
    data+=table('fx_theme',[0,8,24,40,16,48])
    data+=table('x_lo',[round(x*319/255)&255 for x in range(256)])
    data+=table('x_hi',[round(x*319/255)>>8 for x in range(256)])
    top,labels,footers=templates(NAMES)
    data+=table('ui_top_template',list(top.encode('ascii')))
    data+=table('ui_effect_templates',list(''.join(labels).encode('ascii')))
    data+=table('ui_footer_templates',list(''.join(footers).encode('ascii')))
    data+=table('ui_font',font())
    data+='ui_font_lo:\n.byte '+','.join(f'<(ui_font+{i*8})' for i in range(64))+'\n'
    data+='ui_font_hi:\n.byte '+','.join(f'>(ui_font+{i*8})' for i in range(64))+'\n'
    cell_offsets=[(i%24//3)*64+(i%3)+(9 if i<24 else (33 if i<48 else 512)) for i in range(72)]
    data+=table('ui_cell_lo',[v&255 for v in cell_offsets])
    data+=table('ui_cell_hi',[v>>8 for v in cell_offsets])
    data+=table('ui_row_offsets',[i*3 for i in range(7)])
    data+=table('ui_x_positions',[88,112,136,160,184,208,232,0])
    data+=table('ui_times',[45,53,80,236,248,252,16])
    data+=table('ui_expected',[16,45,53,80,236,248,252])
    palettes = bytearray()
    for phase in range(64):
        for rgb in palette(phase):
            palettes += bytes((*rgb, *composite(rgb)))
    (BUILD / 'palettes.bin').write_bytes(palettes)
    bg = background()
    (BUILD / 'background.rle').write_bytes(compress(bg))
    data += table('pal_lo', [(i*96)&255 for i in range(64)])
    data += table('pal_hi', [(i*96)>>8 for i in range(64)])
    data += table('gamma', [round(255*(i/63)**.45) for i in range(64)])
    data += 'palettes:\n.incbin "build/palettes.bin"\n'
    data += 'bg_image:\n.incbin "build/background.rle"\n'
    data += 'stub_image:\n.incbin "build/music-stub.bin"\n'
    (BUILD / 'data.asm').write_text(data)
    origin, code, symbols = assemble(ROOT / 'src/main.asm', ROOT)
    assert symbols['data_end'] < 0x9000, f'Data overlaps SID at {symbols["data_end"]:04x}'
    prg = origin.to_bytes(2, 'little') + code
    (BUILD / 'swinth-kawari.prg').write_bytes(prg)
    d64 = bytearray(disk_image(prg))
    # Replace the inherited Christmas label and directory entry.
    bam = sum(([21]*17))*256
    directory = bam+256
    d64[directory+5:directory+21] = b'SWINTH-KAWARI'.ljust(16, b'\xa0')
    d64[bam+0x90:bam+0xa0] = b'SWINTH KAWARI'.ljust(16, b'\xa0')
    (BUILD / 'swinth-kawari.d64').write_bytes(d64)
    # Pad the RAM image backwards to $0800 for the cartridge's page copier.
    cart_ram = b'\0' + code
    cart_ram = cart_ram.ljust((len(cart_ram)+255)//256*256, b'\0')
    boot_source = 'PAGES = ' + str(len(cart_ram)//256) + '\n' + (ROOT / 'src/boot.asm').read_text()
    (BUILD / 'boot-generated.asm').write_text(boot_source)
    _, boot, _ = assemble(BUILD / 'boot-generated.asm', ROOT)
    crt = bytearray(cartridge_image(boot, cart_ram))
    crt[32:64] = b'SWINTH KAWARI'.ljust(32, b'\0')
    (BUILD / 'swinth-kawari.crt').write_bytes(crt)
    symbols.update({'cp_'+k: v for k, v in cp_symbols.items() if not k.startswith('cp_')})
    (BUILD / 'symbols.json').write_text(json.dumps(symbols, indent=2))
    (BUILD / 'symbols.vs').write_text('\n'.join(f'al C:{v:04x} .{k}' for k, v in symbols.items()
                                            if isinstance(v, int) and 0x0800 <= v < 0x9000)+'\n')
    manifest = {'version':'1.0', 'target': 'Kawari 1.20 with 6502 coprocessor', 'effects': EFFECTS,
                'antialiasing_default':True, 'drawing_region':{'x':0,'y':4,'width':320,'height':196},
                'ui':'Unexpanded monochrome hires sprites in upper/lower borders',
                'original_sha256': hashlib.sha256(original).hexdigest(),
                'music_original_range': ['$1378', f'${0x801+len(raw)-1:04x}'],
                'music_runtime_range': ['$9000', f'${0x9000+len(music)-1:04x}'],
                'music_patches': {'$90af': 'JMP $02ee: omit old IRQ installation'},
                'music_selections': [0x91, 2, 3, 4, 5, 6, 7, 8, 9],
                'cp_size': len(cp), 'data_end': symbols['data_end'],
                'outputs': {f.name: {'bytes': f.stat().st_size, 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()}
                            for f in (BUILD/'swinth-kawari.prg', BUILD/'swinth-kawari.d64', BUILD/'swinth-kawari.crt')}}
    (BUILD / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
