"""Build opaque and glass render assets from the imported, unmodified LOD0.

Full FBX slot names remain authoritative for imports and LookDev. The level's original
field keeps the opaque body. Its attached glass field uses the same world transforms.
"""
from pathlib import Path
import runpy
import sys

import unreal


def far_cards():
    """Tools/unreal/far_cards.py. A body that has far cards shows <Opaque>_NoFine and has two more attached
    fields, <label>_fine and <label>_farcard; this file hands those to that tool rather than knowing about them."""
    folder = str(Path(__file__).parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import far_cards as module
    return module


def slot_names(mesh):
    return [str(s.material_slot_name) for s in mesh.static_materials]


def overrides_for(actor):
    if not actor or not actor.instances.static_mesh:
        return {}
    comp = actor.instances
    return {name: mat for name, mat in zip(slot_names(comp.static_mesh),
                                            comp.get_editor_property("override_materials")) if mat}


def measure_nanite_pixels(actor):
    """Read two GPU depth captures of this one actor with the Nanite show flag on/off."""
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    target = actor.get_actor_bounds(False)
    center, extent = target
    distance = max(extent.x, extent.y, extent.z) * 3
    location = center + unreal.Vector(distance, distance, distance * .45)
    direction = unreal.MathLibrary.find_look_at_rotation(location, center)
    selected = editor.get_selected_level_actors()
    camera = editor.spawn_actor_from_class(unreal.SceneCapture2D, location, direction, transient=True)
    lib = unreal.RenderingLibrary
    rt = lib.create_render_target2d(actor, 96, 96, unreal.TextureRenderTargetFormat.RTF_RGBA32F)
    try:
        capture = camera.get_component_by_class(unreal.SceneCaptureComponent2D)
        capture.capture_every_frame = False
        capture.capture_on_movement = False
        capture.texture_target = rt
        capture.capture_source = unreal.SceneCaptureSource.SCS_SCENE_DEPTH
        capture.primitive_render_mode = unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
        capture.show_only_actor_components(actor)
        counts = {}
        for enabled in (True, False):
            capture.set_editor_property("show_flag_settings", [
                unreal.EngineShowFlagsSetting(show_flag_name="NaniteMeshes", enabled=enabled)])
            capture.capture_scene()
            pixels = lib.read_render_target_raw(actor, rt, normalize=False)
            counts["nanite_on" if enabled else "nanite_off"] = sum(0 < p.r < distance * 5 for p in pixels)
        return counts
    finally:
        editor.destroy_actor(camera)
        editor.set_selected_level_actors(selected)
        lib.release_render_target2d(rt)


def verify_placed(asset):
    """Read back the saved instance fields and check which GPU path draws the body."""
    label = "props_" + asset["asset_id"]
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    field, glass = [next(a for a in actors if a.get_actor_label() == name)
                    for name in (label, label + "_glass")]
    if glass.get_attach_parent_actor() != field:
        raise RuntimeError(f"Detached glass on {label}")
    base = asset["ue"]["content_path"] + "/" + asset["ue"]["asset_name"]
    source = unreal.load_asset(base)
    mats = {}
    blends = {}
    sizes = {}
    placements = []
    cards = None
    for actor, suffix in ((field, "_Opaque"), (glass, "_Glass")):
        comp = actor.instances
        mesh = comp.static_mesh
        expected = base + suffix
        is_body = actor == field
        if is_body and mesh.get_outermost().get_name() == far_cards().names_for(unreal.load_asset(expected))["nofine"]:
            # the body minus its fine parts; far_cards.verify checks the three pieces add up to the Opaque part
            cards = far_cards().verify(label)
        elif mesh.get_outermost().get_name() != expected:
            raise RuntimeError(f"Unexpected rendered mesh {mesh.get_path_name()} for {label}")
        if mesh.has_valid_nanite_data() != is_body:
            raise RuntimeError(f"Unexpected Nanite resources on {expected}")
        for i, name in enumerate(slot_names(mesh)):
            mat = comp.get_material(i)
            if name in mats or not mat:
                raise RuntimeError(f"Invalid runtime material assignment on {expected}.{name}")
            blend = mat.get_blend_mode()
            opaque = blend in (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
            if opaque != is_body:
                raise RuntimeError(f"Material {expected}.{name} has the wrong blend mode for its render part: {blend}")
            mats[name] = mat.get_path_name()
            blends[name] = str(blend)
        sizes[suffix] = mesh.get_num_triangles(0) + (cards["fine_triangles"] if cards and is_body else 0)
        poses = []
        for i in range(comp.get_instance_count()):
            t = comp.get_instance_transform(i, world_space=True)
            poses.append([list(t.translation.to_tuple()), list(t.rotation.to_tuple()), list(t.scale3d.to_tuple())])
        placements.append(poses)
    if placements[0] != placements[1] or not placements[0]:
        raise RuntimeError(f"Glass and body instance poses differ on {label}")
    if set(mats) != set(slot_names(source)) or sum(sizes.values()) != source.get_num_triangles(0):
        raise RuntimeError(f"Missing material slots or triangles on {label}")
    pixels = measure_nanite_pixels(field)
    if not pixels["nanite_on"] or pixels["nanite_off"]:
        raise RuntimeError(f"Opaque geometry is not drawing exclusively through Nanite on {label}: {pixels}")
    return {"triangles": sizes, "depth_pixels": pixels, "materials": mats,
            "blend_modes": blends, "world_transforms": placements[0], "far_cards": cards}


def build_part(source, path, keep, nanite, asset, rebuild):
    assets = unreal.EditorAssetLibrary
    part = assets.load_asset(path) if assets.does_asset_exist(path) else None
    names = slot_names(source)
    wanted = [names[i] for i in keep]
    if not rebuild and part and slot_names(part) == wanted:
        return part

    # Split the editable source, preserving its authored UVs/normals before Nanite
    # quantization. The static mesh builder removes degenerates just as on import.
    read = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL)
    geometry = unreal.GeometryScript_AssetUtils
    dyn, ok = geometry.copy_mesh_from_static_mesh_v2(
        source, unreal.DynamicMesh(), unreal.GeometryScriptCopyMeshFromAssetOptions(), read, False)
    success = unreal.GeometryScriptOutcomePins.SUCCESS
    if ok != success:
        raise RuntimeError(f"Could not read LOD0 of {source.get_path_name()}")
    for i in range(len(names)):
        if i not in keep:
            dyn.delete_triangles_by_material_id(i)
    for new, old in enumerate(keep):
        if new != old:
            dyn.remap_material_i_ds(old, new)
    if dyn.get_triangle_count() == 0:
        raise RuntimeError(f"No triangles assigned to {wanted}")

    ns = source.get_editor_property("nanite_settings").copy()
    ns.enabled = nanite
    if not part:
        opts = unreal.GeometryScriptCreateNewStaticMeshAssetOptions(enable_collision=False)
        part, ok = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dyn, path, opts)
        if ok != success:
            raise RuntimeError(f"Could not create {path}")
    opts = unreal.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True, new_material_slot_names=wanted,
        new_materials=[source.get_material(i) for i in keep],
        apply_nanite_settings=True, new_nanite_settings=ns, emit_transaction=False)
    _, ok = geometry.copy_mesh_to_static_mesh(dyn, part, opts, unreal.GeometryScriptMeshWriteLOD(), False)
    if ok != success or slot_names(part) != wanted or not 0 < part.get_num_triangles(0) <= dyn.get_triangle_count():
        raise RuntimeError(f"Could not preserve LOD0 on {path}: {ok}, "
                           f"{part.get_num_triangles(0)}/{dyn.get_triangle_count()} triangles, {slot_names(part)}")
    collision = runpy.run_path(str(Path(__file__).with_name("landmark_collision.py")))
    collision["restore_collision"](part, asset)
    if not nanite:
        subsystem = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        for section in range(part.get_num_sections(0)):
            subsystem.enable_section_cast_shadow(part, False, 0, section)
    if not assets.save_loaded_asset(part, False):
        raise RuntimeError(f"Could not save {path}")
    return part


def refresh(asset, rebuild=True, transforms=None, overrides=None):
    """Regenerate after import, or rebind by slot name after placement / LookDev."""
    ue = asset["ue"]
    source_path = ue["content_path"] + "/" + ue["asset_name"]
    source = unreal.load_asset(source_path)
    names = slot_names(source)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    label = "props_" + asset["asset_id"]
    field = by_label.get(label)
    glass = by_label.get(label + "_glass")
    # Far cards come off first so everything below sees the plain Opaque body, and go back on at the end if they
    # still match it (a re-import that changed the mesh leaves them off; far_cards.refresh rebuilds them).
    had_cards = bool(field and field.instances.static_mesh) and far_cards().revert(label, save=False, keep_actors=True)["had_cards"]
    current = field.instances.static_mesh if field else None
    current_path = current.get_outermost().get_name() if current else None
    owns_field = current_path in (None, source_path, source_path + "_Opaque")
    # Importing a source asset alone must not replace an independently authored
    # mesh (for example the older EQuad Finish layer) on the same actor label.
    existing = overrides_for(glass) if owns_field else {}
    if owns_field:
        existing.update(overrides_for(field))
    existing.update(overrides or {})
    declared = set(ue["split_translucency"])
    if declared.difference(names):
        raise ValueError(f"Unknown translucent slots for {label}: {declared.difference(names)}")
    supported = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
    transparent = []
    for i, n in enumerate(names):
        material = existing.get(n, source.get_material(i))
        if not material:
            raise RuntimeError(f"No effective material for {label}.{n}")
        if n in declared or material.get_blend_mode() not in supported:
            transparent.append(i)
    opaque = [i for i in range(len(names)) if i not in transparent]
    if not opaque or not transparent:
        raise RuntimeError(f"Expected both opaque body and glass materials for {label}")
    parts = [build_part(source, source_path + suffix, keep, nanite, asset, rebuild)
             for suffix, keep, nanite in (("_Opaque", opaque, True), ("_Glass", transparent, False))]
    if sum(p.get_num_triangles(0) for p in parts) != source.get_num_triangles(0):
        raise RuntimeError(f"Partition triangle counts {[p.get_num_triangles(0) for p in parts]} "
                           f"differ from {source.get_num_triangles(0)} on {label}")
    report = {"source_triangles": source.get_num_triangles(0), "parts": {}}
    for part in parts:
        report["parts"][part.get_name()] = {"triangles": part.get_num_triangles(0), "slots": slot_names(part),
                                             "built_nanite": bool(part.has_valid_nanite_data())}
    if not parts[0].has_valid_nanite_data() or parts[1].has_valid_nanite_data():
        raise RuntimeError(f"Unexpected Nanite resource state: {report}")
    if not field or (not owns_field and transforms is None and not overrides):
        if had_cards:
            report["far_cards"] = far_cards().replace_after(label)
        return report
    if transforms is None:
        transforms = [field.instances.get_instance_transform(i, world_space=True)
                      for i in range(field.get_instance_count())]
    if not glass:
        glass = actors.spawn_actor_from_class(unreal.USCPropField, field.get_actor_location())
        glass.set_actor_label(label + "_glass")
        glass.set_editor_property("tags", ["USC.Props", "USC.LandmarkGlass"])
        glass.set_editor_property("is_spatially_loaded", field.get_editor_property("is_spatially_loaded"))
        glass.set_folder_path(field.get_folder_path())
        rule = unreal.AttachmentRule.KEEP_WORLD
        if not glass.attach_to_actor(field, "", rule, rule, rule, False):
            raise RuntimeError(f"Could not attach glass field to {label}")
    for owner, part in zip((field, glass), parts):
        comp = owner.instances
        comp.modify()
        comp.set_editor_property("override_materials", [])
        owner.set_instances(part, transforms)
        for i, name in enumerate(slot_names(part)):
            mat = existing.get(name)
            if mat:
                comp.set_material(i, mat)
            if owner == field and comp.get_material(i).get_blend_mode() not in supported:
                raise RuntimeError(f"Incompatible opaque override: {name}")
    glass.instances.set_collision_profile_name(field.instances.get_collision_profile_name())
    glass.instances.set_editor_property("cast_shadow", False)
    glass.instances.set_editor_property("affect_distance_field_lighting", False)
    glass.instances.set_editor_property("visible_in_ray_tracing", False)
    report["instances_per_part"] = len(transforms)
    if not unreal.EditorLoadingAndSavingUtils.save_packages([field.get_package(), glass.get_package()], True):
        raise RuntimeError(f"Could not persist render fields for {label}")
    if had_cards:
        report["far_cards"] = far_cards().replace_after(label)
    return report
