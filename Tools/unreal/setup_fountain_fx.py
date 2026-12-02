"""Idempotent UE 5.9 Real-Time Animated Fountain Water, Surging Jets & Niagara GPU Spray for USC eQuad.

Makes `str_equad_fountain` at (-40.5, 23.0) visibly ALIVE in real-time PIE & Editor across all weather presets:
  1. `/Game/USC/Materials/VFX/M_EQuad_FountainWater`
     - Native Substrate translucent animated water shader bound to `SM_EquadFountain_Glass` (`FountainWater` slot,
       also linked via `MI_Arch_FountainWater` so `setup_street_props.py` preserves it automatically).
     - Horizontal basin & cantilevered tray sheets (`abs(N.z) > 0.5`): mirror-clear sparkling turquoise water
       (`Roughness=0.022`, `RippleStrength=0.13`, vibrant California turquoise-teal tint `(0.045, 0.25, 0.33)`),
       lively concentric outward-radiating ripples & aerated white foam rings around EVERY ONE of the 18 jet bases
       so upper flooded pans unmistakably read as brimming moving water.
     - Vertical cascading waterfall spill veils (`abs(N.z) <= 0.5`): airy delicate glittering silver-white vertical
       water threads (`u_m * 48`, `u_m * 96`, `u_m * 145` scrolling fast downward, translucent coverage `0.12–0.56`)
       letting the shadowed wet recessed stone pedestal show cleanly behind, brightening into a frothy splash foot.
  2. `/Game/USC/Materials/VFX/M_EQuad_FountainJetAnim`
     - Translucent Per-Pixel Lit (`BLEND_TRANSLUCENT`, `MSM_DEFAULT_LIT`, `TLM_SURFACE_PER_PIXEL_LIGHTING`, `two_sided=True`)
       animated sunlit aerated foam shader bound to `SM_EquadFountain_Glass` (`FountainFoamWater` slot).
     - 18 rising vertical plumes (`isJet >= 0.5`): bright crisp opaque-core white aerated foam (`FoamBaseColor=(0.96,0.98,1.0)`,
       `FoamCoreTint=(0.80,0.90,0.94)`, core opacity `0.78–0.94`) dissolving softly at the feathery outer silhouette &
       erupting top crest (`UV.y > 0.82`) with subtle sun-coupled daylight multiple-scattering lift (strictly `0.0` at dusk/night!).
     - 18 upper-tray base foam collars (`isCollar`) & lower cascade basin splash bands (`isJet < 0.5`): `UV.y` sine-feathered
       (`pow(saturate(sin(saturate(UV.y) * pi)), 2.2)`) lacy dissolved edges (`max opacity ~0.58` on basin bands, strictly `0.0`
       night emissive on basin bands — zero hard-edged white paint puddles day or night!).
  3. `/Game/USC/VFX/NS_EQuad_FountainSpray` & `/Game/USC/VFX/NS_EQuad_FountainMist`
     - 100% self-contained UE 5.9 Niagara Stateless GPU particle systems paired with soft sunlit water-droplet material
       `/Game/USC/Materials/VFX/M_EQuad_FountainDroplet` (`cast_shadows=False`, zero blocky squares, zero glowing night snowballs,
       ballistically tuned so fine sparkling white spray visibly dances around the tops & bases of all 18 jets and lower cascades).

Run inside live Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\setup_fountain_fx.py", run_name="__main__")["RESULT"]
"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
TOOLS_UNREAL = Path(__file__).resolve().parent
if str(TOOLS_UNREAL) not in sys.path:
    sys.path.insert(0, str(TOOLS_UNREAL))

import weather_shader_contract as WSC  # noqa: E402

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType

VFX_MAT_DIR = "/Game/USC/Materials/VFX"
VFX_SYS_DIR = "/Game/USC/VFX"
MPC_WEATHER_PATH = "/Game/USC/Materials/MPC_Weather"

FOUNTAIN_MANIFEST = REPO / "Art/Source/street/str_equad_fountain/asset.json"
FOUNTAIN_ARCH_DIR = "/Game/USC/Materials/Arch/str_equad_fountain"
FOUNTAIN_FX_TAG = "USC.FountainFX"

SRC_NIAGARA_TEMPLATE = "/Niagara/DefaultAssets/Templates/Systems/FountainLightweight"


def _require(cond, msg: str):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_create_mat(folder: str, name: str) -> unreal.Material:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Failed to load/create material {path}")
    MEL.delete_all_material_expressions(mat)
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
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Failed to load/create MIC {path}")
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.clear_all_material_instance_parameters(mi)
    MEL.update_material_instance(mi)
    _require(EAL.save_loaded_asset(mi, False), f"Failed to save {path}")
    return mi


def _node(mat: unreal.Material, cls, x: int, y: int, **props):
    n = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def _custom(mat: unreal.Material, x: int, y: int, desc: str, code: str, out_type, inputs_dict: dict):
    n = _node(mat, unreal.MaterialExpressionCustom, x, y, description=desc, code=code.strip(), output_type=out_type)
    pins = []
    for k in inputs_dict.keys():
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", k)
        pins.append(pin)
    n.set_editor_property("inputs", pins)
    for k, src in inputs_dict.items():
        if isinstance(src, tuple):
            expr, pin_out = src
        else:
            expr, pin_out = src, ""
        _require(MEL.connect_material_expressions(expr, pin_out, n, k), f"Connect failed {desc}.{k}")
    return n


def _connect_channels(mat: unreal.Material, src, mask: str, x: int, y: int):
    m = _node(
        mat,
        unreal.MaterialExpressionComponentMask,
        x,
        y,
        r=("r" in mask),
        g=("g" in mask),
        b=("b" in mask),
        a=("a" in mask),
    )
    _require(MEL.connect_material_expressions(src, "", m, ""), f"ComponentMask connect failed ({mask})")
    return m


def _set_usage_safe(mat: unreal.Material, usage_name: str):
    u = getattr(unreal.MaterialUsage, usage_name, None)
    if u is not None:
        MEL.set_base_material_usage(mat, u)


def _get_fountain_transform() -> unreal.Transform:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == "props_str_equad_fountain"), None)
    del ea
    if actor is not None and actor.get_instance_count() > 0:
        return actor.instances.get_instance_transform(0, world_space=True)
    # Fallback to attributes.json center (-40.5, 23.0) heading 118.13 deg
    return unreal.Transform(
        unreal.Vector(-4050.0, -2300.0, 0.0),
        unreal.Rotator(0.0, 0.0, 28.13),
        unreal.Vector(1.0, 1.0, 1.0),
    )


def _fountain_local_to_ue(xf: unreal.Transform, lx_m: float, ly_m: float, lz_m: float) -> unreal.Vector:
    """Convert fountain mesh local metres (+X=ESE, +Y=NNE, +Z=Up) -> UE world cm."""
    # Blender -> UE FBX import flips local Y: (lx, ly, lz) m -> (100*lx, -100*ly, 100*lz) cm
    return xf.transform_location(unreal.Vector(100.0 * lx_m, -100.0 * ly_m, 100.0 * lz_m))


def build_fountain_water_material(
    mpc: unreal.MaterialParameterCollection,
    west_ue: unreal.Vector,
    east_ue: unreal.Vector,
    axis_x_xy: tuple[float, float],
) -> tuple[unreal.Material, dict]:
    """Build `/Game/USC/Materials/VFX/M_EQuad_FountainWater` (native Substrate translucent rippling & cascading water)."""
    mat = _get_or_create_mat(VFX_MAT_DIR, "M_EQuad_FountainWater")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property(
        "translucency_lighting_mode",
        unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
    )
    _set_usage_safe(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")

    uv = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1400, -420, coordinate_index=0)
    wp = _node(mat, unreal.MaterialExpressionWorldPosition, -1400, -300)
    n_ws = _node(mat, unreal.MaterialExpressionVertexNormalWS, -1400, -180)
    v_ws = _node(mat, unreal.MaterialExpressionCameraVectorWS, -1400, -60)
    t_node = _node(mat, unreal.MaterialExpressionTime, -1400, 60)

    night_lights = _node(mat, unreal.MaterialExpressionCollectionParameter, -1400, 180, collection=mpc, parameter_name="NightLights")
    night_scale = _node(mat, unreal.MaterialExpressionCollectionParameter, -1400, 280, collection=mpc, parameter_name="NightEmissiveScale")
    sun_dir = _node(mat, unreal.MaterialExpressionSkyAtmosphereLightDirection, -1400, 380, light_index=0)

    water_tint = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        490,
        parameter_name="WaterTint",
        default_value=unreal.LinearColor(0.045, 0.250, 0.330, 1.0),  # Crisp clear California turquoise-teal
    )
    foam_tint = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        620,
        parameter_name="FoamTint",
        default_value=unreal.LinearColor(0.88, 0.95, 0.98, 1.0),  # Bright glittering silver-white aerated streams
    )
    west_jet_xy = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        740,
        parameter_name="WestJetXY_M",
        default_value=unreal.LinearColor(float(west_ue.x) * 0.01, float(west_ue.y) * 0.01, 0.0, 1.0),
    )
    east_jet_xy = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        860,
        parameter_name="EastJetXY_M",
        default_value=unreal.LinearColor(float(east_ue.x) * 0.01, float(east_ue.y) * 0.01, 0.0, 1.0),
    )
    axis_x = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        980,
        parameter_name="FountainAxisX",
        default_value=unreal.LinearColor(float(axis_x_xy[0]), float(axis_x_xy[1]), 0.0, 1.0),
    )
    ripple_amp = _node(mat, unreal.MaterialExpressionScalarParameter, -1400, 1100, parameter_name="RippleStrength", default_value=0.13)
    cascade_speed = _node(mat, unreal.MaterialExpressionScalarParameter, -1400, 1200, parameter_name="CascadeSpeed", default_value=3.8)

    # Custom 1: Evaluate horizontal vs vertical cascade mask, foam density, roughness, and Fresnel coverage
    eval_code = """
float3 Nw = normalize(N);
float3 Vw = normalize(V);
float ndv = saturate(abs(dot(Nw, Vw)));
float fres = pow(1.0 - ndv, 3.4);
// Faces with abs(N.z) < 0.55 take the airy glittering vertical falling-water-threads branch
float isHoriz = smoothstep(0.50, 0.66, abs(Nw.z));

float2 p = WP.xy * 0.01;
float px_m = max(length(ddx(p)), length(ddy(p)));
float detailAA = 1.0 - smoothstep(0.025, 0.14, px_m);

// Distance to West & East diagonally offset upper 3x3 jet trays (metres in UE XY)
float dW = length(p - WestXY.rg);
float dE = length(p - EastXY.rg);

// Exact per-nozzle concentric ring agitation across both upper 3x3 flooded jet trays (0.54 m nozzle grid)
float2 ax = AxisX.rg;
float2 ay = float2(ax.y, -ax.x);
float2 relTray = (dW < dE) ? (p - WestXY.rg) : (p - EastXY.rg);
float2 locTray = float2(dot(relTray, ax), dot(relTray, ay));
float2 nozCell = clamp(floor(locTray / 0.54 + 0.5), float2(-1.0, -1.0), float2(1.0, 1.0)) * 0.54;
float dNoz = length(locTray - nozCell);

float upperTray = smoothstep(0.76, 0.87, WP.z * 0.01);
float inTrayPan = (1.0 - smoothstep(1.12, 1.34, max(abs(locTray.x), abs(locTray.y)))) * upperTray;

// Crisp white aerated concentric splash rings right around all 18 jet bases so upper trays visibly brim & shimmer!
float nozRing = (0.5 + 0.5 * sin(dNoz * 34.0 - Time * 7.2)) * exp(-dNoz * 5.0);
float nozCollar = exp(-dNoz * 8.8) * (0.62 + 0.38 * sin(dNoz * 48.0 - Time * 9.2));
float trayAgitation = saturate((0.58 * nozCollar + 0.36 * nozRing) * inTrayPan);

// Broad outward-radiating ripple foam across trays & lower basin
float ringWave = 0.5 + 0.5 * sin(dW * 14.0 - Time * 4.6) * exp(-dW * 0.65)
               + 0.5 * sin(dE * 14.0 - Time * 4.9 + 1.1) * exp(-dE * 0.65);
float jetZone = saturate(exp(-dW * 0.85) + exp(-dE * 0.85));
float horizFoam = saturate((trayAgitation + 0.24 * jetZone * (0.45 + 0.55 * ringWave) * (0.35 + 0.65 * upperTray)) * (0.55 + 0.45 * detailAA));

// Vertical cascading waterfall spill veils: delicate shimmering silver-white falling threads (zero dark plastic drapes!)
float3 upRef = float3(0.0, 0.0, 1.0);
float3 Tw = normalize(cross(upRef, Nw) + float3(1e-5, 0.0, 0.0));
float u_m = dot(WP * 0.01, Tw);
float v_fall = saturate(UV.y);
float scroll1 = WP.z * 0.14 + Time * CascadeSpeed;
float scroll2 = WP.z * 0.24 + Time * (CascadeSpeed * 1.55);
float scroll3 = WP.z * 0.38 + Time * (CascadeSpeed * 2.20);

float t1 = pow(0.5 + 0.5 * sin(u_m * 48.0 + sin(u_m * 11.0 + scroll1 * 0.35) * 0.20), 2.4);
float p1 = 0.44 + 0.56 * (0.5 + 0.5 * sin(scroll1 * 3.8 + floor(u_m * 15.2) * 2.71));
float t2 = pow(0.5 + 0.5 * cos(u_m * 96.0 - sin(u_m * 19.0) * 0.16), 2.2);
float p2 = 0.40 + 0.60 * (0.5 + 0.5 * sin(scroll2 * 4.6 + floor(u_m * 30.5) * 4.13));
float t3 = pow(0.5 + 0.5 * sin(u_m * 145.0 + scroll3 * 1.4), 2.0) * detailAA;

// Crisp shimmering lip break at top stone overhang & bright aerated splash foot right at bottom impact line
float lipCrest = (1.0 - smoothstep(0.0, 0.12, v_fall)) * 0.24;
float splashFoot = smoothstep(0.76, 1.0, v_fall) * 0.42;
float threadMask = saturate(0.56 * t1 * p1 + 0.42 * t2 * p2 * (0.35 + 0.65 * detailAA) + 0.26 * t3 + lipCrest + splashFoot);

float vertFoam = saturate(0.28 + 0.72 * threadMask);

float foam = lerp(vertFoam, horizFoam, isHoriz);
float rough = lerp(lerp(0.025, 0.14, vertFoam), lerp(0.022, 0.14, horizFoam), isHoriz);
// Horizontal pools: mirror-clear sparkling sky reflections; Vertical veils: airy silver-white falling threads!
float horizCov = saturate(lerp(0.46, 0.86, fres) + horizFoam * 0.44);
float vertCov  = clamp(lerp(0.08, 0.44, saturate(threadMask * 0.86 + fres * 0.24)), 0.08, 0.46);
float coverage = lerp(vertCov, horizCov, isHoriz);

return float4(foam, rough, coverage, isHoriz);
"""
    eval_node = _custom(
        mat,
        -880,
        -220,
        "FountainWaterEval",
        eval_code,
        TYPES.CMOT_FLOAT4,
        {
            "WP": wp,
            "N": n_ws,
            "V": v_ws,
            "UV": uv,
            "Time": t_node,
            "WestXY": west_jet_xy,
            "EastXY": east_jet_xy,
            "AxisX": axis_x,
            "CascadeSpeed": cascade_speed,
        },
    )
    foam_val = _connect_channels(mat, eval_node, "r", -620, -280)
    rough_val = _connect_channels(mat, eval_node, "g", -620, -180)
    cov_val = _connect_channels(mat, eval_node, "b", -620, -80)

    # Custom 2: Animated tangent-space normal (per-nozzle concentric jet rings + multi-wave capillary + fine vertical water threads)
    norm_code = """
float3 Nw = normalize(N);
float isHoriz = smoothstep(0.50, 0.66, abs(Nw.z));
float2 p = WP.xy * 0.01;
float px_m = max(length(ddx(p)), length(ddy(p)));
float aa = 1.0 - smoothstep(0.022, 0.13, px_m);

// Concentric outward-radiating ripples from West & East jet clusters
float2 vW = p - WestXY.rg;
float dW = max(length(vW), 0.05);
float2 dirW = vW / dW;
float gW = cos(dW * 15.0 - Time * 4.6) * exp(-dW * 0.36);

float2 vE = p - EastXY.rg;
float dE = max(length(vE), 0.05);
float2 dirE = vE / dE;
float gE = cos(dE * 15.0 - Time * 4.9 + 1.3) * exp(-dE * 0.36);

// Per-nozzle concentric specular ripples across both upper 3x3 flooded jet trays
float2 ax = AxisX.rg;
float2 ay = float2(ax.y, -ax.x);
float2 relTray = (dW < dE) ? vW : vE;
float2 locTray = float2(dot(relTray, ax), dot(relTray, ay));
float2 nozCell = clamp(floor(locTray / 0.54 + 0.5), float2(-1.0, -1.0), float2(1.0, 1.0)) * 0.54;
float2 relNoz = locTray - nozCell;
float dNoz = max(length(relNoz), 0.03);
float2 dirNoz = (ax * relNoz.x + ay * relNoz.y) / dNoz;
float upperTray = smoothstep(0.76, 0.87, WP.z * 0.01);
float inTrayPan = (1.0 - smoothstep(1.12, 1.36, max(abs(locTray.x), abs(locTray.y)))) * upperTray;
float gNoz = cos(dNoz * 26.0 - Time * 7.2) * exp(-dNoz * 3.0) * inTrayPan;

// Multi-directional capillary interference ripples across trays & basin
float2 k1 = float2(5.4, 3.1);
float2 k2 = float2(-3.9, 6.3);
float2 k3 = float2(9.2, -7.1);
float2 k4 = float2(-12.5, -5.8);
float2 waveGrad = k1 * cos(dot(p, k1) - Time * 2.5) * 0.062
                + k2 * cos(dot(p, k2) - Time * 3.0 + 0.7) * 0.054
                + k3 * cos(dot(p, k3) + Time * 3.4 - 1.1) * 0.030
                + k4 * cos(dot(p, k4) - Time * 3.9 + 2.1) * 0.022;

float2 horizTilt = (dirNoz * gNoz * 1.15 + dirW * gW * 0.82 + dirE * gE * 0.82 + waveGrad) * RippleStrength * aa;

// Vertical waterfall delicate fine falling-thread surface normal ridges (u_m * 48 & 96)
float3 Tw = normalize(cross(float3(0.0, 0.0, 1.0), Nw) + float3(1e-5, 0.0, 0.0));
float u_m = dot(WP * 0.01, Tw);
float scrollZ = WP.z * 0.14 + Time * CascadeSpeed;
float vx = (cos(u_m * 48.0) * 0.055 + cos(u_m * 96.0) * 0.035) * aa;
float vy = cos(scrollZ * 4.2 + floor(u_m * 15.2) * 2.71) * 0.042 * aa;

float2 tilt = lerp(float2(vx, vy), horizTilt, isHoriz);
return normalize(float3(tilt.x, tilt.y, 1.0));
"""
    norm_node = _custom(
        mat,
        -880,
        120,
        "FountainWaterNormal",
        norm_code,
        TYPES.CMOT_FLOAT3,
        {
            "WP": wp,
            "N": n_ws,
            "Time": t_node,
            "WestXY": west_jet_xy,
            "EastXY": east_jet_xy,
            "AxisX": axis_x,
            "RippleStrength": ripple_amp,
            "CascadeSpeed": cascade_speed,
        },
    )

    # Custom 3: Diffuse Albedo (clear California turquoise pools -> bright glittering silver-white aerated waterfall threads!)
    albedo_node = _custom(
        mat,
        -620,
        60,
        "FountainWaterAlbedo",
        """
float f = saturate(Eval.r);
float isH = saturate(Eval.a);
float3 horizCol = lerp(WaterTint.rgb * 0.52, FoamTint.rgb * 0.98, saturate(f * 0.86));
float3 vertCol  = lerp(float3(0.62, 0.82, 0.90), FoamTint.rgb, smoothstep(0.12, 0.72, f));
return lerp(vertCol, horizCol, isH);
""",
        TYPES.CMOT_FLOAT3,
        {"Eval": eval_node, "WaterTint": water_tint, "FoamTint": foam_tint},
    )

    # Custom 4: Delicate daytime sky-glint scatter on vertical aerated threads + subtle night underwater-uplight catchlight
    emissive_node = _custom(
        mat,
        -620,
        240,
        "FountainWaterNightCatchlight",
        """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float ns = max(NightScale, 0.25);
float f = saturate(Eval.r);
float isH = saturate(Eval.a);

// Delicate daytime sky-scattered silver shimmer strictly on vertical aerated falling threads (0.0 at dusk/night!)
float dayMask = (1.0 - smoothstep(0.04, 0.20, saturate(NightLights))) * smoothstep(0.02, 0.22, SunDir.z);
float3 sunSilver = lerp(float3(1.0, 0.92, 0.82), float3(0.90, 0.96, 1.0), smoothstep(0.08, 0.35, SunDir.z));
float3 vertDayGlint = sunSilver * 900.0 * pow(saturate(SunDir.z), 0.85) * dayMask * (1.0 - isH) * smoothstep(0.28, 0.88, f);

// Soft warm-turquoise underwater uplight scattering through cascading aerated sheets at dusk/night
float3 nightGlow = lerp(float3(0.26, 0.30, 0.32), float3(0.14, 0.20, 0.22), isH) * f * nl * ns * 0.58;
return vertDayGlint + nightGlow;
""",
        TYPES.CMOT_FLOAT3,
        {"Eval": eval_node, "SunDir": sun_dir, "NightLights": night_lights, "NightScale": night_scale},
    )

    slab = _node(mat, unreal.MaterialExpressionSubstrateSlabBSDF, -360, -80)
    f0_water = _node(mat, unreal.MaterialExpressionConstant3Vector, -620, 400, constant=unreal.LinearColor(0.032, 0.032, 0.032, 1.0))
    _require(MEL.connect_material_expressions(albedo_node, "", slab, "Diffuse Albedo"), "Connect Diffuse Albedo")
    _require(MEL.connect_material_expressions(f0_water, "", slab, "F0"), "Connect F0")
    _require(MEL.connect_material_expressions(rough_val, "", slab, "Roughness"), "Connect Roughness")
    _require(MEL.connect_material_expressions(norm_node, "", slab, "Normal"), "Connect Normal")
    _require(MEL.connect_material_expressions(emissive_node, "", slab, "Emissive Color"), "Connect Emissive Color")

    weight_node = _node(mat, unreal.MaterialExpressionSubstrateWeight, -120, -80)
    _require(MEL.connect_material_expressions(slab, "", weight_node, "A"), "Connect SubstrateWeight A")
    _require(MEL.connect_material_expressions(cov_val, "", weight_node, "Weight"), "Connect SubstrateWeight Weight")
    _require(MEL.connect_material_property(weight_node, "", MP.MP_FRONT_MATERIAL), "Connect MP_FRONT_MATERIAL")

    MEL.layout_material_expressions(mat)
    stats = WSC.assert_material_compiled(mat, "M_EQuad_FountainWater")
    _require(EAL.save_loaded_asset(mat, False), "Failed to save M_EQuad_FountainWater")
    return mat, stats


def build_fountain_jet_material(mpc: unreal.MaterialParameterCollection) -> tuple[unreal.Material, dict]:
    """Build `/Game/USC/Materials/VFX/M_EQuad_FountainJetAnim` (Bright opaque-core sunlit white plumes & UV-feathered lacy splash bands)."""
    mat = _get_or_create_mat(VFX_MAT_DIR, "M_EQuad_FountainJetAnim")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property(
        "translucency_lighting_mode",
        unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
    )
    _set_usage_safe(mat, "MATUSAGE_INSTANCED_STATIC_MESHES")
    try:
        mat.set_editor_property("max_world_position_offset_displacement", 6.0)
    except Exception:
        pass

    uv = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1400, -460, coordinate_index=0)
    wp = _node(mat, unreal.MaterialExpressionWorldPosition, -1400, -340)
    n_ws = _node(mat, unreal.MaterialExpressionVertexNormalWS, -1400, -220)
    v_ws = _node(mat, unreal.MaterialExpressionCameraVectorWS, -1400, -100)
    t_node = _node(mat, unreal.MaterialExpressionTime, -1400, 20)
    night_lights = _node(mat, unreal.MaterialExpressionCollectionParameter, -1400, 140, collection=mpc, parameter_name="NightLights")
    night_scale = _node(mat, unreal.MaterialExpressionCollectionParameter, -1400, 240, collection=mpc, parameter_name="NightEmissiveScale")
    sun_dir = _node(mat, unreal.MaterialExpressionSkyAtmosphereLightDirection, -1400, 340, light_index=0)

    foam_base = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        460,
        parameter_name="FoamBaseColor",
        default_value=unreal.LinearColor(0.96, 0.98, 1.0, 1.0),
    )
    foam_core = _node(
        mat,
        unreal.MaterialExpressionVectorParameter,
        -1400,
        600,
        parameter_name="FoamCoreTint",
        default_value=unreal.LinearColor(0.80, 0.90, 0.94, 1.0),
    )
    surge_amp = _node(mat, unreal.MaterialExpressionScalarParameter, -1400, 740, parameter_name="JetSurgeCm", default_value=2.8)
    radial_amp = _node(mat, unreal.MaterialExpressionScalarParameter, -1400, 840, parameter_name="JetRadialCm", default_value=0.95)

    # 1. Dense sunlit opaque-core aerated foam plumes, bubbling base collars & UV-feathered lacy basin splash bands
    froth_code = """
float3 p = WP * 0.01;
float3 Nw = normalize(N);
float3 Vw = normalize(V);
float ndv = saturate(abs(dot(Nw, Vw)));
float uvV = saturate(UV.y);

// Classify geometry cleanly:
//   isJet == 0    : lower tier / basin horizontal splash foam bands (Z <= 0.58 m; UV.y = 0 edge -> 0.5 crest -> 1 edge)
//   isCollar == 1 : 18 flat scalloped bubbling base collars on upper trays (Z = 0.886..0.900 m, abs(N.z) > 0.70)
//   isPlume == 1  : 18 rising vertical frothy plumes & splash fins (Z >= 0.884 m; UV.y = 0 base -> 1 crest tip)
float isJet = smoothstep(0.82, 0.875, p.z);
float isCollar = isJet * (1.0 - smoothstep(0.904, 0.922, p.z)) * smoothstep(0.55, 0.82, abs(Nw.z));

// A. Upward-scrolling multi-frequency frothy aeration on all 18 vertical plumes
float upZ  = p.z * 18.0 - Time * 5.6;
float upZ2 = p.z * 36.0 - Time * 9.2;
float az = atan2(Nw.y, Nw.x + 1e-5);

float jetStreak1 = 0.5 + 0.5 * sin(upZ + sin(az * 5.0 + p.x * 13.0) * 1.30 + p.y * 9.5);
float jetStreak2 = 0.5 + 0.5 * cos(upZ2 - az * 8.0 + sin(p.x * 21.0 - p.y * 19.0));
float jetBubbles = 0.5 + 0.5 * sin(p.z * 56.0 - Time * 11.8 + (p.x + p.y) * 28.0);
float jetFrothRaw = 0.28 + 0.38 * jetStreak1 + 0.24 * jetStreak2 + 0.20 * jetBubbles * jetStreak1;
float jetFroth = smoothstep(0.14, 0.88, saturate(jetFrothRaw));

// Dense opaque-core frothy column (0.78..0.94 at core) dissolving cleanly at feathery silhouette & top crest UV.y > 0.82!
float jetBaseIn = smoothstep(0.00, 0.035, uvV);
float crownBreak = saturate(1.0 - smoothstep(0.76, 0.99, uvV + (0.50 - jetFroth) * 0.16));
float coreFactor = pow(ndv, 0.45);
float plumeEdge = smoothstep(0.04, 0.34, ndv + (jetFroth - 0.50) * 0.18);
float plumeOpacity = saturate(lerp(0.78, 0.94, coreFactor * (0.55 + 0.45 * jetFroth)) * jetBaseIn * crownBreak * plumeEdge);

// B. Crisp scalloped bubbling white base collar rings hugging upper tray water (UV.y = 0 outer -> 0.5 crest -> 1 inner)
float collarFeather = pow(saturate(sin(uvV * 3.14159265)), 1.75);
float collarWave = 0.5 + 0.5 * sin(p.x * 24.0 + Time * 5.2) * cos(p.y * 24.0 - Time * 4.8);
float collarBubbles = 0.5 + 0.5 * sin((p.x + p.y) * 44.0 - Time * 7.5);
float collarFroth = smoothstep(0.12, 0.88, saturate(0.24 + 0.46 * collarWave + 0.30 * collarBubbles));
float collarOpacity = saturate(0.76 * collarFeather * (0.45 + 0.55 * collarFroth));

// C. Lower basin & cascade splash bands: UV.y sine-feathered delicate lacy foam (0.0 at edges, max ~0.58 at crest!)
float bandFeather = pow(saturate(sin(uvV * 3.14159265)), 2.2);
float basinWave1 = 0.5 + 0.5 * sin(p.x * 22.0 + Time * 3.6) * cos(p.y * 23.0 - Time * 3.2);
float basinWave2 = 0.5 + 0.5 * sin((p.x - p.y) * 38.0 + Time * 5.2);
float basinWave3 = 0.5 + 0.5 * cos((p.x + p.y) * 56.0 - Time * 6.4);
float basinFroth = smoothstep(0.14, 0.88, saturate(0.20 + 0.42 * basinWave1 + 0.24 * basinWave2 + 0.22 * basinWave3));
float basinOpacity = saturate(0.58 * bandFeather * basinFroth);

float froth = lerp(basinFroth, lerp(jetFroth, collarFroth, isCollar), isJet);
float opacity = lerp(basinOpacity, lerp(plumeOpacity, collarOpacity, isCollar), isJet);
float rough = clamp(lerp(0.26, 0.14, froth), 0.12, 0.34);

return float4(froth, rough, opacity, isJet);
"""
    froth_node = _custom(
        mat,
        -880,
        -240,
        "FountainJetFroth",
        froth_code,
        TYPES.CMOT_FLOAT4,
        {"WP": wp, "N": n_ws, "V": v_ws, "UV": uv, "Time": t_node},
    )

    albedo_node = _custom(
        mat,
        -560,
        -320,
        "FountainJetAlbedo",
        """
float f = saturate(Froth.r);
float isJet = smoothstep(0.15, 0.75, saturate(Froth.a));
float3 jetCol = lerp(FoamCore.rgb, FoamBase.rgb, smoothstep(0.14, 0.82, f));
float3 basinFroth = lerp(float3(0.58, 0.80, 0.88), float3(0.95, 0.98, 1.0), smoothstep(0.18, 0.84, f));
return lerp(basinFroth, jetCol, isJet);
""",
        TYPES.CMOT_FLOAT3,
        {"Froth": froth_node, "FoamBase": foam_base, "FoamCore": foam_core},
    )
    rough_val = _connect_channels(mat, froth_node, "g", -560, -180)
    opacity_val = _connect_channels(mat, froth_node, "b", -560, -110)

    # 2. Crisp fine aerated micro-bubble normal (gentle amplitude prevents harsh dark self-shadowing on foam!)
    norm_node = _custom(
        mat,
        -560,
        -20,
        "FountainJetNormal",
        """
float3 p = WP * 0.01;
float upZ = p.z * 22.0 - Time * 6.0;
float nx = cos(upZ + p.x * 22.0 - p.y * 16.0) * 0.11 + sin(upZ * 1.8 + p.y * 32.0) * 0.07;
float ny = sin(upZ * 1.4 - p.x * 25.0 + p.y * 19.0) * 0.11 + cos(upZ * 2.0 - p.x * 29.0) * 0.07;
return normalize(float3(nx, ny, 1.0));
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "Time": t_node},
    )

    # 3. Daylight sunlit internal multiple-scattering lift (+0.12 exposure-relative when NightLights < 0.2, 0 at night)
    #    + gentle warm underwater uplight catchlight at dusk/night STRICTLY on rising jets (0.0 on basin splash bands!)
    emissive_node = _custom(
        mat,
        -560,
        140,
        "FountainJetNightGleam",
        """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float ns = max(NightScale, 0.25);
float f = saturate(Froth.r);
float isJet = smoothstep(0.15, 0.85, saturate(Froth.a));

// Sun-coupled internal multiple-scattering in bright white sunlit foam (~0.12 exposure-relative lift at midday,
// warming naturally in golden hour, strictly 0.0 at dusk/night!)
float dayMask = (1.0 - smoothstep(0.04, 0.20, saturate(NightLights))) * smoothstep(0.02, 0.22, SunDir.z);
float backlit = pow(saturate(dot(-normalize(V), normalize(SunDir))), 2.2);
float3 sunTint = lerp(float3(1.0, 0.88, 0.74), float3(0.95, 0.98, 1.0), smoothstep(0.08, 0.35, SunDir.z));
float dayScatterNits = 1650.0 * pow(saturate(SunDir.z), 0.85) * (0.72 + 0.28 * f) * (1.0 + 0.35 * backlit);
float3 dayLift = sunTint * dayScatterNits * lerp(0.18, 1.0, isJet) * dayMask;

// Gentle warm underwater uplight catchlight at dusk/night strictly ONLY on rising jets (basin bands strictly 0.0!)
float3 nightGleam = float3(0.18, 0.16, 0.13) * (0.45 + 0.55 * f) * lerp(0.0, 1.0, isJet) * nl * ns;
return dayLift + nightGleam;
""",
        TYPES.CMOT_FLOAT3,
        {"Froth": froth_node, "V": v_ws, "SunDir": sun_dir, "NightLights": night_lights, "NightScale": night_scale},
    )

    # 4. Subtle vertical bubbly WPO flutter (+/-2.8 cm) strictly ONLY for WP.z > 91 cm (base collars & basin bands stay anchored!)
    wpo_code = """
float jetT = saturate((WP.z - 91.0) / 55.0);
if (jetT <= 0.0001) return float3(0.0, 0.0, 0.0);
float jetEnv = jetT * jetT * (3.0 - 2.0 * jetT);

// Per-jet deterministic phase from 46 cm world cell (3x3 tray grids @ 54 cm spacing -> each jet bubbles independently!)
float2 cell = floor(WP.xy / 46.0);
float h1 = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453) * 6.283185;
float h2 = frac(sin(dot(cell, float2(269.5, 183.3))) * 43758.5453) * 6.283185;

// Lively vertical bubbly flutter (+/-2.8 cm)
float dz = (sin(Time * 6.5 + h1) * 0.68 + sin(Time * 10.8 + h2 - WP.z * 0.08) * 0.32) * SurgeCm * jetEnv;

// Gentle radial spray shimmer along outward XY normal
float2 nXY = N.xy;
float nLen = length(nXY);
float2 outDir = (nLen > 0.05) ? (nXY / nLen) : float2(cos(h1), sin(h1));
float dr = (sin(Time * 7.8 - WP.z * 0.16 + h1) * 0.65 + cos(Time * 11.6 - WP.z * 0.24 + h2) * 0.35) * RadialCm * jetEnv;

return float3(outDir.x * dr, outDir.y * dr, dz);
"""
    wpo_node = _custom(
        mat,
        -560,
        320,
        "FountainJetSurgeWPO",
        wpo_code,
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "N": n_ws, "Time": t_node, "SurgeCm": surge_amp, "RadialCm": radial_amp},
    )

    # Native UE 5.9 Substrate translucent output (identical pipeline to M_EQuad_FountainWater -> ZERO legacy/Substrate conflict!)
    f0_const = _node(mat, unreal.MaterialExpressionConstant3Vector, -560, 260, constant=unreal.LinearColor(0.024, 0.024, 0.024, 1.0))
    slab = _node(mat, unreal.MaterialExpressionSubstrateSlabBSDF, -280, -100)
    _require(MEL.connect_material_expressions(albedo_node, "", slab, "Diffuse Albedo"), "Connect Jet Diffuse Albedo")
    _require(MEL.connect_material_expressions(f0_const, "", slab, "F0"), "Connect Jet F0")
    _require(MEL.connect_material_expressions(rough_val, "", slab, "Roughness"), "Connect Jet Roughness")
    _require(MEL.connect_material_expressions(norm_node, "", slab, "Normal"), "Connect Jet Normal")
    _require(MEL.connect_material_expressions(emissive_node, "", slab, "Emissive Color"), "Connect Jet Emissive")

    weight_node = _node(mat, unreal.MaterialExpressionSubstrateWeight, -80, -80)
    _require(MEL.connect_material_expressions(slab, "", weight_node, "A"), "Connect Jet SubstrateWeight A")
    _require(MEL.connect_material_expressions(opacity_val, "", weight_node, "Weight"), "Connect Jet SubstrateWeight Weight")
    _require(MEL.connect_material_property(weight_node, "", MP.MP_FRONT_MATERIAL), "Connect Jet MP_FRONT_MATERIAL")

    MEL.layout_material_expressions(mat)
    stats = WSC.assert_material_compiled(mat, "M_EQuad_FountainJetAnim")
    _require(EAL.save_loaded_asset(mat, False), "Failed to save M_EQuad_FountainJetAnim")
    return mat, stats


def build_fountain_droplet_material(mpc: unreal.MaterialParameterCollection) -> tuple[unreal.Material, dict]:
    """Build `/Game/USC/Materials/VFX/M_EQuad_FountainDroplet` (soft lit aerated water-droplet Niagara sprite shader)."""
    mat = _get_or_create_mat(VFX_MAT_DIR, "M_EQuad_FountainDroplet")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    tlm = getattr(
        unreal.TranslucencyLightingMode,
        "TLM_VOLUMETRIC_NON_DIRECTIONAL",
        unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_DIRECTIONAL,
    )
    mat.set_editor_property("translucency_lighting_mode", tlm)
    _set_usage_safe(mat, "MATUSAGE_NIAGARA_SPRITES")

    uv = _node(mat, unreal.MaterialExpressionTextureCoordinate, -1100, -140, coordinate_index=0)
    pcol = _node(mat, unreal.MaterialExpressionParticleColor, -1100, 40)
    night_lights = _node(mat, unreal.MaterialExpressionCollectionParameter, -1100, 200, collection=mpc, parameter_name="NightLights")
    sun_dir = _node(mat, unreal.MaterialExpressionSkyAtmosphereLightDirection, -1100, 320, light_index=0)
    rough = _node(mat, unreal.MaterialExpressionConstant, -500, -40, r=0.22)

    # Crisp soft vertically elongated Gaussian water-droplet streak (zero blocky quad borders or polka dots!)
    shape_code = """
float2 d0 = UV - float2(0.50, 0.50);
float2 stretched = float2(d0.x * 1.65, d0.y * 1.12);
float gauss = exp(-dot(stretched, stretched) * 10.5);
float edgeGuard = smoothstep(0.49, 0.30, max(abs(d0.x), abs(d0.y)));
float mask = saturate(gauss * edgeGuard);
return mask * saturate(AlphaIn);
"""
    alpha_node = _custom(
        mat,
        -680,
        140,
        "SoftWaterDropletMask",
        shape_code,
        TYPES.CMOT_FLOAT1,
        {"UV": uv, "AlphaIn": (pcol, "A")},
    )
    # Day/Night calibrated droplet albedo: bright crisp sunlit white in daylight, controlled 0.18 albedo at night
    # so nearby underwater PointLights warmly illuminate droplets without blowing out to glowing snowballs!
    color_node = _custom(
        mat,
        -680,
        -140,
        "WaterDropletColor",
        """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float3 tint = lerp(float3(0.94, 0.98, 1.0), float3(0.18, 0.21, 0.24), nl);
return ColIn.rgb * tint;
""",
        TYPES.CMOT_FLOAT3,
        {"ColIn": pcol, "NightLights": night_lights},
    )
    # Subtle sun-coupled daylight sparkle scatter so fine spray visibly glints in California sun, strictly 0.0 at dusk/night!
    emis_node = _custom(
        mat,
        -680,
        300,
        "WaterDropletScatter",
        """
float dayMask = (1.0 - smoothstep(0.04, 0.20, saturate(NightLights))) * smoothstep(0.03, 0.25, SunDir.z);
float3 sunTint = lerp(float3(1.0, 0.90, 0.78), float3(0.94, 0.98, 1.0), smoothstep(0.10, 0.38, SunDir.z));
float liftNits = 1200.0 * pow(saturate(SunDir.z), 0.85) * dayMask;
return ColIn.rgb * sunTint * liftNits;
""",
        TYPES.CMOT_FLOAT3,
        {"ColIn": pcol, "SunDir": sun_dir, "NightLights": night_lights},
    )

    _require(MEL.connect_material_property(color_node, "", MP.MP_BASE_COLOR), "Connect Droplet BaseColor")
    _require(MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS), "Connect Droplet Roughness")
    _require(MEL.connect_material_property(alpha_node, "", MP.MP_OPACITY), "Connect Droplet Opacity")
    _require(MEL.connect_material_property(emis_node, "", MP.MP_EMISSIVE_COLOR), "Connect Droplet Emissive")

    MEL.layout_material_expressions(mat)
    stats = WSC.assert_material_compiled(mat, "M_EQuad_FountainDroplet")
    _require(EAL.save_loaded_asset(mat, False), "Failed to save M_EQuad_FountainDroplet")
    return mat, stats


def _build_stateless_niagara_system(
    sys_name: str,
    droplet_mat: unreal.Material,
    *,
    spawn_rate: float,
    life_min: float,
    life_max: float,
    size_min: float,
    size_max: float,
    color_rgba: tuple[float, float, float, float],
    box_cm: tuple[float, float, float],
    vel_min: float,
    vel_max: float,
    cone_angle_deg: float,
    gravity_z: float,
    drag_val: float,
    bounds_half: tuple[float, float, float],
) -> str:
    """Duplicate UE 5.9 Engine `FountainLightweight` into `/Game/USC/VFX/<sys_name>` and configure cleanly."""
    _ensure_dir(VFX_SYS_DIR)
    dst_path = f"{VFX_SYS_DIR}/{sys_name}"
    if EAL.does_asset_exist(dst_path):
        EAL.delete_asset(dst_path)
    _require(EAL.duplicate_asset(SRC_NIAGARA_TEMPLATE, dst_path), f"Failed to duplicate {SRC_NIAGARA_TEMPLATE} -> {dst_path}")

    ns = unreal.load_asset(dst_path)
    _require(isinstance(ns, unreal.NiagaraSystem), f"Failed to load duplicated NiagaraSystem {dst_path}")
    ns.modify()

    # Warm up immediately so PIE frame 1 and static Editor/SceneCapture shots show full steady-state spray arcs!
    try:
        ns.set_editor_property("warmup_time", 1.5)
        ns.set_editor_property("warmup_tick_count", 45)
    except Exception:
        pass
    try:
        bx, by, bz = bounds_half
        ns.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-bx, -by, -120.0), unreal.Vector(bx, by, bz)))
    except Exception:
        pass

    eh = ns.get_editor_property("emitter_handles")[0]
    se = eh.get_editor_property("stateless_emitter")
    se.modify()
    bx, by, bz = bounds_half
    se.set_editor_property("fixed_bounds", unreal.Box(unreal.Vector(-bx, -by, -120.0), unreal.Vector(bx, by, bz)))

    # 1. Spawn Rate
    spawn_infos = list(se.get_editor_property("spawn_infos"))
    si = spawn_infos[0]
    si.import_text(
        f"(Type=Rate,SpawnTime=0.0,Rate=(Min={spawn_rate:.3f},Max={spawn_rate:.3f},Mode=UniformConstant,"
        f"ChannelConstantsAndRanges=({spawn_rate:.3f})),bEnabled=True)"
    )
    se.set_editor_property("spawn_infos", spawn_infos)

    # 2. Modules
    r_c, g_c, b_c, a_c = color_rgba
    sx, sy, sz = box_cm
    for mod in se.get_editor_property("modules"):
        cn = mod.get_class().get_name()
        mod.modify()
        if cn == "NiagaraStatelessModule_InitializeParticle":
            mod.set_editor_property("module_enabled", True)
            lt = mod.get_editor_property("lifetime_distribution")
            lt.import_text(
                f"(Min={life_min:.3f},Max={life_max:.3f},Mode=UniformRange,"
                f"ChannelConstantsAndRanges=({life_min:.3f},{life_max:.3f}))"
            )
            mod.set_editor_property("lifetime_distribution", lt)

            szd = mod.get_editor_property("sprite_size_distribution")
            szd.import_text(
                f"(Min=(X={size_min:.3f},Y={size_min:.3f}),Max=(X={size_max:.3f},Y={size_max:.3f}),"
                f"Mode=UniformRange,ChannelConstantsAndRanges=({size_min:.3f},{size_max:.3f}))"
            )
            mod.set_editor_property("sprite_size_distribution", szd)

            cd = mod.get_editor_property("color_distribution")
            cd.import_text(
                f"(Values=((R={r_c:.3f},G={g_c:.3f},B={b_c:.3f},A={a_c:.3f}),"
                f"(R={r_c:.3f},G={g_c:.3f},B={b_c:.3f},A={a_c:.3f})),"
                f"ValuesTimeRange=(X=0.0,Y=1.0),Mode=NonUniformConstant)"
            )
            mod.set_editor_property("color_distribution", cd)

        elif cn == "NiagaraStatelessModule_ShapeLocation":
            mod.set_editor_property("module_enabled", True)
            mod.set_editor_property("shape_primitive", unreal.NSM_ShapePrimitive.BOX)
            bsd = mod.get_editor_property("box_size")
            bsd.import_text(
                f"(Min=(X={sx:.2f},Y={sy:.2f},Z={sz:.2f}),Max=(X={sx:.2f},Y={sy:.2f},Z={sz:.2f}),"
                f"Mode=NonUniformConstant,ChannelConstantsAndRanges=({sx:.2f},{sy:.2f},{sz:.2f}))"
            )
            mod.set_editor_property("box_size", bsd)

        elif cn == "NiagaraStatelessModule_AddVelocity":
            mod.set_editor_property("module_enabled", True)
            mod.set_editor_property("velocity_type", unreal.NSM_VelocityType.IN_CONE)
            mod.set_editor_property("cone_angle", float(cone_angle_deg))
            cvd = mod.get_editor_property("cone_velocity_distribution")
            cvd.import_text(
                f"(Min={vel_min:.2f},Max={vel_max:.2f},Mode=UniformRange,"
                f"ChannelConstantsAndRanges=({vel_min:.2f},{vel_max:.2f}))"
            )
            mod.set_editor_property("cone_velocity_distribution", cvd)

        elif cn == "NiagaraStatelessModule_GravityForce":
            mod.set_editor_property("module_enabled", True)
            gd = mod.get_editor_property("gravity_distribution")
            gd.import_text(
                f"(Min=(X=0.0,Y=0.0,Z={gravity_z:.2f}),Max=(X=0.0,Y=0.0,Z={gravity_z:.2f}),"
                f"Mode=NonUniformConstant,ChannelConstantsAndRanges=(0.0,0.0,{gravity_z:.2f}))"
            )
            mod.set_editor_property("gravity_distribution", gd)

        elif cn == "NiagaraStatelessModule_Drag":
            mod.set_editor_property("module_enabled", True)
            dd = mod.get_editor_property("drag_distribution")
            dd.import_text(
                f"(Min={drag_val:.3f},Max={drag_val:.3f},Mode=UniformConstant,"
                f"ChannelConstantsAndRanges=({drag_val:.3f}))"
            )
            mod.set_editor_property("drag_distribution", dd)

        elif cn == "NiagaraStatelessModule_ScaleColor":
            mod.set_editor_property("module_enabled", True)
            sc = mod.get_editor_property("scale_distribution")
            # Smooth fade-in -> sustained aerated sparkle -> graceful splash fade-out
            sc.import_text(
                "(Values=((R=1.0,G=1.0,B=1.0,A=0.0),(R=1.0,G=1.0,B=1.0,A=0.85),"
                "(R=1.0,G=1.0,B=1.0,A=1.0),(R=1.0,G=1.0,B=1.0,A=0.92),"
                "(R=1.0,G=1.0,B=1.0,A=0.72),(R=1.0,G=1.0,B=1.0,A=0.45),"
                "(R=1.0,G=1.0,B=1.0,A=0.18),(R=1.0,G=1.0,B=1.0,A=0.0)),"
                "ValuesTimeRange=(X=0.0,Y=1.0),Mode=NonUniformCurve,"
                "ChannelCurves=((Keys=((Value=1.0))),(Keys=((Value=1.0))),(Keys=((Value=1.0))),"
                "(Keys=((Time=0.0,Value=0.0),(Time=0.12,Value=1.0),(Time=0.68,Value=0.75),(Time=1.0,Value=0.0)))))"
            )
            mod.set_editor_property("scale_distribution", sc)

    # 3. Sprite Renderer: custom soft water-droplet material, zero shadows, visible across full eQuad (140 m)!
    for r in se.get_editor_property("renderer_properties"):
        r.modify()
        r.set_editor_property("material", droplet_mat)
        r.set_editor_property("cast_shadows", False)
        try:
            r.set_editor_property("max_camera_distance", 14000.0)
            r.set_editor_property("min_camera_distance", 0.0)
        except Exception:
            pass
        try:
            r.set_editor_property("b_enable_camera_distance_culling", False)
        except Exception:
            pass

    _require(EAL.save_loaded_asset(ns, False), f"Failed to save {dst_path}")
    return dst_path


def bind_fountain_materials(water_mat: unreal.Material, jet_mat: unreal.Material) -> dict:
    """Bind animated water & jet shaders to str_equad_fountain (source mesh + _Glass + _Opaque + level actors)."""
    # Also wire MI_Arch_FountainWater & MI_Arch_FountainFoamWater as thin MIC wrappers over our VFX masters
    # so setup_street_props.py & import_asset.py preserve them automatically!
    mi_water = _get_or_create_mic(FOUNTAIN_ARCH_DIR, "MI_Arch_FountainWater", water_mat)
    mi_foam = _get_or_create_mic(FOUNTAIN_ARCH_DIR, "MI_Arch_FountainFoamWater", jet_mat)

    asset = json.loads(FOUNTAIN_MANIFEST.read_text(encoding="utf-8"))
    mesh_path = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    mesh = unreal.load_asset(mesh_path)
    _require(isinstance(mesh, unreal.StaticMesh), f"Missing fountain mesh {mesh_path}")

    for idx, sm in enumerate(mesh.static_materials):
        sname = str(sm.material_slot_name)
        if sname == "FountainWater":
            mesh.set_material(idx, mi_water)
        elif sname == "FountainFoamWater":
            mesh.set_material(idx, mi_foam)
    _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {mesh_path}")

    # Refresh split render parts (SM_EquadFountain_Opaque + SM_EquadFountain_Glass) & verify
    # rebuild=True cleanly moves translucent FountainFoamWater into SM_EquadFountain_Glass alongside FountainWater!
    render_parts_mod = runpy.run_path(str(TOOLS_UNREAL / "landmark_render_parts.py"))
    overrides = {"FountainWater": mi_water, "FountainFoamWater": mi_foam}
    refresh_res = render_parts_mod["refresh"](asset, rebuild=True, overrides=overrides)
    verify_res = render_parts_mod["verify_placed"](asset)

    # Ensure WPO is NEVER disabled at short distance on either the opaque or translucent fountain actor!
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for target_label in ("props_str_equad_fountain", "props_str_equad_fountain_glass"):
        f_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == target_label), None)
        if f_actor is not None:
            comp = f_actor.get_editor_property("instances")
            comp.set_editor_property("world_position_offset_disable_distance", 0)
    del ea

    return {
        "water_mi": mi_water.get_path_name(),
        "foam_mi": mi_foam.get_path_name(),
        "refresh": refresh_res,
        "verified_blend_modes": verify_res["blend_modes"],
        "verified_triangles": verify_res["triangles"],
    }


def spawn_fountain_niagara_actors(
    xf: unreal.Transform,
    spray_sys_path: str,
    mist_sys_path: str,
) -> dict:
    """Spawn idempotent `USC.FountainFX` NiagaraActor emitters over West/East jet clusters & cascade basin."""
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for a in list(ea.get_all_level_actors()):
        if unreal.Name(FOUNTAIN_FX_TAG) in a.get_editor_property("tags"):
            ea.destroy_actor(a)
            removed += 1

    spray_sys = unreal.load_asset(spray_sys_path)
    mist_sys = unreal.load_asset(mist_sys_path)
    _require(isinstance(spray_sys, unreal.NiagaraSystem), f"Missing {spray_sys_path}")
    _require(isinstance(mist_sys, unreal.NiagaraSystem), f"Missing {mist_sys_path}")

    f_rot = xf.rotation.rotator()
    specs = [
        ("fountain_fx_spray_west", spray_sys, (-1.48, 1.12, 0.90)),
        ("fountain_fx_spray_east", spray_sys, (1.48, -1.12, 0.90)),
        ("fountain_fx_basin_mist", mist_sys, (0.00, 0.00, 0.22)),
    ]

    spawned = []
    for label, sys_asset, (lx, ly, lz) in specs:
        loc = _fountain_local_to_ue(xf, lx, ly, lz)
        actor = ea.spawn_actor_from_class(unreal.NiagaraActor, loc, f_rot)
        _require(actor is not None, f"Failed to spawn NiagaraActor {label}")
        actor.set_actor_label(label)
        actor.set_editor_property("tags", [unreal.Name(FOUNTAIN_FX_TAG)])
        actor.set_editor_property("is_spatially_loaded", False)
        comp = actor.get_editor_property("niagara_component")
        comp.set_asset(sys_asset)
        comp.set_editor_property("cast_shadow", False)
        comp.set_editor_property("affect_distance_field_lighting", False)
        comp.set_editor_property("visible_in_ray_tracing", False)
        comp.set_editor_property("auto_activate", True)
        try:
            comp.activate(True)
            comp.advance_simulation(30, 0.033)
        except Exception:
            pass
        spawned.append({
            "label": label,
            "system": sys_asset.get_path_name(),
            "ue_cm": [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)],
        })

    del ea
    return {"removed_previous": removed, "spawned": spawned}


def main() -> dict:
    mpc = unreal.load_asset(MPC_WEATHER_PATH)
    _require(isinstance(mpc, unreal.MaterialParameterCollection), f"Missing {MPC_WEATHER_PATH}")

    xf = _get_fountain_transform()
    west_ue = _fountain_local_to_ue(xf, -1.48, 1.12, 0.90)
    east_ue = _fountain_local_to_ue(xf, 1.48, -1.12, 0.90)
    origin_ue = _fountain_local_to_ue(xf, 0.0, 0.0, 0.0)
    x1_ue = _fountain_local_to_ue(xf, 1.0, 0.0, 0.0)
    dx, dy = float(x1_ue.x - origin_ue.x), float(x1_ue.y - origin_ue.y)
    dlen = max(1e-5, (dx * dx + dy * dy) ** 0.5)
    axis_x_xy = (dx / dlen, dy / dlen)

    water_mat, water_stats = build_fountain_water_material(mpc, west_ue, east_ue, axis_x_xy)
    jet_mat, jet_stats = build_fountain_jet_material(mpc)
    droplet_mat, droplet_stats = build_fountain_droplet_material(mpc)

    spray_sys_path = _build_stateless_niagara_system(
        "NS_EQuad_FountainSpray",
        droplet_mat,
        spawn_rate=1100.0,
        life_min=0.38,
        life_max=0.62,
        size_min=1.0,
        size_max=2.4,
        color_rgba=(0.95, 0.98, 1.0, 0.34),
        box_cm=(130.0, 130.0, 6.0),
        vel_min=140.0,
        vel_max=230.0,
        cone_angle_deg=12.0,
        gravity_z=-980.0,
        drag_val=0.28,
        bounds_half=(280.0, 280.0, 260.0),
    )
    mist_sys_path = _build_stateless_niagara_system(
        "NS_EQuad_FountainMist",
        droplet_mat,
        spawn_rate=85.0,
        life_min=0.75,
        life_max=1.25,
        size_min=24.0,
        size_max=40.0,
        color_rgba=(0.90, 0.95, 1.0, 0.08),
        box_cm=(580.0, 580.0, 14.0),
        vel_min=18.0,
        vel_max=45.0,
        cone_angle_deg=42.0,
        gravity_z=-45.0,
        drag_val=2.40,
        bounds_half=(540.0, 540.0, 220.0),
    )

    bind_res = bind_fountain_materials(water_mat, jet_mat)
    niagara_res = spawn_fountain_niagara_actors(xf, spray_sys_path, mist_sys_path)

    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    _require(levels.save_current_level(), "Failed to save L_EQuad after fountain FX setup")
    _require(unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True), "Failed to save dirty packages")

    return {
        "status": "ok",
        "shaders": {
            "M_EQuad_FountainWater": {"path": water_mat.get_path_name(), **water_stats},
            "M_EQuad_FountainJetAnim": {"path": jet_mat.get_path_name(), **jet_stats},
            "M_EQuad_FountainDroplet": {"path": droplet_mat.get_path_name(), **droplet_stats},
        },
        "binding": bind_res,
        "niagara": niagara_res,
    }


if __name__ == "__main__":
    RESULT = main()
