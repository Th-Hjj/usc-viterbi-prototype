"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_rapp_hall (Robert Glenn Rapp Engineering Research Building — RRB, P2 Horizon).

Visual Identity Brief ("一楼一气质" — 1957-1958 Smith, Powell & Morgridge 2-Story Academic Brick Wing, 10.0 m):
  - P2 East Background Horizon building framed straight through Vivian Hall's 7.62 m open ground breezeway from eQuad.
  - Warm USC terracotta running-bond red brick (`RappBrick`, #A85D46) with crisp light-buff sandstone/concrete
    cornice, mid-floor stringcourse & window sills/lintels (`RappBuffTrim`, #DED8CA) over a grounded concrete watertable
    plinth (`RappPlinthConcrete`), all calibrated with WetResponse=0.24 for matte-damp rain_night walls.
  - Inviting paired recessed office windows (`RappWindowGlass`, RoomWidth=3.60 m, RoomHeight=4.60 m, MaxDepthOffsetCm=0.0,
    MullionWidth=0.0, Occupancy=0.42, NightRoomNits=14.5) reading warmly straight through Vivian Hall's breezeway at night
    (matching 03_vivian_west_equad_twilight_2014.jpg).
  - ZERO exterior floodlights (strictly P2 background horizon discipline).

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_rapp_hall_lookdev.py",
        run_name="__main__",
    )["RESULT"]
"""

from __future__ import annotations

import importlib
import json
import runpy
import sys
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
TOOLS_UNREAL = Path(__file__).resolve().parent
if str(TOOLS_UNREAL) not in sys.path:
    sys.path.insert(0, str(TOOLS_UNREAL))

import arch_lighting  # noqa: E402
import lookdev_utils  # noqa: E402

importlib.reload(arch_lighting)
importlib.reload(lookdev_utils)

ASSET_ID = "lm_rapp_hall"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_rapp_hall/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_rapp_hall/SM_LM_RappHall"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _require(cond, msg: str):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_create_mic(folder: str, name: str, parent_mat: unreal.Material) -> unreal.MaterialInstanceConstant:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Failed to load/create MIC: {path}")
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.clear_all_material_instance_parameters(mi)
    return mi


def _apply_params_and_save(
    mi: unreal.MaterialInstanceConstant,
    parent_mat: unreal.Material,
    params: dict,
    textures: dict[str, unreal.Texture2D] | None = None,
) -> str:
    scalars = {str(n) for n in MEL.get_scalar_parameter_names(parent_mat)}
    vectors = {str(n) for n in MEL.get_vector_parameter_names(parent_mat)}
    tex_names = {str(n) for n in MEL.get_texture_parameter_names(parent_mat)}
    for k, v in params.items():
        if k in scalars:
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        elif k in vectors:
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
        else:
            raise KeyError(f"Unknown param {k} on parent {parent_mat.get_name()}")
    for tk, tv in (textures or {}).items():
        if tk not in tex_names:
            raise KeyError(f"Unknown texture param {tk} on parent {parent_mat.get_name()}")
        MEL.set_material_instance_texture_parameter_value(mi, tk, tv)
    MEL.update_material_instance(mi)
    _require(EAL.save_loaded_asset(mi, False), f"Failed to save {mi.get_path_name()}")
    return mi.get_path_name()


def ensure_arch_masters() -> dict[str, unreal.Material]:
    names = ("M_Arch_InteriorRoomGrid", "M_Arch_PBRSurface", "M_Arch_TexturedPBR")
    if not all(EAL.does_asset_exist(f"{ARCH_ROOT}/{n}") for n in names):
        runpy.run_path(str(TOOLS_UNREAL / "build_arch_materials.py"), run_name="__main__")
    masters = {}
    for n in names:
        m = unreal.load_asset(f"{ARCH_ROOT}/{n}")
        _require(isinstance(m, unreal.Material), f"Missing master material {ARCH_ROOT}/{n}")
        masters[n] = m
    return masters


def _load_shared_pbr_triplet(prefix: str) -> tuple[dict[str, unreal.Texture2D], list[dict]]:
    specs = (
        ("BaseColorMap", f"{prefix}_BaseColor", True, unreal.TextureCompressionSettings.TC_DEFAULT, unreal.TextureGroup.TEXTUREGROUP_WORLD),
        ("NormalMap", f"{prefix}_Normal", False, unreal.TextureCompressionSettings.TC_NORMALMAP, unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP),
        ("ORMMap", f"{prefix}_ORM", False, unreal.TextureCompressionSettings.TC_MASKS, unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR),
    )
    tex_map: dict[str, unreal.Texture2D] = {}
    entries: list[dict] = []
    expected_addr = unreal.TextureAddress.TA_WRAP

    for param_name, asset_name, is_srgb, comp, lod_grp in specs:
        asset_path = f"{SHARED_TEX_FOLDER}/{asset_name}"
        tex = unreal.load_asset(asset_path) if EAL.does_asset_exist(asset_path) else None
        if not isinstance(tex, unreal.Texture2D):
            png_path = USC_ARCH_PNG_DIR / f"{asset_name}.png"
            tex, info = lookdev_utils.ensure_texture_synced(
                png_path, SHARED_TEX_FOLDER, asset_name,
                srgb=is_srgb, compression=comp, lod_group=lod_grp, never_stream=True, clamp=False,
            )
            status = info.get("status", "imported")
        else:
            status = "reused_shared"

        changed = False
        if tex.get_editor_property("address_x") != expected_addr:
            tex.set_editor_property("address_x", expected_addr)
            changed = True
        if tex.get_editor_property("address_y") != expected_addr:
            tex.set_editor_property("address_y", expected_addr)
            changed = True
        if not tex.get_editor_property("never_stream"):
            tex.set_editor_property("never_stream", True)
            changed = True
        if param_name == "NormalMap" and tex.get_editor_property("flip_green_channel"):
            tex.set_editor_property("flip_green_channel", False)
            changed = True
        if changed:
            _require(EAL.save_loaded_asset(tex, False), f"Failed to persist flags on {asset_name}")

        tex_map[param_name] = tex
        entries.append({
            "asset": asset_path,
            "status": status,
            "address_x": str(tex.get_editor_property("address_x")),
            "address_y": str(tex.get_editor_property("address_y")),
            "never_stream": bool(tex.get_editor_property("never_stream")),
        })
    return tex_map, entries


def ensure_rapp_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
    sets: dict[str, dict[str, unreal.Texture2D]] = {}
    all_sync: list[dict] = []
    for key, prefix in (
        ("running_brick", "T_USC_RunningBrick"),
        ("buff_sandstone", "T_USC_BuffSandstone"),
        ("precast_concrete", "T_USC_PrecastConcrete"),
    ):
        tmap, entries = _load_shared_pbr_triplet(prefix)
        sets[key] = tmap
        all_sync.extend(entries)
    return sets, all_sync


def build_rapp_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_pbr = masters["M_Arch_PBRSurface"]

    arch_specs = {
        "RappBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.02, 0.84, 0.78),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.05,
                AOStrength=0.64,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["running_brick"],
        ),
        "RappBuffTrim": (
            m_tex,
            dict(
                BaseColorTint=(1.26, 1.38, 1.54),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=0.72,
                AOStrength=0.54,
                WetResponse=0.24,
                WetDarken=0.70,
            ),
            tex_sets["buff_sandstone"],
        ),
        "RappPlinthConcrete": (
            m_tex,
            dict(
                BaseColorTint=(0.82, 0.81, 0.79),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.74,
                AOStrength=0.58,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["precast_concrete"],
        ),
        "RappWindowFrame": (
            m_pbr,
            dict(
                BaseColor=(0.055, 0.050, 0.045),
                Roughness=0.40,
                RoughnessVariation=0.05,
                Metallic=0.48,
                SurfaceType=1.0,
                TexScale=1.10,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.30,
            ),
            None,
        ),
        "RappRoofCoping": (
            m_pbr,
            dict(
                BaseColor=(0.070, 0.064, 0.058),
                Roughness=0.44,
                RoughnessVariation=0.05,
                Metallic=0.52,
                SurfaceType=1.0,
                TexScale=1.10,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.30,
            ),
            None,
        ),
        "RappRoofMembrane": (
            m_pbr,
            dict(
                BaseColor=(0.24, 0.23, 0.22),
                Roughness=0.88,
                RoughnessVariation=0.07,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.45,
                AlbedoVariation=0.045,
                NormalStrength=0.09,
                JointSpacingU=2.40,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.70,
            ),
            None,
        ),
        # Warm inviting paired office windows reading straight through Vivian Hall's breezeway at night!
        "RappWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.038, 0.048, 0.058),
                MullionColor=(0.055, 0.050, 0.045),
                RoomWallTint=(0.68, 0.63, 0.54),
                WarmLightColor=(1.0, 0.80, 0.48),
                NeutralLightColor=(0.98, 0.90, 0.72),
                RoomWidth=3.60,
                RoomHeight=4.60,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.42,
                DayInteriorBoost=0.24,
                NightRoomNits=14.5,
                GlassRoughness=0.038,
                WetResponse=0.68,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
    }

    slot_to_mat: dict[str, unreal.MaterialInstanceConstant] = {}
    for slot_name, (parent, params, textures) in arch_specs.items():
        mi = _get_or_create_mic(ARCH_FOLDER, f"MI_Arch_{slot_name}", parent)
        _apply_params_and_save(mi, parent, params, textures=textures)
        slot_to_mat[slot_name] = mi
    return slot_to_mat


def bind_materials_to_mesh_and_actor(slot_to_mat: dict[str, unreal.MaterialInstanceConstant]) -> dict:
    mesh = unreal.load_asset(MESH_PATH)
    _require(isinstance(mesh, unreal.StaticMesh), f"Missing mesh {MESH_PATH}")
    asset = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    nanite_s = mesh.get_editor_property("nanite_settings")
    if (
        not nanite_s.enabled
        or nanite_s.fallback_percent_triangles != 1.0
        or nanite_s.fallback_relative_error != 0.0
    ):
        nanite_s.enabled = True
        nanite_s.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
        nanite_s.set_editor_property("fallback_percent_triangles", 1.0)
        nanite_s.set_editor_property("fallback_relative_error", 0.0)
        sm_sub.set_nanite_settings(mesh, nanite_s, apply_changes=True)

    supported = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
    bound_mesh = {}
    for idx, sm in enumerate(mesh.static_materials):
        sname = str(sm.material_slot_name)
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_RappHall: {sname}")
        mat = slot_to_mat[sname]
        _require(mat.get_blend_mode() in supported, f"Non-opaque material on Nanite body: {sname}")
        mesh.set_material(idx, mat)
        bound_mesh[sname] = mat.get_path_name()

    collision_res = runpy.run_path(str(TOOLS_UNREAL / "landmark_collision.py"))["restore_collision"](mesh, asset)
    _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {MESH_PATH}")

    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    prop_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == f"props_{ASSET_ID}"), None)
    del ea
    _require(prop_actor is not None, f"Missing level actor props_{ASSET_ID}")

    comp = prop_actor.get_editor_property("instances")
    comp.modify()
    comp.set_editor_property("override_materials", [])
    for idx, sm in enumerate(mesh.static_materials):
        comp.set_material(idx, slot_to_mat[str(sm.material_slot_name)])
    _require(
        unreal.EditorLoadingAndSavingUtils.save_packages([prop_actor.get_package()], True),
        f"Failed to save actor package for props_{ASSET_ID}",
    )
    del prop_actor, comp

    return {
        "mesh_slots": len(bound_mesh),
        "mesh_verts": mesh.get_num_vertices(0),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "has_valid_nanite_data": bool(mesh.has_valid_nanite_data()),
        "collision_sections": len(collision_res["sections"]),
        "bindings": bound_mesh,
    }


def save_dirty_level_and_assets() -> dict:
    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    le.save_current_level()
    utils = unreal.EditorLoadingAndSavingUtils
    dirty_all = list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
    saved_count = len(dirty_all)
    if dirty_all:
        names = [p.get_name() for p in dirty_all]
        ok = utils.save_packages(dirty_all, True)
        del dirty_all
        _require(ok, f"Failed to save dirty packages: {names}")
    remaining = [
        p.get_name()
        for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
    ]
    _require(not remaining, f"Dirty packages remained after save: {remaining}")
    return {"saved_packages": saved_count, "remaining_dirty": remaining}


def main() -> dict:
    masters = ensure_arch_masters()
    tex_sets, atlas_sync = ensure_rapp_textures()
    slot_to_mat = build_rapp_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    light_res = arch_lighting.summarize_arch_lights(ASSET_ID)
    light_res["removed_old_arch_lights"] = removed
    save_res = save_dirty_level_and_assets()
    out = {
        "asset_id": ASSET_ID,
        "arch_folder": ARCH_FOLDER,
        "atlas_sync": atlas_sync,
        "materials_bound": bind_res,
        "lighting": light_res,
        "save": save_res,
    }
    out["replay_receipt"] = lookdev_utils.write_replay_receipt(
        ASSET_ID,
        {"asset_id": ASSET_ID, "atlas_sync": atlas_sync, "lighting": light_res},
    )
    return out


if __name__ == "__main__":
    RESULT = main()
