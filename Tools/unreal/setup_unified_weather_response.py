"""CAL-02 Unified World Weather Response Builder & Orchestrator.

Upgrades every remaining non-compliant master material family across the entire world so ALL
surfaces respond cohesively to MPC_Weather + 3D height-aware RainExposure + Unified InstantWind:
  1. Architecture masters   (build_arch_materials.py: M_Arch_PBRSurface/TexturedPBR/GlassClean/InteriorRoom/FixtureGlow)
  2. Blockout building      (build_weather_materials.py: M_BlkBuilding wet wall darkening + windward glass streaks)
  3. Urban structures       (M_StructureOpaque [82 slots] & M_StructureGlazing [7 slots])
  4. EQuadDetail finishes   (M_WF_Surface, M_WF_Glass, M_WF_HallProjection)
  5. Street props & foliage (M_Prop_WeatherSurface & M_Prop_WeatherFoliage -> replaces all 185 FBXLegacyPhong slots + 17 stray mats)
  6. Self-contained PVE veg (build_pve_vegetation.py: M_PVE_WeatherFoliage cloned from plugin + M_PVE_FlowerBlossom)

Run inside Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\setup_unified_weather_response.py", run_name="__main__")["RESULT"]
"""

import colorsys
import json
import runpy
import sys
from pathlib import Path

import unreal

THIS_DIR = Path(__file__).resolve().parent
REPO = THIS_DIR.parents[1]
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import weather_shader_contract as WSC

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType

STRUCT_MAT_DIR = "/Game/USC/Assets/structures/Materials"
WF_MAT_DIR = "/Game/USC/Materials/EQuadDetail"
PROP_MAT_DIR = "/Game/USC/Materials/Props"


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_reset_mat(folder: str, name: str) -> unreal.Material:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Could not create/load {path}")
    return mat


def _scalar(mat, x, y, name, val):
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", float(val))
    return n


def _vector(mat, x, y, name, rgb):
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", unreal.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return n


def _mpc(mat, x, y, mpc_asset, param_name):
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, x, y)
    n.set_editor_property("collection", mpc_asset)
    n.set_editor_property("parameter_name", param_name)
    return n


def _custom(mat, x, y, desc, code, out_type, bindings: dict):
    n = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, x, y)
    n.set_editor_property("description", desc)
    n.set_editor_property("output_type", out_type)
    n.set_editor_property("code", code.strip())
    WSC._make_custom_inputs(n, list(bindings.keys()))
    for k, src in bindings.items():
        _require(MEL.connect_material_expressions(src, "", n, k), f"Connect failed {desc}.{k}")
    return n


# ---------------------------------------------------------------------------
# 1. URBAN STRUCTURES (M_StructureOpaque [82 slots] & M_StructureGlazing [7 slots])
# ---------------------------------------------------------------------------
def upgrade_structure_masters(assets: dict) -> dict:
    """Upgrade M_StructureOpaque & M_StructureGlazing in place (100% parameter-compatible)."""
    # A. M_StructureOpaque (preserves SurfaceColor, Roughness, Metallic)
    mat_op = _get_or_reset_mat(STRUCT_MAT_DIR, "M_StructureOpaque")
    mat_op.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat_op.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat_op.set_editor_property("two_sided", False)
    MEL.set_material_usage(mat_op, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    MEL.set_material_usage(mat_op, unreal.MaterialUsage.MATUSAGE_NANITE)

    wp = MEL.create_material_expression(mat_op, unreal.MaterialExpressionWorldPosition, -1400, 0)
    n_ws = MEL.create_material_expression(mat_op, unreal.MaterialExpressionVertexNormalWS, -1400, 80)
    wet_mpc = _mpc(mat_op, -1400, 160, assets["mpc_weather"], "Wetness")
    surf_col = _vector(mat_op, -1400, -240, "SurfaceColor", (0.35, 0.36, 0.35))
    rough = _scalar(mat_op, -1400, -140, "Roughness", 0.65)
    metal = _scalar(mat_op, -1400, -60, "Metallic", 0.0)
    porosity = _scalar(mat_op, -1400, 260, "Porosity", 0.58)
    wet_resp = _scalar(mat_op, -1400, 340, "WetResponse", 0.90)
    use_shelter = _scalar(mat_op, -1400, 420, "UseShelterMask", 1.0)

    weather_exp, _ = WSC.add_unified_weather_exposure_node(
        mat_op, -900, 160, wp, n_ws, wet_mpc, wet_resp, use_shelter, assets
    )

    bc = _custom(
        mat_op, -340, -160, "StructWetBaseColor",
        """
float3 p = WP * 0.0085;
float g = sin(p.x * 1.9 + p.z * 1.3) * cos(p.y * 2.1 - p.z * 0.9);
float micro = 1.0 + 0.032 * g;
float w = saturate(WeatherExp.x);
float dielecPor = saturate(Porosity) * (1.0 - saturate(Metallic) * 0.85);
float darkMul = lerp(1.0, lerp(0.88, 0.54, dielecPor), w);
return SurfaceColor.rgb * micro * darkMul;
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "SurfaceColor": surf_col, "Metallic": metal, "Porosity": porosity, "WeatherExp": weather_exp},
    )
    rg = _custom(
        mat_op, -340, 20, "StructWetRoughness",
        """
float3 p = WP * 0.011;
float g = sin(p.x * 2.7 - p.y * 2.3) * cos(p.z * 2.1 + p.x * 1.1);
float rDry = clamp(Roughness + 0.035 * g, 0.08, 0.96);
float w = saturate(WeatherExp.x);
float rWet = max(0.055, rDry * lerp(1.0, lerp(0.32, 0.42, saturate(Metallic)), w));
return rWet;
""",
        TYPES.CMOT_FLOAT1,
        {"WP": wp, "Roughness": rough, "Metallic": metal, "WeatherExp": weather_exp},
    )

    MEL.connect_material_property(bc, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(metal, "", MP.MP_METALLIC)
    MEL.connect_material_property(rg, "", MP.MP_ROUGHNESS)
    MEL.layout_material_expressions(mat_op)
    st_op = WSC.assert_material_compiled(mat_op, "M_StructureOpaque")
    _require(EAL.save_loaded_asset(mat_op, False), "Failed to save M_StructureOpaque")

    # B. M_StructureGlazing (preserves SurfaceColor, Roughness, Metallic, GlassOpacity)
    mat_gl = _get_or_reset_mat(STRUCT_MAT_DIR, "M_StructureGlazing")
    mat_gl.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat_gl.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat_gl.set_editor_property("two_sided", True)
    mat_gl.set_editor_property(
        "translucency_lighting_mode",
        unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
    )
    MEL.set_material_usage(mat_gl, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

    wp_g = MEL.create_material_expression(mat_gl, unreal.MaterialExpressionWorldPosition, -1400, 0)
    n_g = MEL.create_material_expression(mat_gl, unreal.MaterialExpressionVertexNormalWS, -1400, 80)
    v_g = MEL.create_material_expression(mat_gl, unreal.MaterialExpressionCameraVectorWS, -1400, 160)
    t_g = MEL.create_material_expression(mat_gl, unreal.MaterialExpressionTime, -1400, 240)
    wet_g = _mpc(mat_gl, -1400, 320, assets["mpc_weather"], "Wetness")
    rain_g = _mpc(mat_gl, -1400, 400, assets["mpc_weather"], "RainIntensity")

    col_g = _vector(mat_gl, -1400, -240, "SurfaceColor", (0.08, 0.12, 0.14))
    rough_g = _scalar(mat_gl, -1400, -140, "Roughness", 0.08)
    metal_g = _scalar(mat_gl, -1400, -60, "Metallic", 0.04)
    op_g = _scalar(mat_gl, -1400, 480, "GlassOpacity", 0.24)
    wet_resp_g = _scalar(mat_gl, -1400, 560, "WetResponse", 0.82)
    use_sh_g = _scalar(mat_gl, -1400, 640, "UseShelterMask", 1.0)

    wexp_g, _ = WSC.add_unified_weather_exposure_node(
        mat_gl, -900, 260, wp_g, n_g, wet_g, wet_resp_g, use_sh_g, assets
    )
    rg_g = _custom(
        mat_gl, -340, -40, "StructGlassWetRough",
        "return max(0.02, Roughness * lerp(1.0, 0.36, saturate(WeatherExp.x)));",
        TYPES.CMOT_FLOAT1,
        {"Roughness": rough_g, "WeatherExp": wexp_g},
    )
    op_fres = _custom(
        mat_gl, -340, 80, "StructGlassFresnelOpacity",
        """
float ndv = saturate(abs(dot(normalize(N), normalize(V))));
float fres = pow(1.0 - ndv, 4.0);
return saturate(lerp(GlassOpacity, min(0.55, GlassOpacity + 0.24), fres));
""",
        TYPES.CMOT_FLOAT1,
        {"N": n_g, "V": v_g, "GlassOpacity": op_g},
    )
    norm_g = _custom(
        mat_gl, -340, 220, "StructGlassRainNormal",
        """
float3 Nw = normalize(N);
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
float su = dot(WP * 0.01, Tw) * 14.0;
float sv = WP.z * 0.01 * 3.8 + Time * lerp(0.95, 1.85, WeatherExp.z);
float streak = sin(su + sin(sv * 1.6) * 0.6) * smoothstep(0.32, 0.95, sin(sv * 2.3 + floor(su) * 3.7));
float rainAmp = saturate(RainIntensity) * 0.022 * saturate(WeatherExp.y);
return normalize(float3(streak * rainAmp, 0.0, 1.0));
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp_g, "N": n_g, "Time": t_g, "RainIntensity": rain_g, "WeatherExp": wexp_g},
    )

    MEL.connect_material_property(col_g, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(metal_g, "", MP.MP_METALLIC)
    MEL.connect_material_property(rg_g, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(op_fres, "", MP.MP_OPACITY)
    MEL.connect_material_property(norm_g, "", MP.MP_NORMAL)
    MEL.layout_material_expressions(mat_gl)
    st_gl = WSC.assert_material_compiled(mat_gl, "M_StructureGlazing")
    _require(EAL.save_loaded_asset(mat_gl, False), "Failed to save M_StructureGlazing")

    return {"M_StructureOpaque": st_op, "M_StructureGlazing": st_gl}


# ---------------------------------------------------------------------------
# 2. EQUAD DETAIL MASTERS (M_WF_Surface, M_WF_Glass, M_WF_HallProjection)
# ---------------------------------------------------------------------------
def _rebuild_wf_surface_like(name: str, is_glass: bool, assets: dict) -> dict:
    mat = _get_or_reset_mat(WF_MAT_DIR, name)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT if is_glass else unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    if is_glass:
        mat.set_editor_property(
            "translucency_lighting_mode",
            unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
        )
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    if not is_glass:
        MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_NANITE)

    wp = MEL.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1450, 0)
    n_ws = MEL.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1450, 80)
    t_node = MEL.create_material_expression(mat, unreal.MaterialExpressionTime, -1450, 160)
    wet_mpc = _mpc(mat, -1450, 240, assets["mpc_weather"], "Wetness")
    rain_mpc = _mpc(mat, -1450, 320, assets["mpc_weather"], "RainIntensity")
    nl_mpc = _mpc(mat, -1450, 400, assets["mpc_weather"], "NightLights")

    tint = _vector(mat, -1450, -320, "Tint", (0.5, 0.5, 0.5))
    light_tint = _vector(mat, -1450, -220, "LightTint", (1.0, 0.85, 0.65))
    rough = _scalar(mat, -1450, -120, "Rough", 0.5)
    metal = _scalar(mat, -1450, -40, "Metal", 0.0)
    day_n = _scalar(mat, -1450, 480, "DayNits", 0.0)
    night_n = _scalar(mat, -1450, 560, "NightNits", 0.0)
    rain_n = _scalar(mat, -1450, 640, "RainNits", 0.0)
    tile_u = _scalar(mat, -1450, 720, "TileU", 1.0)
    tile_v = _scalar(mat, -1450, 800, "TileV", 1.0)
    pattern = _scalar(mat, -1450, 880, "Pattern", 0.0)
    opacity = _scalar(mat, -1450, 960, "Opacity", 0.28)
    _scalar(mat, -1450, 1040, "ProgramPhase", 0.0)  # preserve param slot compatibility
    wet_resp = _scalar(mat, -1450, 1120, "WetResponse", 0.85)
    use_sh = _scalar(mat, -1450, 1200, "UseShelterMask", 1.0)

    weather_exp, _ = WSC.add_unified_weather_exposure_node(
        mat, -920, 240, wp, n_ws, wet_mpc, wet_resp, use_sh, assets
    )

    bc = _custom(
        mat, -340, -180, "WFSurfaceBaseColor",
        """
float3 P = WP * 0.01;
float3 an = abs(normalize(N));
float2 uv = (an.z > 0.65) ? P.xy : (an.x > an.y ? P.yz : P.xz);
float2 cell = uv / max(float2(TileU, TileV), 0.07);
cell.x += 0.5 * fmod(abs(floor(cell.y)), 2.0);
float2 D = min(frac(cell), 1.0 - frac(cell)) * float2(TileU, TileV);
float joint = smoothstep(0.001, 0.007, min(D.x, D.y));
float noise = frac(sin(dot(floor(cell), float2(21.771, 97.69))) * 4375.123);
float pat = lerp(1.0, (0.94 + 0.085 * noise) * lerp(0.70, 1.0, joint), step(0.5, Pattern) * (1.0 - step(1.5, Pattern)));
float vein = abs(sin(uv.x * 0.94 + uv.y * 2.6 + 1.44 * sin(uv.y * 1.7 + uv.x * 0.43) + 0.22 * sin(uv.x * 6.0 - uv.y * 3.0)));
pat *= 1.0 - step(1.5, Pattern) * (1.0 - smoothstep(0.012, 0.075, vein)) * 0.12;
float w = saturate(WeatherExp.x);
float wetDark = lerp(1.0, lerp(0.88, 0.66, 1.0 - saturate(Metal)), w);
return Tint.rgb * pat * wetDark;
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "N": n_ws, "Tint": tint, "TileU": tile_u, "TileV": tile_v, "Pattern": pattern, "Metal": metal, "WeatherExp": weather_exp},
    )
    rg = _custom(
        mat, -340, 20, "WFSurfaceRoughness",
        "return max(0.045, Rough * lerp(1.0, 0.44, saturate(WeatherExp.x)));",
        TYPES.CMOT_FLOAT1,
        {"Rough": rough, "WeatherExp": weather_exp},
    )
    em = _custom(
        mat, -340, 160, "WFSurfaceEmissive",
        """
float w = saturate(Wetness);
float nl = smoothstep(0.05, 0.85, saturate(NightLights));
float dayI = lerp(DayNits, DayNits * 0.32, w);
float nightI = lerp(NightNits, RainNits, w);
float I = lerp(dayI, nightI, nl);
return LightTint.rgb * I;
""",
        TYPES.CMOT_FLOAT3,
        {"LightTint": light_tint, "DayNits": day_n, "NightNits": night_n, "RainNits": rain_n, "Wetness": wet_mpc, "NightLights": nl_mpc},
    )

    MEL.connect_material_property(bc, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(metal, "", MP.MP_METALLIC)
    MEL.connect_material_property(rg, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(em, "", MP.MP_EMISSIVE_COLOR)
    if is_glass:
        MEL.connect_material_property(opacity, "", MP.MP_OPACITY)
        norm_g = _custom(
            mat, -340, 320, "WFGlassRainNormal",
            """
float3 Nw = normalize(N);
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
float su = dot(WP * 0.01, Tw) * 14.0;
float sv = WP.z * 0.01 * 3.8 + Time * lerp(0.95, 1.85, WeatherExp.z);
float streak = sin(su + sin(sv * 1.6) * 0.6) * smoothstep(0.32, 0.95, sin(sv * 2.3 + floor(su) * 3.7));
float rainAmp = saturate(RainIntensity) * 0.020 * saturate(WeatherExp.y);
return normalize(float3(streak * rainAmp, 0.0, 1.0));
""",
            TYPES.CMOT_FLOAT3,
            {"WP": wp, "N": n_ws, "Time": t_node, "RainIntensity": rain_mpc, "WeatherExp": weather_exp},
        )
        MEL.connect_material_property(norm_g, "", MP.MP_NORMAL)

    MEL.layout_material_expressions(mat)
    st = WSC.assert_material_compiled(mat, name)
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {name}")
    return st


def upgrade_equaddetail_masters(assets: dict) -> dict:
    st_surf = _rebuild_wf_surface_like("M_WF_Surface", False, assets)
    st_glass = _rebuild_wf_surface_like("M_WF_Glass", True, assets)

    # Upgrade M_WF_HallProjection: gate festival projection by MPC_Weather.NightLights * NightEmissiveScale + Wetness!
    mat_hp = _get_or_reset_mat(WF_MAT_DIR, "M_WF_HallProjection")
    mat_hp.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat_hp.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    MEL.set_material_usage(mat_hp, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

    wp = MEL.create_material_expression(mat_hp, unreal.MaterialExpressionWorldPosition, -1400, 0)
    n_ws = MEL.create_material_expression(mat_hp, unreal.MaterialExpressionVertexNormalWS, -1400, 80)
    wet_mpc = _mpc(mat_hp, -1400, 160, assets["mpc_weather"], "Wetness")
    nl_mpc = _mpc(mat_hp, -1400, 240, assets["mpc_weather"], "NightLights")
    ns_mpc = _mpc(mat_hp, -1400, 320, assets["mpc_weather"], "NightEmissiveScale")
    fest = _scalar(mat_hp, -1400, 400, "Festival", 0.0)
    wet_resp = _scalar(mat_hp, -1400, 480, "WetResponse", 0.75)
    use_sh = _scalar(mat_hp, -1400, 560, "UseShelterMask", 1.0)

    wexp, _ = WSC.add_unified_weather_exposure_node(
        mat_hp, -880, 180, wp, n_ws, wet_mpc, wet_resp, use_sh, assets
    )
    bc = _custom(
        mat_hp, -320, -140, "HallProjBase",
        "return float3(0.115, 0.15, 0.17) * lerp(1.0, 0.78, saturate(WeatherExp.x));",
        TYPES.CMOT_FLOAT3,
        {"WeatherExp": wexp},
    )
    met = MEL.create_material_expression(mat_hp, unreal.MaterialExpressionConstant, -320, -40)
    met.set_editor_property("r", 0.53)
    rg = _custom(
        mat_hp, -320, 40, "HallProjRough",
        "return max(0.06, 0.22 * lerp(1.0, 0.45, saturate(WeatherExp.x)));",
        TYPES.CMOT_FLOAT1,
        {"WeatherExp": wexp},
    )
    em = _custom(
        mat_hp, -320, 160, "HallProjEmissive",
        """
float3 p = WP * 0.01;
float v = 0.5 + 0.5 * sin(p.x * 0.39 + p.z * 0.57 + 2.1 * cos(p.z * 0.67));
float nl = smoothstep(0.08, 0.85, saturate(NightLights)) * max(NightEmissiveScale, 0.05);
return Festival * nl * 52.0 * lerp(float3(0.63, 0.095, 0.087), float3(0.16, 0.37, 0.84), smoothstep(0.18, 0.82, v));
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "Festival": fest, "NightLights": nl_mpc, "NightEmissiveScale": ns_mpc},
    )
    MEL.connect_material_property(bc, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(met, "", MP.MP_METALLIC)
    MEL.connect_material_property(rg, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(em, "", MP.MP_EMISSIVE_COLOR)
    MEL.layout_material_expressions(mat_hp)
    st_hp = WSC.assert_material_compiled(mat_hp, "M_WF_HallProjection")
    _require(EAL.save_loaded_asset(mat_hp, False), "Failed to save M_WF_HallProjection")

    return {"M_WF_Surface": st_surf, "M_WF_Glass": st_glass, "M_WF_HallProjection": st_hp}


# ---------------------------------------------------------------------------
# 3. STREET PROPS & TRANSITIONAL FOLIAGE MASTERS (replaces 185 FBX Phong slots!)
# ---------------------------------------------------------------------------
def build_prop_weather_masters(assets: dict | None = None) -> dict:
    """Create M_Prop_WeatherSurface and M_Prop_WeatherFoliage under /Game/USC/Materials/Props/."""
    assets = assets or WSC.load_weather_assets()

    # A. M_Prop_WeatherSurface (metal poles, bollards, benches, bus shelters, planter soil, stone, bark)
    mat_s = _get_or_reset_mat(PROP_MAT_DIR, "M_Prop_WeatherSurface")
    mat_s.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat_s.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat_s.set_editor_property("two_sided", False)
    MEL.set_material_usage(mat_s, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    MEL.set_material_usage(mat_s, unreal.MaterialUsage.MATUSAGE_NANITE)

    wp = MEL.create_material_expression(mat_s, unreal.MaterialExpressionWorldPosition, -1400, 0)
    n_ws = MEL.create_material_expression(mat_s, unreal.MaterialExpressionVertexNormalWS, -1400, 80)
    wet_mpc = _mpc(mat_s, -1400, 160, assets["mpc_weather"], "Wetness")

    base_col = _vector(mat_s, -1400, -240, "BaseColor", (0.30, 0.30, 0.30))
    rough = _scalar(mat_s, -1400, -140, "Roughness", 0.65)
    metal = _scalar(mat_s, -1400, -60, "Metallic", 0.0)
    porosity = _scalar(mat_s, -1400, 260, "Porosity", 0.55)
    wet_resp = _scalar(mat_s, -1400, 340, "WetResponse", 0.92)
    use_sh = _scalar(mat_s, -1400, 420, "UseShelterMask", 1.0)

    wexp, _ = WSC.add_unified_weather_exposure_node(
        mat_s, -880, 160, wp, n_ws, wet_mpc, wet_resp, use_sh, assets
    )
    bc = _custom(
        mat_s, -340, -140, "PropWetBaseColor",
        """
float3 p = WP * 0.025;
float micro = 1.0 + 0.038 * sin(p.x * 2.1 + p.z * 1.7) * cos(p.y * 2.3 - p.z * 1.1);
float w = saturate(WeatherExp.x);
float dielecPor = saturate(Porosity) * (1.0 - saturate(Metallic) * 0.88);
float darkMul = lerp(1.0, lerp(0.90, 0.46, dielecPor), w);
return BaseColor.rgb * micro * darkMul;
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp, "BaseColor": base_col, "Metallic": metal, "Porosity": porosity, "WeatherExp": wexp},
    )
    rg = _custom(
        mat_s, -340, 20, "PropWetRoughness",
        """
float3 p = WP * 0.032;
float g = sin(p.x * 3.1 - p.y * 2.7) * cos(p.z * 2.3 + p.x * 1.4);
float rDry = clamp(Roughness + 0.035 * g, 0.08, 0.96);
float w = saturate(WeatherExp.x);
float wetTarget = lerp(0.28, 0.58, saturate(Porosity) * step(0.85, Porosity));
return clamp(rDry * lerp(1.0, wetTarget, w), 0.06, 0.96);
""",
        TYPES.CMOT_FLOAT1,
        {"WP": wp, "Roughness": rough, "Porosity": porosity, "WeatherExp": wexp},
    )
    sp = _custom(
        mat_s, -340, 160, "PropWetSpecular",
        "return lerp(0.50, 0.68, saturate(WeatherExp.x) * (1.0 - saturate(Metallic)));",
        TYPES.CMOT_FLOAT1,
        {"Metallic": metal, "WeatherExp": wexp},
    )

    MEL.connect_material_property(bc, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(metal, "", MP.MP_METALLIC)
    MEL.connect_material_property(rg, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(sp, "", MP.MP_SPECULAR)
    MEL.layout_material_expressions(mat_s)
    st_s = WSC.assert_material_compiled(mat_s, "M_Prop_WeatherSurface")
    _require(EAL.save_loaded_asset(mat_s, False), "Failed to save M_Prop_WeatherSurface")

    # B. M_Prop_WeatherFoliage (transitional static-mesh tree canopies, hedges, shrubs, bamboo, turf)
    #    Couples BOTH MPC_Weather.Wetness + 3D RainExposure AND unified InstantWind directional WPO sway!
    mat_f = _get_or_reset_mat(PROP_MAT_DIR, "M_Prop_WeatherFoliage")
    mat_f.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    mat_f.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat_f.set_editor_property("two_sided", False)
    MEL.set_material_usage(mat_f, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    MEL.set_material_usage(mat_f, unreal.MaterialUsage.MATUSAGE_NANITE)

    wp_f = MEL.create_material_expression(mat_f, unreal.MaterialExpressionWorldPosition, -1450, 0)
    n_f = MEL.create_material_expression(mat_f, unreal.MaterialExpressionVertexNormalWS, -1450, 80)
    obj_pos = MEL.create_material_expression(mat_f, unreal.MaterialExpressionObjectPositionWS, -1450, 160)
    foliage_phase = _mpc(mat_f, -1450, 240, assets["mpc_puddle"], "FoliageWindPhase")
    wet_f = _mpc(mat_f, -1450, 320, assets["mpc_weather"], "Wetness")

    col_f = _vector(mat_f, -1450, -240, "BaseColor", (0.12, 0.22, 0.07))
    rough_f = _scalar(mat_f, -1450, -140, "Roughness", 0.54)
    wet_resp_f = _scalar(mat_f, -1450, 420, "WetResponse", 0.92)
    use_sh_f = _scalar(mat_f, -1450, 500, "UseShelterMask", 1.0)
    wind_w = _scalar(mat_f, -1450, 580, "WindWeight", 0.85)
    wind_h0 = _scalar(mat_f, -1450, 660, "WindBaseHeightCm", 180.0)
    wind_h1 = _scalar(mat_f, -1450, 740, "WindTopHeightCm", 680.0)

    wexp_f, inst_wind_f = WSC.add_unified_weather_exposure_node(
        mat_f, -900, 220, wp_f, n_f, wet_f, wet_resp_f, use_sh_f, assets
    )

    bc_f = _custom(
        mat_f, -340, -140, "FoliageWetBaseColor",
        """
float3 p = WP * 0.035;
float leafVar = 1.0 + 0.08 * sin(p.x * 2.9 + p.y * 2.1) * cos(p.z * 3.3 - p.x * 1.7);
float w = saturate(WeatherExp.x);
return BaseColor.rgb * leafVar * lerp(1.0, 0.78, w);
""",
        TYPES.CMOT_FLOAT3,
        {"WP": wp_f, "BaseColor": col_f, "WeatherExp": wexp_f},
    )
    rg_f = _custom(
        mat_f, -340, 20, "FoliageWetRoughness",
        "return clamp(lerp(Roughness, 0.16, saturate(WeatherExp.x)), 0.12, 0.92);",
        TYPES.CMOT_FLOAT1,
        {"Roughness": rough_f, "WeatherExp": wexp_f},
    )
    sp_f = _custom(
        mat_f, -340, 140, "FoliageWetSpecular",
        "return lerp(0.50, 0.74, saturate(WeatherExp.x));",
        TYPES.CMOT_FLOAT1,
        {"WeatherExp": wexp_f},
    )
    wpo_f = _custom(
        mat_f, -340, 280, "FoliageUnifiedWindWPO",
        """
float localH = max(0.0, WP.z - ObjPos.z);
float hMask = smoothstep(WindBaseHeightCm, max(WindBaseHeightCm + 25.0, WindTopHeightCm), localH);
float windSpd = length(InstantWind.xy);
float2 windDir = (windSpd > 0.12) ? (InstantWind.xy / windSpd) : float2(1.0, 0.0);
float instPhase = frac(sin(dot(floor(ObjPos.xy * 0.02), float2(127.1, 311.7))) * 43758.5453) * 6.28318;
float effSpd = min(windSpd, 18.0);
float lean = effSpd * 0.62;
// CPU-integrated FoliageWindPhase (integral (1.35 + effSpd * 0.14) dt) eliminates Time * f(t) phase reversal on gusts!
float gust = sin(WindPhase + instPhase + dot(WP.xy * 0.004, windDir)) * (0.45 + effSpd * 0.55);
float crossWave = cos(WindPhase * 1.45 + instPhase * 1.7 + WP.z * 0.015) * (0.18 + effSpd * 0.22);
float2 perpDir = float2(-windDir.y, windDir.x);
float wScale = hMask * saturate(WindWeight);
float2 dispXY = (windDir * (lean + gust) + perpDir * crossWave) * wScale;
float dispZ = -abs(lean) * 0.10 * wScale;
return float3(dispXY.x, dispXY.y, dispZ);
""",
        TYPES.CMOT_FLOAT3,
        {
            "WP": wp_f,
            "ObjPos": obj_pos,
            "WindPhase": foliage_phase,
            "InstantWind": inst_wind_f,
            "WindWeight": wind_w,
            "WindBaseHeightCm": wind_h0,
            "WindTopHeightCm": wind_h1,
        },
    )

    MEL.connect_material_property(bc_f, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rg_f, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(sp_f, "", MP.MP_SPECULAR)
    MEL.connect_material_property(wpo_f, "", MP.MP_WORLD_POSITION_OFFSET)
    MEL.layout_material_expressions(mat_f)
    st_f = WSC.assert_material_compiled(mat_f, "M_Prop_WeatherFoliage")
    _require(EAL.save_loaded_asset(mat_f, False), "Failed to save M_Prop_WeatherFoliage")

    return {
        "surface_mat": mat_s,
        "foliage_mat": mat_f,
        "stats": {"M_Prop_WeatherSurface": st_s, "M_Prop_WeatherFoliage": st_f},
    }


# ---------------------------------------------------------------------------
# 4. SEMANTIC PBR CLASSIFICATION FOR PROP / VEGETATION / STRAY SLOTS
# ---------------------------------------------------------------------------
def _clamp_pbr_rgb(rgb, lum_min: float = 0.028, lum_max: float = 0.74, sat_max: float = 0.80):
    """Preserve hue while clamping extreme raw-FBX albedo values into CAL-01 physical PBR bounds."""
    r, g, b = (max(0.0, float(c)) for c in rgb[:3])
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum < 1e-4:
        r, g, b = lum_min, lum_min, lum_min
    elif lum < lum_min:
        scale = lum_min / lum
        r, g, b = min(1.0, r * scale), min(1.0, g * scale), min(1.0, b * scale)
    elif lum > lum_max:
        scale = lum_max / lum
        r, g, b = r * scale, g * scale, b * scale

    # Perceptual sRGB saturation guard
    def _l2s(c):
        c = max(0.0, min(1.0, c))
        return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055

    def _s2l(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    sr, sg, sb = _l2s(r), _l2s(g), _l2s(b)
    h, s, v = colorsys.rgb_to_hsv(sr, sg, sb)
    if s > sat_max:
        sr, sg, sb = colorsys.hsv_to_rgb(h, sat_max, v)
        r, g, b = _s2l(sr), _s2l(sg), _s2l(sb)
    return (r, g, b)


def classify_prop_slot(asset_id: str, slot: dict) -> dict:
    """Return target master kind ('foliage'|'glazing'|'surface') and calibrated PBR params."""
    name = slot["name"]
    low = name.lower()
    rgba = slot.get("rgba", [0.35, 0.35, 0.35, 1.0])

    # 1. Clear glazing roofs on passages
    if "clearroof" in low or ("glass" in low and "opal" not in low):
        return {
            "kind": "glazing",
            "rgb": (float(rgba[0]), float(rgba[1]), float(rgba[2])),
            "roughness": 0.10,
            "metallic": 0.04,
            "opacity": 0.16,
        }

    # 2. Foliage / leaf / blossom / turf slots (transitional static vegetation -> M_Prop_WeatherFoliage)
    if any(k in low for k in ("foliage", "leaf", "blossom", "turf")) and "soil" not in low:
        is_flower = any(k in low for k in ("flower", "blossom", "rose", "pink"))
        is_turf = "turf" in low
        is_tree = asset_id.startswith(("prop_tree_", "veg_avenue_", "veg_ginkgo_", "veg_zelkova_", "veg_plaza_broadleaf", "veg_mall_multistem"))
        is_bamboo = "bamboo" in asset_id or "bamboo" in low
        if is_tree:
            wind_w, h0, h1 = 0.88, 190.0, 680.0
        elif is_bamboo:
            wind_w, h0, h1 = 0.95, 70.0, 320.0
        elif is_turf:
            wind_w, h0, h1 = 0.04, 5.0, 35.0
        else:
            wind_w, h0, h1 = 0.28, 18.0, 95.0
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.035, lum_max=0.72 if is_flower else 0.56, sat_max=0.86 if is_flower else 0.70)
        return {
            "kind": "foliage",
            "rgb": rgb,
            "roughness": 0.50 if not is_turf else 0.78,
            "wind_weight": wind_w,
            "wind_h0": h0,
            "wind_h1": h1,
        }

    # 3. Opaque prop surfaces (soil, stone, timber, bark, painted steel, metal, rubber, canvas, paint)
    if any(k in low for k in ("soil", "earth", "mineralground")):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.032, lum_max=0.22, sat_max=0.45)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.90, "metallic": 0.0, "porosity": 0.95}

    if any(k in low for k in ("bark", "trunk", "branch", "stem", "culm")):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.045, lum_max=0.52, sat_max=0.46)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.86, "metallic": 0.0, "porosity": 0.82}

    if any(k in low for k in ("stone", "granite", "plinth", "plantercase", "seat", "coping")) and "timber" not in low:
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.04, lum_max=0.66, sat_max=0.35)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.72, "metallic": 0.0, "porosity": 0.70}

    if any(k in low for k in ("slat", "timber", "wood")):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.045, lum_max=0.55, sat_max=0.60)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.62, "metallic": 0.0, "porosity": 0.65}

    if any(k in low for k in ("canvas",)):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.08, lum_max=0.72, sat_max=0.55)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.82, "metallic": 0.0, "porosity": 0.72}

    if any(k in low for k in ("rubber",)):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.028, lum_max=0.14, sat_max=0.25)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.78, "metallic": 0.0, "porosity": 0.25}

    if any(k in low for k in ("opalglass", "reflector")):
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.12, lum_max=0.74, sat_max=0.45)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.22, "metallic": 0.0, "porosity": 0.12}

    if any(k in low for k in ("brushed", "galvanized", "steel", "champagne", "silver", "metal", "iron", "rail", "pole", "rim", "pin", "ventblade")):
        is_painted = any(k in low for k in ("painted", "pole", "rail", "frame", "head", "foot", "shoe", "body", "shelter", "signal", "bin", "bollard"))
        if is_painted and not any(k in low for k in ("brushed", "galvanized", "champagne", "silver", "binsteel")):
            rgb = _clamp_pbr_rgb(rgba, lum_min=0.030, lum_max=0.72, sat_max=0.78)
            return {"kind": "surface", "rgb": rgb, "roughness": 0.36, "metallic": 0.35, "porosity": 0.14}
        rgb = _clamp_pbr_rgb(rgba, lum_min=0.06, lum_max=0.78, sat_max=0.45)
        return {"kind": "surface", "rgb": rgb, "roughness": 0.30, "metallic": 0.82, "porosity": 0.08}

    # Painted signage panels, bollard bands, road paint, vent shadows, misc street hardware
    rgb = _clamp_pbr_rgb(rgba, lum_min=0.030, lum_max=0.74, sat_max=0.80)
    return {"kind": "surface", "rgb": rgb, "roughness": 0.44, "metallic": 0.12, "porosity": 0.22}


def get_or_create_prop_weather_mi(asset_id: str, slot: dict, surface_mat, foliage_mat, glazing_mat):
    """Create/update calibrated weather-aware MI under /Game/USC/Materials/Props/MI_Prop_<asset_id>_<slot>."""
    _ensure_dir(PROP_MAT_DIR)
    spec = classify_prop_slot(asset_id, slot)
    mi_name = f"MI_Prop_{asset_id}_{slot['name']}"
    mi_path = f"{PROP_MAT_DIR}/{mi_name}"
    if EAL.does_asset_exist(mi_path):
        mi = unreal.load_asset(mi_path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, PROP_MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Could not create {mi_path}")

    r, g, b = spec["rgb"]
    if spec["kind"] == "foliage":
        MEL.set_material_instance_parent(mi, foliage_mat)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(r, g, b, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", spec["roughness"])
        MEL.set_material_instance_scalar_parameter_value(mi, "WindWeight", spec["wind_weight"])
        MEL.set_material_instance_scalar_parameter_value(mi, "WindBaseHeightCm", spec["wind_h0"])
        MEL.set_material_instance_scalar_parameter_value(mi, "WindTopHeightCm", spec["wind_h1"])
    elif spec["kind"] == "glazing":
        MEL.set_material_instance_parent(mi, glazing_mat)
        MEL.set_material_instance_vector_parameter_value(mi, "SurfaceColor", unreal.LinearColor(r, g, b, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", spec["roughness"])
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", spec["metallic"])
        MEL.set_material_instance_scalar_parameter_value(mi, "GlassOpacity", spec["opacity"])
    else:
        MEL.set_material_instance_parent(mi, surface_mat)
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(r, g, b, 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", spec["roughness"])
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", spec["metallic"])
        MEL.set_material_instance_scalar_parameter_value(mi, "Porosity", spec["porosity"])

    MEL.update_material_instance(mi)
    _require(EAL.save_loaded_asset(mi, False), f"Failed to save {mi_path}")
    return mi


def main():
    assets = WSC.load_weather_assets()

    # 1. Arch master library (CAL-02 3D RainExposure + windward streaks + soffit guard)
    arch_res = runpy.run_path(str(THIS_DIR / "build_arch_materials.py"), run_name="__main__")["RESULT"]

    # 2. Blockout building material (M_BlkBuilding wet wall darkening + rain streaks)
    import importlib
    import build_weather_materials as bwm
    importlib.reload(bwm)
    blk_bldg = bwm.build_building_material(assets["mpc_weather"])

    # 3. Urban structures (M_StructureOpaque [82] & M_StructureGlazing [7])
    struct_res = upgrade_structure_masters(assets)

    # 4. EQuadDetail finishes (M_WF_Surface, M_WF_Glass, M_WF_HallProjection)
    wf_res = upgrade_equaddetail_masters(assets)

    # 5. Self-contained PVE vegetation weather materials (M_PVE_WeatherFoliage + M_PVE_FlowerBlossom + 5 MI_PVE_*)
    import build_pve_vegetation as bpv
    importlib.reload(bpv)
    pve_res = bpv.build_shared_assets()

    # 6. Street props & transitional vegetation masters + re-run setup_street_props to replace all 185 FBX Phong & 17 stray slots
    prop_masters = build_prop_weather_masters(assets)
    props_res = runpy.run_path(str(THIS_DIR / "setup_street_props.py"), run_name="__main__")["RESULT"]

    # Save current level cleanly
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    return {
        "arch": arch_res,
        "blk_building": blk_bldg.get_path_name(),
        "structures": struct_res,
        "equad_detail": wf_res,
        "pve_shared": pve_res,
        "prop_masters": prop_masters["stats"],
        "street_props_updated": len([k for k in props_res.keys() if not k.startswith("_")]),
    }


if __name__ == "__main__":
    RESULT = main()
