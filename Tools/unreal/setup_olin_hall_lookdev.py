"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_olin_hall (Olin Hall of Engineering — OHE).

Visual Identity Brief ("一楼一气质" — William L. Pereira 1963 Mid-Century Modern / New Formalism):
  - P0 West Hero anchoring the Epstein Family Engineering Plaza (eQuad) west edge (22.59 m peak, LA HCM #1054).
  - Daylight signature:
      * Twin 5-story (22.59 m) sandblasted warm-ivory precast concrete curved-haunch arched grids (`OlinPrecastCream`)
        framed by brighter sun-baked vertically-fluted terracotta shear end walls (`OlinTerracottaWall`) and linked by
        a recessed 5-story dark-bronze curtain wall core (`OlinWindowGlass`, exact 1.925 m x 4.04 m grid).
      * Twin 1-story (5.90 m) deep kiln-fired dark red-brown brick auditorium wings (`OlinDarkBrick`) topped by crisp
        cream fascias and rust-terracotta gravel flat roofs (`OlinRoofTerracotta`).
      * Hero East sculptural concrete ADA ramp bridge (`OlinPrecastCream` cheek parapets with pierced light slots +
        cooler broom-finish `OlinConcreteDeck` + bright brushed stainless `OlinGuardrailMetal`), beveled dark satin
        bronze `OLIN HALL OF ENGINEERING` signage (`OlinSignMetal`), and recessed East entry foyer with warm American
        walnut vertical slats (`OlinFoyerWood`) & plaster (`OlinFoyerWall`) revealed behind crystal-clear single-sheet
        `OlinClearGlass`.
  - Nighttime identity anchor ("这栋楼夜里凭什么被认出来" — verified against ohe_13_flickr_simarch_dusk_east.jpg):
      * Upper 5-story precast arched grids: strictly ZERO exterior floodlights, ZERO neon, ZERO outline strips —
        read authentically by sculptural mid-century silhouette and restrained sparse academic office interior depth
        (`Occupancy=0.28`, `NightRoomNits=11.5`) recessed inside the 1.12 m shadow galleries.
      * Ground arrival beacon: warm 3000K recessed walnut East foyer glowing cleanly day & night behind `OlinClearGlass`,
        framed by 6 warm 2850K overhanging canopy downlights, flanking column sconces, low ramp prow sconces, tight
        downward fascia & SE brick signage grazing sheens, and a soft warm inner courtyard portico glow straight down
        the ramp axis.
      * Strictly `cast_shadows=False` and 100% bound LightFunctions on ALL `USC.ArchLight.lm_olin_hall` lights.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\setup_olin_hall_lookdev.py",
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

ASSET_ID = "lm_olin_hall"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_olin_hall/asset.json"
MESH_PATH = "/Game/USC/Assets/landmarks/lm_olin_hall/SM_LM_OlinHall"

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/USC/Materials/EQuadDetail"

USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

# Local -> World ENU transform anchored from Data/City/normalized/equad/landmarks.json
ANCHOR_X = -83.992
ANCHOR_Y = 43.181
HEADING_DEG = 117.448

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


def ensure_olin_textures() -> tuple[dict[str, dict[str, unreal.Texture2D]], list[dict]]:
    """Bind the shared USC Campus PBR texture sets from /Game/USC/Materials/Arch/SharedTextures/."""
    sets: dict[str, dict[str, unreal.Texture2D]] = {}
    all_sync: list[dict] = []

    for key, prefix in (
        ("precast_concrete", "T_USC_PrecastConcrete"),
        ("dark_brick", "T_USC_DarkBrick"),
    ):
        tmap, entries = _load_shared_pbr_triplet(prefix)
        sets[key] = tmap
        all_sync.extend(entries)

    return sets, all_sync


def build_olin_materials(
    masters: dict[str, unreal.Material],
    tex_sets: dict[str, dict[str, unreal.Texture2D]],
) -> dict[str, unreal.MaterialInstanceConstant]:
    """Create/update all 16 MI_Arch_Olin* + 3 MI_WF_Olin* material instances."""
    m_tex = masters["M_Arch_TexturedPBR"]
    m_room_grid = masters["M_Arch_InteriorRoomGrid"]
    m_glass = masters["M_Arch_GlassClean"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    # 16 non-glow slots -> /Game/USC/Materials/Arch/lm_olin_hall/MI_Arch_<SlotName>
    arch_specs = {
        # --- Shared 2048x2048 Architectural Precast Concrete (2.00 m tile -> UVTile = 0.50) ---
        # Warm Pereira ivory (#E5DFD0 in LA sun, cool grey-beige in 1.12m reveal shadow); WetResponse=0.24 kills wall glare.
        "OlinPrecastCream": (
            m_tex,
            dict(
                BaseColorTint=(1.05, 1.03, 0.99),
                UVTileU=0.50,
                UVTileV=0.50,
                RoughnessScale=1.0,
                MetallicScale=0.0,
                NormalIntensity=0.68,
                AOStrength=0.55,
                WetResponse=0.24,
                WetDarken=0.70,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- Calibrated Vertically-Fluted Sun-Baked Terracotta Clay Panels (#B85A42-#C2644B, ohe_01 & ohe_08) ---
        # Uses fine mineral aggregate precast texture stretched vertically (UVTileU=0.90, UVTileV=0.28) so 3D vertical
        # fluted ribs read crisply without horizontal white brick-mortar stripes; WetResponse=0.24 avoids wall rain glare.
        "OlinTerracottaWall": (
            m_tex,
            dict(
                BaseColorTint=(0.74, 0.195, 0.115),
                UVTileU=0.90,
                UVTileV=0.28,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.72,
                AOStrength=0.60,
                WetResponse=0.24,
                WetDarken=0.68,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- Shared 2048x2048 Deep Kiln-Fired Dark Red-Brown Brick (1.60 m tile -> UVTile = 0.625) ---
        # Twin 1-story SE & NW auditorium wings (#6E3429 rich oxblood-brown; lifted gently so brick reads cleanly in shadow!).
        "OlinDarkBrick": (
            m_tex,
            dict(
                BaseColorTint=(1.26, 1.11, 1.00),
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
        # --- Horizontal Broom-Finish Exterior Concrete Deck (ADA ramp bridge, entry porch, West steps, portico) ---
        # Cooler light neutral grey contrasting cleanly against warm ivory cheek parapets; WetResponse=0.75 for rain_night!
        "OlinConcreteDeck": (
            m_tex,
            dict(
                BaseColorTint=(0.64, 0.66, 0.68),
                UVTileU=0.65,
                UVTileV=0.65,
                RoughnessScale=1.02,
                MetallicScale=0.0,
                NormalIntensity=0.82,
                AOStrength=0.58,
                WetResponse=0.75,
                WetDarken=0.64,
            ),
            tex_sets["precast_concrete"],
        ),
        # --- Deep Dark-Bronze Anodized Aluminum Window Mullions, Kick Spandrels, Link Fins & Storefront ---
        "OlinWindowFrame": (
            m_pbr,
            dict(
                BaseColor=(0.058, 0.054, 0.048),
                Roughness=0.52,
                RoughnessVariation=0.05,
                Metallic=0.28,
                SurfaceType=1.0,
                TexScale=1.0,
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
        # --- Brushed Satin Stainless / Aluminum Tubular ADA Ramp Handrails, L-Brackets & Pull Handles (ohe_01/08) ---
        "OlinGuardrailMetal": (
            m_pbr,
            dict(
                BaseColor=(0.68, 0.70, 0.72),
                Roughness=0.30,
                RoughnessVariation=0.05,
                Metallic=0.82,
                SurfaceType=1.0,
                TexScale=1.40,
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
        # --- Twin Slim Dark Charcoal-Steel Gallery Safety Bars on Floors 2..5 (ohe_01 & ohe_12) ---
        "OlinBayRailDark": (
            m_pbr,
            dict(
                BaseColor=(0.095, 0.102, 0.108),
                Roughness=0.56,
                RoughnessVariation=0.05,
                Metallic=0.22,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.15,
            ),
            None,
        ),
        # --- 3D Ray-Box Parallax Academic Offices Aligned Strictly to 20x5 FacadeGrid (1.925 m x 4.04 m, MullionWidth=0) ---
        # CRITICAL: MaxDepthOffsetCm=0.0 prevents PDO from pushing glass pixels behind the backing wall (4 cm behind glass
        # in olin_hall_facade.py), guaranteeing crisp 3D Ray-Box parallax rooms across ALL 200 bays at every distance!
        "OlinWindowGlass": (
            m_room_grid,
            dict(
                GlassTint=(0.038, 0.058, 0.078),
                MullionColor=(0.055, 0.055, 0.052),
                RoomWallTint=(0.64, 0.60, 0.54),
                WarmLightColor=(1.0, 0.82, 0.52),
                NeutralLightColor=(0.92, 0.94, 0.97),
                RoomWidth=1.925,
                RoomHeight=4.04,
                RoomDepth=3.4,
                MullionWidth=0.0,
                Occupancy=0.38,
                DayInteriorBoost=0.24,
                NightRoomNits=28.0,
                GlassRoughness=0.055,
                WetResponse=0.35,
                PanelTilt=0.012,
                RainStreakStrength=0.018,
                MaxDepthOffsetCm=0.0,
            ),
            None,
        ),
        # --- Native Substrate Single-Sheet Crystal-Clear Entry Storefront Glazing (revealing warm walnut East foyer!) ---
        "OlinClearGlass": (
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
        # --- Light Warm-Grey Reflective Elastomeric Flat Roof Membrane (5F wings, core & canopy) ---
        "OlinRoofLight": (
            m_pbr,
            dict(
                BaseColor=(0.56, 0.55, 0.51),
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
        # --- Weathered Rust-Terracotta Gravel Flat Roof (twin 1-story SE & NW auditorium wings) ---
        "OlinRoofTerracotta": (
            m_pbr,
            dict(
                BaseColor=(0.24, 0.092, 0.058),
                Roughness=0.88,
                RoughnessVariation=0.08,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=0.65,
                AlbedoVariation=0.07,
                NormalStrength=0.18,
                JointSpacingU=2.40,
                JointSpacingV=2.40,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.68,
            ),
            None,
        ),
        # --- Beveled Satin Dark Architectural Bronze 3D Signage (West McClintock `OLIN HALL OF ENGINEERING`, `3650`) ---
        "OlinSignMetal": (
            m_pbr,
            dict(
                BaseColor=(0.15, 0.115, 0.078),
                Roughness=0.30,
                RoughnessVariation=0.05,
                Metallic=0.76,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.22,
            ),
            None,
        ),
        # --- Brushed Satin Champagne-Gold 3D Serif Signage (Oct 20, 2026 SE East: `USC Stevens / School of Computing and Artificial Intelligence`) ---
        "OlinSignGold": (
            m_pbr,
            dict(
                BaseColor=(0.98, 0.87, 0.56),
                Roughness=0.30,
                RoughnessVariation=0.04,
                Metallic=0.68,
                SurfaceType=1.0,
                TexScale=1.20,
                AlbedoVariation=0.025,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.18,
            ),
            None,
        ),
        # --- Warm Interior East Foyer Gallery Plaster (strictly sheltered & dry indoors!) ---
        "OlinFoyerWall": (
            m_pbr,
            dict(
                BaseColor=(0.70, 0.65, 0.56),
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
        # --- Warm Mid-Century American Walnut Feature Paneling & Vertical Slats (strictly dry indoors!) ---
        "OlinFoyerWood": (
            m_pbr,
            dict(
                BaseColor=(0.19, 0.095, 0.042),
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
        # --- Flanking Sunken Garden Planting Trough Soil / Mulch ---
        "OlinPlanterSoil": (
            m_pbr,
            dict(
                BaseColor=(0.065, 0.050, 0.036),
                Roughness=0.94,
                RoughnessVariation=0.05,
                Metallic=0.0,
                SurfaceType=2.0,
                TexScale=2.00,
                AlbedoVariation=0.10,
                NormalStrength=0.24,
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
        "OlinSconceGlow": dict(
            LightColor=(1.0, 0.78, 0.46),
            DayNits=0.0,      # Strictly OFF in daylight (zero daytime exterior luminaire leak!)
            NightNits=42.0,   # Warm architectural sconce lenses on East canopy cols, ramp prows & SE exit at dusk
            RainNits=48.0,    # * 0.31 = 14.9 nits effective at rain_night
            EdgeSoftness=0.16,
        ),
        "OlinCanopyGlow": dict(
            LightColor=(1.0, 0.82, 0.52),
            DayNits=0.0,      # Strictly OFF in daylight!
            NightNits=68.0,   # Warm inviting overhanging East & West canopy soffit downlights at dusk
            RainNits=74.0,    # * 0.31 = 22.9 nits effective at rain_night
            EdgeSoftness=0.16,
        ),
        "OlinFoyerCeilingGlow": dict(
            LightColor=(1.0, 0.86, 0.62),
            DayNits=260.0,    # Crisp shaded interior linear ceiling troffers visible through OlinClearGlass in daytime
            NightNits=34.0,   # Warm academic walnut foyer troffers at dusk
            RainNits=42.0,    # * 0.31 = 13.0 nits effective at rain_night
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
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_OlinHall: {sname}")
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


def build_olin_arch_lights() -> dict:
    """Deploy restrained USC academic MegaLights architectural lighting for Olin Hall v2 (all cast_shadows=False).

    Nighttime identity anchor (verified against ohe_01 & ohe_13_flickr_simarch_dusk_east.jpg):
      - Zero upper-tower floodlights or neon strips on the 5-story precast arched wings.
      - Warm 3000K recessed walnut SW 1F foyer readable day & night through crystal-clear `OlinClearGlass` (X = -9.82).
      - Warm 2850K SW 1F open pilotis breezeway soffit downlights & flanking pier bulkhead sconces framing the
        sunlit open central courtyard straight down the continuous open-sky East ADA ramp bridge.
      - Subtle cheek-level warm deck pools along the open-air East bridge, low ramp prow sconces, tight downward
        grazing on SE brick `OLIN HALL OF ENGINEERING` signage, SE side exit sconce, and West `3650` canopy downlight.
    """
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    spawned = []

    # 1. SW 1F Warm Walnut Foyer Interior Fill behind `OlinClearGlass` (X = -9.82, back walnut slats at X = -12.30)
    #    Uses `M_WF_InteriorLightFunction` (night_only=False: 1.0 day, 0.11 dusk, 0.0341 rain_night).
    for tag, ly in (("s", -11.30), ("n", -7.50)):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"sw_foyer_{tag}",
                pos_xyz=_local_to_world(-10.15, ly, 3.45),
                target_xyz=_local_to_world(-12.25, ly, 1.65),
                width_m=3.60,
                height_m=1.20,
                intensity_lm=13500.0,
                color_k=3150.0,
                attenuation_m=8.5,
                cast_shadows=False,
                night_only=False,
                barn_door_deg=72.0,
            )
        )

    # 2. SW 1F Open Pilotis Breezeway Soffit Downlights (3 overlapping soft RectLights under Z = 3.88 m soffit)
    for tag, ly in (("s", -12.40), ("c", -9.40), ("n", -6.40)):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"sw_breezeway_{tag}",
                pos_xyz=_local_to_world(-8.40, ly, 3.78),
                target_xyz=_local_to_world(-8.40, ly, 0.64),
                width_m=2.80,
                height_m=1.80,
                intensity_lm=2000.0,
                color_k=2850.0,
                attenuation_m=8.5,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=68.0,
            )
        )

    # 3. SW 1F Flanking Pilotis Pier Bulkhead Sconces (matching SW_BreezeSconceGlow at X=-7.13, Z=2.57)
    for tag, sy in (("s", -14.98), ("n", -4.24)):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"sw_pier_sconce_{tag}",
                pos_xyz=_local_to_world(-6.90, sy, 2.50),
                target_xyz=_local_to_world(-5.60, sy, 0.64),
                ies=None,
                intensity_lm=900.0,
                color_k=2850.0,
                attenuation_m=7.2,
                outer_cone_deg=72.0,
                source_radius_cm=14.0,
                night_only=True,
                cast_shadows=False,
            )
        )

    # 4. Extended Open-Air East Sculptural ADA Ramp Bridge: Subtle Cheek-Level Deck Pools + Low Prow Entry Sconces
    for tag, rx, pz, tz in (
        ("west", 3.50, 1.12, 0.64),
        ("mid", 10.50, 1.12, 0.64),
        ("east", 16.80, 0.78, 0.28),
    ):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID,
                f"east_bridge_deck_{tag}",
                pos_xyz=_local_to_world(rx, -9.40, pz),
                target_xyz=_local_to_world(rx, -9.40, tz),
                width_m=3.20,
                height_m=1.40,
                intensity_lm=260.0,
                color_k=2850.0,
                attenuation_m=5.0,
                cast_shadows=False,
                night_only=True,
                barn_door_deg=72.0,
            )
        )
    for tag, py in (("s", -11.25), ("n", -7.55)):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID,
                f"east_ramp_prow_{tag}",
                pos_xyz=_local_to_world(20.82, py, 0.36),
                target_xyz=_local_to_world(22.20, py, 0.02),
                ies=None,
                intensity_lm=520.0,
                color_k=2850.0,
                attenuation_m=5.5,
                outer_cone_deg=76.0,
                source_radius_cm=12.0,
                night_only=True,
                cast_shadows=False,
            )
        )

    # 5. SE 1F Dark-Brick Auditorium: Champagne-Gold Signage Sheen (`USC Stevens / School of Computing and Artificial Intelligence`) + SE Exit Sconce
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "se_east_sign_sheen",
            pos_xyz=_local_to_world(24.00, -23.60, 4.70),
            target_xyz=_local_to_world(20.38, -23.60, 3.25),
            width_m=13.00,
            height_m=1.60,
            intensity_lm=3200.0,
            color_k=3050.0,
            attenuation_m=10.5,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=68.0,
        )
    )
    spawned.append(
        arch_lighting.add_ies_wall_washer(
            ASSET_ID,
            "se_side_exit_sconce",
            pos_xyz=_local_to_world(20.68, -34.60, 3.10),
            target_xyz=_local_to_world(20.38, -34.60, 1.00),
            ies=None,
            intensity_lm=900.0,
            color_k=2850.0,
            attenuation_m=6.0,
            outer_cone_deg=74.0,
            source_radius_cm=14.0,
            night_only=True,
            cast_shadows=False,
        )
    )

    # 6. West McClintock `3650` Entry Canopy Soffit Downlight
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID,
            "west_canopy_downlight",
            pos_xyz=_local_to_world(-7.90, 9.06, 3.86),
            target_xyz=_local_to_world(-7.90, 9.06, 0.64),
            width_m=6.80,
            height_m=1.60,
            intensity_lm=2400.0,
            color_k=2850.0,
            attenuation_m=8.0,
            cast_shadows=False,
            night_only=True,
            barn_door_deg=68.0,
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
    tex_sets, atlas_sync = ensure_olin_textures()
    slot_to_mat = build_olin_materials(masters, tex_sets)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_olin_arch_lights()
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
