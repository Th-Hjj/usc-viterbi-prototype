"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_vivian_hall (Robert E. Vivian Hall of Engineering — VHE).

Visual Identity Brief ("一楼一气质" — William L. Pereira 1966 Mid-Century Modern / New Formalism):
  - P0 East Hero anchor terminating the Epstein Family Engineering Plaza (eQuad) central lawn axis (37.89 m peak).
  - Daylight signature: crisp warm-ivory sandblasted precast concrete (`20x7` deep curved brise-soleil, `3x3` chamfered
    pilotis, open rooftop sky-beam) framed by bright USC terracotta-red twin brick service cores, slightly deeper
    kiln-baked 1-story laboratory podium wings + breezeway floor runners, four smooth satin terracotta-orange cylindrical
    exhaust flues with matte white caps, and deeply recessed olive-charcoal 3-tier aluminum windows.
  - Nighttime identity anchor ("这栋楼夜里凭什么被认出来" — Photo 03 Twilight verified):
      * Primary hero: the iconic 7.62 m tall open ground breezeway glowing like a warm 2850K golden architectural lantern
        (8 overlapping coffer-bay RectLights + 32 recessed circular soffit downlight discs), illuminating the 3x3 slender
        white pilotis, stairs, and east end of the central lawn while framing Rapp Hall straight through the portal.
      * Secondary accents: warm visible North & South clear-glass entry lobbies behind single-sheet `M_Arch_GlassClean`,
        restrained perimeter wall sconces on North & South lab podium wings, gentle West `VIVIAN HALL OF ENGINEERING`
        fascia sheen, and subtle ground-level campus ambient graze on the lower brick core flanks.
      * Upper 20x7 tower: strictly NO commercial neon, NO roof outline strips, and NO upper-tower floodlights — read
        authentically by architectural silhouette and sparse recessed 3D parallax engineering offices (`Occupancy=0.28`).
      * Strictly `cast_shadows=False` on ALL `USC.ArchLight.lm_vivian_hall` lights.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_vivian_hall_lookdev.py",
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

ASSET_ID = "lm_vivian_hall"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_vivian_hall/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_vivian_hall/SM_LM_VivianHall"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/USC/Materials/EQuadDetail"

USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

# Local -> World ENU transform anchored from Data/City/normalized/equad/landmarks.json
ANCHOR_X = 31.418
ANCHOR_Y = -19.335
HEADING_DEG = 117.924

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


def ensure_vivian_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
    """Verify & reuse 3 shared 2048x2048 USC PBR texture sets (PrecastConcrete, RunningBrick, DarkBrick)."""
    sets: dict[str, dict[str, unreal.Texture2D]] = {}
    all_sync: list[dict] = []

    for key, prefix in (
        ("precast_concrete", "T_USC_PrecastConcrete"),
        ("running_brick", "T_USC_RunningBrick"),
        ("dark_brick", "T_USC_DarkBrick"),
    ):
        tmap, entries = _sync_pbr_triplet(USC_ARCH_PNG_DIR, prefix, SHARED_TEX_FOLDER, tiling=True)
        sets[key] = tmap
        all_sync.extend(entries)

    return sets, all_sync


def build_vivian_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    """Create/update all 14 MI_Arch_Vivian* + 3 MI_WF_Vivian* material instances."""
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_glass = masters["M_Arch_GlassClean"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    # 14 non-glow slots -> /Game/USC/Materials/Arch/lm_vivian_hall/MI_Arch_<SlotName>
    arch_specs = {
        # --- Shared 2048x2048 Seamless Architectural Precast Concrete (2.00 m tile -> UVTile = 0.50) ---
        # Calibrated to warm Pereira ivory precast (#EAE5D8 in LA sun); low WetResponse=0.24 avoids mirror rain glare.
        "VivianPrecastWhite": (
            m_tex,
            dict(
                BaseColorTint=(1.06, 1.07, 1.09),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=0.65,
                AOStrength=0.55,
                WetResponse=0.24,
                WetDarken=0.72,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- Shared 2048x2048 Seamless USC Running Terracotta Brick (1.60 m tile -> UVTile = 0.625) ---
        # Bright sun-washed USC terracotta red brick for the iconic twin 37.19 m service cores (Photos 01, 05, 08).
        "VivianTowerBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.02, 0.98, 0.95),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.05,
                AOStrength=0.65,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["running_brick"],
        ),
        # --- Shared 2048x2048 Deeper Kiln-Baked USC Brick (1.60 m tile -> UVTile = 0.625) ---
        # Grounded 1-story laboratory podium wings & breezeway floor brick runners with subtle tonal contrast vs cores.
        "VivianPodiumBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.52, 1.38, 1.24),
                UVTileU=0.625,
                UVTileV=0.625,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=1.05,
                AOStrength=0.68,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["dark_brick"],
        ),
        # --- Four Iconic Full-Height Cylindrical Exhaust Flues (smooth semi-matte orange-terracotta, Photos 06 & 08) ---
        "VivianFlueTerracotta": (
            m_pbr,
            dict(
                BaseColor=(0.48, 0.125, 0.048),
                Roughness=0.46,
                RoughnessVariation=0.05,
                Metallic=0.08,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.26,
            ),
            None,
        ),
        "VivianFlueCapWhite": (
            m_pbr,
            dict(
                BaseColor=(0.80, 0.78, 0.74),
                Roughness=0.66,
                RoughnessVariation=0.05,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.90,
                AlbedoVariation=0.025,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.24,
            ),
            None,
        ),
        # --- Recessed 3-Tier Pereira Window System (Photos 05 & 09) ---
        "VivianSpandrelDark": (
            m_pbr,
            dict(
                BaseColor=(0.068, 0.072, 0.068),
                Roughness=0.50,
                RoughnessVariation=0.06,
                Metallic=0.22,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.03,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.28,
            ),
            None,
        ),
        "VivianWindowFrame": (
            m_pbr,
            dict(
                BaseColor=(0.055, 0.052, 0.048),
                Roughness=0.40,
                RoughnessVariation=0.05,
                Metallic=0.45,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.35,
            ),
            None,
        ),
        # --- 3D Ray-Box Parallax Offices Aligned Strictly to 20x7 FacadeGrid (2-bay 3.056m x 3.810m, MullionWidth=0) ---
        "VivianWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.042, 0.064, 0.084),
                MullionColor=(0.06, 0.06, 0.055),
                RoomWallTint=(0.62, 0.58, 0.52),
                WarmLightColor=(1.0, 0.80, 0.50),
                NeutralLightColor=(0.92, 0.94, 0.97),
                RoomWidth=3.0560,
                RoomHeight=3.8100,
                RoomDepth=4.6,
                MullionWidth=0.0,
                Occupancy=0.38,
                DayInteriorBoost=0.22,
                NightRoomNits=28.0,
                GlassRoughness=0.042,
                WetResponse=0.68,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                # Strictly 0.0: VivianWindowGlass sits 7 cm ahead of the solid core wall; nonzero PDO Z-culls lit rooms up close!
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # --- Native Substrate Single-Sheet Clear Glazing for North & South Breezeway Lobby Vestibules ---
        "VivianClearGlass": (
            m_glass,
            dict(
                GlassTint=(0.84, 0.91, 0.91),
                GlassThicknessCm=1.0,
                OpacityMin=0.07,
                OpacityMax=0.28,
                Roughness=0.032,
                WetResponse=0.65,
                WaveStrength=0.0022,
                RainStreakStrength=0.016,
            ),
            None,
        ),
        # --- Breezeway Brushed Concrete Deck, 4-Step Approaches & Podium Plinths (equad_vivian_pilotis_01.jpg) ---
        "VivianBreezewayFloor": (
            m_pbr,
            dict(
                BaseColor=(0.50, 0.48, 0.44),
                Roughness=0.76,
                RoughnessVariation=0.08,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.85,
                AlbedoVariation=0.045,
                NormalStrength=0.12,
                JointSpacingU=1.80,
                JointSpacingV=1.80,
                JointWidth=0.005,
                JointDarken=0.13,
                WetResponse=0.45,
            ),
            None,
        ),
        "VivianRoofMembrane": (
            m_pbr,
            dict(
                BaseColor=(0.24, 0.23, 0.22),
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
                WetResponse=0.72,
            ),
            None,
        ),
        # --- Warm Interior Lobby Plaster (strictly sheltered & dry indoors!) ---
        "VivianLobbyWall": (
            m_pbr,
            dict(
                BaseColor=(0.72, 0.67, 0.59),
                Roughness=0.78,
                RoughnessVariation=0.05,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.80,
                AlbedoVariation=0.03,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.0,
                UseShelterMask=0.0,
            ),
            None,
        ),
        # --- Dark Satin Architectural Bronze Signage (`VIVIAN HALL OF ENGINEERING`, `3651 USC Viterbi...`) & Hardware ---
        "VivianSignMetal": (
            m_pbr,
            dict(
                BaseColor=(0.065, 0.056, 0.046),
                Roughness=0.34,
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
                WetResponse=0.25,
            ),
            None,
        ),
        "VivianPlanterSoil": (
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
                WetResponse=0.75,
            ),
            None,
        ),
    }

    slot_to_mat: dict[str, unreal.MaterialInstanceConstant] = {}
    for slot_name, (parent, params, textures) in arch_specs.items():
        mi = _get_or_create_mic(ARCH_FOLDER, f"MI_Arch_{slot_name}", parent)
        _apply_params_and_save(mi, parent, params, textures=textures)
        slot_to_mat[slot_name] = mi

    # 3 dedicated physical luminaire glow slots -> /Game/USC/Materials/EQuadDetail/MI_WF_<SlotName>
    # Note: M_Arch_FixtureGlow scales NightNits/RainNits by MPC_Weather.NightEmissiveScale (1.0 dusk, 0.31 rain_night).
    fixture_specs = {
        "VivianBreezewayGlow": dict(
            LightColor=(1.0, 0.82, 0.52),
            DayNits=0.0,      # Strictly OFF in daylight (matches Photos 01, 05 & equad_vivian_pilotis_01.jpg!)
            NightNits=76.0,   # Warm recessed circular soffit downlights glowing cleanly at dusk (EV100=7.1)
            RainNits=78.0,    # * 0.31 = 24.2 nits effective at rain_night (EV100=4.4)
            EdgeSoftness=0.18,
        ),
        "VivianLobbyGlow": dict(
            LightColor=(1.0, 0.86, 0.62),
            DayNits=260.0,    # Crisp shaded interior linear ceiling troffers visible through clear glass in daytime
            NightNits=34.0,   # Warm inviting academic lobby interior at dusk
            RainNits=42.0,    # * 0.31 = 13.0 nits effective at rain_night
            EdgeSoftness=0.14,
        ),
        "VivianWallSconceGlow": dict(
            LightColor=(1.0, 0.78, 0.46),
            DayNits=0.0,      # Strictly OFF in daylight (zero daytime exterior luminaire leak!)
            NightNits=40.0,   # Warm restrained podium wing wall sconce lenses at dusk
            RainNits=48.0,    # * 0.31 = 14.9 nits effective at rain_night
            EdgeSoftness=0.16,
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
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_VivianHall: {sname}")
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


def build_vivian_arch_lights() -> dict:
    """Deploy restrained USC academic MegaLights architectural lighting for Vivian Hall (all cast_shadows=False).

    Nighttime identity anchor ("这栋楼夜里凭什么被认出来" — Photo 03 Twilight):
      The 7.62 m open ground breezeway glows like a golden architectural lantern beneath the sculpted 20x7 Pereira
      brise-soleil, bathing the 3x3 chamfered white pilotis and stairs in warm 2850K light while revealing the warm
      North & South glazed lobbies and framing Rapp Hall beyond. Zero upper-tower floodlights or neon strips.
    """
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    spawned = []

    # 1. Signature Open 7.62 m Ground Breezeway Coffered Downlight Grid (2 E-W x 4 N-S = 8 overlapping soft RectLights)
    #    Centered cleanly inside each of the 8 coffer bays (below Z_SOFFIT=7.02 at z=6.94 m) matching the 32 soffit cans.
    #    Generous attenuation_m=14.0 m casts warm golden light across all 9 pilotis, deck, stairs & east lawn margin!
    coffer_xs = (("w", -3.75), ("e", 4.23))
    coffer_ys = (-8.41, -0.77, 6.87, 14.51)
    for side_tag, cx in coffer_xs:
        for idx, cy in enumerate(coffer_ys, 1):
            spawned.append(
                arch_lighting.add_lobby_interior_fill(
                    ASSET_ID,
                    f"breezeway_coffer_{side_tag}_{idx:02d}",
                    pos_xyz=_local_to_world(cx, cy, 6.94),
                    target_xyz=_local_to_world(cx, cy, 0.60),
                    width_m=5.40,
                    height_m=4.60,
                    intensity_lm=6200.0,
                    color_k=2900.0,
                    attenuation_m=14.0,
                    cast_shadows=False,
                    night_only=True,
                    barn_door_deg=82.0,
                )
            )

    # 2. Warm Visible North & South Glazed Lobby Vestibules behind single-sheet `VivianClearGlass`
    #    Uses `M_WF_InteriorLightFunction` (night_only=False: 1.0 day, 0.11 dusk, 0.0341 rain_night).
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "north_lobby",
            pos_xyz=_local_to_world(0.24, 20.55, 3.40),
            target_xyz=_local_to_world(0.24, 20.85, 1.30),
            width_m=2.60,
            height_m=1.40,
            intensity_lm=20000.0,
            color_k=3000.0,
            attenuation_m=9.0,
            cast_shadows=False,
            night_only=False,
            barn_door_deg=76.0,
        )
    )
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "south_lobby",
            pos_xyz=_local_to_world(0.24, -14.45, 3.40),
            target_xyz=_local_to_world(0.24, -14.75, 1.30),
            width_m=2.60,
            height_m=1.40,
            intensity_lm=20000.0,
            color_k=3000.0,
            attenuation_m=9.0,
            cast_shadows=False,
            night_only=False,
            barn_door_deg=76.0,
        )
    )

    # 3. Gentle Horizontal/Downward Grazing Sheen on West `VIVIAN HALL OF ENGINEERING` Transfer Fascia (Z = 7.02 -> 7.62 m)
    #    Aimed gently downward (7.60 -> 7.15 m) with tight barn doors so ZERO upward projector spill hits the 20x7 screen above!
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "west_fascia_sheen",
            pos_xyz=_local_to_world(-10.80, 3.05, 7.60),
            target_xyz=_local_to_world(-8.42, 3.05, 7.15),
            width_m=9.80,
            height_m=0.45,
            intensity_lm=850.0,
            color_k=2950.0,
            attenuation_m=10.0,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=48.0,
        )
    )

    # 4. Subtle Ground-Level Campus Grazing Accents on Lower Brick Core Flanks (strictly aimed downward below Z=7.62 m
    #    so ZERO bright red spill or mid-wall cutoff ever appears on the upper 37 m twin brick towers!)
    for tag, ly in (("north", 19.60), ("south", -13.55)):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"core_base_graze_{tag}",
                pos_xyz=_local_to_world(-10.10, ly, 3.80),
                target_xyz=_local_to_world(-7.76, ly, 2.20),
                width_m=2.60,
                height_m=0.60,
                intensity_lm=650.0,
                color_k=2850.0,
                attenuation_m=9.0,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=60.0,
            )
        )

    # 5. Restrained Perimeter Wall Sconces Matching All 10 Physical Sconce Hoods on North & South Podium Wings
    podium_sconces = (
        # North Podium Court Entry (facing -Y into breezeway forecourt, wall Y = 20.95)
        ("npod_court_w", (-12.55, 20.71, 2.42), (-12.55, 20.95, 1.10)),
        ("npod_court_e", (-9.05, 20.71, 2.42), (-9.05, 20.95, 1.10)),
        # South Podium Court Entry (facing +Y into breezeway forecourt, wall Y = -14.85)
        ("spod_court_w", (-12.55, -14.61, 2.42), (-12.55, -14.85, 1.10)),
        ("spod_court_e", (-9.05, -14.61, 2.42), (-9.05, -14.85, 1.10)),
        # North Podium West Walkway Wall (X = -14.74)
        ("npod_west_01", (-15.02, 24.50, 2.46), (-14.74, 24.50, 1.10)),
        ("npod_west_02", (-15.02, 30.80, 2.46), (-14.74, 30.80, 1.10)),
        ("npod_west_03", (-15.02, 36.80, 2.46), (-14.74, 36.80, 1.10)),
        # South Podium West Walkway Wall (X = -15.04)
        ("spod_west_01", (-15.32, -18.50, 2.46), (-15.04, -18.50, 1.10)),
        ("spod_west_02", (-15.32, -24.80, 2.46), (-15.04, -24.80, 1.10)),
        ("spod_west_03", (-15.32, -30.60, 2.46), (-15.04, -30.60, 1.10)),
    )
    for name, src_l, dst_l in podium_sconces:
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"sconce_{name}",
                pos_xyz=_local_to_world(*src_l),
                target_xyz=_local_to_world(*dst_l),
                ies=None,
                intensity_lm=900.0,
                color_k=2850.0,
                attenuation_m=6.2,
                outer_cone_deg=74.0,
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
    tex_sets, atlas_sync = ensure_vivian_textures()
    slot_to_mat = build_vivian_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_vivian_arch_lights()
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
