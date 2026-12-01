"""Compute the project origin per CONVENTIONS section 2.2.

Usage (from the repository root; pyproj is supplied by uv, nothing is installed
into the repository):
    uv run --with pyproj python Tools/city/compute_origin.py <extract.osm.json> <node_id> [--freeze]

Projects the given OSM node (the centre of the Eight Maidens musical fountain
on EQuad Square) to EPSG:4549 and keeps millimetres. Without --freeze it only
prints the candidate. With --freeze it writes Data/City/origin.json, and
refuses if that file already exists, because a frozen origin is never modified.
"""
import json
import sys
from datetime import date
from pathlib import Path

from pyproj import Transformer

REPO = Path(__file__).resolve().parents[2]
ORIGIN_FILE = REPO / "Data" / "City" / "origin.json"


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--freeze"]
    freeze = "--freeze" in sys.argv[1:]
    if len(args) != 2:
        print(__doc__)
        return 2
    extract_path = Path(args[0])
    extract = json.loads(extract_path.read_text(encoding="utf-8"))
    node_id = int(args[1])
    node = next(e for e in extract["elements"] if e["type"] == "node" and e["id"] == node_id)

    to_plane = Transformer.from_crs("EPSG:4326", "EPSG:4549", always_xy=True)
    east, north = to_plane.transform(node["lon"], node["lat"])

    origin = {
        "crs": "EPSG:4549",
        "easting_m": round(east, 3),
        "northing_m": round(north, 3),
        "up_m": 0.0,
        "up_datum": "武林广场八少女雕塑音乐喷泉处的广场地面；尚无实测高程",
        "chosen_near": "武林广场八少女雕塑音乐喷泉中心",
        "reference": {
            "source": "OpenStreetMap",
            "extract": extract_path.resolve().relative_to(REPO).as_posix(),
            "osm_node": node_id,
            "osm_node_version": node.get("version"),
            "name": node.get("tags", {}).get("name"),
            "lonlat_wgs84": [node["lon"], node["lat"]],
            "basis": "map",
        },
        "frozen_on": date.today().isoformat(),
    }
    print(json.dumps(origin, ensure_ascii=False, indent=2))

    if freeze:
        if ORIGIN_FILE.exists():
            print(f"refusing to modify a frozen origin: {ORIGIN_FILE}")
            return 1
        ORIGIN_FILE.write_text(
            json.dumps(origin, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"wrote {ORIGIN_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
