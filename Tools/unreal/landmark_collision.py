"""Restore imported section collision and verify the final placed landmark in the editor world."""
import hashlib
import json
import math
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
NO_COLLISION_MARKERS = ("Foliage", "Glow", "Leaf", "Soil")


class WorldCollisionFailure(RuntimeError):
    def __init__(self, report):
        self.report = report
        failed = [r for r in report["world_probes"] if not r["passed"]]
        super().__init__(f"{report['asset_id']} failed {len(failed)}/{len(report['world_probes'])} "
                         f"world collision probes: {failed[:12]}")


def sections(mesh, asset, restore):
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    declared = {s["name"] for s in asset["material_slots"]}
    slots = mesh.get_editor_property("static_materials")
    report = []
    for i in range(mesh.get_num_sections(0)):
        slot = editor.get_lod_material_slot(mesh, 0, i)
        if not 0 <= slot < len(slots):
            raise RuntimeError(f"Invalid material index {slot} on {mesh.get_name()} section {i}")
        name = str(slots[slot].get_editor_property("material_slot_name"))
        if name not in declared:
            raise RuntimeError(f"Unexpected material slot {name} on {mesh.get_name()}")
        wanted = not any(marker in name for marker in NO_COLLISION_MARKERS)
        if restore and editor.is_section_collision_enabled(mesh, 0, i) != wanted:
            editor.enable_section_collision(mesh, wanted, 0, i)
        if editor.is_section_collision_enabled(mesh, 0, i) != wanted:
            raise RuntimeError(f"Collision does not match {mesh.get_name()}.{name} section {i}")
        report.append({"section": i, "slot": name, "collision": wanted})
    if not report:
        raise RuntimeError(f"No LOD0 collision sections on {mesh.get_name()}")
    body = mesh.get_editor_property("body_setup")
    flag = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    if restore and body.get_editor_property("collision_trace_flag") != flag:
        body.modify()
        body.set_editor_property("collision_trace_flag", flag)
    if body.get_editor_property("collision_trace_flag") != flag:
        raise RuntimeError(f"Collision complexity does not match {mesh.get_name()}")
    return {"complex_as_simple": True, "sections": report}


def restore_collision(mesh, asset):
    """Apply collision by actual section-to-slot mapping. Caller owns package saving."""
    return sections(mesh, asset, True)


def _point(transform, local):
    return unreal.MathLibrary.transform_location(
        transform, unreal.Vector(100*local[0], -100*local[1], 100*local[2]))


def _trace(world, start, end, radius=0., half_height=0.):
    args = [unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, False]
    if half_height > 0:
        hit = unreal.SystemLibrary.capsule_trace_single(world, start, end, radius, half_height, *args)
    elif radius > 0:
        hit = unreal.SystemLibrary.sphere_trace_single(world, start, end, radius, *args)
    else:
        hit = unreal.SystemLibrary.line_trace_single(world, start, end, *args)
    if hit is None:
        return None
    component = next((v for v in hit.to_tuple() if isinstance(v, unreal.PrimitiveComponent)), None)
    if not component:
        raise RuntimeError("World trace hit a surface but did not return its collision component")
    return component


def _require_pose(transform, row, sidewalk_z):
    zoom = row[3] if len(row) > 3 else 1.
    z = sidewalk_z + (row[4] if len(row) > 4 else 0.)
    angle = math.radians(90-row[2])
    for x, y, h in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)):
        expected = (row[0]+zoom*(x*math.cos(angle)-y*math.sin(angle)),
                    row[1]+zoom*(x*math.sin(angle)+y*math.cos(angle)), z+zoom*h)
        point = _point(transform, (x, y, h))
        if math.dist(expected, (point.x/100, -point.y/100, point.z/100)) > .02:
            raise RuntimeError(f"Placed transform differs from generated placement {row}: {point}")


def verify_placed(asset, district):
    """Check real component flags and world visibility sweeps using the same simple-query channel as the bike."""
    aid = asset["asset_id"]
    folder = REPO / "Data/City/build" / district
    plan = json.loads((folder / "landmark_clearance" / (aid + ".json")).read_text(encoding="utf-8"))
    block_path = folder / "blockout.json"
    block = json.loads(block_path.read_text(encoding="utf-8"))
    manifest = REPO / block["prop_assets"][aid]
    if (plan["asset_id"], plan["district"]) != (aid, district) or asset != json.loads(manifest.read_text(encoding="utf-8")):
        raise RuntimeError(f"Wrong collision probe plan for {aid} in {district}")
    for field, path in (("blockout_sha256", block_path), ("fbx_sha256", REPO / asset["export"]["file"]),
                        ("manifest_sha256", manifest)):
        if plan[field] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise RuntimeError(f"Stale probe plan for {path}. Rerun check_asset_clearance.py")
    registry = REPO / "Data/City/normalized" / district / "landmark_collision.json"
    if plan.get("probes_sha256") != (hashlib.sha256(registry.read_bytes()).hexdigest() if registry.exists() else None):
        raise RuntimeError(f"Stale registered passage probes for {aid}. Rerun check_asset_clearance.py")
    subsystem = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    if subsystem.get_game_world():
        raise RuntimeError("Stop PIE before verifying placed collision")
    world = subsystem.get_editor_world()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    label = "props_" + aid
    if not any(a.get_actor_label() == "blk_" + district for a in actors):
        raise RuntimeError(f"Open the generated level for {district}")
    split = bool(asset["ue"].get("split_translucency"))
    base = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    expected = [(label, base + "_Opaque"), (label+"_glass", base+"_Glass")] if split else [(label, base)]
    components, meshes = {}, {}
    for actor_label, path in expected:
        found = [a for a in actors if a.get_actor_label() == actor_label]
        if len(found) != 1:
            raise RuntimeError(f"Expected one placed {actor_label}, found {len(found)}")
        comp = found[0].get_editor_property("instances")
        mesh = comp.get_editor_property("static_mesh")
        if not mesh or mesh.get_outermost().get_name() != path or comp.get_instance_count() != len(plan["instances"]):
            raise RuntimeError(f"Mesh or instance count differs for {actor_label}")
        meshes[actor_label] = sections(mesh, asset, False)
        components[actor_label] = comp
    results = []
    for row in plan["instances"]:
        i = row["instance"]
        for comp in components.values():
            _require_pose(comp.get_instance_transform(i, world_space=True), row["placement"],
                          block["levels_m"]["plaza_and_sidewalk"])
        transform = components[label].get_instance_transform(i, world_space=True)
        for probe in row["probes"]:
            a, b = _point(transform, probe["from"]), _point(transform, probe["to"])
            name = probe.get("name", probe.get("slot", ""))
            if probe["test"] == "solid":
                slot = probe.get("slot")
                expected_parts = [components[k] for k,v in meshes.items()
                                  if not slot or any(s["slot"] == slot and s["collision"] for s in v["sections"])]
                hit = _trace(world, a, b)
                if hit not in expected_parts:
                    hit = _trace(world, b, a)
                passed = hit is not None and hit in expected_parts
            elif probe["test"] == "clear":
                radius = probe.get("radius_m", 0. if name == "under_deck" else .10)
                hit = _trace(world, a, b, radius*100, probe.get("half_height_m", 0.)*100)
                passed = hit is None
            else:
                raise ValueError(f"Unknown collision probe type {probe['test']}")
            actor_label = hit.get_owner().get_actor_label() if hit else None
            result = {"instance": i, "test": probe["test"], "name": name,
                      "world_hit": actor_label, "passed": passed}
            if not passed:
                result.update(enu_from_m=[a.x/100, -a.y/100, a.z/100],
                              enu_to_m=[b.x/100, -b.y/100, b.z/100])
            results.append(result)
    failed = [r for r in results if not r["passed"]]
    report = {"asset_id": aid, "district": district, "status": "failed" if not results or failed else "passed",
              "map": world.get_path_name(), "offline_clearance_status": plan["status"],
              "components": meshes, "world_probes": results}
    if report["status"] != "passed":
        raise WorldCollisionFailure(report)
    return report
