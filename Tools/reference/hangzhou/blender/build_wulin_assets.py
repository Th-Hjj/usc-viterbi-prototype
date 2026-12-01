"""Rebuild selected survey assets in one background Blender, including the canonical FBX export.

blender --background --python-exit-code 1 --python Tools/blender/build_wulin_assets.py -- asset_id ...
Use --all-survey to rebuild every manifest referencing a make_wulin_* generator.
"""
import argparse
import json
import runpy
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]

def main():
    if not bpy.app.background:
        raise RuntimeError("Use a background Blender process")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", nargs="*")
    parser.add_argument("--all-survey", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    selected = set(args.assets)
    built = set()
    original = sys.argv[:]
    try:
        for manifest in sorted((ROOT/"Art/Source").glob("*/*/asset.json")):
            asset = json.loads(manifest.read_text(encoding="utf-8"))
            generator = asset["source"].get("generator","")
            if not generator.startswith(("Tools/blender/make_wulin_","Tools/blender/make_plaza_")):
                continue
            identifier = asset["asset_id"]
            if not args.all_survey and identifier not in selected:
                continue
            sys.argv = [original[0], "--", "--manifest", str(manifest)]
            runpy.run_path(str(ROOT/generator), run_name="__main__")
            runpy.run_path(str(ROOT/"Tools/blender/export_asset.py"), run_name="__main__")
            built.add(identifier)
    finally:
        sys.argv = original
    if selected-built or not built:
        raise ValueError(f"Missing survey generators: {selected-built}")
    print(f"Rebuilt {len(built)} source meshes and FBX files")

if __name__ == "__main__":
    main()
