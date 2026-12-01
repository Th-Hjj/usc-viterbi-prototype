"""Build M_GuodaSignAtlas, import T_Guoda_StorefrontAtlas, and save MI_WF_GuodaStorefrontSignGlow.

setup_street_props.py automatically binds /Game/HZD/Materials/WulinDetail/MI_WF_<SlotName>
for any *Glow slot, so saving MI_WF_GuodaStorefrontSignGlow makes textured real-brand signage
persistent across every rebuild and reimport.
"""
from pathlib import Path
import unreal

REPO = Path(__file__).resolve().parents[2]
PNG_PATH = REPO / "Art/Source/landmarks/lm_guoda_city_plaza/T_Guoda_StorefrontAtlas.png"
TEX_FOLDER = "/Game/HZD/Assets/landmarks/lm_guoda_city_plaza"
TEX_NAME = "T_Guoda_StorefrontAtlas"
MAT_FOLDER = "/Game/HZD/Materials/Landmark"
MAT_NAME = "M_GuodaSignAtlas"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"
MI_NAME = "MI_WF_GuodaStorefrontSignGlow"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def import_atlas_texture():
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
    assert isinstance(tex, unreal.Texture2D), f"Failed to import {TEX_FOLDER}/{TEX_NAME}"
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR)
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    assert EAL.save_loaded_asset(tex, False)
    return tex


def build_master_material(default_tex):
    path = f"{MAT_FOLDER}/{MAT_NAME}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MAT_NAME, MAT_FOLDER, unreal.Material, unreal.MaterialFactoryNew()
        )
    assert mat is not None

    def node(cls, x, y, **props):
        ex = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    tex_p = node(unreal.MaterialExpressionTextureSampleParameter2D, -900, -120, parameter_name="SignAtlas")
    tex_p.set_editor_property("texture", default_tex)

    day_nits = node(unreal.MaterialExpressionScalarParameter, -900, 180, parameter_name="DayNits", default_value=1900.0)
    night_nits = node(unreal.MaterialExpressionScalarParameter, -900, 280, parameter_name="NightNits", default_value=44.0)

    mpc = unreal.load_asset("/Game/HZD/Materials/MPC_Weather")
    night_l = node(unreal.MaterialExpressionCollectionParameter, -900, 380)
    night_l.set_editor_property("collection", mpc)
    night_l.set_editor_property("parameter_name", "NightLights")
    night_s = node(unreal.MaterialExpressionCollectionParameter, -900, 480)
    night_s.set_editor_property("collection", mpc)
    night_s.set_editor_property("parameter_name", "NightEmissiveScale")

    # BaseColor = RGB; Roughness = lerp(0.52, 0.20, Alpha); Emissive = RGB * Alpha * day/night nits
    MEL.connect_material_property(tex_p, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    rough_cu = node(
        unreal.MaterialExpressionCustom, -420, -40, description="SignRoughness",
        code="return lerp(0.54, 0.20, saturate(Mask));",
        output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    pin_m = unreal.CustomInput()
    pin_m.set_editor_property("input_name", "Mask")
    rough_cu.set_editor_property("inputs", [pin_m])
    MEL.connect_material_expressions(tex_p, "A", rough_cu, "Mask")
    MEL.connect_material_property(rough_cu, "", unreal.MaterialProperty.MP_ROUGHNESS)

    spec_c = node(unreal.MaterialExpressionConstant, -420, 60, r=0.35)
    MEL.connect_material_property(spec_c, "", unreal.MaterialProperty.MP_SPECULAR)

    em_cu = node(
        unreal.MaterialExpressionCustom, -420, 220, description="SignEmissive",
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


def build_instance(mat, tex):
    if not EAL.does_directory_exist(WF_FOLDER):
        EAL.make_directory(WF_FOLDER)
    mi_path = f"{WF_FOLDER}/{MI_NAME}"
    if EAL.does_asset_exist(mi_path):
        mi = unreal.load_asset(mi_path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MI_NAME, WF_FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    assert mi is not None
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_texture_parameter_value(mi, "SignAtlas", tex)
    MEL.set_material_instance_scalar_parameter_value(mi, "DayNits", 1900.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "NightNits", 42.0)
    MEL.update_material_instance(mi)
    assert EAL.save_loaded_asset(mi, False)
    return mi


def main():
    tex = import_atlas_texture()
    mat = build_master_material(tex)
    mi = build_instance(mat, tex)
    return {"texture": tex.get_path_name(), "material": mat.get_path_name(), "instance": mi.get_path_name()}


RESULT = main()
