"""Check that the blockout's collision is the ride surface the generator describes.

Run in the editor with the district's blockout level open and no Play In Editor session:

    import runpy
    runpy.run_path(r"<repo>/Tools/unreal/check_ride_surface.py")["RESULT"]

`Tools/city/build_blockout.py` writes Data/City/build/<district>/ride_surface.json with sample
points [x, y, z, surface] in local metres. A ray is dropped onto the blockout mesh at each one.
The collision must be there, at that height: a missing kerb or ramp, a surface without collision
and paint that has collision all show up as samples that miss or land at the wrong height. The
report goes to Game/Saved/Setup/R-ride-surface.json.
"""

import json
import os
from pathlib import Path

import unreal

DISTRICT = globals().get("REVIEW_DISTRICT") or os.environ.get("HZD_DISTRICT", "wulin")
REPO = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
REPORT = REPO / "Game" / "Saved" / "Setup" / "R-ride-surface.json"
TOLERANCE_M = 0.02
BLOCKOUT_LABEL = f"blk_{DISTRICT}"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def to_unreal(x, y, z):
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def check():
    require(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world() is None, "Stop Play In Editor first")
    data = json.loads((REPO / "Data" / "City" / "build" / DISTRICT / "ride_surface.json").read_text(encoding="utf-8"))
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    ground = next((a for a in actors if a.get_actor_label() == BLOCKOUT_LABEL), None)
    del actors
    require(ground is not None, f"No actor labelled {BLOCKOUT_LABEL} in the open level")
    component = ground.static_mesh_component

    worst = {}
    counts = {}
    failures = []
    for x, y, z, surface in data["samples"]:
        hit = component.line_trace_component(to_unreal(x, y, z + 3.0), to_unreal(x, y, z - 3.0), True, False, False)
        measured = round(hit[0].z / 100.0, 4) if hit else None
        error = abs(measured - z) if measured is not None else None
        tally = counts.setdefault(surface, {"samples": 0, "failed": 0})
        tally["samples"] += 1
        if error is None or error > TOLERANCE_M:
            tally["failed"] += 1
            if len(failures) < 60:
                failures.append({"xy": [x, y], "surface": surface, "expected_m": z, "measured_m": measured})
        if error is not None and error > worst.get(surface, {"error_m": -1.0})["error_m"]:
            worst[surface] = {"error_m": round(error, 4), "xy": [x, y]}

    # Paint lies a few millimetres above the road and must not be felt by a wheel: a ray through a mark
    # has to pass through it and land on something else (the road under it, or a kerb that covers its end).
    meshes = json.loads((REPO / "Data" / "City" / "build" / DISTRICT / "blockout.json").read_text(encoding="utf-8"))["meshes"]
    tally = counts.setdefault("paint", {"samples": 0, "failed": 0})
    for name in ("mark_white", "mark_yellow"):
        vertices, triangles = meshes[name]["vertices"], meshes[name]["triangles"]
        for triangle in triangles[::max(1, len(triangles) // 300)]:
            x, y, z = (sum(vertices[i][axis] for i in triangle) / 3.0 for axis in range(3))
            hit = component.line_trace_component(to_unreal(x, y, z + 3.0), to_unreal(x, y, z - 3.0), True, False, False)
            measured = round(hit[0].z / 100.0, 4) if hit else None
            tally["samples"] += 1
            if measured is None or abs(measured - z) < 0.003:
                tally["failed"] += 1
                if len(failures) < 60:
                    failures.append({"xy": [round(x, 3), round(y, 3)], "surface": "paint", "paint_m": round(z, 4), "measured_m": measured})
    del meshes, component, ground

    failed = sum(t["failed"] for t in counts.values())
    return {
        "status": "passed" if failed == 0 else "failed", "district": DISTRICT, "tolerance_m": TOLERANCE_M,
        "samples": sum(t["samples"] for t in counts.values()), "failed": failed,
        "by_surface": counts, "worst_by_surface": worst, "first_failures": failures,
    }


def main():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    result = check()
    REPORT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


RESULT = main()
