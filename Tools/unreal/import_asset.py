"""Import or reimport one manifest's FBX with UE 5.9 Interchange."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

import unreal


REPO = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = "Art/Source/calibration/cal_axis/asset.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load_manifest(manifest_path):
    path = (REPO / manifest_path).resolve(strict=True)
    require(path.is_relative_to(REPO / "Art/Source"), f"Expected an Art/Source manifest: {path}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    settings = manifest["export"]
    require((settings["format"], settings["lod"], settings["collision"]) == ("FBX", "LOD0", "none"),
            "This import preset supports static FBX meshes with LOD0 and independent collision.")
    fbx = (REPO / settings["file"]).resolve(strict=True)
    require(fbx.suffix.lower() == ".fbx" and fbx.is_relative_to(REPO / "Art/Exports"),
            f"Expected an FBX under Art/Exports: {fbx}")
    return manifest, fbx


def make_pipeline(asset):
    pipe = unreal.InterchangeGenericAssetsPipeline()
    pipe.asset_name = asset["ue"]["asset_name"]
    pipe.scene_name_sub_folder = False
    pipe.asset_type_sub_folders = False
    pipe.import_offset_uniform_scale = 1.0
    pipe.common_meshes_properties.import_lods = False
    pipe.common_meshes_properties.bake_meshes = True
    # Vertex colours carry per-building facade data on generated blockouts; keep what the file has.
    pipe.common_meshes_properties.vertex_color_import_option = unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE
    mesh = pipe.mesh_pipeline
    mesh.import_static_meshes = True
    mesh.import_skeletal_meshes = False
    mesh.import_geometry_caches = False
    mesh.build_nanite = asset["ue"]["nanite"]
    mesh.collision = False
    mesh.fallback_collision_type = unreal.InterchangeMeshCollision.NONE
    material = pipe.material_pipeline
    material.import_materials = True
    material.create_new_materials = True
    material.reuse_existing_materials = True
    material.search_location = unreal.InterchangeMaterialSearchLocation.LOCAL
    material.identify_duplicate_materials = False
    material.texture_pipeline.import_textures = False
    return pipe


def content_names(assets, folder):
    if not assets.does_directory_exist(folder):
        return set()
    return {str(p).split(".", 1)[0] for p in assets.list_assets(folder, recursive=True,
                                                                  include_folder=False)}


def ensure_slot_materials(assets, slots):
    """Create a plain material for every manifest slot that has none yet.

    A reimport reuses materials it finds beside the mesh but does not create materials for
    slots added to the source since the first import; those slots would come back empty.
    """
    created = []
    for slot in slots:
        if assets.does_asset_exist(slot["ue_material"]):
            continue
        folder, name = slot["ue_material"].rsplit("/", 1)
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
        require(material, f"Could not create {slot['ue_material']}")
        colour = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -300, 0)
        r, g, b = slot.get("rgba", [0.5, 0.5, 0.5, 1.0])[:3]
        colour.set_editor_property("constant", unreal.LinearColor(r, g, b, 1.0))
        unreal.MaterialEditingLibrary.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
        unreal.MaterialEditingLibrary.recompile_material(material)
        require(assets.save_loaded_asset(material, False), f"Could not save {slot['ue_material']}")
        created.append(slot["ue_material"])
    return created


def import_mesh(asset, fbx):
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    folder = asset["ue"]["content_path"].rstrip("/")
    name = asset["ue"]["asset_name"]
    target = folder + "/" + name
    slots = sorted(asset["material_slots"], key=lambda slot: slot["slot"])
    require([s["slot"] for s in slots] == list(range(len(slots))), "Manifest material indices contain gaps")
    require(folder.startswith("/Game/USC/Assets/") and "/" not in name, f"Invalid mesh destination: {target}")
    require(all(s["ue_material"] == folder + "/" + s["name"] for s in slots),
            "This preset imports FBX materials beside the mesh under their slot names.")
    expected = {target, *(s["ue_material"] for s in slots)}
    require(len(expected) == len(slots) + 1, "Mesh and material asset names must be distinct")
    before = content_names(assets, folder)
    current = assets.load_asset(target) if assets.does_asset_exist(target) else None
    mode = "reimport" if current else "initial"
    pipeline = make_pipeline(asset)
    parameters = unreal.ImportAssetParameters()
    parameters.is_automated = True
    parameters.replace_existing = True
    parameters.destination_name = name
    parameters.override_pipelines = [unreal.SoftObjectPath(pipeline.get_path_name())]
    input_hash = hashlib.sha256(fbx.read_bytes()).hexdigest()
    if current:
        ensure_slot_materials(assets, slots)
        require(isinstance(current, unreal.StaticMesh), f"Cannot reimport {target} as a StaticMesh")
        old_data = current.get_editor_property("asset_import_data")
        require(isinstance(old_data, unreal.InterchangeAssetImportData), "Expected native Interchange import data")
        require(Path(old_data.get_first_filename()).resolve() == fbx, "Stored FBX differs from the manifest")
        imported = manager.reimport_asset(current, parameters)
    else:
        source = manager.create_source_data(str(fbx))
        imported = manager.import_asset(folder, source, parameters)
    require(imported, f"Interchange returned no objects for {target}")
    imported_names = {obj.get_outermost().get_name() for obj in imported}
    require(target in imported_names and imported_names <= expected, f"Unexpected import result: {imported_names}")
    mesh = assets.load_asset(target)
    require(isinstance(mesh, unreal.StaticMesh) and mesh.get_path_name() == target + "." + name,
            f"Mesh was not built at {target}")
    require(current is None or current == mesh, "Reimport changed the mesh object")
    data = mesh.get_editor_property("asset_import_data")
    require(isinstance(data, unreal.InterchangeAssetImportData), "Missing native Interchange import data")
    require(Path(data.get_first_filename()).resolve() == fbx, "Imported FBX differs from the manifest")
    actual_slots = mesh.get_editor_property("static_materials")
    require(len(actual_slots) == len(slots), "StaticMesh material slot count differs from the manifest")
    materials = []
    asset_id = asset["asset_id"]
    for index, slot in enumerate(slots):
        actual = actual_slots[index]
        material = actual.get_editor_property("material_interface")
        slot_name = slot["name"]
        require(str(actual.get_editor_property("material_slot_name")) == slot_name,
                f"Material slot {index} should be {slot_name}")
        allowed_mats = {
            slot["ue_material"],
            f"/Game/USC/Materials/Arch/{asset_id}/MI_Arch_{slot_name}",
            f"/Game/USC/Materials/Arch/{asset_id}/M_Arch_{slot_name}",
            f"/Game/USC/Materials/EQuadDetail/MI_WF_{slot_name}",
            f"/Game/USC/Materials/Props/MI_Glow_{slot_name}",
        }
        mat_pkg = material.get_outermost().get_name() if material else None
        is_bespoke_arch = bool(mat_pkg and mat_pkg.startswith(f"/Game/USC/Materials/Arch/{asset_id}/"))
        require(mat_pkg in allowed_mats or is_bespoke_arch,
                f"Slot {slot_name} resolved to unexpected material {mat_pkg}; expected one of {sorted(allowed_mats)} or /Game/USC/Materials/Arch/{asset_id}/*")
        materials.append(material)
    require(meshes.get_lod_count(mesh) == 1, "Expected exactly one imported LOD")
    require(mesh.get_editor_property("nanite_settings").get_editor_property("enabled") == asset["ue"]["nanite"],
            "Nanite setting differs from manifest")
    if asset["ue"]["nanite"]:
        # Preserve 100% fallback triangles so UseComplexAsSimple collision (e.g. ride surface)
        # and Hardware Ray Tracing / Lumen proxy meshes never simplify or degrade on reimport.
        nanite_settings = mesh.get_editor_property("nanite_settings")
        nanite_settings.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
        nanite_settings.set_editor_property("fallback_percent_triangles", 1.0)
        nanite_settings.set_editor_property("fallback_relative_error", 0.0)
        meshes.set_nanite_settings(mesh, nanite_settings, apply_changes=True)
    require(meshes.get_simple_collision_count(mesh) == 0 and meshes.get_convex_collision_count(mesh) == 0,
            "Unexpected simple or convex collision")
    is_landmark = asset_id.startswith(("lm_", "str_"))
    is_blockout = asset_id.startswith("blk_")
    for section in range(mesh.get_num_sections(0)):
        if not is_landmark and not is_blockout and meshes.is_section_collision_enabled(mesh, 0, section):
            meshes.enable_section_collision(mesh, False, 0, section)
            require(not meshes.is_section_collision_enabled(mesh, 0, section),
                    f"Section {section} still has complex collision enabled")
        sec_mat = mesh.get_material(meshes.get_lod_material_slot(mesh, 0, section))
        if sec_mat:
            base_mat = sec_mat.get_base_material() if hasattr(sec_mat, "get_base_material") else sec_mat
            if base_mat.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_TRANSLUCENT:
                if meshes.is_section_cast_shadow_enabled(mesh, 0, section):
                    meshes.enable_section_cast_shadow(mesh, False, 0, section)
    collision = {}
    if is_landmark:
        collision = runpy.run_path(str(Path(__file__).with_name("landmark_collision.py")))["restore_collision"](mesh, asset)
    elif is_blockout:
        runpy.run_path(str(Path(__file__).with_name("blockout_collision.py")))["enable_collision"](mesh)
    verts = mesh.get_num_vertices(0)
    sections = mesh.get_num_sections(0)
    require(verts > 0 and sections > 0, f"Empty render data on {target}")
    for obj in [*materials, mesh]:
        require(assets.save_loaded_asset(obj, False), f"Could not save {obj.get_path_name()}")
    after = content_names(assets, folder)
    require(expected <= after and (after - before) <= expected, f"Unexpected assets in {folder}: {after - expected}")
    require(hashlib.sha256(fbx.read_bytes()).hexdigest() == input_hash, "FBX changed during import")
    translator = data.get_translator_settings()
    stored = next(p for p in data.get_pipelines() if isinstance(p, unreal.InterchangeGenericAssetsPipeline))
    return {
        "mode": mode, "asset_id": asset_id, "asset": mesh.get_path_name(), "source": str(fbx.relative_to(REPO)),
        "verts": verts, "render_sections": sections, "collision": collision,
        "fbx_sha256": input_hash, "material_paths": [m.get_path_name() for m in materials],
        "source_mesh_lods": 1, "nanite": asset["ue"]["nanite"],
        "import_offset_uniform_scale": stored.import_offset_uniform_scale,
        "convert_scene": translator.get_editor_property("convert_scene"),
        "force_front_x_axis": translator.get_editor_property("force_front_x_axis"),
        "convert_scene_unit": translator.get_editor_property("convert_scene_unit"),
    }


def main(manifest_path=None, review_run=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=os.environ.get("USC_ASSET_MANIFEST", DEFAULT_MANIFEST))
    args, _ = parser.parse_known_args(sys.argv[1:])
    asset, fbx = load_manifest(manifest_path or args.manifest)
    project_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    require(project_dir == REPO / "Game", f"Wrong open project: {project_dir}")
    require(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world() is None,
            "Stop PIE before importing")
    evidence = runpy.run_path(str(REPO / "Tools/workflows/landmark_evidence.py"))
    folder = evidence["review_dir"](REPO, asset["asset_id"], review_run) if review_run else None
    result = import_mesh(asset, fbx)
    if asset["ue"].get("split_translucency"):
        result["render_parts"] = runpy.run_path(str(Path(__file__).with_name("landmark_render_parts.py")))["refresh"](asset, rebuild=True)
    if folder:
        result["run_id"] = review_run
        evidence["save_json"](folder / "import.json", result)
    report = project_dir / "Saved/Setup" / f"G-import-{asset['asset_id']}-{result['mode']}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    temp = report.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    temp.replace(report)
    print(f"Imported {result['asset']}. Evidence: {report}")
    return result


if __name__ == "__main__":
    RESULT = main()
