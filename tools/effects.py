"""Distinct animated node/edge structures, not quadrant variations."""
import math

NAMES = ['SWINTH CLASSIC', 'RADIAL WEAVE', 'SPINNING CUBES',
         'DOUBLE HELIX', 'VORTEX TUNNEL', 'LISSAJOUS KNOT']


def scenes():
    def tri(a): return 1-4*abs((a % 1)-.5)
    def point(x, y):
        return (max(3, min(252, round(127.5+122*x))),
                max(6, min(193, round(99.5+93*y))))
    def project(v, t, scale=1):
        x,y,z = v
        x,z = x*math.cos(t)+z*math.sin(t), z*math.cos(t)-x*math.sin(t)
        pitch=.7+.65*math.sin(2*t)
        y,z = y*math.cos(pitch)-z*math.sin(pitch), z*math.cos(pitch)+y*math.sin(pitch)
        # Keep every corner inside the viewport; compensate for its wide
        # coordinate normalization so a cube is not flattened into a slab.
        p = 2.0/(5.5+z)
        return point(.58*scale*x*p, scale*y*p)
    result = []
    for effect in range(6):
        frames = []
        for key in range(32):
            t = math.tau*key/32
            if effect == 0:
                nodes = [point(tri(3*key/32), tri(5*key/32+.17)),
                         point(tri(2*key/32+.31), tri(3*key/32+.61))]
                edges = [(0,1,13)]
            elif effect == 1:
                nodes = []
                for ring in range(2):
                    for i in range(16):
                        a = math.tau*i/16 + (t if ring == 0 else -2*t)
                        r = (.92 if ring == 0 else .40+.13*math.sin(2*t))
                        nodes.append(point(r*math.cos(a), r*math.sin(a)))
                edges = [(i,16+(5*i)%16,13 if i%2 else 9) for i in range(16)]
                edges += [(16+i,(i+5)%16,11) for i in range(16)]
            elif effect == 2:
                corners = [(x,y,z) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
                nodes = [project(v,t,1.04) for v in corners]
                nodes += [project(v,-t+.6,.48) for v in corners]
                edges = [(i,j,13 if i^j == 1 else 10) for i in range(8) for j in range(i+1,8)
                         if (i^j) in (1,2,4)]
                edges += [(i+8,j+8,8 if i^j == 1 else 11) for i,j,_ in edges.copy()]
            elif effect == 3:
                nodes=[]
                for i in range(12):
                    a=math.tau*i/11*1.3+t
                    y=-.91+1.82*i/11
                    nodes += [point(.83*math.cos(a), y+.06*math.sin(a)),
                              point(-.83*math.cos(a), y-.06*math.sin(a))]
                edges=[(2*i,2*i+2,13) for i in range(11)]
                edges += [(2*i+1,2*i+3,9) for i in range(11)]
                edges += [(2*i,2*i+1,11) for i in range(1,11)]
            elif effect == 4:
                nodes=[]
                for ring in range(6):
                    # Continuous depth breathing, with staggered rings. No
                    # far-to-near discontinuity at the keyframe loop seam.
                    depth=(1+math.sin(t+ring*math.tau/6))/2
                    r=.09+.88*depth**2
                    twist=.24*ring+.65*math.sin(t)
                    for i in range(4):
                        a=math.tau*i/4+math.pi/4+twist
                        nodes.append(point(r*math.cos(a),r*math.sin(a)))
                edges=[(4*r+i,4*r+(i+1)%4,6+r) for r in range(6) for i in range(4)]
                edges += [(i,20+i,13) for i in range(4)]
            else:
                nodes=[]
                for i in range(32):
                    u=math.tau*i/32
                    x=.92*math.sin(3*u+t)*math.cos(.25*math.sin(t))
                    y=.90*math.sin(2*u+2*t+.4*math.sin(t))
                    nodes.append(point(x,y))
                edges=[(i,(i+1)%32,8+(i%6)) for i in range(32)]
            assert len(nodes)<=32 and len(edges)<=32
            assert all(0<=x<=255 and 6<=y<=193 for x,y in nodes)
            frames.append(nodes)
        result.append({'name':NAMES[effect], 'frames':frames, 'edges':edges,
                       'reflections':1 if effect==0 else 0})
    return result


def interpolate(scene, phase):
    a=scene['frames'][phase//8]
    b=scene['frames'][(phase//8+1)%32]
    f=phase&7
    points=[(x+(xx-x)*f//8, y+(yy-y)*f//8) for (x,y),(xx,yy) in zip(a,b)]
    return [(round(x*319/255),y) for x,y in points]


def lines_for(effect, phase, tail=8):
    scene=scenes()[effect]
    if effect==0:
        return [(*interpolate(scene,(phase-5*i)&255)[0],
                 *interpolate(scene,(phase-5*i)&255)[1],13-i//2) for i in range(tail)]
    pts=interpolate(scene,phase)
    return [(*pts[a],*pts[b],ink) for a,b,ink in scene['edges']]
