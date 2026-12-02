"""Place street props in the open blockout level as instances, from the built placement lists.

Run inside the editor (MCP execute_python with runpy, or -run=pythonscript) after the prop meshes
have been imported with import_asset.py. Environment:
    USC_DISTRICT   district slug, default "equad"

Reads Data/City/build/<district>/blockout.json. Each kind of prop gets one AUSCPropField actor
(tag USC.Props) holding every placement as an instance, so re-running replaces the layout without
touching anything else. The kinds are the rule-made ones below plus whatever
Data/City/normalized/<district>/placements.json adds (blockout.json lists their manifests under
prop_assets); a prop field whose kind no longer exists is removed. Material slots whose name ends in "Glow" are given a material that lights
up with MPC_Weather.NightLights. Placement entries are [x, y, heading_deg], [x, y, heading_deg, scale] or
[x, y, heading_deg, scale, z_m] in project local metres; a heading is the compass direction the
prop's local +X faces, and z_m is the height of the prop's origin above the sidewalk level.
"""

import json
import os
import runpy
import sys
from pathlib import Path

import unreal

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)


REPO = Path(__file__).resolve().parents[2]
DISTRICT = os.environ.get("USC_DISTRICT", "equad")
MODULE = "/Script/USCViterbi."
TAG = "USC.Props"
MATERIALS = "/Game/USC/Materials"
MEL = unreal.MaterialEditingLibrary
# Placement list in blockout.json -> asset manifest.
KINDS = {
    "trees_a": "prop_tree_plane_a", "trees_b": "prop_tree_plane_b", "tree_pits": "prop_tree_pit",
    "street_lights": "prop_street_lamp", "plaza_lamps": "prop_plaza_lamp", "bus_shelters": "prop_bus_shelter",
    "bus_stop_signs": "prop_bus_stop_sign", "bins": "prop_bin_double", "signals": "prop_traffic_signal",
    "bollards": "prop_bollard", "flower_boxes": "prop_flower_box", "benches": "prop_bench",
}
# Leaves and light sources are not obstacles; trunks, posts and frames are.
NO_COLLISION_MARKERS = ("Foliage", "Glow", "Leaf", "Soil")
# Glow slot -> (luminance in nits at twilight EV100=6.3, lit by day as well).
# M_PropGlow scales night-only glow by MPC_Weather.NightEmissiveScale so rain_night stays balanced
# without blooming out. Signals stay lit day and night, dimmed slightly after dark.
GLOWS = {
    "LampGlow": (280.0, 0.0),
    "LampLensGlow": (280.0, 0.0),
    "PlazaGlow": (200.0, 0.0),
    "GlobeGlow": (180.0, 0.0),
    "LensGlow": (120.0, 0.0),
    "ShelterGlow": (26.0, 0.0),
    "CeilingGlow": (280.0, 0.0),
    "CanopyDownlightGlow": (120.0, 0.0),
    "InteriorWarmGlow": (75.0, 0.0),
    "WallGlow": (48.0, 0.0),
    "SignalGreenGlow": (420.0, 1.0),
    "SignalRedGlow": (0.0, 0.0),
    "SignalYellowGlow": (0.0, 0.0),
    # Landmark signage / media slots (calibrated to twilight EV100; scaled by NightEmissiveScale at night).
    "HallTitleGlow": (42.0, 0.0),
    "ACanopyGridGlow": (75.0, 0.0),
    "BTitleGlow": (52.0, 0.0),
    "CenterMediaGlow": (72.0, 0.0),
    "TheatreScreenGlow": (65.0, 0.0),
    "TheatreCanopyWashGlow": (60.0, 0.0),
    "HanglungTerraceGlow": (45.0, 0.0),
    "HanglungInteriorGlow": (42.0, 1.0, 1900.0),
    "ZhejiangTowerStripGlow": (30.0, 0.0),
    "ZhejiangPortalGlow": (55.0, 0.0),
    "FountainRimGlow": (45.0, 0.0),
    "FountainLampGlow": (55.0, 0.0),
    "GuodaCornerMediaGlow": (72.0, 0.0),
    "GuodaShopLightGlow": (42.0, 1.0, 2200.0),
    "GuodaRedLogoGlow": (28.0, 1.0, 1600.0),
    "DepartmentScreenGlow": (65.0, 0.0),
    "HotelDiskRimGlow": (75.0, 0.0),
    "HotelShaftSignGlow": (60.0, 0.0),
    "HotelCrownSignGlow": (75.0, 0.0),
    "KunheCrownGlow": (75.0, 0.0),
    "KunheSouthNameGlow": (60.0, 0.0),
}
DEFAULT_GLOW_NITS = 65.0


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def glow_material():
    path = f"{MATERIALS}/M_PropGlow"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        material = unreal.load_asset(path)
        MEL.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_PropGlow", MATERIALS, unreal.Material, unreal.MaterialFactoryNew())
    require(material, "Could not create M_PropGlow")

    def node(expression_class, x, y, **properties):
        expression = MEL.create_material_expression(material, expression_class, x, y)
        for key, value in properties.items():
            expression.set_editor_property(key, value)
        return expression

    def join(expression_class, x, y, a, b):
        expression = node(expression_class, x, y)
        MEL.connect_material_expressions(a, "", expression, "A")
        MEL.connect_material_expressions(b, "", expression, "B")
        return expression

    colour = node(unreal.MaterialExpressionVectorParameter, -900, -100, parameter_name="GlowColor",
                  default_value=unreal.LinearColor(1.0, 0.85, 0.65, 1.0))
    nits = node(unreal.MaterialExpressionScalarParameter, -900, 100, parameter_name="GlowNits", default_value=DEFAULT_GLOW_NITS)
    day_nits = node(unreal.MaterialExpressionScalarParameter, -900, 520, parameter_name="DayNits", default_value=0.0)
    always = node(unreal.MaterialExpressionScalarParameter, -900, 420, parameter_name="AlwaysOn", default_value=0.0)
    mpc = unreal.load_asset(f"{MATERIALS}/MPC_Weather")
    night = node(unreal.MaterialExpressionCollectionParameter, -900, 220)
    night.set_editor_property("collection", mpc)
    night.set_editor_property("parameter_name", "NightLights")
    scale = node(unreal.MaterialExpressionCollectionParameter, -900, 320)
    scale.set_editor_property("collection", mpc)
    scale.set_editor_property("parameter_name", "NightEmissiveScale")
    cu = node(
        unreal.MaterialExpressionCustom, -450, 140, description="PropGlowScale",
        code="float nl=saturate(NightLights); float ns=max(NightEmissiveScale,0.05); float nightOnly=GlowNits*nl*ns; float alwaysDay=(DayNits>0.01)?DayNits:GlowNits; float alwaysLit=lerp(alwaysDay,GlowNits*max(ns,0.35),nl); return GlowColor.rgb*lerp(nightOnly,alwaysLit,saturate(AlwaysOn));",
        output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    pins = []
    for pin_name in ("GlowColor", "GlowNits", "DayNits", "AlwaysOn", "NightLights", "NightEmissiveScale"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", pin_name)
        pins.append(pin)
    cu.set_editor_property("inputs", pins)
    for pin_name, expr in (("GlowColor", colour), ("GlowNits", nits), ("DayNits", day_nits), ("AlwaysOn", always), ("NightLights", night), ("NightEmissiveScale", scale)):
        MEL.connect_material_expressions(expr, "", cu, pin_name)
    MEL.connect_material_property(cu, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    # Unlit, a lens is a configurable fraction of its colour (0.12 dark lens default; ~0.78 for milk-white frosted globes).
    unlit_scale = node(unreal.MaterialExpressionScalarParameter, -450, -250, parameter_name="UnlitAlbedoScale", default_value=0.12)
    dim = join(unreal.MaterialExpressionMultiply, -250, -200, colour, unlit_scale)
    MEL.connect_material_property(dim, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.set_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    MEL.recompile_material(material)
    require(unreal.EditorAssetLibrary.save_loaded_asset(material, False), "Could not save M_PropGlow")
    return material


def glow_instance(slot, parent):
    name = "MI_Glow_" + slot["name"]
    path = f"{MATERIALS}/Props/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        instance = unreal.load_asset(path)
    else:
        instance = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, f"{MATERIALS}/Props", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        require(instance, f"Could not create {path}")
    MEL.set_material_instance_parent(instance, parent)
    r, g, b = slot["rgba"][:3]
    MEL.set_material_instance_vector_parameter_value(instance, "GlowColor", unreal.LinearColor(r, g, b, 1.0))
    cfg = GLOWS.get(slot["name"], (DEFAULT_GLOW_NITS, 0.0))
    nits, always_on = cfg[0], cfg[1]
    day_nits = cfg[2] if len(cfg) > 2 else 0.0
    MEL.set_material_instance_scalar_parameter_value(instance, "GlowNits", nits)
    MEL.set_material_instance_scalar_parameter_value(instance, "AlwaysOn", always_on)
    MEL.set_material_instance_scalar_parameter_value(instance, "DayNits", day_nits)
    MEL.update_material_instance(instance)
    require(unreal.EditorAssetLibrary.save_loaded_asset(instance, False), f"Could not save {path}")
    return instance


def set_collision(mesh, slots):
    """Posts, trunks and frames block the bike; the render triangles are simple enough to collide with."""
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    changed = False
    for section in range(mesh.get_num_sections(0)):
        name = slots[section]["name"] if section < len(slots) else ""
        wanted = not any(marker in name for marker in NO_COLLISION_MARKERS)
        if meshes.is_section_collision_enabled(mesh, 0, section) != wanted:
            meshes.enable_section_collision(mesh, wanted, 0, section)
            changed = True
    body = mesh.get_editor_property("body_setup")
    if body.get_editor_property("collision_trace_flag") != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        changed = True
    if changed:
        require(unreal.EditorAssetLibrary.save_loaded_asset(mesh, False), f"Could not save {mesh.get_name()}")


def _root_material_path(mat) -> str:
    cur = mat
    while isinstance(cur, unreal.MaterialInstance):
        cur = cur.parent
    return cur.get_path_name().split(".")[0] if cur else ""


def place(kind, manifest_path, placements, ground_z_cm, glow_parent, weather_prop_masters=None):
    asset = json.loads((REPO / manifest_path).read_text(encoding="utf-8"))
    slots = sorted(asset["material_slots"], key=lambda slot: slot["slot"])
    mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    mesh = unreal.load_asset(mesh_path)
    require(isinstance(mesh, unreal.StaticMesh), f"Import {mesh_path} first (import_asset.py with {manifest_path})")
    if asset["asset_id"].startswith(("lm_", "str_")):
        restore = runpy.run_path(str(Path(__file__).with_name("landmark_collision.py")))["restore_collision"]
        restore(mesh, asset)
        require(unreal.EditorAssetLibrary.save_loaded_asset(mesh, True), f"Could not save {mesh_path}")
    else:
        set_collision(mesh, slots)

    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    label = "props_" + asset["asset_id"]
    actor = next((a for a in editor.get_all_level_actors()
                  if a.get_actor_label() == label and unreal.Name(TAG) in a.get_editor_property("tags")), None)
    if actor is None:
        actor = editor.spawn_actor_from_class(unreal.load_class(None, MODULE + "USCPropField"), unreal.Vector(0, 0, 0))
        require(actor, f"Could not spawn {label}; is the game module built with USCPropField?")
        actor.set_actor_label(label)
        actor.set_editor_property("tags", [unreal.Name(TAG)])
        actor.set_editor_property("is_spatially_loaded", False)

    transforms = []
    for entry in placements:
        x, y, heading = entry[0], entry[1], entry[2]
        scale = entry[3] if len(entry) > 3 and isinstance(entry[3], (int, float)) else 1.0
        lift = 100.0 * entry[4] if len(entry) > 4 and isinstance(entry[4], (int, float)) else 0.0
        transforms.append(unreal.Transform(
            unreal.Vector(100.0 * x, -100.0 * y, ground_z_cm + lift), unreal.Rotator(0.0, 0.0, heading - 90.0),
            unreal.Vector(scale, scale, scale)))
    split = asset["ue"].get("split_translucency")
    if not split:
        actor.set_instances(mesh, transforms)
    component = actor.get_editor_property("instances")
    mesh_name = mesh.get_name()
    asset_id = asset["asset_id"]
    overrides = {}
    import setup_unified_weather_response as uwr
    for index, slot in enumerate(slots):
        if slot["name"].endswith("Glow"):
            wf_mat_path = f"{MATERIALS}/EQuadDetail/MI_WF_{slot['name']}"
            use_wf = unreal.EditorAssetLibrary.does_asset_exist(wf_mat_path)
            if use_wf and slot["name"] in ("GuodaCornerMediaGlow", "DepartmentScreenGlow") and not mesh_name.startswith("SM_WF_"):
                # M_WF_Screen expects normalized 0..1 UVs authored on SM_WF_* meshes, not metre-scaled SM_LM_* UVs.
                use_wf = False
            if use_wf:
                overrides[slot["name"]] = unreal.load_asset(wf_mat_path)
            else:
                overrides[slot["name"]] = glow_instance(slot, glow_parent)
        else:
            matched_arch = False
            for arch_mat_path in (
                f"{MATERIALS}/Arch/{asset_id}/MI_Arch_{slot['name']}",
                f"{MATERIALS}/Arch/{asset_id}/M_Arch_{slot['name']}",
            ):
                if unreal.EditorAssetLibrary.does_asset_exist(arch_mat_path):
                    overrides[slot["name"]] = unreal.load_asset(arch_mat_path)
                    matched_arch = True
                    break
            # CAL-02: Upgrade any raw FBXLegacyPhongSurfaceMaterial or stray local plain Material on props/veg/structures
            # to calibrated weather-aware M_Prop_WeatherSurface / M_Prop_WeatherFoliage / M_StructureGlazing instances!
            if not matched_arch and weather_prop_masters is not None and not asset_id.startswith("lm_"):
                cur_mat = mesh.get_material(index)
                root_path = _root_material_path(cur_mat)
                is_raw_fbx = "FBXLegacyPhongSurfaceMaterial" in root_path
                is_stray_local = (
                    root_path.startswith("/Game/USC/Assets/")
                    and "/structures/Materials/M_Structure" not in root_path
                    and "/PVE_Shared/" not in root_path
                )
                if is_raw_fbx or is_stray_local:
                    overrides[slot["name"]] = uwr.get_or_create_prop_weather_mi(
                        asset_id,
                        slot,
                        weather_prop_masters["surface_mat"],
                        weather_prop_masters["foliage_mat"],
                        weather_prop_masters["glazing_mat"],
                    )
    if split:
        refresh = runpy.run_path(str(Path(__file__).with_name("landmark_render_parts.py")))["refresh"]
        refresh(asset, rebuild=False, transforms=transforms, overrides=overrides)
    else:
        for index, slot in enumerate(slots):
            if slot["name"] in overrides:
                component.set_material(index, overrides[slot["name"]])

    # CAL-02 VSM Non-Nanite Queue Guard:
    # Any non-Nanite ISM using dynamic wind WPO (M_Prop_WeatherFoliage) MUST set WorldPositionOffsetDisableDistance
    # so distant city-wide placeholder trees/shrubs do not invalidate Virtual Shadow Map pages every frame!
    if not split:
        uses_wpo_foliage = False
        for index in range(component.get_num_materials()):
            m_root = _root_material_path(component.get_material(index))
            if m_root.endswith("/M_Prop_WeatherFoliage"):
                uses_wpo_foliage = True
                break
        if uses_wpo_foliage:
            low_markers = ("shrub", "hedge", "flower", "bed", "turf", "grass", "bamboo", "plant", "blossom", "ground")
            is_low_veg = any(mk in asset_id.lower() for mk in low_markers)
            wpo_disable_cm = 2500 if is_low_veg else 5500
            component.set_editor_property("world_position_offset_disable_distance", int(wpo_disable_cm))
        else:
            component.set_editor_property("world_position_offset_disable_distance", 0)

    count = actor.get_instance_count()
    del actor, component
    return {"mesh": mesh_path, "instances": count, "label": label,
            # _fine and _farcard are the far-card fields far_cards.py attaches to a landmark body; they live and
            # die with it, so they count as its labels (remove_stale deletes any USC.Props actor not listed)
            "labels": [label, label + "_glass", label + "_fine", label + "_farcard"] if split else [label]}


def remove_stale(labels):
    """Destroy prop fields left over from kinds that are no longer placed."""
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    stale = [a for a in editor.get_all_level_actors()
             if unreal.Name(TAG) in a.get_editor_property("tags") and a.get_actor_label() not in labels]
    names = [a.get_actor_label() for a in stale]
    for actor in stale:
        editor.destroy_actor(actor)
    del stale
    return names


def save():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    map_name = levels.get_current_level().get_package().get_name()
    utils = unreal.EditorLoadingAndSavingUtils
    prefixes = tuple(f"/Game/{folder}/{map_name[len('/Game/'):]}/" for folder in ("__ExternalActors__", "__ExternalObjects__"))
    packages = [p for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
                if p.get_name() == map_name or p.get_name().startswith(prefixes)
                or p.get_name().startswith(f"{MATERIALS}/Props/")]
    ok = utils.save_packages(packages, True) if packages else True
    del packages
    require(ok, "Could not save the street props")


def main():
    blockout = json.loads((REPO / "Data" / "City" / "build" / DISTRICT / "blockout.json").read_text(encoding="utf-8"))
    ground = 100.0 * blockout["levels_m"]["plaza_and_sidewalk"]
    glow_parent = glow_material()
    manifests = {kind: f"Art/Source/street/{asset_id}/asset.json" for kind, asset_id in KINDS.items()}
    manifests.update(blockout.get("prop_assets", {}))
    # Two kinds may share a mesh (rule-made and authored instances of the same prop): one field each.
    by_manifest = {}
    for kind, manifest in manifests.items():
        by_manifest.setdefault(manifest, []).extend(blockout["props"].get(kind, []))
    active_manifests = [
        (manifest, placements)
        for manifest, placements in by_manifest.items()
        if placements or (REPO / manifest).is_file()
    ]
    needs_prop_weather = any(
        not json.loads((REPO / manifest).read_text(encoding="utf-8"))["asset_id"].startswith("lm_")
        for manifest, _ in active_manifests
    )
    weather_prop_masters = None
    if needs_prop_weather:
        # Load or build CAL-02 weather-aware street prop & foliage masters
        eal = unreal.EditorAssetLibrary
        surface_mat = unreal.load_asset(f"{MATERIALS}/Props/M_Prop_WeatherSurface") if eal.does_asset_exist(f"{MATERIALS}/Props/M_Prop_WeatherSurface") else None
        foliage_mat = unreal.load_asset(f"{MATERIALS}/Props/M_Prop_WeatherFoliage") if eal.does_asset_exist(f"{MATERIALS}/Props/M_Prop_WeatherFoliage") else None
        glazing_mat = unreal.load_asset("/Game/USC/Assets/structures/Materials/M_StructureGlazing") if eal.does_asset_exist("/Game/USC/Assets/structures/Materials/M_StructureGlazing") else None
        if not (isinstance(surface_mat, unreal.Material) and isinstance(foliage_mat, unreal.Material)):
            import setup_unified_weather_response as uwr
            built = uwr.build_prop_weather_masters()
            surface_mat = built["surface_mat"]
            foliage_mat = built["foliage_mat"]
        weather_prop_masters = {
            "surface_mat": surface_mat,
            "foliage_mat": foliage_mat,
            "glazing_mat": glazing_mat,
        }
    result = {}
    for manifest, placements in active_manifests:
        kind = next(k for k, m in manifests.items() if m == manifest)
        result[kind] = place(kind, manifest, placements, ground, glow_parent, weather_prop_masters)
    removed = remove_stale({label for entry in result.values() for label in entry["labels"]})
    save()
    if removed:
        result["_removed"] = removed
    return result


RESULT = main()
