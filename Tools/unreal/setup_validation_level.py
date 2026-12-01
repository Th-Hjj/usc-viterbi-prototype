"""Create or reopen L_Validation and verify its native actors from disk."""

import json
import os
import traceback
from pathlib import Path

import unreal


MAP = "/Game/USC/Maps/L_Validation"
MODULE = "/Script/USCViterbi."
ENTITY = "prop.val.cal-axis"
POI = "ent.val.cal-axis.east"
EXPECTED = {ENTITY: "USCEntityActor", POI: "USCPointOfInterest"}
PROJECT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
REPORT = PROJECT / "Saved" / "Setup" / "D-level.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def find_actors():
    found = {}
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in editor.get_all_level_actors():
        class_path = actor.get_class().get_path_name()
        if class_path not in (MODULE + "USCEntityActor", MODULE + "USCPointOfInterest"):
            continue
        actor_id = str(actor.get_editor_property("entity_id"))
        if actor_id in EXPECTED:
            require(class_path == MODULE + EXPECTED[actor_id], f"Wrong class for {actor_id}")
            require(actor_id not in found, f"Duplicate entity ID: {actor_id}")
            found[actor_id] = actor
    return found


def place_actors():
    found = find_actors()
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor_id, class_name in EXPECTED.items():
        if actor_id in found:
            continue
        actor_class = unreal.load_class(None, MODULE + class_name)
        require(actor_class, f"Missing native class {class_name}")
        position = unreal.Vector(0, 0, 0) if actor_id == ENTITY else unreal.Vector(400, 0, 0)
        actor = editor.spawn_actor_from_class(actor_class, position)
        require(actor, f"Could not spawn {class_name}")
        actor.set_actor_label(actor_id)
        actor.set_editor_property("entity_id", unreal.Name(actor_id))
        actor.set_editor_property("tags", [unreal.Name("USC.Manual")])
        # These two fixtures must be available after reopening a partitioned world.
        actor.set_editor_property("is_spatially_loaded", False)
        if actor_id == POI:
            actor.set_editor_property("parent_entity_id", unreal.Name(ENTITY))
        found[actor_id] = actor
    return [actor.get_package() for actor in found.values()]


def verify(levels):
    level = levels.get_current_level()
    require(level.get_package().get_name() == MAP, "Wrong map after reopen")
    require(level.get_editor_property("use_external_actors"), "OFPA disabled after reopen")
    actors = find_actors()
    require(actors.keys() == EXPECTED.keys(), f"Missing actors after reopen: {EXPECTED.keys() - actors.keys()}")
    require(str(actors[POI].get_editor_property("parent_entity_id")) == ENTITY, "POI parent differs")
    evidence = {}
    for actor_id, actor in actors.items():
        package = actor.get_package().get_name()
        require(actor.is_package_external(), f"{actor_id} is not externally packaged")
        require(package.startswith("/Game/__ExternalActors__/"), f"Unexpected package {package}")
        filename = PROJECT / "Content" / (package[len("/Game/"):] + ".uasset")
        require(filename.is_file(), f"External package missing: {filename}")
        evidence[actor_id] = {"class": actor.get_class().get_path_name(), "package": package}
    require(evidence[ENTITY]["package"] != evidence[POI]["package"], "Actors share a package")
    return {"map": MAP, "reopened": True, "use_external_actors": True, "actors": evidence}


def setup():
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        if levels.get_current_level().get_package().get_name() != MAP:
            require(levels.load_level(MAP), "Could not open existing L_Validation")
    else:
        directory = MAP.rsplit("/", 1)[0]
        if not assets.does_directory_exist(directory):
            require(assets.make_directory(directory), f"Could not create {directory}")
        require(levels.new_level(MAP, True), "Could not create partitioned L_Validation")
    require(levels.get_current_level().get_editor_property("use_external_actors"), "OFPA disabled")
    packages = place_actors()
    packages.append(levels.get_current_level().get_package())
    require(unreal.EditorLoadingAndSavingUtils.save_packages(packages, True), "Could not save packages")
    del packages
    require(levels.load_level(MAP), "Could not reopen saved L_Validation")
    return verify(levels)


def main():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = {"status": "passed", **setup()}
        if os.environ.get("USC_KEEP_EDITOR_OPEN") == "1":
            unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    except Exception:
        result = {"status": "failed", "map": MAP, "error": traceback.format_exc()}
        raise
    finally:
        temp = REPORT.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        temp.replace(REPORT)


main()
