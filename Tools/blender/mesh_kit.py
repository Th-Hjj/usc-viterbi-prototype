"""Common Blender setup and project-coordinate geometry for measured EQuad structures."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_street_furniture import Mesh,box,loft_faces,pillar,surface,tube
from make_street_details import block

ROOT=Path(__file__).resolve().parents[2]


def begin():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',required=True,type=Path)
    path=parser.parse_args(sys.argv[sys.argv.index('--')+1:]).manifest.resolve()
    asset=json.loads(path.read_text(encoding='utf-8'))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='METRIC'
    bpy.context.scene.unit_settings.scale_length=1
    return path,asset,Mesh()


def finish(path,asset,mesh,limit,prepare=None):
    coll=bpy.data.collections.new(asset['source']['collection'])
    bpy.context.scene.collection.children.link(coll)
    materials=[surface(s['name'],s['rgba'],s.get('roughness',.65),s.get('metallic',0)) for s in asset['material_slots']]
    obj=mesh.object(asset['ue']['asset_name'],coll,materials)
    bpy.context.view_layer.update()
    if obj.data.validate():
        raise ValueError(f'Invalid mesh: {obj.name}')
    if prepare:
        prepare(obj)
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    if not 0<count<=limit or set(mesh.indices)!=set(range(len(materials))):
        raise ValueError(f'{obj.name}: {count} triangles, slots {set(mesh.indices)}')
    if asset.get('kind')=='landmark':
        per_slot=[0]*len(materials)
        for tri in obj.data.loop_triangles:
            per_slot[tri.material_index]+=1
        asset['source']['mesh_statistics']={'triangles':count,'triangles_per_slot':dict(zip((s['name'] for s in asset['material_slots']),per_slot))}
    asset['dimensions_m'].update(zip(('east','north','up'),[round(v,4) for v in obj.dimensions]))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path.with_name(asset['source']['blend_file'])),compress=True)
    path.write_text(json.dumps(asset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{obj.name}: {count} triangles; bounds {list(obj.dimensions)}')


def ribbon(mesh,label,a,b,cross,slots):
    """Extrude a lateral (left, height) profile between two 3D centerline stations."""
    tangent=Vector((b.x-a.x,b.y-a.y)).normalized()
    left=Vector((-tangent.y,tangent.x,0))
    n=len(cross)
    pts=[tuple(pt+left*y+Vector((0,0,z))) for pt in (a,b) for y,z in cross]
    faces=loft_faces(n,2)
    mesh.add(label,pts,faces,slots if isinstance(slots,int) else [slots[0],*slots,slots[0]])


def flat_section(w,thickness):
    return [(-w/2,-thickness),(w/2,-thickness),(w/2,0),(-w/2,0)]


def rectangular_span(mesh,label,a,b,w,depth,slot):
    ribbon(mesh,label,a,b,flat_section(w,depth),slot)


def rails(mesh,a,b,w,slot,height=1.10,spacing=1.45,intermediate=True):
    line=b-a
    left=Vector((-line.y,line.x,0)).normalized()
    for sign in (-1,1):
        offset=left*(w/2-.055)*sign
        for level in ((.46,.82,height) if intermediate else (height,)):
            z=Vector((0,0,level))
            tube(mesh,'Handrails',[(*(a+offset+z),.034),(*(b+offset+z),.034)],slot,sides=8)
        count=max(1,math.ceil(Vector((line.x,line.y)).length/spacing))
        for i in range(count):
            foot=a.lerp(b,(i+.15)/count)+offset
            tube(mesh,'Balusters',[(*foot,.04),(*(foot+Vector((0,0,height))),.037)],slot,sides=8)


def stairs(mesh,top,bottom,width,tread_slot,fascia_slot,rail_slot):
    drop=top.z-bottom.z
    if drop<=0:
        raise ValueError('Descending flight needs a positive rise')
    steps=max(1,round(drop/.157))
    span=bottom-top
    left=Vector((-span.y,span.x,0)).normalized()
    # One closed, stepped mesh per flight, with a straight soffit below the risers.
    profile=[(0,-.32),(1,-.26-drop),(1,-drop)]
    for i in range(steps,0,-1):
        profile.extend([(i/steps,-drop*(i-1)/steps),((i-1)/steps,-drop*(i-1)/steps)])
    pts=[]
    for side in (-1,1):
        for t,z in profile:
            pts.append(tuple(top+Vector((span.x*t,span.y*t,z))+left*(side*width/2)))
    n=len(profile)
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    mats=[fascia_slot,fascia_slot]
    for i in range(n):
        j=(i+1)%n
        faces.append((i,i+n,j+n,j))
        mats.append(tread_slot if i>=2 else fascia_slot)
    mesh.add('StairFlights',pts,faces,mats)
    rails(mesh,top,bottom,width,rail_slot)
