"""Standalone CLI to bake the offline 6-layer PUD-01 urban hydrology prior for a district.

Usage (from repository root):
    uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib --with pillow --with scipy python Tools/city/build_puddle_hydro.py wulin
"""

import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from blockout.pipeline import build
from blockout.puddle_hydro import DEFAULT_RESOLUTION, build_puddle_hydro_prior


def main() -> int:
    if len(sys.argv) not in (2, 3, 4):
        print(__doc__)
        return 2
    district = sys.argv[1]
    half = float(sys.argv[2]) if len(sys.argv) >= 3 else 340.0
    res = int(sys.argv[3]) if len(sys.argv) >= 4 else DEFAULT_RESOLUTION
    result = build(district, half)
    out = build_puddle_hydro_prior(result, resolution=res)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
