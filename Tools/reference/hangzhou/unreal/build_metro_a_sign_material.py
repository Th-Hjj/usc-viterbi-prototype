"""Import T_MetroA_SignAtlas and save MI_WF_MetroASignGlow + MI_WF_MetroACeilingGlow,
and calibrate the Metro A vestibule RectLights so rain_night never blows out white.

setup_street_props.py automatically binds /Game/HZD/Materials/WulinDetail/MI_WF_<SlotName>
onto props_str_metro_a's MetroASignGlow and MetroACeilingGlow slots.
"""
from pathlib import Path
import unreal

REPO = Path(__file__).resolve().parents[2]
PNG_PATH = REPO / "Art/Source/structures/str_metro_a/T_MetroA_SignAtlas.png"
TEX_FOLDER = "/Game/HZD/Assets/structures/str_metro_a"
TEX_NAME = "T_MetroA_SignAtlas"
MAT_ATLAS_PATH = "/Game/HZD/Materials/Landmark/M_GuodaSignAtlas"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"
MI_NAME = "MI_WF_MetroASignGlow"
CEIL_MI_NAME = "MI_WF_MetroACeilingGlow"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _get_or_create_mic(folder, name):
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
    )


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
    if not EAL.does_directory_exist(WF_FOLDER):
        EAL.make_directory(WF_FOLDER)
    mi = _get_or_create_mic(WF_FOLDER, MI_NAME)
    MEL.set_material_instance_parent(mi, atlas_mat)
    MEL.set_material_instance_texture_parameter_value(mi, "SignAtlas", tex)
    MEL.set_material_instance_scalar_parameter_value(mi, "DayNits", 1650.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "NightNits", 20.0)
    MEL.update_material_instance(mi)
    assert EAL.save_loaded_asset(mi, False)

    # Dedicated calibrated 4000K subway ceiling/strip emissive (replaces 280-nit MI_Glow_CeilingGlow!)
    # Gives fresh, clean neutral-white subway illumination contrasting gently with the warm 3000K arcade
    # while staying completely free of rain_night highlight clipping.
    wf_surface = unreal.load_asset(f"{WF_FOLDER}/M_WF_Surface")
    assert isinstance(wf_surface, unreal.Material), f"Missing {WF_FOLDER}/M_WF_Surface"
    ceil_mi = _get_or_create_mic(WF_FOLDER, CEIL_MI_NAME)
    MEL.set_material_instance_parent(ceil_mi, wf_surface)
    MEL.set_material_instance_vector_parameter_value(ceil_mi, "Tint", unreal.LinearColor(0.92, 0.95, 0.98, 1.0))
    MEL.set_material_instance_vector_parameter_value(ceil_mi, "LightTint", unreal.LinearColor(0.93, 0.96, 1.0, 1.0))
    for k, v in [("Rough", 0.35), ("Metal", 0.0), ("Pattern", 0.0), ("DayNits", 420.0), ("NightNits", 18.0), ("RainNits", 8.5)]:
        MEL.set_material_instance_scalar_parameter_value(ceil_mi, k, float(v))
    MEL.update_material_instance(ceil_mi)
    assert EAL.save_loaded_asset(ceil_mi, False)

    # Calibrate the two Metro A vestibule RectLights (entrance wash + lower landing):
    # Previously used M_WF_MetroLightFunction (nightS=1.05 -> 15,300 lm at EV100=4.6!), blowing out the portal white.
    # Switch them to M_WF_InteriorLightFunction (dayS=1.0, nightS=0.11*NightEmissiveScale -> ~540 lm in rain_night)
    # with clean 4000K neutral tint and cast_shadows=False.
    int_lf = unreal.load_asset(f"{WF_FOLDER}/M_WF_InteriorLightFunction")
    ed = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    tuned_lights = []
    if int_lf:
        for lbl, intensity_lm, color_rgb in (
            ("wf_light_bcc1b59b1ad7", 11500.0, (0.94, 0.97, 1.0)),
            ("wf_light_40795784a7aa", 4800.0, (0.94, 0.97, 1.0)),
        ):
            act = next((a for a in ed.get_all_level_actors() if a.get_actor_label() == lbl), None)
            if act:
                rc = act.get_component_by_class(unreal.RectLightComponent)
                if rc:
                    act.modify()
                    rc.modify()
                    rc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
                    rc.set_intensity(intensity_lm)
                    rc.set_light_color(unreal.LinearColor(*color_rgb, 1.0))
                    rc.set_light_function_material(int_lf)
                    rc.set_cast_shadows(False)
                    tuned_lights.append(lbl)

    # Keep str_metro_a Granite natural & warm at night without white blowout
    granite_mi = unreal.load_asset(f"{TEX_FOLDER}/Granite")
    if isinstance(granite_mi, unreal.MaterialInstanceConstant) and granite_mi.parent:
        scalars = {str(n) for n in MEL.get_scalar_parameter_names(granite_mi.parent)}
        if "WashNits" in scalars:
            MEL.set_material_instance_scalar_parameter_value(granite_mi, "WashNits", 1.5)
            MEL.update_material_instance(granite_mi)
            EAL.save_loaded_asset(granite_mi, False)

    return {
        "texture": tex.get_path_name(),
        "sign_instance": mi.get_path_name(),
        "ceiling_instance": ceil_mi.get_path_name(),
        "tuned_lights": tuned_lights,
    }


RESULT = main()
