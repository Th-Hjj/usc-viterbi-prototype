"""Convert between WGS-84 longitude/latitude and project local metres.

    uv run --with pyproj python Tools/city/to_local.py 120.15860 30.27345
    uv run --with pyproj python Tools/city/to_local.py --inverse -94.4 10.0

Local coordinates are x east, y north, in metres from the origin in Data/City/origin.json.
The input must be WGS-84. Coordinates read from Baidu (BD-09) or Gaode and Tencent (GCJ-02)
maps are shifted by hundreds of metres and must be converted to WGS-84 first; OpenStreetMap
coordinates are WGS-84 already.
"""

import json
import sys
from pathlib import Path

from pyproj import Transformer

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    arguments = [a for a in sys.argv[1:] if a != "--inverse"]
    if len(arguments) != 2:
        print(__doc__)
        return 2
    first, second = float(arguments[0]), float(arguments[1])
    origin = json.loads((REPO / "Data" / "City" / "origin.json").read_text(encoding="utf-8"))
    if "--inverse" in sys.argv[1:]:
        lon, lat = Transformer.from_crs(origin["crs"], "EPSG:4326", always_xy=True).transform(
            origin["easting_m"] + first, origin["northing_m"] + second)
        print(f"{lon:.7f} {lat:.7f}")
    else:
        east, north = Transformer.from_crs("EPSG:4326", origin["crs"], always_xy=True).transform(first, second)
        print(f"{east - origin['easting_m']:.2f} {north - origin['northing_m']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
