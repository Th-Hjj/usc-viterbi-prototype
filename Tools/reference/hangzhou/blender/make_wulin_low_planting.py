"""Build a measured two-metre strip or a flush tree pit for Wulin's forecourts."""
import math
import random
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import begin,box,finish,loft_faces,pillar


def planting(mesh,p):
    rng=random.Random(p['seed'])
    w,h=p['width_m'],p['height_m']
    box(mesh,'Soil',(0,0,.035),(w*.94,1.99,.07),0)
    # A clipped roadside hedge is dense through its centre. A continuous foliage
    # layer joins modules while the irregular leaf clusters describe its outline.
    width=w*(.46 if p['mode']=='hedge' else .41)
    upper=h*(.91 if p['mode']=='hedge' else .66)
    cross=[(-width*.94,.06),(width*.94,.06),(width,.14),
           (width,upper*.79),(width*.85,upper),(-width*.85,upper),
           (-width,upper*.79),(-width,.14)]
    pts=[(x,y,z) for y in (1,-1) for x,z in cross]
    mesh.add('ContinuousClippedCore',pts,loft_faces(len(cross),2),1)
    if p['mode']=='flowers':
        groups=16;radius=w*.18
    else:
        groups=14;radius=w*.26
    for i in range(groups):
        cx=rng.uniform(-w*.34,w*.34)
        cy=-.9+1.8*(i+.25)/groups
        scale=rng.uniform(.85,1.14)
        rx=radius*scale;ry=(.26 if p['mode']=='flowers' else .37)*scale
        top=h*rng.uniform(.85,1.03)
        rings=[]
        for radius_factor,z in [(0.51,.065),(.92,top*.35),(1,top*.72),(.75,top*.93),(.42,top)]:
            for j in range(7):
                angle=math.tau*j/7
                x=max(-w/2,min(w/2,cx+rx*radius_factor*math.cos(angle)))
                y=max(-1,min(1,cy+ry*radius_factor*math.sin(angle)))
                rings.append((x,y,z*(1+.045*math.sin(7*i+j))))
        slot=1+(i%3==2)
        mesh.add('PlantedMass',rings,loft_faces(7,5),slot,True)
        if p['mode']=='flowers' and i%2==0:
            for k in range(2):
                x=cx+rng.uniform(-rx*.4,rx*.4);y=cy+rng.uniform(-ry*.3,ry*.3)
                pillar(mesh,'FlowerHead',[(top-.026,.028),(top+.035,.081),(top+.048,.035)],3,x,y,5)


def tree_pit(mesh,p):
    pillar(mesh,'SoilDisk',[(0,.45),(.012,.45)],0,sides=64)
    radius=.46
    rings=[[(r*math.cos(math.tau*i/72),r*math.sin(math.tau*i/72),z) for i in range(72)] for r,z in ((radius-.027,.011),(radius,.011),(radius,.036),(radius-.027,.036))]
    for a,b in zip(rings,rings[1:]+rings[:1]):
        mesh.add('FlushSteelCollar',a+b,loft_faces(72,2)[1:-1],1)


if __name__=='__main__':
    path,asset,mesh=begin()
    p=asset['source']['parameters']
    (tree_pit if p['mode']=='pit' else planting)(mesh,p)
    finish(path,asset,mesh,2000)
