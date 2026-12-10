"""Inspect every actual VICE field for border leaks and clipped UI glyphs."""
import argparse
import json
from pathlib import Path
import shutil
import numpy as np
from PIL import Image
from border_font import font, templates
from effects import NAMES


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--standard',choices=['pal','ntsc'],required=True)
    args=p.parse_args()
    b=Path(__file__).resolve().parents[1]/'build'
    version=json.loads((b/'manifest.json').read_text())['version']
    out=b/f'recording-v{version}-{args.standard}-full'
    frames=sorted((out/'frames').glob('frame-*.png'))
    assert frames
    glyphs={}
    f=font()
    for i in range(64): glyphs.setdefault(bytes(f[i*8:i*8+7]),chr(i+32))
    top=35 if args.standard=='pal' else 23
    h=272 if args.standard=='pal' else 247
    fps=985248/19656 if args.standard=='pal' else 1022730/17095
    border=np.ones((h,704),dtype=bool)
    border[top:top+200,32:672]=False
    allowed=np.zeros_like(border)
    for y in (top-20,top-12,top+200): allowed[y:y+7,160:544]=True
    leakage=[]
    glyph_errors=[]
    transitions=[]
    prev=None
    counts={name:0 for name in NAMES}
    title_template,status_templates,footer_templates=templates(NAMES)
    def decode(mono,y):
        if not np.array_equal(mono[y:y+7,160:544:2],mono[y:y+7,161:544:2]):
            return '?'*24
        cells=mono[y:y+7,160:544:2].reshape(7,24,8).transpose(1,0,2)
        packed=np.packbits(cells,axis=2).reshape(24,7)
        return ''.join(glyphs.get(row.tobytes(),'?') for row in packed)
    for number,file in enumerate(frames):
        arr=np.asarray(Image.open(file).convert('RGB'))
        assert arr.shape==(h,704,3)
        mono=np.any(arr!=0,axis=2)
        spill=mono & border & ~allowed
        if spill.any():
            ys,xs=np.where(spill)
            leakage.append({'frame':number,'seconds':number/fps,'pixels':int(spill.sum()),
                            'bounds':[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]})
        title,status,footer=(decode(mono,y) for y in (top-20,top-12,top+200))
        valid=(title==title_template and status in status_templates and footer in footer_templates)
        if not valid:
            glyph_errors.append({'frame':number,'seconds':number/fps,'title':title,
                                 'status':status,'footer':footer})
        else:
            effect=int(status[0])-1
            counts[NAMES[effect]]+=1
            if effect!=prev:
                transitions.append({'frame':number,'seconds':number/fps,'effect':NAMES[effect]})
                prev=effect
    indices=sorted(set([r['frame'] for r in leakage[:6]]+[r['frame'] for r in glyph_errors[:6]]))
    for i in indices:
        shutil.copy2(frames[i],out/f'inspect-{i:06d}.png')
    result={'standard':args.standard,'frames_checked':len(frames),
            'unexpected_border_fields':len(leakage),'invalid_or_clipped_text_fields':len(glyph_errors),
            'leakage_examples':leakage[:20],'text_examples':glyph_errors[:20],
            'effects':counts,'transitions':transitions}
    symbols=json.loads((b/'symbols.json').read_text())
    raw=(out/'end.bin').read_bytes()
    result['engine_end']={name:raw[symbols[name]-0x800] for name in ('track','effect','symmetry','late_irqs')}
    (out/'frame-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
