"""Build the repeatable Wulin lawn patch. Run in Blender background with --python."""
import json
import math
from pathlib import Path
import random
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_street_furniture import Mesh, surface

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "Art/Source/vegetation/veg_plaza_turf/asset.json"


def build():
    asset = json.loads(MANIFEST.read_text(encoding="utf-8"))
    params = asset["source"]["parameters"]
    half = params["size_m"] / 2
    top = params["top_m"]
    rng = random.Random(params["seed"])
    mesh = Mesh()
    # A common height at the tile boundaries keeps quarter-turns and translations seamless.
    corners = [(-half,-half),(half,-half),(half,half),(-half,half)]
    mesh.add("CutSward", [(x,y,z) for z in (0,top) for x,y in corners],
             [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], 0)
    for _ in range(38):
        x, y = [rng.uniform(-half+.10,half-.10) for _ in range(2)]
        heading = rng.uniform(0, math.tau)
        for offset in (0, 2.1):
            a = heading + offset
            dx, dy = .018*math.cos(a), .018*math.sin(a)
            tip = (x+.042*math.sin(a), y-.042*math.cos(a), params["blade_tip_m"])
            mesh.add("ShortBlades", [(x-dx,y-dy,top),(x+dx,y+dy,top),
                                     (x+.009*math.sin(a),y-.009*math.cos(a),top+.006),tip],
                     [(0,2,3),(2,1,3),(1,0,3)], 1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    collection = bpy.data.collections.new(asset["source"]["collection"])
    scene.collection.children.link(collection)
    materials = [surface(s["name"],s["rgba"],.91) for s in asset["material_slots"]]
    obj = mesh.object(asset["ue"]["asset_name"],collection,materials)
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    if count > 300 or obj.data.validate():
        raise ValueError(f"Invalid turf mesh ({count} triangles)")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(MANIFEST.with_name(asset["source"]["blend_file"])),compress=True)
    print(f"{obj.name}: {count} triangles")


if __name__ == "__main__":
    build()
