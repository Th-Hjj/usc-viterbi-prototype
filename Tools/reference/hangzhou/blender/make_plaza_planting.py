"""Build a Wulin planting asset from its manifest (Blender --background --python ... -- --manifest PATH)."""
import argparse
import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from make_street_furniture import Mesh, crown_shell, surface, tube

ROOT = Path(__file__).resolve().parents[2]


def branching_canopy(mesh, p):
    rng = random.Random(p["seed"])
    h, spread, fork = p["height_m"], p["crown_width_m"], p["first_fork_m"]
    lean = p["lean_m"]
    tube(mesh,"RootFlare",[(0,0,0,.24),(.015,.01,.16,.20),
                          (.05,-.03,1.15,.16),(lean,.04,fork,.13),
                          (lean+.11,0,fork+.68,.09)],sides=12)
    centers = []
    count = p["limbs"]
    for i in range(count):
        angle = math.tau * (i + rng.uniform(-.16,.16)) / count
        v = Vector((math.cos(angle),math.sin(angle),0))
        tangent = Vector((-v.y,v.x,0))
        spread_i = spread * rng.uniform(.24,.37)
        shoulder = fork + rng.uniform(.12,.8)
        base = Vector((lean,.04,shoulder))
        elbow = base + v*(spread_i*.52) + Vector((0,0,1.15))
        top = base + v*spread_i + tangent*rng.uniform(-.48,.48)
        top.z = h * rng.uniform(.57,.72)
        tube(mesh,"Scaffolds",[(*base,.112),(*elbow,.105),(*top,.048)],sides=9)
        for direction in (-1,1):
            end = top + tangent*direction*rng.uniform(.4,.8)+v*.41
            end.z += rng.uniform(.53,.96)
            tube(mesh,"Twigs",[(*elbow.lerp(top,.65),.057),(*top,.041),(*end,.019)],slot=1,sides=7)
            centers.append((tuple(end),(spread*.165,spread*.155,h*.145)))
    centers += [((lean+.1,0,h*.79),(spread*.22,spread*.23,h*.17)),
                ((lean-.4,.3,h*.84),(spread*.19,spread*.19,h*.15))]
    crown_shell(mesh,centers,p,rng)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest",required=True,type=Path)
    path=(ROOT/parser.parse_args(sys.argv[sys.argv.index("--")+1:]).manifest).resolve()
    asset=json.loads(path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=1
    coll=bpy.data.collections.new(asset["source"]["collection"])
    scene.collection.children.link(coll)
    mesh=Mesh()
    branching_canopy(mesh,asset["source"]["parameters"])
    # Decimation of overlapping leaf volumes can produce coincident triangles at narrow tips.
    seen=set()
    for i in reversed(range(len(mesh.faces))):
        key=tuple(sorted(mesh.faces[i]))
        if key in seen:
            del mesh.faces[i],mesh.indices[i],mesh.smooth[i]
        seen.add(key)
    obj=mesh.object(asset["ue"]["asset_name"],coll,
                    [surface(s["name"],s["rgba"],.85) for s in asset["material_slots"]])
    for face in obj.data.polygons:
        if face.material_index in (2,3):
            face.use_smooth=True
    bpy.context.view_layer.update()
    if obj.data.validate():
        raise ValueError(f"Invalid mesh in {path}")
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    if count>8000:
        raise ValueError(f"Tree exceeds budget: {count}")
    asset["dimensions_m"].update(zip(("east","north","up"),[round(d,4) for d in obj.dimensions]))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path.with_name(asset["source"]["blend_file"])),compress=True)
    path.write_text(json.dumps(asset,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{obj.name}: {count} triangles")


if __name__=="__main__":
    main()
