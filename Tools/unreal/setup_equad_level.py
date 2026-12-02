"""Create or refresh /Game/USC/Maps/L_EQuad with either the Phase 1 stand-ins or the Phase 2 blk_equad blockout.

Run inside the editor (MCP execute_python with runpy, or UnrealEditor-Cmd -ExecutePythonScript),
after import_asset.py (for blk_equad) and build_weather_materials.py. Then run setup_weather.py.

When /Game/USC/Assets/blockout/blk_equad/SM_BlkEQuad exists:
  - Removes Phase 1 USC.Temp stand-ins (temp_ground, temp_cal_axis, temp_player_start).
  - Replaces actors tagged USC.Blockout:
      blk_equad             imported SM_BlkEQuad with weather-aware MI_Blk* material overrides & collision
      blockout_far_ground   20 km plane at z = -0.25 m so the horizon never drops into void
      equad_player_start    hero west-plaza eye-level start (-51.5, 16.5, 1.6 m, heading 68 deg -> UE Yaw -22 deg)
  - Sets default game mode to USCGameMode (AUSCFlyPawn).

When SM_BlkEQuad does not yet exist, falls back to the Phase 1 temp_ground + cal_axis stand-ins.
The script keeps no reference to level actors across load_level (CONVENTIONS section 8).
"""

import json
import runpy
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
MAP = "/Game/USC/Maps/L_EQuad"
TAG_TEMP = "USC.Temp"
TAG_BLOCKOUT = "USC.Blockout"
BLK_MANIFEST = REPO / "Art" / "Source" / "blockout" / "blk_equad" / "asset.json"
GROUND_SIZE_M = 400.0
GROUND_PARENT = "/Game/USC/Materials/Blockout/M_BlkSurface"
GROUND_INSTANCE_FOLDER = "/Game/USC/Materials/Blockout"
GROUND_INSTANCE = "MI_TempGround"
CAL_MESH = "/Game/USC/Assets/calibration/cal_axis/SM_CalAxis"
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def to_unreal(x_m, y_m, z_m=0.0):
    """Local metres (east, north, up) to Unreal centimetres (CONVENTIONS 2.3)."""
    return unreal.Vector(100.0 * x_m, -100.0 * y_m, 100.0 * z_m)


def ground_material():
    parent = unreal.load_asset(GROUND_PARENT)
    require(parent, f"Missing {GROUND_PARENT}; run build_weather_materials.py first")
    path = f"{GROUND_INSTANCE_FOLDER}/{GROUND_INSTANCE}"
    if EAL.does_asset_exist(path):
        instance = unreal.load_asset(path)
    else:
        instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            GROUND_INSTANCE, GROUND_INSTANCE_FOLDER, unreal.MaterialInstanceConstant,
            unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(instance, parent)
    # Rich matte California campus park turf for the 20 km outer far-ground backdrop (zero beige concrete desert!)
    MEL.set_material_instance_vector_parameter_value(instance, "BaseColor", unreal.LinearColor(0.075, 0.105, 0.058, 1.0))
    for name, value in (("SurfaceKind", 4.0), ("TileX", 1.0), ("TileY", 0.0), ("DryRoughness", 0.92),
                        ("DampRoughness", 0.76), ("WetDarken", 0.62), ("Porosity", 0.85), ("WetResponse", 0.45)):
        MEL.set_material_instance_scalar_parameter_value(instance, name, value)
    MEL.update_material_instance(instance)
    require(EAL.save_loaded_asset(instance, False), f"Could not save {path}")
    return instance


def destroy_tagged(tag):
    # Ensure unloaded World Partition stand-ins (e.g. Phase 1 temp_ground / temp_cal_axis) are loaded first
    # so they cannot stay hidden in __ExternalActors__ and stream into PIE causing Z-fighting!
    if tag == TAG_TEMP:
        try:
            descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
            temp_guids = [
                d.guid for d in descs
                if str(d.label).startswith("temp_") or "CalAxis" in str(d.label) or "TempGround" in str(d.label)
            ]
            if temp_guids:
                unreal.WorldPartitionBlueprintLibrary.load_actors(temp_guids)
        except Exception:
            pass
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in list(editor.get_all_level_actors()):
        if unreal.Name(tag) in actor.get_editor_property("tags") or (
            tag == TAG_TEMP and str(actor.get_actor_label()).startswith("temp_")
        ):
            editor.destroy_actor(actor)
            removed += 1
    return removed


def spawn(actor_class, location, label, tag, rotation=None):
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = editor.spawn_actor_from_class(actor_class, location, rotation or unreal.Rotator(0, 0, 0))
    require(actor, f"Could not spawn {label}")
    actor.set_actor_label(label)
    actor.set_editor_property("tags", [unreal.Name(tag)])
    actor.set_editor_property("is_spatially_loaded", False)
    return actor


def ensure_game_mode():
    game_mode = unreal.load_class(None, "/Script/USCViterbi.USCGameMode")
    require(game_mode, "Missing native class USCGameMode; compile the game module first")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = world.get_world_settings()
    if settings.get_editor_property("default_game_mode") != game_mode:
        settings.set_editor_property("default_game_mode", game_mode)
    del world, settings


def populate_blockout(asset):
    destroy_tagged(TAG_TEMP)
    destroy_tagged(TAG_BLOCKOUT)

    mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    mesh = unreal.load_asset(mesh_path)
    require(isinstance(mesh, unreal.StaticMesh), f"Import {mesh_path} first")
    runpy.run_path(str(Path(__file__).with_name("blockout_collision.py")))["enable_collision"](mesh)

    blk = spawn(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), asset["asset_id"], TAG_BLOCKOUT)
    blk.static_mesh_component.set_static_mesh(mesh)
    blk.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)

    overrides_applied = []
    for index, slot in enumerate(sorted(asset["material_slots"], key=lambda s: s["slot"])):
        mat_path = "/Game/USC/Materials/Blockout/MI_" + slot["name"]
        if EAL.does_asset_exist(mat_path):
            blk.static_mesh_component.set_material(index, unreal.load_asset(mat_path))
            overrides_applied.append(mat_path)

    far_ground = spawn(unreal.StaticMeshActor, to_unreal(0.0, 0.0, -0.80), "blockout_far_ground", TAG_BLOCKOUT)
    far_ground.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane.Plane"))
    far_ground.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    far_ground.static_mesh_component.set_editor_property("cast_shadow", False)
    far_ground.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)
    far_ground.static_mesh_component.set_editor_property("visible_in_ray_tracing", False)
    far_ground.set_actor_scale3d(unreal.Vector(20000.0, 20000.0, 1.0))
    far_mat = "/Game/USC/Materials/Blockout/MI_BlkSidewalk"
    if EAL.does_asset_exist(far_mat):
        far_ground.static_mesh_component.set_material(0, unreal.load_asset(far_mat))

    # Hero west-plaza vantage (view.equad.hero-fountain-east): (-51.5, 16.5, 1.6), heading 68 deg -> UE Yaw -22 deg.
    spawn(unreal.PlayerStart, to_unreal(-51.5, 16.5, 1.6), "equad_player_start", TAG_BLOCKOUT, unreal.Rotator(0, 0, -22))
    ensure_game_mode()
    return {"mode": "blockout", "mesh": mesh_path, "materials_applied": len(overrides_applied)}


def populate_temp():
    destroy_tagged(TAG_TEMP)
    ground = spawn(unreal.StaticMeshActor, to_unreal(0, 0, 0), "temp_ground", TAG_TEMP)
    component = ground.static_mesh_component
    component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    component.set_material(0, ground_material())
    ground.set_actor_scale3d(unreal.Vector(GROUND_SIZE_M, GROUND_SIZE_M, 1.0))

    cal_mesh = unreal.load_asset(CAL_MESH)
    require(cal_mesh, f"Missing {CAL_MESH}; import the calibration piece first")
    cal = spawn(unreal.StaticMeshActor, to_unreal(0, 0, 0), "temp_cal_axis", TAG_TEMP)
    cal.static_mesh_component.set_static_mesh(cal_mesh)

    spawn(unreal.PlayerStart, to_unreal(-18.0, -18.0, 1.7), "temp_player_start", TAG_TEMP, unreal.Rotator(0, 0, -45))
    ensure_game_mode()
    return {"mode": "temp"}


def save_all():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    require(levels.save_current_level(), f"Could not save {MAP}")
    require(unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True), "Could not save dirty packages")


def main():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    created = False
    if EAL.does_asset_exist(MAP):
        if levels.get_current_level().get_package().get_name() != MAP:
            require(levels.load_level(MAP), f"Could not open {MAP}")
    else:
        require(levels.new_level(MAP, True), f"Could not create {MAP}")
        created = True
    level = levels.get_current_level()
    require(level.get_editor_property("use_external_actors"), "One File Per Actor is off in this level")
    del level

    if BLK_MANIFEST.is_file():
        asset = json.loads(BLK_MANIFEST.read_text(encoding="utf-8"))
        mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
        if EAL.does_asset_exist(mesh_path):
            info = populate_blockout(asset)
        else:
            info = populate_temp()
    else:
        info = populate_temp()

    save_all()
    return {"map": MAP, "created": created, **info}


RESULT = main()
