"""Create or refresh a district blockout level from built data and verify it.

Run inside the editor for Game/USCViterbi.uproject (MCP execute_python
with runpy, or UnrealEditor-Cmd -run=pythonscript). Environment:
    USC_DISTRICT   district slug, default "equad"

Inputs: the imported blockout mesh named by Art/Source/blockout/blk_<district>/asset.json
and Data/City/build/<district>/local.json. The level is /Game/USC/Maps/L_<District>_Blockout.
Re-running replaces only the actors this script owns (tag USC.Blockout).

The script keeps no reference to level actors or packages across load_level
(CONVENTIONS section 10).
"""

import json
import os
import runpy
import traceback
from pathlib import Path

import unreal


DISTRICT = os.environ.get("USC_DISTRICT", "equad")
REPO = Path(__file__).resolve().parents[2]
PROJECT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
MAP = f"/Game/USC/Maps/L_{DISTRICT.capitalize()}_Blockout"
MODULE = "/Script/USCViterbi."
TAG = "USC.Blockout"
REPORT = PROJECT / "Saved" / "Setup" / f"K-blockout-{DISTRICT}.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def to_unreal(x, y, z=0.0):
    """Project local metres (x east, y north, z up) to Unreal centimetres."""
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def enable_collision(mesh):
    runpy.run_path(str(Path(__file__).with_name("blockout_collision.py")))["enable_collision"](mesh)


def owned_actors():
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return [a for a in editor.get_all_level_actors() if unreal.Name(TAG) in a.get_editor_property("tags")]


def spawn(actor_class, location, label, rotation=None):
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = editor.spawn_actor_from_class(actor_class, location, rotation or unreal.Rotator(0, 0, 0))
    require(actor, f"Could not spawn {label}")
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    actor.set_editor_property("is_spatially_loaded", False)
    return actor


def spawn_marker(actor_class, location, entity_id):
    """An entity marker: it records where something is and must never be an obstacle."""
    actor = spawn(actor_class, location, entity_id)
    actor.set_editor_property("entity_id", unreal.Name(entity_id))
    actor.set_actor_enable_collision(False)
    return actor


def populate(asset, layers):
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in owned_actors():
        editor.destroy_actor(actor)

    mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    mesh = unreal.load_asset(mesh_path)
    require(isinstance(mesh, unreal.StaticMesh), f"Import {mesh_path} first")
    enable_collision(mesh)
    ground = spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), asset["asset_id"])
    ground.static_mesh_component.set_static_mesh(mesh)
    ground.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)

    # Weather-aware materials replace the flat imported ones on this actor only, so the
    # imported mesh keeps the slots its manifest describes. Build them with build_weather_materials.py.
    for index, slot in enumerate(sorted(asset["material_slots"], key=lambda s: s["slot"])):
        override = "/Game/USC/Materials/Blockout/MI_" + slot["name"]
        if unreal.EditorAssetLibrary.does_asset_exist(override):
            ground.static_mesh_component.set_material(index, unreal.load_asset(override))
    # Sun, sky, fog and exposure belong to Tools/unreal/setup_weather.py (tag USC.Weather).

    # A large plane just below the carriageway level, so the district does not float in a void
    # when seen from above or along a road that runs off its edge.
    far_ground = spawn(unreal.StaticMeshActor, to_unreal(0.0, 0.0, -0.25), "blockout_far_ground")
    far_ground.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane.Plane"))
    far_ground.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    # The engine plane is 1 m across; this makes it 20 km.
    far_ground.set_actor_scale3d(unreal.Vector(20000.0, 20000.0, 1.0))
    block_material = "/Game/USC/Materials/Blockout/MI_BlkAlley"
    if not unreal.EditorAssetLibrary.does_asset_exist(block_material):
        block_material = "/Game/USC/Materials/Blockout/MI_BlkSidewalk"
    if unreal.EditorAssetLibrary.does_asset_exist(block_material):
        far_ground.static_mesh_component.set_material(0, unreal.load_asset(block_material))

    entity_class = unreal.load_class(None, MODULE + "USCEntityActor")
    poi_class = unreal.load_class(None, MODULE + "USCPointOfInterest")
    require(entity_class and poi_class, "Missing native USC classes")
    for stop in layers["stops"]:
        spawn_marker(entity_class, to_unreal(*stop["xy"]), stop["id"])
    for entrance in layers["entrances"]:
        actor = spawn_marker(poi_class, to_unreal(*entrance["xy"]), entrance["id"])
        actor.set_editor_property("parent_entity_id", unreal.Name(entrance["parent_id"]))
        actor.set_editor_property("point_type", unreal.USCPointOfInterestType.ENTRANCE)
    for prop in layers["props"]:
        spawn_marker(entity_class, to_unreal(*prop["xy"]), prop["id"])

    # Start on the carriageway beside the first stop, facing north: the bike cannot climb a
    # full-height kerb, and the blockout has no dropped kerbs yet.
    start_stop = next(s for s in layers["stops"] if s["id"].endswith("equad-square-west.p1")) if DISTRICT == "equad" else layers["stops"][0]
    start_x = start_stop["xy"][0] + (11.0 if DISTRICT == "equad" else 0.0)
    spawn(unreal.PlayerStart, to_unreal(start_x, start_stop["xy"][1], 1.2), "blockout_player_start", unreal.Rotator(0, 0, -90))

    # Play in this level starts on the scooter.
    game_mode = unreal.load_class(None, MODULE + "USCGameMode")
    require(game_mode, "Missing native class USCGameMode; compile the game module first")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = world.get_world_settings()
    if settings.get_editor_property("default_game_mode") != game_mode:
        settings.set_editor_property("default_game_mode", game_mode)
    del world, settings


def save_all():
    """Save this map and every dirty external package that belongs to it.

    Destroying an actor leaves its external package dirty until it is saved,
    and the level cannot be reopened before that. Packages of other maps and
    assets are left alone.
    """
    utils = unreal.EditorLoadingAndSavingUtils
    prefixes = tuple(f"/Game/{folder}/{MAP[len('/Game/'):]}/" for folder in ("__ExternalActors__", "__ExternalObjects__"))
    packages = [p for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
                if p.get_name() == MAP or p.get_name().startswith(prefixes)]
    packages.append(unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).get_current_level().get_package())
    ok = utils.save_packages(packages, True)
    del packages
    require(ok, "Could not save the blockout level packages")


def trace_height(x, y, blockout_label):
    """Height in metres of the blockout surface under local (x, y), or None.

    Only the blockout mesh is asked, so the landmarks, trees and street props standing on it are not in the way.
    """
    ground = next(a for a in owned_actors() if a.get_actor_label() == blockout_label)
    hit = ground.static_mesh_component.line_trace_component(to_unreal(x, y, 500.0), to_unreal(x, y, -50.0), True, False, False)
    del ground
    if not hit:
        return None
    return round(hit[0].z / 100.0, 3)


def verify(asset, layers, geometry):
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    require(levels.get_current_level().get_package().get_name() == MAP, "Wrong map after reopen")
    actors = owned_actors()
    by_label = {a.get_actor_label(): a for a in actors}
    ground = by_label[asset["asset_id"]]
    origin, extent = ground.get_actor_bounds(False)
    size_m = [round(2 * extent.x / 100, 2), round(2 * extent.y / 100, 2), round(2 * extent.z / 100, 2)]
    expected = asset["dimensions_m"]
    # The height comes from this build's own vertices: the tallest massing changes when a landmark replaces it.
    require(abs(size_m[0] - expected["east"]) < 0.05 and abs(size_m[1] - expected["north"]) < 0.05
            and abs(size_m[2] - geometry["height_span_m"]) < 0.05, f"Unexpected blockout bounds {size_m}")
    ids = {}
    for actor in actors:
        class_name = actor.get_class().get_name()
        if class_name in ("USCEntityActor", "USCPointOfInterest"):
            location = actor.get_actor_location()
            ids[str(actor.get_editor_property("entity_id"))] = [round(location.x / 100, 3), round(-location.y / 100, 3)]
    wanted = {f["id"]: f["xy"] for name in ("stops", "entrances", "props") for f in layers[name]}
    require(ids.keys() == wanted.keys(), f"Entity actors differ from data: {ids.keys() ^ wanted.keys()}")
    require(all(abs(ids[k][0] - v[0]) < 0.01 and abs(ids[k][1] - v[1]) < 0.01 for k, v in wanted.items()),
            "An entity actor is not where the data puts it")

    levels_m = geometry["levels_m"]
    # A building replaced by a landmark model has no massing in the blockout, and no height here.
    tallest = max((b for b in geometry["buildings"] if "height_m" in b), key=lambda b: b["height_m"])
    footprint = next(b for b in layers["buildings"] if b["id"] == tallest["id"])
    cx = sum(p[0] for p in footprint["xy"][:-1]) / (len(footprint["xy"]) - 1)
    cy = sum(p[1] for p in footprint["xy"][:-1]) / (len(footprint["xy"]) - 1)
    probes = {
        # Off-centre: the origin itself is under the fountain's plinth, and the jets arc overhead on a ring.
        "fountain_water": [7.5, 2.0, trace_height(7.5, 2.0, asset["asset_id"]), levels_m["water"]],
        "plaza": [40.0, -40.0, trace_height(40.0, -40.0, asset["asset_id"]), levels_m["plaza_and_sidewalk"]],
        "tallest_roof:" + tallest["id"]: [round(cx, 1), round(cy, 1), trace_height(cx, cy, asset["asset_id"]), tallest["height_m"]],
    }
    for name, (x, y, measured, wanted_height) in probes.items():
        require(measured is not None and abs(measured - wanted_height) < 0.02,
                f"Probe {name} at ({x}, {y}) hit {measured} m, expected {wanted_height} m")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    game_mode = world.get_world_settings().get_editor_property("default_game_mode")
    del world
    require(game_mode and game_mode.get_name() == "USCGameMode", f"Unexpected game mode after reopen: {game_mode}")
    result = {
        "map": MAP, "reopened": True, "owned_actors": len(actors), "entity_actors": len(ids),
        "game_mode": game_mode.get_path_name(),
        "blockout_bounds_m": size_m, "probes_xy_measured_expected_m": probes,
    }
    del actors, by_label, ground
    return result


def setup():
    asset = json.loads((REPO / "Art" / "Source" / "blockout" / f"blk_{DISTRICT}" / "asset.json").read_text(encoding="utf-8"))
    build = REPO / "Data" / "City" / "build" / DISTRICT
    layers = json.loads((build / "local.json").read_text(encoding="utf-8"))["layers"]
    geometry = json.loads((build / "blockout.json").read_text(encoding="utf-8"))
    heights = [vertex[2] for mesh in geometry["meshes"].values() for vertex in mesh["vertices"]]
    geometry["height_span_m"] = round(max(heights) - min(heights), 3)
    del geometry["meshes"], heights

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        if levels.get_current_level().get_package().get_name() != MAP:
            require(levels.load_level(MAP), f"Could not open {MAP}")
    else:
        require(levels.new_level(MAP, True), f"Could not create {MAP}")
    require(levels.get_current_level().get_editor_property("use_external_actors"), "OFPA disabled")
    populate(asset, layers)
    save_all()
    require(levels.load_level(MAP), f"Could not reopen {MAP}")
    return verify(asset, layers, geometry)


def main():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = {"status": "passed", **setup()}
    except Exception:
        result = {"status": "failed", "map": MAP, "error": traceback.format_exc()}
        raise
    finally:
        temp = REPORT.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(REPORT)
    return result


RESULT = main()
