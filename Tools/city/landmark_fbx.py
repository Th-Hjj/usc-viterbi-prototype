"""Read collision-bearing faces in asset-local ENU metres from the project's static FBX preset.

Use Blender's shipped binary FBX reader without starting Blender or importing bpy. Reject
unsupported scene conventions so a different axis or an instanced mesh cannot silently pass.
"""
import importlib
import os
import sys
import types
from pathlib import Path

import numpy as np


def reader():
    package = "_hzd_blender_fbx"
    if package not in sys.modules:
        install = Path(os.environ.get("USC_BLENDER", Path(os.environ.get("ProgramFiles", "C:/Program Files")) /
                                      "Blender Foundation/Blender 5.3/blender.exe")).parent
        parser_dir = os.environ.get("USC_FBX_PARSER_DIR")
        scripts = ([Path(parser_dir) / "parse_fbx.py"] if parser_dir
                   else list(install.glob("*/scripts/addons_core/io_scene_fbx/parse_fbx.py")))
        if len(scripts) != 1 or not scripts[0].is_file():
            raise ValueError("Set USC_BLENDER to the project's Blender executable to locate its FBX reader")
        module = types.ModuleType(package)
        module.__path__ = [str(scripts[0].parent)]
        sys.modules[package] = module
    return importlib.import_module(package + ".parse_fbx").parse


def child(node, key):
    return next(item for item in node.elems if item.id == key)


def properties(node):
    return {item.props[0]: item.props[4:] for item in child(node, b"Properties70").elems if item.id == b"P"}


def mesh_faces(path, asset):
    if asset["export"]["preset"] != "static_mesh_meters":
        raise ValueError("Expected a static_mesh_meters FBX export")
    scene, _ = reader()(str(path))
    global_props = properties(child(scene, b"GlobalSettings"))
    axes = [global_props[k][0] for k in (b"CoordAxis", b"UpAxis", b"FrontAxis",
                                         b"CoordAxisSign", b"UpAxisSign", b"FrontAxisSign")]
    if axes != [0, 1, 2, 1, 1, 1]:
        raise ValueError(f"FBX axes {axes} do not match static_mesh_meters")
    objects = child(scene, b"Objects").elems
    links = [x.props[1:3] for x in child(scene, b"Connections").elems if x.props[0] == b"OO"]
    models = {x.props[0]: x for x in objects if x.id == b"Model"}
    materials = {x.props[0]: x.props[1].split(b"\0")[0].decode() for x in objects if x.id == b"Material"}
    declared = {s["name"] for s in asset["material_slots"]}
    for geometry in (x for x in objects if x.id == b"Geometry" and x.props[2] == b"Mesh"):
        owners = [b for a, b in links if a == geometry.props[0] and b in models]
        if len(owners) != 1 or [b for a, b in links if a == owners[0]] != [0]:
            raise ValueError("Expected a root mesh from the static FBX export collection")
        model = owners[0]
        p = properties(models[model])
        if set(p).difference({b"Lcl Translation", b"Lcl Rotation", b"Lcl Scaling", b"DefaultAttributeIndex",
                              b"InheritType", b"Visibility"}):
            raise ValueError(f"Unsupported FBX transform on {models[model].props[1]!r}")
        x, y, z = np.radians(p.get(b"Lcl Rotation", [0, 0, 0]))
        sx, sy, sz = np.sin([x, y, z])
        cx, cy, cz = np.cos([x, y, z])
        rot = np.array([[cz*cy, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx],
                        [sz*cy, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx], [-sy, cy*sx, cy*cx]])
        fb = np.array(child(geometry, b"Vertices").props[0]).reshape(-1, 3)
        fb = (fb * p.get(b"Lcl Scaling", [1, 1, 1])) @ rot.T + p.get(b"Lcl Translation", [0, 0, 0])
        vertices = fb[:, [0, 2, 1]] * [1, -1, 1] * (global_props[b"UnitScaleFactor"][0] / 100)
        if not np.isfinite(vertices).all():
            raise ValueError("Non-finite vertices in landmark export")
        indices = np.array(child(geometry, b"PolygonVertexIndex").props[0], dtype=np.int64)
        ends = np.flatnonzero(indices < 0) + 1
        indices[ends - 1] = ~indices[ends - 1]
        starts = np.r_[0, ends[:-1]]
        slot_names = [materials[a] for a, b in links if b == model and a in materials]
        layer = child(geometry, b"LayerElementMaterial")
        slots = np.array(child(layer, b"Materials").props[0], dtype=int)
        mapping = child(layer, b"MappingInformationType").props[0]
        if mapping not in (b"AllSame", b"ByPolygon") or child(layer, b"ReferenceInformationType").props[0] != b"IndexToDirect":
            raise ValueError("Unsupported FBX face material mapping")
        if mapping == b"AllSame":
            slots = np.full(len(ends), slots[0])
        if len(slots) != len(ends) or len(ends) == 0 or ends[-1] != len(indices):
            raise ValueError("Malformed FBX polygon or material map")
        if not set(slot_names) <= declared or min(slots) < 0 or max(slots) >= len(slot_names):
            raise ValueError("FBX collision material map differs from manifest")
        yield vertices, indices, starts, ends, slots, slot_names


def clip_z(points, height, keep_above):
    """Clip a planar face against a horizontal halfspace, retaining cut wall segments."""
    result = []
    prev = points[-1]
    for cur in points:
        left = prev[2] >= height if keep_above else prev[2] <= height
        right = cur[2] >= height if keep_above else cur[2] <= height
        if left != right:
            result.append(prev + (cur - prev) * ((height - prev[2]) / (cur[2] - prev[2])))
        if right:
            result.append(cur)
        prev = cur
    return np.asarray(result)
