"""Compatibility entry point for the generated-street and delivered-FBX clearance check."""
from pathlib import Path
import runpy
import subprocess
import sys

if __name__ == "__main__":
    tools = Path(__file__).resolve().parents[4] / "Tools/city"
    checker = tools / "check_asset_clearance.py"
    try:
        from shapely import union_all
        import numpy
    except ImportError:
        raise SystemExit(subprocess.call(["uv", "run", "--with", "shapely>=2.1", "python", "-X", "utf8",
                                          str(checker), *sys.argv[1:]]))
    sys.path.insert(0, str(tools))
    runpy.run_path(str(checker), run_name="__main__")
