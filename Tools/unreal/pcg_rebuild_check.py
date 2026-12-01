"""In an editor coroutine, await runpy.run_path(path)["run"]()."""

import asyncio
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import unreal


REPORT = Path(__file__).resolve().parents[2] / "Game/Saved/Setup/H-rebuild.json"
MAP = "/Game/USC/Maps/L_Validation"
GRAPH = "/Game/USC/PCG/PCG_Val_AlongSpline"
ENTITY = "prop.val.pcg-landmark"
GENERATED_TAG = "PCG Generated Component"
SPACING = 1000.0
CM_TOLERANCE = 1.0
FIXED_SEED = 1771
TAG_METADATA_WARNING = ("One or more tag names contained invalid characters and were sanitized "
                        "when creating the corresponding attributes.")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def write_report(result):
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    temp = REPORT.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(REPORT)


def xyz(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def transform_row(transform):
    rotation = transform.rotation
    quaternion = [rotation.x, rotation.y, rotation.z, rotation.w]
    # A quaternion and its negative describe the same rotation.
    if next((v for v in reversed(quaternion) if abs(v) > 1e-9), 1) < 0:
        quaternion = [-v for v in quaternion]
    values = xyz(transform.translation) + quaternion + xyz(transform.scale3d)
    require(all(math.isfinite(v) for v in values), f"Nonfinite transform {values}")
    return [round(v, 6) or 0.0 for v in values]


def one(items, label):
    require(len(items) == 1, f"Expected one {label}, found {len(items)}")
    return items[0]


def tags(actor):
    return set(map(str, actor.get_editor_property("tags")))


def read_landmark(editor):
    actor = one([a for a in editor.get_all_level_actors()
                 if a.get_class().get_path_name() == "/Script/USCViterbi.USCEntityActor"
                 and str(a.get_editor_property("entity_id")) == ENTITY], ENTITY)
    require("USC.Manual" in tags(actor) and "PCG Generated Actor" not in tags(actor),
            "Landmark must be a manual, non-generated actor")
    center, extent = actor.get_actor_bounds(True)
    return {"entity_id": str(actor.get_editor_property("entity_id")), "path": actor.get_path_name(),
            "package": actor.get_package().get_name(), "transform": transform_row(actor.get_actor_transform()),
            "collision_center": xyz(center), "collision_extent": xyz(extent)}


def fixture(editor, result):
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).get_current_level()
    require(level.get_package().get_name() == MAP, f"Expected {MAP}")
    actors = editor.get_all_level_actors()
    host = one([a for a in actors if "USC.Val.PCG" in tags(a)], "USC.Val.PCG host")
    owner = one([a for a in actors if "USC.Val.Spline" in tags(a)], "USC.Val.Spline actor")
    spline = one(owner.get_components_by_class(unreal.SplineComponent), "input spline")
    pcg = one(host.get_components_by_class(unreal.PCGComponent), "host PCG component")
    require(pcg.get_graph() and pcg.get_graph().get_package().get_name() == GRAPH,
            f"Validation host must use {GRAPH}")
    require(not pcg.get_editor_property("is_component_partitioned"), "Expected unpartitioned fixture")
    require(not pcg.get_editor_property("regenerate_in_editor"), "Fixture must use explicit generation")
    require(pcg.get_editor_property("seed") == FIXED_SEED, f"Expected saved seed {FIXED_SEED}")
    world = unreal.SplineCoordinateSpace.WORLD
    start = xyz(spline.get_location_at_spline_point(0, world))
    end = xyz(spline.get_location_at_spline_point(spline.get_number_of_spline_points() - 1, world))
    length = float(spline.get_spline_length())
    result["fixture"] = {"host": host.get_path_name(), "graph": GRAPH, "spline": owner.get_path_name(),
                         "spline_start": start, "spline_end": end, "length_cm": length}
    require(math.dist(start, [0, 5000, 0]) <= CM_TOLERANCE and
            math.dist(end, [10000, 5000, 0]) <= CM_TOLERANCE and
            abs(length - 10000) <= CM_TOLERANCE, "Validation input must be a straight 100 m spline")
    return host, pcg


def generated_components(host):
    return host.get_components_by_tag(unreal.InstancedStaticMeshComponent, unreal.Name(GENERATED_TAG))


def snapshot(host, record):
    rows = []
    record["components"] = []
    for component in generated_components(host):
        count = component.get_instance_count()
        mesh = component.get_editor_property("static_mesh")
        record["components"].append({"path": component.get_path_name(), "count": count,
                                      "mesh": mesh.get_path_name() if mesh else None})
        if count:
            require(mesh and mesh.get_path_name() == "/Engine/BasicShapes/Cylinder.Cylinder",
                    "Expected the configured cylinder mesh on the generated pillar instances")
        for index in range(count):
            transform = component.get_instance_transform(index, world_space=True)
            require(transform is not None, f"Could not read instance {index} on {component}")
            row = transform_row(transform)
            require(all(abs(v) > 1e-6 for v in row[7:]), "Generated pillar has a zero scale axis")
            rows.append(row)
    rows.sort()
    payload = json.dumps(rows, allow_nan=False, separators=(",", ":")).encode("ascii")
    record.update(count=len(rows), sha256=hashlib.sha256(payload).hexdigest(), world_transforms=rows)
    return rows


def check_distribution(rows, landmark):
    require(rows, "No tagged generated ISM/HISM instances")
    center, extent = landmark["collision_center"], landmark["collision_extent"]
    require(extent[0] > 0 and extent[1] > 0, "Landmark collision footprint is empty")

    def inside(x, y):
        return abs(x - center[0]) <= extent[0] and abs(y - center[1]) <= extent[1]

    stations = []
    for x, y, *_ in rows:
        require(abs(y - 5000) <= CM_TOLERANCE and -CM_TOLERANCE <= x <= 10000 + CM_TOLERANCE,
                f"Instance off validation spline: ({x}, {y}) cm")
        require(not inside(x, y), f"Instance inside manual landmark at ({x}, {y}) cm")
        stations.append(x)
    stations.sort()
    require(stations[0] <= SPACING + CM_TOLERANCE and stations[-1] >= 10000 - SPACING - CM_TOLERANCE,
            f"Instances do not cover the spline: {stations}")
    skipped = []
    for a, b in zip(stations, stations[1:]):
        gap = b - a
        if abs(gap - SPACING) <= CM_TOLERANCE:
            continue
        middle = (a + b) / 2
        require(abs(gap - 2 * SPACING) <= CM_TOLERANCE and inside(middle, 5000),
                f"Unexpected interval {a} to {b} cm")
        skipped.append(middle)
    require(len(skipped) == 1, f"Expected one missing station inside the landmark, observed {skipped}")
    return skipped


async def wait_until(predicate, check_manual, stage):
    deadline = time.monotonic() + 25
    while not predicate():
        check_manual()
        require(time.monotonic() < deadline, f"Timed out waiting for {stage}")
        await asyncio.sleep(0.015)
    check_manual()


async def run():
    result = {"status": "running", "stage": "H.4", "steps": []}
    try:
        editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        pcg_editor = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
        host, pcg = fixture(editor, result)
        manual = result["landmark_before"] = read_landmark(editor)

        def check_manual():
            require(read_landmark(editor) == manual, "Manual landmark changed during PCG check")

        for phase, seed in (("baseline", FIXED_SEED), ("rebuild", FIXED_SEED),
                            ("changed_seed", FIXED_SEED + 1), ("restored_seed", FIXED_SEED)):
            step = {"phase": phase, "requested_seed": seed}
            result["steps"].append(step)
            write_report(result)
            if phase != "baseline":
                pcg.cleanup_local(True)
                await wait_until(lambda: not pcg.get_editor_property("generated") and
                                 sum(c.get_instance_count() for c in generated_components(host)) == 0,
                                 check_manual, "Cleanup")
                step["after_cleanup_count"] = 0
            if pcg.get_editor_property("seed") != seed:
                pcg.set_editor_property("seed", seed)
            step["seed"] = pcg.get_editor_property("seed")
            require(step["seed"] == seed, f"Could not apply seed {seed}")
            task = pcg_editor.execute_graph_instance(pcg)
            require(task is not None, "ExecuteGraphInstance returned no task")
            await wait_until(lambda: task.get_editor_property("is_complete"), check_manual, "Generate")
            step["execution_error"] = str(task.get_editor_property("error"))
            step["messages"] = [{"severity": str(msg.severity), "message": str(msg.message),
                                 "reporter": str(msg.reporter_node)} for msg in task.get_editor_property("value")]
            rows = snapshot(host, step)
            step["landmark"] = read_landmark(editor)
            # Dotted actor tags are required by the project. PCG can sanitize their
            # derived metadata names while selecting actors by the original tags.
            # Preserve this diagnostic and check its actual spatial effect below.
            unexpected = [m for m in step["messages"] if
                          m["severity"].lower() in ("error", "fatal") or
                          (m["severity"].lower() == "warning" and TAG_METADATA_WARNING not in m["message"])]
            require(not step["execution_error"] and not unexpected,
                    f"PCG diagnostics: {step['execution_error']} {unexpected}")
            step["excluded_stations_cm"] = check_distribution(rows, manual)
            check_manual()
            baseline_hash = result["steps"][0]["sha256"]
            if phase == "changed_seed":
                require(step["sha256"] != baseline_hash, "Changed seed produced identical transforms")
            else:
                require(step["sha256"] == baseline_hash, f"Transforms changed at {phase}")
        result["status"] = "passed"
        return {s["phase"]: {"instances": s["count"], "sha256": s["sha256"]} for s in result["steps"]}
    except BaseException:
        result["status"] = "failed"
        result["error"] = traceback.format_exc()
        raise
    finally:
        write_report(result)
