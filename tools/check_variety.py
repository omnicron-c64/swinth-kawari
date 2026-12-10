"""Guard the requested crossing geometry and genuinely different topology."""
import json
from build import BUILD
from effects import NAMES, lines_for, scenes


def crossings(lines):
    def side(a,b,c,d,x,y): return (c-a)*(y-b)-(d-b)*(x-a)
    total=0
    for i,(a,b,c,d,_) in enumerate(lines):
        for x,y,z,w,_ in lines[i+1:]:
            total += (side(a,b,c,d,x,y)*side(a,b,c,d,z,w)<0 and
                      side(x,y,z,w,a,b)*side(x,y,z,w,c,d)<0)
    return total


def main():
    result={}
    structures=[]
    for effect,scene in enumerate(scenes()):
        frames=[lines_for(effect,p) for p in range(0,256,8)]
        max_crossings=max(map(crossings,frames))
        assert max_crossings>=3, (scene['name'],'no crossing geometry')
        assert any((x<160<=xx or xx<160<=x) for ls in frames for x,y,xx,yy,c in ls)
        assert any((y<100<=yy or yy<100<=y) for ls in frames for x,y,xx,yy,c in ls)
        assert len({tuple(ls) for ls in frames})>=24, 'Effect does not evolve'
        structure=(len(scene['frames'][0]),tuple((a,b) for a,b,c in scene['edges']))
        assert structure not in structures, 'Effects share identical topology'
        structures.append(structure)
        result[NAMES[effect]]={'nodes':len(scene['frames'][0]),'segments':len(frames[0]),
                               'max_proper_intersections':max_crossings,
                               'crosses_both_axes':True}
    (BUILD/'effect-variety-validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
