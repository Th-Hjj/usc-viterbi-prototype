"""Import T_Theatre_SignAtlas and save MI_WF_TheatreSignGlow (using M_GuodaSignAtlas).

setup_street_props.py automatically binds /Game/HZD/Materials/WulinDetail/MI_WF_TheatreSignGlow
onto props_lm_hangzhou_theatre's TheatreSignGlow slot.
"""
from pathlib import Path
import unreal

REPO = Path(__file__).resolve().parents[2]
PNG_PATH = REPO / "Art/Source/landmarks/lm_hangzhou_theatre/T_Theatre_SignAtlas.png"
TEX_FOLDER = "/Game/HZD/Assets/landmarks/lm_hangzhou_theatre"
TEX_NAME = "T_Theatre_SignAtlas"
MAT_PATH = "/Game/HZD/Materials/Landmark/M_GuodaSignAtlas"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"
MI_NAME = "MI_WF_TheatreSignGlow"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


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
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    assert EAL.save_loaded_asset(tex, False)

    mat = unreal.load_asset(MAT_PATH)
    assert isinstance(mat, unreal.Material), f"Missing {MAT_PATH}; run build_guoda_ground_sign_material.py first"
    if not EAL.does_directory_exist(WF_FOLDER):
        EAL.make_directory(WF_FOLDER)
    mi_path = f"{WF_FOLDER}/{MI_NAME}"
    if EAL.does_asset_exist(mi_path):
        mi = unreal.load_asset(mi_path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MI_NAME, WF_FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_texture_parameter_value(mi, "SignAtlas", tex)
    MEL.set_material_instance_scalar_parameter_value(mi, "DayNits", 1750.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "NightNits", 42.0)
    MEL.update_material_instance(mi)
    assert EAL.save_loaded_asset(mi, False)
    return {"texture": tex.get_path_name(), "instance": mi.get_path_name()}


RESULT = main()
