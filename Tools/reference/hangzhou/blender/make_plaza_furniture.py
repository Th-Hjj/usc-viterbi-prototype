"""Build a Wulin fountain-side light, seat or parasol from its manifest in Blender background."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_street_details import block
from make_street_furniture import Mesh, pillar, surface, tube


def globe(mesh,center,radius):
    x,y,z=center
    segments=12
    verts=[(x,y,z-radius)]
    for i in range(1,8):
        lat=-math.pi/2+i*math.pi/8
        verts.extend((x+radius*math.cos(lat)*math.cos(a*math.tau/segments),
                      y+radius*math.cos(lat)*math.sin(a*math.tau/segments),
                      z+radius*math.sin(lat)) for a in range(segments))
    top=len(verts)
    verts.append((x,y,z+radius))
    faces=[]
    for k in range(segments):
        j=(k+1)%segments
        faces.extend([(0,1+j,1+k),(top,1+6*segments+k,1+6*segments+j)])
        for row in range(6):
            lo=1+row*segments
            faces.append((lo+k,lo+j,lo+j+segments,lo+k+segments))
    # The shared night material has a dark daylight base. Keep most of the opal envelope
    # diffuse, with light escaping between the petals around its full circumference.
    mesh.add("OpalGlobes",verts,faces,[1 if i//8%4==0 else 2 for i in range(len(faces))],True)


def bouquet(mesh,p):
    h=p["height_m"]
    pillar(mesh,"OctagonalFoot",[(0,.21),(.06,.21),(.10,.17),(.32,.14),(.48,.09)],0,sides=8)
    pillar(mesh,"TaperedMast",[(.43,.09),(.75,.077),(h-1.55,.058),(h-1.12,.066)],0,sides=16)
    pillar(mesh,"Calyx",[(h-1.2,.066),(h-.96,.12),(h-.73,.18),(h-.66,.155),(h-.55,.06)],0)
    for i in range(7):
        angle=math.tau*i/7
        span=.48 if i%2==0 else .38
        level=h-(.30 if i%2==0 else .46)
        c,s=math.cos(angle),math.sin(angle)
        tube(mesh,"Branches",[(0,0,h-.91,.044),(span*.47*c,span*.47*s,h-.76,.042),
                              (span*.89*c,span*.89*s,level-.15,.034),(span*c,span*s,level-.08,.026)],sides=8)
        globe(mesh,(span*c,span*s,level),.103)
    pillar(mesh,"Spire",[(h-.63,.055),(h-.15,.034)],0,sides=12)
    globe(mesh,(0,0,h-.128),.128)


def seat(mesh,p):
    length=p["length_m"]
    block(mesh,"RecessedFoot",(0,0,.095),(1.22,length-.19,.19),1,edge=.018,corner=.025)
    for i in range(3):
        block(mesh,"HorizontalApron",(0,0,.196+i*.088),(1.55,length-.018,.078),0,edge=.009,corner=.015)
    # Full-length boards on the top read as horizontal bands from eye level.
    for i in range(12):
        x=(i-5.5)*.129
        block(mesh,"SeatBoards",(x,0,.446),(.121,length-.02,.052),0,edge=.006,corner=.011)


def parasol(mesh,p):
    h=p["height_m"]
    half=p["span_m"]/2
    pillar(mesh,"WeightedFoot",[(0,.30),(.055,.30),(.075,.23),(.095,.15)],0,sides=12)
    pillar(mesh,"Armature",[(.083,.033),(h-.17,.028),(h+.035,.028)],0,sides=12)
    corner=[(-half,-half),(half,-half),(half,half),(-half,half)]
    # Slight scallop between the four taut corner points; ribs touch the canvas underside.
    for i,(x,y) in enumerate(corner):
        xx,yy=corner[(i+1)%4]
        mid=((x+xx)/2,(y+yy)/2)
        inner=[(0,0,h),(x*.48,y*.48,h-.13),(mid[0]*.47,mid[1]*.47,h-.16),
               (xx*.48,yy*.48,h-.13),(x,y,h-.39),(*mid,h-.45),(xx,yy,h-.39),
               (x,y,h-.47),(*mid,h-.56),(xx,yy,h-.47)]
        mesh.add("CanvasPanels",inner,[(0,1,2),(0,2,3),(1,4,5,2),(2,5,6,3),
                                      (4,7,8,5),(5,8,9,6)],1)
        tube(mesh,"Ribs",[(0,0,h-.055,.021),(x*.48,y*.48,h-.162,.015),
                         (x*.99,y*.99,h-.405,.011)],sides=8)
        tube(mesh,"Stretcher",[(0,0,h-.80,.012),(x*.48,y*.48,h-.164,.012)],sides=6)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest",required=True,type=Path)
    path=parser.parse_args(sys.argv[sys.argv.index("--")+1:]).manifest.resolve()
    asset=json.loads(path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=1
    coll=bpy.data.collections.new(asset["source"]["collection"])
    scene.collection.children.link(coll)
    mesh=Mesh()
    p=asset["source"]["parameters"]
    {"bouquet":bouquet,"seat":seat,"parasol":parasol}[p["form"]](mesh,p)
    materials=[surface(slot["name"],slot["rgba"],.72 if i else .43,
                       .55 if p["form"]=="bouquet" and i==0 else 0) for i,slot in enumerate(asset["material_slots"])]
    obj=mesh.object(asset["ue"]["asset_name"],coll,materials)
    bpy.context.view_layer.update()
    if obj.data.validate():
        raise ValueError("Mesh failed validation")
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    if not 300<=count<=4000:
        raise ValueError(f"{obj.name}: {count} triangles")
    asset["dimensions_m"].update(zip(("east","north","up"),[round(d,4) for d in obj.dimensions]))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path.with_name(asset["source"]["blend_file"])),compress=True)
    path.write_text(json.dumps(asset,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{obj.name}: {count} triangles")


if __name__=="__main__":
    main()
