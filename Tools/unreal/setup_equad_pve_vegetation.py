"""USC Southern California UE 5.9 PVE Nanite Foliage + Dynamic Wind Builder & eQuad Deployer.

Builds 100% self-contained `/Game/USC/Assets/vegetation/` PVE Nanite Foliage SkeletalMesh assets
using UE 5.9 `ProceduralVegetationEditor` + `DynamicWind` (reusing the proven `M_PVE_WeatherFoliage`,
`M_PVE_FlowerBlossom`, `DW_WindTransformProvider`, `PVE_Wind_Tree`, and `PVE_Wind_GroundScatter`
architecture from `Tools/unreal/build_pve_vegetation.py`) and deploys them across USC Epstein Family
Engineering Plaza (eQuad) via tagged `AUSCDynamicWindTreeActor` actors (`USC.PVEVegetation`,
`is_spatially_loaded=False`) with ZERO building-wall overlap and ZERO walk-loop obstruction:

  1. SKM_PVE_USCMagnolia     — Dense glossy evergreen `Magnolia grandiflora` shade tree (~10.2 m,
                               clear trunk >= 3.6 m, envelope <= 2.75 m) lining Central Lawn North
                               & South planting strips (8 trees).
  2. SKM_PVE_USCSycamore     — Pale-mottled-bark California Sycamore / London Plane (~11.0 m,
                               clear trunk >= 3.8 m, envelope <= 2.95 m) framing Olin East, Biegler
                               NW, and HEDCO SW courtyards (4 trees).
  3. SKM_PVE_USCEQuadShrub   — Manicured evergreen campus shrub (0.68-0.88 m, collision=NONE,
                               GroundScatter wind) filling all 3 cantilevered concrete seat-wall
                               planters (Z=0.36 m) plus Central Lawn, Olin East, NW Terrace, and
                               HEDCO SW foundation borders.
  4. SKM_PVE_USCHibiscusClump — Southern California flowering clumps (0.50-0.65 m, collision=NONE,
                               GroundScatter wind) rendered in Golden-Yellow Hibiscus (#F5B700)
                               and USC Cardinal-Red Begonia (#D41B32) across the 3 seat planters,
                               Neil Armstrong's bronze statue base (2.7, -17.1), and NW Terrace.

Run inside live Unreal Editor via MCP execute_python:
    import sys, importlib
    sys.path.insert(0, r"E:\\USCViterbi\\Tools\\unreal")
    import setup_equad_pve_vegetation as pve
    importlib.reload(pve)
    res = await pve.build_and_deploy()
"""

from __future__ import annotations

import asyncio
import json
import math
import sys
from pathlib import Path

import unreal

TOOLS_UNREAL = Path(__file__).resolve().parent
if str(TOOLS_UNREAL) not in sys.path:
    sys.path.insert(0, str(TOOLS_UNREAL))

import build_pve_vegetation as bpv  # noqa: E402

VEG_ROOT = "/Game/USC/Assets/vegetation"
SHARED_DIR = f"{VEG_ROOT}/PVE_Shared"
MAT_DIR = f"{SHARED_DIR}/Materials"

MAGNOLIA_DIR = f"{VEG_ROOT}/pve_usc_magnolia"
SYCAMORE_DIR = f"{VEG_ROOT}/pve_usc_sycamore"
SHRUB_DIR = f"{VEG_ROOT}/pve_usc_equad_shrub"
HIBISCUS_DIR = f"{VEG_ROOT}/pve_usc_hibiscus"

PVE_TAG = "USC.PVEVegetation"

# USC eQuad orthonormal grid basis (heading_u = 118.13 deg ESE, heading_v = 28.13 deg NNE)
UX, UY = 0.8819, -0.4715
VX, VY = 0.4715, 0.8819
HDG_ESE = 118.13
HDG_NNE = 28.13
HDG_SSW = 208.13

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def _require(cond, msg: str):
    if not cond:
        raise RuntimeError(msg)


def _uv_to_xy(u: float, v: float) -> tuple[float, float]:
    return (u * UX + v * VX, u * UY + v * VY)


def _enu_to_ue(x_m: float, y_m: float, z_m: float = 0.0) -> unreal.Vector:
    return unreal.Vector(100.0 * x_m, -100.0 * y_m, 100.0 * z_m)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _load_or_create_mic(folder: str, name: str, parent_mat: unreal.Material) -> unreal.MaterialInstanceConstant:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Failed to load/create MIC {path}")
    MEL.set_material_instance_parent(mi, parent_mat)
    return mi


def build_usc_shared_assets() -> dict:
    """Build self-contained /Game/USC/Assets/vegetation/PVE_Shared DynamicWind & SoCal materials."""
    _ensure_dir(SHARED_DIR)
    _ensure_dir(MAT_DIR)

    provider = bpv._dup_asset(bpv.SRC_WIND_PROVIDER, f"{SHARED_DIR}/DW_WindTransformProvider")
    wind_tree = bpv._dup_asset(bpv.SRC_WIND_TREE, f"{SHARED_DIR}/PVE_Wind_Tree")
    wind_ground = bpv._dup_asset(bpv.SRC_WIND_GROUND, f"{SHARED_DIR}/PVE_Wind_GroundScatter")

    # Build/refresh weather-aware PVE master materials
    pve_weather_master = (
        unreal.load_asset(f"{MAT_DIR}/M_PVE_WeatherFoliage")
        if EAL.does_asset_exist(f"{MAT_DIR}/M_PVE_WeatherFoliage")
        else bpv._build_pve_weather_foliage_master()
    )
    blossom_master_path = (
        f"{MAT_DIR}/M_PVE_FlowerBlossom"
        if EAL.does_asset_exist(f"{MAT_DIR}/M_PVE_FlowerBlossom")
        else bpv._build_flower_blossom_master()
    )
    blossom_master = unreal.load_asset(blossom_master_path)
    _require(isinstance(pve_weather_master, unreal.Material), "Missing M_PVE_WeatherFoliage")
    _require(isinstance(blossom_master, unreal.Material), "Missing M_PVE_FlowerBlossom")

    # 1. Magnolia grandiflora dark grey-brown smooth-plated bark + deep glossy dark-emerald foliage
    mag_bark = bpv._load_or_dup_mi(bpv.SRC_BARK_MI, f"{MAT_DIR}/MI_PVE_USCMagnoliaBark")
    MEL.set_material_instance_parent(mag_bark, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_BARK_MI, mag_bark, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(mag_bark, "DefaultLit Trunk", True)
    MEL.set_material_instance_static_switch_parameter_value(mag_bark, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(mag_bark, "use Noise Based Tint", True)
    MEL.set_material_instance_vector_parameter_value(mag_bark, "BaseColor Tint", unreal.LinearColor(0.36, 0.32, 0.27, 1.0))
    MEL.set_material_instance_vector_parameter_value(mag_bark, "BaseColor Noise Tint", unreal.LinearColor(0.24, 0.22, 0.19, 1.0))
    MEL.set_material_instance_vector_parameter_value(mag_bark, "BaseColor Controls", unreal.LinearColor(1.0, 1.25, 1.0, 0.0))
    MEL.set_material_instance_scalar_parameter_value(mag_bark, "Noise Tint Tiling", 2.0)
    MEL.set_material_instance_scalar_parameter_value(mag_bark, "WeatherWetResponse", 0.90)
    MEL.set_material_instance_scalar_parameter_value(mag_bark, "WeatherWetDarken", 0.56)
    MEL.set_material_instance_scalar_parameter_value(mag_bark, "WeatherWetRoughMul", 0.42)
    MEL.set_material_instance_scalar_parameter_value(mag_bark, "WeatherWetSpecBoost", 0.12)
    MEL.update_material_instance(mag_bark)
    EAL.save_loaded_asset(mag_bark, False)

    mag_leaf = bpv._load_or_dup_mi(bpv.SRC_LEAF_MI, f"{MAT_DIR}/MI_PVE_USCMagnoliaLeaf")
    MEL.set_material_instance_parent(mag_leaf, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_LEAF_MI, mag_leaf, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(mag_leaf, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(mag_leaf, "Seasons", False)
    MEL.set_material_instance_static_switch_parameter_value(mag_leaf, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(mag_leaf, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(mag_leaf, "Tint Translucency", True)
    # Deep glossy dark-emerald Magnolia grandiflora foliage matching equad_lawn_vivian_01.jpg
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "BaseColor Tint", unreal.LinearColor(0.17, 0.33, 0.14, 1.0))
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "BaseColor Controls", unreal.LinearColor(1.0, 1.15, 1.0, 0.0))
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.08, 0.92, 0.0))
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "Translucency Tint", unreal.LinearColor(0.32, 0.54, 0.14, 1.0))
    MEL.set_material_instance_vector_parameter_value(mag_leaf, "Translucency Controls", unreal.LinearColor(1.0, 1.40, 1.0, 0.0))
    MEL.set_material_instance_scalar_parameter_value(mag_leaf, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(mag_leaf, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(mag_leaf, "WeatherWetRoughMul", 0.28)
    MEL.set_material_instance_scalar_parameter_value(mag_leaf, "WeatherWetSpecBoost", 0.24)
    MEL.update_material_instance(mag_leaf)
    EAL.save_loaded_asset(mag_leaf, False)

    # 2. California Sycamore / London Plane pale mottled bark + airy bright olive-green canopy
    syc_bark = bpv._load_or_dup_mi(bpv.SRC_BARK_MI, f"{MAT_DIR}/MI_PVE_USCSycamoreBark")
    MEL.set_material_instance_parent(syc_bark, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_BARK_MI, syc_bark, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(syc_bark, "DefaultLit Trunk", True)
    MEL.set_material_instance_static_switch_parameter_value(syc_bark, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(syc_bark, "use Noise Based Tint", True)
    MEL.set_material_instance_vector_parameter_value(syc_bark, "BaseColor Tint", unreal.LinearColor(0.86, 0.84, 0.74, 1.0))
    MEL.set_material_instance_vector_parameter_value(syc_bark, "BaseColor Noise Tint", unreal.LinearColor(0.54, 0.58, 0.45, 1.0))
    MEL.set_material_instance_vector_parameter_value(syc_bark, "BaseColor Controls", unreal.LinearColor(1.0, 1.55, 1.05, 0.0))
    MEL.set_material_instance_scalar_parameter_value(syc_bark, "Noise Tint Tiling", 2.4)
    MEL.set_material_instance_scalar_parameter_value(syc_bark, "WeatherWetResponse", 0.90)
    MEL.set_material_instance_scalar_parameter_value(syc_bark, "WeatherWetDarken", 0.58)
    MEL.set_material_instance_scalar_parameter_value(syc_bark, "WeatherWetRoughMul", 0.42)
    MEL.set_material_instance_scalar_parameter_value(syc_bark, "WeatherWetSpecBoost", 0.10)
    MEL.update_material_instance(syc_bark)
    EAL.save_loaded_asset(syc_bark, False)

    syc_leaf = bpv._load_or_dup_mi(bpv.SRC_LEAF_MI, f"{MAT_DIR}/MI_PVE_USCSycamoreLeaf")
    MEL.set_material_instance_parent(syc_leaf, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_LEAF_MI, syc_leaf, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(syc_leaf, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(syc_leaf, "Seasons", False)
    MEL.set_material_instance_static_switch_parameter_value(syc_leaf, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(syc_leaf, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(syc_leaf, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "BaseColor Tint", unreal.LinearColor(0.52, 0.66, 0.34, 1.0))
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "BaseColor Controls", unreal.LinearColor(1.0, 1.42, 1.05, 0.0))
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.28, 1.0, 0.0))
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "Translucency Tint", unreal.LinearColor(0.70, 0.84, 0.24, 1.0))
    MEL.set_material_instance_vector_parameter_value(syc_leaf, "Translucency Controls", unreal.LinearColor(1.0, 1.52, 1.0, 0.0))
    MEL.set_material_instance_scalar_parameter_value(syc_leaf, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(syc_leaf, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(syc_leaf, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(syc_leaf, "WeatherWetSpecBoost", 0.20)
    MEL.update_material_instance(syc_leaf)
    EAL.save_loaded_asset(syc_leaf, False)

    # 3. USC Campus Evergreen Hedge Shrub (pittosporum / boxwood dark vibrant green)
    shrub_leaf = bpv._load_or_dup_mi(bpv.SRC_LEAF_MI, f"{MAT_DIR}/MI_PVE_USCEQuadShrubLeaf")
    MEL.set_material_instance_parent(shrub_leaf, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_LEAF_MI, shrub_leaf, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf, "Seasons", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "BaseColor Tint", unreal.LinearColor(0.32, 0.52, 0.24, 1.0))
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "BaseColor Controls", unreal.LinearColor(1.0, 1.35, 1.05, 0.0))
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.25, 1.0, 0.0))
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "Translucency Tint", unreal.LinearColor(0.50, 0.72, 0.20, 1.0))
    MEL.set_material_instance_vector_parameter_value(shrub_leaf, "Translucency Controls", unreal.LinearColor(1.0, 1.45, 1.0, 0.0))
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf, "WeatherWetSpecBoost", 0.22)
    MEL.update_material_instance(shrub_leaf)
    EAL.save_loaded_asset(shrub_leaf, False)

    shrub_bark = bpv._load_or_dup_mi(bpv.SRC_BARK_MI, f"{MAT_DIR}/MI_PVE_USCEQuadShrubBark")
    MEL.set_material_instance_parent(shrub_bark, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_BARK_MI, shrub_bark, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(shrub_bark, "DefaultLit Trunk", True)
    MEL.set_material_instance_static_switch_parameter_value(shrub_bark, "Tint BaseColor", True)
    MEL.set_material_instance_vector_parameter_value(shrub_bark, "BaseColor Tint", unreal.LinearColor(0.34, 0.30, 0.24, 1.0))
    MEL.set_material_instance_scalar_parameter_value(shrub_bark, "WeatherWetResponse", 0.90)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark, "WeatherWetDarken", 0.56)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark, "WeatherWetRoughMul", 0.42)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark, "WeatherWetSpecBoost", 0.10)
    MEL.update_material_instance(shrub_bark)
    EAL.save_loaded_asset(shrub_bark, False)

    # 4. Southern California Hibiscus & Begonia Clumps: glossy green leaves + Golden-Yellow Hibiscus (#F5B700) + USC Cardinal-Red Begonia (#D41B32)
    flower_leaf = bpv._load_or_dup_mi(bpv.SRC_PLANT_MI, f"{MAT_DIR}/MI_PVE_USCHibiscusLeaf")
    MEL.set_material_instance_parent(flower_leaf, pve_weather_master)
    bpv._sync_mi_textures_from_source(bpv.SRC_PLANT_MI, flower_leaf, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "BaseColor Tint", unreal.LinearColor(0.30, 0.50, 0.22, 1.0))
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "BaseColor Controls", unreal.LinearColor(1.0, 1.35, 1.05, 0.0))
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.25, 1.0, 0.0))
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "Translucency Tint", unreal.LinearColor(0.45, 0.68, 0.20, 1.0))
    MEL.set_material_instance_vector_parameter_value(flower_leaf, "Translucency Controls", unreal.LinearColor(1.0, 1.40, 1.0, 0.0))
    MEL.set_material_instance_scalar_parameter_value(flower_leaf, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf, "WeatherWetSpecBoost", 0.22)
    MEL.update_material_instance(flower_leaf)
    EAL.save_loaded_asset(flower_leaf, False)

    hibiscus_blossom = _load_or_create_mic(MAT_DIR, "MI_PVE_USCHibiscusBlossom", blossom_master)
    MEL.set_material_instance_vector_parameter_value(hibiscus_blossom, "BlossomColor", unreal.LinearColor(0.92, 0.48, 0.008, 1.0))
    MEL.set_material_instance_vector_parameter_value(hibiscus_blossom, "BlossomHighlight", unreal.LinearColor(1.0, 0.80, 0.16, 1.0))
    MEL.update_material_instance(hibiscus_blossom)
    EAL.save_loaded_asset(hibiscus_blossom, False)

    begonia_blossom = _load_or_create_mic(MAT_DIR, "MI_PVE_USCBegoniaBlossom", blossom_master)
    MEL.set_material_instance_vector_parameter_value(begonia_blossom, "BlossomColor", unreal.LinearColor(0.68, 0.014, 0.042, 1.0))
    MEL.set_material_instance_vector_parameter_value(begonia_blossom, "BlossomHighlight", unreal.LinearColor(0.96, 0.18, 0.28, 1.0))
    MEL.update_material_instance(begonia_blossom)
    EAL.save_loaded_asset(begonia_blossom, False)

    return {
        "provider": provider.get_path_name(),
        "wind_tree": wind_tree.get_path_name(),
        "wind_ground": wind_ground.get_path_name(),
        "mag_bark": mag_bark.get_path_name(),
        "mag_leaf": mag_leaf.get_path_name(),
        "syc_bark": syc_bark.get_path_name(),
        "syc_leaf": syc_leaf.get_path_name(),
        "shrub_bark": shrub_bark.get_path_name(),
        "shrub_leaf": shrub_leaf.get_path_name(),
        "flower_leaf": flower_leaf.get_path_name(),
        "hibiscus_blossom": hibiscus_blossom.get_path_name(),
        "begonia_blossom": begonia_blossom.get_path_name(),
    }


def _skm_info(skm_path: str) -> dict:
    skm = unreal.load_asset(skm_path)
    _require(isinstance(skm, unreal.SkeletalMesh), f"Missing SKM: {skm_path}")
    b = skm.get_bounds()
    z_min = float(b.origin.z - b.box_extent.z)
    z_max = float(b.origin.z + b.box_extent.z)
    ns = skm.get_editor_property("nanite_settings")
    return {
        "mesh_path": skm.get_path_name(),
        "nanite_enabled": bool(ns.get_editor_property("enabled")),
        "raw_height_cm": round(z_max - z_min, 1),
        "raw_max_radius_cm": round(
            max(abs(float(b.origin.x)) + float(b.box_extent.x), abs(float(b.origin.y)) + float(b.box_extent.y)), 1
        ),
        "slots": [str(m.material_slot_name) for m in skm.get_editor_property("materials")],
    }


async def _build_usc_tree(
    *,
    out_dir: str,
    graph_name: str,
    mesh_name: str,
    bark_mat_path: str,
    leaf_mat_path: str,
    cfg: dict,
    shared: dict,
    force: bool = False,
) -> dict:
    skm_path = f"{out_dir}/{mesh_name}"
    if not force and EAL.does_asset_exist(skm_path):
        info = _skm_info(skm_path)
        info["reused_existing"] = True
        return info

    _ensure_dir(out_dir)
    parts_dir = f"{out_dir}/Parts"
    twig_refs = bpv._duplicate_parts_with_material(
        bpv.SRC_TREE_PARTS,
        [f"Leaf_Twig_0{i}" for i in range(1, 6)],
        parts_dir,
        leaf_mat_path,
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{out_dir}/{graph_name}"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(bpv.SRC_TREE_GRAPH)
    pve_asset = pve_sub.create_graph(graph_name, out_dir, sample)
    g = bpv._as_graph(pve_sub, pve_asset)

    for disable_name in ("ProceduralVegetationCarve_1", "Manual Edit_0"):
        nd = bpv._find_node(g, disable_name)
        if nd is not None:
            bpv._patch_node(pcg_sub, nd, {"bEnabled": False})

    g0 = bpv._find_node(g, "ProceduralVegetationGrower_0")
    gp0 = bpv._get_node_prop(g0, "growerParams")["growerParams"]
    gp0["growthCycles"] = cfg["growth_cycles"]
    gp0["randomSeed"] = cfg["random_seed"]
    tg0 = gp0["trunkGrowth"]
    tg0["incrementalRadius"] = cfg["incremental_radius"]
    tg0["plantTargetLength"] = cfg["plant_target_length"]
    tg0["branchTargetLength"] = cfg["branch_target_length"]
    tg0["branchScale"] = cfg["branch_scale"]
    tg0["axillaryParentGrowth"] = cfg["axillary_parent_growth"]
    tg0["axillaryChildGrowth"] = cfg["axillary_child_growth"]
    tg0["axillaryRampBasis"] = "PlantTargetLength"
    tg0["bAxillaryUseChildGradient"] = True
    tg0["axillaryPriorityGradient"]["editorCurveData"]["keys"] = [
        bpv._make_curve_key(0.00, 0.00),
        bpv._make_curve_key(cfg["bare_trunk_end"], 0.00),
        bpv._make_curve_key(cfg["crown_ramp_start"], 0.86),
        bpv._make_curve_key(0.68, 0.94),
        bpv._make_curve_key(1.00, 1.00),
    ]
    tg0["axillaryPriorityChildGradient"]["editorCurveData"]["keys"] = [
        bpv._make_curve_key(0.00, 0.72),
        bpv._make_curve_key(0.50, 0.88),
        bpv._make_curve_key(1.00, 0.96),
    ]
    gp0["auxin"]["radicalAuxin"] = 0.42
    gp0["auxin"]["apicalDominance"] = 0.22
    gp0["bBranchAuxinConditionSameAsTrunk"] = False
    gp0["branchAuxin"]["radicalAuxin"] = 0.0
    gp0["phyllotaxy"]["axilAngle"] = cfg["trunk_axil_angle"]
    gp0["branchPhyllotaxy"]["axilAngle"] = cfg["branch_axil_angle"]
    gp0["bifurcation"]["bEnableBifurcation"] = True
    gp0["bifurcation"]["splitAngle"] = cfg["split_angle"]
    gp0["bifurcation"]["splitThreshold"] = cfg["split_threshold"]
    gp0["bifurcation"]["cytokininBuildup"] = cfg["cytokinin_buildup"]
    gp0["bifurcation"]["splitMin"] = 2
    gp0["bifurcation"]["splitMax"] = 3
    gp0["gravityParams"]["gravitationalForce"] = cfg["gravitational_force"]
    gp0["gravityParams"]["trunkReinforcement"] = cfg["trunk_reinforcement"]
    gp0["gravityParams"]["minGravitationalDot"] = cfg["min_grav_dot"]
    bpv._patch_node(pcg_sub, g0, {"growerParams": gp0})

    g3 = bpv._find_node(g, "ProceduralVegetationGrower_3")
    if g3 is not None:
        gp3 = bpv._get_node_prop(g3, "growerParams")["growerParams"]
        gp3["growthCycles"] = 3
        gp3["trunkGrowth"]["plantTargetLength"] = cfg["g3_plant_length"]
        gp3["phyllotaxy"]["axilAngle"] = cfg["trunk_axil_angle"]
        gp3["gravityParams"]["gravitationalForce"] = 2.0
        bpv._patch_node(pcg_sub, g3, {"growerParams": gp3})

    g4 = bpv._find_node(g, "ProceduralVegetationGrower_4")
    if g4 is not None:
        gp4 = bpv._get_node_prop(g4, "growerParams")["growerParams"]
        gp4["growthCycles"] = cfg["g4_cycles"]
        gp4["phyllotaxy"]["axilAngle"] = cfg["g4_axil_angle"]
        gp4["trunkGrowth"]["plantTargetLength"] = cfg["g4_plant_length"]
        gp4["trunkGrowth"]["axillaryPriorityGradient"]["editorCurveData"]["keys"] = [
            bpv._make_curve_key(0.00, 0.00),
            bpv._make_curve_key(cfg["g4_bare_end"], 0.00),
            bpv._make_curve_key(cfg["g4_bare_end"] + 0.08, 0.82),
            bpv._make_curve_key(1.00, 1.00),
        ]
        gp4["gravityParams"]["gravitationalForce"] = cfg["g4_grav_force"]
        gp4["gravityParams"]["minGravitationalDot"] = cfg["min_grav_dot"]
        bpv._patch_node(pcg_sub, g4, {"growerParams": gp4})

    grav = bpv._find_node(g, "ProceduralVegetationGravity_0")
    if grav is not None:
        gv = bpv._get_node_prop(grav, "gravitySettings")["gravitySettings"]
        gv["mode"] = "Gravity"
        gv["direction"] = {"x": 0.0, "y": 0.0, "z": 1.0}
        gv["gravity"] = cfg["upward_vase_strength"]
        gv["angleCorrection"] = cfg["upward_angle_correction"]
        bpv._patch_node(pcg_sub, grav, {"gravitySettings": gv})

    graft_dist = bpv._find_node(g, "GraftDistributor_0")
    if graft_dist is not None:
        ps = bpv._get_node_prop(graft_dist, "parametricSettings")["parametricSettings"]
        ps["spacingSettings"]["branchDensity"] = cfg["graft_density"]
        ps["spacingSettings"]["relativeStart"] = cfg["graft_rel_start"]
        ps["angleSettings"]["axilAngle"] = cfg["graft_axil_angle"]
        ps["scaleSettings"]["baseScale"] = cfg["graft_base_scale"]
        bpv._patch_node(pcg_sub, graft_dist, {"parametricSettings": ps})

    mesher = bpv._find_node(g, "ProceduralVegetationMesher_0")
    bpv._splice_object_interaction(
        g, grav, mesher, [bpv._make_cylinder_envelope_collider(cfg["envelope_radius_cm"])], downstream_in_pin="In"
    )

    fd = bpv._find_node(g, "ProceduralVegetationFoliageDistributor_0")
    if fd is not None:
        fd.get_settings().set_editor_property("mode", unreal.PVDistributionSettingsMode.PARAMETRIC_SETTINGS)
        ps = bpv._get_node_prop(fd, "parametricSettings")["parametricSettings"]
        ps["spacingSettings"]["branchDensity"] = cfg["foliage_branch_density"]
        ps["spacingSettings"]["relativeStart"] = cfg["foliage_rel_start"]
        ps["spacingSettings"]["relativeEnd"] = 1.0
        ps["spacingSettings"]["limitStartGeneration"] = True
        ps["spacingSettings"]["startGeneration"] = 1
        ps["spacingSettings"]["limitEndGeneration"] = False
        ps["spacingSettings"]["spacingBasis"] = "Plant"
        ps["angleSettings"]["axilAngle"] = 48.0
        ps["angleSettings"]["randomizeAxilAngleMinimum"] = -15.0
        ps["angleSettings"]["randomizeAxilAngleMaximum"] = 15.0
        ps["scaleSettings"]["baseScale"] = cfg["foliage_base_scale"]
        ps["scaleSettings"]["randomizeScaleMinimum"] = 0.80
        ps["scaleSettings"]["randomizeScaleMaximum"] = 1.24
        ps["scaleSettings"]["scaleRamp"]["editorCurveData"]["keys"] = [
            bpv._make_curve_key(0.00, 0.84),
            bpv._make_curve_key(0.50, 1.00),
            bpv._make_curve_key(1.00, 0.80),
        ]
        bpv._patch_node(pcg_sub, fd, {"parametricSettings": ps})

    bpv._repoint_foliage_palette(pcg_sub, bpv._find_node(g, "ProceduralVegetationFoliage_0"), twig_refs)
    bpv._repoint_mesher_bark(pcg_sub, mesher, bark_mat_path)

    res = await bpv._execute_and_export(
        pve_sub,
        pve_asset,
        out_dir,
        mesh_name,
        unreal.PVCollisionGeneration.TRUNK_ONLY,
        shared["wind_tree"],
    )
    skm = unreal.load_asset(res["mesh_path"])
    bark_mat = unreal.load_asset(bark_mat_path)
    if isinstance(skm, unreal.SkeletalMesh) and bark_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        bark_name = bark_mat.get_name()
        for m in mats:
            if m.material_interface and (
                "Bark" in m.material_interface.get_name()
                or "/ProceduralVegetationEditor/" in m.material_interface.get_path_name()
            ):
                m.set_editor_property("material_interface", bark_mat)
                m.set_editor_property("material_slot_name", unreal.Name(bark_name))
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            res["plugin_asset_deps"] = bpv._check_plugin_deps(skm.get_path_name())
    return res


async def build_usc_magnolia(shared: dict, force: bool = False) -> dict:
    cfg = {
        "random_seed": 4219,
        "growth_cycles": 44,
        "plant_target_length": 15.0,
        "branch_target_length": 2.9,
        "branch_scale": 0.66,
        "incremental_radius": 0.0054,
        "axillary_parent_growth": 1.22,
        "axillary_child_growth": 1.32,
        "bare_trunk_end": 0.35,
        "crown_ramp_start": 0.41,
        "trunk_axil_angle": 40.0,
        "branch_axil_angle": 42.0,
        "split_angle": 36.0,
        "split_threshold": 0.32,
        "cytokinin_buildup": 0.34,
        "gravitational_force": 1.8,
        "trunk_reinforcement": 0.93,
        "min_grav_dot": 0.58,
        "g3_plant_length": 2.3,
        "graft_density": 15,
        "graft_rel_start": 0.43,
        "graft_axil_angle": 48.0,
        "graft_base_scale": 0.78,
        "g4_cycles": 4,
        "g4_plant_length": 5.2,
        "g4_axil_angle": 46.0,
        "g4_bare_end": 0.40,
        "g4_grav_force": 1.1,
        "upward_vase_strength": 2.15,
        "upward_angle_correction": 0.35,
        "envelope_radius_cm": 275.0,
        "foliage_branch_density": 54,
        "foliage_rel_start": 0.44,
        "foliage_base_scale": 1.56,
    }
    return await _build_usc_tree(
        out_dir=MAGNOLIA_DIR,
        graph_name="PVE_USCMagnolia",
        mesh_name="SKM_PVE_USCMagnolia",
        bark_mat_path=shared["mag_bark"],
        leaf_mat_path=shared["mag_leaf"],
        cfg=cfg,
        shared=shared,
        force=force,
    )


async def build_usc_sycamore(shared: dict, force: bool = False) -> dict:
    cfg = {
        "random_seed": 8141,
        "growth_cycles": 45,
        "plant_target_length": 15.6,
        "branch_target_length": 3.0,
        "branch_scale": 0.65,
        "incremental_radius": 0.0052,
        "axillary_parent_growth": 1.24,
        "axillary_child_growth": 1.34,
        "bare_trunk_end": 0.37,
        "crown_ramp_start": 0.43,
        "trunk_axil_angle": 36.0,
        "branch_axil_angle": 38.0,
        "split_angle": 35.0,
        "split_threshold": 0.33,
        "cytokinin_buildup": 0.33,
        "gravitational_force": 1.9,
        "trunk_reinforcement": 0.94,
        "min_grav_dot": 0.59,
        "g3_plant_length": 2.4,
        "graft_density": 14,
        "graft_rel_start": 0.46,
        "graft_axil_angle": 46.0,
        "graft_base_scale": 0.78,
        "g4_cycles": 4,
        "g4_plant_length": 5.5,
        "g4_axil_angle": 45.0,
        "g4_bare_end": 0.43,
        "g4_grav_force": 1.1,
        "upward_vase_strength": 1.85,
        "upward_angle_correction": 0.34,
        "envelope_radius_cm": 295.0,
        "foliage_branch_density": 46,
        "foliage_rel_start": 0.47,
        "foliage_base_scale": 1.48,
    }
    return await _build_usc_tree(
        out_dir=SYCAMORE_DIR,
        graph_name="PVE_USCSycamore",
        mesh_name="SKM_PVE_USCSycamore",
        bark_mat_path=shared["syc_bark"],
        leaf_mat_path=shared["syc_leaf"],
        cfg=cfg,
        shared=shared,
        force=force,
    )


async def build_usc_shrub(shared: dict, force: bool = False) -> dict:
    skm_path = f"{SHRUB_DIR}/SKM_PVE_USCEQuadShrub"
    if not force and EAL.does_asset_exist(skm_path):
        info = _skm_info(skm_path)
        info["reused_existing"] = True
        return info

    _ensure_dir(SHRUB_DIR)
    parts_dir = f"{SHRUB_DIR}/Parts"
    twig_refs = bpv._duplicate_parts_with_material(
        bpv.SRC_TREE_PARTS,
        ["Leaf_Twig_01", "Leaf_Twig_04"],
        parts_dir,
        shared["shrub_leaf"],
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{SHRUB_DIR}/PVE_USCEQuadShrub"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(bpv.SRC_SHRUB_GRAPH)
    pve_asset = pve_sub.create_graph("PVE_USCEQuadShrub", SHRUB_DIR, sample)
    g = bpv._as_graph(pve_sub, pve_asset)

    g0 = bpv._find_node(g, "ProceduralVegetationGrower_0")
    gp0 = bpv._get_node_prop(g0, "growerParams")["growerParams"]
    gp0["growthCycles"] = 16
    gp0["randomSeed"] = 5107
    gp0["trunkGrowth"]["plantTargetLength"] = 1.65
    gp0["trunkGrowth"]["branchTargetLength"] = 0.95
    gp0["trunkGrowth"]["segmentLength"] = 0.08
    gp0["trunkGrowth"]["branchScale"] = 1.38
    gp0["auxin"]["apicalDominance"] = 0.05
    gp0["phyllotaxy"]["axilAngle"] = 54.0
    bpv._patch_node(pcg_sub, g0, {"growerParams": gp0})

    bpv._repoint_foliage_palette(pcg_sub, bpv._find_node(g, "ProceduralVegetationFoliage_0"), twig_refs)
    bpv._repoint_mesher_bark(pcg_sub, bpv._find_node(g, "ProceduralVegetationMesher_0"), shared["shrub_bark"])

    res = await bpv._execute_and_export(
        pve_sub,
        pve_asset,
        SHRUB_DIR,
        "SKM_PVE_USCEQuadShrub",
        unreal.PVCollisionGeneration.NONE,
        shared["wind_ground"],
    )
    skm = unreal.load_asset(res["mesh_path"])
    bark_mat = unreal.load_asset(shared["shrub_bark"])
    if isinstance(skm, unreal.SkeletalMesh) and bark_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for m in mats:
            if m.material_interface and (
                "Bark" in m.material_interface.get_name()
                or "/ProceduralVegetationEditor/" in m.material_interface.get_path_name()
            ):
                m.set_editor_property("material_interface", bark_mat)
                m.set_editor_property("material_slot_name", unreal.Name("MI_PVE_USCEQuadShrubBark"))
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            res["plugin_asset_deps"] = bpv._check_plugin_deps(skm.get_path_name())
    return res


async def build_usc_hibiscus_clump(shared: dict, force: bool = False) -> dict:
    skm_path = f"{HIBISCUS_DIR}/SKM_PVE_USCHibiscusClump"
    if not force and EAL.does_asset_exist(skm_path):
        info = _skm_info(skm_path)
        info["reused_existing"] = True
        return info

    _ensure_dir(HIBISCUS_DIR)
    parts_dir = f"{HIBISCUS_DIR}/Parts"
    leaf_refs = bpv._duplicate_parts_with_material(
        bpv.SRC_PLANT_PARTS,
        [f"Leaf_0{i}" for i in range(1, 6)],
        parts_dir,
        shared["flower_leaf"],
    )
    blossom_refs = bpv._duplicate_parts_with_material(
        bpv.SRC_PLANT_PARTS,
        ["Tip_Cluster"],
        parts_dir,
        shared["hibiscus_blossom"],
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{HIBISCUS_DIR}/PVE_USCHibiscusClump"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(bpv.SRC_PLANT_GRAPH)
    pve_asset = pve_sub.create_graph("PVE_USCHibiscusClump", HIBISCUS_DIR, sample)
    g = bpv._as_graph(pve_sub, pve_asset)

    fd0 = bpv._find_node(g, "ProceduralVegetationFoliageDistributor_0")
    if fd0 is not None:
        ps0 = bpv._get_node_prop(fd0, "parametricSettings")["parametricSettings"]
        ps0["spacingSettings"]["branchDensity"] = 6
        ps0["spacingSettings"]["relativeStart"] = 0.54
        if "scaleSettings" in ps0:
            ps0["scaleSettings"]["baseScale"] = max(1.90, float(ps0["scaleSettings"].get("baseScale", 1.0)) * 1.95)
        bpv._patch_node(pcg_sub, fd0, {"parametricSettings": ps0})

    bpv._repoint_foliage_palette(pcg_sub, bpv._find_node(g, "ProceduralVegetationFoliage_0"), blossom_refs)
    bpv._repoint_foliage_palette(pcg_sub, bpv._find_node(g, "ProceduralVegetationFoliage_1"), leaf_refs)
    bpv._repoint_mesher_bark(pcg_sub, bpv._find_node(g, "ProceduralVegetationMesher_0"), shared["flower_leaf"])

    res = await bpv._execute_and_export(
        pve_sub,
        pve_asset,
        HIBISCUS_DIR,
        "SKM_PVE_USCHibiscusClump",
        unreal.PVCollisionGeneration.NONE,
        shared["wind_ground"],
    )
    skm = unreal.load_asset(res["mesh_path"])
    leaf_mat = unreal.load_asset(shared["flower_leaf"])
    if isinstance(skm, unreal.SkeletalMesh) and leaf_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for m in mats:
            if m.material_interface and (
                "MI_PVE_Plant_01" in m.material_interface.get_name()
                or "/ProceduralVegetationEditor/" in m.material_interface.get_path_name()
            ):
                m.set_editor_property("material_interface", leaf_mat)
                m.set_editor_property("material_slot_name", unreal.Name("MI_PVE_USCHibiscusLeaf"))
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            res["plugin_asset_deps"] = bpv._check_plugin_deps(skm.get_path_name())
    return res


# Olin Hall local -> World ENU basis (from Data/City/normalized/equad/landmarks.json)
OLIN_ANCHOR_X = -83.992
OLIN_ANCHOR_Y = 43.181
OLIN_HEADING_DEG = 117.448


def _olin_local_to_world(lx: float, ly: float) -> tuple[float, float]:
    rad = math.radians(90.0 - OLIN_HEADING_DEG)
    ca, sa = math.cos(rad), math.sin(rad)
    return (OLIN_ANCHOR_X + lx * ca - ly * sa, OLIN_ANCHOR_Y + lx * sa + ly * ca)


def _planter_local_to_world(
    px: float, py: float, heading_deg: float, pscale: float, lx: float, ly: float
) -> tuple[float, float]:
    """Map planter local (+X bench-ledge front, +Y long 5.6 m axis) -> World ENU metres."""
    rad = math.radians(90.0 - heading_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return (px + (lx * ca - ly * sa) * pscale, py + (lx * sa + ly * ca) * pscale)


def deploy_equad_pve_vegetation(
    shared: dict,
    mag_res: dict,
    syc_res: dict,
    shrub_res: dict,
    hib_res: dict,
) -> dict:
    """Deploy all USC Southern California PVE trees, shrubs, hibiscus, and begonia clumps in L_EQuad."""
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cls = unreal.load_class(None, "/Script/USCViterbi.USCDynamicWindTreeActor")
    _require(cls is not None, "Missing C++ class USCDynamicWindTreeActor")

    provider = unreal.load_asset(shared["provider"])
    mag_skm = unreal.load_asset(mag_res["mesh_path"])
    syc_skm = unreal.load_asset(syc_res["mesh_path"])
    shrub_skm = unreal.load_asset(shrub_res["mesh_path"])
    hib_skm = unreal.load_asset(hib_res["mesh_path"])
    begonia_mat = unreal.load_asset(shared["begonia_blossom"])

    # Clean up any previous USC.PVEVegetation actors so re-runs are 100% idempotent
    removed = 0
    for a in list(ea.get_all_level_actors()):
        if unreal.Name(PVE_TAG) in a.get_editor_property("tags"):
            ea.destroy_actor(a)
            removed += 1

    # 1. Deploy 17 Magnolia grandiflora evergreen shade trees (core lawn flanking + road-clear Watt Way & Downey Way screens!)
    raw_mag_h = max(100.0, float(mag_res["raw_height_cm"]))
    magnolia_specs = [
        # Central Lawn North planting strip (5 trees strictly clear of Biegler South entrance u in [-5.8, +0.2] & bench alcoves!)
        (-20.0, 12.9, 920.0, 18.0, 1.04),
        (-15.5, 12.9, 950.0, 74.0, 1.06),
        (-7.2, 13.0, 970.0, 142.0, 1.08),
        (5.5, 12.9, 1000.0, 215.0, 1.10),
        (12.2, 12.9, 1030.0, 308.0, 1.12),
        # Central Lawn South planting strip (5 stately broad Magnolias framing Neely PCE North & Central Lawn, bldg >= 5.37 m!)
        (-22.5, -14.8, 1060.0, 52.0, 1.18),
        (-14.2, -15.2, 1040.0, 164.0, 1.20),
        (-7.8, -15.5, 1080.0, 248.0, 1.22),
        (0.5, -15.4, 1050.0, 12.0, 1.20),
        (7.2, -15.2, 1020.0, 336.0, 1.18),
        # Lush Watt Way West lawn-verge broadleaf screen (>= 3.26 m off carriageway, sealing Vivian breezeway horizon!)
        (59.0, 3.5, 1180.0, 42.0, 1.24),
        (59.0, -3.5, 1160.0, 138.0, 1.24),
        (58.5, -11.5, 1200.0, 224.0, 1.26),
        (58.5, 11.0, 1180.0, 312.0, 1.24),
    ]
    mag_actors = []
    for idx, (u, v, target_h_cm, yaw, xy_mul) in enumerate(magnolia_specs):
        x, y = _uv_to_xy(u, v)
        s = max(0.35, min(2.2, target_h_cm / raw_mag_h))
        act = ea.spawn_actor_from_class(cls, _enu_to_ue(x, y, 0.0), unreal.Rotator(0.0, 0.0, yaw))
        act.set_actor_label(f"pve_usc_magnolia_{idx:02d}")
        act.set_editor_property("tags", [unreal.Name(PVE_TAG)])
        act.set_editor_property("is_spatially_loaded", False)
        act.set_actor_scale3d(unreal.Vector(s * xy_mul, s * xy_mul, s))
        act.set_editor_property("wind_direction", unreal.Vector(0.95, 0.30, 0.0))
        act.set_editor_property("wind_speed_mps", 3.2)
        act.set_editor_property("wind_amplitude", 0.75)
        act.configure_tree(mag_skm, provider, 22.0 / (s * xy_mul), 380.0 / s)
        mag_actors.append(act.get_actor_label())

    # 2. Deploy 12 California Sycamore / London Plane accent & ornamental specimen trees (zero view blocking, >= 3.0 m walk clearance!)
    #    Includes 3 slender columnar accent Sycamores along Olin's East facade (gsv4) + 2 small ornamental specimen trees
    #    (h_cm=420, xy_mul=0.62) growing inside the West-of-fountain & NW-seam low boxwood planters (Google Photos 4, 5, 6!).
    raw_syc_h = max(100.0, float(syc_res["raw_height_cm"]))
    sycamore_uv_specs = [
        # Biegler NW corner / Downey Way border
        (-30.5, 36.8, 1100.0, 35.0, 1.00, 0.0),
        # Olin East courtyard north (matching equad_olin_east_01.jpg)
        (-70.2, 11.2, 1080.0, 145.0, 0.92, 0.0),
        # Olin East patio trees framing behind the 12 m concrete bar counter (ohe_10 & ohe_12!)
        (-70.6, 22.0, 980.0, 215.0, 0.85, 0.0),
        (-70.6, 30.2, 1020.0, 305.0, 0.86, 0.0),
        # 3 slender columnar accent Sycamores along Olin's East facade (gsv4)
        (-70.4, -3.2, 860.0, 62.0, 0.65, 0.0),
        (-70.4, 4.2, 910.0, 178.0, 0.66, 0.0),
        (-70.6, 16.6, 880.0, 268.0, 0.64, 0.0),
        # 2 crisp ornamental divider trees inside Zone 1A / Zone 1B dividing islands (aerial_plaza_zoom.png & Google Photo 4!)
        (-62.9, 18.4, 520.0, 44.0, 0.64, 0.0),
        (-62.9, 25.6, 540.0, 158.0, 0.65, 0.0),
        # Olin SE South pocket (strictly OFF Zone 1B South road AND south of `USC Stevens` sign v < -37!)
        (-67.2, -39.2, 980.0, 315.0, 0.92, 0.0),
    ]
    sycamore_world_specs = [
        (_uv_to_xy(u, v)[0], _uv_to_xy(u, v)[1], z_m, h_cm, yaw, xy_mul)
        for u, v, h_cm, yaw, xy_mul, z_m in sycamore_uv_specs
    ]
    # 2 small ornamental specimen trees (h_cm=420, slender xy_mul=0.60) strictly OFF Hero View 2 central axis & OFF Zone 1B Spine!
    for p_u, p_v, p_hdg, p_sc, yaw in (
        (-65.4, 13.0, HDG_SSW, 0.85, 52.0),   # Zone 1A South concrete-to-brick seam planter (Google Photo 4!)
        (-48.0, 13.0, HDG_SSW, 0.92, 198.0),  # Zone 1C South concrete-to-brick seam planter (Google Photo 4!)
    ):
        px, py = _uv_to_xy(p_u, p_v)
        tx, ty = _planter_local_to_world(px, py, p_hdg, p_sc, -0.22, 0.0)
        sycamore_world_specs.append((tx, ty, round(0.14 * p_sc, 3), 420.0, yaw, 0.62))
    # 2 slender Olin open-courtyard trees flanking both sides of the open East ADA bridge (ohe_01 & ohe_09!)
    # Clear of bridge walkway (Y in [-11.4, -7.4]), SE brick wall (-14.55), Core (-3.80), and walk loop!
    for lx, ly, z_m, h_cm, yaw, xy_mul in (
        (14.40, -12.95, 0.16, 740.0, 48.0, 0.72),   # South sunken garden trough beside open bridge
        (1.80, -5.65, 0.16, 790.0, 172.0, 0.74),    # North-West open courtyard pocket beside Core & bridge
    ):
        ox, oy = _olin_local_to_world(lx, ly)
        sycamore_world_specs.append((ox, oy, z_m, h_cm, yaw, xy_mul))

    syc_actors = []
    for idx, (x, y, z_m, target_h_cm, yaw, xy_mul) in enumerate(sycamore_world_specs):
        s = max(0.35, min(2.2, target_h_cm / raw_syc_h))
        act = ea.spawn_actor_from_class(cls, _enu_to_ue(x, y, z_m), unreal.Rotator(0.0, 0.0, yaw))
        act.set_actor_label(f"pve_usc_sycamore_{idx:02d}")
        act.set_editor_property("tags", [unreal.Name(PVE_TAG)])
        act.set_editor_property("is_spatially_loaded", False)
        act.set_actor_scale3d(unreal.Vector(s * xy_mul, s * xy_mul, s))
        act.set_editor_property("wind_direction", unreal.Vector(0.95, 0.30, 0.0))
        act.set_editor_property("wind_speed_mps", 3.2)
        act.set_editor_property("wind_amplitude", 0.75)
        act.configure_tree(syc_skm, provider, 22.0 / (s * xy_mul), 400.0 / s)
        syc_actors.append(act.get_actor_label())

    # 3. Build Shrub, Golden-Yellow Hibiscus, and USC Cardinal-Red Begonia World Transforms (collision=NONE!)
    raw_shrub_h = max(25.0, float(shrub_res["raw_height_cm"]))
    raw_hib_h = max(15.0, float(hib_res["raw_height_cm"]))

    shrub_xfs: list[unreal.Transform] = []
    hibiscus_xfs: list[unreal.Transform] = []
    begonia_xfs: list[unreal.Transform] = []

    def _add_shrub(x_m: float, y_m: float, z_m: float, h_cm: float, yaw: float, xy_mul: float = 1.05):
        s = max(0.15, min(3.0, h_cm / raw_shrub_h))
        shrub_xfs.append(
            unreal.Transform(_enu_to_ue(x_m, y_m, z_m), unreal.Rotator(0.0, 0.0, yaw), unreal.Vector(s * xy_mul, s * xy_mul, s))
        )

    def _add_hibiscus(x_m: float, y_m: float, z_m: float, h_cm: float, yaw: float, xy_mul: float = 1.15):
        s = max(0.15, min(3.5, h_cm / raw_hib_h))
        hibiscus_xfs.append(
            unreal.Transform(_enu_to_ue(x_m, y_m, z_m), unreal.Rotator(0.0, 0.0, yaw), unreal.Vector(s * xy_mul, s * xy_mul, s))
        )

    def _add_begonia(x_m: float, y_m: float, z_m: float, h_cm: float, yaw: float, xy_mul: float = 1.15):
        s = max(0.15, min(3.5, h_cm / raw_hib_h))
        begonia_xfs.append(
            unreal.Transform(_enu_to_ue(x_m, y_m, z_m), unreal.Rotator(0.0, 0.0, yaw), unreal.Vector(s * xy_mul, s * xy_mul, s))
        )

    # 3A. Populate ALL 5 compact 5.6 m low-curb boxwood + cantilevered bench-ledge linear planters!
    #     Synced 100% to generate_equad_placements.py (strictly clear of Zone 1B N-S Spine u in [-61.8, -55.6]!)
    linear_planters = [
        (*_uv_to_xy(-53.8, 0.8),  HDG_ESE, 0.90),  # West of Fountain (+X bench faces East)
        (*_uv_to_xy(-34.2, 6.2),  HDG_SSW, 0.90),  # NE of Fountain (+X bench faces SSW)
        (*_uv_to_xy(-33.4, -8.7), HDG_NNE, 0.95),  # SE of Fountain (+X bench faces NNE)
        (*_uv_to_xy(-65.4, 13.0), HDG_SSW, 0.85),  # Zone 1A South concrete-to-brick seam West of Spine
        (*_uv_to_xy(-48.0, 13.0), HDG_SSW, 0.92),  # Zone 1C South concrete-to-brick seam East of Spine
    ]
    # Lush dense boxwood hedge (lx behind +X cantilevered bench, ly along 5.6 m bed) + golden-yellow hibiscus accents
    linear_shrub_offsets = [
        (-0.34, -2.05, 76.0,  18.0),
        (-0.10, -1.55, 80.0,  64.0),
        (-0.36, -1.05, 84.0, 112.0),
        (-0.08, -0.52, 86.0, 168.0),
        (-0.32,  0.00, 88.0, 224.0),
        (-0.08,  0.52, 86.0, 282.0),
        (-0.36,  1.05, 84.0, 336.0),
        (-0.10,  1.55, 80.0,  42.0),
        (-0.34,  2.05, 76.0,  98.0),
    ]
    linear_hibiscus_offsets = [
        (-0.04, -1.75, 58.0,  32.0),
        (-0.42, -0.88, 62.0, 108.0),
        (-0.04,  0.00, 64.0, 184.0),
        (-0.42,  0.88, 62.0, 260.0),
        (-0.04,  1.75, 58.0, 332.0),
    ]
    linear_begonia_offsets = [
        (-0.40, -1.32, 52.0,  48.0),
        (-0.06,  0.42, 54.0, 172.0),
        (-0.40,  1.32, 52.0, 296.0),
    ]
    for p_idx, (px, py, phdg, pscale) in enumerate(linear_planters):
        rot_shift = p_idx * 47.0
        # Low-curb planting bed mulch height scaled cleanly with planter scale (ZERO floating stems!)
        z_soil = round(0.14 * pscale, 3)
        for lx, ly, h_cm, yaw in linear_shrub_offsets:
            wx, wy = _planter_local_to_world(px, py, phdg, pscale, lx, ly)
            _add_shrub(wx, wy, z_soil, h_cm * (0.94 if pscale < 0.93 else 1.0), (yaw + rot_shift) % 360.0, xy_mul=1.18)
        for lx, ly, h_cm, yaw in linear_hibiscus_offsets:
            wx, wy = _planter_local_to_world(px, py, phdg, pscale, lx, ly)
            _add_hibiscus(wx, wy, z_soil, h_cm, (yaw + rot_shift) % 360.0, xy_mul=1.14)
        for lx, ly, h_cm, yaw in linear_begonia_offsets:
            wx, wy = _planter_local_to_world(px, py, phdg, pscale, lx, ly)
            _add_begonia(wx, wy, z_soil, h_cm, (yaw + rot_shift) % 360.0, xy_mul=1.10)

    # 3B. Central Lawn outer N/S continuous lush dark-green campus hedges (matching lawn_left_bench.jpg & lawn_right_bench.jpg!)
    #     Pauses cleanly at Biegler South entrance (u in [-5.8, +0.2]) and steps snugly behind CS-138 bench alcoves & Armstrong!
    north_bench_us = (-15.0, -9.5, 4.0, 10.0)
    north_front_us = [
        -25.6, -23.8, -22.0, -20.2, -18.4, -16.6, -15.0, -13.2, -11.4, -9.5, -7.4,
        1.2, 2.6, 4.0, 5.8, 7.6, 10.0, 12.0, 13.8, 15.0,
    ]
    for i, u in enumerate(north_front_us):
        # Step neatly behind the recessed CS-138 bench alcoves (v_back = 10.85 -> hedge at 11.75; open hedge at 11.40)
        behind_bench = any(abs(u - ub) <= 1.35 for ub in north_bench_us)
        v_pos = 11.75 if behind_bench else 11.40
        wx, wy = _uv_to_xy(u, v_pos)
        _add_shrub(wx, wy, 0.0, 92.0 + (i % 3) * 6.0, (i * 53.0) % 360.0, xy_mul=1.36)
    # North rear lush evergreen backing layer between front hedge and Biegler South wall
    north_rear_us = [-24.5, -21.8, -18.5, -13.0, -10.2, 2.2, 5.2, 8.2, 11.2, 14.2]
    for i, u in enumerate(north_rear_us):
        wx, wy = _uv_to_xy(u, 13.8)
        _add_shrub(wx, wy, 0.0, 102.0 + (i % 3) * 8.0, (i * 67.0 + 15.0) % 360.0, xy_mul=1.42)
    # Biegler SW planting bed head (strictly INSIDE lawn_north_bed u >= -26.4 wrapping the famous Biegler SW Pine!)
    for i, (u, v) in enumerate([(-26.2, 11.2), (-26.2, 13.0), (-26.2, 14.8), (-24.4, 14.8)]):
        wx, wy = _uv_to_xy(u, v)
        _add_shrub(wx, wy, 0.0, 92.0 + (i % 2) * 8.0, (i * 71.0) % 360.0, xy_mul=1.36)

    # 3B-2. Zone 1A / Zone 1B Green Dividing Islands (u = -62.9, 3 crisp boxwood beds matching aerial_plaza_zoom.png!)
    divider_vs = [16.8, 18.4, 20.0, 24.0, 25.6, 27.2, 31.2, 32.8, 34.2]
    for i, v in enumerate(divider_vs):
        wx, wy = _uv_to_xy(-62.9, v)
        _add_shrub(wx, wy, 0.0, 76.0 + (i % 2) * 8.0, (i * 53.0) % 360.0, xy_mul=1.18)
        if i % 2 == 0:
            _add_hibiscus(wx, wy, 0.0, 56.0, (i * 89.0) % 360.0, xy_mul=1.10)

    south_bench_us = (-14.5, -3.5, 3.5)
    south_front_us = [
        -25.4, -23.6, -21.8, -20.0, -18.2, -16.4, -14.5, -12.4, -10.6, -8.8, -7.0,
        -5.2, -3.5, -1.6, 0.2, 1.8, 3.5, 5.4, 6.8, 12.6, 14.4,
    ]
    for i, u in enumerate(south_front_us):
        # Pauses around Neil Armstrong bed (u in [7.2, 12.0]) and steps neatly behind South CS-138 bench alcoves
        behind_bench = any(abs(u - ub) <= 1.35 for ub in south_bench_us)
        v_pos = -11.60 if behind_bench else -11.00
        wx, wy = _uv_to_xy(u, v_pos)
        _add_shrub(wx, wy, 0.0, 92.0 + (i % 3) * 6.0, (i * 61.0 + 19.0) % 360.0, xy_mul=1.36)
    # South rear lush evergreen backing layer framing Neely PCE & backing Neil Armstrong
    south_rear_us = [-24.2, -20.8, -17.2, -13.6, -10.2, -6.6, -3.0, 0.6, 4.2, 7.6, 11.4, 14.0]
    for i, u in enumerate(south_rear_us):
        wx, wy = _uv_to_xy(u, -13.6)
        _add_shrub(wx, wy, 0.0, 102.0 + (i % 3) * 8.0, (i * 73.0 + 31.0) % 360.0, xy_mul=1.42)

    # 3C. Olin Hall v2 Open-Sky Sunken Garden Troughs, Cylindrical Drums, South Inner Courtyard & East Patio Hedge!
    # 3C-1. Olin East patio foundation hedge behind the new concrete bar counter & along Olin NE wing (u = -71.8)
    #       Strictly CLEAR of the East ADA bridge foot (v in [-12.68, -8.68])!
    olin_vs = [-15.2, -5.6, -3.4, -1.2, 1.2, 3.5, 5.8, 8.2, 10.6, 13.0, 15.4, 17.8, 20.2, 22.6, 25.0, 27.4, 29.8, 32.2]
    for i, v in enumerate(olin_vs):
        wx, wy = _uv_to_xy(-71.8, v)
        _add_shrub(wx, wy, 0.0, 96.0 + (i % 3) * 8.0, (i * 43.0) % 360.0, xy_mul=1.40)
        if i % 2 == 1 and v > -6.0:
            hx, hy = _uv_to_xy(-70.4, v + 0.4)
            _add_hibiscus(hx, hy, 0.0, 66.0, (i * 89.0) % 360.0, xy_mul=1.35)
    # Staggered lush foreground shrub row filling behind the 12 m NW concrete bar counter (u = -69.8, ohe_10!)
    for i, v in enumerate([18.4, 20.6, 22.8, 25.0, 27.2, 29.4, 31.6, 33.4]):
        wx, wy = _uv_to_xy(-69.8, v)
        _add_shrub(wx, wy, 0.0, 88.0 + (i % 2) * 8.0, (i * 59.0) % 360.0, xy_mul=1.36)
    # Lush low foreground greenery strictly inside `olin_green_north` north of Olin East ramp entry (v in [-5.4..+2.8])!
    for i, v in enumerate([-5.4, -2.8, 0.0, 2.8]):
        wx, wy = _uv_to_xy(-70.0, v)
        _add_shrub(wx, wy, 0.0, 86.0 + (i % 2) * 8.0, (i * 67.0) % 360.0, xy_mul=1.35)

    # 3C-2. Olin South Sunken Garden Trough (lx in [-1.4, 19.8], ly in [-14.2, -11.7], Z=0.16 m) + 3 cylindrical drums (Z=0.74 m)
    for i, (lx, ly, h_cm) in enumerate((
        (0.30, -13.10, 92.0), (1.75, -12.60, 88.0), (6.50, -13.15, 96.0), (8.10, -12.65, 90.0),
        (11.35, -13.10, 94.0), (13.60, -12.50, 86.0), (15.30, -13.25, 90.0), (17.95, -12.75, 92.0),
        (19.25, -13.10, 88.0),
    )):
        ox, oy = _olin_local_to_world(lx, ly)
        _add_shrub(ox, oy, 0.16, h_cm, (i * 53.0) % 360.0, xy_mul=1.24)
    for i, (lx, ly) in enumerate(((1.10, -12.15), (7.30, -12.15), (11.80, -12.15), (14.40, -12.10), (18.60, -12.20))):
        ox, oy = _olin_local_to_world(lx, ly)
        _add_hibiscus(ox, oy, 0.16, 64.0, (i * 71.0) % 360.0, xy_mul=1.22)
    for i, lx in enumerate((3.20, 9.80, 16.40)):
        ox, oy = _olin_local_to_world(lx, -12.55)
        _add_shrub(ox, oy, 0.74, 62.0, (i * 83.0) % 360.0, xy_mul=0.88)
        _add_hibiscus(ox, oy, 0.74, 52.0, (i * 119.0) % 360.0, xy_mul=0.90)

    # 3C-3. Olin North Sunken Garden Trough (lx in [-1.4, 19.8], ly in [-7.1, -4.4], Z=0.16 m) + 2 cylindrical drums (Z=0.74 m)
    for i, (lx, ly, h_cm) in enumerate((
        (0.20, -6.10, 90.0), (0.80, -4.55, 86.0), (2.40, -4.50, 90.0), (3.60, -5.05, 94.0),
        (4.55, -6.45, 88.0), (5.20, -4.65, 92.0), (6.10, -5.85, 96.0), (8.70, -5.50, 92.0),
        (12.00, -5.80, 90.0), (14.20, -5.40, 94.0), (16.30, -5.95, 92.0), (18.20, -5.45, 90.0),
        (19.30, -6.15, 86.0),
    )):
        ox, oy = _olin_local_to_world(lx, ly)
        _add_shrub(ox, oy, 0.16, h_cm, (i * 47.0 + 20.0) % 360.0, xy_mul=1.24)
    for i, (lx, ly) in enumerate(((1.10, -6.55), (3.90, -6.55), (6.70, -6.45), (12.60, -6.45), (15.40, -6.45), (18.70, -6.45))):
        ox, oy = _olin_local_to_world(lx, ly)
        _add_hibiscus(ox, oy, 0.16, 64.0, (i * 63.0) % 360.0, xy_mul=1.22)
    for i, lx in enumerate((2.80, 10.60)):
        ox, oy = _olin_local_to_world(lx, -6.10)
        _add_shrub(ox, oy, 0.74, 62.0, (i * 97.0) % 360.0, xy_mul=0.88)
        _add_hibiscus(ox, oy, 0.74, 52.0, (i * 131.0) % 360.0, xy_mul=0.90)

    # 3C-4. Olin South Inner Landscaped Courtyard (OSM way/140790304: lx in [-6.9, -2.6], ly in [-29.0, -15.0], Z=0.16 m)
    for i, ly in enumerate((-28.0, -25.6, -23.2, -20.8, -18.4, -16.0)):
        wx, wy = _olin_local_to_world(-6.15, ly)
        _add_shrub(wx, wy, 0.16, 88.0 + (i % 2) * 8.0, (i * 59.0) % 360.0, xy_mul=1.18)
        ex, ey = _olin_local_to_world(-3.35, ly + 0.5)
        _add_shrub(ex, ey, 0.16, 90.0 + ((i + 1) % 2) * 8.0, (i * 73.0 + 35.0) % 360.0, xy_mul=1.18)
        if i % 2 == 0:
            hx, hy = _olin_local_to_world(-5.75, ly + 0.9)
            _add_hibiscus(hx, hy, 0.16, 62.0, (i * 81.0) % 360.0, xy_mul=1.18)
            bx, by = _olin_local_to_world(-3.75, ly - 0.6)
            _add_begonia(bx, by, 0.16, 56.0, (i * 93.0) % 360.0, xy_mul=1.15)

    # 3D. Zone 1B South Promenade Flanking Foundation Shrubs:
    #     - Low evergreen hedge base along Olin SE `USC Stevens` brick wall (never obstructing gold lettering!)
    #     - Continuous rectilinear lush foundation hedge along HEDCO West wall & around Pascal '82 `The Graduates` (pce_hed_06!)
    for i, v in enumerate([-16.5, -19.2, -22.0, -24.8, -27.6, -30.4, -32.6, -38.4, -41.2, -43.8]):
        wx, wy = _uv_to_xy(-72.0, v)
        _add_shrub(wx, wy, 0.0, 72.0 + (i % 2) * 6.0, (i * 47.0) % 360.0, xy_mul=1.30)
    for i, v in enumerate([-16.5, -19.0, -21.5, -24.0, -26.5, -29.0, -31.5, -34.0, -39.8, -42.5, -44.4]):
        wx, wy = _uv_to_xy(-53.6, v)
        _add_shrub(wx, wy, 0.0, 84.0 + (i % 3) * 6.0, (i * 59.0) % 360.0, xy_mul=1.34)
    grad_cx, grad_cy = -62.44, -9.03
    for i, (dx, dy) in enumerate([(-1.4, 1.5), (1.2, 1.4), (1.6, -1.0), (-1.4, -1.3), (0.0, -1.7)]):
        _add_shrub(grad_cx + dx, grad_cy + dy, 0.0, 82.0 + (i % 2) * 6.0, (i * 61.0) % 360.0, xy_mul=1.30)

    # 3E. Downey Way North continuous evergreen hedge + golden-yellow hibiscus screen (STRICTLY EAST of Zone 1B Spine u in [-54.4, -34.2]!)
    nw_border_us = [-53.4, -51.0, -48.6, -46.2, -43.8, -41.4, -39.0, -36.6, -34.8]
    for i, u in enumerate(nw_border_us):
        wx, wy = _uv_to_xy(u, 36.4)
        _add_shrub(wx, wy, 0.0, 106.0 + (i % 2) * 10.0, (i * 37.0) % 360.0, xy_mul=1.45)
        hx, hy = _uv_to_xy(u + 0.7, 35.4)
        _add_hibiscus(hx, hy, 0.0, 68.0 + (i % 2) * 6.0, (i * 67.0) % 360.0, xy_mul=1.36)

    # 3F. Neil Armstrong bronze statue flower bed (uv = (9.5, -12.0)) — vibrant USC Cardinal-Red Begonia ring + soft border
    arm_x, arm_y = _uv_to_xy(9.5, -12.0)
    for i in range(12):
        ang = math.radians(-125.0 + i * 22.0)
        # Facing NNE (heading 28.13 deg -> ENU unit vector (VX, VY))
        r = 0.90 if i % 2 == 0 else 1.25
        fx = arm_x + math.cos(ang) * r * VX - math.sin(ang) * r * UX
        fy = arm_y + math.cos(ang) * r * VY - math.sin(ang) * r * UY
        _add_begonia(fx, fy, 0.0, 58.0 + (i % 3) * 5.0, (i * 41.0) % 360.0, xy_mul=1.35)
    for i, (du, dv) in enumerate([(-1.3, -1.5), (0.0, -1.7), (1.3, -1.5), (1.6, -0.4), (-1.9, 1.3), (1.9, 1.3)]):
        sx = arm_x + du * UX + dv * VX
        sy = arm_y + du * UY + dv * VY
        _add_shrub(sx, sy, 0.0, 88.0 + (i % 2) * 8.0, (i * 77.0) % 360.0, xy_mul=1.30)

    # 3G. Populate ALL 8 sculpted white concrete planters on Vivian Hall's breezeway deck (Z_DECK=0.60, soil Z=1.15 m!)
    vivian_planter_centers = (
        (20.315, -23.670), (23.495, -17.671), (28.449, -8.323), (31.629, -2.323),
        (34.488, -31.182), (37.667, -25.182), (42.622, -15.834), (45.802, -9.835),
    )
    for i, (vx, vy) in enumerate(vivian_planter_centers):
        _add_shrub(vx, vy, 1.15, 68.0 + (i % 2) * 6.0, (i * 53.0) % 360.0, xy_mul=0.86)
        _add_hibiscus(vx, vy, 1.15, 54.0, (i * 97.0 + 25.0) % 360.0, xy_mul=0.84)

    # 3H. Continuous tall campus evergreen hedge screen east of Watt Way (sealing Vivian Hall breezeway eye-level horizon!)
    for i, v in enumerate(range(-16, 15, 2)):
        wx, wy = _uv_to_xy(56.5, float(v))
        _add_shrub(wx, wy, 0.0, 175.0 + (i % 3) * 18.0, (i * 41.0) % 360.0, xy_mul=1.65)
        if i % 2 == 0:
            wx2, wy2 = _uv_to_xy(59.0, float(v) + 1.0)
            _add_shrub(wx2, wy2, 0.0, 215.0 + (i % 2) * 20.0, (i * 67.0) % 360.0, xy_mul=1.75)

    def _spawn_group(label: str, skm, xfs: list[unreal.Transform], override_blossom_mat=None):
        act = ea.spawn_actor_from_class(cls, _enu_to_ue(-20.0, 15.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0))
        act.set_actor_label(label)
        act.set_editor_property("tags", [unreal.Name(PVE_TAG)])
        act.set_editor_property("is_spatially_loaded", False)
        act.set_editor_property("wind_direction", unreal.Vector(0.95, 0.30, 0.0))
        act.set_editor_property("wind_speed_mps", 3.2)
        act.set_editor_property("wind_amplitude", 0.75)
        act.configure_foliage_instances(skm, provider, xfs, False, 0, 0)
        if override_blossom_mat is not None:
            comp = act.get_editor_property("foliage_mesh")
            for slot_i, m in enumerate(skm.get_editor_property("materials")):
                m_name = m.material_interface.get_name() if m.material_interface else ""
                s_name = str(m.material_slot_name)
                if "Blossom" in m_name or "Blossom" in s_name:
                    comp.set_material(slot_i, override_blossom_mat)
        return act.get_actor_label()

    shrub_actor = _spawn_group("pve_usc_equad_shrubs", shrub_skm, shrub_xfs)
    hib_actor = _spawn_group("pve_usc_hibiscus_clumps", hib_skm, hibiscus_xfs)
    beg_actor = _spawn_group("pve_usc_begonia_clumps", hib_skm, begonia_xfs, override_blossom_mat=begonia_mat)

    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    _require(levels.save_current_level(), "Failed to save L_EQuad after PVE vegetation deployment")
    _require(unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True), "Failed to save dirty packages")

    return {
        "removed_previous": removed,
        "magnolia_count": len(mag_actors),
        "sycamore_count": len(syc_actors),
        "shrub_instances": len(shrub_xfs),
        "hibiscus_yellow_instances": len(hibiscus_xfs),
        "begonia_red_instances": len(begonia_xfs),
        "total_pve_instances": len(mag_actors) + len(syc_actors) + len(shrub_xfs) + len(hibiscus_xfs) + len(begonia_xfs),
        "actors": {
            "magnolias": mag_actors,
            "sycamores": syc_actors,
            "shrubs": shrub_actor,
            "hibiscus": hib_actor,
            "begonias": beg_actor,
        },
    }


async def build_and_deploy(force_rebuild: bool = False) -> dict:
    shared = build_usc_shared_assets()
    mag_res = await build_usc_magnolia(shared, force=force_rebuild)
    syc_res = await build_usc_sycamore(shared, force=force_rebuild)
    shrub_res = await build_usc_shrub(shared, force=force_rebuild)
    hib_res = await build_usc_hibiscus_clump(shared, force=force_rebuild)
    deploy_res = deploy_equad_pve_vegetation(shared, mag_res, syc_res, shrub_res, hib_res)
    return {
        "status": "ok",
        "shared": shared,
        "assets": {
            "SKM_PVE_USCMagnolia": mag_res,
            "SKM_PVE_USCSycamore": syc_res,
            "SKM_PVE_USCEQuadShrub": shrub_res,
            "SKM_PVE_USCHibiscusClump": hib_res,
        },
        "deploy": deploy_res,
    }
