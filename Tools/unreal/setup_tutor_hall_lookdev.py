"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_tutor_hall (Ronald Tutor Hall of Engineering — RTH, P1 Midground).

Visual Identity Brief ("一楼一气质" — AC Martin 2005 Contemporary USC Romanesque-Modern, 28.81 m peak):
  - P1 Midground landmark anchoring the SW/West Bloom Walk corridor approaching eQuad from McClintock Ave.
  - Daylight signature (refs rth_05, rth_03, rth_20):
      * Warm variegated USC terracotta red running-bond brick (`TutorRedBrick`, #AB5E43) paired with warm California
        buff sandstone horizontal slab fins, striped entry piers & belt courses (`TutorSandstone`, #D1BE9D).
      * Crisp cool warm-grey ashlar stone spandrel panels (`TutorGreySpandrel`, #ABA9A8) recessed beneath champagne
        anodized aluminum curtain-wall mullions (`TutorAluminumFrame`) and deep olive-charcoal punched window frames
        (`TutorDarkFrame`).
      * Five iconic matte off-white cylindrical lab exhaust chimneys (`TutorChimneyWhite`, #DCDEDB) rising above the
        banded brick+sandstone penthouse screen on the skyline.
      * Subtle cool green-grey low-E glazing (`TutorWindowGlass`, 5.40 m x 4.35 m RoomGrid, MaxDepthOffsetCm=0.0)
        contrasting with the warmer golden double-height North entry lobby & vertical stairwell slot (`TutorStairGlass`).
  - Nighttime identity anchor ("这栋楼夜里凭什么被认出来"):
      * Warm golden double-height North Bloom Walk lobby & full-height vertical stairwell slot glow (`TutorStairGlass`,
        Occupancy=0.88, NightRoomNits=19.0) + warm soffit fixture strips (`MI_WF_TutorEntryGlow`, DayNits=0.0).
      * Strictly 4 small downward 2900K soffit RectLights (`cast_shadows=False`, `M_WF_NightWashFunction`,
        `night_only=True`) under the cantilevered North Bloom Walk entry canopy & 5 sandstone entry steps.
      * ZERO upper-facade floodlights, ZERO neon, and WetResponse=0.24 on all vertical masonry walls.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_tutor_hall_lookdev.py",
        run_name="__main__",
    )["RESULT"]
"""

from __future__ import annotations

import importlib
import json
import math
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

ASSET_ID = "lm_tutor_hall"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_tutor_hall/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_tutor_hall/SM_LM_TutorHall"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/USC/Materials/EQuadDetail"

USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

# Local -> World ENU transform anchored from Data/City/normalized/equad/landmarks.json
ANCHOR_X = -115.362
ANCHOR_Y = -24.818
HEADING_DEG = 118.13

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _require(cond, msg: str):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _local_to_world(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
    rad = math.radians(90.0 - HEADING_DEG)
    ca, sa = math.cos(rad), math.sin(rad)
    wx = ANCHOR_X + lx * ca - ly * sa
    wy = ANCHOR_Y + lx * sa + ly * ca
    return (wx, wy, float(lz))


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
    names = (
        "M_Arch_InteriorRoomGrid",
        "M_Arch_PBRSurface",
        "M_Arch_TexturedPBR",
        "M_Arch_FixtureGlow",
    )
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


def ensure_tutor_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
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


def build_tutor_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    """Create/update all 11 MI_Arch_Tutor* + 1 MI_WF_TutorEntryGlow material instances."""
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    arch_specs = {
        # Warm variegated USC terracotta red running-bond brick (#AB5E43, rth_03 & rth_05)
        "TutorRedBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.06, 0.84, 0.76),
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
        # Warm California buff sandstone slab fins, piers, belt courses & entry wall (#D1BE9D, rth_05 & rth_20)
        "TutorSandstone": (
            m_tex,
            dict(
                BaseColorTint=(1.14, 1.11, 1.00),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=0.84,
                AOStrength=0.58,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["buff_sandstone"],
        ),
        # Cool warm-grey ashlar stone curtain-wall spandrel panels (#ABA9A8, rth_05)
        "TutorGreySpandrel": (
            m_tex,
            dict(
                BaseColorTint=(0.60, 0.62, 0.70),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.72,
                AOStrength=0.56,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["precast_concrete"],
        ),
        # Horizontal North Bloom Walk entry steps, landing & planter bench (WetResponse=0.70!)
        "TutorStepsStone": (
            m_tex,
            dict(
                BaseColorTint=(0.74, 0.68, 0.59),
                UVTileU=0.65,
                UVTileV=0.65,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.80,
                AOStrength=0.58,
                WetResponse=0.70,
                WetDarken=0.64,
            ),
            tex_sets["precast_concrete"],
        ),
        # Champagne anodized aluminum curtain-wall mullions, entry doors & handrails (rth_05 & rth_20)
        "TutorAluminumFrame": (
            m_pbr,
            dict(
                BaseColor=(0.56, 0.55, 0.50),
                Roughness=0.38,
                RoughnessVariation=0.05,
                Metallic=0.75,
                SurfaceType=1.0,
                TexScale=1.25,
                AlbedoVariation=0.025,
                NormalStrength=0.03,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.30,
            ),
            None,
        ),
        # Deep olive-charcoal anodized punched window frames & downlight trims (rth_03)
        "TutorDarkFrame": (
            m_pbr,
            dict(
                BaseColor=(0.045, 0.052, 0.044),
                Roughness=0.46,
                RoughnessVariation=0.05,
                Metallic=0.42,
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
        # 5 iconic matte off-white cylindrical lab exhaust skyline stacks (#DCDEDB, rth_05)
        "TutorChimneyWhite": (
            m_pbr,
            dict(
                BaseColor=(0.72, 0.74, 0.71),
                Roughness=0.58,
                RoughnessVariation=0.05,
                Metallic=0.08,
                SurfaceType=2.0,
                TexScale=0.90,
                AlbedoVariation=0.025,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.28,
            ),
            None,
        ),
        # Elastomeric flat roof membrane
        "TutorRoofMembrane": (
            m_pbr,
            dict(
                BaseColor=(0.48, 0.47, 0.44),
                Roughness=0.86,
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
        # Brushed satin bronze-steel 3D `RONALD TUTOR HALL` lettering (rth_20)
        "TutorMetalSign": (
            m_pbr,
            dict(
                BaseColor=(0.24, 0.21, 0.17),
                Roughness=0.36,
                RoughnessVariation=0.05,
                Metallic=0.72,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.03,
                NormalStrength=0.03,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.24,
            ),
            None,
        ),
        # Subtle cool green-grey low-E curtain-wall & punched window glazing (RoomGrid 5.40 x 4.35, MaxDepthOffsetCm=0.0)
        "TutorWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.045, 0.072, 0.064),
                MullionColor=(0.44, 0.45, 0.43),
                RoomWallTint=(0.64, 0.62, 0.56),
                WarmLightColor=(1.0, 0.84, 0.55),
                NeutralLightColor=(0.91, 0.95, 0.98),
                RoomWidth=5.40,
                RoomHeight=4.35,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.32,
                DayInteriorBoost=0.26,
                NightRoomNits=13.0,
                GlassRoughness=0.038,
                WetResponse=0.68,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # Warm golden North entry lobby & full-height vertical stairwell glass slot (rth_05 & rth_20)
        "TutorStairGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.062, 0.074, 0.058),
                MullionColor=(0.44, 0.45, 0.43),
                RoomWallTint=(0.74, 0.64, 0.46),
                WarmLightColor=(1.0, 0.78, 0.42),
                NeutralLightColor=(1.0, 0.85, 0.58),
                RoomWidth=5.40,
                RoomHeight=4.35,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.88,
                DayInteriorBoost=0.45,
                NightRoomNits=19.0,
                GlassRoughness=0.036,
                WetResponse=0.66,
                PanelTilt=0.010,
                RainStreakStrength=0.016,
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

    # Physical luminaire glow slot -> /Game/USC/Materials/EQuadDetail/MI_WF_TutorEntryGlow
    glow_mi = _get_or_create_mic(WF_FOLDER, "MI_WF_TutorEntryGlow", m_glow)
    _apply_params_and_save(
        glow_mi,
        m_glow,
        dict(
            LightColor=(1.0, 0.80, 0.48),
            DayNits=0.0,
            NightNits=55.0,
            RainNits=65.0,
            EdgeSoftness=0.16,
        ),
    )
    slot_to_mat["TutorEntryGlow"] = glow_mi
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
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_TutorHall: {sname}")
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
        sname = str(sm.material_slot_name)
        comp.set_material(idx, slot_to_mat[sname])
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


def build_tutor_arch_lights() -> dict:
    """Deploy strictly 4 small downward 2900K soffit lights under the North Bloom Walk entry canopy & steps.

    - 100% cast_shadows=False & night_only=True (`M_WF_NightWashFunction`) -> 0% lit in clear_afternoon.
    - ZERO upper-facade floodlights!
    """
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    specs = (
        # (name, pos_local, target_local, width_m, height_m, intensity_lm, attenuation_m, barn_door_deg)
        ("entry_portal_soffit", (-10.70, 15.30, 6.95), (-10.70, 15.30, 0.78), 3.40, 0.45, 2200.0, 8.5, 55.0),
        ("entry_steps_canopy",  (-10.70, 16.54, 8.95), (-10.70, 16.54, 0.20), 5.20, 0.80, 2600.0, 11.0, 55.0),
        ("sign_wall_canopy",    (-18.00, 16.54, 8.95), (-18.00, 16.10, 0.50), 5.60, 0.80, 2000.0, 11.0, 52.0),
        ("east_canopy_soffit",  (-3.20,  16.54, 8.95), (-3.20,  16.20, 0.50), 4.80, 0.80, 1600.0, 10.5, 52.0),
    )
    spawned = []
    for name, pos_l, tgt_l, w_m, h_m, lm, att_m, barn in specs:
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                name,
                pos_xyz=_local_to_world(*pos_l),
                target_xyz=_local_to_world(*tgt_l),
                width_m=w_m,
                height_m=h_m,
                intensity_lm=lm,
                color_k=2900.0,
                attenuation_m=att_m,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=barn,
            )
        )
    del spawned
    light_summary = arch_lighting.summarize_arch_lights(ASSET_ID)
    _require(light_summary["count"] == 4, f"Expected 4 Tutor lights, got {light_summary}")
    _require(not light_summary["missing_light_function"], f"Lights missing LightFunction: {light_summary}")
    light_summary["removed_old_arch_lights"] = removed
    return light_summary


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
    tex_sets, atlas_sync = ensure_tutor_textures()
    slot_to_mat = build_tutor_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_tutor_arch_lights()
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
