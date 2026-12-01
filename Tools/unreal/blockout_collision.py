"""Wheel and camera collision for the generated district surface."""
import unreal


# Painted marks, tree crowns and fountain jets are not things a wheel or the camera should touch.
NO_COLLISION_SLOTS = ("BlkMarkWhite", "BlkMarkYellow", "BlkLeaves", "BlkJet")


def enable_collision(mesh):
    """The blockout is ridden on directly, so its render triangles are its collision."""
    meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    slot_names = [str(m.get_editor_property("material_slot_name")) for m in mesh.get_editor_property("static_materials")]
    changed = False
    pattern = 0
    for section in range(mesh.get_num_sections(0)):
        # A slot with no faces has no section, so sections and slots do not share an index.
        slot = meshes.get_lod_material_slot(mesh, 0, section)
        wanted = slot_names[slot] not in NO_COLLISION_SLOTS if 0 <= slot < len(slot_names) else True
        pattern |= int(wanted) << section
        if meshes.is_section_collision_enabled(mesh, 0, section) != wanted:
            meshes.enable_section_collision(mesh, wanted, 0, section)
            changed = True
    # UE 5.9 Preview 2 cooks the collision when the mesh is built and caches it under a key that leaves
    # out the per-section switches: changing them alone keeps serving the old collision, even after a
    # restart (measured 2026-11-24: kerbs stayed without collision and paint kept it). The pattern of
    # switches is therefore folded into a build setting the key does include, by an amount too small
    # to matter, so every pattern gets its own build.
    settings = meshes.get_lod_build_settings(mesh, 0)
    scale = 1.0 + (1 + pattern) * 1e-6
    if abs(settings.get_editor_property("distance_field_resolution_scale") - scale) > 4e-7:
        settings.set_editor_property("distance_field_resolution_scale", scale)
        meshes.set_lod_build_settings(mesh, 0, settings)
        changed = True
    body = mesh.get_editor_property("body_setup")
    if body.get_editor_property("collision_trace_flag") != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        changed = True
    if changed:
        if not unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_loaded_asset(mesh, False):
            raise RuntimeError("Could not save the blockout mesh")
