"""Integrate the approved intro with the unchanged enhanced v1.0 PRG."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'
sys.path.insert(0,str(ROOT/'tools'))
sys.path.insert(0,str(ROOT/'intro'))
from assemble import assemble
from formats import disk_image,cartridge_image
from byteboozer import crunch
from bb_depacker import source as depacker


def table(name,values):
    values=list(values)
    return name+':\n'+'\n'.join('.byte '+','.join(map(str,values[i:i+24])) for i in range(0,len(values),24))+'\n'


def build():
    BUILD.mkdir(exist_ok=True)
    assets=ROOT/'assets/loader'
    music=ROOT/'assets/music'
    # Build the unchanged v1.0 visualizer; it must match the v1.0 release hash.
    subprocess.run([sys.executable,str(ROOT/'tools/build.py')],check=True,stdout=subprocess.DEVNULL)
    original=(BUILD/'swinth-kawari.prg').read_bytes()
    expected=json.loads((ROOT/'manifest.json').read_text())['outputs']['swinth-kawari.prg']['sha256']
    assert hashlib.sha256(original).hexdigest()==expected,'v1.0 rebuild differs from the v1.0 release'
    # ByteBoozer raw streams (tools/byteboozer.py, byte-identical to HCL's C packer).
    scene=(assets/'screen.bin').read_bytes()+bytes(768)+(assets/'overlays.bin').read_bytes()
    (BUILD/'scene.prg').write_bytes(bytes(2)+scene)
    for filename in ['scene.prg','swinth-kawari.prg']:
        data=crunch((BUILD/filename).read_bytes())
        (BUILD/(filename+'.bb')).write_bytes(data)
        (BUILD/(filename+'.bb-stream')).write_bytes(data[2:])
    payload=(BUILD/'swinth-kawari.prg.bb').read_bytes()
    (BUILD/'bb-cpu.asm').write_text(depacker())
    (BUILD/'bb-vram.asm').write_text(depacker(True))
    (BUILD/'zero112.bin').write_bytes(bytes(112))
    christmas=(ROOT/'intro/christmas-film-reference.asm').read_text()
    (BUILD/'blit.asm').write_text(christmas[christmas.index('blit:\n'):christmas.index('; --- loading')])
    comp=christmas[christmas.index('comp_init:\n'):christmas.index('; --- Kawari blitter')]
    (BUILD/'comp-init.asm').write_text(comp)
    m=json.loads((assets/'manifest.json').read_text())
    data=table('actor_w',[m['groups'][a['group']]['w'] for a in m['actors']])
    data+=table('actor_h',[m['groups'][a['group']]['h'] for a in m['actors']])
    data+=table('actor_lo',[f'<actors{i}' for i in range(48)])
    data+=table('actor_hi',[f'>actors{i}' for i in range(48)])
    for phase in range(48):
        row=[]
        for a in m['actors']:
            g=m['groups'][a['group']];f=g['frames'][phase%len(g['frames'])]
            addr=0x8000+f['offset'];x,y=a['points'][phase*5]
            row.extend([addr&255,addr>>8,x&255,x>>8,y])
        data+=table(f'actors{phase}',row)
    rgb=(assets/'palette-cycle-rgb.bin').read_bytes()
    yuv=(assets/'palette-cycle-yuv.bin').read_bytes()
    data+=table('palette_lo',[f'<palette{i}' for i in range(24)])
    data+=table('palette_hi',[f'>palette{i}' for i in range(24)])
    for phase in range(24):
        row=[]
        for i in range(16):
            row+=list(rgb[(phase*16+i)*4:(phase*16+i)*4+3])
            row+=list(yuv[(phase*16+i)*3:(phase*16+i)*3+3])
        data+=table(f'palette{phase}',row)
    ntsc=json.loads((music/'symbols-ntsc.json').read_text())
    ntscbin=(music/'luminous-ascent-smooth-ntsc.bin').read_bytes()
    for n in ['freq_lo','freq_hi']:
        offset=ntsc[n]-0x1000;data+=table('ntsc_'+n,ntscbin[offset:offset+128])
    data+=table('lum_g',[round(255*(y/63)**.45) for y in range(64)])
    (BUILD/'intro-data.asm').write_text(data)
    handoff_symbols={}
    payload_last=0
    for iteration in range(3):
        constants=f'PAYLOAD_LAST = {payload_last}\nPACKED_LENGTH = {len(payload)-2}\nPACKED_START = {int.from_bytes(payload[:2],"little")}\n'
        (BUILD/'handoff-build.asm').write_text(constants+'.include "intro/handoff.asm"\n')
        start,stub,handoff_symbols=assemble(BUILD/'handoff-build.asm',ROOT)
        assert start==0x200 and len(stub)<=512
        (BUILD/'handoff.bin').write_bytes(stub.ljust(512,b'\0'))
        start,program,symbols=assemble(ROOT/'intro/main.asm',ROOT)
        payload_last=symbols['payload_packed']+len(payload)-3
    assert start==0x801 and symbols['intro_end']<0xcf00,'Intro image overlaps luma scratch or IO'
    prg=struct.pack('<H',start)+program
    (BUILD/'light-fantastic-intro.prg').write_bytes(prg)
    d64=disk_image(prg).replace(b'CHRISTMAS'.ljust(16,b'\xa0'),b'LIGHT FANTASTIC'.ljust(16,b'\xa0')).replace(b'KAWARI CHRISTMAS'.ljust(16,b'\xa0'),b'LIGHT FANTASTIC'.ljust(16,b'\xa0'))
    (BUILD/'light-fantastic-intro.d64').write_bytes(d64)
    boot=(ROOT/'src/boot.asm').read_text()
    cart_ram=b'\0'+program
    cart_ram=cart_ram.ljust((len(cart_ram)+255)//256*256,b'\0')
    (BUILD/'intro-boot.asm').write_text(f'PAGES = {len(cart_ram)//256}\n'+boot)
    _,rom,_=assemble(BUILD/'intro-boot.asm',ROOT)
    crt=cartridge_image(rom,cart_ram).replace(b'KAWARI CHRISTMAS PROTOTYPE'.ljust(32,b'\0'),b'LIGHT FANTASTIC KAWARI INTRO'.ljust(32,b'\0'))
    (BUILD/'light-fantastic-intro.crt').write_bytes(crt)
    (BUILD/'intro-symbols.json').write_text(json.dumps(symbols,indent=2)+'\n')
    (BUILD/'handoff-symbols.json').write_text(json.dumps(handoff_symbols,indent=2)+'\n')
    report=dict(base_version='1.0',payload_sha256=expected,program_unmodified=True,
                intro_load=start,intro_end=symbols['intro_end'],intro_bytes=len(prg),scene_raw_bytes=len(scene),
                scene_packed_bytes=(BUILD/'scene.prg.bb').stat().st_size,payload_packed_bytes=len(payload),
                handoff_stub_bytes=len(stub),payload_packed_address=int.from_bytes(payload[:2],'little'),
                files={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in BUILD.glob('light-fantastic-intro.*')})
    (BUILD/'intro-build.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':build()
