"""Check the imported calibration asset in L_Validation. Set HEIGHT_M to 3 or 4."""

import json
import math
import os
from pathlib import Path
import traceback

import unreal


REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "Art/Source/calibration/cal_axis/asset.json"
EVIDENCE = REPO / "Game/Saved/Setup"
MAP = "/Game/USC/Maps/L_Validation"
ENTITY_ID = "prop.val.cal-axis"
TOLERANCE_CM = 0.1


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def xyz(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def close_xyz(actual, expected, tolerance):
    return all(math.isclose(a, e, rel_tol=0, abs_tol=tolerance)
               for a, e in zip(actual, expected, strict=True))


def actor_state():
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).get_current_level()
    require(level.get_package().get_name() == MAP, f"Expected current level {MAP}")
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = [a for a in editor.get_all_level_actors()
              if a.get_class().get_path_name() == "/Script/USCViterbi.USCEntityActor"
              and str(a.get_editor_property("entity_id")) == ENTITY_ID]
    require(len(actors) == 1, f"Found {len(actors)} entity actors with ID {ENTITY_ID}")
    actor = actors[0]
    mesh = actor.get_editor_property("visual_mesh").get_editor_property("static_mesh")
    return {"path": actor.get_path_name(), "package": actor.get_package().get_name(),
            "entity_id": str(actor.get_editor_property("entity_id")),
            "mesh_path": mesh.get_path_name() if mesh else None}


def read_import_scales(mesh):
    data = mesh.get_editor_property("asset_import_data")
    if hasattr(data, "get_pipelines"):
        return {p.get_path_name(): float(p.get_editor_property("import_offset_uniform_scale"))
                for p in data.get_pipelines() if isinstance(p, unreal.InterchangeGenericAssetsPipeline)}
    return {data.get_class().get_path_name(): float(data.get_editor_property("import_uniform_scale"))}


def check(height, result):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ue = manifest["ue"]
    mesh_name = ue["asset_name"]
    path = f"{ue['content_path']}/{mesh_name}.{mesh_name}"
    mesh = unreal.load_asset(path)
    require(isinstance(mesh, unreal.StaticMesh), f"Expected a StaticMesh at {path}")
    result["mesh_path"] = mesh.get_path_name()
    result["actor"] = actor_state()

    box = mesh.get_bounding_box()
    low, high = xyz(box.min), xyz(box.max)
    result["asset_bounds_cm"] = {"min": low, "max": high,
                                  "size": [b - a for a, b in zip(low, high)]}
    sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    result["build_scale3d"] = xyz(sms.get_lod_build_settings(mesh, 0).get_editor_property("build_scale3d"))
    result["import_scales"] = read_import_scales(mesh)

    slots = mesh.get_editor_property("static_materials")
    groups = {}
    sections = result["lod0_sections"] = []
    for section in range(mesh.get_num_sections(0)):
        index = sms.get_lod_material_slot(mesh, 0, section)
        require(0 <= index < len(slots), f"Invalid material index {index} in section {section}")
        name = str(slots[index].get_editor_property("material_slot_name"))
        vertices, triangles, _, _, _ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, section)
        points = [xyz(v) for v in vertices]
        sections.append({"section": section, "slot": name, "vertex_count": len(points),
                         "triangle_count": len(triangles) // 3})
        require(points and len(triangles) >= 3, f"Empty render geometry in section {section}")
        groups.setdefault(name, []).extend(points)

    all_points = [v for points in groups.values() for v in points]
    require(all_points, "LOD0 contains no render vertices")
    render_min = [min(v[i] for v in all_points) for i in range(3)]
    render_max = [max(v[i] for v in all_points) for i in range(3)]
    result["render_bounds_cm"] = {"min": render_min, "max": render_max}
    height_cm = 100 * height
    expected_min, expected_max = [0, -200, 0], [100, 0, height_cm]
    result["tips_cm"] = tips = {}
    expected_tips = {"CalEast": [100, -8, 8], "CalNorth": [8, -200, 8],
                     "CalUp": [8, -8, height_cm]}
    for name, axis, sign in (("CalEast", 0, 1), ("CalNorth", 1, -1), ("CalUp", 2, 1)):
        require(name in groups, f"Missing direction marker material slot {name}")
        tips[name] = max(groups[name], key=lambda v: sign * v[axis])

    require(mesh.get_path_name() == path, f"Loaded asset path differs from {path}")
    require(close_xyz(result["asset_bounds_cm"]["size"], [100, 200, height_cm], TOLERANCE_CM),
            f"Unexpected asset dimensions: {result['asset_bounds_cm']}")
    for label, actual, expected in (("asset min", low, expected_min), ("asset max", high, expected_max),
                                    ("render min", render_min, expected_min), ("render max", render_max, expected_max)):
        require(close_xyz(actual, expected, TOLERANCE_CM), f"{label}: measured {actual}, expected {expected}")
    for name, expected in expected_tips.items():
        require(close_xyz(tips[name], expected, TOLERANCE_CM),
                f"{name}: measured {tips[name]}, expected {expected}")
    require(close_xyz(result["build_scale3d"], [1, 1, 1], 1e-6), "Mesh build scale differs from one")
    scales = result["import_scales"]
    require(scales and all(math.isclose(value, 1.0, rel_tol=0, abs_tol=1e-6)
                           for value in scales.values()), f"Import uniform scale not confirmed: {scales}")

    if height == 4:
        baseline = json.loads((EVIDENCE / "G-3m.json").read_text(encoding="utf-8"))
        require(baseline["status"] == "passed", "Missing passing 3 m baseline")
        require(result["mesh_path"] == baseline["mesh_path"], "Reimported asset path changed")
        actor = result["actor"]
        require(actor["mesh_path"] == baseline["mesh_path"], "Actor no longer references the calibration mesh")
        for field in ("path", "package", "entity_id"):
            require(actor[field] == baseline["actor"][field], f"Reimported actor {field} changed")


def main():
    height = int(globals().get("HEIGHT_M", os.environ.get("USC_CAL_HEIGHT_M", 3)))
    require(height in (3, 4), "Expected HEIGHT_M or USC_CAL_HEIGHT_M to be 3 or 4")
    report = EVIDENCE / f"G-{height}m.json"
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    result = {"stage": "G.3" if height == 3 else "G.6", "expected_height_m": height,
              "tolerance_cm": TOLERANCE_CM, "status": "failed"}
    try:
        check(height, result)
        result["status"] = "passed"
    except Exception:
        result["error"] = traceback.format_exc()
        raise
    finally:
        pending = report.with_suffix(".tmp")
        pending.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(report)
    unreal.log(f"Calibration {height} m passed. Evidence: {report}")


main()
