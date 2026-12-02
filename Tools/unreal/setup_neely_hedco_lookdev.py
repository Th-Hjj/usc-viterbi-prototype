"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_neely_hedco (1982 HEDCO + 1958 Neely PCE).

Visual Identity Brief ("一楼一气质" — Dual-Era South eQuad Engineering Landmark, 69.65 m wide):
  - P0 South Hero framing the Epstein Family Engineering Plaza (eQuad) south edge across from Biegler Hall, cleanly
    partitioned at the u = -33.1 dark-bronze vertical expansion reveal (local X = -14.02) into two distinct eras:
  - West/NW Wing — 1982 HEDCO Chemical Engineering (HED, Samuel E. Lunden):
      * Monumental notched warm USC terracotta-red running-bond brick corner towers (`HedcoRedBrick`, rising 15.85 m)
        framing crisp warm-ivory precast concrete fascia beams (`HedcoCreamConcrete`).
      * Signature 5 horizontal brushed silver-champagne anodized aluminum sun-shading louver blades per floor
        (`HedcoAluminumLouver`, metallic satin sheen) floating over deeply recessed dark-bronze ribbon windows
        (`HedcoBronzeFrame` + warm-bronze-tinted `HedcoWindowGlass`, exact 2.49 m x 4.32 m grid, MaxDepthOffsetCm=0.0).
      * Deeply recessed NW & North corner glass lobby behind crystal-clear single-sheet `NeelyHedcoClearGlass`,
        revealing warm travertine walls (`NeelyHedcoLobbyWall`), American walnut reception counter & acoustic vertical
        slats (`NeelyHedcoLobbyWood`), and recessed ceiling troffers (`NeelyHedcoLobbyGlow`).
  - East/SE Wing — 1958 Jerry & Nancy Neely Petroleum Engineering (PCE, Smith, Powell & Morgridge):
      * Clean 9-bay Mid-Century sandblasted weathered warm-cream precast concrete structural frame & 2.02 m deep shaded
        North ground colonnade (`PceCreamConcrete`, subtly cooler/more weathered than 1982 HEDCO cream fascia).
      * Iconic silver-anodized 5x4 multi-pane aluminum windows (`PceAluminumFrame` + clear-neutral `PceWindowGlass`,
        exact 4.3733 m x 4.24 m grid, MaxDepthOffsetCm=0.0), cantilevered North portal canopy (`NEELY PETROLEUM &
        CHEMICAL ENGINEERING`) with crystal-clear foyer glazing, 3-story open West exterior concrete stairwell beside
        the HEDCO–PCE seam, SE 5-panel milky frosted glass stair shaft (`PceFrostedStairGlass`) over `923` entry, and
        the anchoring 16.92 m East End deeper kiln-baked red-brick stair tower (`PceTowerBrick`) facing Vivian Hall.
  - Nighttime identity anchor ("这栋楼夜里凭什么被认出来"):
      * Strictly ZERO upper-story exterior floodlights, ZERO neon, and ZERO wall-painted WashNits.
      * Ground arrival rhythm: continuous even warm 2850K linear soffit glow along all 9 shaded PCE North colonnade
        bays, warm 3000K clear-glass beacons at BOTH the HEDCO NW corner lobby and PCE North main foyer (readable day
        and night via `M_WF_InteriorLightFunction`), crisp architectural glow inside the 3-story open West stairwell at
        the HEDCO–PCE seam, and tight downward fascia grazing on `NEELY PETROLEUM & CHEMICAL ENGINEERING` and
        `HEDCO CHEMICAL ENGINEERING`.
      * Strictly `cast_shadows=False` and 100% bound LightFunctions on ALL `USC.ArchLight.lm_neely_hedco` lights.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_neely_hedco_lookdev.py",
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

ASSET_ID = "lm_neely_hedco"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_neely_hedco/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_neely_hedco/SM_LM_NeelyHedco"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/USC/Materials/EQuadDetail"

USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

# Local -> World ENU transform anchored from Data/City/normalized/equad/landmarks.json
ANCHOR_X = -30.548
ANCHOR_Y = -16.631
HEADING_DEG = 118.0

# Key PCE North colonnade constants matching Tools/blender/neely_hedco_facade.py
X_PCE_BAY_START = -6.36
X_PCE_BAY_END = 33.00
PCE_NUM_BAYS = 9
PCE_BAY_W = (X_PCE_BAY_END - X_PCE_BAY_START) / PCE_NUM_BAYS  # 4.373333 m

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


def _load_shared_pbr_triplet(prefix: str) -> tuple[dict[str, unreal.Texture2D], list[dict]]:
    """Load & verify already-synced 2048x2048 shared USC PBR maps (TA_WRAP, never_stream=True, zero re-generation)."""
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
    entries: list[dict] = []
    expected_addr = unreal.TextureAddress.TA_WRAP

    for param_name, asset_name, is_srgb, comp, lod_grp in specs:
        asset_path = f"{SHARED_TEX_FOLDER}/{asset_name}"
        tex = unreal.load_asset(asset_path) if EAL.does_asset_exist(asset_path) else None
        if not isinstance(tex, unreal.Texture2D):
            png_path = USC_ARCH_PNG_DIR / f"{asset_name}.png"
            tex, info = lookdev_utils.ensure_texture_synced(
                png_path,
                SHARED_TEX_FOLDER,
                asset_name,
                srgb=is_srgb,
                compression=comp,
                lod_group=lod_grp,
                never_stream=True,
                clamp=False,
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
            _require(EAL.save_loaded_asset(tex, False), f"Failed to persist texture flags on {asset_name}")

        actual_x = tex.get_editor_property("address_x")
        actual_y = tex.get_editor_property("address_y")
        _require(
            actual_x == expected_addr and actual_y == expected_addr,
            f"Address mode mismatch on {asset_name}: got ({actual_x}, {actual_y}), expected {expected_addr}",
        )
        _require(bool(tex.get_editor_property("never_stream")), f"never_stream=False on {asset_name}")
        tex_map[param_name] = tex
        entries.append(
            {
                "asset": asset_path,
                "status": status,
                "address_x": str(actual_x),
                "address_y": str(actual_y),
                "never_stream": True,
            }
        )

    return tex_map, entries


def ensure_neely_hedco_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
    """Bind the shared USC Campus PBR texture sets from /Game/USC/Materials/Arch/SharedTextures/."""
    sets: dict[str, dict[str, unreal.Texture2D]] = {}
    all_sync: list[dict] = []

    for key, prefix in (
        ("running_brick", "T_USC_RunningBrick"),
        ("dark_brick", "T_USC_DarkBrick"),
        ("precast_concrete", "T_USC_PrecastConcrete"),
    ):
        tmap, entries = _load_shared_pbr_triplet(prefix)
        sets[key] = tmap
        all_sync.extend(entries)

    return sets, all_sync


def build_neely_hedco_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    """Create/update all 17 MI_Arch_* + 2 MI_WF_* material instances for lm_neely_hedco."""
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_glass = masters["M_Arch_GlassClean"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    # 17 non-glow slots -> /Game/USC/Materials/Arch/lm_neely_hedco/MI_Arch_<SlotName>
    arch_specs = {
        # --- 1982 HEDCO West Wing: Warm USC Terracotta Running-Bond Brick (Photos 06, 07, 08) ---
        # Bright warm terracotta clay with crisp pale mortar; WetResponse=0.24 guarantees zero rain_night wall glare!
        "HedcoRedBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.06, 0.99, 0.94),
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
        # --- 1982 HEDCO West Wing: Crisp Warm-Ivory Precast Concrete Fascia Beams & Spandrels (Photos 06, 08) ---
        # Slightly brighter/warmer ivory than 1958 PCE concrete so the two eras read distinctly across the bronze seam!
        "HedcoCreamConcrete": (
            m_tex,
            dict(
                BaseColorTint=(1.10, 1.07, 1.01),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=0.62,
                AOStrength=0.52,
                WetResponse=0.24,
                WetDarken=0.70,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- 1982 HEDCO Signature 5 Horizontal Brushed-Aluminum Sun-Shading Louver Blades (Photos 06, 07, 08) ---
        # Crisp warm silver-anodized satin aluminum catching LA sun & sky specular boldly over shaded ribbon windows!
        "HedcoAluminumLouver": (
            m_pbr,
            dict(
                BaseColor=(0.76, 0.75, 0.72),
                Roughness=0.38,
                RoughnessVariation=0.05,
                Metallic=0.78,
                SurfaceType=1.0,
                TexScale=1.40,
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
        # --- 1982 HEDCO Dark Architectural Bronze Window Mullions, Storefront, Coping & Seam Reveal ---
        "HedcoBronzeFrame": (
            m_pbr,
            dict(
                BaseColor=(0.052, 0.044, 0.038),
                Roughness=0.38,
                RoughnessVariation=0.05,
                Metallic=0.58,
                SurfaceType=1.0,
                TexScale=1.10,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.32,
            ),
            None,
        ),
        # --- 1982 HEDCO Ribbon Window Glass (M_Arch_InteriorRoomGrid: 2.49 m x 4.32 m, MaxDepthOffsetCm=0.0!) ---
        # Warm-olive-bronze tinted architectural ribbon glazing matching Photos 06 & 08; zero PDO wall clipping!
        "HedcoWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.038, 0.048, 0.044),
                MullionColor=(0.048, 0.044, 0.038),
                RoomWallTint=(0.64, 0.60, 0.52),
                WarmLightColor=(1.0, 0.82, 0.52),
                NeutralLightColor=(0.93, 0.94, 0.96),
                RoomWidth=2.49,
                RoomHeight=4.32,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.30,
                DayInteriorBoost=0.24,
                NightRoomNits=12.0,
                GlassRoughness=0.040,
                WetResponse=0.68,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # --- 1958 Neely PCE East Wing: Sandblasted Warm-Cream Mid-Century Precast Concrete (#D6D3CB, Photos 04, 10) ---
        # Subtly weathered cooler warm cream vs HEDCO fascia; WetResponse=0.24 kills wet-mirror wall hotspots!
        "PceCreamConcrete": (
            m_tex,
            dict(
                BaseColorTint=(0.95, 0.94, 0.91),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.72,
                AOStrength=0.58,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- 1958 Neely PCE 16.92 m East End & SE 923 Stair Towers: Deeper Kiln-Baked USC Red Brick (Photos 04, 05) ---
        # Richer traditional 1950s red-brown brick lifted gently so mortar & brick texture stay crisp in shadow!
        "PceTowerBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.34, 1.16, 1.02),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.08,
                AOStrength=0.64,
                WetResponse=0.24,
                WetDarken=0.66,
            ),
            tex_sets["dark_brick"],
        ),
        # --- 1958 Neely PCE Crisp Silver-Anodized 5x4 Aluminum Window Grids & Portal Storefront (Photos 02, 04) ---
        "PceAluminumFrame": (
            m_pbr,
            dict(
                BaseColor=(0.58, 0.61, 0.65),
                Roughness=0.34,
                RoughnessVariation=0.05,
                Metallic=0.84,
                SurfaceType=1.0,
                TexScale=1.30,
                AlbedoVariation=0.025,
                NormalStrength=0.03,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.32,
            ),
            None,
        ),
        # --- 1958 Neely PCE 5x4 Multi-Pane Window Glass (M_Arch_InteriorRoomGrid: 4.3733 m x 4.24 m, MaxDepthOffsetCm=0.0!) ---
        "PceWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.036, 0.052, 0.064),
                MullionColor=(0.50, 0.52, 0.55),
                RoomWallTint=(0.64, 0.61, 0.56),
                WarmLightColor=(1.0, 0.84, 0.56),
                NeutralLightColor=(0.92, 0.95, 0.98),
                RoomWidth=4.3733,
                RoomHeight=4.24,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.28,
                DayInteriorBoost=0.26,
                NightRoomNits=11.5,
                GlassRoughness=0.038,
                WetResponse=0.68,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # --- 1958 PCE SE 923 5-Panel Milky/Frosted Vertical Stairwell Glass (Photo 04 right) ---
        "PceFrostedStairGlass": (
            m_pbr,
            dict(
                BaseColor=(0.58, 0.64, 0.66),
                Roughness=0.22,
                RoughnessVariation=0.04,
                Metallic=0.05,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.45,
            ),
            None,
        ),
        # --- Crystal-Clear Single-Sheet Translucent Lobby & Portal Glazing (SM_LM_NeelyHedco_Glass -> M_Arch_GlassClean!) ---
        "NeelyHedcoClearGlass": (
            m_glass,
            dict(
                GlassTint=(0.86, 0.92, 0.92),
                GlassThicknessCm=1.0,
                OpacityMin=0.065,
                OpacityMax=0.26,
                Roughness=0.030,
                WetResponse=0.62,
                WaveStrength=0.0020,
                RainStreakStrength=0.014,
            ),
            None,
        ),
        # --- Satin Architectural Bronze 3D Beveled Signage, Plaques & Door Pulls ---
        "NeelyHedcoBronzeSign": (
            m_pbr,
            dict(
                BaseColor=(0.145, 0.105, 0.065),
                Roughness=0.36,
                RoughnessVariation=0.05,
                Metallic=0.68,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.18,
            ),
            None,
        ),
        # --- Horizontal Exterior Colonnade Paving, Entry Steps & Open Stair Flights (WetResponse=0.72 + ShelterMask!) ---
        "NeelyHedcoStepsConcrete": (
            m_tex,
            dict(
                BaseColorTint=(0.72, 0.71, 0.69),
                UVTileU=0.65,
                UVTileV=0.65,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.80,
                AOStrength=0.58,
                WetResponse=0.72,
                WetDarken=0.64,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- Light Warm-Grey Elastomeric Flat Roof Membrane ---
        "NeelyHedcoRoofMembrane": (
            m_pbr,
            dict(
                BaseColor=(0.54, 0.54, 0.50),
                Roughness=0.84,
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
                WetResponse=0.72,
            ),
            None,
        ),
        # --- Galvanized Satin Industrial Steel for 4 Lab Exhaust Stacks, Penthouse Caps & Louver Slats ---
        "NeelyHedcoMechMetal": (
            m_pbr,
            dict(
                BaseColor=(0.28, 0.30, 0.32),
                Roughness=0.46,
                RoughnessVariation=0.07,
                Metallic=0.68,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.04,
                NormalStrength=0.06,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.38,
            ),
            None,
        ),
        # --- Warm Travertine Interior Lobby Walls, Columns, Floors & Desk Top (strictly dry indoors!) ---
        "NeelyHedcoLobbyWall": (
            m_pbr,
            dict(
                BaseColor=(0.70, 0.64, 0.54),
                Roughness=0.72,
                RoughnessVariation=0.05,
                Metallic=0.0,
                SurfaceType=0.0,
                TexScale=0.85,
                AlbedoVariation=0.035,
                NormalStrength=0.06,
                JointSpacingU=1.20,
                JointSpacingV=0.60,
                JointWidth=0.004,
                JointDarken=0.12,
                WetResponse=0.0,
                UseShelterMask=0.0,
            ),
            None,
        ),
        # --- Warm American Walnut Reception Counter, Acoustic Vertical Slats & Foyer Bench (strictly dry indoors!) ---
        "NeelyHedcoLobbyWood": (
            m_pbr,
            dict(
                BaseColor=(0.18, 0.088, 0.038),
                Roughness=0.44,
                RoughnessVariation=0.08,
                Metallic=0.0,
                SurfaceType=0.0,
                TexScale=1.35,
                AlbedoVariation=0.065,
                NormalStrength=0.09,
                JointSpacingU=0.34,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.0,
                UseShelterMask=0.0,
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
        "NeelyHedcoFixtureGlow": dict(
            LightColor=(1.0, 0.81, 0.50),
            DayNits=0.0,      # Strictly OFF in daylight (zero daytime exterior soffit leak!)
            NightNits=58.0,   # Warm PCE colonnade, portal canopy, open stair & HEDCO porch soffits at dusk
            RainNits=68.0,    # * 0.31 = 21.1 nits effective at rain_night
            EdgeSoftness=0.16,
        ),
        "NeelyHedcoLobbyGlow": dict(
            LightColor=(1.0, 0.86, 0.62),
            DayNits=260.0,    # Crisp shaded interior ceiling troffers visible through NeelyHedcoClearGlass in daytime
            NightNits=36.0,   # Warm academic lobby & foyer troffers at dusk
            RainNits=44.0,    # * 0.31 = 13.6 nits effective at rain_night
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
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_NeelyHedco: {sname}")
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


def build_neely_hedco_arch_lights() -> dict:
    """Deploy restrained USC academic MegaLights architectural lighting for lm_neely_hedco (all cast_shadows=False).

    Nighttime identity anchor:
      - Zero upper-story exterior floodlights or neon strips on either 1982 HEDCO or 1958 PCE.
      - Warm 3000K interior fills (`M_WF_InteriorLightFunction`, night_only=False) illuminating the visible HEDCO NW
        walnut reception lobby, PCE North main portal foyer, and SE `923` vestibule cleanly day & night.
      - Continuous even warm 2850K linear soffit wash along all 9 shaded PCE North colonnade bays + portal canopy
        (`M_WF_NightWashFunction`, night_only=True), with tight barn doors so ZERO light spills onto 2F/3F.
      - Subtle warm soffit lights inside the 3-story open West concrete stairwell right beside the HEDCO–PCE seam.
      - Tight downward fascia grazing sheens on `NEELY PETROLEUM & CHEMICAL ENGINEERING` and `HEDCO CHEMICAL ENGINEERING`.
    """
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    spawned = []

    # 1. Warm Visible Interior Lobby / Foyer Fills (`M_WF_InteriorLightFunction`, night_only=False)
    # 1a. HEDCO NW/North Corner Walnut Lobby (X in [-29.10, -19.62], Y in [7.22, 10.72], Z in [0.08, 3.72])
    for tag, lx in (("w", -26.90), ("e", -22.30)):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"hedco_lobby_{tag}",
                pos_xyz=_local_to_world(lx, 10.30, 3.45),
                target_xyz=_local_to_world(lx, 7.60, 1.55),
                width_m=4.00,
                height_m=1.20,
                intensity_lm=18500.0,
                color_k=3000.0,
                attenuation_m=8.5,
                cast_shadows=False,
                night_only=False,
                barn_door_deg=72.0,
            )
        )

    # 1b. PCE North Main Portal Foyer (Bay 4 center X = +13.32, Y in [2.32, 6.08], Z in [0.48, 3.78])
    b4_cx = X_PCE_BAY_START + 4.5 * PCE_BAY_W  # +13.320 m
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "pce_foyer_main",
            pos_xyz=_local_to_world(b4_cx, 5.75, 3.50),
            target_xyz=_local_to_world(b4_cx, 2.65, 1.65),
            width_m=4.60,
            height_m=1.20,
            intensity_lm=19000.0,
            color_k=3000.0,
            attenuation_m=8.5,
            cast_shadows=False,
            night_only=False,
            barn_door_deg=72.0,
        )
    )

    # 1c. PCE SE `923` Vestibule behind `Pce923ClearGlass` (X in [28.32, 30.28], Y in [-8.18, -3.80])
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "pce_923_vestibule",
            pos_xyz=_local_to_world(29.30, -7.80, 2.88),
            target_xyz=_local_to_world(29.30, -5.20, 1.35),
            width_m=1.50,
            height_m=1.00,
            intensity_lm=8000.0,
            color_k=3000.0,
            attenuation_m=5.5,
            cast_shadows=False,
            night_only=False,
            barn_door_deg=68.0,
        )
    )

    # 2. Continuous Soft Warm 2850K Linear Soffit Wash Along All 9 Shaded PCE North Colonnade Bays (night_only=True)
    #    Overlapping 4.10 m RectLights centered at each 4.373 m bay -> ZERO dark gaps, ZERO spillover above 1F!
    for b_idx in range(PCE_NUM_BAYS):
        bcx = X_PCE_BAY_START + (b_idx + 0.5) * PCE_BAY_W
        is_portal = b_idx == 4
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"pce_colonnade_b{b_idx}",
                pos_xyz=_local_to_world(bcx, 7.10, 3.72),
                target_xyz=_local_to_world(bcx, 7.10, 0.10),
                width_m=4.10,
                height_m=1.30,
                intensity_lm=2200.0 if is_portal else 1750.0,
                color_k=2850.0,
                attenuation_m=6.2,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=60.0,
            )
        )

    # 3. PCE North Main Portal Cantilevered Canopy Soffit Downlight (under PcePortalCanopyGlow at Y = +8.59, Z = 3.84)
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "pce_portal_canopy",
            pos_xyz=_local_to_world(b4_cx, 8.59, 3.78),
            target_xyz=_local_to_world(b4_cx, 8.59, 0.16),
            width_m=4.80,
            height_m=0.70,
            intensity_lm=1900.0,
            color_k=2850.0,
            attenuation_m=6.5,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=62.0,
        )
    )

    # 4. HEDCO NW & North Recessed Entry Porch Downlights + PCE SE `923` & Bridge South Porches (night_only=True)
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "hedco_porch_n",
            pos_xyz=_local_to_world(-24.60, 11.37, 3.68),
            target_xyz=_local_to_world(-24.60, 11.37, 0.10),
            width_m=6.00,
            height_m=0.85,
            intensity_lm=1550.0,
            color_k=2850.0,
            attenuation_m=5.5,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=60.0,
        )
    )
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "hedco_porch_w",
            pos_xyz=_local_to_world(-30.00, 9.88, 3.68),
            target_xyz=_local_to_world(-30.00, 9.88, 0.10),
            width_m=2.40,
            height_m=0.80,
            intensity_lm=920.0,
            color_k=2850.0,
            attenuation_m=4.8,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=58.0,
        )
    )
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "pce_923_porch",
            pos_xyz=_local_to_world(29.30, -8.60, 3.00),
            target_xyz=_local_to_world(29.30, -8.60, 0.10),
            width_m=1.50,
            height_m=0.60,
            intensity_lm=950.0,
            color_k=2850.0,
            attenuation_m=5.0,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=62.0,
        )
    )
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "bridge_south_porch",
            pos_xyz=_local_to_world(-11.95, -6.88, 3.06),
            target_xyz=_local_to_world(-11.95, -6.88, 0.10),
            width_m=2.40,
            height_m=0.80,
            intensity_lm=950.0,
            color_k=2850.0,
            attenuation_m=5.0,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=62.0,
        )
    )

    # 5. PCE West 3-Story Open Exterior Concrete Stairwell Soffit Lights beside HEDCO–PCE Seam (X in [-9.75, -6.76])
    #    Balanced per floor so all 3 open concrete stair flights glow evenly at dusk/rain_night with zero facade spill!
    for tag, z_soffit, lm_val in (("1f", 4.22, 920.0), ("2f", 8.46, 880.0), ("3f", 13.56, 720.0)):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"pce_west_stair_{tag}",
                pos_xyz=_local_to_world(-8.25, 5.70, z_soffit),
                target_xyz=_local_to_world(-8.25, 5.70, z_soffit - 3.90),
                width_m=2.20,
                height_m=1.35,
                intensity_lm=lm_val,
                color_k=2850.0,
                attenuation_m=4.8,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=56.0,
            )
        )

    # 6. Tight Downward Fascia Signage Grazing Sheens (night_only=True, tight barn doors -> ZERO upper or louver spill!)
    # 6a. `NEELY PETROLEUM & CHEMICAL ENGINEERING` on PCE North portal canopy fascia (Y = +8.99..9.01, Z = 3.96..4.56)
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "pce_portal_sign_sheen",
            pos_xyz=_local_to_world(b4_cx, 10.55, 4.58),
            target_xyz=_local_to_world(b4_cx, 8.99, 4.18),
            width_m=6.60,
            height_m=0.30,
            intensity_lm=380.0,
            color_k=2950.0,
            attenuation_m=4.8,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=36.0,
        )
    )

    # 6b. `HEDCO CHEMICAL ENGINEERING` on HEDCO 1F North concrete fascia (X = -24.58, Y = +12.065, Z = 4.02..4.30)
    #     Tight 32-deg barn door & 3.6 m attenuation kisses ONLY the bronze fascia letters without bleaching the 5 louvers!
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "hedco_north_sign_sheen",
            pos_xyz=_local_to_world(-24.58, 13.15, 4.38),
            target_xyz=_local_to_world(-24.58, 12.05, 4.14),
            width_m=6.80,
            height_m=0.22,
            intensity_lm=290.0,
            color_k=2950.0,
            attenuation_m=3.6,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=32.0,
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
    tex_sets, atlas_sync = ensure_neely_hedco_textures()
    slot_to_mat = build_neely_hedco_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_neely_hedco_arch_lights()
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
