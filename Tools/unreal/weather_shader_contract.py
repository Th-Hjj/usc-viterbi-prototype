"""Shared weather response for every material family (architecture, blockout, props, vegetation).

Connects a material to:
  - /Game/USC/Materials/MPC_Weather   (Wetness, RainIntensity, NightLights, NightEmissiveScale)
  - /Game/USC/Weather/MPC_WindRain    (InstantWind, and the shelter-map bounds when a shelter map exists)

The two shelter textures (/Game/USC/Weather/T_EQuad_RainCeiling and T_EQuad_PuddleShelterMask) are
optional. This project has no rain, so they are not generated; without them the node is built in its
open-sky form: no texture samples, every surface counts as unsheltered. Wetness is 0 in all four
presets, so the result is the dry surface either way. The node keeps the same output
(float3 effectiveWetness, directRainExposure, windwardFactor), so materials need no change if the
textures are added later.

assert_material_compiled is the compile gate: a material that fell back to WorldGridMaterial fails.
"""

import unreal

MEL = unreal.MaterialEditingLibrary

MPC_WEATHER_PATH = "/Game/USC/Materials/MPC_Weather"
MPC_WIND_RAIN_PATH = "/Game/USC/Weather/MPC_WindRain"
PUDDLE_MASK_PATH = "/Game/USC/Weather/T_EQuad_PuddleShelterMask"
RAIN_CEILING_PATH = "/Game/USC/Weather/T_EQuad_RainCeiling"


def load_weather_assets() -> dict:
    mpc_weather = unreal.load_asset(MPC_WEATHER_PATH)
    mpc_wind_rain = unreal.load_asset(MPC_WIND_RAIN_PATH)
    if not isinstance(mpc_weather, unreal.MaterialParameterCollection):
        raise RuntimeError(f"Missing MPC_Weather: {MPC_WEATHER_PATH} (run build_weather_materials.py first)")
    if not isinstance(mpc_wind_rain, unreal.MaterialParameterCollection):
        raise RuntimeError(f"Missing MPC_WindRain: {MPC_WIND_RAIN_PATH} (run build_weather_materials.py first)")
    EAL = unreal.EditorAssetLibrary
    puddle_mask = unreal.load_asset(PUDDLE_MASK_PATH) if EAL.does_asset_exist(PUDDLE_MASK_PATH) else None
    rain_ceiling = unreal.load_asset(RAIN_CEILING_PATH) if EAL.does_asset_exist(RAIN_CEILING_PATH) else None
    has_shelter = isinstance(puddle_mask, unreal.Texture2D) and isinstance(rain_ceiling, unreal.Texture2D)
    return {
        "mpc_weather": mpc_weather,
        "mpc_puddle": mpc_wind_rain,
        "puddle_mask": puddle_mask if has_shelter else None,
        "rain_ceiling": rain_ceiling if has_shelter else None,
    }


def assert_material_compiled(mat: unreal.Material, label: str = ""):
    MEL.recompile_material(mat)
    stats = MEL.get_statistics(mat)
    if int(stats.num_pixel_shader_instructions) <= 0:
        raise RuntimeError(f"Material failed shader compile: {label or mat.get_path_name()}")
    return {
        "ps": int(stats.num_pixel_shader_instructions),
        "vs": int(stats.num_vertex_shader_instructions),
        "samplers": int(stats.num_samplers),
    }


def _make_custom_inputs(node, names):
    pins = []
    for nm in names:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", nm)
        pins.append(p)
    node.set_editor_property("inputs", pins)


# Computes float3(effectiveWetness, directRainExposure, windwardFactor)
# Inputs: WP, N, Wetness, WetResponse, UseShelter, MinX, MinY, SizeX, SizeY, InstantWind, CeilTex, MaskTex
UNIFIED_RAIN_EXPOSURE_HLSL = """
float3 Nw = normalize(N);
float notSoffit = smoothstep(-0.22, 0.08, Nw.z);

// Step outward along horizontal normal: 12 cm near ground (keeps narrow bus-shelter benches inside
// shelter footprint), ramping to 45 cm above 3.2 m (keeps tall exterior building facades open to rain).
float2 nXY = Nw.xy;
float nXYLen = length(nXY);
float stepCm = lerp(12.0, 45.0, smoothstep(140.0, 320.0, WP.z));
float2 sampleXY = WP.xy + ((nXYLen > 0.05) ? (nXY / nXYLen) * stepCm : float2(0.0, 0.0));

float2 rawUV = float2((sampleXY.x - MinX) / max(SizeX, 1.0), (sampleXY.y - MinY) / max(SizeY, 1.0));
float inBounds = step(0.0, rawUV.x) * step(rawUV.x, 1.0) * step(0.0, rawUV.y) * step(rawUV.y, 1.0);
float2 suv = saturate(rawUV);

float4 cSample = Texture2DSampleLevel(CeilTex, CeilTexSampler, suv, 0.0);
float4 mSample = Texture2DSampleLevel(MaskTex, MaskTexSampler, suv, 0.0);

float hasRoof = step(0.5, cSample.a) * inBounds;
float botZ = cSample.r * 2800.0 - 200.0;
float topZ = cSample.g * 4000.0 - 200.0;
// Pixel is sheltered if strictly below an overhead roof/bridge/canopy (roof tops above topZ stay exposed!)
float belowRoof = hasRoof * (1.0 - smoothstep(botZ - 20.0, max(botZ + 12.0, topZ - 16.0), WP.z));

// Oblique wind-driven fine mist still lightly dampens shelter margins (encoded in MaskTex.a)
float edgeMist = lerp(0.04, 0.42, saturate(mSample.a));
float skyOpen = lerp(1.0, edgeMist, belowRoof * saturate(UseShelter));
float directOpen = lerp(1.0, 0.0, belowRoof * saturate(UseShelter));

// InstantWind blows TOWARD InstantWind.xy -> windward faces point OPPOSITE to wind direction
float windSpd = length(InstantWind.xy);
float2 windDir = (windSpd > 0.15) ? (InstantWind.xy / windSpd) : float2(0.0, 0.0);
float windFace = (nXYLen > 0.05) ? saturate(dot(-(nXY / nXYLen), windDir) * 0.5 + 0.5) : 0.5;
float windDrive = lerp(0.32, 0.92, windFace) * saturate(windSpd / 6.0 + 0.38);

float upExp = saturate(Nw.z);
float splashBase = (1.0 - smoothstep(10.0, 115.0, WP.z)) * notSoffit * lerp(0.20, 0.80, saturate(mSample.b));
float geomFactor = max(max(upExp, windDrive * 0.68), splashBase);

float effWet = saturate(Wetness) * saturate(WetResponse) * notSoffit * geomFactor * skyOpen;
float effRain = saturate(notSoffit * max(upExp, windDrive * 0.85) * directOpen);
return float3(effWet, effRain, windFace);
""".strip()


# Open-sky form used when the shelter textures do not exist: same output, no texture samples.
# Inputs: WP, N, Wetness, WetResponse, UseShelter, InstantWind
OPEN_SKY_RAIN_EXPOSURE_HLSL = """
float3 Nw = normalize(N);
float notSoffit = smoothstep(-0.22, 0.08, Nw.z);
float2 nXY = Nw.xy;
float nXYLen = length(nXY);
float windSpd = length(InstantWind.xy);
float2 windDir = (windSpd > 0.15) ? (InstantWind.xy / windSpd) : float2(0.0, 0.0);
float windFace = (nXYLen > 0.05) ? saturate(dot(-(nXY / nXYLen), windDir) * 0.5 + 0.5) : 0.5;
float windDrive = lerp(0.32, 0.92, windFace) * saturate(windSpd / 6.0 + 0.38);
float upExp = saturate(Nw.z);
float splashBase = (1.0 - smoothstep(10.0, 115.0, WP.z)) * notSoffit * 0.5;
float geomFactor = max(max(upExp, windDrive * 0.68), splashBase);
float effWet = saturate(Wetness) * saturate(WetResponse) * notSoffit * geomFactor;
float effRain = saturate(notSoffit * max(upExp, windDrive * 0.85));
return float3(effWet, effRain, windFace) + 0.0 * UseShelter;
""".strip()


def add_unified_weather_exposure_node(
    mat: unreal.Material,
    x: int,
    y: int,
    wp_node,
    n_node,
    wetness_node,
    wet_response_node,
    use_shelter_node,
    assets: dict | None = None,
):
    """Add a single-tap 3D height-aware CAL-02 RainExposure + Wetness + Windward node.

    Returns (eval_node, instant_wind_node) where eval_node outputs float3(effWet, effRain, windFace).
    """
    assets = assets or load_weather_assets()
    mpc_p = assets["mpc_puddle"]

    def _mpc_p(param_name: str, row_idx: int):
        node = MEL.create_material_expression(
            mat, unreal.MaterialExpressionCollectionParameter, x - 340, y + row_idx * 72
        )
        node.set_editor_property("collection", mpc_p)
        node.set_editor_property("parameter_name", param_name)
        return node

    inst_wind = _mpc_p("InstantWind", 4)
    eval_node = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y + 120)
    eval_node.set_editor_property("description", "CAL02_UnifiedRainExposure")
    eval_node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)

    bindings = [
        ("WP", wp_node),
        ("N", n_node),
        ("Wetness", wetness_node),
        ("WetResponse", wet_response_node),
        ("UseShelter", use_shelter_node),
        ("InstantWind", inst_wind),
    ]
    if assets["rain_ceiling"] is None:
        eval_node.set_editor_property("code", OPEN_SKY_RAIN_EXPOSURE_HLSL)
    else:
        eval_node.set_editor_property("code", UNIFIED_RAIN_EXPOSURE_HLSL)
        min_x = _mpc_p("PuddleMinXCm", 0)
        min_y = _mpc_p("PuddleMinYCm", 1)
        size_x = _mpc_p("PuddleSizeXCm", 2)
        size_y = _mpc_p("PuddleSizeYCm", 3)

        ceil_obj = MEL.create_material_expression(
            mat, unreal.MaterialExpressionTextureObjectParameter, x - 340, y + 360
        )
        ceil_obj.set_editor_property("parameter_name", "RainCeilingMaskObj")
        ceil_obj.set_editor_property("texture", assets["rain_ceiling"])
        ceil_obj.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

        mask_obj = MEL.create_material_expression(
            mat, unreal.MaterialExpressionTextureObjectParameter, x - 340, y + 460
        )
        mask_obj.set_editor_property("parameter_name", "PuddleShelterMaskObj")
        mask_obj.set_editor_property("texture", assets["puddle_mask"])
        mask_obj.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        bindings += [
            ("MinX", min_x),
            ("MinY", min_y),
            ("SizeX", size_x),
            ("SizeY", size_y),
            ("CeilTex", ceil_obj),
            ("MaskTex", mask_obj),
        ]
    _make_custom_inputs(eval_node, [k for k, _ in bindings])
    for k, src in bindings:
        if not MEL.connect_material_expressions(src, "", eval_node, k):
            raise RuntimeError(f"CAL-02 weather node connect failed: {k}")

    return eval_node, inst_wind
