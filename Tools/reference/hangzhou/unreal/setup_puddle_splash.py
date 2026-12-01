"""Production Track A & PUD-04 Wheel Splash Setup:
1. Bake full-Wulin ([-340, +340] m, 680 m x 680 m, 2048x2048 = 33.2 cm/texel) geometric
   road-crossfall + overhead rain-shelter puddle mask using fast native C++ raycasts.
2. Convert puddle_mask.bin -> puddle_mask.png and import uncompressed linear Texture2D
   /Game/HZD/Experiments/PuddleNDC/T_Wulin_PuddleShelterMask.
3. Rebuild M_BlkSurface & MPC_PuddleExperiment via build_weather_materials.py with
   UseGeometricPuddles = 1.0 default and full-Wulin bounds.
4. PUD-04 Multi-Layer Crisp Hydrodynamic Wheel Splash:
   - Import 1024x512 (4x2 = 8-variant) high-res fluid-ligament & water-bead atlases + tangent normal maps.
   - Author 3 physically-lit, EV100-calibrated, TSR-sharp (bOutputTranslucentVelocity=True) splash materials:
       * M_WheelSplashSheet   (TLM_SURFACE_PER_PIXEL_LIGHTING + Normal Map + 4x2 SubUV liquid ribbons)
       * M_WheelSplashDroplet (TLM_SURFACE_PER_PIXEL_LIGHTING + Normal Map + 4x2 SubUV crisp water beads)
       * M_WheelSplashMist    (Airy, scooter-proportioned aerodynamic mist wake, zero neon bloom)
   - Rebuild NS_WheelSplash_NDC with 3 dedicated CPUSim emitters (SplashSheets_VFan,
     SplashDroplets_Ballistic, SplashMist_Wake) with Accurate motion vectors & SubUV indexing,
     bind NDC_WheelSplash, verify zero compile issues, and ensure persistent level NiagaraActor
     (exp1_wheel_splash_ndc) is active & non-spatially-loaded.
"""

import json
import runpy
import struct
import zlib
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
EXPORT_DIR = REPO / "Art" / "Exports" / "weather"
EXP_FOLDER = "/Game/HZD/Experiments/PuddleNDC"
MPC_WEATHER_PATH = "/Game/HZD/Materials/MPC_Weather"
PUDDLE_MPC_PATH = f"{EXP_FOLDER}/MPC_PuddleExperiment"
MASK_TEX_NAME = "T_Wulin_PuddleShelterMask"
MASK_TEX_PATH = f"{EXP_FOLDER}/{MASK_TEX_NAME}"

SHEET_ATLAS_NAME = "T_WheelSplash_Sheet_Atlas"
SHEET_NORM_NAME = "T_WheelSplash_Sheet_Normal"
DROPLET_ATLAS_NAME = "T_WheelSplash_Droplet_Atlas"
DROPLET_NORM_NAME = "T_WheelSplash_Droplet_Normal"

SHEET_MAT_NAME = "M_WheelSplashSheet"
SHEET_MAT_PATH = f"{EXP_FOLDER}/{SHEET_MAT_NAME}"
DROPLET_MAT_NAME = "M_WheelSplashDroplet"
DROPLET_MAT_PATH = f"{EXP_FOLDER}/{DROPLET_MAT_NAME}"
MIST_MAT_NAME = "M_WheelSplashMist"
MIST_MAT_PATH = f"{EXP_FOLDER}/{MIST_MAT_NAME}"

NS_PATH = f"{EXP_FOLDER}/NS_WheelSplash_NDC"
NS_OBJ_PATH = f"{NS_PATH}.NS_WheelSplash_NDC"
NDC_PATH = f"{EXP_FOLDER}/NDC_WheelSplash"

TEMPLATE_EMITTER = "/Niagara/DefaultAssets/Templates/Emitters/SimpleSpriteBurst.SimpleSpriteBurst"
MOD_INIT_NDC = f"{EXP_FOLDER}/NM_InitWheelSplashNDC.NM_InitWheelSplashNDC"
MOD_SPAWN_SHEETS = f"{EXP_FOLDER}/NM_SpawnWheelSplashSheets.NM_SpawnWheelSplashSheets"
MOD_SPAWN_DROPLETS = f"{EXP_FOLDER}/NM_SpawnWheelSplashDroplets.NM_SpawnWheelSplashDroplets"
MOD_SPAWN_MIST = f"{EXP_FOLDER}/NM_SpawnWheelSplashMist.NM_SpawnWheelSplashMist"
MOD_READ_V2 = f"{EXP_FOLDER}/NM_ReadWheelSplashV2.NM_ReadWheelSplashV2"
MOD_SHAPE_LOCATION = "/Niagara/Modules/Spawn/Location/V2/ShapeLocation.ShapeLocation"
MOD_DRAG = "/Niagara/Modules/Update/Forces/Drag.Drag"
MOD_GRAVITY = "/Niagara/Modules/Update/Forces/GravityForce.GravityForce"
MOD_SOLVE_FORCES = "/Niagara/Modules/Solvers/SolveForcesAndVelocity.SolveForcesAndVelocity"

FULL_MIN_X_CM = -34000.0
FULL_MIN_Y_CM = -34000.0
FULL_SIZE_X_CM = 68000.0
FULL_SIZE_Y_CM = 68000.0
FULL_RES = 2048

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _write_png_rgba(path: Path, width: int, height: int, rgba_bytes: bytes):
    """Write 8-bit RGBA PNG without external dependencies."""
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


def bake_full_wulin_mask(district: str = "wulin") -> dict:
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    _require(world is not None, "No open editor world")

    ok = unreal.HZDPuddleFieldLibrary.bake_puddle_and_shelter_mask(
        world,
        district,
        FULL_MIN_X_CM,
        FULL_MIN_Y_CM,
        FULL_SIZE_X_CM,
        FULL_SIZE_Y_CM,
        FULL_RES,
    )
    _require(ok, "C++ HZDPuddleFieldLibrary.bake_puddle_and_shelter_mask failed")

    build_dir = REPO / "Data" / "City" / "build" / district
    bin_path = build_dir / "puddle_mask.bin"
    meta_path = build_dir / "puddle_mask.json"
    png_path = build_dir / "puddle_mask.png"

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    rgba = bin_path.read_bytes()
    _require(len(rgba) == int(meta["width"]) * int(meta["height"]) * 4, "Baked puddle_mask.bin size mismatch")
    _write_png_rgba(png_path, int(meta["width"]), int(meta["height"]), rgba)

    _ensure_dir(EXP_FOLDER)
    task = unreal.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = EXP_FOLDER
    task.destination_name = MASK_TEX_NAME
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.load_asset(MASK_TEX_PATH)
    _require(isinstance(tex, unreal.Texture2D), f"Failed to import {MASK_TEX_PATH}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("never_stream", True)
    _require(EAL.save_loaded_asset(tex, False), f"Failed to save {MASK_TEX_PATH}")

    _require(unreal.HZDPuddleFieldLibrary.reload_puddle_field(district), "ReloadPuddleField failed")
    return {"meta": meta, "texture": tex.get_path_name(), "png": str(png_path)}


def import_splash_textures() -> dict:
    """Import high-resolution 1024x512 (4x2) crisp splash atlases & tangent-space normal maps."""
    _ensure_dir(EXP_FOLDER)
    specs = [
        (SHEET_ATLAS_NAME, EXPORT_DIR / f"{SHEET_ATLAS_NAME}.png", False),
        (SHEET_NORM_NAME, EXPORT_DIR / f"{SHEET_NORM_NAME}.png", True),
        (DROPLET_ATLAS_NAME, EXPORT_DIR / f"{DROPLET_ATLAS_NAME}.png", False),
        (DROPLET_NORM_NAME, EXPORT_DIR / f"{DROPLET_NORM_NAME}.png", True),
    ]
    tasks = []
    for name, src, _ in specs:
        _require(src.is_file(), f"Missing splash texture PNG: {src} (run Tools/unreal/generate_splash_textures.py)")
        t = unreal.AssetImportTask()
        t.filename = str(src)
        t.destination_path = EXP_FOLDER
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
        t.save = True
        tasks.append(t)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    loaded = {}
    for name, _, is_normal in specs:
        asset_path = f"{EXP_FOLDER}/{name}"
        tex = unreal.load_asset(asset_path)
        _require(isinstance(tex, unreal.Texture2D), f"Failed to import {asset_path}")
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("never_stream", True)
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
        if is_normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN1)
        else:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SHARPEN3)
        _require(EAL.save_loaded_asset(tex, False), f"Failed to save {asset_path}")
        loaded[name] = tex
    return loaded


def _build_textured_liquid_material(
    mat_name: str,
    atlas_tex,
    normal_tex,
    depth_fade_cm: float,
    water_tint_rgb: tuple,
    day_nits: float,
    night_nits: float,
    roughness: float,
    specular: float,
    alpha_gain: float,
) -> str:
    """High-resolution SubUV textured per-pixel lit water spray material with TSR velocity output."""
    _ensure_dir(EXP_FOLDER)
    mat_path = f"{EXP_FOLDER}/{mat_name}"
    if EAL.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            mat_name, EXP_FOLDER, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Could not create {mat_path}")

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mat.set_editor_property("output_translucent_velocity", True)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)

    mpc_weather = unreal.load_asset(MPC_WEATHER_PATH)
    _require(isinstance(mpc_weather, unreal.MaterialParameterCollection), f"Missing {MPC_WEATHER_PATH}")

    pcol = MEL.create_material_expression(mat, unreal.MaterialExpressionParticleColor, -1100, 260)
    night_lights = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -1100, -320)
    night_lights.set_editor_property("collection", mpc_weather)
    night_lights.set_editor_property("parameter_name", "NightLights")

    # Niagara Sprite Renderer with SubImageSize=(4,2) remaps ParticleSubUV / TexCoord0 to the exact 256x256 tile!
    atlas_sample = MEL.create_material_expression(mat, unreal.MaterialExpressionParticleSubUV, -900, 0)
    atlas_sample.set_editor_property("texture", atlas_tex)
    atlas_sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    norm_sample = MEL.create_material_expression(mat, unreal.MaterialExpressionParticleSubUV, -900, -190)
    norm_sample.set_editor_property("texture", normal_tex)
    norm_sample.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Crisp opacity: atlas R (sharp liquid silhouette, 0 at all tile edges) * alpha_gain * ParticleColor.A.
    # NOTE: UE forbids DepthFade when output_translucent_velocity=True (cannot read & write depth simultaneously).
    # Liquid ribbons & droplets already taper cleanly to 0 alpha on all 4 tile edges, so no DepthFade is needed.
    alpha_gain_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -700, 120)
    alpha_gain_c.set_editor_property("r", float(alpha_gain))
    op_g = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -540, 80)
    MEL.connect_material_expressions(atlas_sample, "R", op_g, "A")
    MEL.connect_material_expressions(alpha_gain_c, "", op_g, "B")

    op_p = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, 100)
    MEL.connect_material_expressions(op_g, "", op_p, "A")
    MEL.connect_material_expressions(pcol, "A", op_p, "B")

    # Cool clear water tint (lit per-pixel by SkyLight, StreetLights, HeadlightSpot, and crimson TaillightSpot!)
    water_tint = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -740, -280)
    water_tint.set_editor_property(
        "constant",
        unreal.LinearColor(float(water_tint_rgb[0]), float(water_tint_rgb[1]), float(water_tint_rgb[2]), 1.0),
    )
    base_col = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -480, -260)
    MEL.connect_material_expressions(pcol, "RGB", base_col, "A")
    MEL.connect_material_expressions(water_tint, "", base_col, "B")

    # EV100-calibrated specular ridge glint (atlas G channel) + subtle foam body (atlas B) -> zero neon bloom
    day_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -740, -400)
    day_c.set_editor_property("r", float(day_nits))
    night_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -740, -480)
    night_c.set_editor_property("r", float(night_nits))
    em_nits = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -520, -420)
    MEL.connect_material_expressions(day_c, "", em_nits, "A")
    MEL.connect_material_expressions(night_c, "", em_nits, "B")
    MEL.connect_material_expressions(night_lights, "", em_nits, "Alpha")

    # Combine crisp glint (G) + aerated foam body (B * 0.48) so daytime spray reads cleanly against bright overcast wet road
    foam_w = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -740, 40)
    foam_w.set_editor_property("r", 0.48)
    foam_scaled = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -560, -20)
    MEL.connect_material_expressions(atlas_sample, "B", foam_scaled, "A")
    MEL.connect_material_expressions(foam_w, "", foam_scaled, "B")

    glint_sum = MEL.create_material_expression(mat, unreal.MaterialExpressionAdd, -420, -60)
    MEL.connect_material_expressions(atlas_sample, "G", glint_sum, "A")
    MEL.connect_material_expressions(foam_scaled, "", glint_sum, "B")

    em_glint = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -300, -340)
    MEL.connect_material_expressions(em_nits, "", em_glint, "A")
    MEL.connect_material_expressions(glint_sum, "", em_glint, "B")

    em_col = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -160, -280)
    MEL.connect_material_expressions(base_col, "", em_col, "A")
    MEL.connect_material_expressions(em_glint, "", em_col, "B")

    rough = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -340, -140)
    rough.set_editor_property("r", float(roughness))
    spec = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -340, -80)
    spec.set_editor_property("r", float(specular))

    MEL.connect_material_property(base_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(norm_sample, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(em_col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(op_p, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    stats = MEL.get_statistics(mat)
    _require(stats.num_pixel_shader_instructions > 0, f"{mat_name} failed shader compile")
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {mat_path}")
    return mat.get_path_name()


def _build_mist_material() -> str:
    """Delicate airy aerodynamic water-mist material with TSR velocity output and zero cotton-ball puffiness."""
    _ensure_dir(EXP_FOLDER)
    mat_path = MIST_MAT_PATH
    if EAL.does_asset_exist(mat_path):
        mat = unreal.load_asset(mat_path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MIST_MAT_NAME, EXP_FOLDER, unreal.Material, unreal.MaterialFactoryNew()
        )
    _require(isinstance(mat, unreal.Material), f"Could not create {mat_path}")

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    # Soft mist keeps DepthFade (10 cm) to avoid road/fender seams and must NOT overwrite background road TSR velocities.
    mat.set_editor_property("output_translucent_velocity", False)
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_NIAGARA_SPRITES)

    mpc_weather = unreal.load_asset(MPC_WEATHER_PATH)
    _require(isinstance(mpc_weather, unreal.MaterialParameterCollection), f"Missing {MPC_WEATHER_PATH}")

    uv = MEL.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1120, 0)
    prand = MEL.create_material_expression(mat, unreal.MaterialExpressionParticleRandom, -1120, 120)
    pcol = MEL.create_material_expression(mat, unreal.MaterialExpressionParticleColor, -1120, 260)
    night_lights = MEL.create_material_expression(mat, unreal.MaterialExpressionCollectionParameter, -1120, -240)
    night_lights.set_editor_property("collection", mpc_weather)
    night_lights.set_editor_property("parameter_name", "NightLights")

    mist_hlsl = """
float2 d = (UV - 0.5) * 2.0;
float r2 = dot(d, d);
float radial = pow(saturate(1.0 - r2), 2.25);
float seed = PRand * 29.1;

float2 p1 = UV * 3.4 + float2(seed, seed * 0.61);
float2 i1 = floor(p1); float2 f1 = frac(p1);
f1 = f1 * f1 * (3.0 - 2.0 * f1);
float a00 = frac(sin(dot(i1, float2(127.1, 311.7))) * 43758.5453);
float a10 = frac(sin(dot(i1 + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
float a01 = frac(sin(dot(i1 + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
float a11 = frac(sin(dot(i1 + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
float n1 = lerp(lerp(a00, a10, f1.x), lerp(a01, a11, f1.x), f1.y);

float2 p2 = UV * 7.2 - float2(seed * 0.43, seed * 1.17);
float2 i2 = floor(p2); float2 f2 = frac(p2);
f2 = f2 * f2 * (3.0 - 2.0 * f2);
float b00 = frac(sin(dot(i2, float2(269.5, 183.3))) * 43758.5453);
float b10 = frac(sin(dot(i2 + float2(1.0, 0.0), float2(269.5, 183.3))) * 43758.5453);
float b01 = frac(sin(dot(i2 + float2(0.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
float b11 = frac(sin(dot(i2 + float2(1.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
float n2 = lerp(lerp(b00, b10, f2.x), lerp(b01, b11, f2.x), f2.y);

float wisp = lerp(0.42, 1.0, n1 * 0.60 + n2 * 0.40);
float alpha = saturate(radial * wisp * 0.36);
float glint = saturate(radial * wisp * 0.48);
return float2(alpha, glint);
"""
    fn = MEL.create_material_expression(mat, unreal.MaterialExpressionCustom, -780, 0)
    fn.set_editor_property("description", "WaterMistVeil")
    fn.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    fn.set_editor_property("code", mist_hlsl.strip())
    pin_uv = unreal.CustomInput()
    pin_uv.set_editor_property("input_name", "UV")
    pin_rand = unreal.CustomInput()
    pin_rand.set_editor_property("input_name", "PRand")
    fn.set_editor_property("inputs", [pin_uv, pin_rand])
    MEL.connect_material_expressions(uv, "", fn, "UV")
    MEL.connect_material_expressions(prand, "", fn, "PRand")

    alpha_ch = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -520, 50)
    alpha_ch.set_editor_property("r", True)
    alpha_ch.set_editor_property("g", False)
    alpha_ch.set_editor_property("b", False)
    alpha_ch.set_editor_property("a", False)
    MEL.connect_material_expressions(fn, "", alpha_ch, "")

    glint_ch = MEL.create_material_expression(mat, unreal.MaterialExpressionComponentMask, -520, -60)
    glint_ch.set_editor_property("r", False)
    glint_ch.set_editor_property("g", True)
    glint_ch.set_editor_property("b", False)
    glint_ch.set_editor_property("a", False)
    MEL.connect_material_expressions(fn, "", glint_ch, "")

    depth_fade = MEL.create_material_expression(mat, unreal.MaterialExpressionDepthFade, -520, 190)
    fade_dist = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -780, 220)
    fade_dist.set_editor_property("r", 10.0)
    MEL.connect_material_expressions(fade_dist, "", depth_fade, "FadeDistance")

    op_p = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, 100)
    MEL.connect_material_expressions(alpha_ch, "", op_p, "A")
    MEL.connect_material_expressions(pcol, "A", op_p, "B")

    op_df = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, 140)
    MEL.connect_material_expressions(op_p, "", op_df, "A")
    MEL.connect_material_expressions(depth_fade, "", op_df, "B")

    water_tint = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -780, -240)
    water_tint.set_editor_property("constant", unreal.LinearColor(0.84, 0.88, 0.92, 1.0))
    base_col = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -480, -220)
    MEL.connect_material_expressions(pcol, "RGB", base_col, "A")
    MEL.connect_material_expressions(water_tint, "", base_col, "B")

    day_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -780, -360)
    day_c.set_editor_property("r", 520.0)
    night_c = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -780, -440)
    night_c.set_editor_property("r", 1.35)
    em_nits = MEL.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -520, -380)
    MEL.connect_material_expressions(day_c, "", em_nits, "A")
    MEL.connect_material_expressions(night_c, "", em_nits, "B")
    MEL.connect_material_expressions(night_lights, "", em_nits, "Alpha")

    em_glint = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -320)
    MEL.connect_material_expressions(em_nits, "", em_glint, "A")
    MEL.connect_material_expressions(glint_ch, "", em_glint, "B")

    em_col = MEL.create_material_expression(mat, unreal.MaterialExpressionMultiply, -180, -260)
    MEL.connect_material_expressions(base_col, "", em_col, "A")
    MEL.connect_material_expressions(em_glint, "", em_col, "B")

    rough = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -340, -140)
    rough.set_editor_property("r", 0.55)
    spec = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -340, -80)
    spec.set_editor_property("r", 0.12)

    MEL.connect_material_property(base_col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(em_col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(op_df, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    stats = MEL.get_statistics(mat)
    _require(stats.num_pixel_shader_instructions > 0, f"{MIST_MAT_NAME} failed shader compile")
    _require(EAL.save_loaded_asset(mat, False), f"Failed to save {mat_path}")
    return mat.get_path_name()


def build_upgraded_splash_materials() -> dict:
    """Import 1024x512 crisp splash atlases and build 3 per-pixel lit, TSR-sharp splash materials."""
    textures = import_splash_textures()
    sheet_path = _build_textured_liquid_material(
        SHEET_MAT_NAME,
        textures[SHEET_ATLAS_NAME],
        textures[SHEET_NORM_NAME],
        depth_fade_cm=3.0,
        water_tint_rgb=(0.90, 0.94, 0.98),
        day_nits=1350.0,
        night_nits=4.2,
        roughness=0.05,
        specular=0.68,
        alpha_gain=1.00,
    )
    droplet_path = _build_textured_liquid_material(
        DROPLET_MAT_NAME,
        textures[DROPLET_ATLAS_NAME],
        textures[DROPLET_NORM_NAME],
        depth_fade_cm=2.0,
        water_tint_rgb=(0.94, 0.97, 1.00),
        day_nits=1950.0,
        night_nits=6.2,
        roughness=0.03,
        specular=0.78,
        alpha_gain=1.00,
    )
    mist_path = _build_mist_material()
    return {
        "sheet": sheet_path,
        "droplet": droplet_path,
        "mist": mist_path,
        "textures": {k: v.get_path_name() for k, v in textures.items()},
    }


def _hlsl_val(expr: str) -> dict:
    return {
        "struct": {"refPath": "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression"},
        "value": {"hlslExpression": expr},
    }


def _int_val(val: int) -> dict:
    return {
        "struct": {"refPath": "/Script/Niagara.NiagaraInt32"},
        "value": {"value": int(val)},
    }


def _float_val(val: float) -> dict:
    return {
        "struct": {"refPath": "/Script/Niagara.NiagaraFloat"},
        "value": {"value": float(val)},
    }


def _bool_val(flag: bool) -> dict:
    return {
        "struct": {"refPath": "/Script/Niagara.NiagaraBool"},
        "value": {"value": -1 if flag else 0},
    }


def _enum_val(enum_path: str, enum_name: str) -> dict:
    return {
        "struct": {"refPath": "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum"},
        "value": {"enum": {"refPath": enum_path}, "enumName": enum_name},
    }


def _linked_val(var_name: str, type_ref: str) -> dict:
    return {
        "struct": {"refPath": "/Script/NiagaraEditor.NiagaraExt_StackInputData_Linked"},
        "value": {
            "linkedVariable": {
                "name": var_name,
                "type": {"classStructOrEnum": {"refPath": type_ref}, "bIsStatic": False},
            }
        },
    }


def _vec3_param(name: str) -> dict:
    return {
        "variable": {
            "name": name,
            "type": {"classStructOrEnum": {"refPath": "/Script/CoreUObject.Vector3f"}, "bIsStatic": False},
        }
    }


def _vec2_param(name: str) -> dict:
    return {
        "variable": {
            "name": name,
            "type": {"classStructOrEnum": {"refPath": "/Script/CoreUObject.Vector2f"}, "bIsStatic": False},
        }
    }


def _float_param(name: str) -> dict:
    return {
        "variable": {
            "name": name,
            "type": {"classStructOrEnum": {"refPath": "/Script/Niagara.NiagaraFloat"}, "bIsStatic": False},
        }
    }


def _h(p: float, o: float) -> str:
    """Deterministic uniform 0..1 HLSL hash derived from InitializeParticle's Particles.MaterialRandom."""
    return f"frac(sin(Particles.MaterialRandom * {p:.1f} + {o:.1f}) * 43758.5453)"


async def rebuild_niagara_multi_layer(call_tool, force_clean_init_module: bool = False) -> dict:
    """Rebuild NS_WheelSplash_NDC with 3 crisp scooter-proportioned emitters sharing NDC_WheelSplash."""
    ndc = unreal.HZDTechEvalLibrary.create_or_update_wheel_splash_ndc(EXP_FOLDER, "NDC_WheelSplash")
    _require(isinstance(ndc, unreal.NiagaraDataChannelAsset), f"Failed to update {NDC_PATH}")

    # CRITICAL UE 5.9 FIX: Removing & re-adding emitters on an existing compiled UNiagaraSystem
    # leaves stale FNiagaraEmitterID / FNiagaraDigestDatabase entries (causing off-by-1 NDC spawning
    # or Emitter 0 disabling to state=4). Always detach the level NiagaraComponent, delete the old
    # system asset, run GC, and create a brand-new empty UNiagaraSystem so emitters always compile
    # with exact EmitterIDs 0, 1, 2 and zero stale _1/_2 subobjects!
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in ea.get_all_level_actors():
        if a.get_actor_label() == "exp1_wheel_splash_ndc":
            nc = a.get_component_by_class(unreal.NiagaraComponent)
            if nc is not None:
                nc.deactivate()
                nc.set_asset(None)

    if EAL.does_asset_exist(NS_PATH):
        _require(EAL.delete_asset(NS_PATH), f"Failed to delete stale {NS_PATH}")
    unreal.SystemLibrary.collect_garbage()

    if force_clean_init_module and EAL.does_asset_exist(f"{EXP_FOLDER}/NM_InitWheelSplashNDC"):
        EAL.delete_asset(f"{EXP_FOLDER}/NM_InitWheelSplashNDC")
        unreal.SystemLibrary.collect_garbage()

    if not EAL.does_asset_exist(f"{EXP_FOLDER}/NM_InitWheelSplashNDC") or not EAL.does_asset_exist(f"{EXP_FOLDER}/NM_ReadWheelSplashV2"):
        mods = unreal.HZDTechEvalLibrary.create_wheel_splash_ndc_modules(EXP_FOLDER, ndc, False)
        _require(len(mods) >= 6, f"Expected >= 6 NDC modules, got {len(mods)}")

    empty_template = "/Niagara/DefaultAssets/Templates/Systems/Empty.Empty"
    if EAL.does_asset_exist("/Niagara/DefaultAssets/Templates/Systems/Empty"):
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.CreateNiagaraSystem",
            assetName="NS_WheelSplash_NDC",
            assetPath=EXP_FOLDER,
            templateSystem={"refPath": empty_template},
        )
    else:
        ns_new = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "NS_WheelSplash_NDC", EXP_FOLDER, unreal.NiagaraSystem, unreal.NiagaraSystemFactoryNew()
        )
        _require(isinstance(ns_new, unreal.NiagaraSystem), f"Failed to create fresh {NS_PATH}")

    sys_ref = {"refPath": NS_OBJ_PATH}

    r0 = _h(127.1, 1.3)
    r1 = _h(311.7, 2.7)
    r2 = _h(269.5, 5.1)
    r3 = _h(183.3, 8.9)
    r4 = _h(419.2, 4.3)
    r5 = _h(547.9, 6.1)
    r6 = _h(733.3, 9.7)

    # Scooter-proportioned sizes (Wheel diameter = 44 cm, tire width = 10 cm):
    # - Shallow puddles (SizeScale ~0.64): ~3.5x10 cm crisp ribbons + ~3.4x5.2 cm bead clusters (14-22 cm tall, clearly visible!)
    # - Deep curb gutters (SizeScale ~1.05): ~5.8x17 cm crisp ribbons + ~5.4x8.4 cm bead clusters (30-46 cm tall, never oversized!)
    layer_specs = [
        {
            "name": "SplashSheets_VFan",
            "spawn_module": MOD_SPAWN_SHEETS,
            "max_spawn": 24,
            "material": f"{SHEET_MAT_PATH}.{SHEET_MAT_NAME}",
            "alignment": "VelocityAligned",
            "random_rotation": False,
            "sub_image_size": (4, 2),
            "jitter_radius": 2.5,
            "drag": 1.35,
            "gravity_hlsl": "float3(Particles.WindVelocity.x * 0.28, Particles.WindVelocity.y * 0.28, -980.0)",
            "vel_hlsl": (
                f"Particles.Velocity * lerp(0.84, 1.18, {r0}) "
                f"+ float3(({r1} - 0.5) * 1.3, ({r2} - 0.5) * 1.3, ({r3} - 0.30) * 1.0) * Particles.SpreadSpeed"
            ),
            "size_hlsl": f"float2(lerp(5.2, 8.4, {r4}), lerp(13.0, 22.0, {r5})) * clamp(Particles.SizeScale, 0.22, 1.28)",
            "life_hlsl": f"lerp(0.20, 0.36, {r0}) * lerp(0.86, 1.14, saturate(Particles.SizeScale - 0.30))",
            "alpha_hlsl": "saturate(Particles.NormalizedAge * 14.0) * pow(saturate(1.0 - Particles.NormalizedAge), 1.15) * Particles.OpacityScale * 0.96",
            "sub_index_hlsl": f"floor({r6} * 8.0)",
            "update_size_hlsl": "Particles.Initial.SpriteSize * float2(1.0 + 0.22 * Particles.NormalizedAge, clamp(length(Particles.Velocity) / 250.0, 0.65, 1.25))",
        },
        {
            "name": "SplashDroplets_Ballistic",
            "spawn_module": MOD_SPAWN_DROPLETS,
            "max_spawn": 36,
            "material": f"{DROPLET_MAT_PATH}.{DROPLET_MAT_NAME}",
            "alignment": "VelocityAligned",
            "random_rotation": False,
            "sub_image_size": (4, 2),
            "jitter_radius": 3.0,
            "drag": 0.48,
            "gravity_hlsl": "float3(Particles.WindVelocity.x * 0.62, Particles.WindVelocity.y * 0.62, -980.0)",
            "vel_hlsl": (
                f"Particles.Velocity * lerp(0.78, 1.28, {r0}) "
                f"+ float3(({r1} - 0.5) * 2.0, ({r2} - 0.5) * 2.0, ({r3} - 0.22) * 1.6) * Particles.SpreadSpeed"
            ),
            "size_hlsl": f"float2(lerp(5.0, 8.0, {r4}), lerp(7.0, 12.0, {r5})) * clamp(Particles.SizeScale, 0.22, 1.28)",
            "life_hlsl": f"lerp(0.28, 0.52, {r0}) * lerp(0.86, 1.16, saturate(Particles.SizeScale - 0.30))",
            "alpha_hlsl": "saturate(Particles.NormalizedAge * 18.0) * pow(saturate(1.0 - Particles.NormalizedAge), 1.05) * Particles.OpacityScale * 0.98",
            "sub_index_hlsl": f"floor({r6} * 8.0)",
            "update_size_hlsl": None,
        },
        {
            "name": "SplashMist_Wake",
            "spawn_module": MOD_SPAWN_MIST,
            "max_spawn": 14,
            "material": f"{MIST_MAT_PATH}.{MIST_MAT_NAME}",
            "alignment": "Unaligned",
            "random_rotation": True,
            "sub_image_size": (1, 1),
            "jitter_radius": 6.0,
            "drag": 2.60,
            "gravity_hlsl": "float3(Particles.WindVelocity.x * 1.45, Particles.WindVelocity.y * 1.45, -55.0)",
            "vel_hlsl": (
                f"(Particles.Velocity + float3(0.0, 0.0, 32.0)) * lerp(0.72, 1.16, {r0}) "
                f"+ float3(({r1} - 0.5) * 1.8, ({r2} - 0.5) * 1.8, {r3} * 1.1) * Particles.SpreadSpeed"
            ),
            "size_hlsl": f"float2(1.0, 1.0) * (lerp(15.0, 25.0, {r4}) * Particles.SizeScale)",
            "life_hlsl": f"lerp(0.36, 0.66, {r0})",
            "alpha_hlsl": "saturate(Particles.NormalizedAge * 5.0) * pow(saturate(1.0 - Particles.NormalizedAge), 1.75) * Particles.OpacityScale * 0.34",
            "sub_index_hlsl": None,
            "update_size_hlsl": "Particles.Initial.SpriteSize * (1.0 + 0.90 * Particles.NormalizedAge)",
        },
    ]

    built_emitters = []
    for spec in layer_specs:
        em_name = spec["name"]
        em_ref = {"system": sys_ref, "emitterName": em_name}

        topo = await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddEmitter",
            system=sys_ref,
            templateEmitter={"refPath": TEMPLATE_EMITTER},
            emitterName=em_name,
        )

        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetEmitterData",
            emitterRef=em_ref,
            emitterData={"propertyValues": json.dumps({"bLocalSpace": False, "SimTarget": "CPUSim"})},
        )

        for m in topo.get("emitterUpdateScript", {}).get("modules", []):
            if "SpawnBurst" in m["moduleName"]:
                await call_tool(
                    "NiagaraToolsets.NiagaraToolset_System.RemoveModule",
                    moduleRef={**em_ref, "scriptName": "EmitterUpdateScript", "moduleName": m["moduleName"]},
                )
        for m in topo.get("particleSpawnScript", {}).get("modules", []):
            if m["moduleName"] in ("ShapeLocation", "AddVelocity"):
                await call_tool(
                    "NiagaraToolsets.NiagaraToolset_System.RemoveModule",
                    moduleRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": m["moduleName"]},
                )

        # 1. EmitterSpawnScript: NM_InitWheelSplashNDC + direct NDC channel binding
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddModule",
            moduleLocationRef={**em_ref, "scriptName": "EmitterSpawnScript"},
            moduleAsset={"refPath": MOD_INIT_NDC},
        )
        di_props = json.dumps({
            "Channel": {"refPath": f"{NDC_PATH}.NDC_WheelSplash"},
            "AccessContext": {"accessContext": {}},
            "bAutoLinkToSpawningNDC": False,
            "bReadCurrentFrame": False,
            "bUpdateSourceDataEveryTick": True,
            "bOverrideSpawnGroupToDataChannelIndex": False,
            "bOnlySpawnOnceOnSubticks": True,
        })
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**em_ref, "scriptName": "EmitterSpawnScript", "moduleName": "NM_InitWheelSplashNDC", "inputNameStack": ["Data Channel"]},
            inputData={
                "struct": {"refPath": "/Script/NiagaraEditor.NiagaraExt_StackInputData_DataInterface"},
                "value": {"propertyValues": di_props},
            },
        )

        # 2. EmitterUpdateScript: Infinite lifecycle + configured NDC SpawnDirect
        em_state_ref = {**em_ref, "scriptName": "EmitterUpdateScript", "moduleName": "EmitterState"}
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**em_state_ref, "inputNameStack": ["Life Cycle Mode"]},
            inputData=_enum_val("/Niagara/Enums/ENiagaraEmitterLifeCycleMode.ENiagaraEmitterLifeCycleMode", "ENiagaraEmitterLifeCycleMode::NewEnumerator1"),
        )
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**em_state_ref, "inputNameStack": ["Loop Behavior"]},
            inputData=_enum_val("/Niagara/Enums/ENiagara_EmitterStateOptions.ENiagara_EmitterStateOptions", "ENiagara_EmitterStateOptions::NewEnumerator0"),
        )
        spawn_topo = await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddModule",
            moduleLocationRef={**em_ref, "scriptName": "EmitterUpdateScript"},
            moduleAsset={"refPath": spec["spawn_module"]},
        )
        sp_u_ref = {**em_ref, "scriptName": "EmitterUpdateScript", "moduleName": spawn_topo["moduleName"]}
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Spawn Enabled"]}, inputData=_bool_val(True))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Spawn Mode"]}, inputData=_enum_val("/Script/Niagara.ENDIDataChannelSpawnMode", "ENDIDataChannelSpawnMode::Accumulate"))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Min Count"]}, inputData=_int_val(0))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Max Count"]}, inputData=_int_val(spec["max_spawn"]))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Random Scale Min"]}, inputData=_float_val(1.0))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**sp_u_ref, "inputNameStack": ["Random Scale Max"]}, inputData=_float_val(1.0))

        # 3. ParticleSpawnScript
        init_ref = {**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": "InitializeParticle"}
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**init_ref, "inputNameStack": ["Color Mode"]},
            inputData=_enum_val("/Niagara/Enums/ENiagara_ColorInitializationMode.ENiagara_ColorInitializationMode", "ENiagara_ColorInitializationMode::NewEnumerator1"),
        )
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**init_ref, "inputNameStack": ["Color"]},
            inputData={"struct": {"refPath": "/Script/CoreUObject.LinearColor"}, "value": {"r": 0.94, "g": 0.97, "b": 1.0, "a": 1.0}},
        )
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**init_ref, "inputNameStack": ["Write Material Random"]},
            inputData=_bool_val(True),
        )
        if spec["random_rotation"]:
            await call_tool(
                "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
                stackInputRef={**init_ref, "inputNameStack": ["Sprite Rotation Mode"]},
                inputData=_enum_val("/Niagara/Enums/ENiagara_SpriteRotationMode.ENiagara_SpriteRotationMode", "ENiagara_SpriteRotationMode::NewEnumerator1"),
            )

        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddModule",
            moduleLocationRef={**em_ref, "scriptName": "ParticleSpawnScript"},
            moduleAsset={"refPath": MOD_READ_V2},
        )

        shape_topo = await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddModule",
            moduleLocationRef={**em_ref, "scriptName": "ParticleSpawnScript"},
            moduleAsset={"refPath": MOD_SHAPE_LOCATION},
        )
        shape_mod = shape_topo["moduleName"]
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": shape_mod, "inputNameStack": ["Shape Origin"]},
            inputData=_linked_val("Particles.Position", "/Script/Niagara.NiagaraPosition"),
        )
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetStackInputData",
            stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": shape_mod, "inputNameStack": ["Sphere Radius"]},
            inputData=_float_val(spec["jitter_radius"]),
        )

        spawn_params = [
            _vec3_param("Particles.Velocity"),
            _vec2_param("Particles.SpriteSize"),
            _vec2_param("Particles.Initial.SpriteSize"),
            _float_param("Particles.Lifetime"),
        ]
        if spec["sub_index_hlsl"]:
            spawn_params.append(_float_param("Particles.SubImageIndex"))

        sp_mod = await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.AddSetParametersModule",
            moduleLocationRef={**em_ref, "scriptName": "ParticleSpawnScript"},
            parameters=spawn_params,
        )
        sp_name = sp_mod["moduleName"]
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": sp_name, "inputNameStack": ["Particles.Velocity"]}, inputData=_hlsl_val(spec["vel_hlsl"]))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": sp_name, "inputNameStack": ["Particles.SpriteSize"]}, inputData=_hlsl_val(spec["size_hlsl"]))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": sp_name, "inputNameStack": ["Particles.Initial.SpriteSize"]}, inputData=_hlsl_val(spec["size_hlsl"]))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": sp_name, "inputNameStack": ["Particles.Lifetime"]}, inputData=_hlsl_val(spec["life_hlsl"]))
        if spec["sub_index_hlsl"]:
            await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleSpawnScript", "moduleName": sp_name, "inputNameStack": ["Particles.SubImageIndex"]}, inputData=_hlsl_val(spec["sub_index_hlsl"]))

        # 4. ParticleUpdateScript
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": "ScaleColor", "inputNameStack": ["Scale Alpha"]}, inputData=_hlsl_val(spec["alpha_hlsl"]))
        update_mod_names = [m["moduleName"] for m in topo.get("particleUpdateScript", {}).get("modules", [])]
        for mod_to_reorder in ("Drag", "GravityForce", "SolveForcesAndVelocity"):
            if mod_to_reorder in update_mod_names:
                await call_tool("NiagaraToolsets.NiagaraToolset_System.RemoveModule", moduleRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": mod_to_reorder})
        drag_topo = await call_tool("NiagaraToolsets.NiagaraToolset_System.AddModule", moduleLocationRef={**em_ref, "scriptName": "ParticleUpdateScript"}, moduleAsset={"refPath": MOD_DRAG})
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": drag_topo["moduleName"], "inputNameStack": ["Drag"]}, inputData=_float_val(spec["drag"]))
        grav_topo = await call_tool("NiagaraToolsets.NiagaraToolset_System.AddModule", moduleLocationRef={**em_ref, "scriptName": "ParticleUpdateScript"}, moduleAsset={"refPath": MOD_GRAVITY})
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": grav_topo["moduleName"], "inputNameStack": ["Coordinate Space"]}, inputData=_enum_val("/Script/Niagara.ENiagaraCoordinateSpace", "ENiagaraCoordinateSpace::World"))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": grav_topo["moduleName"], "inputNameStack": ["Gravity"]}, inputData=_hlsl_val(spec["gravity_hlsl"]))
        await call_tool("NiagaraToolsets.NiagaraToolset_System.AddModule", moduleLocationRef={**em_ref, "scriptName": "ParticleUpdateScript"}, moduleAsset={"refPath": MOD_SOLVE_FORCES})
        if spec["update_size_hlsl"]:
            up_mod = await call_tool("NiagaraToolsets.NiagaraToolset_System.AddSetParametersModule", moduleLocationRef={**em_ref, "scriptName": "ParticleUpdateScript"}, parameters=[_vec2_param("Particles.SpriteSize")])
            await call_tool("NiagaraToolsets.NiagaraToolset_System.SetStackInputData", stackInputRef={**em_ref, "scriptName": "ParticleUpdateScript", "moduleName": up_mod["moduleName"], "inputNameStack": ["Particles.SpriteSize"]}, inputData=_hlsl_val(spec["update_size_hlsl"]))

        # 5. Renderer: Accurate motion vectors (eliminates TSR blur!), 4x2 SubUV atlas, dedicated material
        sx, sy = spec["sub_image_size"]
        await call_tool(
            "NiagaraToolsets.NiagaraToolset_System.SetRendererData",
            rendererRef={**em_ref, "rendererIndex": 0},
            rendererData={
                "propertyValues": json.dumps({
                    "Material": {"refPath": spec["material"]},
                    "Alignment": spec["alignment"],
                    "FacingMode": "FaceCamera",
                    "SortMode": "ViewDepth" if em_name == "SplashMist_Wake" else "None",
                    "SubImageSize": {"x": float(sx), "y": float(sy)},
                    "bSubImageBlend": False,
                    "MotionVectorSetting": "Precise",
                })
            },
        )
        built_emitters.append(em_name)

    niagara_res = configure_niagara_system_and_actor()
    compile_state = await call_tool("NiagaraToolsets.NiagaraToolset_System.GetSystemCompileState", system=sys_ref)
    stack_issues = await call_tool("NiagaraToolsets.NiagaraToolset_System.GetStackIssues", system=sys_ref)
    return {
        "emitters": built_emitters,
        "niagara_actor": niagara_res,
        "compile_state": compile_state,
        "stack_issues": stack_issues,
    }


def configure_niagara_system_and_actor() -> dict:
    ns = unreal.load_asset(NS_PATH)
    ndc = unreal.load_asset(NDC_PATH)
    _require(isinstance(ns, unreal.NiagaraSystem), f"Missing {NS_PATH}")
    _require(isinstance(ndc, unreal.NiagaraDataChannelAsset), f"Missing {NDC_PATH}")

    ok_bounds = unreal.HZDTechEvalLibrary.set_niagara_system_fixed_bounds(
        ns,
        unreal.Vector(-100000.0, -100000.0, -5000.0),
        unreal.Vector(100000.0, 100000.0, 20000.0),
    )
    _require(ok_bounds, "Failed to update NS_WheelSplash_NDC FixedBounds")
    bound_cnt = int(unreal.HZDTechEvalLibrary.bind_data_channel_to_system(ns, ndc, False))

    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = None
    for a in ea.get_all_level_actors():
        if a.get_actor_label() == "exp1_wheel_splash_ndc":
            actor = a
            break
    if actor is None:
        actor = ea.spawn_actor_from_class(unreal.NiagaraActor, unreal.Vector(0.0, 0.0, 0.0))
        actor.set_actor_label("exp1_wheel_splash_ndc")
    actor.modify()
    actor.set_actor_location(unreal.Vector(0.0, 0.0, 0.0), False, True)
    actor.set_editor_property("is_spatially_loaded", False)
    nc = actor.get_component_by_class(unreal.NiagaraComponent)
    _require(nc is not None, "NiagaraActor missing NiagaraComponent")
    nc.set_asset(ns)
    nc.set_auto_activate(True)
    nc.activate(True)

    return {
        "niagara_system": ns.get_path_name(),
        "bound_dis": bound_cnt,
        "actor_label": actor.get_actor_label(),
        "is_spatially_loaded": bool(actor.get_editor_property("is_spatially_loaded")),
    }


async def rebuild_wheel_splash_assets(call_tool, force_clean_init_module: bool = False) -> dict:
    """Fast splash-only rebuild (1024x512 atlases + 3 materials + 3-emitter NS_WheelSplash_NDC + level save)."""
    mats = build_upgraded_splash_materials()
    niagara = await rebuild_niagara_multi_layer(call_tool, force_clean_init_module=force_clean_init_module)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {"materials": mats, "niagara": niagara}


def main():
    bake_res = bake_full_wulin_mask("wulin")
    bwm_res = runpy.run_path(str(REPO / "Tools" / "unreal" / "build_weather_materials.py"))["RESULT"]
    spray_mats = build_upgraded_splash_materials()
    niagara_res = configure_niagara_system_and_actor()

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    puddle_mpc = unreal.load_asset(PUDDLE_MPC_PATH)
    unreal.MaterialLibrary.set_scalar_parameter_value(world, puddle_mpc, "UseGeometricPuddles", 1.0)
    unreal.SystemLibrary.execute_console_command(world, "hzd.WheelSplash.Mode 2")

    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {
        "bake": bake_res,
        "weather_materials": {
            "puddle_collection": bwm_res.get("puddle_collection"),
            "num_instances": len(bwm_res.get("instances", [])),
        },
        "spray_materials": spray_mats,
        "niagara": niagara_res,
    }


if __name__ == "__main__":
    RESULT = main()
