"""Import T_ZhejiangGrandHotel_SignAtlas (never_stream=True) and build/save WulinDetail glow MICs
for lm_zhejiang_grand_hotel:
  - MI_WF_ZhejiangSignGlow       (M_GuodaSignAtlas, 4K RGBA storefront fascias, KFC lightbox & lobby mural)
  - MI_WF_ZhejiangLogoCutoutGlow (M_CenterSignCutout, freestanding white cutout signs: crown, canopy, ZARA, 肯德基)
  - MI_WF_ZhejiangInteriorGlow   (M_WF_Surface, 2900K warm GI interior ceiling coves & forecourt floor linear lights)
  - MI_WF_ZhejiangTowerStripGlow (M_WF_Surface, warm gold vertical tower LED strips & canopy ribbon accents)
  - MI_WF_ZhejiangPortalGlow     (M_WF_Surface, warm golden starry fairy lights & linear soffit bars under canopy)

setup_street_props.py automatically binds /Game/HZD/Materials/WulinDetail/MI_WF_<SlotName>
for every *Glow slot onto props_lm_zhejiang_grand_hotel.
"""
from pathlib import Path
import unreal

REPO = Path(__file__).resolve().parents[2]
PNG_PATH = REPO / "Art/Source/landmarks/lm_zhejiang_grand_hotel/T_ZhejiangGrandHotel_SignAtlas.png"
TEX_FOLDER = "/Game/HZD/Assets/landmarks/lm_zhejiang_grand_hotel"
TEX_NAME = "T_ZhejiangGrandHotel_SignAtlas"
MAT_ATLAS_PATH = "/Game/HZD/Materials/Landmark/M_GuodaSignAtlas"
MAT_CUTOUT_PATH = "/Game/HZD/Materials/Landmark/M_CenterSignCutout"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def make_atlas_instance(mi_name, parent_mat, tex, day_nits, night_nits):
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


def make_surface_glow_instance(mi_name, wf_surface, tint, light_tint, day_nits, night_nits, rain_nits, rough=0.35, metal=0.0):
    mi_path = f"{WF_FOLDER}/{mi_name}"
    if EAL.does_asset_exist(mi_path):
        mi = unreal.load_asset(mi_path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, WF_FOLDER, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    MEL.set_material_instance_parent(mi, wf_surface)
    MEL.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*tint, 1.0))
    MEL.set_material_instance_vector_parameter_value(mi, "LightTint", unreal.LinearColor(*light_tint, 1.0))
    for k, v in [
        ("Rough", rough), ("Metal", metal), ("Pattern", 0.0),
        ("DayNits", day_nits), ("NightNits", night_nits), ("RainNits", rain_nits),
    ]:
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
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
    cutout_mat = unreal.load_asset(MAT_CUTOUT_PATH)
    wf_surface = unreal.load_asset(f"{WF_FOLDER}/M_WF_Surface")
    assert isinstance(atlas_mat, unreal.Material), f"Missing {MAT_ATLAS_PATH}"
    assert isinstance(cutout_mat, unreal.Material), f"Missing {MAT_CUTOUT_PATH}"
    assert isinstance(wf_surface, unreal.Material), f"Missing {WF_FOLDER}/M_WF_Surface"

    # 1. Commercial storefront panels, KFC corner lightbox, lobby landscape mural & bespoke shop interiors
    #    Rich, warm, inviting grand-hotel presence at night (not dim!)
    mi_sign = make_atlas_instance("MI_WF_ZhejiangSignGlow", atlas_mat, tex, 1850.0, 28.0)

    # 2. Freestanding backlit white cutout letters (tower crown 浙江大酒店, canopy sign, ZARA, 肯德基)
    mi_cutout = make_atlas_instance("MI_WF_ZhejiangLogoCutoutGlow", cutout_mat, tex, 2100.0, 68.0)

    # 3. 2850K warm architectural interior ceiling light coves & forecourt floor linear bars (radiant Lumen GI!)
    mi_interior = make_surface_glow_instance(
        "MI_WF_ZhejiangInteriorGlow", wf_surface,
        tint=(1.0, 0.92, 0.76),
        light_tint=(1.0, 0.68, 0.28),
        day_nits=600.0, night_nits=46.0, rain_nits=22.0,
    )

    # 4. Iconic 13 vertical warm-gold tower LED ribs + spine crown ribs + sculptural wave accents + podium cornice halo
    mi_strip = make_surface_glow_instance(
        "MI_WF_ZhejiangTowerStripGlow", wf_surface,
        tint=(0.68, 0.60, 0.48),
        light_tint=(1.0, 0.68, 0.22),
        day_nits=0.0, night_nits=98.0, rain_nits=60.0,
        rough=0.32, metal=0.25,
    )

    # 5. Warm golden-amber starry fairy lights & linear soffit bars under canopy + KFC glowing orange portal frame
    mi_portal = make_surface_glow_instance(
        "MI_WF_ZhejiangPortalGlow", wf_surface,
        tint=(0.98, 0.56, 0.20),
        light_tint=(1.0, 0.58, 0.16),
        day_nits=560.0, night_nits=68.0, rain_nits=38.0,
        rough=0.28, metal=0.0,
    )

    return {
        "texture": tex.get_path_name(),
        "sign": mi_sign.get_path_name(),
        "cutout": mi_cutout.get_path_name(),
        "interior": mi_interior.get_path_name(),
        "strip": mi_strip.get_path_name(),
        "portal": mi_portal.get_path_name(),
    }


RESULT = main()
