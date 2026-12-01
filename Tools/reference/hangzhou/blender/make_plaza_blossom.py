"""Build the flowering shrubs visible behind the fountain seating in the 2023 completion photo."""
import argparse, json, math, random, sys
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_street_furniture import Mesh,surface,tube
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--manifest',default='Art/Source/vegetation/veg_plaza_flowering_shrub/asset.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
path=ROOT/args.manifest
asset=json.loads(path.read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
coll=bpy.data.collections.new(asset['source']['collection'])
bpy.context.scene.collection.children.link(coll)
mesh=Mesh()
bm=bmesh.new()
bmesh.ops.create_icosphere(bm,subdivisions=1,radius=1)
bm.verts.ensure_lookup_table()
shape=[v.co.copy() for v in bm.verts]
faces=[tuple(v.index for v in f.verts) for f in bm.faces]
bm.free()
rng=random.Random(2053)
def lobe(group,point,scale,slot):
    heading=rng.random()*math.tau
    cs,sn=math.cos(heading),math.sin(heading)
    vertices=[]
    for v in shape:
        k=rng.uniform(.88,1.13)
        vertices.append((point.x+(cs*v.x-sn*v.y)*scale[0]*k,point.y+(sn*v.x+cs*v.y)*scale[1]*k,point.z+v.z*scale[2]*k))
    mesh.add(group,vertices,faces,slot,True)
spread=asset['source']['parameters'].get('crown_spread',1.)
for i in range(7):
    a=(i+rng.uniform(-.2,.2))*math.tau/7
    radial=Vector((math.cos(a),math.sin(a),0)); cross=Vector((-radial.y,radial.x,0))
    stem=radial*.12; fork=radial*.55; fork.z=1.45+rng.random()*.25
    peak=radial*rng.uniform(.63,1.25); peak.z=rng.uniform(2.55,3.35)
    for axis in ('x','y'):
        setattr(fork,axis,getattr(fork,axis)*spread)
        setattr(peak,axis,getattr(peak,axis)*spread)
    tube(mesh,'Canes',[(*stem,.055),(*fork,.041),(*peak,.025)],sides=6)
    for sign in (-1,1):
        end=peak+(radial*.40+cross*sign*.38)*spread; end.z-=rng.uniform(.18,.64)
        tube(mesh,'HangingTips',[(*fork,.027),(*peak,.024),(*end,.011)],sides=5)
        for t in (.16,.68):
            center=peak.lerp(end,t)
            lobe('Foliage',center,(.48*spread,.42*spread,.38),1)
            dot=center+radial*.18+cross*sign*.11; dot.z+=.16
            lobe('FlowerSprays',dot,(.26,.27,.22),rng.choice((2,2,3)))
        if spread>1.:
            # Small hanging sprays follow the measured tips without increasing tree height.
            lobe('TerminalFlowerSpray',end+Vector((0,0,-.12)),(.15,.13,.20),2)
materials=[surface(s['name'],s['rgba'],.85) for s in asset['material_slots']]
obj=mesh.object(asset['ue']['asset_name'],coll,materials)
bpy.context.view_layer.update()
obj.data.calc_loop_triangles()
count=len(obj.data.loop_triangles)
if count>2000 or obj.data.validate(): raise ValueError(count)
asset['dimensions_m'].update(zip(('east','north','up'),[round(v,4) for v in obj.dimensions]))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(path.with_name(asset['source']['blend_file'])),compress=True)
path.write_text(json.dumps(asset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'{obj.name}: {count} triangles')
