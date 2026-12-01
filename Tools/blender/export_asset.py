"""Export an asset manifest's mesh collection using the project's FBX preset."""

import argparse
import json
from pathlib import Path
import sys

import bpy


REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "Art/Source"
EXPORTS = REPO / "Art/Exports"


def main():
    if not bpy.app.background:
        raise RuntimeError("Run the exporter in background mode.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path,
                        default=Path("Art/Source/calibration/cal_axis/asset.json"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    manifest = (REPO / args.manifest).resolve()
    if not manifest.is_relative_to(SOURCE):
        raise ValueError(f"Expected a manifest under {SOURCE}")
    asset = json.loads(manifest.read_text(encoding="utf-8"))
    settings = asset["export"]
    if (settings["format"], settings["preset"]) != ("FBX", "static_mesh_meters"):
        raise ValueError(f"Unsupported export for {asset['asset_id']}: {settings}")
    blend_file = (manifest.parent / asset["source"]["blend_file"]).resolve()
    output = (REPO / settings["file"]).resolve()
    if not blend_file.is_relative_to(SOURCE) or blend_file.suffix.lower() != ".blend":
        raise ValueError(f"Invalid source: {blend_file}")
    if not output.is_relative_to(EXPORTS) or output.suffix.lower() != ".fbx":
        raise ValueError(f"Invalid FBX destination: {output}")

    bpy.ops.wm.open_mainfile(filepath=str(blend_file))
    collection_name = asset["source"]["collection"]
    collection = bpy.data.collections.get(collection_name)
    if collection is None or not any(obj.type == "MESH" for obj in collection.all_objects):
        raise ValueError(f"No exportable meshes in {collection_name}")
    output.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.fbx(
        filepath=str(output),
        collection=collection_name,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    if "FINISHED" not in result or output.stat().st_size == 0:
        raise RuntimeError(f"Export to {output} returned {result}")
    print(f"Exported {collection_name} to {output} ({output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
