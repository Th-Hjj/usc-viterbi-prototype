"""Idempotent UE 5.9 LookDev setup for all 15 Phase 5 USC Epstein Family Engineering Plaza (eQuad) hero assets.

Creates & binds calibrated material instances under `/Game/USC/Materials/Arch/<asset_id>/MI_Arch_<SlotName>`
(automatically discovered & preserved by `Tools/unreal/setup_street_props.py`) and calibrates `M_PropGlow`
luminaires (`MI_Glow_FountainLampGlow`, `MI_Glow_GlobeGlow`, `MI_Glow_PlazaGlow`) with strictly 0% daytime glow:

  - str_equad_fountain        : Translucent turquoise-clear Substrate water (`M_Arch_GlassClean`), precast concrete
                                curb + mossy-ochre wet stone (`M_Arch_TexturedPBR`), dark slate basin floor, frothy
                                aerated white-cyan spray, brushed stainless nozzles, warm underwater uplight glow.
  - 3 Hero USC Monuments      : Tau Beta Pi Bent, The Graduates (brushed stainless + dark bronze arc), Neil Armstrong
                                (sculptural bronze + precast concrete pedestal).
  - Signature USC Furniture   : Matte USC Cardinal Red octagonal umbrellas, wood tables, woven chairs, classic fluted
                                cast-iron acorn lamps + Cardinal/Gold Viterbi banners, square-head bollard pole lamps,
                                cantilevered precast seat-wall planters, sandstone bowl planters, benches, bins, bollards.
  - Southern California Trees : Tall Canary/Aleppo pines & Mexican fan palms on `M_Prop_WeatherFoliage` with
                                `world_position_offset_disable_distance = 5500` for clean VSM performance.

Never modifies any of the 10 surrounding `lm_*` landmark buildings' materials or architectural lights.

Run inside live Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\setup_equad_plaza_lookdev.py", run_name="__main__")["RESULT"]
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

import lookdev_utils  # noqa: E402

importlib.reload(lookdev_utils)

ARCH_ROOT = "/Game/USC/Materials/Arch"
SHARED_TEX_FOLDER = f"{ARCH_ROOT}/SharedTextures"
PROPS_MAT_FOLDER = "/Game/USC/Materials/Props"
USC_ARCH_PNG_DIR = REPO / "Art/Source/materials/usc_arch"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary

PLAZA_ASSET_IDS = (
    "str_equad_fountain",
    "prop_equad_linear_planter",
    "prop_usc_lounge_chair_pair",
    "prop_usc_patio_bar",
    "prop_tau_beta_pi_bent",
    "prop_graduates_sculpture",
    "prop_armstrong_statue",
    "prop_usc_umbrella_set",
    "prop_usc_acorn_lamp",
    "prop_usc_acorn_lamp_banner",
    "prop_usc_bollard_lamp",
    "prop_usc_bowl_planter",
    "prop_usc_slat_bench",
    "prop_usc_cs138_bench",
    "prop_usc_single_bin",
    "prop_usc_dual_bin",
    "prop_usc_cast_bollard",
    "prop_socal_pine_tall",
    "prop_socal_fan_palm",
)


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


def _sync_pbr_triplet(prefix: str) -> dict[str, unreal.Texture2D]:
    specs = (
        ("BaseColorMap", f"{prefix}_BaseColor", True, unreal.TextureCompressionSettings.TC_DEFAULT, unreal.TextureGroup.TEXTUREGROUP_WORLD),
        ("NormalMap", f"{prefix}_Normal", False, unreal.TextureCompressionSettings.TC_NORMALMAP, unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP),
        ("ORMMap", f"{prefix}_ORM", False, unreal.TextureCompressionSettings.TC_MASKS, unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR),
    )
    out: dict[str, unreal.Texture2D] = {}
    for param_name, asset_name, is_srgb, comp, lod_grp in specs:
        tex, _ = lookdev_utils.ensure_texture_synced(
            USC_ARCH_PNG_DIR / f"{asset_name}.png",
            SHARED_TEX_FOLDER,
            asset_name,
            srgb=is_srgb,
            compression=comp,
            lod_group=lod_grp,
            never_stream=True,
            clamp=False,
        )
        changed = False
        if tex.get_editor_property("address_x") != unreal.TextureAddress.TA_WRAP:
            tex.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
            changed = True
        if tex.get_editor_property("address_y") != unreal.TextureAddress.TA_WRAP:
            tex.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
            changed = True
        if param_name == "NormalMap" and tex.get_editor_property("flip_green_channel"):
            tex.set_editor_property("flip_green_channel", False)
            changed = True
        if changed:
            _require(EAL.save_loaded_asset(tex, False), f"Failed to save texture settings on {asset_name}")
        out[param_name] = tex
    return out


def ensure_masters() -> dict[str, unreal.Material]:
    masters = {}
    for name, path in (
        ("M_Arch_GlassClean", f"{ARCH_ROOT}/M_Arch_GlassClean"),
        ("M_Arch_PBRSurface", f"{ARCH_ROOT}/M_Arch_PBRSurface"),
        ("M_Arch_TexturedPBR", f"{ARCH_ROOT}/M_Arch_TexturedPBR"),
        ("M_Prop_WeatherFoliage", f"{PROPS_MAT_FOLDER}/M_Prop_WeatherFoliage"),
        ("M_Prop_WeatherSurface", f"{PROPS_MAT_FOLDER}/M_Prop_WeatherSurface"),
        ("M_PropGlow", "/Game/USC/Materials/M_PropGlow"),
    ):
        m = unreal.load_asset(path)
        _require(isinstance(m, unreal.Material), f"Missing master material {path}")
        masters[name] = m
    return masters


def calibrate_plaza_glows(m_glow: unreal.Material) -> dict[str, str]:
    """Ensure plaza & fountain M_PropGlow instances have strictly DayNits=0.0 and calibrated warm 2750K night nits."""
    # Ensure M_PropGlow has the UnlitAlbedoScale parameter so frosted milky globes read creamy white in daylight (0% glow!)
    if "UnlitAlbedoScale" not in {str(n) for n in MEL.get_scalar_parameter_names(m_glow)}:
        import setup_street_props as ssp
        importlib.reload(ssp)
        m_glow = ssp.glow_material()
    specs = {
        # Underwater fountain uplight bezels (warm amber-white)
        "FountainLampGlow": dict(GlowColor=(1.0, 0.80, 0.52), GlowNits=55.0, AlwaysOn=0.0, DayNits=0.0, UnlitAlbedoScale=0.32),
        # Classic USC acorn lamp globes (frosted milky-white glass in daylight, warm 2750K at dusk/night)
        "GlobeGlow": dict(GlowColor=(1.0, 0.80, 0.52), GlowNits=180.0, AlwaysOn=0.0, DayNits=0.0, UnlitAlbedoScale=0.78),
        # Modern square-head architectural pole lamps (frosted glass in daylight, warm 2750K at dusk/night)
        "PlazaGlow": dict(GlowColor=(1.0, 0.80, 0.52), GlowNits=200.0, AlwaysOn=0.0, DayNits=0.0, UnlitAlbedoScale=0.78),
    }
    out = {}
    for slot_name, params in specs.items():
        mi = _get_or_create_mic(PROPS_MAT_FOLDER, f"MI_Glow_{slot_name}", m_glow)
        out[slot_name] = _apply_params_and_save(mi, m_glow, params)
    return out


def build_asset_materials(masters: dict[str, unreal.Material], tex_sets: dict[str, dict[str, unreal.Texture2D]]) -> dict[str, dict[str, unreal.MaterialInstanceConstant]]:
    m_glass = masters["M_Arch_GlassClean"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_tex = masters["M_Arch_TexturedPBR"]
    m_fol = masters["M_Prop_WeatherFoliage"]

    concrete = tex_sets["precast_concrete"]
    sandstone = tex_sets["buff_sandstone"]

    # Per-asset material slot specs: asset_id -> {slot_name: (parent, params, textures_or_None)}
    specs: dict[str, dict[str, tuple]] = {
        "str_equad_fountain": {
            "FountainWater": (
                m_glass,
                dict(
                    # Crisp subtle California turquoise-blue (#2C8296) clear water over dark slate basin
                    GlassTint=(0.18, 0.54, 0.64),
                    GlassThicknessCm=1.0,
                    OpacityMin=0.22,
                    OpacityMax=0.58,
                    Roughness=0.030,
                    WetResponse=0.65,
                    WaveStrength=0.014,
                    RainStreakStrength=0.018,
                ),
                None,
            ),
            "FountainConcrete": (
                m_tex,
                dict(
                    BaseColorTint=(0.94, 0.92, 0.88),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.88,
                    RoughnessMin=0.14,
                    RoughnessMax=0.92,
                    MetallicScale=0.0,
                    NormalIntensity=0.85,
                    AOStrength=0.62,
                    WetResponse=0.40,
                    WetDarken=0.65,
                ),
                concrete,
            ),
            "FountainWetStone": (
                m_tex,
                dict(
                    # Warm wet mossy olive-taupe limestone/concrete trays matching Google Photo 1 & equad_fountain_01.jpg
                    BaseColorTint=(0.56, 0.51, 0.36),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.38,
                    RoughnessMin=0.20,
                    RoughnessMax=0.40,
                    MetallicScale=0.0,
                    NormalIntensity=0.95,
                    AOStrength=0.72,
                    WetResponse=0.45,
                    WetDarken=0.78,
                ),
                concrete,
            ),
            "FountainTierStone": (
                m_tex,
                dict(
                    # Alias for warm wet mossy olive-taupe stepped fountain trays
                    BaseColorTint=(0.56, 0.51, 0.36),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.38,
                    RoughnessMin=0.20,
                    RoughnessMax=0.40,
                    MetallicScale=0.0,
                    NormalIntensity=0.95,
                    AOStrength=0.72,
                    WetResponse=0.45,
                    WetDarken=0.78,
                ),
                concrete,
            ),
            "FountainBasinFloor": (
                m_tex,
                dict(
                    # Natural mottled river-pebble aggregate basin bed visible beneath crystal-clear turquoise water
                    BaseColorTint=(0.40, 0.38, 0.35),
                    UVTileU=1.65,
                    UVTileV=1.65,
                    RoughnessScale=0.58,
                    RoughnessMin=0.18,
                    RoughnessMax=0.62,
                    MetallicScale=0.0,
                    NormalIntensity=1.25,
                    AOStrength=0.78,
                    WetResponse=0.55,
                    WetDarken=0.72,
                ),
                concrete,
            ),
            "FountainBasinSlate": (
                m_tex,
                dict(
                    # Alias for natural mottled river-pebble aggregate basin bed
                    BaseColorTint=(0.40, 0.38, 0.35),
                    UVTileU=1.65,
                    UVTileV=1.65,
                    RoughnessScale=0.58,
                    RoughnessMin=0.18,
                    RoughnessMax=0.62,
                    MetallicScale=0.0,
                    NormalIntensity=1.25,
                    AOStrength=0.78,
                    WetResponse=0.55,
                    WetDarken=0.72,
                ),
                concrete,
            ),
            "FountainFoamWater": (
                m_glass,
                dict(
                    # Translucent aerated white-cyan frothy jets & splash ribbons (upgraded to M_EQuad_FountainJetAnim by setup_fountain_fx.py!)
                    GlassTint=(0.86, 0.94, 0.96),
                    GlassThicknessCm=3.0,
                    OpacityMin=0.35,
                    OpacityMax=0.82,
                    Roughness=0.22,
                    WetResponse=0.10,
                    WaveStrength=0.012,
                    RainStreakStrength=0.0,
                ),
                None,
            ),
            "FountainNozzleMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.68, 0.71, 0.74),
                    Roughness=0.28,
                    RoughnessVariation=0.05,
                    Metallic=0.92,
                    SurfaceType=1.0,
                    TexScale=1.60,
                    AlbedoVariation=0.04,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
        },
        "prop_tau_beta_pi_bent": {
            "MonumentPlinthStone": (
                m_tex,
                dict(
                    BaseColorTint=(0.94, 0.90, 0.84),
                    UVTileU=0.60,
                    UVTileV=0.60,
                    RoughnessScale=0.90,
                    MetallicScale=0.0,
                    NormalIntensity=0.88,
                    AOStrength=0.62,
                    WetResponse=0.26,
                    WetDarken=0.68,
                ),
                sandstone,
            ),
            "MonumentBlackGranite": (
                m_pbr,
                dict(
                    BaseColor=(0.025, 0.027, 0.032),
                    Roughness=0.14,
                    RoughnessVariation=0.03,
                    Metallic=0.02,
                    SurfaceType=0.0,
                    TexScale=1.60,
                    AlbedoVariation=0.04,
                    NormalStrength=0.04,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.20,
                ),
                None,
            ),
            "MonumentBronze": (
                m_pbr,
                dict(
                    BaseColor=(0.56, 0.39, 0.17),
                    Roughness=0.30,
                    RoughnessVariation=0.06,
                    Metallic=0.84,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.06,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
        },
        "prop_graduates_sculpture": {
            "SculpturePlinthStone": (
                m_tex,
                dict(
                    BaseColorTint=(0.90, 0.88, 0.84),
                    UVTileU=0.55,
                    UVTileV=0.55,
                    RoughnessScale=0.90,
                    MetallicScale=0.0,
                    NormalIntensity=0.88,
                    AOStrength=0.62,
                    WetResponse=0.26,
                    WetDarken=0.66,
                ),
                concrete,
            ),
            "SculptureArcBronze": (
                m_pbr,
                dict(
                    BaseColor=(0.24, 0.16, 0.11),
                    Roughness=0.34,
                    RoughnessVariation=0.07,
                    Metallic=0.84,
                    SurfaceType=1.0,
                    TexScale=1.10,
                    AlbedoVariation=0.07,
                    NormalStrength=0.10,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
            "SculptureStainless": (
                m_pbr,
                dict(
                    # Gleaming satin brushed stainless steel (#DCE0E6 linear-calibrated)
                    BaseColor=(0.72, 0.75, 0.79),
                    Roughness=0.20,
                    RoughnessVariation=0.05,
                    Metallic=0.95,
                    SurfaceType=1.0,
                    TexScale=1.80,
                    AlbedoVariation=0.03,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.22,
                ),
                None,
            ),
        },
        "prop_armstrong_statue": {
            "MonumentConcrete": (
                m_tex,
                dict(
                    BaseColorTint=(0.92, 0.90, 0.86),
                    UVTileU=0.60,
                    UVTileV=0.60,
                    RoughnessScale=0.90,
                    MetallicScale=0.0,
                    NormalIntensity=0.85,
                    AOStrength=0.62,
                    WetResponse=0.26,
                    WetDarken=0.66,
                ),
                concrete,
            ),
            "MonumentBronze": (
                m_pbr,
                dict(
                    BaseColor=(0.54, 0.38, 0.17),
                    Roughness=0.30,
                    RoughnessVariation=0.06,
                    Metallic=0.84,
                    SurfaceType=1.0,
                    TexScale=1.60,
                    AlbedoVariation=0.05,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
            "StatueBronze": (
                m_pbr,
                dict(
                    # Rich sculptural bronze patina catching crisp California sky reflections even in open shade
                    BaseColor=(0.26, 0.195, 0.130),
                    Roughness=0.31,
                    RoughnessVariation=0.07,
                    Metallic=0.86,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.08,
                    NormalStrength=0.12,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
        },
        "prop_usc_umbrella_set": {
            "UmbrellaCardinalFabric": (
                m_pbr,
                dict(
                    # Authentic rich matte USC Cardinal Red woven canvas — NEVER glossy or washed out!
                    BaseColor=(0.45, 0.014, 0.028),
                    Roughness=0.84,
                    RoughnessVariation=0.05,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.20,
                    AlbedoVariation=0.04,
                    NormalStrength=0.14,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
            "FurnitureDarkMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.042, 0.044, 0.048),
                    Roughness=0.36,
                    RoughnessVariation=0.05,
                    Metallic=0.78,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "TableWarmWood": (
                m_pbr,
                dict(
                    # Light warm travertine-sandstone tabletop (#CFC3AE linear (0.58, 0.50, 0.39), subtle stone grain)
                    BaseColor=(0.58, 0.50, 0.39),
                    Roughness=0.52,
                    RoughnessVariation=0.07,
                    Metallic=0.0,
                    SurfaceType=0.0,
                    TexScale=2.40,
                    AlbedoVariation=0.07,
                    NormalStrength=0.12,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.48,
                ),
                None,
            ),
            "ChairWovenDark": (
                m_pbr,
                dict(
                    # Deep espresso woven rattan cafe armchairs (#1C1613)
                    BaseColor=(0.015, 0.011, 0.009),
                    Roughness=0.66,
                    RoughnessVariation=0.07,
                    Metallic=0.02,
                    SurfaceType=2.0,
                    TexScale=4.50,
                    AlbedoVariation=0.05,
                    NormalStrength=0.24,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.38,
                ),
                None,
            ),
        },
        "prop_usc_acorn_lamp": {
            "LampCastIron": (
                m_pbr,
                dict(
                    BaseColor=(0.045, 0.044, 0.043),
                    Roughness=0.38,
                    RoughnessVariation=0.06,
                    Metallic=0.68,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.04,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "LampBronzeTrim": (
                m_pbr,
                dict(
                    BaseColor=(0.18, 0.13, 0.08),
                    Roughness=0.34,
                    RoughnessVariation=0.06,
                    Metallic=0.78,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.05,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
        },
        "prop_usc_acorn_lamp_banner": {
            "LampCastIron": (
                m_pbr,
                dict(
                    BaseColor=(0.045, 0.044, 0.043),
                    Roughness=0.38,
                    RoughnessVariation=0.06,
                    Metallic=0.68,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.04,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "LampBronzeTrim": (
                m_pbr,
                dict(
                    BaseColor=(0.18, 0.13, 0.08),
                    Roughness=0.34,
                    RoughnessVariation=0.06,
                    Metallic=0.78,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.05,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
            "BannerCardinalCanvas": (
                m_pbr,
                dict(
                    BaseColor=(0.45, 0.014, 0.028),
                    Roughness=0.82,
                    RoughnessVariation=0.05,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.00,
                    AlbedoVariation=0.04,
                    NormalStrength=0.12,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "BannerGoldTrim": (
                m_pbr,
                dict(
                    BaseColor=(0.76, 0.54, 0.055),
                    Roughness=0.80,
                    RoughnessVariation=0.05,
                    Metallic=0.05,
                    SurfaceType=2.0,
                    TexScale=2.00,
                    AlbedoVariation=0.04,
                    NormalStrength=0.10,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "BannerWhiteTrim": (
                m_pbr,
                dict(
                    BaseColor=(0.74, 0.72, 0.68),
                    Roughness=0.82,
                    RoughnessVariation=0.04,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.00,
                    AlbedoVariation=0.03,
                    NormalStrength=0.10,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_usc_bollard_lamp": {
            "BollardPoleMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.048, 0.046, 0.045),
                    Roughness=0.36,
                    RoughnessVariation=0.05,
                    Metallic=0.68,
                    SurfaceType=1.0,
                    TexScale=1.20,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_equad_linear_planter": {
            "PlanterSeatConcrete": (
                m_tex,
                dict(
                    BaseColorTint=(0.95, 0.93, 0.89),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.88,
                    MetallicScale=0.0,
                    NormalIntensity=0.85,
                    AOStrength=0.60,
                    WetResponse=0.42,
                    WetDarken=0.64,
                ),
                concrete,
            ),
            "PlanterToeKickStone": (
                m_tex,
                dict(
                    BaseColorTint=(0.30, 0.30, 0.28),
                    UVTileU=0.55,
                    UVTileV=0.55,
                    RoughnessScale=0.92,
                    MetallicScale=0.0,
                    NormalIntensity=0.95,
                    AOStrength=0.72,
                    WetResponse=0.26,
                    WetDarken=0.68,
                ),
                concrete,
            ),
            "PlanterSteelClip": (
                m_pbr,
                dict(
                    BaseColor=(0.66, 0.68, 0.71),
                    Roughness=0.28,
                    RoughnessVariation=0.04,
                    Metallic=0.92,
                    SurfaceType=1.0,
                    TexScale=1.60,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
            "PlanterSoil": (
                m_pbr,
                dict(
                    BaseColor=(0.052, 0.034, 0.022),
                    Roughness=0.94,
                    RoughnessVariation=0.05,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.20,
                    AlbedoVariation=0.10,
                    NormalStrength=0.26,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.85,
                ),
                None,
            ),
            "PlanterGrassFoliage": (
                m_fol,
                dict(
                    BaseColor=(0.088, 0.182, 0.048),
                    Roughness=0.48,
                    WetResponse=0.92,
                    WindWeight=0.28,
                    WindBaseHeightCm=35.0,
                    WindTopHeightCm=110.0,
                ),
                None,
            ),
        },
        "prop_usc_lounge_chair_pair": {
            "LoungeWovenFrame": (
                m_pbr,
                dict(
                    # Rich dark espresso woven resin outdoor club frame (ohe_12 / equad_overview_01)
                    BaseColor=(0.018, 0.013, 0.010),
                    Roughness=0.74,
                    RoughnessVariation=0.07,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=4.50,
                    AlbedoVariation=0.05,
                    NormalStrength=0.26,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.32,
                ),
                None,
            ),
            "LoungeCushionCaramel": (
                m_pbr,
                dict(
                    # Inviting matte warm caramel / saddle-tan Sunbrella outdoor fabric (NEVER shiny plastic!)
                    BaseColor=(0.28, 0.095, 0.028),
                    Roughness=0.88,
                    RoughnessVariation=0.04,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=3.20,
                    AlbedoVariation=0.04,
                    NormalStrength=0.14,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
            "TableWarmWood": (
                m_pbr,
                dict(
                    BaseColor=(0.24, 0.135, 0.068),
                    Roughness=0.62,
                    RoughnessVariation=0.08,
                    Metallic=0.0,
                    SurfaceType=0.0,
                    TexScale=1.60,
                    AlbedoVariation=0.08,
                    NormalStrength=0.14,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.52,
                ),
                None,
            ),
            "FurnitureDarkMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.042, 0.044, 0.048),
                    Roughness=0.42,
                    RoughnessVariation=0.05,
                    Metallic=0.82,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_usc_lounge_sofa": {
            "LoungeWovenFrame": (
                m_pbr,
                dict(
                    BaseColor=(0.018, 0.013, 0.010),
                    Roughness=0.74,
                    RoughnessVariation=0.07,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=4.50,
                    AlbedoVariation=0.05,
                    NormalStrength=0.26,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.32,
                ),
                None,
            ),
            "LoungeCushionCaramel": (
                m_pbr,
                dict(
                    BaseColor=(0.28, 0.095, 0.028),
                    Roughness=0.88,
                    RoughnessVariation=0.04,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=3.20,
                    AlbedoVariation=0.04,
                    NormalStrength=0.14,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.25,
                ),
                None,
            ),
            "TableWarmWood": (
                m_pbr,
                dict(
                    BaseColor=(0.24, 0.135, 0.068),
                    Roughness=0.62,
                    RoughnessVariation=0.08,
                    Metallic=0.0,
                    SurfaceType=0.0,
                    TexScale=1.60,
                    AlbedoVariation=0.08,
                    NormalStrength=0.14,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.52,
                ),
                None,
            ),
            "FurnitureDarkMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.042, 0.044, 0.048),
                    Roughness=0.42,
                    RoughnessVariation=0.05,
                    Metallic=0.82,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_usc_patio_bar": {
            "BarConcreteWall": (
                m_tex,
                dict(
                    # Smooth modern light-grey architectural concrete bar wall (ohe_10_viterbi_patio_2023.jpg)
                    BaseColorTint=(0.94, 0.93, 0.90),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.88,
                    MetallicScale=0.0,
                    NormalIntensity=0.80,
                    AOStrength=0.58,
                    WetResponse=0.26,
                    WetDarken=0.68,
                ),
                concrete,
            ),
            "BarConcreteTop": (
                m_tex,
                dict(
                    # Horizontal cast-in-place concrete bar tabletop with crisp rain_night sheen
                    BaseColorTint=(0.97, 0.96, 0.93),
                    UVTileU=0.50,
                    UVTileV=0.50,
                    RoughnessScale=0.72,
                    MetallicScale=0.0,
                    NormalIntensity=0.65,
                    AOStrength=0.52,
                    WetResponse=0.55,
                    WetDarken=0.64,
                ),
                concrete,
            ),
            "FurnitureDarkMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.042, 0.044, 0.048),
                    Roughness=0.40,
                    RoughnessVariation=0.05,
                    Metallic=0.82,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "ChairWovenDark": (
                m_pbr,
                dict(
                    BaseColor=(0.024, 0.018, 0.014),
                    Roughness=0.72,
                    RoughnessVariation=0.07,
                    Metallic=0.02,
                    SurfaceType=2.0,
                    TexScale=4.20,
                    AlbedoVariation=0.05,
                    NormalStrength=0.24,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.36,
                ),
                None,
            ),
        },
        "prop_usc_bowl_planter": {
            "PlanterConcreteStone": (
                m_tex,
                dict(
                    # Smooth cream-white architectural concrete saucer bowl (Google Photos 2 & 4, step_19_shot_2.png)
                    BaseColorTint=(0.97, 0.94, 0.87),
                    UVTileU=0.65,
                    UVTileV=0.65,
                    RoughnessScale=0.82,
                    MetallicScale=0.0,
                    NormalIntensity=0.65,
                    AOStrength=0.58,
                    WetResponse=0.35,
                    WetDarken=0.68,
                ),
                concrete,
            ),
            "PlanterSoil": (
                m_pbr,
                dict(
                    BaseColor=(0.055, 0.036, 0.024),
                    Roughness=0.94,
                    RoughnessVariation=0.05,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.20,
                    AlbedoVariation=0.10,
                    NormalStrength=0.24,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.85,
                ),
                None,
            ),
            "PlanterFoliage": (
                m_fol,
                dict(
                    BaseColor=(0.14, 0.25, 0.085),
                    Roughness=0.48,
                    WetResponse=0.92,
                    WindWeight=0.24,
                    WindBaseHeightCm=45.0,
                    WindTopHeightCm=115.0,
                ),
                None,
            ),
            "PlanterGreenLeaf": (
                m_fol,
                dict(
                    BaseColor=(0.055, 0.160, 0.042),
                    Roughness=0.44,
                    WetResponse=0.92,
                    WindWeight=0.22,
                    WindBaseHeightCm=45.0,
                    WindTopHeightCm=115.0,
                ),
                None,
            ),
            "PlanterBlossomLeaf": (
                m_fol,
                dict(
                    # Vibrant California golden-yellow hibiscus flowers
                    BaseColor=(0.86, 0.56, 0.03),
                    Roughness=0.46,
                    WetResponse=0.88,
                    WindWeight=0.26,
                    WindBaseHeightCm=55.0,
                    WindTopHeightCm=120.0,
                ),
                None,
            ),
        },
        "prop_usc_slat_bench": {
            "BenchDarkMetal": (
                m_pbr,
                dict(
                    BaseColor=(0.040, 0.042, 0.046),
                    Roughness=0.36,
                    RoughnessVariation=0.05,
                    Metallic=0.76,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.03,
                    NormalStrength=0.05,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.38,
                ),
                None,
            ),
            "BenchSlatSteel": (
                m_pbr,
                dict(
                    BaseColor=(0.052, 0.055, 0.060),
                    Roughness=0.32,
                    RoughnessVariation=0.05,
                    Metallic=0.80,
                    SurfaceType=1.0,
                    TexScale=1.60,
                    AlbedoVariation=0.03,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.42,
                ),
                None,
            ),
        },
        "prop_usc_cs138_bench": {
            "BenchTavernGreen": (
                m_pbr,
                dict(
                    # Official USC Victor Stanley CS-138 Tavern Green (#1E2C24) satin powder-coat steel & ductile iron
                    BaseColor=(0.018, 0.038, 0.024),
                    Roughness=0.36,
                    RoughnessVariation=0.05,
                    Metallic=0.62,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.03,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.42,
                ),
                None,
            ),
        },
        "prop_usc_single_bin": {
            "BinTavernGreen": (
                m_pbr,
                dict(
                    # Official USC Victor Stanley NSDC-36 / S-42 Tavern Green (#1D2B22) vertical-bar steel
                    BaseColor=(0.016, 0.036, 0.022),
                    Roughness=0.38,
                    RoughnessVariation=0.05,
                    Metallic=0.62,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.03,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.40,
                ),
                None,
            ),
            "BinLinerBlack": (
                m_pbr,
                dict(
                    BaseColor=(0.018, 0.019, 0.021),
                    Roughness=0.66,
                    RoughnessVariation=0.06,
                    Metallic=0.06,
                    SurfaceType=2.0,
                    TexScale=1.80,
                    AlbedoVariation=0.03,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
            "BinRecycleBadge": (
                m_pbr,
                dict(
                    # Subtle USC campus blue-green recycling wrap placard strip on upper ring
                    BaseColor=(0.035, 0.20, 0.36),
                    Roughness=0.40,
                    RoughnessVariation=0.04,
                    Metallic=0.14,
                    SurfaceType=1.0,
                    TexScale=1.20,
                    AlbedoVariation=0.03,
                    NormalStrength=0.04,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_usc_dual_bin": {
            "BinTavernGreen": (
                m_pbr,
                dict(
                    # Official USC Victor Stanley NSDC-36 / S-42 Tavern Green (#1D2B22) paired cylindrical bins
                    BaseColor=(0.016, 0.036, 0.022),
                    Roughness=0.38,
                    RoughnessVariation=0.05,
                    Metallic=0.62,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.03,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.40,
                ),
                None,
            ),
            "BinLinerBlack": (
                m_pbr,
                dict(
                    BaseColor=(0.018, 0.019, 0.021),
                    Roughness=0.66,
                    RoughnessVariation=0.06,
                    Metallic=0.06,
                    SurfaceType=2.0,
                    TexScale=1.80,
                    AlbedoVariation=0.03,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
            "BinRecycleBadge": (
                m_pbr,
                dict(
                    BaseColor=(0.035, 0.20, 0.36),
                    Roughness=0.40,
                    RoughnessVariation=0.04,
                    Metallic=0.14,
                    SurfaceType=1.0,
                    TexScale=1.20,
                    AlbedoVariation=0.03,
                    NormalStrength=0.04,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
        },
        "prop_usc_cast_bollard": {
            "BollardCastIron": (
                m_pbr,
                dict(
                    BaseColor=(0.064, 0.055, 0.048),
                    Roughness=0.40,
                    RoughnessVariation=0.06,
                    Metallic=0.68,
                    SurfaceType=1.0,
                    TexScale=1.40,
                    AlbedoVariation=0.04,
                    NormalStrength=0.08,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.35,
                ),
                None,
            ),
            "BollardBronzeBand": (
                m_pbr,
                dict(
                    BaseColor=(0.18, 0.14, 0.095),
                    Roughness=0.34,
                    RoughnessVariation=0.05,
                    Metallic=0.78,
                    SurfaceType=1.0,
                    TexScale=1.50,
                    AlbedoVariation=0.04,
                    NormalStrength=0.06,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.30,
                ),
                None,
            ),
        },
        "prop_socal_pine_tall": {
            "PineBark": (
                m_pbr,
                dict(
                    # Warm reddish-brown furrowed Canary/Aleppo pine trunk
                    BaseColor=(0.155, 0.078, 0.046),
                    Roughness=0.88,
                    RoughnessVariation=0.08,
                    Metallic=0.0,
                    SurfaceType=0.0,
                    TexScale=1.60,
                    AlbedoVariation=0.10,
                    NormalStrength=0.32,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.82,
                ),
                None,
            ),
            "PineFoliage": (
                m_fol,
                dict(
                    # Deep Mediterranean pine-emerald interior boughs
                    BaseColor=(0.038, 0.108, 0.032),
                    Roughness=0.52,
                    WetResponse=0.92,
                    WindWeight=0.72,
                    WindBaseHeightCm=950.0,
                    WindTopHeightCm=2400.0,
                ),
                None,
            ),
            "PineCrownFoliage": (
                m_fol,
                dict(
                    # Sunlit California pine-emerald outer crown needles
                    BaseColor=(0.064, 0.148, 0.045),
                    Roughness=0.50,
                    WetResponse=0.92,
                    WindWeight=0.82,
                    WindBaseHeightCm=1100.0,
                    WindTopHeightCm=2450.0,
                ),
                None,
            ),
        },
        "prop_socal_fan_palm": {
            "PalmTrunk": (
                m_pbr,
                dict(
                    BaseColor=(0.175, 0.145, 0.115),
                    Roughness=0.88,
                    RoughnessVariation=0.07,
                    Metallic=0.0,
                    SurfaceType=0.0,
                    TexScale=1.80,
                    AlbedoVariation=0.09,
                    NormalStrength=0.28,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.80,
                ),
                None,
            ),
            "PalmThatch": (
                m_pbr,
                dict(
                    BaseColor=(0.26, 0.185, 0.095),
                    Roughness=0.92,
                    RoughnessVariation=0.06,
                    Metallic=0.0,
                    SurfaceType=2.0,
                    TexScale=2.20,
                    AlbedoVariation=0.09,
                    NormalStrength=0.26,
                    JointWidth=0.0,
                    JointDarken=0.0,
                    WetResponse=0.80,
                ),
                None,
            ),
            "PalmFoliage": (
                m_fol,
                dict(
                    # Rich Southern California Washingtonia fan palm green
                    BaseColor=(0.078, 0.185, 0.050),
                    Roughness=0.46,
                    WetResponse=0.92,
                    WindWeight=0.88,
                    WindBaseHeightCm=1400.0,
                    WindTopHeightCm=1900.0,
                ),
                None,
            ),
        },
    }

    # Preserve animated fountain VFX masters if setup_fountain_fx.py has already been run!
    anim_water_path = "/Game/USC/Materials/VFX/M_EQuad_FountainWater"
    anim_jet_path = "/Game/USC/Materials/VFX/M_EQuad_FountainJetAnim"
    if EAL.does_asset_exist(anim_water_path):
        m_anim_water = unreal.load_asset(anim_water_path)
        if isinstance(m_anim_water, unreal.Material):
            specs["str_equad_fountain"]["FountainWater"] = (m_anim_water, {}, None)
    if EAL.does_asset_exist(anim_jet_path):
        m_anim_jet = unreal.load_asset(anim_jet_path)
        if isinstance(m_anim_jet, unreal.Material) and m_anim_jet.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_TRANSLUCENT:
            specs["str_equad_fountain"]["FountainFoamWater"] = (m_anim_jet, {}, None)

    built: dict[str, dict[str, unreal.MaterialInstanceConstant]] = {}
    for asset_id, slot_specs in specs.items():
        folder = f"{ARCH_ROOT}/{asset_id}"
        built[asset_id] = {}
        for slot_name, (parent, params, textures) in slot_specs.items():
            mi = _get_or_create_mic(folder, f"MI_Arch_{slot_name}", parent)
            _apply_params_and_save(mi, parent, params, textures=textures)
            built[asset_id][slot_name] = mi
    return built


def bind_plaza_assets(built: dict[str, dict[str, unreal.MaterialInstanceConstant]], glow_paths: dict[str, str]) -> dict:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    by_label = {a.get_actor_label(): a for a in ea.get_all_level_actors()}
    render_parts_mod = runpy.run_path(str(TOOLS_UNREAL / "landmark_render_parts.py"))

    glow_objs = {k: unreal.load_asset(v.split(".")[0]) for k, v in glow_paths.items()}
    bound_report = {}

    for asset_id in PLAZA_ASSET_IDS:
        manifest_path = REPO / "Art/Source/street" / asset_id / "asset.json"
        asset = json.loads(manifest_path.read_text(encoding="utf-8"))
        mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
        mesh = unreal.load_asset(mesh_path)
        _require(isinstance(mesh, unreal.StaticMesh), f"Missing mesh {mesh_path}")

        slot_map = dict(built.get(asset_id, {}))
        for sm in mesh.static_materials:
            sname = str(sm.material_slot_name)
            if sname in glow_objs:
                slot_map[sname] = glow_objs[sname]

        # Bind onto the source mesh itself so asset preview & re-placement match
        for idx, sm in enumerate(mesh.static_materials):
            sname = str(sm.material_slot_name)
            if sname in slot_map:
                mesh.set_material(idx, slot_map[sname])
        _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {mesh_path}")

        label = f"props_{asset_id}"
        actor = by_label.get(label)
        _require(actor is not None, f"Missing level actor {label}; run setup_street_props.py first")

        if asset["ue"].get("split_translucency"):
            refresh_res = render_parts_mod["refresh"](asset, rebuild=False, overrides=slot_map)
            verify_res = render_parts_mod["verify_placed"](asset)
            bound_report[asset_id] = {
                "slots": len(slot_map),
                "split_verified": True,
                "triangles": verify_res["triangles"],
                "blend_modes": verify_res["blend_modes"],
            }
        else:
            comp = actor.get_editor_property("instances")
            comp.modify()
            for idx, sm in enumerate(mesh.static_materials):
                sname = str(sm.material_slot_name)
                if sname in slot_map:
                    comp.set_material(idx, slot_map[sname])
            wpo_dist = 0
            if asset_id in ("prop_socal_pine_tall", "prop_socal_fan_palm"):
                wpo_dist = 5500
                comp.set_editor_property("world_position_offset_disable_distance", 5500)
            elif asset_id in ("prop_equad_linear_planter", "prop_usc_bowl_planter"):
                wpo_dist = 2500
                comp.set_editor_property("world_position_offset_disable_distance", 2500)
            bound_report[asset_id] = {
                "slots": len(slot_map),
                "instances": actor.get_instance_count(),
                "wpo_disable_cm": wpo_dist,
            }

    del by_label, ea
    return bound_report


def main() -> dict:
    masters = ensure_masters()
    tex_sets = {
        "precast_concrete": _sync_pbr_triplet("T_USC_PrecastConcrete"),
        "buff_sandstone": _sync_pbr_triplet("T_USC_BuffSandstone"),
    }
    glow_paths = calibrate_plaza_glows(masters["M_PropGlow"])
    built = build_asset_materials(masters, tex_sets)
    bound = bind_plaza_assets(built, glow_paths)

    # Re-apply setup_weather.py so plaza acorn globes (3.60 m), bollard pole lamps (2.80 m),
    # and fountain uplights (0.55-0.98 m) align physically with 100% cast_shadows=False!
    weather_res = runpy.run_path(
        str(TOOLS_UNREAL / "setup_weather.py"),
        run_name="__main__",
        init_globals={"CAPTURE_PRESET": "clear_afternoon", "CAPTURE_DISTRICT": "equad"},
    )["RESULT"]

    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    _require(levels.save_current_level(), "Failed to save L_EQuad after plaza LookDev")
    _require(unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True), "Failed to save dirty packages")

    return {
        "status": "ok",
        "assets_calibrated": len(bound),
        "glows": glow_paths,
        "bound": bound,
        "weather_rig": weather_res.get("rig_counts"),
        "weather_final_counts": weather_res.get("final_counts"),
    }


if __name__ == "__main__":
    RESULT = main()
