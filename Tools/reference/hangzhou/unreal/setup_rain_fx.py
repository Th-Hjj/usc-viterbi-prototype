"""Hangzhou Rain & Light v5 Production Setup:
Poetic Light-Rain Interaction + E-Bike Rain-Riding Kinesthetics + 3-Tier 3D Liquid-Glass Filaments.

Replaces legacy 2D concentric cylinders (SM_RainCone_*) with a 3-tier 3D discrete filament architecture:
  1. Three Seamless Overlapping 3D Volumetric Filament Fields (36,000 discrete 3D filaments total):
     - weather_rain_field_close  (SM_RainField_Close:   8,000 drops in 10x10x8 m  -> scooter headlight/brake tunnel & intimate rush)
     - weather_rain_field_street (SM_RainField_Street: 14,000 drops in 24x24x15 m -> streetlamps, shopfronts, crosswalks & trees)
     - weather_rain_field_vista  (SM_RainField_Vista:  14,000 drops in 40x40x20 m -> long avenue lamp rows & Jiangnan rain depth)
     * True ~2 mm physical filament width + perceptual sub-pixel flux conservation (always razor-thin 1.5 px
       on screen, never fat white bars, yet richly dense across near, mid, and far).
     * Liquid-Glass Soft-Knee Shading: zero mirror-plastic specular bars (Specular=0.04, Roughness=0.82),
       height-aware lamp-apex inverse-square softening (cancels SpotLight bulb singularity at Z=6.35/11.35 m
       so drops glide smoothly out of Volumetric Fog warm halos), and 100% local light hue inheritance.
     * Speed-Coupled E-Bike Riding Kinematics (0 -> 28 km/h): calm 7-deg Jiangnan slant when stopped at
       red lights; smooth oncoming tilt, shutter streak elongation, and forward camera-view lead when riding.
     * Soft Wind-Feathered 3D Shelter Occlusion (T_Wulin_RainCeiling): organic transition riding under
       Baida Footbridge, bus shelters, and deep shop canopies.
  2. Light-Responsive Ground Puddle Micro-Splashes & Architectural Eaves Drips:
     - weather_rain_splashes (M_RainGroundSplash) & weather_eaves_drips (M_RainEavesDrip) shaded per-pixel
       by local streetlamps, storefronts, headlights, and taillights.
  3. 4 Intuitive Art-Director Knobs on Material Instances:
     - RainDensityScale, AmbientRainVeil, LightTintStrength, HighlightSoftCeiling.

Rain v6 (2026-11-29): streak width is resolution-aware (MinPixels real pixels via ResolvedView), FluxConserveExp is a
parameter, MPC RainStreakDensity thins the field; fixture and scooter rim drips share one physical drip model
(DRIP_*_SNIPPET: drop falls from the rim to the ground on DripClock / pawn reservoir phases, dot -> exposure streak,
pendant bead, ground flash). Contracts: scratchpad rain_v6_spec.md + amendment (scooter CPD 0..12).
"""

import json
import struct
import zlib
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
WEATHER_FOLDER = "/Game/HZD/Weather"
MPC_WEATHER_PATH = "/Game/HZD/Materials/MPC_Weather"
MPC_PUDDLE_PATH = "/Game/HZD/Experiments/PuddleNDC/MPC_PuddleExperiment"
MPC_WIND_RAIN_PATH = MPC_PUDDLE_PATH
PUDDLE_MASK_PATH = "/Game/HZD/Experiments/PuddleNDC/T_Wulin_PuddleShelterMask"
CEILING_TEX_NAME = "T_Wulin_RainCeiling"
CEILING_TEX_PATH = f"{WEATHER_FOLDER}/{CEILING_TEX_NAME}"
EXPORT_DIR = REPO / "Art" / "Exports" / "weather"
RAIN_TAG = "HZD.RainFX"

FULL_MIN_X_CM = -34000.0
FULL_MIN_Y_CM = -34000.0
FULL_SIZE_X_CM = 68000.0
FULL_SIZE_Y_CM = 68000.0
CEILING_RES = 1024

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _write_png_rgba(path: Path, width: int, height: int, rgba_bytes: bytes):
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    stride = width * 4
    rows = [b"\x00" + rgba_bytes[y * stride:(y + 1) * stride] for y in range(height)]
    raw = b"".join(rows)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, level=6))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


class MatGraph:
    def __init__(self, material):
        self.material = material
        MEL.delete_all_material_expressions(material)
        self.row = 0

    def node(self, cls, col=-600, **props):
        self.row += 1
        expr = MEL.create_material_expression(self.material, cls, col, self.row * 110 - 600)
        for k, v in props.items():
            expr.set_editor_property(k, v)
        return expr

    def scalar(self, name, value):
        return self.node(unreal.MaterialExpressionScalarParameter, -1200, parameter_name=name, default_value=float(value))

    def cpd_scalar(self, name, index: int, default_value: float = 0.0):
        return self.node(
            unreal.MaterialExpressionScalarParameter,
            -1250,
            parameter_name=name,
            default_value=float(default_value),
            use_custom_primitive_data=True,
            primitive_data_index=int(index),
        )

    def vector(self, name, rgba):
        return self.node(
            unreal.MaterialExpressionVectorParameter,
            -1200,
            parameter_name=name,
            default_value=unreal.LinearColor(float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3])),
        )

    def constant(self, value):
        return self.node(unreal.MaterialExpressionConstant, -1200, r=float(value))

    def mpc(self, collection, name):
        expr = self.node(unreal.MaterialExpressionCollectionParameter, -1200)
        expr.set_editor_property("collection", collection)
        expr.set_editor_property("parameter_name", name)
        return expr

    def uv(self, index=0):
        return self.node(unreal.MaterialExpressionTextureCoordinate, -1300, coordinate_index=index)

    def custom(self, desc, code, out_type, inputs):
        expr = self.node(
            unreal.MaterialExpressionCustom,
            -700,
            description=desc,
            code=code.strip(),
            output_type=out_type,
        )
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        expr.set_editor_property("inputs", pins)
        for name, src in inputs.items():
            src_node, src_pin = src if isinstance(src, tuple) else (src, "")
            _require(MEL.connect_material_expressions(src_node, src_pin, expr, name), f"Connect failed {desc} <- {name}")
        return expr

    def channels(self, src, mask):
        flags = {ch: ch in mask for ch in "rgba"}
        expr = self.node(unreal.MaterialExpressionComponentMask, -350, **flags)
        MEL.connect_material_expressions(src, "", expr, "")
        return expr

    def mul(self, a, b):
        expr = self.node(unreal.MaterialExpressionMultiply, -300)
        MEL.connect_material_expressions(a, "", expr, "A")
        MEL.connect_material_expressions(b, "", expr, "B")
        return expr

    def lerp(self, a, b, alpha):
        expr = self.node(unreal.MaterialExpressionLinearInterpolate, -300)
        MEL.connect_material_expressions(a, "", expr, "A")
        MEL.connect_material_expressions(b, "", expr, "B")
        MEL.connect_material_expressions(alpha, "", expr, "Alpha")
        return expr

    def out(self, expr, prop):
        _require(MEL.connect_material_property(expr, "", prop), f"Output connect failed: {prop}")

    def finish(self):
        MEL.recompile_material(self.material)
        stats = MEL.get_statistics(self.material)
        _require(int(stats.num_pixel_shader_instructions) > 0, f"Shader compile failed: {self.material.get_path_name()}")
        _require(EAL.save_loaded_asset(self.material, False), f"Save failed: {self.material.get_path_name()}")


def _get_or_create_mat(name: str, folder: str):
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    _require(isinstance(mat, unreal.Material), f"Could not create material {path}")
    return mat


def _get_or_create_mi(name: str, folder: str, parent):
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Could not create MI {path}")
    MEL.set_material_instance_parent(mi, parent)
    return mi


def ensure_wind_rain_mpc_params() -> unreal.MaterialParameterCollection:
    mpc = unreal.load_asset(MPC_WIND_RAIN_PATH)
    _require(isinstance(mpc, unreal.MaterialParameterCollection), f"Missing {MPC_WIND_RAIN_PATH}")

    # Rain v6 contract 1: RainStreakDensity (fraction of falling-rain streaks drawn) and
    # DripClock = (Phase in [0,4096), Rate Hz for a unit emitter, Runoff 0..1, unused), both written by AHZDWeatherDirector.
    changed = False
    scalars = list(mpc.get_editor_property("scalar_parameters"))
    for s_name, s_default in (("FoliageWindPhase", 0.0), ("RainStreakDensity", 1.0)):
        if not any(str(p.get_editor_property("parameter_name")) == s_name for p in scalars):
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", s_name)
            p.set_editor_property("default_value", float(s_default))
            scalars.append(p)
            changed = True
    if changed:
        mpc.set_editor_property("scalar_parameters", scalars)

    vectors = list(mpc.get_editor_property("vector_parameters"))
    vec_changed = False
    for v_name in ("RainAdvectionOffset", "DripClock"):
        if not any(str(p.get_editor_property("parameter_name")) == v_name for p in vectors):
            p = unreal.CollectionVectorParameter()
            p.set_editor_property("parameter_name", v_name)
            p.set_editor_property("default_value", unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
            vectors.append(p)
            vec_changed = True
    if vec_changed:
        mpc.set_editor_property("vector_parameters", vectors)
        changed = True

    if changed:
        mpc.modify()
        _require(EAL.save_loaded_asset(mpc, False), f"Failed to save {MPC_WIND_RAIN_PATH}")
    return mpc


# ---------------------------------------------------------------------------
# 1. C++ 3D ROOF-SLAB CEILING + EAVES DRIP ANCHOR BAKER
# ---------------------------------------------------------------------------
def bake_rain_ceiling(district: str = "wulin") -> dict:
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    _require(world is not None, "No open editor world")

    ok = unreal.HZDPuddleFieldLibrary.bake_rain_ceiling_and_eaves_drips(
        world,
        district,
        FULL_MIN_X_CM,
        FULL_MIN_Y_CM,
        FULL_SIZE_X_CM,
        FULL_SIZE_Y_CM,
        CEILING_RES,
    )
    _require(ok, "C++ HZDPuddleFieldLibrary.bake_rain_ceiling_and_eaves_drips failed")

    build_dir = REPO / "Data" / "City" / "build" / district
    bin_path = build_dir / "rain_ceiling.bin"
    meta_path = build_dir / "rain_ceiling.json"
    png_path = build_dir / "rain_ceiling.png"

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    rgba = bin_path.read_bytes()
    _require(len(rgba) == int(meta["width"]) * int(meta["height"]) * 4, "rain_ceiling.bin size mismatch")
    _write_png_rgba(png_path, int(meta["width"]), int(meta["height"]), rgba)

    _ensure_dir(WEATHER_FOLDER)
    task = unreal.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = WEATHER_FOLDER
    task.destination_name = CEILING_TEX_NAME
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.load_asset(CEILING_TEX_PATH)
    _require(isinstance(tex, unreal.Texture2D), f"Failed to import {CEILING_TEX_PATH}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("never_stream", True)
    _require(EAL.save_loaded_asset(tex, False), f"Failed to save {CEILING_TEX_PATH}")
    unreal.HZDPuddleFieldLibrary.reload_puddle_field(district)
    return {"meta": meta, "texture": tex.get_path_name(), "png": str(png_path)}


# ---------------------------------------------------------------------------
# 2. SOFT WIND-FEATHERED 3D ROOF-SLAB OCCLUSION SNIPPET
# ---------------------------------------------------------------------------
SOFT_SLAB_RAYMARCH_SNIPPET = """
float2 invSize = 1.0 / max(float2(SizeX, SizeY), float2(1.0, 1.0));
float2 baseUV = (floor(saturate((WP.xy - float2(MinX, MinY)) * invSize) * 1024.0) + 0.5) / 1024.0;
float4 cBase = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, baseUV, 0.0);
float groundZ = cBase.b * 800.0 - 200.0;

float2 sxy = InstantWind.xy * (0.44 / 10.2);
float slen = length(sxy);
if (slen > 0.72) sxy *= (0.72 / slen);
float2 lipDir = (slen > 0.005) ? (sxy / slen) : float2(0.42, 0.91);

float sampleH[8] = { 120.0, 210.0, 315.0, 445.0, 620.0,  880.0, 1280.0, 1950.0 };
float bandMin[8] = {  10.0, 165.0, 262.0, 380.0, 532.0,  750.0, 1080.0, 1615.0 };
float bandMax[8] = { 165.0, 262.0, 380.0, 532.0, 750.0, 1080.0, 1615.0, 3900.0 };

float roofVis = 1.0;
if (cBase.a > 0.5)
{
    float bot0 = cBase.r * 2800.0 - 200.0;
    float top0 = cBase.g * 4000.0 - 200.0;
    if (WP.z >= bot0 - 30.0 && WP.z <= top0 + 15.0)
    {
        roofVis = 0.0;
    }
}
if (roofVis > 0.01)
{
    for (int k = 0; k < 8; ++k)
    {
        float2 qxy = WP.xy - sxy * sampleH[k];
        float2 rawUV = saturate((qxy - float2(MinX, MinY)) * invSize);
        float2 quv = (floor(rawUV * 1024.0) + 0.5) / 1024.0;
        float4 ck = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, quv, 0.0);
        if (ck.a > 0.5)
        {
            float botZ = ck.r * 2800.0 - 200.0;
            float topZ = ck.g * 4000.0 - 200.0;
            float lo = WP.z + bandMin[k];
            float hi = WP.z + bandMax[k];
            if (botZ <= hi && topZ >= lo)
            {
                float2 edgeXY = qxy + lipDir * 55.0;
                float2 edgeUV = (floor(saturate((edgeXY - float2(MinX, MinY)) * invSize) * 1024.0) + 0.5) / 1024.0;
                float4 cEdge = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, edgeUV, 0.0);
                bool edgeOpen = (cEdge.a < 0.5) || ((cEdge.r * 2800.0 - 200.0) > hi) || ((cEdge.g * 4000.0 - 200.0) < lo);
                roofVis = edgeOpen ? 0.38 : 0.0;
                break;
            }
        }
    }
}
"""

# ---------------------------------------------------------------------------
# 3. UNIFIED 3D LIQUID-GLASS FILAMENT FIELD (CLOSE / STREET / VISTA)
# ---------------------------------------------------------------------------
# Resolution-aware angular size of one render pixel (radians at screen centre), valid in the vertex (WPO) and pixel stages:
#   ResolvedView is the static ViewState set by StereoSetupVS/StereoSetupPS (InstancedStereo.ush:52,134-176) before the
#   material is evaluated (BasePassVertexShader.usf:44 then GetMaterialWorldPositionOffset at :59); ViewToClip and
#   ViewSizeAndInvSize are view uniform-buffer members (SceneView.h:900,958; engine code reads them through ResolvedView in
#   Common.ush:1268 and MaterialTemplate.ush:1233). ViewSizeAndInvSize is the render (pre-TSR) resolution.
#   Guard: a pass that never resolved the view would read zeros; it then gets a 1.5 mrad stand-in instead of a NaN/huge quad.
PIXEL_ANGLE_SNIPPET = """
float pxDen = abs(ResolvedView.ViewToClip[0][0]) * ResolvedView.ViewSizeAndInvSize.x;
float pixAngle = (pxDen > 1.0) ? (2.0 / pxDen) : 0.0015;
"""

RAIN_FILAMENT_WPO_CODE = """
float rInt = saturate(RainIntensity * RainDensityScale);
// RainStreakDensity (MPC) thins the field uniformly: it only moves the per-quad selection threshold, never the fades.
float rSel = rInt * max(RainStreakDensity, 0.0);
if (UV2.y > 0.5 || rInt <= 0.015 || UV2.x > rSel)
{
    return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
}
""" + PIXEL_ANGLE_SNIPPET + """

float3 qSeed = floor(SeedWP / 5.0 + 0.5) * 5.0;

// Quantized 8-step speed factor {0.85, 0.90, ..., 1.20}:
// 0.05 * 240000 cm = 12000 cm = exact integer multiple of {800, 1000, 1500, 2000, 2400, 4000} -> 0 wrap jump!
float speedMult = floor(saturate(UV1.x) * 7.999) * 0.05 + 0.85;
float3 vRain = float3(InstantWind.x * 44.0, InstantWind.y * 44.0, -1020.0) * speedMult;

// Speed-coupled e-bike riding kinesthetics (0 km/h calm 7-deg Jiangnan breeze -> 28 km/h oncoming rush)
float3 bikeVel = float3(CameraVelocity.x, CameraVelocity.y, CameraVelocity.z * 0.20);
float bikeHorizSpd = length(CameraVelocity.xy);
float rideRatio = saturate(bikeHorizSpd / 780.0);
float3 vRel = vRain - bikeVel * RideVelTiltScale;

float2 relXY = vRel.xy;
float maxXY = abs(vRel.z) * 0.68;
float xyLen = length(relXY);
if (xyLen > maxXY) relXY *= (maxXY / xyLen);
vRel = float3(relXY.x, relXY.y, vRel.z);

float relSpd = max(length(vRel), 100.0);
float3 velDir = vRel / relSpd;

// Keep Close/Street wrapping box gently leading ahead of the moving e-bike (100% uniform MPC vector!)
float3 boxS = max(BoxSize.xyz, float3(400.0, 400.0, 400.0));
float2 leadXY = CameraVelocity.xy * ForwardLeadScale;
float maxLead = boxS.x * 0.24;
float leadLen = length(leadXY);
if (leadLen > maxLead) leadXY *= (maxLead / leadLen);

float3 boxCenter = CamPos + float3(leadXY.x, leadXY.y, BoxCenterZOffsetCm);
float3 rawP = qSeed + RainAdvectionOffset.xyz * speedMult;
float3 rel = (frac((rawP - boxCenter) / boxS + 0.5) - 0.5) * boxS;
float3 dropCenter = boxCenter + rel;

float3 toCam = CamPos - dropCenter;
float distCam = max(length(toCam), 1.0);
float3 viewDir = toCam / distCam;
float3 sideRaw = cross(velDir, viewDir);
float sideLen = length(sideRaw);
float3 sideAxis = (sideLen > 0.02) ? (sideRaw / sideLen) : float3(1.0, 0.0, 0.0);

float sizeScale = lerp(0.80, 1.26, UV1.y);
float shutter = BaseShutterSec * lerp(1.0, 1.28, rideRatio);
float lCm = clamp(relSpd * shutter, 22.0, 58.0) * sizeScale;
float physW = PhysWidthCm * sizeScale;
float wCm = max(physW, distCam * pixAngle * MinPixels);

float3 targetWP = dropCenter
    + sideAxis * ((UV0.x - 0.5) * wCm)
    - velDir * ((UV0.y - 0.5) * lCm);
return targetWP - SeedWP;
"""

RAIN_FILAMENT_PIXEL_CODE = f"""
float rInt = saturate(RainIntensity * RainDensityScale);
float rSel = rInt * max(RainStreakDensity, 0.0);
if (UV2.y > 0.5 || rInt <= 0.015 || UV2.x > rSel)
{{
    return float2(0.0, 0.0);
}}

{SOFT_SLAB_RAYMARCH_SNIPPET}
{PIXEL_ANGLE_SNIPPET}

float groundVis = smoothstep(groundZ - 4.0, groundZ + 18.0, WP.z);
float3 dVec = WP - CamPos;
float dist3D = max(length(dVec), 1.0);
float horizDistFromCam = length(dVec.xy);

// Box-edge fade relative to the actual shifted wrapping box center so ZERO drops pop at box walls!
float2 leadXY = CameraVelocity.xy * ForwardLeadScale;
float maxLead = (BoxHalfXYCm * 2.0) * 0.24;
float leadLen = length(leadXY);
if (leadLen > maxLead) leadXY *= (maxLead / leadLen);
float2 relBoxXY = abs(dVec.xy - leadXY);
float boxEdgeNorm = max(relBoxXY.x / max(BoxHalfXYCm, 100.0), relBoxXY.y / max(BoxHalfXYCm, 100.0));
float boxWallFade = 1.0 - smoothstep(0.74, 0.98, boxEdgeNorm);

float near3DFade = smoothstep(MinSphereDistCm, MinSphereDistCm + 75.0, dist3D);
float innerHorizFade = (InnerHorizFadeEndCm > 10.0)
    ? smoothstep(InnerHorizFadeStartCm, InnerHorizFadeEndCm, horizDistFromCam)
    : 1.0;
float topBoxFade = 1.0 - smoothstep(TopFadeStartCm, TopFadeEndCm, dVec.z);

float geomMask = roofVis * groundVis * near3DFade * innerHorizFade * boxWallFade * topBoxFade * smoothstep(0.02, 0.20, rInt);
if (geomMask <= 0.003)
{{
    return float2(0.0, 0.0);
}}

// Perceptual sub-pixel flux conservation: keeps streaks ~2.0 px silky Gaussian-antialiased (ZERO TSR stair-steps!)
float sizeScale = lerp(0.80, 1.26, UV1.y);
float physW = PhysWidthCm * sizeScale;
float renderedW = max(physW, dist3D * pixAngle * MinPixels);
float fluxConservation = pow(saturate(physW / max(renderedW, 1e-4)), FluxConserveExp);

// Pure continuous Garg-Nayar liquid filament (silky Gaussian cross-section, ZERO periodic cos beading!)
float dx = (UV0.x - 0.5) * 2.0;
float v = saturate(UV0.y);
float gx = exp(-dx * dx * 3.35);
// Subtle asymmetric liquid-drop taper: slightly fuller leading lower half, silky trailing upper tail
float gy = pow(max(sin(v * 3.14159265), 0.0), 0.66) * lerp(1.08, 0.88, v);
float shape = gx * gy;

// 30 m wind-advected Jiangnan shower breathing wave (0.50 * 240000 / 3000 = 40 exact cycles -> zero wrap jump!)
float2 gp = (WP.xy - RainAdvectionOffset.xy * 0.50) * (6.2831853 / 3000.0);
float gw = 0.5 + 0.5 * sin(gp.x + gp.y * 0.85 + 0.40 * sin(gp.y * 1.7 - gp.x));
float gustBand = lerp(0.70, 1.0, gw);

float rideBoost = lerp(1.0, RidePresenceBoost, saturate(length(CameraVelocity.xy) / 780.0));
float dropRand = lerp(0.55, 1.0, pow(saturate(UV1.y), 1.05));
float mask = geomMask * gustBand * dropRand * rideBoost;

float alpha = saturate(shape * fluxConservation * mask * BaseOpacity);
float glint = saturate(shape * mask);
return float2(alpha, glint);
"""

# ---------------------------------------------------------------------------
# 4. LIQUID-GLASS SCATTER NORMAL & LAMP-APEX SOFT-CEILING ALBEDO
# ---------------------------------------------------------------------------
SCATTER_NORMAL_CODE = """
float3 viewDir = normalize(CamPos - WP);
return normalize(viewDir * 0.65 + float3(0.0, 0.0, 0.76));
"""

RAIN_GLASS_ALBEDO_CODE = """
float2 invSize = 1.0 / max(float2(SizeX, SizeY), float2(1.0, 1.0));
float2 baseUV = (floor(saturate((WP.xy - float2(MinX, MinY)) * invSize) * 1024.0) + 0.5) / 1024.0;
float groundZ = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, baseUV, 0.0).b * 800.0 - 200.0;
float hAboveGround = WP.z - groundZ;

// Cancel 1/d^2 SpotLight bulb singularity right near Z=6.35 m / 11.35 m lamp heads while keeping
// 0..3.6 m (scooter headlights, shopfronts, traffic signals, street pools) at 100% full color response!
float apexFloor = clamp(0.11 / max(HighlightSoftCeiling, 0.25), 0.03, 0.30);
float lampApexSoft = lerp(1.0, apexFloor, smoothstep(340.0, 610.0, hAboveGround));

// Gentle 1P visor-proximity cushion (< 2.2 m) while giving the entire 2.2..14 m scooter headlight tunnel vivid silver threads
float distCam = length(WP - CamPos);
float nearFloor = clamp(0.48 / max(HighlightSoftCeiling, 0.25), 0.18, 0.85);
float nearCamSoft = lerp(nearFloor, 1.0, smoothstep(85.0, 240.0, distCam));

float farLightLift = lerp(1.0, FarLightLiftMax, smoothstep(650.0, 2200.0, distCam));
float coreGlint = lerp(0.82, 1.28, saturate(Glint));

return RainTint.rgb * (LightTintStrength * lampApexSoft * nearCamSoft * farLightLift * coreGlint);
"""

# ---------------------------------------------------------------------------
# 5. ARCHITECTURAL EAVES DRIPS & GROUND PUDDLE MICRO-SPLASHES (LIGHT-RESPONSIVE)
# ---------------------------------------------------------------------------
EAVES_DRIP_WPO_CODE = """
float rInt = saturate(RainIntensity);
if (rInt <= 0.02)
{
    return float3(0.0, 0.0, 0.0);
}
float dropHm = max(UV2.x * 12.0, 1.6);
float tFall = sqrt(2.0 * dropHm / 9.8);
float deflectScale = min(UV0.y * UV0.y * 0.34 * tFall * tFall, 0.55);
float2 driftCm = InstantWind.xy * 44.0 * deflectScale;
float maxDrift = 120.0;
float dLen = length(driftCm);
if (dLen > maxDrift) driftCm *= (maxDrift / dLen);
return float3(driftCm.x, driftCm.y, 0.0);
"""

EAVES_DRIP_PIXEL_CODE = """
float rInt = saturate(RainIntensity);
float activeRain = saturate(rInt + saturate(Wetness) * 0.14 * step(0.05, rInt));
if (activeRain <= 0.02)
{
    return float2(0.0, 0.0);
}

float distCam = length(WP - CamPos);
float distFade = (1.0 - smoothstep(2600.0, 4600.0, distCam)) * smoothstep(25.0, 75.0, distCam);
if (distFade <= 0.005)
{
    return float2(0.0, 0.0);
}

float dropHm = max(UV2.x * 12.0, 1.6);
float tFall = sqrt(2.0 * dropHm / 9.8);
float rate = max(UV1.y, 0.5);
float tCycle = tFall * (2.65 / rate) / lerp(0.60, 1.25, activeRain);

float dx = (UV0.x - 0.5) * 2.0;
float cx = exp(-dx * dx * 24.0);
float cxWide = exp(-dx * dx * 9.5);

float beadSum = 0.0;
float glintSum = 0.0;

for (int k = 0; k < 2; ++k)
{
    float rawT = Time / max(tCycle, 0.45) + UV1.x + (float)k * 0.517;
    float cyc = floor(rawT);
    float uT = frac(rawT);
    float cycRand = frac(sin((cyc * 19.3 + UV1.x * 83.7 + (float)k * 31.1) * 12.9898) * 43758.5453);
    if (cycRand > lerp(0.52, 0.88, activeRain))
    {
        continue;
    }

    float fallWindow = 0.54;
    if (uT < fallWindow)
    {
        float tf = uT / fallWindow;
        float vPos = tf * tf;
        float beadLen = lerp(0.016, 0.060, tf) * (3.8 / dropHm);
        float dv = UV0.y - vPos;
        float vert = (dv <= 0.0)
            ? exp(-pow(dv / max(beadLen, 0.005), 2.0))
            : exp(-pow(dv / max(beadLen * 0.28, 0.0025), 2.0));
        float b = cx * vert;
        beadSum += b;
        glintSum += b * lerp(0.85, 1.40, exp(-pow(dv / max(beadLen * 0.32, 0.003), 2.0)));
    }
    float splashT = (uT - fallWindow) / 0.12;
    if (splashT > 0.0 && splashT < 1.0)
    {
        float spEnv = sin(splashT * 3.14159);
        float spY = exp(-pow((UV0.y - (1.0 - 0.015 * spEnv)) / 0.012, 2.0));
        float sp = cxWide * spY * spEnv * 0.58;
        beadSum += sp;
        glintSum += sp * 1.15;
    }
}

float lipPhase = frac(Time / max(tCycle, 0.45) + UV1.x);
float lipSwell = smoothstep(0.52, 0.96, lipPhase);
float lip = cx * exp(-pow((UV0.y - 0.008) / 0.011, 2.0)) * lipSwell * 0.85;

float rawAlpha = saturate((beadSum + lip) * UV2.y * distFade * BaseOpacity * smoothstep(0.02, 0.25, activeRain));
float rawGlint = saturate((glintSum + lip * 1.25) * UV2.y);
return float2(rawAlpha, rawGlint);
"""

GROUND_SPLASH_WPO_CODE = """
float rInt = saturate(RainIntensity);
if (UV2.y > 0.60 || rInt <= 0.02 || UV2.x > rInt)
{
    return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
}

float3 qSeed = floor(SeedWP / 5.0 + 0.5) * 5.0;
float rate = lerp(2.8, 4.4, UV1.x);
float tVal = Time * rate + UV1.y * 23.0;
float cycle = floor(tVal);
float age = frac(tVal);

float h1 = frac(sin(dot(float2(qSeed.x * 0.013 + cycle * 7.1, qSeed.y * 0.017 + UV1.x * 31.0), float2(127.1, 311.7))) * 43758.5453);
float h2 = frac(sin(dot(float2(qSeed.y * 0.019 + cycle * 11.3, qSeed.x * 0.011 + UV1.y * 19.0), float2(269.5, 183.3))) * 43758.5453);
float2 jitter = (float2(h1, h2) - 0.5) * 340.0;

float boxXY = max(BoxSizeXYCm, 400.0);
float2 relXY = (frac((qSeed.xy + jitter - CamPos.xy) / boxXY + 0.5) - 0.5) * boxXY;
float2 worldXY = CamPos.xy + relXY;

float2 invSize = 1.0 / max(float2(SizeX, SizeY), float2(1.0, 1.0));
float2 maskUV = saturate((worldXY - float2(MinX, MinY)) * invSize);
float2 nearUV = (floor(maskUV * 1024.0) + 0.5) / 1024.0;
float4 pMask = Texture2DSampleLevel(PuddleMaskTex, PuddleMaskTexSampler, maskUV, 0.0);
float4 cMask = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, nearUV, 0.0);

float hydro = pMask.r;
float surfClass = pMask.a;
float groundZ = cMask.b * 800.0 - 200.0;

float2 sxy = InstantWind.xy * (0.44 / 10.2);
float slen = length(sxy);
if (slen > 0.72) sxy *= (0.72 / slen);
float sampleH[8] = { 215.0, 290.0, 385.0, 510.0, 675.0,  920.0, 1320.0, 2000.0 };
float bandMin[8] = {  40.0, 252.0, 337.0, 447.0, 592.0,  797.0, 1120.0, 1660.0 };
float bandMax[8] = { 252.0, 337.0, 447.0, 592.0, 797.0, 1120.0, 1660.0, 3900.0 };

float dynOpen = 1.0;
for (int k = 0; k < 8; ++k)
{
    float2 qxy = worldXY - sxy * sampleH[k];
    float2 rawUV = saturate((qxy - float2(MinX, MinY)) * invSize);
    float2 quv = (floor(rawUV * 1024.0) + 0.5) / 1024.0;
    float4 ck = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, quv, 0.0);
    if (ck.a > 0.5)
    {
        float botZ = ck.r * 2800.0 - 200.0;
        float topZ = ck.g * 4000.0 - 200.0;
        if (botZ <= groundZ + bandMax[k] && topZ >= groundZ + bandMin[k])
        {
            dynOpen = 0.0;
            break;
        }
    }
}

if (dynOpen < 0.5 || surfClass < 0.15 || (hydro < 0.20 && h2 > 0.28))
{
    return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
}

float puddleMask = smoothstep(0.14, 0.48, hydro);
float sizeR = lerp(0.75, 1.22, UV1.y) * lerp(0.60, 1.25, puddleMask);
float wCm = 6.2 * sizeR * lerp(0.50, 1.30, age);
float hCm = 4.8 * sizeR * sin(age * 3.14159);

float ang = h1 * 3.14159 + ((UV2.y > 0.12) ? 1.570796 : 0.0);
float3 axisX = float3(cos(ang), sin(ang), 0.0);

float3 targetWP = float3(worldXY, groundZ + 0.6)
    + axisX * ((UV0.x - 0.5) * wCm)
    + float3(0.0, 0.0, UV0.y * hCm);
return targetWP - SeedWP;
"""

GROUND_SPLASH_PIXEL_CODE = """
float rInt = saturate(RainIntensity);
if (UV2.y > 0.60 || rInt <= 0.02 || UV2.x > rInt)
{
    return float2(0.0, 0.0);
}

float rate = lerp(2.8, 4.4, UV1.x);
float age = frac(Time * rate + UV1.y * 23.0);
float lifeEnv = smoothstep(0.0, 0.14, age) * pow(max(1.0 - age, 1e-4), 1.40);

float distCam = length(WP - CamPos);
float distFade = smoothstep(90.0, 200.0, distCam) * (1.0 - smoothstep(1100.0, 1750.0, distCam));

float x = (UV0.x - 0.5) * 2.0;
float y = UV0.y;
float rSide = 0.22 + 0.55 * age;
float mistFan = exp(-x * x * 2.5) * smoothstep(0.0, 0.18, y) * pow(max(1.0 - y, 1e-4), 1.75) * 0.65;
float rim = exp(-pow((abs(x) - rSide * 0.80) * 3.6, 2.0)) * smoothstep(0.0, 0.14, y) * smoothstep(0.45, 0.08, y) * 0.62;
float drops = saturate(mistFan + rim);

float alpha = saturate(drops * lifeEnv * distFade * BaseOpacity * smoothstep(0.02, 0.28, rInt));
float glint = saturate(drops * lifeEnv * 0.90);
return float2(alpha, glint);
"""

# ---------------------------------------------------------------------------
# 6. SHARED RIM-DRIP MODEL + E-BIKE SURFACE IMPACTS & RIM DRIPS (M_ScooterRainBeads)
# ---------------------------------------------------------------------------
# Rain v6: ONE shared drip model for static fixtures (M_StreetFixtureRain) and the scooter (M_ScooterRainBeads).
#
# A rim emitter is a seed quad collapsed at the rim. Per emitter the mesh bakes: o_i (UV1.x), m_i (UV1.y, multiple of 1/16),
# fall height to the ground h (UV3.x, metres). The material code in front of these snippets must define, in this order:
#   float3 EmitWP;   world position of the rim (cm)        float HeightM;  fall height (m)
#   float2 AccXY;    horizontal apparent acceleration m/s^2 float DropDm;   released drop diameter (m)
#   float BeadDm;    full pendant bead diameter (m)        float UseDrag;  1 = drag-limited fall (fixtures), 0 = constant g
#   float DripVt;    terminal speed (m/s, UseDrag only)    float PhaseIn, RateIn;  DripClock phase / unit rate (Hz)
#   float MulI, OffI;  m_i and o_i                         (and the CamPos / MinPixels inputs)
# Phase rule (spec contract 1): phase_i = Phase*m_i + o_i, n = floor, u = frac, t = (u + k) / (Rate*m_i) for the drop released
# k cycles ago. Path: straight line, horizontal offset = A.xy/g per metre fallen.
DRIP_KINEMATICS_SNIPPET = """
// ---- HZD rain v6 shared drip kinematics (fixtures + scooter) ----
const float kG = 9.8;
float dVt = max(DripVt, 1.0);
float2 accXY = AccXY;
float accLen = length(accXY);
if (accLen > 12.0) accXY *= (12.0 / accLen);
float3 lineStep = float3(accXY / kG, -1.0);
float lineScale = length(lineStep);
float3 fallDir = lineStep / lineScale;
float hM = max(HeightM, 0.05);
float lineLenCm = hM * lineScale * 100.0;
float eK = exp(kG * hM / (dVt * dVt));
// Drag-limited: z(t) = vt^2/g ln cosh(g t / vt)  ->  t_fall = vt/g acosh(exp(g h / vt^2)).  Constant g: sqrt(2h/g).
float tFall = (UseDrag > 0.5)
    ? (dVt / kG) * log(eK + sqrt(max(eK * eK - 1.0, 0.0)))
    : sqrt(2.0 * hM / kG);
float dropCm = max(DropDm, 1e-4) * 100.0;
float beadCm = max(BeadDm, 1e-4) * 100.0;
float mulI = max(MulI, 0.0625);
float phaseI = PhaseIn * mulI + OffI;
float cycN = floor(phaseI);
float cycU = phaseI - cycN;
float rateI = max(RateIn * mulI, 1e-3);
""" + PIXEL_ANGLE_SNIPPET

# Vertex stage: expands the collapsed seed quad into one camera-facing rectangle from just above the rim to the ground.
# Constant width (planar rectangle, affine UVs); the pixel stage draws the real width from world-space distances.
DRIP_LINE_WPO_SNIPPET = """
float3 botWP = EmitWP + fallDir * lineLenCm;
float3 midWP = EmitWP + fallDir * (lineLenCm * 0.5);
float3 sideRaw = cross(fallDir, CamPos - midWP);
float sideLen = length(sideRaw);
float3 sideAxis = (sideLen > 1e-3) ? (sideRaw / sideLen) : float3(1.0, 0.0, 0.0);
float farCm = max(length(CamPos - EmitWP), length(CamPos - botWP));
float halfQ = 1.35 * max(farCm * pixAngle * MinPixels, max(dropCm, beadCm));
float yTop = -(halfQ + beadCm);
float yBot = lineLenCm + halfQ;
float3 lineTarget = EmitWP + sideAxis * ((UV0.x - 0.5) * 2.0 * halfQ) + fallDir * lerp(yTop, yBot, UV0.y);
"""

# Pixel stage: in-flight drops (dot at the rim -> longer, fainter exposure streak), the pendant bead swelling before release,
# and (IsFlash quads only) the ground impact flash. Needs WP, UV0, FluxConserveExp, DripShutterSec, DripSkipFraction,
# IsFlash, FlashSec, FlashSizeCm, RateDot (d RateIn / dt in Hz/s, 0 if unknown). Outputs dripSum (energy-weighted coverage -> opacity) and dripCore (shape -> glint).
DRIP_SHADE_SNIPPET = """
float3 relP = WP - EmitWP;
float alongCm = dot(relP, fallDir);
float perpCm = length(relP - fallDir * alongCm);
float pixDist = max(length(WP - CamPos), 1.0);
float minWCm = pixDist * pixAngle * MinPixels;
float fluxExp = max(FluxConserveExp, 0.0);
float skipFrac = saturate(DripSkipFraction);
float emitSeed = frac(OffI * 7.31 + mulI * 0.618);
float dripSum = 0.0;
float dripCore = 0.0;

// Drops released in the current and the three previous cycles (an 11.6 m fall at 1.5 Hz spans < 3 cycles).
[unroll]
for (int k = 0; k < 4; ++k)
{
    float nk = cycN - (float)k;
    // Hash n mod 256: 4096*m_i is a multiple of 256 for every m_i = j/16, so the DripClock wrap never changes the pattern.
    float nMod = nk - 256.0 * floor(nk / 256.0);
    float hk = frac(sin(nMod * 12.9898 + emitSeed * 311.7) * 43758.5453);
    if (hk < skipFrac)
    {
        continue;
    }
    float tk = (cycU + (float)k) / rateI;
    // t = (u+k)/(Rate*m) assumes a steady rate; its true time derivative is 1 - t*Rate'/Rate. While the rate climbs
    // from ~0 (first ~1.5 s of rain on a dry fixture) that goes <= 0 and the drop would creep or rise: fade it instead.
    float ageRate = 1.0 - tk * RateDot / max(RateIn, 1e-3);
    float ageOk = smoothstep(0.25, 0.60, ageRate);
    if (ageOk <= 0.0)
    {
        continue;
    }
    if (IsFlash > 0.5)
    {
        float tl = tk - tFall;
        if (tl >= 0.0 && tl < FlashSec)
        {
            float env = 1.0 - tl / max(FlashSec, 1e-3);
            float fx = (UV0.x - 0.5) * 2.0;
            float fy = saturate(UV0.y);
            float rSide = 0.25 + 0.55 * (1.0 - env);
            float ring = exp(-pow((abs(fx) - rSide) * 5.0, 2.0)) * smoothstep(0.0, 0.12, fy) * smoothstep(0.55, 0.10, fy);
            float jet = exp(-fx * fx * 9.0) * smoothstep(0.0, 0.15, fy) * pow(max(1.0 - fy, 1e-4), 1.6);
            float fs = saturate(ring * 0.8 + jet * 0.7) * env * ageOk;
            float flashW = max(FlashSizeCm, 0.2);
            dripSum += fs * pow(saturate(flashW / max(flashW, minWCm * 2.0)), fluxExp);
            dripCore += fs;
        }
        continue;
    }
    if (tk >= tFall)
    {
        continue;
    }
    float aT = kG * tk / dVt;
    float zfM = (UseDrag > 0.5) ? (dVt * dVt / kG) * log(cosh(aT)) : 0.5 * kG * tk * tk;
    float vzM = (UseDrag > 0.5) ? dVt * tanh(aT) : kG * tk;
    float headCm = beadCm * 0.5 + zfM * lineScale * 100.0;
    float tailCm = vzM * lineScale * DripShutterSec * 100.0;
    float rW = max(dropCm, minWCm);
    float da = max(max((headCm - tailCm) - alongCm, alongCm - headCm), 0.0);
    float core = exp(-2.77 * (da * da + perpCm * perpCm) / (rW * rW));
    // Width: physical D widened to MinPixels, opacity x (D / rW)^FluxConserveExp.
    // Length: exposure streak L = v * DripShutterSec, opacity x D / (max(D, rW) + L): length x brightness stays = D.
    dripSum += core * pow(saturate(dropCm / rW), fluxExp) * (dropCm / (rW + tailCm)) * ageOk;
    dripCore += core * ageOk;
}

// Pendant bead for the NEXT release: volume grows linearly over the last 0.3..2 s of the cycle, then it becomes drop n+1.
if (IsFlash < 0.5)
{
    float nNext = cycN + 1.0;
    float nNextMod = nNext - 256.0 * floor(nNext / 256.0);
    float hNext = frac(sin(nNextMod * 12.9898 + emitSeed * 311.7) * 43758.5453);
    float tToRel = (1.0 - cycU) / rateI;
    float growT = min(clamp(0.8 / rateI, 0.3, 2.0), 0.95 / rateI);
    float grow = (hNext < skipFrac) ? 0.0 : saturate(1.0 - tToRel / growT);
    if (grow > 0.0)
    {
        float bD = beadCm * pow(grow, 0.33333);
        float bW = max(bD, minWCm);
        float2 bq = float2(perpCm, alongCm - bD * 0.5);
        float bProf = exp(-2.77 * dot(bq, bq) / (bW * bW)) * smoothstep(0.0, 0.25, grow);
        dripSum += bProf * pow(saturate(bD / bW), fluxExp) * saturate(bD / bW);
        dripCore += bProf;
    }
}
"""

SCOOTER_RAIN_WPO_CODE = """
// Mesh: UV2.x kind (0 = bounds anchor, 0.20 = rim emitter, 0.55..0.96 = surface impact with size), UV2.y zone,
// UV1 = (o_i, m_i) for rims / (phase, azimuth) for impacts, UV3 = (h_i m, +w_i top-fed / -w_i front-fed).
float kind = UV2.x;
if (kind <= 0.02)
{
    return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
}
bool frontFed = (UV3.y < 0.0);
float wakeW = abs(UV3.y);
// A.xy = drag (free stream) * w_i^2 + inertial (minus the bike's own horizontal acceleration), world space m/s^2.
float2 AccXY = float2(DragAccelX, DragAccelY) * (wakeW * wakeW) + float2(InertialAccelX, InertialAccelY);

if (kind >= 0.50)
{
    // Top-surface micro-impact crown on DeliveryBox lid, Dash, Handlebar, Deck & LegShield
    float flux = frontFed ? ImpactFluxFront : ImpactFluxTop;
    if (flux <= 0.01)
    {
        return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
    }
    float az = UV1.y * 3.14159265;
    float3 sideHoriz = float3(cos(az), sin(az), 0.0);
    float sizeCm = clamp((kind - 0.50) * 10.0, 1.2, 2.5) * ImpactSizeScale;
    float rate = lerp(3.6, 5.6, frac(UV1.x * 13.7));
    float age = frac(Time * rate + UV1.x * 19.0);
    float ageN = saturate(age / clamp(ImpactLifeFrac, 0.05, 1.0));
    float wCm = sizeCm * lerp(0.50, 1.32, ageN);
    float hCm = sizeCm * 0.82 * sin(ageN * 3.14159265);
    float3 upAxis = normalize(float3(AccXY * (ImpactTiltScale / 9.8), 1.0));
    return sideHoriz * ((UV0.x - 0.5) * wCm) + upAxis * (UV0.y * hCm);
}

float RateIn = frontFed ? DripRateFront : DripRateTop;
if (RateIn * UV1.y < 1e-3)
{
    return (CamPos + float3(0.0, 0.0, -50000.0)) - SeedWP;
}
float PhaseIn = frontFed ? DripPhaseFront : DripPhaseTop;
float3 EmitWP = SeedWP;
float HeightM = UV3.x;
float DropDm = lerp(0.0045, 0.0030, saturate(AirSpeedMps / 7.0));
float BeadDm = DropDm * 1.15;
float UseDrag = 0.0;
float DripVt = 9.14;
float MulI = UV1.y;
float OffI = UV1.x;
""" + DRIP_KINEMATICS_SNIPPET + DRIP_LINE_WPO_SNIPPET + """
return lineTarget - SeedWP;
"""

SCOOTER_RAIN_PIXEL_CODE = """
float kind = UV2.x;
if (kind <= 0.02)
{
    return float2(0.0, 0.0);
}
float distCam = length(WP - CamPos);
float distFade = (1.0 - smoothstep(1400.0, 2400.0, distCam)) * smoothstep(12.0, 26.0, distCam);
if (distFade <= 0.004)
{
    return float2(0.0, 0.0);
}
bool frontFed = (UV3.y < 0.0);
float wakeW = abs(UV3.y);
float2 AccXY = float2(DragAccelX, DragAccelY) * (wakeW * wakeW) + float2(InertialAccelX, InertialAccelY);

if (kind >= 0.50)
{
    float flux = frontFed ? ImpactFluxFront : ImpactFluxTop;
    if (flux <= 0.01)
    {
        return float2(0.0, 0.0);
    }
    // Under footbridges/canopies, new raindrop surface impacts stop cleanly (rim drips are fed by the C++ reservoir instead)
""" + SOFT_SLAB_RAYMARCH_SNIPPET + """
    if (roofVis <= 0.02)
    {
        return float2(0.0, 0.0);
    }
    float rate = lerp(3.6, 5.6, frac(UV1.x * 13.7));
    float tVal = Time * rate + UV1.x * 19.0;
    float cyc = floor(tVal);
    float age = frac(tVal);
    float cycRand = frac(sin((cyc * 17.3 + UV1.x * 91.7) * 12.9898) * 43758.5453);
    // flux 1 reproduces the v5 full-rain probability (0.5); forward-facing surfaces may reach 0.75 at speed.
    if (cycRand > min(0.50 * flux, 0.75))
    {
        return float2(0.0, 0.0);
    }
    float lifeFrac = clamp(ImpactLifeFrac, 0.05, 1.0);
    if (age > lifeFrac)
    {
        return float2(0.0, 0.0);
    }
    float ageN = age / lifeFrac;
    float lifeEnv = smoothstep(0.0, 0.11, ageN) * pow(max(1.0 - ageN, 1e-4), 1.65);
    float x = (UV0.x - 0.5) * 2.0;
    float y = saturate(UV0.y);
    float rSide = 0.22 + 0.58 * ageN;
    float crown = exp(-pow((abs(x) - rSide * 0.80) * 6.2, 2.0)) * smoothstep(0.0, 0.14, y) * smoothstep(0.52, 0.08, y) * 0.82;
    float jet = exp(-x * x * 11.0) * smoothstep(0.0, 0.16, y) * pow(max(1.0 - y, 1e-4), 1.85) * 0.75;
    float spark = saturate(crown + jet);
    float alpha = saturate(spark * lifeEnv * roofVis * distFade * BaseOpacity * 1.15);
    float glint = saturate(spark * lifeEnv * 1.25);
    return float2(alpha, glint);
}

// Rim drips: rate/phase come from the pawn's wetting reservoirs (CPD 2/3 top-fed, 6/7 front-fed); no shelter gate here.
float RateIn = frontFed ? DripRateFront : DripRateTop;
float PhaseIn = frontFed ? DripPhaseFront : DripPhaseTop;
float3 EmitWP = SeedWP;
float HeightM = UV3.x;
float DropDm = lerp(0.0045, 0.0030, saturate(AirSpeedMps / 7.0));
float BeadDm = DropDm * 1.15;
float UseDrag = 0.0;
float DripVt = 9.14;
float MulI = UV1.y;
float OffI = UV1.x;
float IsFlash = 0.0;
float FlashSec = 0.07;
float FlashSizeCm = 3.0;
// Pawn reservoir law (spec contract 2): Rate = c * W, W follows its flux (CPD 8/9) with tau 5 s up / 14 s down.
float resC = frontFed ? 1.6 : 1.3;
float resFlux = frontFed ? ImpactFluxFront : ImpactFluxTop;
float resW = RateIn / resC;
float RateDot = resC * (resFlux - resW) / ((resFlux > resW) ? 5.0 : 14.0);
""" + DRIP_KINEMATICS_SNIPPET + DRIP_SHADE_SNIPPET + """
float rawAlpha = saturate(dripSum * distFade * DripOpacity);
float rawGlint = saturate(dripCore * 1.25);
return float2(rawAlpha, rawGlint);
"""


SCOOTER_RAIN_EMISSIVE_CODE = """
float nScale = max(NightEmissiveScale / 0.35, 0.30);
float baseAmb = lerp(DayNits, NightNits * nScale, saturate(NightLights)) * saturate(Glint);
float3 col = AmbTint.rgb * baseAmb;

// Direct close-contact subsurface scatter from scooter's own crimson brake lens & warm headlight/dash
float zone = UV2.y;
float lipNear = 1.0 - smoothstep(0.0, 0.85, saturate(UV0.y));
float lensNitsScale = lerp(42.0, 1.0, saturate(NightLights)) * nScale;
if (zone > 0.72)
{
    float tailWeight = max(HeadlightAlpha * 0.28, BrakeAlpha * 1.45) * lipNear;
    col += float3(1.0, 0.055, 0.028) * (tailWeight * 4.8 * lensNitsScale * saturate(Glint + 0.25));
}
else if (zone > 0.38 && zone < 0.65)
{
    col += float3(1.0, 0.95, 0.84) * (HeadlightAlpha * 1.65 * lipNear * lensNitsScale * saturate(Glint + 0.20));
}
return col;
"""

# ---------------------------------------------------------------------------
# 7. STREETLAMP / SIGNAL / STREET-FIXTURE DRIPS, GROUND FLASHES & CAP SPARKS (M_StreetFixtureRain)
# ---------------------------------------------------------------------------
# Mesh: UV2.x kind (0 = bounds anchor, 0.20 = rim drip line, 0.40 = ground impact flash, 0.75 = cap spark geometry),
# UV2.y lamp proximity (bulb-glare softening / warm hood tint), UV1 = (o_i, m_i) for drips & flashes / (phase, rate) for
# sparks, UV3 = (fall height to the ground at that prop in m, flash enabled 0/1).
# Static fixtures: A.xy = Kd |W| W with Kd = g / vt^2 (wind only, no emitter acceleration).
FIXTURE_DRIP_PREFIX = """
float3 EmitWP = SeedWP;
float HeightM = UV3.x;
float vtIn = max(DripVt, 1.0);
float2 AccXY = (9.8 / (vtIn * vtIn)) * length(InstantWind.xy) * InstantWind.xy;
float DropDm = FixtureDropMm * 0.001;
float BeadDm = BeadMaxMm * 0.001;
float UseDrag = 1.0;
float PhaseIn = DripClock.x;
float RateIn = DripClock.y;
float MulI = UV1.y;
float OffI = UV1.x;
"""

FIXTURE_RAIN_WPO_CODE = """
float kind = UV2.x;
if (kind < 0.05)
{
    return float3(0.0, 0.0, -50000.0);
}
if (kind >= 0.50)
{
    return (saturate(RainIntensity) <= 0.015) ? float3(0.0, 0.0, -50000.0) : float3(0.0, 0.0, 0.0);
}
if (DripClock.z <= 0.002 || DripClock.y * UV1.y < 1e-3)
{
    return float3(0.0, 0.0, -50000.0);
}
""" + FIXTURE_DRIP_PREFIX + DRIP_KINEMATICS_SNIPPET + """
if (kind > 0.30)
{
    // Ground impact flash: small camera-facing upright quad at the landing point, only near the camera.
    float3 gWP = EmitWP + fallDir * lineLenCm;
    float3 toC = CamPos - gWP;
    float dC = length(toC);
    if (UV3.y < 0.5 || dC > 1300.0)
    {
        return float3(0.0, 0.0, -50000.0);
    }
    float3 sRaw = cross(float3(0.0, 0.0, 1.0), toC);
    float sLen = length(sRaw);
    float3 sideF = (sLen > 1e-3) ? (sRaw / sLen) : float3(1.0, 0.0, 0.0);
    float fSz = max(FlashSizeCm, dC * pixAngle * MinPixels * 2.0);
    float3 flashTarget = gWP + sideF * ((UV0.x - 0.5) * fSz) + float3(0.0, 0.0, UV0.y * fSz * 0.8 + 0.2);
    return flashTarget - SeedWP;
}
""" + DRIP_LINE_WPO_SNIPPET + """
return lineTarget - SeedWP;
"""

FIXTURE_RAIN_PIXEL_CODE = """
float kind = UV2.x;
if (kind < 0.05)
{
    return float2(0.0, 0.0);
}
float distCam = length(WP - CamPos);
float distFade = (1.0 - smoothstep(2600.0, 4200.0, distCam)) * smoothstep(20.0, 55.0, distCam);
if (distFade <= 0.004)
{
    return float2(0.0, 0.0);
}

if (kind >= 0.50)
{
    // Cap micro-impact crown on bin lids & parked scooters (tops <= 2.2 m only)
    float rInt = saturate(RainIntensity);
    if (rInt <= 0.015)
    {
        return float2(0.0, 0.0);
    }
    float rate = lerp(3.0, 4.6, saturate(UV1.y - 0.55));
    float tVal = Time * rate + UV1.x * 21.0;
    float cyc = floor(tVal);
    float age = frac(tVal);
    float cycRand = frac(sin((cyc * 19.7 + UV1.x * 83.1) * 12.9898) * 43758.5453);
    if (cycRand > lerp(0.38, 0.82, rInt))
    {
        return float2(0.0, 0.0);
    }
    float lifeFrac = clamp(ImpactLifeFrac, 0.05, 1.0);
    if (age > lifeFrac)
    {
        return float2(0.0, 0.0);
    }
    float ageN = age / lifeFrac;
    float lifeEnv = smoothstep(0.0, 0.14, ageN) * pow(max(1.0 - ageN, 1e-4), 1.45);
    float x = (UV0.x - 0.5) * 2.0;
    float y = saturate(UV0.y);
    float rSide = 0.22 + 0.56 * ageN;
    float crown = exp(-pow((abs(x) - rSide * 0.78) * 3.7, 2.0)) * smoothstep(0.0, 0.16, y) * smoothstep(0.62, 0.12, y) * 0.70;
    float jet = exp(-x * x * 4.8) * smoothstep(0.0, 0.20, y) * pow(max(1.0 - y, 1e-4), 1.65) * 0.65;
    float spark = saturate(crown + jet);
    return float2(saturate(spark * lifeEnv * distFade * BaseOpacity * 1.10), saturate(spark * lifeEnv * 1.15));
}

// Rim drips and their ground flashes run on the director's DripClock (runoff keeps them going after the rain stops).
float runoff = saturate(DripClock.z);
if (runoff <= 0.002)
{
    return float2(0.0, 0.0);
}
float IsFlash = (kind > 0.30) ? 1.0 : 0.0;
float FlashSec = FlashDurSec;
// Director runoff law (spec contract 1): Rate = 1.2 * Runoff, Runoff follows saturate(RainIntensity) with tau 6 s up / 25 s down.
float runTarget = saturate(RainIntensity);
float RateDot = 1.2 * (runTarget - runoff) / ((runTarget > runoff) ? 6.0 : 25.0);
""" + FIXTURE_DRIP_PREFIX + DRIP_KINEMATICS_SNIPPET + DRIP_SHADE_SNIPPET + """
float flashNear = (IsFlash > 0.5) ? (1.0 - smoothstep(900.0, 1200.0, distCam)) * step(0.5, UV3.y) : 1.0;
// Lamp heads: the drop is lit hardest right under the lens, then leaves the bright zone within ~1-2 m.
float lampZone = smoothstep(0.45, 0.90, saturate(UV2.y)) * (1.0 - IsFlash);
float lampFall = lerp(1.0, lerp(LampFallFloor, 1.0, exp(-max(alongCm, 0.0) / max(LampFallCm, 1.0))), lampZone);
float rawAlpha = saturate(dripSum * distFade * flashNear * DripOpacity * smoothstep(0.0, 0.06, runoff) * lampFall);
float rawGlint = saturate(dripCore * 1.25 * lampFall);
return float2(rawAlpha, rawGlint);
"""


FIXTURE_RAIN_ALBEDO_CODE = """
// Cancel 1/d^2 SpotLight bulb blowout for droplets 15..22 cm from 18,000 lm streetlamp heads (UV2.y ~ 0.92)
// while keeping full warm honey-gold color and 100% response on street-level bins/signs/scooters (UV2.y ~ 0.18)!
float bulbSoft = lerp(1.0, 0.38, smoothstep(0.45, 0.92, saturate(UV2.y)));
float coreGlint = lerp(0.90, 1.35, saturate(Glint));
return RainTint.rgb * (bulbSoft * coreGlint);
"""


def _configure_liquid_glass_lit(mat):
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property("output_translucent_velocity", False)


def _wire_liquid_glass_filament_lighting(
    g: MatGraph,
    mpc_weather,
    mpc_puddle,
    ceil_obj_node,
    wp_node,
    cam_node,
    alpha_in,
    glint_in,
    depth_fade_cm: float,
    day_nits_v: float,
    night_nits_v: float,
    tint_rgb=(0.42, 0.45, 0.50),
    far_lift_v: float = 1.45,
):
    night_lights = g.mpc(mpc_weather, "NightLights")
    night_scale = g.mpc(mpc_weather, "NightEmissiveScale")

    base_tint = g.vector("RainTint", (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
    emissive_tint = g.vector("RainAmbientTint", (0.78, 0.85, 0.95, 1.0))

    ambient_veil = g.scalar("AmbientRainVeil", 1.0)
    light_strength = g.scalar("LightTintStrength", 1.0)
    soft_ceiling = g.scalar("HighlightSoftCeiling", 1.0)
    far_lift = g.scalar("FarLightLiftMax", far_lift_v)

    lit_albedo = g.custom(
        "RainLiquidGlassAlbedo",
        RAIN_GLASS_ALBEDO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "WP": wp_node,
            "CamPos": cam_node,
            "CeilMaskTex": ceil_obj_node,
            "MinX": g.mpc(mpc_puddle, "PuddleMinXCm"),
            "MinY": g.mpc(mpc_puddle, "PuddleMinYCm"),
            "SizeX": g.mpc(mpc_puddle, "PuddleSizeXCm"),
            "SizeY": g.mpc(mpc_puddle, "PuddleSizeYCm"),
            "RainTint": base_tint,
            "LightTintStrength": light_strength,
            "HighlightSoftCeiling": soft_ceiling,
            "FarLightLiftMax": far_lift,
            "Glint": glint_in,
        },
    )

    day_n = g.scalar("DayAmbientNits", day_nits_v)
    night_n = g.scalar("NightAmbientNits", night_nits_v)
    em_nits = g.custom(
        "RainV5AmbientNits",
        "float nScale = max(NightEmissiveScale / 0.35, 0.30); "
        "float streakWeight = lerp(0.55, 1.18, saturate(Glint)); "
        "return lerp(DayNits, NightNits * nScale, saturate(NightLights)) * AmbientRainVeil * streakWeight;",
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
        {
            "DayNits": day_n,
            "NightNits": night_n,
            "NightLights": night_lights,
            "NightEmissiveScale": night_scale,
            "AmbientRainVeil": ambient_veil,
            "Glint": glint_in,
        },
    )
    em_col = g.mul(emissive_tint, em_nits)

    scatter_n = g.custom(
        "RainScatterNormalWS",
        SCATTER_NORMAL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {"WP": wp_node, "CamPos": cam_node},
    )

    df = g.node(unreal.MaterialExpressionDepthFade, -420)
    MEL.connect_material_expressions(g.constant(depth_fade_cm), "", df, "FadeDistance")
    day_op_boost = g.scalar("DayOpacityBoost", 1.65)
    op_scale = g.lerp(day_op_boost, g.constant(1.0), night_lights)
    final_op = g.mul(g.mul(alpha_in, op_scale), df)

    g.out(lit_albedo, unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(g.mul(lit_albedo, g.constant(0.85)), unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.scalar("RainRoughness", 0.82), unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar("RainSpecular", 0.04), unreal.MaterialProperty.MP_SPECULAR)
    g.out(scatter_n, unreal.MaterialProperty.MP_NORMAL)
    g.out(em_col, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(final_op, unreal.MaterialProperty.MP_OPACITY)


def _wire_surface_water_lit(
    g: MatGraph,
    mpc_weather,
    wp_node,
    cam_node,
    alpha_in,
    glint_in,
    depth_fade_cm: float,
    day_nits_v: float,
    night_nits_v: float,
    albedo_rgb=(0.45, 0.48, 0.52),
):
    night_lights = g.mpc(mpc_weather, "NightLights")
    night_scale = g.mpc(mpc_weather, "NightEmissiveScale")
    lit_tint = g.vector("RainTint", (albedo_rgb[0], albedo_rgb[1], albedo_rgb[2], 1.0))
    amb_tint = g.vector("RainAmbientTint", (0.82, 0.88, 0.96, 1.0))

    day_n = g.scalar("DayCatchlightNits", day_nits_v)
    night_n = g.scalar("NightCatchlightNits", night_nits_v)
    em_nits = g.custom(
        "WaterAmbientNits",
        "float nScale = max(NightEmissiveScale / 0.35, 0.30); "
        "return lerp(DayNits, NightNits * nScale, saturate(NightLights)) * saturate(Glint);",
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
        {"DayNits": day_n, "NightNits": night_n, "NightLights": night_lights, "NightEmissiveScale": night_scale, "Glint": glint_in},
    )
    em_col = g.mul(amb_tint, em_nits)

    scatter_n = g.custom(
        "WaterScatterNormalWS",
        SCATTER_NORMAL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {"WP": wp_node, "CamPos": cam_node},
    )

    df = g.node(unreal.MaterialExpressionDepthFade, -420)
    MEL.connect_material_expressions(g.constant(depth_fade_cm), "", df, "FadeDistance")
    day_op_boost = g.scalar("DayOpacityBoost", 1.60)
    op_scale = g.lerp(day_op_boost, g.constant(1.0), night_lights)
    final_op = g.mul(g.mul(alpha_in, op_scale), df)

    g.out(lit_tint, unreal.MaterialProperty.MP_BASE_COLOR)
    g.out(g.mul(lit_tint, g.constant(0.80)), unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.scalar("WaterRoughness", 0.45), unreal.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar("WaterSpecular", 0.14), unreal.MaterialProperty.MP_SPECULAR)
    g.out(scatter_n, unreal.MaterialProperty.MP_NORMAL)
    g.out(em_col, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(final_op, unreal.MaterialProperty.MP_OPACITY)


def build_rain_materials() -> dict:
    mpc_weather = unreal.load_asset(MPC_WEATHER_PATH)
    mpc_puddle = ensure_wind_rain_mpc_params()
    mpc_wind = mpc_puddle
    ceil_tex = unreal.load_asset(CEILING_TEX_PATH)
    puddle_tex = unreal.load_asset(PUDDLE_MASK_PATH)

    _require(isinstance(mpc_weather, unreal.MaterialParameterCollection), f"Missing {MPC_WEATHER_PATH}")
    _require(isinstance(ceil_tex, unreal.Texture2D), f"Missing {CEILING_TEX_PATH}")
    _require(isinstance(puddle_tex, unreal.Texture2D), f"Missing {PUDDLE_MASK_PATH}")

    if ceil_tex.get_editor_property("filter") != unreal.TextureFilter.TF_NEAREST:
        ceil_tex.set_editor_property("filter", unreal.TextureFilter.TF_NEAREST)
        EAL.save_loaded_asset(ceil_tex, False)

    stats_out = {}

    def _make_ceil_obj(g: MatGraph):
        node = g.node(unreal.MaterialExpressionTextureObjectParameter, -1100, parameter_name="RainCeilingMaskObj")
        node.set_editor_property("texture", ceil_tex)
        node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        return node

    # ------------------------------------------------------------------
    # 1. M_RainFilament_Glass + 3 Volumetric Field Material Instances
    # ------------------------------------------------------------------
    m_fil = _get_or_create_mat("M_RainFilament_Glass", WEATHER_FOLDER)
    _configure_liquid_glass_lit(m_fil)
    gf = MatGraph(m_fil)
    f_seed = gf.node(
        unreal.MaterialExpressionWorldPosition,
        -1350,
        world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    f_wp = gf.node(unreal.MaterialExpressionWorldPosition, -1350)
    f_cam = gf.node(unreal.MaterialExpressionCameraPositionWS, -1350)
    f_uv0, f_uv1, f_uv2 = gf.uv(0), gf.uv(1), gf.uv(2)
    f_rain = gf.mpc(mpc_weather, "RainIntensity")
    f_wind = gf.mpc(mpc_wind, "InstantWind")
    f_cam_vel = gf.mpc(mpc_wind, "CameraVelocity")
    f_adv = gf.mpc(mpc_wind, "RainAdvectionOffset")

    f_density_scale = gf.scalar("RainDensityScale", 1.0)
    f_phys_w = gf.scalar("PhysWidthCm", 0.185)
    # Phase-2 tuning: <= 1.3 render px streaks are erased by TSR at the default screen percentage -> 2.0 render px.
    f_min_px = gf.scalar("MinPixels", 2.0)
    f_flux_exp = gf.scalar("FluxConserveExp", 0.45)
    f_streak_density = gf.mpc(mpc_wind, "RainStreakDensity")
    f_lead = gf.scalar("ForwardLeadScale", 0.30)
    f_ceil = _make_ceil_obj(gf)

    f_wpo = gf.custom(
        "RainFilamentV5WPO",
        RAIN_FILAMENT_WPO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "SeedWP": f_seed,
            "CamPos": f_cam,
            "UV0": f_uv0,
            "UV1": f_uv1,
            "UV2": f_uv2,
            "RainIntensity": f_rain,
            "InstantWind": f_wind,
            "CameraVelocity": f_cam_vel,
            "RainAdvectionOffset": f_adv,
            "BoxSize": gf.vector("BoxSizeCm", (1000.0, 1000.0, 800.0, 1.0)),
            "BoxCenterZOffsetCm": gf.scalar("BoxCenterZOffsetCm", 180.0),
            "ForwardLeadScale": f_lead,
            "RideVelTiltScale": gf.scalar("RideVelTiltScale", 0.58),
            "PhysWidthCm": f_phys_w,
            "MinPixels": f_min_px,
            "BaseShutterSec": gf.scalar("BaseShutterSec", 0.030),
            "RainDensityScale": f_density_scale,
            "RainStreakDensity": f_streak_density,
        },
    )
    f_px = gf.custom(
        "RainFilamentV5Pixel",
        RAIN_FILAMENT_PIXEL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
        {
            "WP": f_wp,
            "CamPos": f_cam,
            "UV0": f_uv0,
            "UV1": f_uv1,
            "UV2": f_uv2,
            "RainIntensity": f_rain,
            "InstantWind": f_wind,
            "CameraVelocity": f_cam_vel,
            "RainAdvectionOffset": f_adv,
            "CeilMaskTex": f_ceil,
            "MinX": gf.mpc(mpc_puddle, "PuddleMinXCm"),
            "MinY": gf.mpc(mpc_puddle, "PuddleMinYCm"),
            "SizeX": gf.mpc(mpc_puddle, "PuddleSizeXCm"),
            "SizeY": gf.mpc(mpc_puddle, "PuddleSizeYCm"),
            "PhysWidthCm": f_phys_w,
            "MinPixels": f_min_px,
            "FluxConserveExp": f_flux_exp,
            "ForwardLeadScale": f_lead,
            "BoxHalfXYCm": gf.scalar("BoxHalfXYCm", 500.0),
            "MinSphereDistCm": gf.scalar("MinSphereDistCm", 90.0),
            "InnerHorizFadeStartCm": gf.scalar("InnerHorizFadeStartCm", 0.0),
            "InnerHorizFadeEndCm": gf.scalar("InnerHorizFadeEndCm", 0.0),
            "TopFadeStartCm": gf.scalar("TopFadeStartCm", 420.0),
            "TopFadeEndCm": gf.scalar("TopFadeEndCm", 570.0),
            "RidePresenceBoost": gf.scalar("RidePresenceBoost", 1.22),
            "BaseOpacity": gf.scalar("BaseOpacity", 0.34),
            "RainDensityScale": f_density_scale,
            "RainStreakDensity": f_streak_density,
        },
    )
    _wire_liquid_glass_filament_lighting(
        gf, mpc_weather, mpc_puddle, f_ceil, f_wp, f_cam,
        gf.channels(f_px, "r"), gf.channels(f_px, "g"),
        depth_fade_cm=24.0, day_nits_v=1950.0, night_nits_v=1.45,
        tint_rgb=(0.62, 0.66, 0.72), far_lift_v=1.65,
    )
    gf.out(f_wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    gf.finish()
    sf = MEL.get_statistics(m_fil)
    stats_out["M_RainFilament_Glass"] = {"ps": int(sf.num_pixel_shader_instructions), "vs": int(sf.num_vertex_shader_instructions)}

    field_mi_configs = {
        "MI_RainField_Close": {
            "scalars": {
                "BoxCenterZOffsetCm": 180.0,
                "ForwardLeadScale": 0.30,
                "BoxHalfXYCm": 500.0,
                "RideVelTiltScale": 0.62,
                "PhysWidthCm": 0.175,
                "MinPixels": 2.0,
                "FluxConserveExp": 0.35,
                "BaseShutterSec": 0.031,
                "MinSphereDistCm": 98.0,
                "InnerHorizFadeStartCm": 0.0,
                "InnerHorizFadeEndCm": 0.0,
                "TopFadeStartCm": 420.0,
                "TopFadeEndCm": 570.0,
                "RidePresenceBoost": 1.25,
                "BaseOpacity": 0.26,
                "DayOpacityBoost": 1.28,
                "DayAmbientNits": 1880.0,
                "NightAmbientNits": 1.30,
                "RainDensityScale": 1.0,
                "AmbientRainVeil": 1.0,
                "LightTintStrength": 2.30,  # x2: lamps de-duplicated 5x -> 1x
                "HighlightSoftCeiling": 1.0,
                "FarLightLiftMax": 1.25,
            },
            "vectors": {
                "BoxSizeCm": (1000.0, 1000.0, 800.0, 1.0),
                "RainTint": (0.60, 0.64, 0.70, 1.0),
            },
        },
        "MI_RainField_Street": {
            "scalars": {
                "BoxCenterZOffsetCm": 450.0,
                "ForwardLeadScale": 0.22,
                "BoxHalfXYCm": 1200.0,
                "RideVelTiltScale": 0.48,
                "PhysWidthCm": 0.195,
                "MinPixels": 2.0,
                "FluxConserveExp": 0.45,
                "BaseShutterSec": 0.033,
                "MinSphereDistCm": 320.0,
                "InnerHorizFadeStartCm": 360.0,
                "InnerHorizFadeEndCm": 560.0,
                "TopFadeStartCm": 920.0,
                "TopFadeEndCm": 1180.0,
                "RidePresenceBoost": 1.16,
                "BaseOpacity": 0.29,
                "DayOpacityBoost": 1.34,
                "DayAmbientNits": 1980.0,
                "NightAmbientNits": 1.55,
                "RainDensityScale": 1.0,
                "AmbientRainVeil": 1.0,
                "LightTintStrength": 2.36,  # x2: lamps de-duplicated 5x -> 1x
                "HighlightSoftCeiling": 1.0,
                "FarLightLiftMax": 1.65,
            },
            "vectors": {
                "BoxSizeCm": (2400.0, 2400.0, 1500.0, 1.0),
                "RainTint": (0.64, 0.68, 0.74, 1.0),
            },
        },
        "MI_RainField_Vista": {
            "scalars": {
                "BoxCenterZOffsetCm": 600.0,
                "ForwardLeadScale": 0.14,
                "BoxHalfXYCm": 2000.0,
                "RideVelTiltScale": 0.35,
                "PhysWidthCm": 0.210,
                "MinPixels": 2.0,
                "FluxConserveExp": 0.6,
                "BaseShutterSec": 0.035,
                "MinSphereDistCm": 820.0,
                "InnerHorizFadeStartCm": 880.0,
                "InnerHorizFadeEndCm": 1250.0,
                "TopFadeStartCm": 1250.0,
                "TopFadeEndCm": 1580.0,
                "RidePresenceBoost": 1.10,
                "BaseOpacity": 0.31,
                "DayOpacityBoost": 1.38,
                "DayAmbientNits": 2080.0,
                "NightAmbientNits": 1.70,
                "RainDensityScale": 1.0,
                "AmbientRainVeil": 1.0,
                "LightTintStrength": 2.44,  # x2: lamps de-duplicated 5x -> 1x
                "HighlightSoftCeiling": 1.0,
                "FarLightLiftMax": 2.10,
            },
            "vectors": {
                "BoxSizeCm": (4000.0, 4000.0, 2000.0, 1.0),
                "RainTint": (0.66, 0.70, 0.76, 1.0),
            },
        },
    }
    field_mis = {}
    for mi_name, cfg in field_mi_configs.items():
        mi = _get_or_create_mi(mi_name, WEATHER_FOLDER, m_fil)
        for k, v in cfg["scalars"].items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, rgba in cfg["vectors"].items():
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*rgba))
        MEL.update_material_instance(mi)
        _require(EAL.save_loaded_asset(mi, False), f"Save failed: {mi_name}")
        field_mis[mi_name] = mi.get_path_name()

    # ------------------------------------------------------------------
    # 2. M_RainEavesDrip (Light-Responsive Architectural Eaves & Footbridge Drips)
    # ------------------------------------------------------------------
    m_drip = _get_or_create_mat("M_RainEavesDrip", WEATHER_FOLDER)
    _configure_liquid_glass_lit(m_drip)
    gd = MatGraph(m_drip)
    d_wp = gd.node(unreal.MaterialExpressionWorldPosition, -1300)
    d_cam = gd.node(unreal.MaterialExpressionCameraPositionWS, -1300)
    d_uv0, d_uv1, d_uv2 = gd.uv(0), gd.uv(1), gd.uv(2)
    d_rain = gd.mpc(mpc_weather, "RainIntensity")
    d_wind = gd.mpc(mpc_wind, "InstantWind")

    d_wpo = gd.custom(
        "EavesDripWindWPO",
        EAVES_DRIP_WPO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {"UV0": d_uv0, "UV2": d_uv2, "RainIntensity": d_rain, "InstantWind": d_wind},
    )
    d_px = gd.custom(
        "EavesDripPixel",
        EAVES_DRIP_PIXEL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
        {
            "WP": d_wp,
            "CamPos": d_cam,
            "UV0": d_uv0,
            "UV1": d_uv1,
            "UV2": d_uv2,
            "Time": gd.node(unreal.MaterialExpressionTime, -1300),
            "RainIntensity": d_rain,
            "Wetness": gd.mpc(mpc_weather, "Wetness"),
            "BaseOpacity": gd.scalar("BaseOpacity", 0.48),
        },
    )
    _wire_surface_water_lit(
        gd, mpc_weather, d_wp, d_cam, gd.channels(d_px, "r"), gd.channels(d_px, "g"),
        depth_fade_cm=12.0, day_nits_v=1850.0, night_nits_v=3.20, albedo_rgb=(0.44, 0.47, 0.52),
    )
    gd.out(d_wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    gd.finish()
    s4 = MEL.get_statistics(m_drip)
    stats_out["M_RainEavesDrip"] = {"ps": int(s4.num_pixel_shader_instructions), "vs": int(s4.num_vertex_shader_instructions)}
    mi_drip = _get_or_create_mi("MI_RainEavesDrip", WEATHER_FOLDER, m_drip)
    MEL.update_material_instance(mi_drip)
    EAL.save_loaded_asset(mi_drip, False)

    # ------------------------------------------------------------------
    # 3. M_RainGroundSplash (Light-Responsive Puddle Micro-Splashes)
    # ------------------------------------------------------------------
    m_spl = _get_or_create_mat("M_RainGroundSplash", WEATHER_FOLDER)
    _configure_liquid_glass_lit(m_spl)
    gs = MatGraph(m_spl)
    s_seed = gs.node(
        unreal.MaterialExpressionWorldPosition,
        -1350,
        world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    s_wp = gs.node(unreal.MaterialExpressionWorldPosition, -1350)
    s_cam = gs.node(unreal.MaterialExpressionCameraPositionWS, -1350)
    s_time = gs.node(unreal.MaterialExpressionTime, -1350)
    s_uv0, s_uv1, s_uv2 = gs.uv(0), gs.uv(1), gs.uv(2)
    s_rain = gs.mpc(mpc_weather, "RainIntensity")
    s_wind = gs.mpc(mpc_wind, "InstantWind")

    tex_obj_puddle = gs.node(unreal.MaterialExpressionTextureObjectParameter, -1200, parameter_name="PuddleMaskTexObj")
    tex_obj_puddle.set_editor_property("texture", puddle_tex)
    tex_obj_puddle.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    s_wpo = gs.custom(
        "GroundSplashWPO",
        GROUND_SPLASH_WPO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "SeedWP": s_seed,
            "CamPos": s_cam,
            "UV0": s_uv0,
            "UV1": s_uv1,
            "UV2": s_uv2,
            "Time": s_time,
            "RainIntensity": s_rain,
            "InstantWind": s_wind,
            "BoxSizeXYCm": gs.scalar("BoxSizeXYCm", 2000.0),
            "MinX": gs.mpc(mpc_puddle, "PuddleMinXCm"),
            "MinY": gs.mpc(mpc_puddle, "PuddleMinYCm"),
            "SizeX": gs.mpc(mpc_puddle, "PuddleSizeXCm"),
            "SizeY": gs.mpc(mpc_puddle, "PuddleSizeYCm"),
            "PuddleMaskTex": tex_obj_puddle,
            "CeilMaskTex": _make_ceil_obj(gs),
        },
    )
    s_px = gs.custom(
        "GroundSplashPixel",
        GROUND_SPLASH_PIXEL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
        {
            "WP": s_wp,
            "CamPos": s_cam,
            "UV0": s_uv0,
            "UV1": s_uv1,
            "UV2": s_uv2,
            "Time": s_time,
            "RainIntensity": s_rain,
            "BaseOpacity": gs.scalar("BaseOpacity", 0.36),
        },
    )
    _wire_surface_water_lit(
        gs, mpc_weather, s_wp, s_cam, gs.channels(s_px, "r"), gs.channels(s_px, "g"),
        depth_fade_cm=6.0, day_nits_v=1650.0, night_nits_v=2.40, albedo_rgb=(0.46, 0.49, 0.54),
    )
    gs.out(s_wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    gs.finish()
    s5 = MEL.get_statistics(m_spl)
    stats_out["M_RainGroundSplash"] = {"ps": int(s5.num_pixel_shader_instructions), "vs": int(s5.num_vertex_shader_instructions)}
    mi_spl = _get_or_create_mi("MI_RainGroundSplash", WEATHER_FOLDER, m_spl)
    MEL.update_material_instance(mi_spl)
    EAL.save_loaded_asset(mi_spl, False)

    # ------------------------------------------------------------------
    # 4. M_ScooterRainBeads (Bespoke E-Bike Top Micro-Impacts & Speed-Sheared Rim Drips)
    # ------------------------------------------------------------------
    m_sc = _get_or_create_mat("M_ScooterRainBeads", WEATHER_FOLDER)
    _configure_liquid_glass_lit(m_sc)
    m_sc.set_editor_property("enable_responsive_aa", True)  # tiny fast drops otherwise leave TSR history trails
    gsc = MatGraph(m_sc)
    sc_seed = gsc.node(
        unreal.MaterialExpressionWorldPosition,
        -1350,
        world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    sc_wp = gsc.node(unreal.MaterialExpressionWorldPosition, -1350)
    sc_cam = gsc.node(unreal.MaterialExpressionCameraPositionWS, -1350)
    sc_time = gsc.node(unreal.MaterialExpressionTime, -1350)
    sc_uv0, sc_uv1, sc_uv2, sc_uv3 = gsc.uv(0), gsc.uv(1), gsc.uv(2), gsc.uv(3)
    sc_nl = gsc.mpc(mpc_weather, "NightLights")
    sc_ns = gsc.mpc(mpc_weather, "NightEmissiveScale")
    sc_wind = gsc.mpc(mpc_wind, "InstantWind")

    # Rain v6 contract 2 (+ amendment): 13 custom-primitive-data floats written by AHZDScooterPawn on both rain components.
    cpd_drag_x = gsc.cpd_scalar("DragAccelX", 0, 0.0)
    cpd_drag_y = gsc.cpd_scalar("DragAccelY", 1, 0.0)
    cpd_ph_top = gsc.cpd_scalar("DripPhaseTop", 2, 0.0)
    cpd_rt_top = gsc.cpd_scalar("DripRateTop", 3, 0.0)
    cpd_brk = gsc.cpd_scalar("BikeBrakeAlpha", 4, 0.0)
    cpd_hdl = gsc.cpd_scalar("BikeHeadlightAlpha", 5, 1.0)
    cpd_ph_front = gsc.cpd_scalar("DripPhaseFront", 6, 0.0)
    cpd_rt_front = gsc.cpd_scalar("DripRateFront", 7, 0.0)
    cpd_flux_top = gsc.cpd_scalar("ImpactFluxTop", 8, 0.0)
    cpd_flux_front = gsc.cpd_scalar("ImpactFluxFront", 9, 0.0)
    cpd_air = gsc.cpd_scalar("AirSpeedMps", 10, 0.0)
    cpd_in_x = gsc.cpd_scalar("InertialAccelX", 11, 0.0)
    cpd_in_y = gsc.cpd_scalar("InertialAccelY", 12, 0.0)

    sc_min_px = gsc.scalar("MinPixels", 2.0)
    sc_life = gsc.scalar("ImpactLifeFrac", 0.30)
    sc_common = {
        "CamPos": sc_cam,
        "UV0": sc_uv0,
        "UV1": sc_uv1,
        "UV2": sc_uv2,
        "UV3": sc_uv3,
        "Time": sc_time,
        "DragAccelX": cpd_drag_x,
        "DragAccelY": cpd_drag_y,
        "InertialAccelX": cpd_in_x,
        "InertialAccelY": cpd_in_y,
        "DripPhaseTop": cpd_ph_top,
        "DripRateTop": cpd_rt_top,
        "DripPhaseFront": cpd_ph_front,
        "DripRateFront": cpd_rt_front,
        "ImpactFluxTop": cpd_flux_top,
        "ImpactFluxFront": cpd_flux_front,
        "AirSpeedMps": cpd_air,
        "MinPixels": sc_min_px,
        "ImpactLifeFrac": sc_life,
    }

    sc_wpo = gsc.custom(
        "ScooterRainWPO",
        SCOOTER_RAIN_WPO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            **sc_common,
            "SeedWP": sc_seed,
            "ImpactSizeScale": gsc.scalar("ImpactSizeScale", 0.70),
            "ImpactTiltScale": gsc.scalar("ImpactTiltScale", 0.40),
        },
    )
    sc_px = gsc.custom(
        "ScooterRainPixel",
        SCOOTER_RAIN_PIXEL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
        {
            **sc_common,
            "WP": sc_wp,
            # Pre-WPO position: every vertex of a collapsed rim quad sits on the emitter (MaterialTemplate.ush:4623,4636).
            "SeedWP": sc_seed,
            "InstantWind": sc_wind,
            "CeilMaskTex": _make_ceil_obj(gsc),
            "MinX": gsc.mpc(mpc_puddle, "PuddleMinXCm"),
            "MinY": gsc.mpc(mpc_puddle, "PuddleMinYCm"),
            "SizeX": gsc.mpc(mpc_puddle, "PuddleSizeXCm"),
            "SizeY": gsc.mpc(mpc_puddle, "PuddleSizeYCm"),
            "BaseOpacity": gsc.scalar("BaseOpacity", 0.56),
            "DripOpacity": gsc.scalar("DripOpacity", 5.0),
            "FluxConserveExp": gsc.scalar("FluxConserveExp", 0.5),
            "DripShutterSec": gsc.scalar("DripShutterSec", 0.0125),
            "DripSkipFraction": gsc.scalar("DripSkipFraction", 0.20),
        },
    )
    sc_alpha = gsc.channels(sc_px, "r")
    sc_glint = gsc.channels(sc_px, "g")
    sc_tint = gsc.vector("RainTint", (0.56, 0.60, 0.66, 1.0))
    sc_em = gsc.custom(
        "ScooterRainEmissive",
        SCOOTER_RAIN_EMISSIVE_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "UV0": sc_uv0,
            "UV2": sc_uv2,
            "Glint": sc_glint,
            "DayNits": gsc.scalar("DayCatchlightNits", 1750.0),
            "NightNits": gsc.scalar("NightCatchlightNits", 1.35),
            "NightLights": sc_nl,
            "NightEmissiveScale": sc_ns,
            "AmbTint": gsc.vector("RainAmbientTint", (0.82, 0.88, 0.96, 1.0)),
            "BrakeAlpha": cpd_brk,
            "HeadlightAlpha": cpd_hdl,
        },
    )
    sc_n = gsc.custom("ScooterRainScatterN", SCATTER_NORMAL_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT3, {"WP": sc_wp, "CamPos": sc_cam})
    sc_df = gsc.node(unreal.MaterialExpressionDepthFade, -420)
    MEL.connect_material_expressions(gsc.constant(2.5), "", sc_df, "FadeDistance")
    sc_op = gsc.mul(gsc.mul(sc_alpha, gsc.lerp(gsc.scalar("DayOpacityBoost", 1.45), gsc.constant(1.0), sc_nl)), sc_df)

    gsc.out(sc_tint, unreal.MaterialProperty.MP_BASE_COLOR)
    gsc.out(gsc.mul(sc_tint, gsc.constant(0.85)), unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    gsc.out(gsc.scalar("WaterRoughness", 0.52), unreal.MaterialProperty.MP_ROUGHNESS)
    gsc.out(gsc.scalar("WaterSpecular", 0.08), unreal.MaterialProperty.MP_SPECULAR)
    gsc.out(sc_n, unreal.MaterialProperty.MP_NORMAL)
    gsc.out(sc_em, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    gsc.out(sc_op, unreal.MaterialProperty.MP_OPACITY)
    gsc.out(sc_wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    gsc.finish()
    s6 = MEL.get_statistics(m_sc)
    stats_out["M_ScooterRainBeads"] = {"ps": int(s6.num_pixel_shader_instructions), "vs": int(s6.num_vertex_shader_instructions)}
    mi_sc = _get_or_create_mi("MI_ScooterRainBeads", WEATHER_FOLDER, m_sc)
    MEL.update_material_instance(mi_sc)
    EAL.save_loaded_asset(mi_sc, False)

    # ------------------------------------------------------------------
    # 5. M_StreetFixtureRain (Bespoke Streetlamp / Signal / Bin / Parasol Rim Beads & Cap Sparks)
    # ------------------------------------------------------------------
    m_fx = _get_or_create_mat("M_StreetFixtureRain", WEATHER_FOLDER)
    _configure_liquid_glass_lit(m_fx)
    m_fx.set_editor_property("enable_responsive_aa", True)  # tiny fast drops otherwise leave TSR history trails
    gfx = MatGraph(m_fx)
    fx_seed = gfx.node(
        unreal.MaterialExpressionWorldPosition,
        -1350,
        world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    fx_wp = gfx.node(unreal.MaterialExpressionWorldPosition, -1350)
    fx_cam = gfx.node(unreal.MaterialExpressionCameraPositionWS, -1350)
    fx_time = gfx.node(unreal.MaterialExpressionTime, -1350)
    fx_uv0, fx_uv1, fx_uv2, fx_uv3 = gfx.uv(0), gfx.uv(1), gfx.uv(2), gfx.uv(3)
    fx_rain = gfx.mpc(mpc_weather, "RainIntensity")
    fx_wind = gfx.mpc(mpc_wind, "InstantWind")
    fx_clock = gfx.mpc(mpc_wind, "DripClock")

    fx_common = {
        "SeedWP": fx_seed,
        "CamPos": fx_cam,
        "UV0": fx_uv0,
        "UV1": fx_uv1,
        "UV2": fx_uv2,
        "UV3": fx_uv3,
        "RainIntensity": fx_rain,
        "InstantWind": fx_wind,
        "DripClock": fx_clock,
        "MinPixels": gfx.scalar("MinPixels", 2.0),
        "DripVt": gfx.scalar("DripVt", 9.14),
        "FixtureDropMm": gfx.scalar("FixtureDropMm", 5.0),
        "BeadMaxMm": gfx.scalar("BeadMaxMm", 5.5),
        "FlashSizeCm": gfx.scalar("FlashSizeCm", 3.0),
    }
    fx_wpo = gfx.custom(
        "FixtureRainWPO",
        FIXTURE_RAIN_WPO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        fx_common,
    )
    fx_px = gfx.custom(
        "FixtureRainPixel",
        FIXTURE_RAIN_PIXEL_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT2,
        {
            **fx_common,
            "WP": fx_wp,
            "Time": fx_time,
            "BaseOpacity": gfx.scalar("BaseOpacity", 0.78),
            "ImpactLifeFrac": gfx.scalar("ImpactLifeFrac", 0.30),
            "DripOpacity": gfx.scalar("DripOpacity", 8.0),
            "FluxConserveExp": gfx.scalar("FluxConserveExp", 0.5),
            "DripShutterSec": gfx.scalar("DripShutterSec", 0.0125),
            "DripSkipFraction": gfx.scalar("DripSkipFraction", 0.20),
            "FlashDurSec": gfx.scalar("FlashDurSec", 0.07),
            "LampFallCm": gfx.scalar("LampFallCm", 140.0),
            "LampFallFloor": gfx.scalar("LampFallFloor", 0.25),
        },
    )
    fx_alpha = gfx.channels(fx_px, "r")
    fx_glint = gfx.channels(fx_px, "g")
    fx_albedo = gfx.custom(
        "FixtureRainSoftBulbAlbedo",
        FIXTURE_RAIN_ALBEDO_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "UV2": fx_uv2,
            "Glint": fx_glint,
            "RainTint": gfx.vector("RainTint", (0.58, 0.62, 0.68, 1.0)),
        },
    )
    fx_nl = gfx.mpc(mpc_weather, "NightLights")
    fx_ns = gfx.mpc(mpc_weather, "NightEmissiveScale")
    fx_em_nits = gfx.custom(
        "FixtureRainAmbientNits",
        "float nScale = max(NightEmissiveScale / 0.35, 0.30); "
        "float lampRimWarmth = lerp(1.0, 2.2, smoothstep(0.55, 0.92, saturate(UV2.y)) * saturate(NightLights)); "
        "return lerp(DayNits, NightNits * nScale * lampRimWarmth, saturate(NightLights)) * saturate(Glint);",
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
        {
            "DayNits": gfx.scalar("DayCatchlightNits", 1920.0),
            "NightNits": gfx.scalar("NightCatchlightNits", 60.0),
            "NightLights": fx_nl,
            "NightEmissiveScale": fx_ns,
            "UV2": fx_uv2,
            "Glint": fx_glint,
        },
    )
    fx_amb_col = gfx.lerp(
        gfx.vector("RainAmbientTint", (0.82, 0.88, 0.96, 1.0)),
        gfx.vector("LampHoodWarmTint", (1.00, 0.88, 0.68, 1.0)),
        gfx.channels(fx_uv2, "g"),
    )
    fx_em = gfx.mul(fx_amb_col, fx_em_nits)
    fx_n = gfx.custom("FixtureRainScatterN", SCATTER_NORMAL_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT3, {"WP": fx_wp, "CamPos": fx_cam})
    fx_df = gfx.node(unreal.MaterialExpressionDepthFade, -420)
    MEL.connect_material_expressions(gfx.constant(6.0), "", fx_df, "FadeDistance")
    fx_op = gfx.mul(gfx.mul(fx_alpha, gfx.lerp(gfx.scalar("DayOpacityBoost", 1.45), gfx.constant(1.0), fx_nl)), fx_df)

    gfx.out(fx_albedo, unreal.MaterialProperty.MP_BASE_COLOR)
    gfx.out(gfx.mul(fx_albedo, gfx.constant(0.85)), unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    gfx.out(gfx.scalar("WaterRoughness", 0.56), unreal.MaterialProperty.MP_ROUGHNESS)
    gfx.out(gfx.scalar("WaterSpecular", 0.06), unreal.MaterialProperty.MP_SPECULAR)
    gfx.out(fx_n, unreal.MaterialProperty.MP_NORMAL)
    gfx.out(fx_em, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    gfx.out(fx_op, unreal.MaterialProperty.MP_OPACITY)
    gfx.out(fx_wpo, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    gfx.finish()
    s7 = MEL.get_statistics(m_fx)
    stats_out["M_StreetFixtureRain"] = {"ps": int(s7.num_pixel_shader_instructions), "vs": int(s7.num_vertex_shader_instructions)}
    mi_fx = _get_or_create_mi("MI_StreetFixtureRain", WEATHER_FOLDER, m_fx)
    MEL.update_material_instance(mi_fx)
    EAL.save_loaded_asset(mi_fx, False)

    return {
        "stats": stats_out,
        "instances": {
            **field_mis,
            "drip": mi_drip.get_path_name(),
            "splash": mi_spl.get_path_name(),
            "scooter_beads": mi_sc.get_path_name(),
            "fixture_rain": mi_fx.get_path_name(),
        },
    }


def _import_rain_mesh(fbx_path: Path, asset_name: str, material_path: str):
    _require(fbx_path.is_file(), f"Missing FBX: {fbx_path}")
    _ensure_dir(WEATHER_FOLDER)

    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_textures = False
    options.import_materials = False
    options.import_as_skeletal = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    sdata = options.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.build_nanite = False
    sdata.remove_degenerates = False
    # Rain meshes carry per-emitter data in UV0..UV3; a generated lightmap channel must not land on (or shift) them.
    sdata.generate_lightmap_u_vs = False

    task = unreal.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = WEATHER_FOLDER
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    sm_path = f"{WEATHER_FOLDER}/{asset_name}"
    sm = unreal.load_asset(sm_path)
    _require(isinstance(sm, unreal.StaticMesh), f"Failed to import StaticMesh {sm_path}")
    ns = sm.get_editor_property("nanite_settings")
    if ns is not None and ns.get_editor_property("enabled"):
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    # Full-precision (32-bit) UVs: fall heights up to ~12 m, offsets and rate multipliers are baked in UVs.
    sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    bs = sm_sub.get_lod_build_settings(sm, 0)
    if (not bs.get_editor_property("use_full_precision_u_vs")) or bs.get_editor_property("generate_lightmap_u_vs") \
            or bs.get_editor_property("remove_degenerates"):
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("remove_degenerates", False)
        sm_sub.set_lod_build_settings(sm, 0, bs)
    needs_uv3 = asset_name.startswith("SM_ScooterRain") or asset_name.endswith("_FixtureRain")
    n_uv = sm_sub.get_num_uv_channels(sm, 0)
    _require(n_uv >= 4 or not needs_uv3, f"{sm_path}: expected >= 4 UV channels, got {n_uv}")
    mat = unreal.load_asset(material_path)
    _require(mat is not None, f"Missing material {material_path}")
    sm.set_material(0, mat)
    _require(EAL.save_loaded_asset(sm, False), f"Failed to save {sm_path}")
    return sm


def _ensure_rain_actor(label: str, mesh: unreal.StaticMesh, material_path: str, sort_priority: int = 0):
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = None
    for a in ea.get_all_level_actors():
        if a.get_actor_label() == label:
            actor = a
            break
    if actor is None:
        actor = ea.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0.0, 0.0, 0.0))
        actor.set_actor_label(label)
    actor.modify()
    actor.set_actor_location_and_rotation(unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0), False, True)
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    actor.set_editor_property("is_spatially_loaded", False)
    actor.set_editor_property("tags", [unreal.Name(RAIN_TAG)])

    smc = actor.static_mesh_component
    smc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    smc.set_static_mesh(mesh)
    mat = unreal.load_asset(material_path)
    smc.set_material(0, mat)
    smc.set_collision_profile_name("NoCollision")
    smc.set_editor_property("cast_shadow", False)
    smc.set_editor_property("affect_distance_field_lighting", False)
    smc.set_editor_property("affect_dynamic_indirect_lighting", False)
    smc.set_editor_property("visible_in_ray_tracing", False)
    smc.set_editor_property("translucency_sort_priority", sort_priority)
    smc.set_editor_property("bounds_scale", 2.0)
    return {"label": label, "mesh": mesh.get_path_name(), "material": material_path, "sort_priority": sort_priority}


# Street-lamp and street-furniture drips are off: the drip points did not line up with the lamp heads
# (user review 2026-11-30). The mesh and material stay; fix the drip points in make_rain_meshes.py before
# turning this back on.
ENABLE_FIXTURE_RAIN = False


def _remove_rain_actor(label: str) -> int:
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in sub.get_all_level_actors():
        if actor.get_actor_label() == label:
            sub.destroy_actor(actor)
            removed += 1
    return removed


def deploy_rain_fx(district: str = "wulin") -> dict:
    mat_res = build_rain_materials()

    specs = [
        ("weather_rain_field_vista",  EXPORT_DIR / "SM_RainField_Vista.fbx",      "SM_RainField_Vista",      f"{WEATHER_FOLDER}/MI_RainField_Vista",  1),
        ("weather_rain_field_street", EXPORT_DIR / "SM_RainField_Street.fbx",     "SM_RainField_Street",     f"{WEATHER_FOLDER}/MI_RainField_Street", 2),
        ("weather_rain_field_close",  EXPORT_DIR / "SM_RainField_Close.fbx",      "SM_RainField_Close",      f"{WEATHER_FOLDER}/MI_RainField_Close",  3),
        ("weather_rain_splashes",     EXPORT_DIR / "SM_RainGroundSplashes.fbx",   "SM_RainGroundSplashes",   f"{WEATHER_FOLDER}/MI_RainGroundSplash", 4),
        ("weather_eaves_drips",       EXPORT_DIR / f"SM_{district.capitalize()}_EavesDrips.fbx", f"SM_{district.capitalize()}_EavesDrips", f"{WEATHER_FOLDER}/MI_RainEavesDrip", 5),
        ("weather_fixture_rain",      EXPORT_DIR / f"SM_{district.capitalize()}_FixtureRain.fbx", f"SM_{district.capitalize()}_FixtureRain", f"{WEATHER_FOLDER}/MI_StreetFixtureRain", 5),
    ]

    actors = []
    for label, fbx, sm_name, mi_path, sort_p in specs:
        if label == "weather_fixture_rain" and not ENABLE_FIXTURE_RAIN:
            _remove_rain_actor(label)
            continue
        sm = _import_rain_mesh(fbx, sm_name, mi_path)
        actors.append(_ensure_rain_actor(label, sm, mi_path, sort_priority=sort_p))

    scooter_meshes = []
    for fbx_name, sm_name in (
        ("SM_ScooterRain_Sprung.fbx", "SM_ScooterRain_Sprung"),
        ("SM_ScooterRain_Steer.fbx", "SM_ScooterRain_Steer"),
    ):
        sm_sc = _import_rain_mesh(EXPORT_DIR / fbx_name, sm_name, f"{WEATHER_FOLDER}/MI_ScooterRainBeads")
        scooter_meshes.append(sm_sc.get_path_name())

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    return {
        "materials": mat_res,
        "actors": actors,
        "scooter_meshes": scooter_meshes,
    }


if __name__ == "__main__":
    RESULT = deploy_rain_fx("wulin")
