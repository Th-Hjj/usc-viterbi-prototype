"""Make a raised forecourt bed, bamboo screen or seating boulder from the measured plan."""
import math
import random
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import Vector,begin,finish,loft_faces,rectangular_span,tube


def bed(mesh,p):
    # Supplied triangulation excludes vent and tree openings. Mesh and planting use the same contour.
    vertices=p['surface_xy'];faces=p['surface_faces'];h=p['height_m']
    mesh.add('TopPlanting',[(x,y,h) for x,y in vertices],faces,1)
    for ring in p['rings_xy']:
        for a,b in zip(ring,ring[1:]+ring[:1]):
            a,b=Vector((*a,h)),Vector((*b,h))
            rectangular_span(mesh,'StoneRetainingWall',a,b,.22,h,0)
            a.z=b.z=h+.048
            rectangular_span(mesh,'Coping',a,b,.265,.052,2)
            if p.get('finish')=='west-terrace' and (a.x+b.x)*.5>0:
                tan=(b-a).normalized()
                outside=Vector((-tan.y,tan.x,0))
                if outside.x<0:outside=-outside
                for i in (1,2):
                    delta=outside*(.16+i*.21)+Vector((0,0,-.120*i))
                    rectangular_span(mesh,'TerraceLip',a+delta,b+delta,.235,.085,2)
    for coords in p.get('vents_xy',[]):
        corners=[Vector((*v,h+.016)) for v in coords]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            rectangular_span(mesh,'VentCoping',a,b,.155,.12,2)
        for i in range(18):
            t=(i+.5)/18
            a=corners[0].lerp(corners[1],t);b=corners[3].lerp(corners[2],t)
            rectangular_span(mesh,'Louvres',a,b,.17,.072,4)
    rng=random.Random(p['seed'])
    for i,(x,y,r) in enumerate(p['clumps']):
        z=h+rng.uniform(.18,.36)
        verts=[]
        rings=[(.8,h),(.98,z-.105),(.86,z-.016),(.45,z+.021)]
        if p.get('finish')=='south-court':
            if i%3:
                rings=[(.70,h),(.97,h+.14),(.77,h+.36),(.31,h+.45)]
            else:
                rings=[(.90,h),(.99,h+.06),(.71,h+.12),(.24,h+.16)]
        for ratio,level in rings:
            for j in range(6):
                ang=math.tau*j/6+.17
                verts.append((x+math.cos(ang)*r*ratio,y+math.sin(ang)*r*ratio,level+rng.uniform(-.014,.014)))
        mesh.add('ClippedShrub',verts,loft_faces(6,4),3 if i==0 or rng.random()>.76 else 1,True)


def bamboo(mesh,p):
    rng=random.Random(p['seed'])
    for i in range(13):
        x=rng.uniform(-.40,.40);y=rng.uniform(-.92,.92);h=rng.uniform(3.3,5.0)
        dx=rng.uniform(-.27,.27);dy=rng.uniform(-.24,.24)
        tube(mesh,'GreenCulm',[(x,y,0,.022),(x+dx*.4,y+dy*.4,h*.58,.019),(x+dx,y+dy,h,.009)],0,sides=6)
        for j in range(4):
            z=h*(.46+.10*j)
            a=Vector((x+dx*z/h,y+dy*z/h,z));v=Vector((rng.uniform(-.42,.42),rng.uniform(-.40,.40),.20))
            end=a+v
            tube(mesh,'LeafStem',[(*a,.012),(*end,.006)],0,sides=4)
            for tip in (0,.43):
                mid=a.lerp(end,.53+tip)
                left=Vector((-v.y,v.x,.04)).normalized()*.069
                leaf=[tuple(mid),tuple(mid+v*.41+left),tuple(mid+v*.91+Vector((0,0,-.092))),tuple(mid+v*.42-left),tuple(mid+v*.43+Vector((0,0,.018)))]
                mesh.add('LanceLeaf',leaf,[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)],1+j%2)


def roadside(mesh,p):
    """Winter ground trace and the two actually visible patches in PLAND photo 031."""
    if 'envelope' in p:
        base=p['envelope']
        mesh.add('MixedGround',[(x,y,.046) for x,y in base['xy']],base['faces'],4)
        corners=[Vector((x,y,.082)) for x,y in base['xy']]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            rectangular_span(mesh,'FlushStoneEdging',a,b,.135,.077,0)
            rectangular_span(mesh,'EdgeTop',a+Vector((0,0,.007)),b+Vector((0,0,.007)),.060,.007,2)
    else:
        corners=[Vector((x,y,.89)) for x,y in p['vent_xy']]
        a,b,c,d=corners
        along=b-a
        rectangular_span(mesh,'VentPlinth',(a+d)*.5,(b+c)*.5,(a-d).length,.89,0)
        rectangular_span(mesh,'VentShadow',(a+d)*.5+Vector((0,0,.004)),(b+c)*.5+Vector((0,0,.004)),(a-d).length-.13,.026,5)
        for j in range(5):
            start=j/5+.010;end=(j+1)/5-.010
            for k in range(27):
                t=(k+.5)/27
                p0=a.lerp(d,t)+along*start+Vector((0,0,.023))
                p1=a.lerp(d,t)+along*end+Vector((0,0,.023))
                rectangular_span(mesh,'VentBlade',p0,p1,.044,.025,4)
        for i in range(6):
            t=i/5
            rectangular_span(mesh,'Partition',a.lerp(b,t)+Vector((0,0,.045)),d.lerp(c,t)+Vector((0,0,.045)),.125,.057,2)
        for e,f in ((a,b),(c,d)):
            rectangular_span(mesh,'LouverRim',e+Vector((0,0,.047)),f+Vector((0,0,.047)),.103,.066,2)
    patch=p['planting']
    mesh.add('PlantedSurface',[(x,y,.31) for x,y in patch['xy']],patch['faces'],1)
    rng=random.Random(73)
    for i,(x,y,r) in enumerate(patch['clumps']):
        h=rng.uniform(.34,.57)
        verts=[]
        for scale,z in ((.74,.072),(.98,h*.64),(.78,h),(.31,h+.025)):
            for j in range(7):
                t=math.tau*j/7
                verts.append((x+math.cos(t)*r*scale,y+math.sin(t)*r*scale,z+rng.uniform(-.017,.017)))
        mesh.add('ClippedMixedFoliage',verts,loft_faces(7,4),3 if i%4==0 else 1,True)


def seat(mesh,p):
    rng=random.Random(41)
    rings=[]
    for scale,z in [(.77,.01),(.90,.06),(.95,.14),(1,.22),(.96,.30),(.90,.41),(.80,.48),(.76,.51)]:
        for j in range(24):
            theta=math.tau*j/24
            rings.append((math.cos(theta)*.71*scale+rng.uniform(-.045,.045),math.sin(theta)*.45*scale+rng.uniform(-.04,.04),z+rng.uniform(-.02,.02)))
    faces=loft_faces(24,8)
    mesh.add('ChiselledSeatStone',rings,faces,[0]+[1 if i%9==0 else 0 for i in range(len(faces)-2)]+[1])


if __name__=='__main__':
    path,asset,mesh=begin()
    p=asset['source']['parameters']
    {'bed':bed,'bamboo':bamboo,'seat':seat,'roadside':roadside}[p['mode']](mesh,p)
    finish(path,asset,mesh,5000 if p['mode']=='roadside' else 4000 if p['mode']=='seat' else 2000)
