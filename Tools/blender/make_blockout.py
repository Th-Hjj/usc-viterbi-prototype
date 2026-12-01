"""Generate a district blockout .blend from built geometry. Blender script arguments follow --.

Run in background mode from the repository root, after Tools/city/build_blockout.py:
    blender --background --python Tools/blender/make_blockout.py -- --manifest Art/Source/blockout/blk_equad/asset.json

The geometry file is already in project local metres (x east, y north, z up),
which is Blender's own convention here, so vertices are used as they are and
the object stays at the world origin.
"""

import argparse
import json
from pathlib import Path
import sys

import bpy


REPO = Path(__file__).resolve().parents[2]


def main():
    if not bpy.app.background:
        raise RuntimeError("Run the blockout generator in background mode.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    manifest = (REPO / args.manifest).resolve(strict=True)
    asset = json.loads(manifest.read_text(encoding="utf-8"))
    source = asset["source"]
    geometry = json.loads((REPO / source["parameters"]["geometry"]).read_text(encoding="utf-8"))

    vertices, faces, material_indices, colors = [], [], [], []
    slots = sorted(asset["material_slots"], key=lambda slot: slot["slot"])
    for index, slot in enumerate(slots):
        if slot["slot"] != index:
            raise ValueError("Material slots must be in index order.")
        part = geometry["meshes"][slot["surface"]]
        base = len(vertices)
        vertices.extend(tuple(v) for v in part["vertices"])
        # Per-vertex RGBA carries per-building facade data; surfaces without it are white.
        colors.extend(tuple(c) for c in part.get("colors") or [(1.0, 1.0, 1.0, 1.0)] * len(part["vertices"]))
        faces.extend(tuple(base + i for i in triangle) for triangle in part["triangles"])
        material_indices.extend([index] * len(part["triangles"]))
    if not faces:
        raise ValueError("The geometry file contains no triangles.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    collection = bpy.data.collections.new(source["collection"])
    bpy.context.scene.collection.children.link(collection)
    mesh = bpy.data.meshes.new(asset["asset_id"])
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if mesh.validate():
        raise RuntimeError("Blender had to repair the generated mesh; fix the geometry builder.")
    attribute = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attribute.data.foreach_set("color", [channel for color in colors for channel in color])
    mesh.color_attributes.active_color = attribute
    mesh.color_attributes.render_color_index = 0
    obj = bpy.data.objects.new(asset["ue"]["asset_name"], mesh)
    collection.objects.link(obj)

    for slot in slots:
        material = bpy.data.materials.new(slot["name"])
        material.diffuse_color = slot["rgba"]
        if material.node_tree:
            shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
            if shader:
                shader.inputs["Base Color"].default_value = slot["rgba"]
        mesh.materials.append(material)
    for polygon, index in zip(mesh.polygons, material_indices, strict=True):
        polygon.material_index = index

    bpy.context.view_layer.update()
    half = geometry["half_extent_m"]
    size = list(obj.dimensions)
    if abs(size[0] - 2 * half) > 0.01 or abs(size[1] - 2 * half) > 0.01:
        raise RuntimeError(f"Unexpected plan size {size[:2]}, expected {2 * half} m square")
    blend_file = manifest.parent / source["blend_file"]
    result = bpy.ops.wm.save_as_mainfile(filepath=str(blend_file))
    if "FINISHED" not in result:
        raise RuntimeError(f"Saving {blend_file} returned {result}")
    print(json.dumps({
        "blend": str(blend_file.relative_to(REPO)),
        "vertices": len(mesh.vertices),
        "triangles": len(mesh.polygons),
        "dimensions_m": [round(v, 3) for v in size],
        "materials": [slot["name"] for slot in slots],
    }))


if __name__ == "__main__":
    main()
