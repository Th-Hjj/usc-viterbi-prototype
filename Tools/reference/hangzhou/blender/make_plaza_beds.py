"""Build the surveyed garden beds, with individual crowns kept in the tree placement data."""
import argparse
import json
import math
from pathlib import Path
import random
import sys
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_street_furniture import Mesh, surface, loft_faces

ROOT=Path(__file__).resolve().parents[2]


def inside(x,y,outline):
    # Odd-even test also works on nonconvex beds.
    hit=False
    for a,b in zip(outline,outline[1:]+outline[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            hit=not hit
    return hit


def ellipsoid(mesh,xy,rx,ry,h,slot,rng):
    n=7
    angle=rng.random()*math.tau
    base=[(math.cos(angle+i*math.tau/n)*rx*rng.uniform(.89,1.08),math.sin(angle+i*math.tau/n)*ry*rng.uniform(.9,1.07)) for i in range(n)]
    pts=[]
    for factor,z in ((.55,.014),(1,h*.52),(.73,h*.88),(.26,h)):
        pts.extend((xy[0]+factor*x,xy[1]+factor*y,z*(1+rng.uniform(-.08,.08))) for x,y in base)
    mesh.add("Underplanting",pts,loft_faces(n,4),slot,True)


def bed(mesh,record,anchor,rng):
    outline=[(x-anchor[0],y-anchor[1]) for x,y in record['polygon_xy']]
    pts=[Vector((x,y,.022)) for x,y in outline]
    faces=[]
    for t in tessellate_polygon([pts]):
        triangle=list(t)
        if (pts[t[1]]-pts[t[0]]).cross(pts[t[2]]-pts[t[0]]).z<0:
            triangle.reverse()
        faces.append(tuple(triangle))
    n=len(pts)
    faces.extend((k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n))
    mesh.add(record["id"],[tuple(v) for v in pts]+[(p.x,p.y,0) for p in pts],faces,0)
    xs,ys=zip(*outline)
    target=max(3,min(18,round((max(xs)-min(xs))*(max(ys)-min(ys))/42)))
    centers=[]
    for _ in range(2200):
        if len(centers)==target: break
        x,y=rng.uniform(min(xs),max(xs)),rng.uniform(min(ys),max(ys))
        r=rng.uniform(.65,1.8)
        if all(inside(x+dx*r,y+dy*r,outline) for dx,dy in ((-1,0),(1,0),(0,-1),(0,1))) and all(math.hypot(x-a,y-b)>r+.35 for a,b in centers):
            centers.append((x,y))
            ellipsoid(mesh,(x,y),r,r*rng.uniform(.70,1.05),rng.uniform(.27,.67),rng.choice([1,1,2]),rng)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,required=True)
    path=parser.parse_args(sys.argv[sys.argv.index('--')+1:]).manifest.resolve()
    asset=json.loads(path.read_text(encoding='utf-8'))
    p=asset['source']['parameters']
    survey=json.loads((ROOT/p['measurements']).read_text(encoding='utf-8'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system="METRIC"
    coll=bpy.data.collections.new(asset['source']['collection'])
    bpy.context.scene.collection.children.link(coll)
    mesh=Mesh()
    for record in survey['patches']:
        if record['id'] in p['patches']:
            bed(mesh,record,p['anchor_xy'],random.Random(record['id']))
    obj=mesh.object(asset['ue']['asset_name'],coll,[surface(s['name'],s['rgba'],.88) for s in asset['material_slots']])
    bpy.context.view_layer.update()
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    if count>2000 or obj.data.validate():
        raise ValueError(f'Invalid garden bed ({count} triangles)')
    asset['dimensions_m'].update(zip(('east','north','up'),[round(d,4) for d in obj.dimensions]))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path.with_name(asset['source']['blend_file'])),compress=True)
    path.write_text(json.dumps(asset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{obj.name}: {count} triangles')


if __name__=='__main__':
    main()
