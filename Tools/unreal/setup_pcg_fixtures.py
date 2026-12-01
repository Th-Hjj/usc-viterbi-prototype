"""Place the saved input spline, exclusion landmark and PCG volume in L_Validation."""

import json
from pathlib import Path

import unreal


MAP = "/Game/USC/Maps/L_Validation"
GRAPH = "/Game/USC/PCG/PCG_Val_AlongSpline"
LANDMARK_ID = "prop.val.pcg-landmark"
SPLINE_TAG = "USC.Val.Spline"
HOST_TAG = "USC.Val.PCG"
SEED = 1771


def add_tag(actor, tag):
    tags = list(actor.get_editor_property("tags"))
    if tag not in [str(existing) for existing in tags]:
        actor.set_editor_property("tags", tags + [unreal.Name(tag)])


def find_or_place(editor, actors, matches, cls, position, label):
    candidates = [a for a in actors if matches(a)]
    if len(candidates) > 1:
        raise RuntimeError(f"Multiple actors match {label}")
    if candidates:
        actor = candidates[0]
    else:
        actor = editor.spawn_actor_from_class(cls, position)
        if actor is None:
            raise RuntimeError(f"Could not place {label}")
        actor.set_actor_label(label)
    actor.modify()
    actor.set_editor_property("is_spatially_loaded", False)
    actor.set_actor_location(position, False, False)
    return actor


def input_spline(editor, actors):
    actor = find_or_place(editor, actors, lambda a: a.actor_has_tag(SPLINE_TAG),
                          unreal.Actor, unreal.Vector(0, 5000, 0), "Validation Input Spline")
    add_tag(actor, SPLINE_TAG)
    spline = actor.get_component_by_class(unreal.SplineComponent)
    if spline is None:
        # This editor API calls AddInstanceComponent so the spline is serialized with the actor.
        subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        handles = subsystem.k2_gather_subobject_data_for_instance(actor)
        params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.SplineComponent)
        _, reason = subsystem.add_new_subobject(params)
        spline = actor.get_component_by_class(unreal.SplineComponent)
        if spline is None:
            raise RuntimeError(f"Could not add persistent input spline: {reason}")
    spline.modify()
    world = unreal.SplineCoordinateSpace.WORLD
    spline.set_closed_loop(False, False)
    spline.set_spline_points([unreal.Vector(0, 5000, 0), unreal.Vector(10000, 5000, 0)], world, False)
    for index in range(2):
        spline.set_spline_point_type(index, unreal.SplinePointType.LINEAR, False)
    spline.update_spline()
    return actor


def manual_landmark(editor, actors):
    cls = unreal.load_class(None, "/Script/USCViterbi.USCEntityActor")
    actor = find_or_place(
        editor, actors, lambda a: a.get_class() == cls and str(a.get_editor_property("entity_id")) == LANDMARK_ID,
        cls, unreal.Vector(5000, 5050, 0), "Validation Manual Landmark",
    )
    actor.set_editor_property("entity_id", unreal.Name(LANDMARK_ID))
    add_tag(actor, "USC.Manual")
    collision = actor.get_editor_property("collision_box")
    collision.modify()
    collision.set_box_extent(unreal.Vector(375, 250, 250), False)
    visual = actor.get_editor_property("visual_mesh")
    visual.modify()
    visual.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    visual.set_relative_scale3d(unreal.Vector(7.5, 5.0, 5.0))
    return actor


def pcg_host(editor, actors, graph):
    center = unreal.Vector(5000, 5000, 0)
    actor = find_or_place(editor, actors, lambda a: a.actor_has_tag(HOST_TAG),
                          unreal.PCGVolume, center, "Validation Along Spline")
    add_tag(actor, HOST_TAG)
    component = actor.get_component_by_class(unreal.PCGComponent)
    component.modify()
    component.set_editor_property("regenerate_in_editor", False)
    component.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
    component.set_editor_property("seed", SEED)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    # Resize the brush itself so the generated mesh instances inherit a unit actor scale.
    brush = unreal.new_object(unreal.load_class(None, "/Script/UnrealEd.CubeBuilder"))
    for axis, size in (("x", 12000.0), ("y", 1500.0), ("z", 1000.0)):
        brush.set_editor_property(axis, size)
    if not editor.rebuild_brush(actor, brush):
        raise RuntimeError("Could not size the PCG volume brush")
    actor.set_actor_location(center, False, False)
    if component.get_graph() != graph:
        component.set_graph(graph)
    return actor


def main():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if levels.get_current_level().get_package().get_name() != MAP:
        raise RuntimeError(f"Open {MAP} before placing its fixtures")
    graph = unreal.load_asset(GRAPH)
    if not graph:
        raise RuntimeError(f"Create and save the PCG graph first: {GRAPH}")
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = editor.get_all_level_actors()
    spline = input_spline(editor, actors)
    landmark = manual_landmark(editor, actors)
    host = pcg_host(editor, actors, graph)
    packages = [a.get_package() for a in (spline, landmark, host)]
    if not unreal.EditorLoadingAndSavingUtils.save_packages(packages, True):
        raise RuntimeError("Could not save the fixture packages")
    return {"map": MAP, "graph": GRAPH, "seed": SEED, "packages": [p.get_name() for p in packages],
            "input_length_cm": spline.get_component_by_class(unreal.SplineComponent).get_spline_length(),
            "landmark": LANDMARK_ID}


if __name__ == "__main__":
    report = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Setup" / "H-fixtures.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = {"status": "passed", **main()}
    except Exception as exc:
        result = {"status": "failed", "error": str(exc)}
        raise
    finally:
        report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
