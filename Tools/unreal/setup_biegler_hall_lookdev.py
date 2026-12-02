"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_biegler_hall (Philip S. Biegler Hall of Engineering).

USC eQuad Exemplar Technical Reference for `Tools/unreal/setup_<slug>_lookdev.py`:
  - Syncs 12 physically calibrated PBR textures via `lookdev_utils.ensure_texture_synced` (never_stream=True,
    enforcing TA_WRAP on all 9 tiling brick maps and TA_CLAMP on the 3 non-tiling USC Seal maps).
  - Upgrades all 19 material slots onto the UE 5.9 Next-Gen pipeline:
      * M_Arch_TexturedPBR      (Soldier / Running / Roman brick 1.60m seamless tiles + 0..1 Bronze USC Seal)
      * M_Arch_InteriorRoomGrid (4.5111m x 3.94m FacadeGrid-aligned 3D parallax offices, MullionWidth=0.0)
      * M_Arch_GlassClean       (Native Substrate single-sheet translucent portal glazing)
      * M_Arch_PBRSurface       (Streamline Moderne cream stucco, warm South tan spandrel, brushed champagne gold,
                                 olive-charcoal steel frames, dark bronze louvers, walnut doors, matte concrete)
      * M_Arch_FixtureGlow      (Calibrated physical emissive luminaires only; zero fake wall WashNits)
  - Deploys restrained USC academic MegaLights architectural lighting via `Tools/unreal/arch_lighting.py`
    (tagged `USC.ArchLight.lm_biegler_hall`):
      * Focal nighttime hero: warm 2850K lightwell grazing wash on lower West soldier brick
      * Symmetrical West white-wing bulkhead sconces + recessed open-balcony soffit warmth
      * Subtle SW Pylon base bullet uplights + warm visible South & North foyers + South walk sconces
      * Strictly ZERO Hangzhou hotel tower strips, neon, roof outline lighting, or NarrowComplex_IES rings.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_biegler_hall_lookdev.py",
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

ASSET_ID = "lm_biegler_hall"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_biegler_hall/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_biegler_hall/SM_LM_BieglerHall"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
LANDMARK_TEX_FOLDER = "/Game/USC/Assets/landmarks/lm_biegler_hall"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/USC/Materials/EQuadDetail"

USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"
BIEGLER_PNG_DIR = REPO / "Art/Source/landmarks/lm_biegler_hall"

# Local -> World ENU transform anchored from Data/City/normalized/equad/landmarks.json
ANCHOR_X = 5.472
ANCHOR_Y = 26.317
HEADING_DEG = 116.784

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
        "M_Arch_GlassClean",
        "M_Arch_InteriorRoom",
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


def _sync_pbr_triplet(
    png_dir: Path,
    prefix: str,
    dest_folder: str,
    *,
    tiling: bool,
) -> tuple[dict[str, unreal.Texture2D], list[dict]]:
    """Sync BaseColor, DirectX Normal, and linear ORM maps with strict address & streaming enforcement."""
    specs = (
        (
            "BaseColorMap",
            f"{prefix}_BaseColor",
            True,
            unreal.TextureCompressionSettings.TC_DEFAULT,
            unreal.TextureGroup.TEXTUREGROUP_WORLD,
        ),
        (
            "NormalMap",
            f"{prefix}_Normal",
            False,
            unreal.TextureCompressionSettings.TC_NORMALMAP,
            unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP,
        ),
        (
            "ORMMap",
            f"{prefix}_ORM",
            False,
            unreal.TextureCompressionSettings.TC_MASKS,
            unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR,
        ),
    )
    tex_map: dict[str, unreal.Texture2D] = {}
    sync_entries: list[dict] = []
    expected_addr = unreal.TextureAddress.TA_WRAP if tiling else unreal.TextureAddress.TA_CLAMP

    for param_name, asset_name, is_srgb, comp, lod_grp in specs:
        png_path = png_dir / f"{asset_name}.png"
        tex, info = lookdev_utils.ensure_texture_synced(
            png_path,
            dest_folder,
            asset_name,
            srgb=is_srgb,
            compression=comp,
            lod_group=lod_grp,
            never_stream=True,
            clamp=not tiling,
        )
        changed = False
        if tex.get_editor_property("address_x") != expected_addr:
            tex.set_editor_property("address_x", expected_addr)
            changed = True
        if tex.get_editor_property("address_y") != expected_addr:
            tex.set_editor_property("address_y", expected_addr)
            changed = True
        if param_name == "NormalMap" and tex.get_editor_property("flip_green_channel"):
            # make_usc_arch_textures.py outputs DirectX tangent-space normals (+Y down) natively for UE5.
            tex.set_editor_property("flip_green_channel", False)
            changed = True
        if changed:
            _require(EAL.save_loaded_asset(tex, False), f"Failed to save address/normal fix on {asset_name}")

        actual_x = tex.get_editor_property("address_x")
        actual_y = tex.get_editor_property("address_y")
        _require(
            actual_x == expected_addr and actual_y == expected_addr,
            f"Address mode mismatch on {asset_name}: got ({actual_x}, {actual_y}), expected {expected_addr}",
        )
        info["address_x"] = str(actual_x)
        info["address_y"] = str(actual_y)
        info["never_stream"] = bool(tex.get_editor_property("never_stream"))
        tex_map[param_name] = tex
        sync_entries.append(info)

    return tex_map, sync_entries


def ensure_biegler_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
    """Sync all 12 PBR textures (3 shared tiling brick sets + 1 non-tiling USC Seal medallion set)."""
    sets: dict[str, dict[str, unreal.Texture2D]] = {}
    all_sync: list[dict] = []

    for key, png_dir, prefix, dest_folder, tiling in (
        ("soldier_brick", USC_ARCH_PNG_DIR, "T_USC_SoldierBrick", SHARED_TEX_FOLDER, True),
        ("running_brick", USC_ARCH_PNG_DIR, "T_USC_RunningBrick", SHARED_TEX_FOLDER, True),
        ("roman_brick", USC_ARCH_PNG_DIR, "T_USC_RomanBrick", SHARED_TEX_FOLDER, True),
        ("usc_seal", BIEGLER_PNG_DIR, "T_Biegler_USCSeal", LANDMARK_TEX_FOLDER, False),
    ):
        tmap, entries = _sync_pbr_triplet(png_dir, prefix, dest_folder, tiling=tiling)
        sets[key] = tmap
        all_sync.extend(entries)

    return sets, all_sync


def build_biegler_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    """Create/update all 17 MI_Arch_Biegler* + 2 MI_WF_Biegler* material instances."""
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_glass = masters["M_Arch_GlassClean"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    # 17 non-glow slots -> /Game/USC/Materials/Arch/lm_biegler_hall/MI_Arch_<SlotName>
    # Format: slot_name -> (parent_mat, scalar/vector params, optional texture dict)
    arch_specs = {
        # --- 3 Distinct USC Masonry Systems (2048x2048 seamless 1.60m tiles -> UVTile = 1/1.60 = 0.625) ---
        "BieglerSoldierBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.0, 1.0, 1.0),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.05,
                AOStrength=0.65,
                WetResponse=0.22,
                WetDarken=0.68,
            ),
            tex_sets["soldier_brick"],
        ),
        "BieglerRunningBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.0, 1.0, 1.0),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.05,
                AOStrength=0.65,
                WetResponse=0.22,
                WetDarken=0.68,
            ),
            tex_sets["running_brick"],
        ),
        "BieglerRomanBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.0, 1.0, 1.0),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.10,
                AOStrength=0.68,
                WetResponse=0.80,
                WetDarken=0.62,
            ),
            tex_sets["roman_brick"],
        ),
        # --- Embossed Cast-Bronze USC Seal Medallion (1024x1024 non-tiling 0..1 medallion UV) ---
        "BieglerUSCSeal": (
            m_tex,
            dict(
                BaseColorTint=(1.0, 1.0, 1.0),
                UVTileU=1.0,
                UVTileV=1.0,
                RoughnessScale=1.0,
                MetallicScale=1.0,
                NormalIntensity=1.15,
                AOStrength=0.75,
                WetResponse=0.65,
                WetDarken=0.72,
            ),
            tex_sets["usc_seal"],
        ),
        # --- 3D Ray-Box Parallax Offices Aligned Strictly to 9-Bay x 4-Story FacadeGrid (4.5111m x 3.94m) ---
        "BieglerWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.048, 0.074, 0.102),
                MullionColor=(0.08, 0.09, 0.08),
                RoomWallTint=(0.64, 0.58, 0.50),
                WarmLightColor=(1.0, 0.78, 0.46),
                NeutralLightColor=(0.94, 0.92, 0.88),
                RoomWidth=4.5111,
                RoomHeight=3.94,
                RoomDepth=4.5,
                MullionWidth=0.0,
                Occupancy=0.36,
                DayInteriorBoost=0.28,
                NightRoomNits=28.0,
                GlassRoughness=0.045,
                WetResponse=0.72,
                PanelTilt=0.012,
                RainStreakStrength=0.020,
                # Strictly 0.0: BieglerWindowGlass sits 3 cm ahead of the solid backing wall; nonzero PDO Z-culls lit rooms up close!
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # --- Native Substrate Single-Sheet Clear Glazing for South & North Entry Foyer Doors ---
        "BieglerClearGlass": (
            m_glass,
            dict(
                GlassTint=(0.82, 0.90, 0.90),
                GlassThicknessCm=1.0,
                OpacityMin=0.07,
                OpacityMax=0.30,
                Roughness=0.032,
                WetResponse=0.70,
                WaveStrength=0.0025,
                RainStreakStrength=0.018,
            ),
            None,
        ),
        # --- Pure Physical PBR Architectural Surfaces (ZERO fake WashNits!) ---
        "BieglerWhiteStucco": (
            m_pbr,
            dict(
                BaseColor=(0.58, 0.56, 0.52),
                Roughness=0.78,
                RoughnessVariation=0.07,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.75,
                AlbedoVariation=0.035,
                NormalStrength=0.10,
                JointSpacingU=2.40,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.65,
            ),
            None,
        ),
        "BieglerTanSpandrel": (
            m_pbr,
            dict(
                BaseColor=(0.52, 0.46, 0.37),
                Roughness=0.80,
                RoughnessVariation=0.07,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.80,
                AlbedoVariation=0.045,
                NormalStrength=0.12,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.68,
            ),
            None,
        ),
        "BieglerGoldLettering": (
            m_pbr,
            dict(
                BaseColor=(0.88, 0.72, 0.42),
                Roughness=0.40,
                RoughnessVariation=0.05,
                Metallic=0.68,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.04,
                NormalStrength=0.08,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.18,
            ),
            None,
        ),
        "BieglerWindowFrame": (
            m_pbr,
            dict(
                BaseColor=(0.11, 0.12, 0.11),
                Roughness=0.44,
                RoughnessVariation=0.06,
                Metallic=0.40,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.035,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.60,
            ),
            None,
        ),
        "BieglerLouverDark": (
            m_pbr,
            dict(
                BaseColor=(0.05, 0.045, 0.04),
                Roughness=0.45,
                RoughnessVariation=0.06,
                Metallic=0.42,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.03,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.60,
            ),
            None,
        ),
        "BieglerRailWhite": (
            m_pbr,
            dict(
                BaseColor=(0.72, 0.71, 0.68),
                Roughness=0.42,
                RoughnessVariation=0.05,
                Metallic=0.25,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.025,
                NormalStrength=0.03,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.55,
            ),
            None,
        ),
        "BieglerWoodDoor": (
            m_pbr,
            dict(
                BaseColor=(0.065, 0.036, 0.018),
                Roughness=0.48,
                RoughnessVariation=0.08,
                Metallic=0.0,
                SurfaceType=0.0,
                TexScale=1.20,
                AlbedoVariation=0.06,
                NormalStrength=0.09,
                JointSpacingU=1.60,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.55,
            ),
            None,
        ),
        "BieglerStepsConcrete": (
            m_pbr,
            dict(
                BaseColor=(0.46, 0.44, 0.41),
                Roughness=0.76,
                RoughnessVariation=0.09,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.90,
                AlbedoVariation=0.055,
                NormalStrength=0.14,
                JointSpacingU=1.50,
                JointSpacingV=1.50,
                JointWidth=0.004,
                JointDarken=0.12,
                WetResponse=0.80,
            ),
            None,
        ),
        "BieglerRoofMembrane": (
            m_pbr,
            dict(
                BaseColor=(0.28, 0.27, 0.25),
                Roughness=0.88,
                RoughnessVariation=0.07,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.45,
                AlbedoVariation=0.05,
                NormalStrength=0.10,
                JointSpacingU=2.40,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.82,
            ),
            None,
        ),
        "BieglerFoyerWall": (
            m_pbr,
            dict(
                BaseColor=(0.68, 0.64, 0.57),
                Roughness=0.78,
                RoughnessVariation=0.06,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.80,
                AlbedoVariation=0.03,
                NormalStrength=0.06,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.0,
                UseShelterMask=0.0,
            ),
            None,
        ),
        "BieglerPlanterSoil": (
            m_pbr,
            dict(
                BaseColor=(0.065, 0.050, 0.036),
                Roughness=0.94,
                RoughnessVariation=0.05,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=2.00,
                AlbedoVariation=0.10,
                NormalStrength=0.25,
                JointSpacingU=1.00,
                JointSpacingV=1.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.85,
            ),
            None,
        ),
    }

    slot_to_mat: dict[str, unreal.MaterialInstanceConstant] = {}
    for slot_name, (parent, params, textures) in arch_specs.items():
        mi = _get_or_create_mic(ARCH_FOLDER, f"MI_Arch_{slot_name}", parent)
        _apply_params_and_save(mi, parent, params, textures=textures)
        slot_to_mat[slot_name] = mi

    # 2 dedicated physical luminaire glow slots -> /Game/USC/Materials/EQuadDetail/MI_WF_<SlotName>
    # Note: M_Arch_FixtureGlow scales NightNits/RainNits by MPC_Weather.NightEmissiveScale (1.0 dusk, 0.31 rain_night).
    fixture_specs = {
        "BieglerSconceGlow": dict(
            LightColor=(1.0, 0.78, 0.46),
            DayNits=0.0,      # Strictly OFF in daylight (zero daytime exterior luminaire leak!)
            NightNits=38.0,   # Warm inviting sconce/lightwell lens at dusk (EV100=7.1)
            RainNits=44.0,    # * 0.31 = 13.6 nits effective at rain_night (EV100=4.4)
            EdgeSoftness=0.16,
        ),
        "BieglerFoyerCeilingGlow": dict(
            LightColor=(1.0, 0.84, 0.58),
            DayNits=280.0,    # Subtle shaded interior ceiling troffer readability in daytime (EV100=13.3)
            NightNits=28.0,   # Soft warm academic vestibule & balcony soffit diffuser at dusk
            RainNits=34.0,    # * 0.31 = 10.5 nits effective at rain_night
            EdgeSoftness=0.14,
        ),
    }
    for slot_name, params in fixture_specs.items():
        mi = _get_or_create_mic(WF_FOLDER, f"MI_WF_{slot_name}", m_glow)
        _apply_params_and_save(mi, m_glow, params)
        slot_to_mat[slot_name] = mi

    return slot_to_mat


def bind_materials_to_mesh_and_actor(slot_to_mat: dict[str, unreal.MaterialInstanceConstant]) -> dict:
    mesh = unreal.load_asset(MESH_PATH)
    _require(isinstance(mesh, unreal.StaticMesh), f"Missing mesh {MESH_PATH}")

    nanite_s = mesh.get_editor_property("nanite_settings")
    if not nanite_s.enabled:
        nanite_s.enabled = True
        mesh.set_editor_property("nanite_settings", nanite_s)

    bound_mesh = {}
    for idx, sm in enumerate(mesh.static_materials):
        sname = str(sm.material_slot_name)
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_BieglerHall: {sname}")
        mat = slot_to_mat[sname]
        mesh.set_material(idx, mat)
        bound_mesh[sname] = mat.get_path_name()
    _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {MESH_PATH}")

    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    prop_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == f"props_{ASSET_ID}"), None)
    del ea
    _require(prop_actor is not None, f"Missing level actor props_{ASSET_ID}; run setup_street_props.py first")

    asset = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    render = runpy.run_path(str(TOOLS_UNREAL / "landmark_render_parts.py"))["refresh"](
        asset, rebuild=False, overrides=slot_to_mat
    )
    del prop_actor

    return {
        "mesh_slots": len(bound_mesh),
        "render_parts": render,
        "mesh_verts": mesh.get_num_vertices(0),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "bindings": bound_mesh,
    }


def build_biegler_arch_lights() -> dict:
    """Deploy restrained USC academic MegaLights architectural lighting for Biegler Hall + SW Pylon.

    Nighttime identity anchor ("这栋楼夜里凭什么被认出来"):
      Warm 2850K lightwell grazing wash rising up the lower 3-4 m of the West vertical soldier-brick wall,
      framed by symmetrical white-wing bulkhead sconces and soft recessed glow inside the 3-level open balcony.
    """
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    spawned = []

    # 1. West Sunken Lightwell Linear Grazing Wash (3 wide overlapping RectLights, attenuation_m=18.0 m past full 15.4 m wall!)
    #    Centered across the full hero brick width (Y in [-2.85, +4.68]) with open barn doors (82 deg) and physically calibrated
    #    for true PIE EV100=4.4..5.2 so soldier brick glows rich architectural terracotta with ZERO mid-wall cutoff!
    for idx, ly in enumerate((-1.55, 0.65, 2.85), 1):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"west_lightwell_{idx:02d}",
                pos_xyz=_local_to_world(-26.35, ly, 0.28),
                target_xyz=_local_to_world(-25.29, ly, 6.80),
                width_m=2.40,
                height_m=0.36,
                intensity_lm=1300.0,
                color_k=2800.0,
                attenuation_m=18.0,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=82.0,
            )
        )

    # 1b. Broad Upper Hero-Wall Softbox Wash (symmetrically centered at Y=+0.915 so beveled satin champagne-gold
    #     `USC / Viterbi / School of Engineering` gleams heroically at night with ZERO harsh brick hotspot!)
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "west_hero_upper_sheen",
            pos_xyz=_local_to_world(-28.80, 0.915, 9.60),
            target_xyz=_local_to_world(-25.29, 0.915, 10.80),
            width_m=7.80,
            height_m=2.80,
            intensity_lm=4800.0,
            color_k=3200.0,
            attenuation_m=16.0,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=74.0,
        )
    )

    # 2. Symmetrical West White-Wing Bulkhead Sconce Accents (Photos 01, 02, 09)
    for tag, wx_wall, wy in (("north", -20.85, 6.55), ("south", -21.25, -6.10)):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"west_wing_sconce_{tag}",
                pos_xyz=_local_to_world(wx_wall - 0.34, wy, 2.58),
                target_xyz=_local_to_world(wx_wall, wy, 1.70),
                ies=None,
                intensity_lm=1100.0,
                color_k=2850.0,
                attenuation_m=5.8,
                outer_cone_deg=72.0,
                source_radius_cm=14.0,
                night_only=True,
                cast_shadows=False,
            )
        )

    # 3. Recessed Open 3-Level West Balcony Soffit Downlights + SW Exterior Stair Accent (Photos 08 & 09!)
    #    Positioned 0.48 m below ceiling slabs with clean tight cones & cast_shadows=False so ZERO light or RT shadow bleeds through the brick blade!
    balcony_downlights = (
        ("top_s", -23.05, -0.85, 14.80, 5.4),
        ("top_n", -23.05, 2.65, 14.80, 5.4),
        ("lvl2", -23.05, 0.90, 9.95, 5.2),
        ("lvl1", -23.05, 0.90, 6.02, 5.2),
    )
    for tag, lx, ly, z_src, atten in balcony_downlights:
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"west_balcony_soffit_{tag}",
                pos_xyz=_local_to_world(lx, ly, z_src),
                target_xyz=_local_to_world(lx, ly, z_src - 3.60),
                ies=None,
                intensity_lm=1350.0,
                color_k=2900.0,
                attenuation_m=atten,
                outer_cone_deg=54.0,
                source_radius_cm=12.0,
                night_only=True,
                cast_shadows=False,
            )
        )
    spawned.append(
        arch_lighting.add_ies_wall_washer(
            ASSET_ID,
            "west_ext_stair",
            pos_xyz=_local_to_world(-23.55, -3.45, 2.40),
            target_xyz=_local_to_world(-23.55, -4.75, 0.15),
            ies=None,
            intensity_lm=950.0,
            color_k=2850.0,
            attenuation_m=5.6,
            outer_cone_deg=60.0,
            source_radius_cm=14.0,
            night_only=True,
            cast_shadows=False,
        )
    )

    # 4. SW Ventilation & USC-Seal Pylon Base Bullet Uplights (4 clean tight uplights aimed strictly onto Pylon faces -> zero spill onto Biegler wall!)
    pylon_bullets = (
        ("pylon_w_sw", (-28.32, -6.95, 0.24), (-27.75, -6.70, 6.20)),
        ("pylon_w_nw", (-28.32, -4.75, 0.24), (-27.75, -5.00, 6.20)),
        ("pylon_s_sw", (-27.25, -8.02, 0.24), (-27.00, -7.45, 6.20)),
        ("pylon_s_se", (-25.05, -8.02, 0.24), (-25.30, -7.45, 6.20)),
    )
    for name, src_l, dst_l in pylon_bullets:
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                name,
                pos_xyz=_local_to_world(*src_l),
                target_xyz=_local_to_world(*dst_l),
                ies=None,
                intensity_lm=720.0,
                color_k=2900.0,
                attenuation_m=7.4,
                outer_cone_deg=42.0,
                source_radius_cm=14.0,
                night_only=True,
                cast_shadows=False,
            )
        )

    # 5. South `BIEGLER HALL` Main Portal Interior Foyer Fill + Porch Arrival Downlight
    #    Note: M_WF_InteriorLightFunction scales dusk by 0.11 and rain_night by 0.11*0.31=0.0341.
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "south_foyer",
            pos_xyz=_local_to_world(0.10, -7.20, 4.10),
            target_xyz=_local_to_world(0.10, -6.20, 1.40),
            width_m=2.4,
            height_m=1.2,
            intensity_lm=22000.0,
            color_k=3000.0,
            attenuation_m=9.0,
            cast_shadows=False,
        )
    )
    spawned.append(
        arch_lighting.add_ies_wall_washer(
            ASSET_ID,
            "south_porch_arrival",
            pos_xyz=_local_to_world(0.10, -8.92, 4.42),
            target_xyz=_local_to_world(0.10, -8.92, 0.80),
            ies="canopy_star",
            intensity_lm=1600.0,
            color_k=2900.0,
            attenuation_m=7.0,
            outer_cone_deg=64.0,
            source_radius_cm=14.0,
            night_only=True,
            cast_shadows=False,
        )
    )

    # 6. North `920 Downey Way` Portal Interior Foyer Fill
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "north_foyer",
            pos_xyz=_local_to_world(0.10, 6.45, 4.10),
            target_xyz=_local_to_world(0.10, 5.55, 1.40),
            width_m=2.2,
            height_m=1.1,
            intensity_lm=14000.0,
            color_k=3000.0,
            attenuation_m=8.5,
            cast_shadows=False,
        )
    )

    # 7. South eQuad Walkway Sconces (matching physical sconce hoods at X = -19.65, -2.55, +2.75)
    for idx, sx in enumerate((-19.65, -2.55, 2.75), 1):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"south_walk_sconce_{idx:02d}",
                pos_xyz=_local_to_world(sx, -9.62, 2.88),
                target_xyz=_local_to_world(sx, -9.33, 1.55),
                ies=None,
                intensity_lm=1100.0,
                color_k=2850.0,
                attenuation_m=5.8,
                outer_cone_deg=70.0,
                source_radius_cm=14.0,
                night_only=True,
                cast_shadows=False,
            )
        )

    del spawned
    light_summary = arch_lighting.summarize_arch_lights(ASSET_ID)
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
    tex_sets, atlas_sync = ensure_biegler_textures()
    slot_to_mat = build_biegler_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_biegler_arch_lights()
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
        {
            "asset_id": ASSET_ID,
            "atlas_sync": atlas_sync,
            "lighting": light_res,
        },
    )
    return out


if __name__ == "__main__":
    RESULT = main()
