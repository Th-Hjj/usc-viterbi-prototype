"""Import T_HangzhouCenter_SignAtlas and save MI_WF_CenterSignGlow, MI_WF_CenterLogoCutoutGlow,
MI_WF_CenterInteriorGlow, and MI_WF_CenterMediaGlow.

setup_street_props.py automatically binds /Game/HZD/Materials/WulinDetail/MI_WF_<SlotName>
for every *Glow slot onto props_lm_hangzhou_center.
"""
from pathlib import Path
import unreal

REPO = Path(__file__).resolve().parents[2]
PNG_PATH = REPO / "Art/Source/landmarks/lm_hangzhou_center/T_HangzhouCenter_SignAtlas.png"
TEX_FOLDER = "/Game/HZD/Assets/landmarks/lm_hangzhou_center"
TEX_NAME = "T_HangzhouCenter_SignAtlas"
MAT_ATLAS_PATH = "/Game/HZD/Materials/Landmark/M_GuodaSignAtlas"
MAT_FOLDER = "/Game/HZD/Materials/Landmark"
CUTOUT_MAT_NAME = "M_CenterSignCutout"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def build_cutout_master(default_tex):
    path = f"{MAT_FOLDER}/{CUTOUT_MAT_NAME}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            CUTOUT_MAT_NAME, MAT_FOLDER, unreal.Material, unreal.MaterialFactoryNew()
        )
    assert mat is not None
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.45)

    def node(cls, x, y, **props):
        ex = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    tex_p = node(unreal.MaterialExpressionTextureSampleParameter2D, -900, -120, parameter_name="SignAtlas")
    tex_p.set_editor_property("texture", default_tex)

    day_nits = node(unreal.MaterialExpressionScalarParameter, -900, 180, parameter_name="DayNits", default_value=1850.0)
    night_nits = node(unreal.MaterialExpressionScalarParameter, -900, 280, parameter_name="NightNits", default_value=64.0)

    mpc = unreal.load_asset("/Game/HZD/Materials/MPC_Weather")
    night_l = node(unreal.MaterialExpressionCollectionParameter, -900, 380)
    night_l.set_editor_property("collection", mpc)
    night_l.set_editor_property("parameter_name", "NightLights")
    night_s = node(unreal.MaterialExpressionCollectionParameter, -900, 480)
    night_s.set_editor_property("collection", mpc)
    night_s.set_editor_property("parameter_name", "NightEmissiveScale")

    # Keep cutout BaseColor bright (~0.94) so freestanding white/gold letters stay crisp in daylight
    base_tint = node(unreal.MaterialExpressionMultiply, -420, -120)
    tint_c = node(unreal.MaterialExpressionConstant3Vector, -650, -140, constant=unreal.LinearColor(0.94, 0.94, 0.95, 1.0))
    MEL.connect_material_expressions(tex_p, "RGB", base_tint, "A")
    MEL.connect_material_expressions(tint_c, "", base_tint, "B")
    MEL.connect_material_property(base_tint, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(tex_p, "A", unreal.MaterialProperty.MP_OPACITY_MASK)

    rough_c = node(unreal.MaterialExpressionConstant, -420, -40, r=0.22)
    MEL.connect_material_property(rough_c, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal_c = node(unreal.MaterialExpressionConstant, -420, 40, r=0.20)
    MEL.connect_material_property(metal_c, "", unreal.MaterialProperty.MP_METALLIC)

    em_cu = node(
        unreal.MaterialExpressionCustom, -420, 220, description="CutoutEmissive",
        code=(
            "float nl = saturate(NightLights);"
            "float ns = max(NightEmissiveScale, 0.35);"
            "float lum = lerp(DayNits, NightNits * ns, nl);"
            "return RGB * saturate(Mask) * lum;"
        ),
        output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    pins = []
    for pname in ("RGB", "Mask", "DayNits", "NightNits", "NightLights", "NightEmissiveScale"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", pname)
        pins.append(p)
    em_cu.set_editor_property("inputs", pins)
    MEL.connect_material_expressions(tex_p, "RGB", em_cu, "RGB")
    MEL.connect_material_expressions(tex_p, "A", em_cu, "Mask")
    MEL.connect_material_expressions(day_nits, "", em_cu, "DayNits")
    MEL.connect_material_expressions(night_nits, "", em_cu, "NightNits")
    MEL.connect_material_expressions(night_l, "", em_cu, "NightLights")
    MEL.connect_material_expressions(night_s, "", em_cu, "NightEmissiveScale")
    MEL.connect_material_property(em_cu, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    MEL.recompile_material(mat)
    assert EAL.save_loaded_asset(mat, False)
    return mat


def make_instance(mi_name, parent_mat, tex, day_nits, night_nits):
    if not EAL.does_directory_exist(WF_FOLDER):
        EAL.make_directory(WF_FOLDER)
    mi_path = f"{WF_FOLDER}/{mi_name}"
    if EAL.does_asset_exist(mi_path):
        mi = unreal.load_asset(mi_path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, WF_FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.set_material_instance_texture_parameter_value(mi, "SignAtlas", tex)
    MEL.set_material_instance_scalar_parameter_value(mi, "DayNits", float(day_nits))
    MEL.set_material_instance_scalar_parameter_value(mi, "NightNits", float(night_nits))
    MEL.update_material_instance(mi)
    assert EAL.save_loaded_asset(mi, False)
    return mi


def main():
    assert PNG_PATH.is_file(), f"Missing {PNG_PATH}"
    task = unreal.AssetImportTask()
    task.filename = str(PNG_PATH)
    task.destination_path = TEX_FOLDER
    task.destination_name = TEX_NAME
    task.replace_existing = True
    task.automated = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_asset(f"{TEX_FOLDER}/{TEX_NAME}")
    assert isinstance(tex, unreal.Texture2D)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    assert EAL.save_loaded_asset(tex, False)

    atlas_mat = unreal.load_asset(MAT_ATLAS_PATH)
    assert isinstance(atlas_mat, unreal.Material), f"Missing {MAT_ATLAS_PATH}"
    cutout_mat = build_cutout_master(tex)

    # 1. Commercial storefront panels, posters & interior backdrops (M_GuodaSignAtlas)
    mi_sign = make_instance("MI_WF_CenterSignGlow", atlas_mat, tex, 1750.0, 18.0)
    # 2. Freestanding backlit HC / FOUR SEASONS / Vivienne Westwood cutouts (M_CenterSignCutout)
    mi_cutout = make_instance("MI_WF_CenterLogoCutoutGlow", cutout_mat, tex, 2100.0, 34.0)
    # 3. North facade architectural LED media screen using the atlas tile (bright day, balanced night)
    mi_media = make_instance("MI_WF_CenterMediaGlow", atlas_mat, tex, 2500.0, 22.0)

    # 4. Warm architectural cove strips (hotel 10-bay canopy coffers, L2/L3 dining boxes, atrium & arcade ceilings,
    #    cantilever soffit wash, east/north vertical warm wash ribs, south office lobby ceiling linear strips)
    wf_surface = unreal.load_asset(f"{WF_FOLDER}/M_WF_Surface")
    assert isinstance(wf_surface, unreal.Material), f"Missing {WF_FOLDER}/M_WF_Surface"
    mi_cov_path = f"{WF_FOLDER}/MI_WF_CenterInteriorGlow"
    if EAL.does_asset_exist(mi_cov_path):
        mi_cov = unreal.load_asset(mi_cov_path)
    else:
        mi_cov = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "MI_WF_CenterInteriorGlow", WF_FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    MEL.set_material_instance_parent(mi_cov, wf_surface)
    MEL.set_material_instance_vector_parameter_value(mi_cov, "Tint", unreal.LinearColor(1.0, 0.92, 0.78, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi_cov, "LightTint", unreal.LinearColor(1.0, 0.68, 0.32, 1.0))
    for k, v in [("Rough", 0.35), ("Metal", 0.0), ("Pattern", 0.0), ("DayNits", 520.0), ("NightNits", 30.0), ("RainNits", 12.0)]:
        MEL.set_material_instance_scalar_parameter_value(mi_cov, k, float(v))
    MEL.update_material_instance(mi_cov)
    assert EAL.save_loaded_asset(mi_cov, False)

    return {
        "texture": tex.get_path_name(),
        "sign_instance": mi_sign.get_path_name(),
        "cutout_material": cutout_mat.get_path_name(),
        "cutout_instance": mi_cutout.get_path_name(),
        "media_instance": mi_media.get_path_name(),
        "interior_glow_instance": mi_cov.get_path_name(),
    }


RESULT = main()
