"""Execute the integrated intro and ByteBoozer handoff in a Kawari model."""
from pathlib import Path
import importlib.util
import json
import math
import struct
import sys

import numpy as np
from PIL import Image
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'
spec=importlib.util.spec_from_file_location('kawari_memory',ROOT/'intro/kawari_model.py')
model=importlib.util.module_from_spec(spec);spec.loader.exec_module(model)
S=json.loads((BUILD/'intro-symbols.json').read_text())
H=json.loads((BUILD/'handoff-symbols.json').read_text())


class Memory(model.Memory):
    def __init__(self,standard,banks=None,kawari=True):
        super().__init__(banks,kawari)
        self.lines,self.cpl=(312,63) if standard=='pal' else (263,65)
        self.overlay[0x84]=20;self.overlay[0x88]=1;self.overlay[0x80]=25
        self.ram[0]=0x2f;self.ram[1]=0x37;self.ram[0xd41b]=2
        self.overlay[0x40:0x80]=bytes(i%64 for i in range(64))
        self.overlay[0xa0:0xd0]=bytes((i*3)%64 for i in range(48))
        self.initial=bytes(self.overlay[0x40:0x80]+self.overlay[0xa0:0xd0])
        self.cpu=None;self.space=False

    def __getitem__(self,a):
        if isinstance(a,slice):return super().__getitem__(a)
        # Correct RAM under IO handling during the banked-out depack.
        if (self.ram[1]&3==0 or self.ram[1]&4==0) and 0xd000<=a<0xe000:return self.ram[a]
        if a==0xd011:
            line=((self.cpu.processorCycles+self.blit_extra)//self.cpl)%self.lines
            return (self.ram[a]&127)|(128 if line>=256 else 0)
        if a==0xd012:return ((self.cpu.processorCycles+self.blit_extra)//self.cpl)%self.lines&255
        if a==0xdc01:return 0xef if self.space else 0xff
        return super().__getitem__(a)

    def __setitem__(self,a,v):
        if isinstance(a,int) and (self.ram[1]&3==0 or self.ram[1]&4==0) and 0xd000<=a<0xe000:
            self.ram[a]=v&255;return
        super().__setitem__(a,v)


def execute(cpu,stop,budget=3000000):
    for _ in range(budget):
        if stop():return
        cpu.step()
    raise AssertionError(f'timed out at ${cpu.pc:04x}')


def unpack(data,w,h):
    a=np.frombuffer(data,dtype=np.uint8).reshape(h,(w+1)//2)
    out=np.empty((h,a.shape[1]*2),dtype=np.uint8)
    out[:,::2]=a>>4;out[:,1::2]=a&15
    return out[:,:w]


def expected(phase):
    m=json.loads((ROOT/'assets/loader/manifest.json').read_text())
    a=unpack((ROOT/'assets/loader/screen.bin').read_bytes(),320,200).copy()
    atlas=(ROOT/'assets/loader/overlays.bin').read_bytes()
    for actor in m['actors']:
        group=m['groups'][actor['group']];f=group['frames'][phase%len(group['frames'])]
        tile=unpack(atlas[f['offset']:f['offset']+f['bytes']],group['w'],group['h'])
        x,y=actor['points'][phase*5];dst=a[y:y+group['h'],x:x+group['w']]
        dst[tile!=0]=tile[tile!=0]
    return a


def capture(mem,path):
    a=unpack(bytes(mem.vram[:32000]),320,200)
    pal=np.array([[mem.overlay[0x40+i*4+j] for j in range(3)] for i in range(16)])
    pal=(pal<<2)|(pal>>4)
    Image.fromarray(pal[a].astype('uint8')).resize((960,600),Image.Resampling.NEAREST).save(path)


def run(standard,crt=False):
    data=(BUILD/'light-fantastic-intro.prg').read_bytes()
    banks=None
    if crt:
        raw=(BUILD/'light-fantastic-intro.crt').read_bytes();banks=[];p=64
        while p<len(raw):
            size=struct.unpack_from('>I',raw,p+4)[0];banks.append(raw[p+16:p+size]);p+=size
    mem=Memory(standard,banks)
    cpu=MPU(memory=mem);mem.cpu=cpu;mem.clock=lambda:cpu.processorCycles
    if crt:
        mem.ram[0xfda3]=0x60
        cpu.pc=int.from_bytes(banks[0][:2],'little')
        execute(cpu,lambda:cpu.pc==0x810)
        assert bytes(mem.ram[0x801:0x801+len(data)-2])==data[2:]
    else:
        mem.ram[0x801:0x801+len(data)-2]=data[2:];cpu.pc=0x810
    execute(cpu,lambda:cpu.pc==S['wait_line'])
    assert mem.ram[S['video_rate']]==(50 if standard=='pal' else 60)
    assert np.array_equal(unpack(bytes(mem.vram[:32000]),320,200),expected(0)),'initial screen mismatch'
    assert bytes(mem.vram[0x8000:0x9b30])==(ROOT/'assets/loader/overlays.bin').read_bytes()
    frames=480 if not crt else 60
    samples=[];maxcycles=0;beam_hits=[]
    for tick in range(frames):
        # Enter the real update path at the same line as the polling scheduler.
        cpu.processorCycles=(tick*mem.lines+251)*mem.cpl+24
        mem.blit_extra=0;mem.blit_log=[]
        cpu.pc=S['logical_tick']
        before=cpu.processorCycles
        execute(cpu,lambda:cpu.pc==S['frame_complete'],budget=30000)
        cost=cpu.processorCycles-before+mem.blit_extra;maxcycles=max(maxcycles,cost)
        assert cost<mem.lines*mem.cpl
        phase=mem.ram[S['anim_phase']]
        if tick%5==4:
            assert np.array_equal(unpack(bytes(mem.vram[:32000]),320,200),expected(phase)),(standard,tick,phase)
        for start,end,y,h in mem.blit_log:
            for row in range(y,y+h):
                # Physical picture begins at raster 51 in this focused model.
                target=(tick+1)*mem.lines*mem.cpl+(51+row)*mem.cpl
                if start<=target+mem.cpl-1 and end>=target:beam_hits.append([tick,y,h,start,end,target])
        if tick in [0,119,239,359]:
            path=BUILD/f'intro-{standard}-{tick:03}.png';capture(mem,path);samples.append(path.name)
    # Check actual PAL/NTSC field scheduling without bypassing the accumulator.
    mem.ram[S['tick_acc']]=0
    count=0
    cpu.pc=S['wait_line']
    targetfields=12;field=0
    for _ in range(300000):
        if cpu.pc==S['logical_tick']:count+=1
        if cpu.pc==S['no_space']:field+=1
        if field==targetfields and cpu.pc in (S['frame_complete'],S['store_acc']):break
        cpu.step()
    assert field==12 and count==(12 if standard=='pal' else 10),(standard,field,count)
    # Press/release SPACE through the actual main-loop branch, then execute
    # the low-memory copy and ByteBoozer decoder until v1.0 entry.
    mem.space=True;cpu.pc=S['wait_line']
    execute(cpu,lambda:cpu.pc==S['wait_release'])
    mem.space=False
    execute(cpu,lambda:cpu.pc==0x200)
    assert bytes(mem.overlay[0x40:0x80]+mem.overlay[0xa0:0xd0])==mem.initial,'palette not restored'
    execute(cpu,lambda:cpu.pc==H['handoff_complete'],budget=3500000)
    original=(BUILD/'swinth-kawari.prg').read_bytes()
    assert bytes(mem.ram[0x801:0x801+len(original)-2])==original[2:],'ByteBoozer handoff corrupted v1.0'
    execute(cpu,lambda:cpu.pc==0x810)
    return dict(standard=standard,media='crt' if crt else 'prg',logical_ticks=frames,
                worst_update_cycles=maxcycles,beam_hits=len(beam_hits),beam_hit_examples=beam_hits[:2],
                pal_ntsc_scheduler='passed',palette_restore='passed',v1_payload_exact='passed',captures=samples)


def disk_check():
    data=(BUILD/'light-fantastic-intro.d64').read_bytes()
    sectors=[0]+[21]*17+[19]*7+[18]*6+[17]*5
    def offset(t,s):return (sum(sectors[1:t])+s)*256
    directory=offset(18,1)
    t,s=data[directory+3:directory+5]
    result=bytearray();seen=set()
    while t:
        assert (t,s) not in seen;seen.add((t,s))
        p=offset(t,s);nt,ns=data[p:p+2]
        result+=data[p+2:p+256] if nt else data[p+2:p+1+ns]
        t,s=nt,ns
    assert result==(BUILD/'light-fantastic-intro.prg').read_bytes()
    return dict(first_file='LIGHT FANTASTIC',blocks=len(seen),prg_exact=True)


if __name__=='__main__':
    results=[]
    for standard,crt in [('pal',False),('ntsc',False),('pal',True),('ntsc',True)]:
        result=run(standard,crt);results.append(result);print(json.dumps(result),flush=True)
    report=dict(results=results,d64=disk_check(),scope='py65 + focused Kawari model; not a full emulator or hardware run')
    (BUILD/'intro-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    assert all(r['beam_hits']==0 for r in results),'modeled scanout deadline failed'
