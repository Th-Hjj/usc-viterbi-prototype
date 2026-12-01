"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_wulin_fountain (八少女雕塑与音乐喷泉 — LM-11).

Migrates all 10 material slots off legacy M_Lm* (removing fake WashNits=140 painted glow &
opaque plastic water tubes) onto the UE 5.9 Substrate + Lumen + MegaLights pipeline:
  - /Game/HZD/Materials/Arch/lm_wulin_fountain/M_Arch_FountainWater
      Opaque Nanite-compatible animated water surface (concentric nozzle ripples, raindrop rings,
      mirror reflections, zero daytime emissive, subtle night underwater caustics & warm trough bounce).
  - /Game/HZD/Materials/Arch/lm_wulin_fountain/M_Arch_FountainJet
      Translucent two-sided Substrate water plume & overflow cascade veil (`split_translucency: ["FountainJet"]`,
      upward aerated froth motion, downward cascade veil on lower wall, sunlit silvery spray by day,
      turquoise-cyan underwater illumination by night via MPC_Weather).
  - /Game/HZD/Materials/Arch/M_Arch_PBRSurface
      True physical PBR stonework, fluorocarbon-coated white stainless steel sculptures, bronze nozzles,
      and flush five-petal granite apron (calibrated to Data/LookDev/pbr_calibration_contract.json).
  - /Game/HZD/Materials/Arch/M_Arch_FixtureGlow (under /Game/HZD/Materials/WulinDetail/MI_WF_*)
      Night-only recessed warm-gold rim light & submerged turquoise-cyan projector lenses (DayNits=0).
  - Real physical MegaLights underwater & rim-wash spotlights via Tools/unreal/arch_lighting.py
      (tagged HZD.ArchLight.lm_wulin_fountain, ALL night_only=True -> M_WF_NightWashFunction).

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\HangzhouDelivery\\Tools\\unreal\\setup_wulin_fountain_lookdev.py",
        run_name="__main__",
    )["RESULT"]
"""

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

ASSET_ID = "lm_wulin_fountain"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_wulin_fountain/asset.json"
SURVEY_PATH = REPO / "Data/City/raw/research/wulin_landmark_models/fountain_survey.json"
MESH_PATH = "/Game/HZD/Assets/landmarks/lm_wulin_fountain/SM_LM_WulinFountain"

ARCH_ROOT = "/Game/HZD/Materials/Arch"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"
MPC_PATH = "/Game/HZD/Materials/MPC_Weather"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_create_material(folder: str, name: str) -> unreal.Material:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Failed to load/create material: {path}")
    MEL.delete_all_material_expressions(mat)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    return mat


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


def _apply_params_and_save(mi: unreal.MaterialInstanceConstant, parent_mat: unreal.Material, params: dict) -> str:
    scalars = {str(n) for n in MEL.get_scalar_parameter_names(parent_mat)}
    vectors = {str(n) for n in MEL.get_vector_parameter_names(parent_mat)}
    for k, v in params.items():
        if k in scalars:
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        elif k in vectors:
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
        else:
            raise KeyError(f"Unknown param {k} on parent {parent_mat.get_name()}")
    MEL.update_material_instance(mi)
    _require(EAL.save_loaded_asset(mi, False), f"Failed to save {mi.get_path_name()}")
    return mi.get_path_name()


def _connect_custom(mat: unreal.Material, desc: str, code: str, inputs_map: dict, keys: list[str], x: int, y: int, rgb: bool = False):
    node = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    node.set_editor_property("description", desc)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", TYPES.CMOT_FLOAT3 if rgb else TYPES.CMOT_FLOAT1)
    pins = []
    for k in keys:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", k)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    for k in keys:
        _require(MEL.connect_material_expressions(inputs_map[k], "", node, k), f"Connect failed: {desc} <- {k}")
    return node


def ensure_arch_masters() -> dict:
    names = ("M_Arch_PBRSurface", "M_Arch_FixtureGlow")
    if not all(EAL.does_asset_exist(f"{ARCH_ROOT}/{n}") for n in names):
        runpy.run_path(str(TOOLS_UNREAL / "build_arch_materials.py"), run_name="__main__")
    masters = {}
    for n in names:
        m = unreal.load_asset(f"{ARCH_ROOT}/{n}")
        _require(isinstance(m, unreal.Material), f"Missing master material {ARCH_ROOT}/{n}")
        masters[n] = m
    return masters


def build_fountain_water_master(mpc) -> unreal.Material:
    """Build opaque Nanite-compatible animated fountain pool water (upper basin + lower catch trough)."""
    mat = _get_or_create_material(ARCH_FOLDER, "M_Arch_FountainWater")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)

    inputs = {}
    row = [0]

    def _node(cls, x=-1300, **props):
        n = MEL.create_material_expression(mat, cls, x, row[0] * 86)
        row[0] += 1
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def _param(key, val):
        if isinstance(val, tuple):
            inputs[key] = _node(
                unreal.MaterialExpressionVectorParameter,
                parameter_name=key,
                default_value=unreal.LinearColor(*val, 1.0),
            )
        else:
            inputs[key] = _node(
                unreal.MaterialExpressionScalarParameter,
                parameter_name=key,
                default_value=float(val),
            )

    def _weather(name):
        inputs[name] = _node(
            unreal.MaterialExpressionCollectionParameter,
            collection=mpc,
            parameter_name=name,
        )

    inputs["WP"] = _node(unreal.MaterialExpressionWorldPosition)
    inputs["V"] = _node(unreal.MaterialExpressionCameraVectorWS)
    inputs["Time"] = _node(unreal.MaterialExpressionTime)
    _weather("Wetness")
    _weather("RainIntensity")
    _weather("NightLights")
    _weather("NightEmissiveScale")

    for k, v in dict(
        DeepWaterColor=(0.012, 0.036, 0.044),
        ShallowRimColor=(0.024, 0.064, 0.072),
        UnderlightColor=(0.08, 0.78, 0.90),
        LowerRimReflectColor=(1.0, 0.62, 0.24),
        Roughness=0.048,
        RippleStrength=0.14,
        RippleSpeed=1.65,
        NightUnderlightNits=2.8,
        LowerRimNits=1.5,
    ).items():
        _param(k, v)

    # Shared helper: fountain centre (0,0) + 5 musician pools in UE world metres (x_east, -y_north)
    water_geom = """
float2 p = WP.xy * 0.01;
float isUpper = step(55.0, WP.z);
float dC = length(p);
float d1 = length(p - float2(-4.9,  8.5));
float d2 = length(p - float2( 6.3,  8.5));
float d3 = length(p - float2(-8.6, -2.1));
float d4 = length(p - float2( 9.1, -2.4));
float d5 = length(p - float2( 0.0, -8.5));
float dMus = min(min(min(d1, d2), min(d3, d4)), d5);
float ringC = exp(-pow((dC - 3.55) / 1.45, 2.0));
float ringM = exp(-pow((dMus - 1.95) / 1.05, 2.0));
float nozzleRing = saturate(ringC + ringM * 0.85);
"""

    base_expr = _connect_custom(
        mat,
        "WaterBaseColor",
        water_geom
        + """
float foam = nozzleRing * isUpper * 0.45;
float3 col = lerp(DeepWaterColor.rgb, ShallowRimColor.rgb, saturate(foam + (1.0 - isUpper) * 0.25));
// Subtle bright aerated foam sparkle right around nozzle crowns
float sp = 0.5 + 0.5 * sin(dC * 26.0 - Time * 4.5) * cos(p.x * 11.0 + p.y * 13.0);
col += float3(0.06, 0.08, 0.085) * foam * smoothstep(0.65, 0.98, sp);
return col;
""",
        inputs,
        ["WP", "Time", "DeepWaterColor", "ShallowRimColor"],
        -380,
        0,
        rgb=True,
    )
    MEL.connect_material_property(base_expr, "", MP.MP_BASE_COLOR)

    rough_expr = _connect_custom(
        mat,
        "WaterRoughness",
        water_geom
        + """
float foamR = nozzleRing * isUpper * 0.06;
float rainR = saturate(RainIntensity) * 0.025;
return clamp(Roughness + foamR + rainR, 0.025, 0.24);
""",
        inputs,
        ["WP", "Roughness", "RainIntensity"],
        -380,
        140,
        rgb=False,
    )
    MEL.connect_material_property(rough_expr, "", MP.MP_ROUGHNESS)

    # Analytic multi-ring concentric ripples + capillary wind waves + raindrop rings (ZERO ddx/ddy!)
    norm_expr = _connect_custom(
        mat,
        "WaterRippleNormal",
        water_geom
        + """
float t = Time * RippleSpeed;
float2 grad = float2(0.0, 0.0);

// Concentric circular waves radiating from central fountain nozzle ring
float2 uC = p / max(dC, 0.05);
float wC = cos(dC * 16.0 - t * 4.2) * exp(-abs(dC - 3.65) * 0.22);
grad += uC * (wC * 0.52 * isUpper);

// Concentric ripples around nearest musician pool
float2 mPos = float2(-4.9, 8.5);
float md = d1;
if (d2 < md) { md = d2; mPos = float2( 6.3,  8.5); }
if (d3 < md) { md = d3; mPos = float2(-8.6, -2.1); }
if (d4 < md) { md = d4; mPos = float2( 9.1, -2.4); }
if (d5 < md) { md = d5; mPos = float2( 0.0, -8.5); }
float2 uM = (p - mPos) / max(md, 0.05);
float wM = cos(md * 20.0 - t * 4.8) * exp(-abs(md - 2.04) * 0.42);
grad += uM * (wM * 0.42 * isUpper);

// Crossing capillary wind ripples (upper basin + lower catch trough)
float2 k1 = float2(3.7, 2.3);
float2 k2 = float2(-2.9, 4.1);
float2 k3 = float2(7.4, -5.8);
grad += k1 * (0.045 * cos(dot(p, k1) + t * 2.1));
grad += k2 * (0.038 * cos(dot(p, k2) - t * 2.6));
grad += k3 * (0.018 * cos(dot(p, k3) + t * 3.7));

// Lower catch trough shimmer from cascading overflow curtain (fine multi-directional capillary ripples, zero coarse zebra rings)
float lowerSplashX = (1.0 - isUpper) * (0.22 * cos(p.x * 13.5 + p.y * 9.2 + t * 5.2) + 0.16 * sin(p.x * 21.0 - p.y * 17.5 - t * 6.4));
float lowerSplashY = (1.0 - isUpper) * (0.22 * sin(p.x * 11.2 - p.y * 14.8 + t * 4.8) + 0.16 * cos(p.x * 18.5 + p.y * 23.0 + t * 6.1));
grad += float2(lowerSplashX, lowerSplashY);

// Raindrop impact rings when RainIntensity > 0
float rAmp = saturate(RainIntensity);
if (rAmp > 0.01) {
    float2 cell = floor(p * 1.9);
    float2 f = frac(p * 1.9) - 0.5;
    float h = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
    float age = frac(Time * 1.45 + h);
    float rd = length(f);
    float ring = cos((rd - age * 0.48) * 34.0) * exp(-abs(rd - age * 0.48) * 14.0) * (1.0 - age);
    grad += (f / max(rd, 0.02)) * ring * rAmp * 0.55;
}

float s = clamp(RippleStrength, 0.0, 0.65);
return normalize(float3(-grad.x * s, grad.y * s, 1.0));
""",
        inputs,
        ["WP", "Time", "RainIntensity", "RippleStrength", "RippleSpeed"],
        -380,
        280,
        rgb=True,
    )
    MEL.connect_material_property(norm_expr, "", MP.MP_NORMAL)

    # Strictly night-only underwater turquoise caustic shimmer & warm catch-trough rim reflection
    emissive_expr = _connect_custom(
        mat,
        "WaterNightCaustics",
        water_geom
        + """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float ns = max(NightEmissiveScale, 0.05);
float t = Time * RippleSpeed;
float caustic = 0.58 + 0.42 * sin(p.x * 4.8 + t * 2.4) * cos(p.y * 5.2 - t * 2.9);
float upperGlow = isUpper * (0.18 + 0.82 * nozzleRing) * caustic * NightUnderlightNits;
float lowerCaustic = 0.65 + 0.35 * sin(p.x * 8.4 + t * 3.1) * cos(p.y * 8.9 - t * 3.4);
float lowerShimmer = (1.0 - isUpper) * lowerCaustic * LowerRimNits;
float3 col = UnderlightColor.rgb * upperGlow + LowerRimReflectColor.rgb * lowerShimmer;
return col * nl * ns;
""",
        inputs,
        [
            "WP", "Time", "NightLights", "NightEmissiveScale",
            "UnderlightColor", "LowerRimReflectColor",
            "RippleSpeed", "NightUnderlightNits", "LowerRimNits",
        ],
        -380,
        420,
        rgb=True,
    )
    MEL.connect_material_property(emissive_expr, "", MP.MP_EMISSIVE_COLOR)

    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {mat.get_path_name()}")
    return mat


def build_fountain_jet_master(mpc) -> unreal.Material:
    """Build translucent two-sided Substrate animated water plume & overflow cascade veil."""
    mat = _get_or_create_material(ARCH_FOLDER, "M_Arch_FountainJet")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property(
        "translucency_lighting_mode",
        unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
    )

    inputs = {}
    row = [0]

    def _node(cls, x=-1300, **props):
        n = MEL.create_material_expression(mat, cls, x, row[0] * 86)
        row[0] += 1
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def _param(key, val):
        if isinstance(val, tuple):
            inputs[key] = _node(
                unreal.MaterialExpressionVectorParameter,
                parameter_name=key,
                default_value=unreal.LinearColor(*val, 1.0),
            )
        else:
            inputs[key] = _node(
                unreal.MaterialExpressionScalarParameter,
                parameter_name=key,
                default_value=float(val),
            )

    def _weather(name):
        inputs[name] = _node(
            unreal.MaterialExpressionCollectionParameter,
            collection=mpc,
            parameter_name=name,
        )

    inputs["WP"] = _node(unreal.MaterialExpressionWorldPosition)
    inputs["N"] = _node(unreal.MaterialExpressionVertexNormalWS)
    inputs["V"] = _node(unreal.MaterialExpressionCameraVectorWS)
    inputs["Time"] = _node(unreal.MaterialExpressionTime)
    _weather("Wetness")
    _weather("RainIntensity")
    _weather("NightLights")
    _weather("NightEmissiveScale")

    for k, v in dict(
        DaySprayColor=(0.82, 0.89, 0.92),
        NightJetCyanColor=(0.14, 0.88, 0.98),
        NightJetCoreColor=(0.70, 0.97, 1.0),
        NightVeilWarmColor=(1.0, 0.68, 0.30),
        JetOpacityMin=0.22,
        JetOpacityMax=0.66,
        VeilOpacity=0.30,
        JetRoughness=0.14,
        FlowSpeed=5.2,
        NightJetNits=18.0,
        NightVeilNits=1.6,
    ).items():
        _param(k, v)

    # Shared kinematic & height separation:
    #   z < 1.31 m => OverflowWaterVeil cascading DOWN the black stone basin wall
    #   z >= 1.31 m => Rising aerated fountain plumes, fine spray & droplets shooting UPWARD
    jet_common = """
float z_m = WP.z * 0.01;
float isJet = smoothstep(1.29, 1.36, z_m);
float ang = atan2(WP.y, WP.x);
float r_m = length(WP.xy * 0.01);

// Rising frothy filaments for vertical plumes (scroll UP with Time)
float sUp1 = 0.5 + 0.5 * sin(z_m * 3.8 - Time * FlowSpeed + r_m * 5.2 + ang * 19.0);
float sUp2 = 0.5 + 0.5 * cos(z_m * 9.5 - Time * FlowSpeed * 1.65 - ang * 37.0 + r_m * 11.0);
float jetFroth = saturate(0.38 + 0.42 * sUp1 + 0.30 * sUp2);

// Smooth vertical feathering: dense bubbly core near nozzles (1.3..5.0 m), airy mist near crest (9..13 m)
float hNorm = saturate((z_m - 1.30) / 11.8);
float tipFade = 1.0 - smoothstep(0.55, 1.0, hNorm) * 0.62;
float rootBoost = 1.0 - smoothstep(0.0, 0.28, hNorm);

// Downward glistening liquid film on lower stone basin wall (fine world-space rivulets, ZERO coarse polygon-alias blotches!)
float2 pm = WP.xy * 0.01;
float vDn1 = 0.5 + 0.5 * sin(pm.x * 26.0 + pm.y * 29.0 + sin(z_m * 6.0 + Time * FlowSpeed * 0.65) * 0.8);
float vDn2 = 0.5 + 0.5 * cos(pm.x * 43.0 - pm.y * 37.0 + z_m * 9.0 + Time * FlowSpeed * 0.95);
float veilStreak = saturate(0.25 + 0.45 * vDn1 + 0.30 * vDn2);

float ndv = saturate(abs(dot(normalize(N), normalize(V))));
float fres = pow(1.0 - ndv, 2.4);
"""

    diff_expr = _connect_custom(
        mat,
        "JetDiffuseAlbedo",
        jet_common
        + """
float3 jetCol = DaySprayColor.rgb * lerp(0.78, 1.0, jetFroth);
// Keep overflow veil optically clear dark water so staggered dark basalt courses stay crisp underneath!
float3 veilCol = DaySprayColor.rgb * lerp(0.06, 0.14, veilStreak);
return lerp(veilCol, jetCol, isJet);
""",
        inputs,
        ["WP", "N", "V", "Time", "FlowSpeed", "DaySprayColor"],
        -760,
        0,
        rgb=True,
    )

    rough_expr = _connect_custom(
        mat,
        "JetRoughnessOut",
        jet_common
        + """
float rJet = clamp(JetRoughness + 0.14 * (1.0 - jetFroth), 0.06, 0.36);
float rVeil = clamp(0.030 + 0.025 * (1.0 - veilStreak), 0.025, 0.09);
return lerp(rVeil, rJet, isJet);
""",
        inputs,
        ["WP", "N", "V", "Time", "FlowSpeed", "JetRoughness"],
        -760,
        140,
        rgb=False,
    )

    norm_expr = _connect_custom(
        mat,
        "JetDynamicNormal",
        jet_common
        + """
float nx = (isJet > 0.5)
    ? (sin(z_m * 12.0 - Time * FlowSpeed * 1.4 + ang * 23.0) * 0.18)
    : (sin(pm.x * 31.0 + pm.y * 27.0 + z_m * 5.0 + Time * FlowSpeed * 0.7) * 0.08);
float ny = (isJet > 0.5)
    ? (cos(z_m * 15.0 - Time * FlowSpeed * 1.8 - r_m * 9.0) * 0.16)
    : (cos(pm.x * 23.0 - pm.y * 35.0 + z_m * 11.0 + Time * FlowSpeed * 0.9) * 0.07);
return normalize(float3(nx, ny, 1.0));
""",
        inputs,
        ["WP", "N", "V", "Time", "FlowSpeed"],
        -760,
        280,
        rgb=True,
    )

    emissive_expr = _connect_custom(
        mat,
        "JetNightEmissive",
        jet_common
        + """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float ns = max(NightEmissiveScale, 0.05);

// Nighttime underwater projection: brightest crisp turquoise-white near nozzles, feathering upward
float3 jetTint = lerp(NightJetCyanColor.rgb, NightJetCoreColor.rgb, rootBoost * 0.62 * jetFroth);
float jetLum = NightJetNits * lerp(0.28, 1.0, jetFroth) * lerp(0.32, 1.15, tipFade) * (0.65 + 0.55 * rootBoost);

// Overflow cascade catches warm 2700K rim LED near bottom (z<0.55 m) & cool cyan overflow near weir (z>0.95 m)
float warmZone = 1.0 - smoothstep(0.12, 0.65, z_m);
float coolZone = smoothstep(0.85, 1.28, z_m);
float3 veilTint = NightVeilWarmColor.rgb * (0.25 + 0.95 * warmZone) + NightJetCyanColor.rgb * (0.45 * coolZone);
float veilLum = NightVeilNits * (0.35 + 0.85 * veilStreak);

return lerp(veilTint * veilLum, jetTint * jetLum, isJet) * nl * ns;
""",
        inputs,
        [
            "WP", "N", "V", "Time", "FlowSpeed",
            "NightLights", "NightEmissiveScale",
            "NightJetCyanColor", "NightJetCoreColor", "NightVeilWarmColor",
            "NightJetNits", "NightVeilNits",
        ],
        -760,
        420,
        rgb=True,
    )

    cov_expr = _connect_custom(
        mat,
        "JetSubstrateWeight",
        jet_common
        + """
float rainBoost = 1.0 + saturate(RainIntensity) * 0.10;
// Soft silhouette + aerated filament opacity so jets read as luminous misty water, never solid plastic tubes!
float jetCov = lerp(JetOpacityMin, JetOpacityMax, saturate(jetFroth * 0.82 + fres * 0.25)) * tipFade * rainBoost;
float veilCov = saturate(VeilOpacity * (0.55 + 0.65 * veilStreak + 0.35 * fres));
return clamp(lerp(veilCov, jetCov, isJet), 0.06, 0.82);
""",
        inputs,
        [
            "WP", "N", "V", "Time", "FlowSpeed", "RainIntensity",
            "JetOpacityMin", "JetOpacityMax", "VeilOpacity",
        ],
        -760,
        560,
        rgb=False,
    )

    slab = MEL.create_material_expression(mat, unreal.MaterialExpressionSubstrateSlabBSDF, -440, 120)
    f0_water = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -760, 700)
    f0_water.set_editor_property("constant", unreal.LinearColor(0.025, 0.025, 0.025, 1.0))

    _require(MEL.connect_material_expressions(diff_expr, "", slab, "Diffuse Albedo"), "Connect Diffuse Albedo failed")
    _require(MEL.connect_material_expressions(f0_water, "", slab, "F0"), "Connect F0 failed")
    _require(MEL.connect_material_expressions(rough_expr, "", slab, "Roughness"), "Connect Roughness failed")
    _require(MEL.connect_material_expressions(norm_expr, "", slab, "Normal"), "Connect Normal failed")
    if not MEL.connect_material_expressions(emissive_expr, "", slab, "Emissive Color"):
        _require(
            MEL.connect_material_expressions(emissive_expr, "", slab, "EmissiveColor"),
            "Connect Emissive Color failed on SubstrateSlabBSDF",
        )

    weight_node = MEL.create_material_expression(mat, unreal.MaterialExpressionSubstrateWeight, -180, 180)
    _require(MEL.connect_material_expressions(slab, "", weight_node, "A"), "Connect SubstrateWeight A failed")
    _require(MEL.connect_material_expressions(cov_expr, "", weight_node, "Weight"), "Connect SubstrateWeight Weight failed")
    _require(
        MEL.connect_material_property(weight_node, "", MP.MP_FRONT_MATERIAL),
        "Failed to connect SubstrateWeight to MP_FRONT_MATERIAL",
    )

    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {mat.get_path_name()}")
    return mat


def build_fountain_materials(masters: dict, m_water: unreal.Material, m_jet: unreal.Material) -> dict:
    """Create/update all 8 MI_Arch_* + 2 MI_WF_* material instances for lm_wulin_fountain."""
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]

    slot_to_mat = {}

    # 6 true physical PBR opaque slots (strictly within Data/LookDev/pbr_calibration_contract.json)
    pbr_specs = {
        # Outer dark honed granite pool curb (lum=0.051 >= 0.025)
        "BasinCoping": dict(
            BaseColor=(0.048, 0.052, 0.056),
            Roughness=0.42,
            RoughnessVariation=0.12,
            Metallic=0.0,
            SurfaceType=0.0,
            TexScale=1.0,
            AlbedoVariation=0.055,
            NormalStrength=0.16,
            JointSpacingU=0.85,
            JointSpacingV=0.60,
            JointWidth=0.010,
            JointDarken=0.24,
            WetResponse=0.78,
        ),
        # Sloped dark basalt overflow cascade wall — continuously wet sheen (lum=0.035 >= 0.025, rough=0.24 >= 0.18)
        "WetBasinStone": dict(
            BaseColor=(0.032, 0.035, 0.040),
            Roughness=0.24,
            RoughnessVariation=0.10,
            Metallic=0.0,
            SurfaceType=0.0,
            TexScale=1.2,
            AlbedoVariation=0.075,
            NormalStrength=0.24,
            JointSpacingU=0.37,
            JointSpacingV=0.174,
            JointWidth=0.012,
            JointDarken=0.36,
            WetResponse=0.85,
        ),
        # Sculptural white granite/cast-stone pedestals rising out of the upper water
        "WhitePedestal": dict(
            BaseColor=(0.50, 0.52, 0.51),
            Roughness=0.46,
            RoughnessVariation=0.12,
            Metallic=0.0,
            SurfaceType=0.0,
            TexScale=1.0,
            AlbedoVariation=0.045,
            NormalStrength=0.14,
            JointSpacingU=0.90,
            JointSpacingV=0.45,
            JointWidth=0.006,
            JointDarken=0.14,
            WetResponse=0.78,
        ),
        # Iconic Eight Maidens fluorocarbon white stainless steel sculptures (lum=0.655 <= 0.72, semi-gloss sheen)
        "SculptureWhitePaint": dict(
            BaseColor=(0.64, 0.66, 0.65),
            Roughness=0.28,
            RoughnessVariation=0.05,
            Metallic=0.04,
            SurfaceType=2.0,
            TexScale=1.0,
            AlbedoVariation=0.025,
            NormalStrength=0.04,
            JointSpacingU=4.0,
            JointSpacingV=4.0,
            JointWidth=0.0,
            JointDarken=0.0,
            WetResponse=0.60,
        ),
        # Weathered bronze fountain nozzles and submerged ring manifolds
        "NozzleBronze": dict(
            BaseColor=(0.42, 0.31, 0.16),
            Roughness=0.32,
            RoughnessVariation=0.08,
            Metallic=0.88,
            SurfaceType=1.0,
            TexScale=2.0,
            AlbedoVariation=0.05,
            NormalStrength=0.08,
            JointSpacingU=2.0,
            JointSpacingV=2.0,
            JointWidth=0.0,
            JointDarken=0.0,
            WetResponse=0.65,
        ),
        # Flush 1.65 m five-petal granite plinth apron surrounding LowerPavementCoping
        "TerraceGranite": dict(
            BaseColor=(0.22, 0.23, 0.24),
            Roughness=0.56,
            RoughnessVariation=0.14,
            Metallic=0.0,
            SurfaceType=0.0,
            TexScale=1.0,
            AlbedoVariation=0.06,
            NormalStrength=0.16,
            JointSpacingU=0.60,
            JointSpacingV=0.60,
            JointWidth=0.008,
            JointDarken=0.20,
            WetResponse=0.82,
        ),
    }
    for slot_name, params in pbr_specs.items():
        mi = _get_or_create_mic(ARCH_FOLDER, f"MI_Arch_{slot_name}", m_pbr)
        _apply_params_and_save(mi, m_pbr, params)
        slot_to_mat[slot_name] = mi

    # Animated opaque pool water (UpperWater + LowerCatchWater)
    mi_water = _get_or_create_mic(ARCH_FOLDER, "MI_Arch_UpperPoolWater", m_water)
    _apply_params_and_save(
        mi_water,
        m_water,
        dict(
            DeepWaterColor=(0.012, 0.036, 0.044),
            ShallowRimColor=(0.024, 0.064, 0.072),
            UnderlightColor=(0.08, 0.78, 0.90),
            LowerRimReflectColor=(1.0, 0.62, 0.24),
            Roughness=0.048,
            RippleStrength=0.14,
            RippleSpeed=1.65,
            NightUnderlightNits=2.8,
            LowerRimNits=1.5,
        ),
    )
    slot_to_mat["UpperPoolWater"] = mi_water

    # Animated translucent Substrate water plumes & overflow cascade veil
    mi_jet = _get_or_create_mic(ARCH_FOLDER, "MI_Arch_FountainJet", m_jet)
    _apply_params_and_save(
        mi_jet,
        m_jet,
        dict(
            DaySprayColor=(0.82, 0.89, 0.92),
            NightJetCyanColor=(0.04, 0.86, 1.00),
            NightJetCoreColor=(0.38, 0.96, 1.00),
            NightVeilWarmColor=(1.0, 0.66, 0.28),
            JetOpacityMin=0.24,
            JetOpacityMax=0.68,
            VeilOpacity=0.14,
            JetRoughness=0.14,
            FlowSpeed=5.2,
            NightJetNits=26.0,
            NightVeilNits=1.1,
        ),
    )
    slot_to_mat["FountainJet"] = mi_jet

    # 2 dedicated night-only physical fixture glow slots under WulinDetail/MI_WF_*
    fixture_specs = {
        "FountainRimGlow": dict(
            LightColor=(1.0, 0.66, 0.28),
            DayNits=0.0,
            NightNits=55.0,
            RainNits=42.0,
            EdgeSoftness=0.15,
        ),
        "FountainLampGlow": dict(
            LightColor=(0.28, 0.90, 1.0),
            DayNits=0.0,
            NightNits=75.0,
            RainNits=58.0,
            EdgeSoftness=0.18,
        ),
    }
    for slot_name, params in fixture_specs.items():
        mi = _get_or_create_mic(WF_FOLDER, f"MI_WF_{slot_name}", m_glow)
        _apply_params_and_save(mi, m_glow, params)
        slot_to_mat[slot_name] = mi

    return slot_to_mat


def bind_materials_to_mesh_and_actor(slot_to_mat: dict) -> dict:
    mesh = unreal.load_asset(MESH_PATH)
    _require(isinstance(mesh, unreal.StaticMesh), f"Missing mesh {MESH_PATH}")

    nanite_s = mesh.get_editor_property("nanite_settings")
    if not nanite_s.enabled:
        nanite_s.enabled = True
        mesh.set_editor_property("nanite_settings", nanite_s)

    bound_mesh = {}
    for idx, sm in enumerate(mesh.static_materials):
        sname = str(sm.material_slot_name)
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_WulinFountain: {sname}")
        mat = slot_to_mat[sname]
        mesh.set_material(idx, mat)
        bound_mesh[sname] = mat.get_path_name()
    _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {MESH_PATH}")

    # Refresh split render parts (_Opaque Nanite body + _Glass translucent FountainJet)
    asset = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    render = runpy.run_path(str(TOOLS_UNREAL / "landmark_render_parts.py"))["refresh"](
        asset, rebuild=False, overrides=slot_to_mat
    )

    # Ensure the translucent _glass actor never casts hard shadows onto sculptures or basin water
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    glass_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == f"props_{ASSET_ID}_glass"), None)
    if glass_actor is not None:
        comp = glass_actor.get_editor_property("instances")
        comp.set_editor_property("cast_shadow", False)

    return {
        "mesh_slots": len(bound_mesh),
        "render_parts": render,
        "mesh_verts": mesh.get_num_vertices(0),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "bindings": bound_mesh,
    }


def _arc_rim_and_normals(survey: dict):
    """Recompute the 5-petal outer rim path & inward normals in project local ENU metres."""
    path = []
    verts = survey["plan"]["source_ring_xy"]
    for lobe in survey["plan"]["lobes"]:
        cx, cy = lobe["center"]
        i, j = lobe["start_end_vertex_indices"]
        a, b = verts[i], verts[j]
        start = math.atan2(a[1] - cy, a[0] - cx)
        end = math.atan2(b[1] - cy, b[0] - cx)
        sweep = (end - start) % math.tau - math.tau
        for k in range(36):
            f = k / 36.0
            ang = start + sweep * f
            r = (1.0 - f) * math.dist(a, (cx, cy)) + f * math.dist(b, (cx, cy))
            path.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    normals = []
    n_pts = len(path)
    for i, pt in enumerate(path):
        prev = path[i - 1]
        nxt = path[(i + 1) % n_pts]
        ax, ay = pt[0] - prev[0], pt[1] - prev[1]
        al = max(1e-6, math.hypot(ax, ay))
        ax, ay = ax / al, ay / al
        bx, by = nxt[0] - pt[0], nxt[1] - pt[1]
        bl = max(1e-6, math.hypot(bx, by))
        bx, by = bx / bl, by / bl
        ux, uy = ay, -ax
        vx, vy = by, -bx
        mx, my = ux + vx, uy + vy
        ml = max(1e-6, math.hypot(mx, my))
        mx, my = mx / ml, my / ml
        denom = max(0.35, mx * vx + my * vy)
        normals.append((mx / denom, my / denom))
    return path, normals


def build_fountain_megalights() -> dict:
    """Spawn physical night-only MegaLights underwater sculpture uplights & warm basin rim washers."""
    removed = arch_lighting.clear_arch_lights(ASSET_ID)
    survey = json.loads(SURVEY_PATH.read_text(encoding="utf-8"))
    spawned = []

    # 1. Central Three Dancers & Silk Ribbon: 3 asymmetric underwater cool-white SpotLights
    #    (south key brightest for cover readability, east fill & west rim for crisp 3D skirt folds without blowing out bases!)
    central_rigs = [
        ("central_key_south", (0.2, -3.15, 1.36), (0.0, -0.2, 5.20), 8600.0, 5600.0, 50.0),
        ("central_fill_east", (2.80, 1.45, 1.36), (0.15, 0.20, 5.00), 5400.0, 5800.0, 52.0),
        ("central_rim_west",  (-2.80, 1.35, 1.36), (-0.15, 0.15, 5.05), 4600.0, 6200.0, 52.0),
    ]
    for name, pos, tgt, lm, kelv, cone in central_rigs:
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, name,
                pos_xyz=pos, target_xyz=tgt,
                ies="narrow_wash", intensity_lm=lm, color_k=kelv,
                attenuation_m=15.0, outer_cone_deg=cone, source_radius_cm=22.0,
                night_only=True, cast_shadows=True,
            )
        )

    # 2. Five Outer Musicians: 5 dedicated underwater spotlights aimed cleanly from the outward-side
    #    of each figure up onto face, instrument and drapery (calibrated to retain crisp shadow relief).
    for m in survey["musicians"]:
        mx, my = m["anchor_xy"]
        place = m["place"].lower()
        rad = max(1e-4, math.hypot(mx, my))
        ox, oy = mx / rad, my / rad
        pos = (mx + ox * 1.75, my + oy * 1.75, 1.35)
        tgt = (mx, my, 3.25)
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"musician_{place}",
                pos_xyz=pos, target_xyz=tgt,
                ies="narrow_wash", intensity_lm=4200.0, color_k=5800.0,
                attenuation_m=10.5, outer_cone_deg=52.0, source_radius_cm=18.0,
                night_only=True, cast_shadows=True,
            )
        )

    # 3. Fifteen silky 2700K warm-gold rim washers (3 evenly spaced per petal lobe, soft wide cone,
    #    no patchy hotspots!) creating a continuous golden ring halo around all five petals.
    path, normals = _arc_rim_and_normals(survey)
    for lobe_idx in range(5):
        for sub_idx, frac in enumerate((0.18, 0.50, 0.82), 1):
            idx = lobe_idx * 36 + int(round(36 * frac))
            px, py = path[idx]
            nx, ny = normals[idx]
            pos = (px + nx * 0.85, py + ny * 0.85, 0.14)
            tgt = (px + nx * 2.28, py + ny * 2.28, 0.72)
            spawned.append(
                arch_lighting.add_ies_wall_washer(
                    ASSET_ID, f"rim_lobe{lobe_idx + 1}_{sub_idx}",
                    pos_xyz=pos, target_xyz=tgt,
                    ies=None, intensity_lm=950.0, color_k=2700.0,
                    attenuation_m=7.5, outer_cone_deg=86.0, source_radius_cm=38.0,
                    night_only=True, cast_shadows=False,
                )
            )

    light_summary = arch_lighting.summarize_arch_lights(ASSET_ID)
    _require(not light_summary["missing_light_function"], f"Lights missing LightFunction: {light_summary}")
    return {
        "removed_old_arch_lights": removed,
        "spawned_arch_lights": len(spawned),
        "light_functions": light_summary["light_functions"],
    }


def cleanup_legacy_fountain_slot_materials() -> list[str]:
    """Delete unused legacy M_Lm* MaterialInstanceConstants under /Game/HZD/Assets/landmarks/lm_wulin_fountain/
    so audit_pbr_calibration.py sees zero stale legacy fountain instances."""
    folder = "/Game/HZD/Assets/landmarks/lm_wulin_fountain"
    deleted = []
    if not EAL.does_directory_exist(folder):
        return deleted
    for full_path in sorted(EAL.list_assets(folder, recursive=False, include_folder=False)):
        pkg = full_path.split(".")[0]
        obj = unreal.load_asset(pkg)
        if isinstance(obj, unreal.MaterialInstanceConstant):
            # Only remove if no longer referenced by SM_LM_WulinFountain*
            refs = EAL.find_package_referencers_for_asset(pkg, load_assets_to_confirm=True)
            if not refs:
                if EAL.delete_asset(pkg):
                    deleted.append(pkg)
    return deleted


def save_dirty_level_and_assets() -> dict:
    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    le.save_current_level()
    utils = unreal.EditorLoadingAndSavingUtils
    dirty_content = list(utils.get_dirty_content_packages())
    saved_content = len(dirty_content)
    if dirty_content:
        names = [p.get_name() for p in dirty_content]
        ok = utils.save_packages(dirty_content, True)
        _require(ok, f"Failed to save dirty content packages: {names}")
    remaining = [
        p.get_name()
        for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
    ]
    return {"saved_content": saved_content, "remaining_dirty": remaining}


def main():
    mpc = unreal.load_asset(MPC_PATH)
    _require(mpc is not None, f"Missing MPC_Weather: {MPC_PATH}")
    masters = ensure_arch_masters()
    m_water = build_fountain_water_master(mpc)
    m_jet = build_fountain_jet_master(mpc)
    slot_to_mat = build_fountain_materials(masters, m_water, m_jet)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_fountain_megalights()
    deleted_legacy = cleanup_legacy_fountain_slot_materials()
    save_res = save_dirty_level_and_assets()

    out = {
        "asset_id": ASSET_ID,
        "arch_folder": ARCH_FOLDER,
        "water_master": m_water.get_path_name(),
        "jet_master": m_jet.get_path_name(),
        "materials_bound": bind_res,
        "lighting": light_res,
        "deleted_legacy_mics": deleted_legacy,
        "save": save_res,
    }
    out["replay_receipt"] = lookdev_utils.write_replay_receipt(
        ASSET_ID,
        {
            "asset_id": ASSET_ID,
            "water_master": m_water.get_path_name(),
            "jet_master": m_jet.get_path_name(),
            "lighting": light_res,
        },
    )
    return out


if __name__ == "__main__":
    RESULT = main()
