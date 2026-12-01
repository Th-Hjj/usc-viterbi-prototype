"""Production Track B: Build 100% self-contained /Game/ PVE + Nanite Foliage + Dynamic Wind
vegetation assets for Hangzhou EQuad district and deploy the Guoda Rd East showcase corridor:
  1. Shared runtime assets under /Game/USC/Assets/vegetation/PVE_Shared/
     (DW_WindTransformProvider, PVE_Wind_Tree, PVE_Wind_GroundScatter, Hangzhou bark/leaf/blossom materials)
  2. SKM_PVE_HangzhouPlaneTree: Pruned Hangzhou London Plane (悬铃木) with clear trunk height
     下枝高 >= 3.8 m so shop signs behind Tree #67 (西湖茶舍 / HOTEL CAFE / LAWSON) stay unobstructed!
  3. SKM_PVE_EQuadShrub: Evergreen woody street shrub (0.65-0.85 m, collision=NONE, GroundScatter wind)
  4. SKM_PVE_EQuadFlowerClump: Flowering herbaceous clump with green leaves + Hangzhou azalea rose blossoms
     (0.48-0.65 m, collision=NONE, GroundScatter wind)
  5. Deploy on Guoda Rd East (replace single Tree #67 + alternating shrub/flower bed strip along perp_south=4.75 m).
"""

import asyncio
import json
import math
from pathlib import Path

import unreal


VEG_ROOT = "/Game/USC/Assets/vegetation"
SHARED_DIR = f"{VEG_ROOT}/PVE_Shared"
MAT_DIR = f"{SHARED_DIR}/Materials"

TREE_DIR = f"{VEG_ROOT}/pve_hangzhou_plane"
TREE_NARROW_DIR = f"{VEG_ROOT}/pve_hangzhou_plane_narrow"
SHRUB_DIR = f"{VEG_ROOT}/pve_equad_shrub"
FLOWER_DIR = f"{VEG_ROOT}/pve_equad_flower"

# Distance-tiered Hangzhou London Plane (悬铃木) crown profiles (VEG-01):
# - standard: wall dist 4.0-6.0 m (e.g., Guoda Rd East Tree #67 @ 4.85 m -> >= 1.3 m wall gap!)
# - narrow:   wall dist < 4.0 m   (e.g., tight EQuad lanes @ 2.67-3.9 m -> >= 0.42 m wall gap!)
PLANE_TREE_PROFILES = {
    "standard": {
        "dir": TREE_DIR,
        "graph_name": "PVE_HangzhouPlaneTree",
        "mesh_name": "SKM_PVE_HangzhouPlaneTree",
        "target_height_cm": 1060.0,
        "max_world_radius_m": 3.55,
        "min_world_radius_m": 2.40,
        "envelope_radius_cm": 335.0,           # Hard PVE ObjectInteraction TRIM_OUTSIDE safety envelope (at scale ~0.92 -> <= 3.45 m!)
        "random_seed": 7023,
        "growth_cycles": 45,
        "plant_target_length": 15.5,
        "branch_target_length": 3.2,
        "branch_scale": 0.68,
        "incremental_radius": 0.0056,          # Mature sturdy Hangzhou plane trunk caliper (~36-40 cm DBH)
        "axillary_parent_growth": 1.24,
        "axillary_child_growth": 1.35,
        "bare_trunk_end": 0.36,
        "crown_ramp_start": 0.42,
        "trunk_axil_angle": 38.0,
        "branch_axil_angle": 40.0,
        "split_angle": 36.0,
        "split_threshold": 0.33,
        "cytokinin_buildup": 0.33,
        "gravitational_force": 2.0,
        "trunk_reinforcement": 0.92,
        "min_grav_dot": 0.58,
        "g3_plant_length": 2.6,
        "graft_density": 14,
        "graft_rel_start": 0.45,
        "graft_axil_angle": 52.0,
        "graft_base_scale": 0.85,
        "g4_cycles": 4,
        "g4_plant_length": 6.0,
        "g4_axil_angle": 48.0,
        "g4_bare_end": 0.42,
        "g4_grav_force": 1.2,
        "upward_vase_strength": 1.45,          # PVGravity +Z upward sweep (divided by 10 in PVGravity.cpp -> 14.5% upward curve per seg!)
        "upward_angle_correction": 0.32,
        "foliage_branch_density": 46,
        "foliage_rel_start": 0.47,
        "foliage_base_scale": 1.58,
    },
    "narrow": {
        "dir": TREE_NARROW_DIR,
        "graph_name": "PVE_HangzhouPlaneTree_Narrow",
        "mesh_name": "SKM_PVE_HangzhouPlaneTree_Narrow",
        "target_height_cm": 960.0,
        "max_world_radius_m": 2.25,
        "min_world_radius_m": 1.35,
        "envelope_radius_cm": 235.0,           # Hard PVE ObjectInteraction TRIM_OUTSIDE safety envelope (at scale ~0.72 -> <= 2.1 m!)
        "random_seed": 7023,
        "growth_cycles": 45,
        "plant_target_length": 15.2,
        "branch_target_length": 2.8,
        "branch_scale": 0.62,
        "incremental_radius": 0.0050,
        "axillary_parent_growth": 1.20,
        "axillary_child_growth": 1.30,
        "bare_trunk_end": 0.37,
        "crown_ramp_start": 0.43,
        "trunk_axil_angle": 36.0,
        "branch_axil_angle": 38.0,
        "split_angle": 34.0,
        "split_threshold": 0.33,
        "cytokinin_buildup": 0.33,
        "gravitational_force": 1.8,
        "trunk_reinforcement": 0.94,
        "min_grav_dot": 0.60,
        "g3_plant_length": 2.0,
        "graft_density": 14,
        "graft_rel_start": 0.45,
        "graft_axil_angle": 42.0,
        "graft_base_scale": 0.62,
        "g4_cycles": 4,
        "g4_plant_length": 4.8,
        "g4_axil_angle": 42.0,
        "g4_bare_end": 0.42,
        "g4_grav_force": 1.0,
        "upward_vase_strength": 3.20,          # Stronger +Z vase sweep pulls full lush boughs smoothly inside 2.05 m narrow corridor!
        "upward_angle_correction": 0.40,
        "foliage_branch_density": 44,
        "foliage_rel_start": 0.47,
        "foliage_base_scale": 1.12,
    },
}

SRC_WIND_PROVIDER = "/ProceduralVegetationEditor/SampleAssets/Materials/GlobalFoliageActor/Wind_TransformProvider"
SRC_WIND_TREE = "/ProceduralVegetationEditor/SampleAssets/WindSettings/DefaultTreeWindSettings"
SRC_WIND_GROUND = "/ProceduralVegetationEditor/SampleAssets/WindSettings/DefaultGroundScatterWindSettings"

SRC_TREE_GRAPH = "/ProceduralVegetationEditor/SampleAssets/StarterContent/DeciduousTree_01/PVE_Sample_Deciduous_Tree_01"
SRC_SHRUB_GRAPH = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Deciduous_Shrub_01/PVE_Sample_Deciduous_Shrub_01"
SRC_PLANT_GRAPH = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Plant_01/PVE_Sample_Plant_01"

SRC_TREE_PARTS = "/ProceduralVegetationEditor/SampleAssets/StarterContent/DeciduousTree_01/Instances"
SRC_PLANT_PARTS = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Plant_01/Instances"

SRC_BARK_MI = "/ProceduralVegetationEditor/SampleAssets/StarterContent/DeciduousTree_01/Materials/MI_LeafTree_01_Bark"
SRC_LEAF_MI = "/ProceduralVegetationEditor/SampleAssets/StarterContent/DeciduousTree_01/Materials/MI_LeafTree_01_Foliage"
SRC_PLANT_MI = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Plant_01/Materials/MI_PVE_Plant_01"
SRC_PLANT_TEX_C = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Plant_01/Textures/T_PVE_Plant_01_C"
SRC_PLANT_TEX_NT = "/ProceduralVegetationEditor/SampleAssets/StarterContent/Plant_01/Textures/T_PVE_Plant_01_NT"

TARGET_LOCAL_XY = (-28.04, -229.99)
TARGET_PROP_LABEL = "props_prop_tree_plane_b"
OLD_EXP2_LABEL = "exp2_pve_plane_tree"
TREE_ACTOR_LABEL = "pve_equad_plane_showcase"
SHRUB_ACTOR_LABEL = "pve_equad_shrubs_showcase"
FLOWER_ACTOR_LABEL = "pve_equad_flowers_showcase"

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _dup_asset(src_path: str, dst_path: str, force: bool = False):
    folder = dst_path.rsplit("/", 1)[0]
    _ensure_dir(folder)
    if EAL.does_asset_exist(dst_path):
        if not force:
            return unreal.load_asset(dst_path)
        EAL.delete_asset(dst_path)
    ok = EAL.duplicate_asset(src_path, dst_path)
    _require(ok, f"Failed to duplicate {src_path} -> {dst_path}")
    asset = unreal.load_asset(dst_path)
    _require(asset is not None, f"Duplicated asset failed to load: {dst_path}")
    EAL.save_loaded_asset(asset, False)
    return asset


def _make_curve_key(t: float, v: float) -> dict:
    return {
        "interpMode": "RCIM_Linear",
        "tangentMode": "RCTM_Auto",
        "tangentWeightMode": "RCTWM_WeightedNone",
        "time": float(t),
        "value": float(v),
        "arriveTangent": 0.0,
        "arriveTangentWeight": 0.0,
        "leaveTangent": 0.0,
        "leaveTangentWeight": 0.0,
    }


def _as_graph(pve_sub, obj):
    return obj if isinstance(obj, unreal.PCGGraph) else pve_sub.get_graph(obj)


def _find_node(graph, name: str):
    for n in list(graph.get_editor_property("nodes")):
        if n.get_name() == name:
            return n
    return None


def _get_node_prop(node, prop_name: str) -> dict:
    raw = unreal.ToolsetLibrary.get_object_properties(node.get_settings(), [unreal.Name(prop_name)])
    return json.loads(raw)


def _patch_node(pcg_sub, node, patch_dict: dict):
    pcg_sub.update_node(node, json.dumps(patch_dict))


def _build_pve_weather_foliage_master() -> unreal.Material:
    """Clone read-only plugin MA_Foliage_Trees into self-contained /Game/ M_PVE_WeatherFoliage
    and inject CAL-02 MPC_Weather.Wetness + 3D RainExposure into BaseColor, Roughness, Specular
    via GetMaterialAttributes/SetMaterialAttributes (zero broken PVE switches or plugin refs!)."""
    import sys as _sys
    _td = str(Path(__file__).resolve().parent)
    if _td not in _sys.path:
        _sys.path.insert(0, _td)
    import weather_shader_contract as WSC

    _ensure_dir(MAT_DIR)
    src_master = "/ProceduralVegetationEditor/SampleAssets/Materials/MasterMaterials/MA_Foliage_Trees"
    dst_path = f"{MAT_DIR}/M_PVE_WeatherFoliage"
    mat = _dup_asset(src_master, dst_path, force=True)
    _require(isinstance(mat, unreal.Material), f"Failed to duplicate {src_master} -> {dst_path}")
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_NANITE)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

    upstream = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    upstream_out = MEL.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    _require(upstream is not None, "M_PVE_WeatherFoliage missing MP_MATERIAL_ATTRIBUTES upstream node")

    assets = WSC.load_weather_assets()
    wp = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, 120, 420)
    n_ws = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, 120, 500)
    wet_mpc = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, 120, 580)
    wet_mpc.set_editor_property("collection", assets["mpc_weather"])
    wet_mpc.set_editor_property("parameter_name", "Wetness")

    wet_resp = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 120, 660)
    wet_resp.set_editor_property("parameter_name", "WeatherWetResponse")
    wet_resp.set_editor_property("default_value", 0.90)

    use_shelter = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 120, 740)
    use_shelter.set_editor_property("parameter_name", "UseShelterMask")
    use_shelter.set_editor_property("default_value", 1.0)

    wet_darken = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 420, 480)
    wet_darken.set_editor_property("parameter_name", "WeatherWetDarken")
    wet_darken.set_editor_property("default_value", 0.74)

    wet_rough_mul = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 420, 560)
    wet_rough_mul.set_editor_property("parameter_name", "WeatherWetRoughMul")
    wet_rough_mul.set_editor_property("default_value", 0.36)

    wet_spec_boost = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, 420, 640)
    wet_spec_boost.set_editor_property("parameter_name", "WeatherWetSpecBoost")
    wet_spec_boost.set_editor_property("default_value", 0.18)

    weather_exp, _ = WSC.add_unified_weather_exposure_node(
        mat, 420, 760, wp, n_ws, wet_mpc, wet_resp, use_shelter, assets
    )

    # Break upstream PVE MaterialAttributes -> modify BaseColor/Specular/Roughness -> MakeMaterialAttributes
    # (Using Break+Make avoids UE's GraphNode-dependent SetMaterialAttributes dynamic Inputs array!)
    brk_ma = MEL.create_material_expression(mat, unreal.MaterialExpressionBreakMaterialAttributes, 340, 120)
    mk_ma = MEL.create_material_expression(mat, unreal.MaterialExpressionMakeMaterialAttributes, 1020, 120)

    _require(MEL.connect_material_expressions(upstream, upstream_out, brk_ma, ""), "Connect upstream -> BreakMA failed")

    # Pass-through all untouched PVE attributes (Normal, OpacityMask, SubsurfaceColor, WPO, ShadingModel, AO, CustomizedUV0..7, etc.)
    passthrough_pins = [
        "Metallic", "Anisotropy", "EmissiveColor", "Opacity", "OpacityMask",
        "Normal", "Tangent", "WorldPositionOffset", "SubsurfaceColor",
        "ClearCoat", "ClearCoatRoughness", "AmbientOcclusion", "Refraction",
        "PixelDepthOffset", "ShadingModel", "Displacement",
    ]
    for pin_name in passthrough_pins:
        _require(
            MEL.connect_material_expressions(brk_ma, pin_name, mk_ma, pin_name),
            f"BreakMA -> MakeMA passthrough failed for pin {pin_name}",
        )
    for uv_i in range(8):
        _require(
            MEL.connect_material_expressions(brk_ma, f"CustomizedUV{uv_i}", mk_ma, f"CustomizedUVs_{uv_i}"),
            f"BreakMA -> MakeMA CustomizedUV[{uv_i}] passthrough failed",
        )

    # Apply wetness darkening, glossy wet leaf/bark roughness drop, and subtle specular glint
    mod_bc = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, 680, 100)
    mod_bc.set_editor_property("description", "PVE_WetBaseColor")
    mod_bc.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    mod_bc.set_editor_property("code", "return BaseCol * lerp(1.0, WetDarken, saturate(WeatherExp.x));")
    WSC._make_custom_inputs(mod_bc, ["BaseCol", "WetDarken", "WeatherExp"])
    _require(MEL.connect_material_expressions(brk_ma, "BaseColor", mod_bc, "BaseCol"), "BreakMA BaseColor connect failed")
    _require(MEL.connect_material_expressions(wet_darken, "", mod_bc, "WetDarken"), "WetDarken connect failed")
    _require(MEL.connect_material_expressions(weather_exp, "", mod_bc, "WeatherExp"), "WeatherExp BC connect failed")

    mod_sp = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, 680, 220)
    mod_sp.set_editor_property("description", "PVE_WetSpecular")
    mod_sp.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mod_sp.set_editor_property("code", "return saturate(SpecIn + WetSpecBoost * saturate(WeatherExp.x));")
    WSC._make_custom_inputs(mod_sp, ["SpecIn", "WetSpecBoost", "WeatherExp"])
    _require(MEL.connect_material_expressions(brk_ma, "Specular", mod_sp, "SpecIn"), "BreakMA Specular connect failed")
    _require(MEL.connect_material_expressions(wet_spec_boost, "", mod_sp, "WetSpecBoost"), "WetSpecBoost connect failed")
    _require(MEL.connect_material_expressions(weather_exp, "", mod_sp, "WeatherExp"), "WeatherExp Spec connect failed")

    mod_rg = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, 680, 340)
    mod_rg.set_editor_property("description", "PVE_WetRoughness")
    mod_rg.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    mod_rg.set_editor_property("code", "return clamp(RoughIn * lerp(1.0, WetRoughMul, saturate(WeatherExp.x)), 0.10, 0.98);")
    WSC._make_custom_inputs(mod_rg, ["RoughIn", "WetRoughMul", "WeatherExp"])
    _require(MEL.connect_material_expressions(brk_ma, "Roughness", mod_rg, "RoughIn"), "BreakMA Roughness connect failed")
    _require(MEL.connect_material_expressions(wet_rough_mul, "", mod_rg, "WetRoughMul"), "WetRoughMul connect failed")
    _require(MEL.connect_material_expressions(weather_exp, "", mod_rg, "WeatherExp"), "WeatherExp Rough connect failed")

    _require(MEL.connect_material_expressions(mod_bc, "", mk_ma, "BaseColor"), "MakeMA BaseColor connect failed")
    _require(MEL.connect_material_expressions(mod_sp, "", mk_ma, "Specular"), "MakeMA Specular connect failed")
    _require(MEL.connect_material_expressions(mod_rg, "", mk_ma, "Roughness"), "MakeMA Roughness connect failed")
    _require(
        MEL.connect_material_property(mk_ma, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES),
        "Connect MakeMA -> MP_MATERIAL_ATTRIBUTES failed",
    )

    WSC.assert_material_compiled(mat, "M_PVE_WeatherFoliage")
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {dst_path}")
    return mat


def _build_flower_blossom_master() -> str:
    """Build M_PVE_FlowerBlossom: Two-Sided Masked foliage shader using T_PVE_Plant_01 alpha
    with CAL-02 unified MPC_Weather wetness + 3D RainExposure."""
    import sys as _sys
    _td = str(Path(__file__).resolve().parent)
    if _td not in _sys.path:
        _sys.path.insert(0, _td)
    import weather_shader_contract as WSC

    _ensure_dir(MAT_DIR)
    mat_path = f"{MAT_DIR}/M_PVE_FlowerBlossom"
    if EAL.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_PVE_FlowerBlossom", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Could not create {mat_path}")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", 0.35)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_NANITE)

    tex_c = unreal.load_asset(SRC_PLANT_TEX_C)
    _require(isinstance(tex_c, unreal.Texture2D), f"Missing {SRC_PLANT_TEX_C}")

    tc_node = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -950, -100)
    tc_node.set_editor_property("texture", tex_c)
    if bool(tex_c.get_editor_property("virtual_texture_streaming")):
        tc_node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_VIRTUAL_COLOR)

    blossom_col = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -950, -340)
    blossom_col.set_editor_property("parameter_name", "BlossomColor")
    blossom_col.set_editor_property("default_value", unreal.LinearColor(0.84, 0.11, 0.30, 1.0))

    blossom_tip = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -950, -520)
    blossom_tip.set_editor_property("parameter_name", "BlossomHighlight")
    blossom_tip.set_editor_property("default_value", unreal.LinearColor(1.0, 0.60, 0.76, 1.0))

    g_pow = MEL.create_material_expression(mat, unreal.MaterialExpressionPower, -620, -140)
    g_exp = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -800, -100)
    g_exp.set_editor_property("r", 0.55)
    MEL.connect_material_expressions(tc_node, "G", g_pow, "Base")
    MEL.connect_material_expressions(g_exp, "", g_pow, "Exp")

    recolor = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -460, -260)
    MEL.connect_material_expressions(blossom_col, "", recolor, "A")
    MEL.connect_material_expressions(blossom_tip, "", recolor, "B")
    MEL.connect_material_expressions(g_pow, "", recolor, "Alpha")

    assets = WSC.load_weather_assets()
    wp = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -950, 260)
    n_ws = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -950, 340)
    wet_mpc = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -950, 420)
    wet_mpc.set_editor_property("collection", assets["mpc_weather"])
    wet_mpc.set_editor_property("parameter_name", "Wetness")
    wet_resp = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -950, 500)
    wet_resp.set_editor_property("parameter_name", "WetResponse")
    wet_resp.set_editor_property("default_value", 0.85)
    use_shelter = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -950, 580)
    use_shelter.set_editor_property("parameter_name", "UseShelterMask")
    use_shelter.set_editor_property("default_value", 1.0)
    weather_exp, _ = WSC.add_unified_weather_exposure_node(
        mat, -560, 260, wp, n_ws, wet_mpc, wet_resp, use_shelter, assets
    )

    bc_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -220, -220)
    bc_wet.set_editor_property("description", "BlossomWetAlbedo")
    bc_wet.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    bc_wet.set_editor_property("code", "return Col * lerp(1.0, 0.78, saturate(WeatherExp.x));")
    WSC._make_custom_inputs(bc_wet, ["Col", "WeatherExp"])
    MEL.connect_material_expressions(recolor, "", bc_wet, "Col")
    MEL.connect_material_expressions(weather_exp, "", bc_wet, "WeatherExp")

    rough_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -220, 120)
    rough_wet.set_editor_property("description", "BlossomWetRoughness")
    rough_wet.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    rough_wet.set_editor_property("code", "return lerp(0.48, 0.16, saturate(WeatherExp.x));")
    WSC._make_custom_inputs(rough_wet, ["WeatherExp"])
    MEL.connect_material_expressions(weather_exp, "", rough_wet, "WeatherExp")

    spec_wet = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -220, 220)
    spec_wet.set_editor_property("description", "BlossomWetSpecular")
    spec_wet.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    spec_wet.set_editor_property("code", "return lerp(0.50, 0.72, saturate(WeatherExp.x));")
    WSC._make_custom_inputs(spec_wet, ["WeatherExp"])
    MEL.connect_material_expressions(weather_exp, "", spec_wet, "WeatherExp")

    sub_scale = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 40)
    sub_scale.set_editor_property("r", 0.45)
    sub_mul = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -200, -40)
    MEL.connect_material_expressions(bc_wet, "", sub_mul, "A")
    MEL.connect_material_expressions(sub_scale, "", sub_mul, "B")

    MEL.connect_material_property(bc_wet, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough_wet, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec_wet, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(sub_mul, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(tc_node, "A", unreal.MaterialProperty.MP_OPACITY_MASK)

    WSC.assert_material_compiled(mat, "M_PVE_FlowerBlossom")
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {mat_path}")
    return mat_path


def _load_or_dup_mi(src_path: str, dst_path: str):
    """Load existing MaterialInstanceConstant in-place (NEVER delete_asset, which nulls SKM slots!)
    or duplicate from src_path on first creation. Preserves source leaf/bark texture bindings."""
    folder = dst_path.rsplit("/", 1)[0]
    _ensure_dir(folder)
    if EAL.does_asset_exist(dst_path):
        asset = unreal.load_asset(dst_path)
        _require(isinstance(asset, unreal.MaterialInstanceConstant), f"Existing asset is not MIC: {dst_path}")
        return asset
    return _dup_asset(src_path, dst_path, force=False)


def _sync_mi_textures_from_source(src_path: str, dst_mi: unreal.MaterialInstanceConstant, master_mat: unreal.Material):
    """Ensure dst_mi retains Base Color / Normal texture parameters from its starter source MI."""
    src_mi = unreal.load_asset(src_path)
    if not isinstance(src_mi, unreal.MaterialInstance):
        return
    for tn in MEL.get_texture_parameter_names(master_mat):
        k = str(tn)
        if k in ("Base Color", "Normal"):
            tex = MEL.get_material_instance_texture_parameter_value(src_mi, k)
            if tex is not None:
                MEL.set_material_instance_texture_parameter_value(dst_mi, k, tex)


def repair_pve_skm_material_slots(shared: dict) -> dict:
    """Guarantee all PVE SkeletalMeshes have valid, non-null /Game/ material bindings on every slot."""
    skm_slot_maps = {
        f"{TREE_DIR}/SKM_PVE_HangzhouPlaneTree": [
            ("MI_PVE_HangzhouPlaneBark", shared["bark_plane"]),
            ("MI_PVE_HangzhouPlaneLeaf", shared["leaf_plane"]),
            ("MI_PVE_HangzhouPlaneBark", shared["bark_plane"]),
        ],
        f"{TREE_NARROW_DIR}/SKM_PVE_HangzhouPlaneTree_Narrow": [
            ("MI_PVE_HangzhouPlaneBark", shared["bark_plane"]),
            ("MI_PVE_HangzhouPlaneLeaf", shared["leaf_plane"]),
            ("MI_PVE_HangzhouPlaneBark", shared["bark_plane"]),
        ],
        f"{SHRUB_DIR}/SKM_PVE_EQuadShrub": [
            ("MI_PVE_EQuadShrubBark", shared["bark_shrub"]),
            ("MI_PVE_EQuadShrubLeaf", shared["leaf_shrub"]),
            ("MI_PVE_EQuadShrubBark", shared["bark_shrub"]),
        ],
        f"{FLOWER_DIR}/SKM_PVE_EQuadFlowerClump": [
            ("MI_PVE_EQuadFlowerLeaf", shared["leaf_flower"]),
            ("MI_PVE_EQuadFlowerBlossom", shared["blossom_flower"]),
            ("MI_PVE_EQuadFlowerLeaf", shared["leaf_flower"]),
        ],
    }
    repaired = {}
    for skm_path, expected in skm_slot_maps.items():
        if not EAL.does_asset_exist(skm_path):
            continue
        skm = unreal.load_asset(skm_path)
        if not isinstance(skm, unreal.SkeletalMesh):
            continue
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for i, m in enumerate(mats):
            if i < len(expected):
                slot_name, mat_path = expected[i]
                mat_obj = unreal.load_asset(mat_path)
                _require(mat_obj is not None, f"Missing PVE material {mat_path}")
                cur_path = m.material_interface.get_path_name() if m.material_interface else None
                if cur_path != mat_obj.get_path_name() or str(m.material_slot_name) != slot_name:
                    m.set_editor_property("material_interface", mat_obj)
                    m.set_editor_property("material_slot_name", unreal.Name(slot_name))
                    changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            _require(EAL.save_loaded_asset(skm, False), f"Failed to save repaired {skm_path}")
        repaired[skm_path.rsplit("/", 1)[-1]] = {
            "changed": changed,
            "slots": [m.material_interface.get_name() if m.material_interface else None for m in skm.get_editor_property("materials")],
        }
    return repaired


def build_shared_assets() -> dict:
    """Duplicate Dynamic Wind assets & build 100% self-contained weather-aware Hangzhou PVE materials under /Game/."""
    _ensure_dir(SHARED_DIR)
    _ensure_dir(MAT_DIR)

    provider = _dup_asset(SRC_WIND_PROVIDER, f"{SHARED_DIR}/DW_WindTransformProvider")
    wind_tree = _dup_asset(SRC_WIND_TREE, f"{SHARED_DIR}/PVE_Wind_Tree")
    wind_ground = _dup_asset(SRC_WIND_GROUND, f"{SHARED_DIR}/PVE_Wind_GroundScatter")

    pve_weather_master = _build_pve_weather_foliage_master()

    # 1. Hangzhou London Plane mottled pale grey-olive bark (bright warm pale plane bark!)
    bark_mi = _load_or_dup_mi(SRC_BARK_MI, f"{MAT_DIR}/MI_PVE_HangzhouPlaneBark")
    MEL.set_material_instance_parent(bark_mi, pve_weather_master)
    _sync_mi_textures_from_source(SRC_BARK_MI, bark_mi, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(bark_mi, "DefaultLit Trunk", True)
    MEL.set_material_instance_static_switch_parameter_value(bark_mi, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(bark_mi, "use Noise Based Tint", True)
    MEL.set_material_instance_vector_parameter_value(
        bark_mi, "BaseColor Tint", unreal.LinearColor(0.84, 0.82, 0.72, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        bark_mi, "BaseColor Noise Tint", unreal.LinearColor(0.54, 0.58, 0.46, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        bark_mi, "BaseColor Controls", unreal.LinearColor(1.0, 1.55, 1.05, 0.0)
    )
    MEL.set_material_instance_scalar_parameter_value(bark_mi, "Noise Tint Tiling", 2.4)
    MEL.set_material_instance_scalar_parameter_value(bark_mi, "WeatherWetResponse", 0.90)
    MEL.set_material_instance_scalar_parameter_value(bark_mi, "WeatherWetDarken", 0.56)
    MEL.set_material_instance_scalar_parameter_value(bark_mi, "WeatherWetRoughMul", 0.42)
    MEL.set_material_instance_scalar_parameter_value(bark_mi, "WeatherWetSpecBoost", 0.10)
    MEL.update_material_instance(bark_mi)
    EAL.save_loaded_asset(bark_mi, False)

    # 2. Hangzhou London Plane lush olive-emerald summer foliage (disable autumn brown seasons
    #    & disable Split Base Color Controls which inherited a 0.5x grey tint crush!)
    plane_leaf_mi = _load_or_dup_mi(SRC_LEAF_MI, f"{MAT_DIR}/MI_PVE_HangzhouPlaneLeaf")
    MEL.set_material_instance_parent(plane_leaf_mi, pve_weather_master)
    _sync_mi_textures_from_source(SRC_LEAF_MI, plane_leaf_mi, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(plane_leaf_mi, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(plane_leaf_mi, "Seasons", False)
    MEL.set_material_instance_static_switch_parameter_value(plane_leaf_mi, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(plane_leaf_mi, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(plane_leaf_mi, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "BaseColor Tint", unreal.LinearColor(0.52, 0.64, 0.36, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "BaseColor Controls", unreal.LinearColor(1.0, 1.45, 1.05, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.30, 1.0, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "Translucency Tint", unreal.LinearColor(0.68, 0.84, 0.24, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        plane_leaf_mi, "Translucency Controls", unreal.LinearColor(1.0, 1.55, 1.0, 0.0)
    )
    MEL.set_material_instance_scalar_parameter_value(plane_leaf_mi, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(plane_leaf_mi, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(plane_leaf_mi, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(plane_leaf_mi, "WeatherWetSpecBoost", 0.22)
    MEL.update_material_instance(plane_leaf_mi)
    EAL.save_loaded_asset(plane_leaf_mi, False)

    # 3. Hangzhou EQuad evergreen street shrub leaf & woody stem bark
    shrub_leaf_mi = _load_or_dup_mi(SRC_LEAF_MI, f"{MAT_DIR}/MI_PVE_EQuadShrubLeaf")
    MEL.set_material_instance_parent(shrub_leaf_mi, pve_weather_master)
    _sync_mi_textures_from_source(SRC_LEAF_MI, shrub_leaf_mi, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf_mi, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf_mi, "Seasons", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf_mi, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf_mi, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(shrub_leaf_mi, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "BaseColor Tint", unreal.LinearColor(0.40, 0.56, 0.30, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "BaseColor Controls", unreal.LinearColor(1.0, 1.35, 1.05, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.25, 1.0, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "Translucency Tint", unreal.LinearColor(0.55, 0.76, 0.22, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        shrub_leaf_mi, "Translucency Controls", unreal.LinearColor(1.0, 1.45, 1.0, 0.0)
    )
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf_mi, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf_mi, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf_mi, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(shrub_leaf_mi, "WeatherWetSpecBoost", 0.22)
    MEL.update_material_instance(shrub_leaf_mi)
    EAL.save_loaded_asset(shrub_leaf_mi, False)

    shrub_bark_mi = _load_or_dup_mi(SRC_BARK_MI, f"{MAT_DIR}/MI_PVE_EQuadShrubBark")
    MEL.set_material_instance_parent(shrub_bark_mi, pve_weather_master)
    _sync_mi_textures_from_source(SRC_BARK_MI, shrub_bark_mi, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(shrub_bark_mi, "DefaultLit Trunk", True)
    MEL.set_material_instance_static_switch_parameter_value(shrub_bark_mi, "Tint BaseColor", True)
    MEL.set_material_instance_vector_parameter_value(
        shrub_bark_mi, "BaseColor Tint", unreal.LinearColor(0.38, 0.34, 0.28, 1.0)
    )
    MEL.set_material_instance_scalar_parameter_value(shrub_bark_mi, "WeatherWetResponse", 0.90)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark_mi, "WeatherWetDarken", 0.56)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark_mi, "WeatherWetRoughMul", 0.42)
    MEL.set_material_instance_scalar_parameter_value(shrub_bark_mi, "WeatherWetSpecBoost", 0.10)
    MEL.update_material_instance(shrub_bark_mi)
    EAL.save_loaded_asset(shrub_bark_mi, False)

    # 4. Hangzhou EQuad herbaceous flower bed leaf + vibrant azalea rose blossom!
    flower_leaf_mi = _load_or_dup_mi(SRC_PLANT_MI, f"{MAT_DIR}/MI_PVE_EQuadFlowerLeaf")
    MEL.set_material_instance_parent(flower_leaf_mi, pve_weather_master)
    _sync_mi_textures_from_source(SRC_PLANT_MI, flower_leaf_mi, pve_weather_master)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf_mi, "DefaultLit Trunk", False)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf_mi, "Split Base Color Controls", False)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf_mi, "Tint BaseColor", True)
    MEL.set_material_instance_static_switch_parameter_value(flower_leaf_mi, "Tint Translucency", True)
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "BaseColor Tint", unreal.LinearColor(0.36, 0.54, 0.28, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "BaseColor Tint Leaves", unreal.LinearColor(1.0, 1.0, 1.0, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "BaseColor Controls", unreal.LinearColor(1.0, 1.35, 1.05, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "BaseColor Controls Leaf Backside", unreal.LinearColor(1.0, 1.25, 1.0, 0.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "Translucency Tint", unreal.LinearColor(0.48, 0.72, 0.22, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        flower_leaf_mi, "Translucency Controls", unreal.LinearColor(1.0, 1.40, 1.0, 0.0)
    )
    MEL.set_material_instance_scalar_parameter_value(flower_leaf_mi, "WeatherWetResponse", 0.92)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf_mi, "WeatherWetDarken", 0.78)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf_mi, "WeatherWetRoughMul", 0.30)
    MEL.set_material_instance_scalar_parameter_value(flower_leaf_mi, "WeatherWetSpecBoost", 0.22)
    MEL.update_material_instance(flower_leaf_mi)
    EAL.save_loaded_asset(flower_leaf_mi, False)

    blossom_master_path = _build_flower_blossom_master()
    blossom_mi_path = f"{MAT_DIR}/MI_PVE_EQuadFlowerBlossom"
    if EAL.does_asset_exist(blossom_mi_path):
        blossom_mi = unreal.load_asset(blossom_mi_path)
    else:
        blossom_mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_PVE_EQuadFlowerBlossom",
            MAT_DIR,
            unreal.MaterialInstanceConstant,
            unreal.MaterialInstanceConstantFactoryNew(),
        )
    MEL.set_material_instance_parent(blossom_mi, unreal.load_asset(blossom_master_path))
    # Hangzhou street azalea / rose-pink street flower bed palette
    MEL.set_material_instance_vector_parameter_value(
        blossom_mi, "BlossomColor", unreal.LinearColor(0.84, 0.14, 0.34, 1.0)
    )
    MEL.set_material_instance_vector_parameter_value(
        blossom_mi, "BlossomHighlight", unreal.LinearColor(1.0, 0.56, 0.70, 1.0)
    )
    MEL.update_material_instance(blossom_mi)
    EAL.save_loaded_asset(blossom_mi, False)

    shared = {
        "provider": provider.get_path_name(),
        "wind_tree": wind_tree.get_path_name(),
        "wind_ground": wind_ground.get_path_name(),
        "bark_plane": bark_mi.get_path_name(),
        "leaf_plane": plane_leaf_mi.get_path_name(),
        "leaf_shrub": shrub_leaf_mi.get_path_name(),
        "bark_shrub": shrub_bark_mi.get_path_name(),
        "leaf_flower": flower_leaf_mi.get_path_name(),
        "blossom_flower": blossom_mi.get_path_name(),
    }
    shared["repaired_skms"] = repair_pve_skm_material_slots(shared)
    return shared


def _duplicate_parts_with_material(src_folder: str, part_names: list[str], dst_folder: str, mat_path: str) -> list[str]:
    """Duplicate PVE leaf StaticMeshes into /Game/.../Parts/ and assign a /Game/ material to slot 0
    BEFORE PVE export so BuildNaniteAssemblyData creates & saves companion SKM_*/SK_* inside /Game/!"""
    _ensure_dir(dst_folder)
    mat = unreal.load_asset(mat_path)
    _require(mat is not None, f"Missing material {mat_path}")
    out_refs = []
    for name in part_names:
        src = f"{src_folder}/{name}"
        dst = f"{dst_folder}/{name}"
        sm = _dup_asset(src, dst, force=True)
        _require(isinstance(sm, unreal.StaticMesh), f"Expected StaticMesh at {dst}")
        sm.set_material(0, mat)
        EAL.save_loaded_asset(sm, False)
        out_refs.append(f"{dst}.{name}")
    return out_refs


def _repoint_foliage_palette(pcg_sub, node, new_mesh_refs: list[str]):
    data = _get_node_prop(node, "foliageInfos")
    infos = data["foliageInfos"]
    for i, ref in enumerate(new_mesh_refs):
        if i < len(infos):
            infos[i]["mesh"] = {"refPath": ref}
    _patch_node(pcg_sub, node, {"foliageInfos": infos})


def _repoint_mesher_bark(pcg_sub, mesher_node, bark_mat_ref: str):
    data = _get_node_prop(mesher_node, "mesherSettings")
    ms = data["mesherSettings"]
    md = ms["materialDetails"]
    for setup in md.get("materialSetups", []):
        setup["bDeriveFromTrunkTextureSetup"] = False
        setup["material"] = {"refPath": bark_mat_ref}
    _patch_node(pcg_sub, mesher_node, {"mesherSettings": ms})


def _check_plugin_deps(asset_path: str) -> list[str]:
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    pkg = asset_path.split(".")[0]
    deps = list(reg.get_dependencies(pkg, unreal.AssetRegistryDependencyOptions()))
    return [str(d) for d in deps if "/ProceduralVegetationEditor/" in str(d)]


async def _execute_and_export(
    pve_sub,
    pve_asset,
    dst_folder: str,
    mesh_name: str,
    collision_mode,
    wind_settings_path: str,
) -> dict:
    export_entries = list(pve_sub.get_export_settings(pve_asset))
    _require(export_entries, f"No export node found in {pve_asset.get_path_name()}")
    export_node_name = export_entries[0].node_name

    exec_res = pve_sub.execute_graph(pve_asset)
    for _ in range(600):
        if exec_res.is_complete:
            break
        await asyncio.sleep(0.25)
    _require(
        exec_res.is_complete and exec_res.error == "" and getattr(exec_res.value, "succeeded", True),
        f"PVE execute_graph failed for {mesh_name}: {exec_res.error}",
    )

    settings = export_entries[0].settings.copy()
    settings.set_editor_property("content_browser_folder", unreal.DirectoryPath(path=dst_folder))
    settings.set_editor_property("mesh_name", mesh_name)
    settings.set_editor_property("export_mesh_type", unreal.PVExportMeshType.SKELETAL_MESH)
    settings.set_editor_property("replace_policy", unreal.PVAssetReplacePolicy.REPLACE)
    settings.set_editor_property("create_nanite_foliage", True)
    settings.set_editor_property("nanite_shape_preservation", unreal.NaniteShapePreservation.VOXELIZE)
    settings.set_editor_property("collision_generation", collision_mode)
    wind_cfg = unreal.load_asset(wind_settings_path)
    if wind_cfg is not None:
        settings.set_editor_property("wind_settings", wind_cfg)

    exp_res = pve_sub.export_with_settings(pve_asset, export_node_name, settings, overwrite_existing=True, save=True)
    for _ in range(1200):
        if exp_res.is_complete:
            break
        await asyncio.sleep(0.5)
    _require(
        exp_res.is_complete and exp_res.error == "" and getattr(exp_res.value, "succeeded", True),
        f"PVE export failed for {mesh_name}: {exp_res.error}",
    )

    top_asset = pve_asset.get_outer() if isinstance(pve_asset, unreal.PCGGraph) else pve_asset
    EAL.save_loaded_asset(top_asset, False)
    exported_node = exp_res.value.nodes[0]
    created = list(exported_node.created_assets)
    skm_path = f"{dst_folder}/{mesh_name}"
    skm = unreal.load_asset(skm_path)
    _require(isinstance(skm, unreal.SkeletalMesh), f"Missing exported SKM at {skm_path}; created={created}")

    ns = skm.get_editor_property("nanite_settings")
    asm = ns.get_editor_property("nanite_assembly_data")
    parts = list(asm.get_editor_property("parts"))
    part_paths = [str(p) for p in parts]
    plugin_deps = _check_plugin_deps(skm.get_path_name())
    b = skm.get_bounds()
    z_min = float(b.origin.z - b.box_extent.z)
    z_max = float(b.origin.z + b.box_extent.z)

    return {
        "mesh_path": skm.get_path_name(),
        "created_assets": created,
        "warnings": list(exported_node.warnings) + list(exp_res.value.warnings),
        "nanite_enabled": bool(ns.get_editor_property("enabled")),
        "assembly_parts_count": len(part_paths),
        "plugin_part_refs": [p for p in part_paths if "/ProceduralVegetationEditor/" in p],
        "plugin_asset_deps": plugin_deps,
        "bounds_origin_cm": [round(float(b.origin.x), 1), round(float(b.origin.y), 1), round(float(b.origin.z), 1)],
        "bounds_extent_cm": [round(float(b.box_extent.x), 1), round(float(b.box_extent.y), 1), round(float(b.box_extent.z), 1)],
        "bounds_z_cm": [round(z_min, 1), round(z_max, 1)],
        "raw_height_cm": round(z_max - z_min, 1),
        "raw_width_cm": [round(2.0 * float(b.box_extent.x), 1), round(2.0 * float(b.box_extent.y), 1)],
        "raw_max_radius_cm": round(
            max(abs(float(b.origin.x)) + float(b.box_extent.x), abs(float(b.origin.y)) + float(b.box_extent.y)), 1
        ),
    }


def _make_cylinder_envelope_collider(radius_cm: float, height_cm: float = 2400.0) -> unreal.PVColliderParams:
    """Create a UE 5.9 PVColliderParams TRIM_OUTSIDE cylinder centered on the trunk (BasicShapes/Cylinder R=50 cm, H=100 cm)."""
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    _require(isinstance(cyl, unreal.StaticMesh), "Missing /Engine/BasicShapes/Cylinder")
    cp = unreal.PVColliderParams()
    cp.set_editor_property("mesh", cyl)
    cp.set_editor_property("collision_type", unreal.PVCollisionType.TRIM_OUTSIDE)
    cp.set_editor_property("smoothness_amount", 2)
    cp.set_editor_property("smoothness_factor", 0.5)
    cp.set_editor_property(
        "transform",
        unreal.Transform(
            unreal.Vector(0.0, 0.0, 0.5 * height_cm - 200.0),
            unreal.Rotator(0.0, 0.0, 0.0),
            unreal.Vector(radius_cm / 50.0, radius_cm / 50.0, height_cm / 100.0),
        ),
    )
    return cp


def make_wall_avoid_collider(
    wall_offset_xy_cm: tuple[float, float],
    wall_yaw_deg: float = 0.0,
    wall_length_cm: float = 1200.0,
    wall_thickness_cm: float = 200.0,
    wall_height_cm: float = 2400.0,
    collision_type=None,
) -> unreal.PVColliderParams:
    """Helper to build a building-facade PVColliderParams box (AVOID or TRIM_INSIDE) in tree-local UE cm space.
    BasicShapes/Cube is 100x100x100 cm centered at origin."""
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    _require(isinstance(cube, unreal.StaticMesh), "Missing /Engine/BasicShapes/Cube")
    cp = unreal.PVColliderParams()
    cp.set_editor_property("mesh", cube)
    cp.set_editor_property(
        "collision_type",
        collision_type if collision_type is not None else unreal.PVCollisionType.AVOID,
    )
    cp.set_editor_property("smoothness_amount", 4)
    cp.set_editor_property("smoothness_factor", 0.75)
    cp.set_editor_property(
        "transform",
        unreal.Transform(
            unreal.Vector(float(wall_offset_xy_cm[0]), float(wall_offset_xy_cm[1]), 0.5 * wall_height_cm),
            unreal.Rotator(0.0, 0.0, float(wall_yaw_deg)),
            unreal.Vector(wall_length_cm / 100.0, wall_thickness_cm / 100.0, wall_height_cm / 100.0),
        ),
    )
    return cp


def _splice_object_interaction(
    graph,
    upstream_node,
    downstream_node,
    colliders: list,
    downstream_in_pin: str = "In",
):
    """Splice a native UE 5.9 PVObjectInteractionSettings node between two connected PVE nodes."""
    _require(upstream_node is not None and downstream_node is not None, "Missing upstream/downstream nodes for ObjectInteraction")
    oi_node, oi_settings = graph.add_node_of_type(unreal.PVObjectInteractionSettings)
    params = oi_settings.get_editor_property("object_interaction_settings")
    params.set_editor_property("colliders", list(colliders))
    oi_settings.set_editor_property("object_interaction_settings", params)

    graph.remove_edge(upstream_node, unreal.Name("Out"), downstream_node, unreal.Name(downstream_in_pin))
    graph.add_edge(upstream_node, unreal.Name("Out"), oi_node, unreal.Name("In"))
    graph.add_edge(oi_node, unreal.Name("Out"), downstream_node, unreal.Name(downstream_in_pin))
    return oi_node


async def build_hangzhou_plane_tree(
    shared: dict,
    variant: str = "standard",
    extra_colliders: list | None = None,
) -> dict:
    """Build pruned Hangzhou London Plane tree (悬铃木) with strict wall-clear crown envelope,
    bare lower trunk >= 3.8 m (zero shop sign occlusion), realistic leaf twig scale, and native
    PVE ObjectInteraction TRIM_OUTSIDE / AVOID collider enforcement."""
    _require(variant in PLANE_TREE_PROFILES, f"Unknown plane tree variant: {variant}")
    cfg = PLANE_TREE_PROFILES[variant]
    out_dir = cfg["dir"]
    _ensure_dir(out_dir)
    parts_dir = f"{out_dir}/Parts"
    twig_refs = _duplicate_parts_with_material(
        SRC_TREE_PARTS,
        [f"Leaf_Twig_0{i}" for i in range(1, 6)],
        parts_dir,
        shared["leaf_plane"],
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{out_dir}/{cfg['graph_name']}"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(SRC_TREE_GRAPH)
    pve_asset = pve_sub.create_graph(cfg["graph_name"], out_dir, sample)
    g = _as_graph(pve_sub, pve_asset)

    # 1. Disable FromBottom carve (which re-grounds canopy to Z=0!) and demo Manual Edit!
    for disable_name in ("ProceduralVegetationCarve_1", "Manual Edit_0"):
        nd = _find_node(g, disable_name)
        if nd is not None:
            _patch_node(pcg_sub, nd, {"bEnabled": False})

    # 2. Tune Grower_0: refined Hangzhou pruned urban London Plane (bare trunk >= 3.8 m,
    #    upright vase scaffold limbs sized to match distance-tiered wall clearance!)
    g0 = _find_node(g, "ProceduralVegetationGrower_0")
    gp0 = _get_node_prop(g0, "growerParams")["growerParams"]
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
        _make_curve_key(0.00, 0.00),
        _make_curve_key(cfg["bare_trunk_end"], 0.00),
        _make_curve_key(cfg["crown_ramp_start"], 0.85),
        _make_curve_key(0.68, 0.94),
        _make_curve_key(1.00, 1.00),
    ]
    tg0["axillaryPriorityChildGradient"]["editorCurveData"]["keys"] = [
        _make_curve_key(0.00, 0.72),
        _make_curve_key(0.50, 0.88),
        _make_curve_key(1.00, 0.96),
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
    _patch_node(pcg_sub, g0, {"growerParams": gp0})

    # If extra building wall colliders were supplied, also feed them to Grower_0 colliderSettings
    # so phototropic light detection naturally bends growth away from shaded building facades!
    if extra_colliders:
        s0 = g0.get_settings()
        gp0_struct = s0.get_editor_property("grower_params")
        gp0_struct.set_editor_property("collider_settings", list(extra_colliders))
        s0.set_editor_property("grower_params", gp0_struct)

    # 3. Restrain Grower_3 (graft branch palette source — previously 5.0 m!)
    g3 = _find_node(g, "ProceduralVegetationGrower_3")
    if g3 is not None:
        gp3 = _get_node_prop(g3, "growerParams")["growerParams"]
        gp3["growthCycles"] = 3
        gp3["trunkGrowth"]["plantTargetLength"] = cfg["g3_plant_length"]
        gp3["phyllotaxy"]["axilAngle"] = cfg["trunk_axil_angle"]
        gp3["gravityParams"]["gravitationalForce"] = 2.0
        _patch_node(pcg_sub, g3, {"growerParams": gp3})

    # 4. Tune Grower_4 (tertiary twigs: zero lower-trunk water-sprouts, compact upper twigs)
    g4 = _find_node(g, "ProceduralVegetationGrower_4")
    if g4 is not None:
        gp4 = _get_node_prop(g4, "growerParams")["growerParams"]
        gp4["growthCycles"] = cfg["g4_cycles"]
        gp4["phyllotaxy"]["axilAngle"] = cfg["g4_axil_angle"]
        gp4["trunkGrowth"]["plantTargetLength"] = cfg["g4_plant_length"]
        gp4["trunkGrowth"]["axillaryPriorityGradient"]["editorCurveData"]["keys"] = [
            _make_curve_key(0.00, 0.00),
            _make_curve_key(cfg["g4_bare_end"], 0.00),
            _make_curve_key(cfg["g4_bare_end"] + 0.08, 0.82),
            _make_curve_key(1.00, 1.00),
        ]
        gp4["gravityParams"]["gravitationalForce"] = cfg["g4_grav_force"]
        gp4["gravityParams"]["minGravitationalDot"] = cfg["min_grav_dot"]
        _patch_node(pcg_sub, g4, {"growerParams": gp4})

    # 5. Upward vase sweep via ProceduralVegetationGravity_0 (+Z direction!):
    #    Curves full, lush grown limbs gracefully upward into an authentic Hangzhou street plane
    #    vase silhouette WITHOUT amputating major boughs! Thick trunk stays dead vertical while
    #    outer boughs arch neatly inside the wall clearance envelope.
    grav = _find_node(g, "ProceduralVegetationGravity_0")
    if grav is not None:
        gv = _get_node_prop(grav, "gravitySettings")["gravitySettings"]
        gv["mode"] = "Gravity"
        gv["direction"] = {"x": 0.0, "y": 0.0, "z": 1.0}
        gv["gravity"] = cfg["upward_vase_strength"]
        gv["angleCorrection"] = cfg["upward_angle_correction"]
        _patch_node(pcg_sub, grav, {"gravitySettings": gv})

    # 6. Restrain GraftDistributor_0 (previously baseScale=2.0 @ 80 deg -> caused 18 m canopy explosion!)
    graft_dist = _find_node(g, "GraftDistributor_0")
    if graft_dist is not None:
        ps = _get_node_prop(graft_dist, "parametricSettings")["parametricSettings"]
        ps["spacingSettings"]["branchDensity"] = cfg["graft_density"]
        ps["spacingSettings"]["relativeStart"] = cfg["graft_rel_start"]
        ps["angleSettings"]["axilAngle"] = cfg["graft_axil_angle"]
        ps["scaleSettings"]["baseScale"] = cfg["graft_base_scale"]
        _patch_node(pcg_sub, graft_dist, {"parametricSettings": ps})

    # 7. Splice native PVObjectInteractionSettings between Gravity_0 -> Mesher_0 (AFTER Carve_0 so bud IDs
    #    remain intact!) to enforce a hard cylindrical TRIM_OUTSIDE crown envelope (+ optional building wall colliders).
    mesher = _find_node(g, "ProceduralVegetationMesher_0")
    outer_colliders = []
    if extra_colliders:
        outer_colliders.extend(extra_colliders)
    outer_colliders.append(_make_cylinder_envelope_collider(cfg["envelope_radius_cm"]))
    _splice_object_interaction(g, grav, mesher, outer_colliders, downstream_in_pin="In")

    # 8. Parametric upper-crown foliage distribution: guarantees ZERO leaves below 40% height (~4.2 m,
    #    keeping all 1F shop signs 100% legible!) and lush, full, evenly scaled summer foliage across all
    #    crown branches (gen >= 1), even after ObjectInteraction trims outer tips!
    fd = _find_node(g, "ProceduralVegetationFoliageDistributor_0")
    if fd is not None:
        fd.get_settings().set_editor_property("mode", unreal.PVDistributionSettingsMode.PARAMETRIC_SETTINGS)
        ps = _get_node_prop(fd, "parametricSettings")["parametricSettings"]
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
        ps["scaleSettings"]["randomizeScaleMaximum"] = 1.22
        ps["scaleSettings"]["scaleRamp"]["editorCurveData"]["keys"] = [
            _make_curve_key(0.00, 0.82),
            _make_curve_key(0.50, 1.00),
            _make_curve_key(1.00, 0.78),
        ]
        _patch_node(pcg_sub, fd, {"parametricSettings": ps})

    # 9. Repoint Foliage Palette & Mesher -> /Game/ materials!
    _repoint_foliage_palette(pcg_sub, _find_node(g, "ProceduralVegetationFoliage_0"), twig_refs)
    _repoint_mesher_bark(pcg_sub, mesher, shared["bark_plane"])

    res = await _execute_and_export(
        pve_sub,
        pve_asset,
        out_dir,
        cfg["mesh_name"],
        unreal.PVCollisionGeneration.TRUNK_ONLY,
        shared["wind_tree"],
    )
    # Guarantee SKM trunk slot uses MI_PVE_HangzhouPlaneBark & strip any stale plugin bark ref!
    skm = unreal.load_asset(res["mesh_path"])
    bark_mat = unreal.load_asset(shared["bark_plane"])
    if isinstance(skm, unreal.SkeletalMesh) and bark_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for m in mats:
            if m.material_interface and (
                "Bark" in m.material_interface.get_name()
                or "/ProceduralVegetationEditor/" in m.material_interface.get_path_name()
            ):
                m.set_editor_property("material_interface", bark_mat)
                m.set_editor_property("material_slot_name", unreal.Name("MI_PVE_HangzhouPlaneBark"))
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            reg = unreal.AssetRegistryHelpers.get_asset_registry()
            reg.scan_modified_asset_files([skm.get_path_name().split(".")[0]])
            res["plugin_asset_deps"] = _check_plugin_deps(skm.get_path_name())

    raw_h = max(100.0, float(res["raw_height_cm"]))
    world_scale = cfg["target_height_cm"] / raw_h
    scaled_max_radius_m = (float(res["raw_max_radius_cm"]) * world_scale) / 100.0
    res["variant"] = variant
    res["target_height_cm"] = cfg["target_height_cm"]
    res["computed_world_scale"] = round(world_scale, 4)
    res["scaled_max_radius_m"] = round(scaled_max_radius_m, 2)
    res["budget_max_radius_m"] = cfg["max_world_radius_m"]
    res["within_envelope_budget"] = (
        cfg["min_world_radius_m"] <= scaled_max_radius_m <= cfg["max_world_radius_m"]
        and res["assembly_parts_count"] >= 1
        and raw_h >= 650.0
    )
    _require(
        res["assembly_parts_count"] >= 1 and raw_h >= 650.0,
        f"Plane tree variant '{variant}' produced stunted/leafless geometry: raw_h={raw_h}, parts={res['assembly_parts_count']}",
    )
    _require(
        scaled_max_radius_m <= cfg["max_world_radius_m"],
        f"Plane tree variant '{variant}' exceeded radius budget: {scaled_max_radius_m:.2f} m > {cfg['max_world_radius_m']} m",
    )
    return res


async def build_equad_shrub(shared: dict) -> dict:
    """Build self-contained woody Hangzhou street shrub (SKM_PVE_EQuadShrub, collision=NONE, GroundScatter wind)."""
    _ensure_dir(SHRUB_DIR)
    parts_dir = f"{SHRUB_DIR}/Parts"
    twig_refs = _duplicate_parts_with_material(
        SRC_TREE_PARTS,
        ["Leaf_Twig_01", "Leaf_Twig_04"],
        parts_dir,
        shared["leaf_shrub"],
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{SHRUB_DIR}/PVE_EQuadShrub"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(SRC_SHRUB_GRAPH)
    pve_asset = pve_sub.create_graph("PVE_EQuadShrub", SHRUB_DIR, sample)
    g = _as_graph(pve_sub, pve_asset)

    # Compact lush multi-stem street shrub
    g0 = _find_node(g, "ProceduralVegetationGrower_0")
    gp0 = _get_node_prop(g0, "growerParams")["growerParams"]
    gp0["growthCycles"] = 15
    gp0["randomSeed"] = 3309
    gp0["trunkGrowth"]["plantTargetLength"] = 1.6
    gp0["trunkGrowth"]["branchTargetLength"] = 0.9
    gp0["trunkGrowth"]["segmentLength"] = 0.08
    gp0["trunkGrowth"]["branchScale"] = 1.35
    gp0["auxin"]["apicalDominance"] = 0.05
    gp0["phyllotaxy"]["axilAngle"] = 52.0
    _patch_node(pcg_sub, g0, {"growerParams": gp0})

    _repoint_foliage_palette(pcg_sub, _find_node(g, "ProceduralVegetationFoliage_0"), twig_refs)
    _repoint_mesher_bark(pcg_sub, _find_node(g, "ProceduralVegetationMesher_0"), shared["bark_shrub"])

    res = await _execute_and_export(
        pve_sub,
        pve_asset,
        SHRUB_DIR,
        "SKM_PVE_EQuadShrub",
        unreal.PVCollisionGeneration.NONE,
        shared["wind_ground"],
    )
    skm = unreal.load_asset(res["mesh_path"])
    bark_mat = unreal.load_asset(shared["bark_shrub"])
    if isinstance(skm, unreal.SkeletalMesh) and bark_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for m in mats:
            if m.material_interface and "Bark" in m.material_interface.get_name():
                m.set_editor_property("material_interface", bark_mat)
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            res["plugin_asset_deps"] = _check_plugin_deps(skm.get_path_name())
    return res


async def build_equad_flower_clump(shared: dict) -> dict:
    """Build self-contained Hangzhou street flowering clump (green leaves + rose-azalea Tip_Cluster blossoms!)."""
    _ensure_dir(FLOWER_DIR)
    parts_dir = f"{FLOWER_DIR}/Parts"
    leaf_refs = _duplicate_parts_with_material(
        SRC_PLANT_PARTS,
        [f"Leaf_0{i}" for i in range(1, 6)],
        parts_dir,
        shared["leaf_flower"],
    )
    blossom_refs = _duplicate_parts_with_material(
        SRC_PLANT_PARTS,
        ["Tip_Cluster"],
        parts_dir,
        shared["blossom_flower"],
    )

    pve_sub = unreal.get_editor_subsystem(unreal.ProceduralVegetationEditorSubsystem)
    pcg_sub = unreal.get_editor_subsystem(unreal.PCGEditorSubsystem)
    pve_path = f"{FLOWER_DIR}/PVE_EQuadFlowerClump"
    if EAL.does_asset_exist(pve_path):
        EAL.delete_asset(pve_path)

    sample = unreal.load_asset(SRC_PLANT_GRAPH)
    pve_asset = pve_sub.create_graph("PVE_EQuadFlowerClump", FLOWER_DIR, sample)
    g = _as_graph(pve_sub, pve_asset)

    # Boost flower tip cluster density & scale so vivid rose blossoms bloom generously at clump top!
    fd0 = _find_node(g, "ProceduralVegetationFoliageDistributor_0")
    if fd0 is not None:
        ps0 = _get_node_prop(fd0, "parametricSettings")["parametricSettings"]
        ps0["spacingSettings"]["branchDensity"] = 6
        ps0["spacingSettings"]["relativeStart"] = 0.55
        if "scaleSettings" in ps0:
            ps0["scaleSettings"]["baseScale"] = max(1.85, float(ps0["scaleSettings"].get("baseScale", 1.0)) * 1.9)
        _patch_node(pcg_sub, fd0, {"parametricSettings": ps0})

    # ProceduralVegetationFoliage_0 = Tip_Cluster (blossoms!), ProceduralVegetationFoliage_1 = Leaf_01..05 (green!)
    _repoint_foliage_palette(pcg_sub, _find_node(g, "ProceduralVegetationFoliage_0"), blossom_refs)
    _repoint_foliage_palette(pcg_sub, _find_node(g, "ProceduralVegetationFoliage_1"), leaf_refs)
    _repoint_mesher_bark(pcg_sub, _find_node(g, "ProceduralVegetationMesher_0"), shared["leaf_flower"])

    res = await _execute_and_export(
        pve_sub,
        pve_asset,
        FLOWER_DIR,
        "SKM_PVE_EQuadFlowerClump",
        unreal.PVCollisionGeneration.NONE,
        shared["wind_ground"],
    )
    skm = unreal.load_asset(res["mesh_path"])
    leaf_mat = unreal.load_asset(shared["leaf_flower"])
    if isinstance(skm, unreal.SkeletalMesh) and leaf_mat:
        mats = list(skm.get_editor_property("materials"))
        changed = False
        for m in mats:
            if m.material_interface and "MI_PVE_Plant_01" in m.material_interface.get_name():
                m.set_editor_property("material_interface", leaf_mat)
                changed = True
        if changed:
            skm.set_editor_property("materials", mats)
            EAL.save_loaded_asset(skm, False)
            res["plugin_asset_deps"] = _check_plugin_deps(skm.get_path_name())
    return res


def _find_target_tree_instance() -> dict:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == TARGET_PROP_LABEL), None)
    tx_cm, ty_cm = 100.0 * TARGET_LOCAL_XY[0], -100.0 * TARGET_LOCAL_XY[1]

    # Recover preferred yaw from sidecar JSON if present, without blindly trusting a stale instance index
    saved_rot = [0.0, 0.0, 0.0]
    sidecar = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Setup" / "TechEval_2026_11" / "exp2_target_tree.json"
    if sidecar.is_file():
        rec = json.loads(sidecar.read_text(encoding="utf-8"))
        if "target" in rec and "rotation" in rec["target"]:
            saved_rot = list(rec["target"]["rotation"])

    best_idx, best_dist, best_xf = -1, 1e9, None
    if actor is not None:
        comp = actor.get_editor_property("instances")
        for i in range(comp.get_instance_count()):
            xf = comp.get_instance_transform(i, world_space=True)
            d = math.hypot(xf.translation.x - tx_cm, xf.translation.y - ty_cm)
            if d < best_dist:
                best_dist, best_idx, best_xf = d, i, xf

    # If a placeholder instance still sits within 120 cm of Tree #67, return it for underground collapse;
    # otherwise Tree #67 is already declaratively suppressed in placements.json -> blockout.json!
    if best_idx >= 0 and best_dist < 120.0:
        return {
            "actor_label": TARGET_PROP_LABEL,
            "instance_index": best_idx,
            "suppress_needed": True,
            "translation": [best_xf.translation.x, best_xf.translation.y, 0.0],
            "rotation": [best_xf.rotation.rotator().roll, best_xf.rotation.rotator().pitch, best_xf.rotation.rotator().yaw],
            "scale": [best_xf.scale3d.x, best_xf.scale3d.y, best_xf.scale3d.z],
        }
    return {
        "actor_label": TARGET_PROP_LABEL,
        "instance_index": -1,
        "suppress_needed": False,
        "translation": [tx_cm, ty_cm, 0.0],
        "rotation": saved_rot,
        "scale": [1.0, 1.0, 1.0],
    }


def deploy_guoda_corridor_showcase(shared: dict, tree_res: dict, shrub_res: dict, flower_res: dict) -> dict:
    """Deploy the pruned Hangzhou London Plane tree at Tree #67 + alternating PVE shrub & flower strip
    along Guoda Rd East (perp_south=4.75 m, collinear with tree pits, zero carriageway encroachment)."""
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cls = unreal.load_class(None, "/Script/USCViterbi.USCDynamicWindTreeActor")
    _require(cls is not None, "Missing C++ class USCDynamicWindTreeActor")

    provider = unreal.load_asset(shared["provider"])
    tree_skm = unreal.load_asset(tree_res["mesh_path"])
    shrub_skm = unreal.load_asset(shrub_res["mesh_path"])
    flower_skm = unreal.load_asset(flower_res["mesh_path"])

    # Clean up old Phase 1 draft actor if still present so there is no overlap
    for a in list(ea.get_all_level_actors()):
        if a.get_actor_label() == OLD_EXP2_LABEL:
            ea.destroy_actor(a)

    # 1. Collapse baseline Tree #67 only if it is not yet declaratively suppressed in placements.json
    target = _find_target_tree_instance()
    t, r = target["translation"], target["rotation"]
    if target.get("suppress_needed") and int(target["instance_index"]) >= 0:
        prop_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == TARGET_PROP_LABEL), None)
        _require(prop_actor is not None, f"Missing {TARGET_PROP_LABEL}")
        prop_comp = prop_actor.get_editor_property("instances")
        idx = int(target["instance_index"])
        hidden_xf = unreal.Transform(
            unreal.Vector(t[0], t[1], -5000.0),
            unreal.Rotator(r[0], r[1], r[2]),
            unreal.Vector(0.001, 0.001, 0.001),
        )
        prop_comp.update_instance_transform(idx, hidden_xf, world_space=True, mark_render_state_dirty=True, teleport=True)

    raw_tree_h = max(100.0, float(tree_res["raw_height_cm"]))
    target_h_cm = float(tree_res.get("target_height_cm", PLANE_TREE_PROFILES["standard"]["target_height_cm"]))
    tree_scale = max(0.35, min(2.5, target_h_cm / raw_tree_h))

    tree_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == TREE_ACTOR_LABEL), None)
    loc = unreal.Vector(t[0], t[1], 0.0)
    rot = unreal.Rotator(0.0, 0.0, float(r[2]))
    if tree_actor is None:
        tree_actor = ea.spawn_actor_from_class(cls, loc, rot)
        tree_actor.set_actor_label(TREE_ACTOR_LABEL)
        tree_actor.set_editor_property("tags", [unreal.Name("USC.Vegetation.PVE")])
        tree_actor.set_editor_property("is_spatially_loaded", False)
    else:
        tree_actor.set_actor_location_and_rotation(loc, rot, False, True)
    tree_actor.set_actor_scale3d(unreal.Vector(tree_scale, tree_scale, tree_scale))
    tree_actor.set_editor_property("wind_direction", unreal.Vector(0.85, 0.52, 0.0))
    tree_actor.set_editor_property("wind_speed_mps", 6.5)
    tree_actor.set_editor_property("wind_amplitude", 1.25)
    tree_actor.configure_tree(tree_skm, provider, 24.0 / tree_scale, 420.0 / tree_scale)

    # 2. Compute exact Guoda Rd East shrub & flower bed transforms along perp_south=4.75 m (z=0.0 m sidewalk)
    #    Segment 1: p0=(-7.83, -223.111), u=(-0.99461, -0.10367), south_n=(0.10367, -0.99461)
    #    Tree #67 at along=20.81 m, Tree #109 at along=31.81 m, Tree #110 at along=42.81 m.
    p0x, p0y = -7.83, -223.111
    ux, uy = -0.99461, -0.10367
    nx, ny = 0.10367, -0.99461
    perp_m = 4.75

    def _pt_cm(along_m: float, lateral_jitter_m: float = 0.0):
        lx = p0x + ux * along_m + nx * (perp_m + lateral_jitter_m)
        ly = p0y + uy * along_m + ny * (perp_m + lateral_jitter_m)
        return unreal.Vector(100.0 * lx, -100.0 * ly, 0.0)

    raw_shrub_h = max(25.0, float(shrub_res["raw_height_cm"]))
    raw_flower_h = max(15.0, float(flower_res["raw_height_cm"]))

    # Alternating lush Hangzhou street planting strip:
    # Strip A (east of Tree #67, foreground of saddle view): along 16.5..19.0 m
    # Strip B (between Tree #67 & Tree #109, framing 西湖茶舍 & HOTEL CAFE): along 22.7..30.0 m
    # Strip C (between Tree #109 & Tree #110, framing Cafe & LAWSON): along 33.8..40.5 m
    shrub_specs = [
        (17.7, 0.05, 75.0, 22.0),
        (23.9, -0.04, 82.0, 115.0),
        (26.5, 0.06, 78.0, 210.0),
        (29.0, -0.05, 84.0, 305.0),
        (35.3, 0.04, 80.0, 60.0),
        (38.6, -0.04, 76.0, 175.0),
    ]
    flower_specs = [
        (16.6, -0.12, 54.0, 15.0),
        (18.8, 0.10, 58.0, 95.0),
        (22.7, 0.12, 56.0, 165.0),
        (25.2, -0.10, 62.0, 240.0),
        (27.8, 0.10, 58.0, 320.0),
        (30.1, -0.10, 54.0, 48.0),
        (33.9, 0.08, 56.0, 132.0),
        (37.0, -0.08, 60.0, 224.0),
        (40.2, 0.08, 55.0, 290.0),
    ]

    shrub_xfs = []
    for along, lat, target_h_cm, yaw in shrub_specs:
        s = max(0.15, min(3.0, target_h_cm / raw_shrub_h))
        shrub_xfs.append(unreal.Transform(_pt_cm(along, lat), unreal.Rotator(0.0, 0.0, yaw), unreal.Vector(s, s, s)))

    flower_xfs = []
    for along, lat, target_h_cm, yaw in flower_specs:
        s = max(0.15, min(3.5, target_h_cm / raw_flower_h))
        # Slight wide footprint (1.15x XY) for full street flower bed look
        flower_xfs.append(unreal.Transform(_pt_cm(along, lat), unreal.Rotator(0.0, 0.0, yaw), unreal.Vector(s * 1.15, s * 1.15, s)))

    def _spawn_or_update_group(label: str, skm, xfs: list):
        act = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == label), None)
        origin = unreal.Vector(-3000.0, 23000.0, 0.0)
        if act is None:
            act = ea.spawn_actor_from_class(cls, origin, unreal.Rotator(0.0, 0.0, 0.0))
            act.set_actor_label(label)
            act.set_editor_property("tags", [unreal.Name("USC.Vegetation.PVE")])
            act.set_editor_property("is_spatially_loaded", False)
        else:
            act.set_actor_location_and_rotation(origin, unreal.Rotator(0.0, 0.0, 0.0), False, True)
            act.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
        act.set_editor_property("wind_direction", unreal.Vector(0.85, 0.52, 0.0))
        act.set_editor_property("wind_speed_mps", 6.5)
        act.set_editor_property("wind_amplitude", 1.25)
        act.configure_foliage_instances(skm, provider, xfs, False, 0, 0)
        return act

    _spawn_or_update_group(SHRUB_ACTOR_LABEL, shrub_skm, shrub_xfs)
    _spawn_or_update_group(FLOWER_ACTOR_LABEL, flower_skm, flower_xfs)

    # 3. Ground the shrub & flower strips in clean Hangzhou granite-edged dark-soil planting beds
    #    matching the exact height & stone tone of adjacent tree_pits (no collision!).
    soil_mi_path = f"{MAT_DIR}/MI_PVE_PlantingSoil"
    curb_mi_path = f"{MAT_DIR}/MI_PVE_PlantingCurb"
    base_blk_mat = unreal.load_asset("/Game/USC/Materials/Blockout/M_BlkSurface")
    if isinstance(base_blk_mat, unreal.Material):
        for mpath, mname, col, rough in [
            (soil_mi_path, "MI_PVE_PlantingSoil", (0.045, 0.032, 0.022), 0.96),
            (curb_mi_path, "MI_PVE_PlantingCurb", (0.28, 0.29, 0.30), 0.72),
        ]:
            mi = unreal.load_asset(mpath) if EAL.does_asset_exist(mpath) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                mname, MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
            )
            MEL.set_material_instance_parent(mi, base_blk_mat)
            MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(col[0], col[1], col[2], 1.0))
            MEL.set_material_instance_scalar_parameter_value(mi, "DryRoughness", rough)
            MEL.set_material_instance_scalar_parameter_value(mi, "WetResponse", 0.75)
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi, False)

    cube_sm = unreal.load_asset("/Engine/BasicShapes/Cube")
    soil_mat = unreal.load_asset(soil_mi_path)
    curb_mat = unreal.load_asset(curb_mi_path)
    # Remove previous bed actors if regenerating
    for a in list(ea.get_all_level_actors()):
        if a.get_actor_label().startswith("pve_equad_planting_bed_"):
            ea.destroy_actor(a)
    bed_yaw = 174.05  # Exact Guoda Rd East alignment
    bed_segments = [
        ("strip_a", 16.0, 19.4),
        ("strip_b", 22.1, 30.6),
        ("strip_c", 33.2, 41.2),
    ]
    if isinstance(cube_sm, unreal.StaticMesh) and soil_mat and curb_mat:
        for bname, a0, a1 in bed_segments:
            mid = 0.5 * (a0 + a1)
            length_m = a1 - a0
            center = _pt_cm(mid, 0.0)
            # Outer granite curb frame (1.28 m wide, 10 cm tall)
            curb_act = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(center.x, center.y, 4.5), unreal.Rotator(0.0, 0.0, bed_yaw))
            curb_act.set_actor_label(f"pve_equad_planting_bed_{bname}_curb")
            curb_act.set_editor_property("tags", [unreal.Name("USC.Vegetation.PVE")])
            curb_act.set_editor_property("is_spatially_loaded", False)
            curb_act.set_actor_scale3d(unreal.Vector(length_m, 1.28, 0.09))
            cc = curb_act.get_component_by_class(unreal.StaticMeshComponent)
            cc.set_static_mesh(cube_sm)
            cc.set_material(0, curb_mat)
            cc.set_collision_profile_name("NoCollision")
            # Inner dark earth mulch bed (1.06 m wide, sits cleanly inside granite rim at z=9.2 cm!)
            soil_act = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(center.x, center.y, 5.2), unreal.Rotator(0.0, 0.0, bed_yaw))
            soil_act.set_actor_label(f"pve_equad_planting_bed_{bname}_soil")
            soil_act.set_editor_property("tags", [unreal.Name("USC.Vegetation.PVE")])
            soil_act.set_editor_property("is_spatially_loaded", False)
            soil_act.set_actor_scale3d(unreal.Vector(length_m - 0.18, 1.06, 0.088))
            sc = soil_act.get_component_by_class(unreal.StaticMeshComponent)
            sc.set_static_mesh(cube_sm)
            sc.set_material(0, soil_mat)
            sc.set_collision_profile_name("NoCollision")

    # Probe trunk collision at z=100 cm AND verify shrubs have ZERO collision!
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    trunk_hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(t[0] - 120.0, t[1], 100.0),
        unreal.Vector(t[0] + 120.0, t[1], 100.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True,
    )
    shrub_pt = _pt_cm(23.9, -0.04)
    shrub_hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(shrub_pt.x - 60.0, shrub_pt.y, 40.0),
        unreal.Vector(shrub_pt.x + 60.0, shrub_pt.y, 40.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True,
    )

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    return {
        "tree_actor": TREE_ACTOR_LABEL,
        "tree_scale": round(tree_scale, 4),
        "tree_world_height_cm": round(raw_tree_h * tree_scale, 1),
        "tree_trunk_hit_1m": trunk_hit is not None,
        "shrub_instances": len(shrub_xfs),
        "flower_instances": len(flower_xfs),
        "shrub_collision_free": shrub_hit is None,
    }


async def rebuild_plane_trees_and_redeploy() -> dict:
    """VEG-01 targeted entry point: rebuild standard & narrow wall-clear London Plane trees
    and update pve_equad_plane_showcase in-place without rebuilding unchanged shrubs/flowers."""
    shared = {
        "provider": f"{SHARED_DIR}/DW_WindTransformProvider.DW_WindTransformProvider",
        "wind_tree": f"{SHARED_DIR}/PVE_Wind_Tree.PVE_Wind_Tree",
        "wind_ground": f"{SHARED_DIR}/PVE_Wind_GroundScatter.PVE_Wind_GroundScatter",
        "bark_plane": f"{MAT_DIR}/MI_PVE_HangzhouPlaneBark.MI_PVE_HangzhouPlaneBark",
        "leaf_plane": f"{MAT_DIR}/MI_PVE_HangzhouPlaneLeaf.MI_PVE_HangzhouPlaneLeaf",
    }
    if not EAL.does_asset_exist(f"{MAT_DIR}/MI_PVE_HangzhouPlaneLeaf"):
        shared = build_shared_assets()

    tree_std = await build_hangzhou_plane_tree(shared, variant="standard")
    tree_narrow = await build_hangzhou_plane_tree(shared, variant="narrow")

    # Update live pve_equad_plane_showcase in-place (preserving existing shrubs, flowers, planting beds)
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tree_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == TREE_ACTOR_LABEL), None)
    _require(tree_actor is not None, f"Missing showcase actor {TREE_ACTOR_LABEL}")
    provider = unreal.load_asset(shared["provider"])
    tree_skm = unreal.load_asset(tree_std["mesh_path"])
    raw_tree_h = max(100.0, float(tree_std["raw_height_cm"]))
    target_h_cm = float(tree_std["target_height_cm"])
    tree_scale = max(0.35, min(2.5, target_h_cm / raw_tree_h))
    tree_actor.set_actor_scale3d(unreal.Vector(tree_scale, tree_scale, tree_scale))
    tree_actor.configure_tree(tree_skm, provider, 24.0 / tree_scale, 420.0 / tree_scale)

    # Probe trunk collision at z=100 cm
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    loc = tree_actor.get_actor_location()
    trunk_hit = unreal.SystemLibrary.line_trace_single(
        world,
        unreal.Vector(loc.x - 120.0, loc.y, 100.0),
        unreal.Vector(loc.x + 120.0, loc.y, 100.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True,
    )
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {
        "tree_standard": tree_std,
        "tree_narrow": tree_narrow,
        "showcase_scale": round(tree_scale, 4),
        "showcase_world_height_cm": round(raw_tree_h * tree_scale, 1),
        "showcase_trunk_hit_1m": trunk_hit is not None,
    }


async def build_all() -> dict:
    shared = build_shared_assets()
    tree_res = await build_hangzhou_plane_tree(shared, variant="standard")
    tree_narrow_res = await build_hangzhou_plane_tree(shared, variant="narrow")
    shrub_res = await build_equad_shrub(shared)
    flower_res = await build_equad_flower_clump(shared)
    deploy_res = deploy_guoda_corridor_showcase(shared, tree_res, shrub_res, flower_res)
    return {
        "shared": shared,
        "tree": tree_res,
        "tree_narrow": tree_narrow_res,
        "shrub": shrub_res,
        "flower": flower_res,
        "deploy": deploy_res,
    }
