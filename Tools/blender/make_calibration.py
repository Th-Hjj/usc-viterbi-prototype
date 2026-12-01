"""Generate the calibration source. Blender script arguments follow --."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy


REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "Art/Source/calibration/cal_axis/asset.json"


def make_mesh(lengths):
    # Build a single closed mesh. Each positive hub face continues into an arrow.
    vertices = []
    vertex_indices = {}
    faces = []
    material_indices = []
    center = 0.08

    def vertex(coordinates):
        key = tuple(round(value, 8) for value in coordinates)
        if key not in vertex_indices:
            vertex_indices[key] = len(vertices)
            vertices.append(key)
        return vertex_indices[key]

    def ring(axis, distance, radius):
        indices = []
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            point = [center] * 3
            point[axis] = distance
            point[(axis + 1) % 3] += u * radius
            point[(axis + 2) % 3] += v * radius
            indices.append(vertex(point))
        return indices

    def face(indices, material=0):
        faces.append(tuple(indices))
        material_indices.append(material)

    def bridge(start, end, material=0):
        for i in range(4):
            j = (i + 1) % 4
            face((start[i], start[j], end[j], end[i]), material)

    for axis, length in enumerate(lengths):
        face(reversed(ring(axis, 0.0, center)))
        hub = ring(axis, 2 * center, center)
        shaft_start = ring(axis, 2 * center, 0.035)
        shaft_end = ring(axis, length - 0.2, 0.035)
        head = ring(axis, length - 0.2, center)
        bridge(hub, shaft_start)
        bridge(shaft_start, shaft_end)
        bridge(shaft_end, head, axis + 1)

        tip = [center] * 3
        tip[axis] = length
        tip_index = vertex(tip)
        for i in range(4):
            face((head[i], head[(i + 1) % 4], tip_index), axis + 1)

    mesh = bpy.data.meshes.new("cal_axis")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    return mesh, material_indices


def main():
    if not bpy.app.background:
        raise RuntimeError("Run the calibration generator in background mode.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--height", type=float, help="Set the up arrow height in metres.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    asset = json.loads(MANIFEST.read_text(encoding="utf-8"))
    source = asset["source"]
    dimensions = asset["dimensions_m"]
    height = source["parameters"]["height_m"] if args.height is None else args.height
    lengths = (dimensions["east"], dimensions["north"], height)
    if any(not math.isfinite(value) or value <= 0.36 for value in lengths):
        raise ValueError("Each arrow needs space for its 0.16 m hub and 0.2 m tip.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    collection = bpy.data.collections.new(source["collection"])
    bpy.context.scene.collection.children.link(collection)
    mesh, material_indices = make_mesh(lengths)
    obj = bpy.data.objects.new(asset["ue"]["asset_name"], mesh)
    collection.objects.link(obj)

    for index, slot in enumerate(asset["material_slots"]):
        if slot["slot"] != index:
            raise ValueError("Calibration material slots must be in index order.")
        material = bpy.data.materials.new(slot["name"])
        material.diffuse_color = slot["rgba"]
        if material.node_tree:
            shader = next((node for node in material.node_tree.nodes
                           if node.type == "BSDF_PRINCIPLED"), None)
            if shader:
                shader.inputs["Base Color"].default_value = slot["rgba"]
        mesh.materials.append(material)
    for polygon, index in zip(mesh.polygons, material_indices, strict=True):
        polygon.material_index = index

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    if any(abs(actual - expected) > 1e-5 for actual, expected in zip(obj.dimensions, lengths)):
        raise RuntimeError(f"Unexpected generated dimensions: {list(obj.dimensions)}")
    blend_file = MANIFEST.parent / source["blend_file"]
    result = bpy.ops.wm.save_as_mainfile(filepath=str(blend_file))
    if "FINISHED" not in result:
        raise RuntimeError(f"Saving {blend_file} returned {result}")
    if dimensions["up"] != height or source["parameters"]["height_m"] != height:
        dimensions["up"] = source["parameters"]["height_m"] = height
        pending = MANIFEST.with_suffix(".json.tmp")
        pending.write_text(json.dumps(asset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(MANIFEST)
    print(f"Saved {blend_file}: east {lengths[0]} m, north {lengths[1]} m, up {height} m")


if __name__ == "__main__":
    main()
