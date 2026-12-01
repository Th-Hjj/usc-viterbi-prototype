"""Fetch an OpenStreetMap extract through the Overpass API into Data/City/raw/osm/.

Usage (from the repository root):
    python Tools/city/fetch_osm.py <extract_name> <south> <west> <north> <east>

Writes <extract_name>/extract.osm.json, query.ql and source.json. Raw data is
append-only (CONVENTIONS section 4), so an existing extract folder is refused.
Coordinates are WGS-84 decimal degrees.
"""
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ENDPOINT = "https://overpass-api.de/api/interpreter"
REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    # The attribution line carries a copyright sign; a GBK console cannot print it.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    name = sys.argv[1]
    south, west, north, east = (float(v) for v in sys.argv[2:6])
    out_dir = REPO / "Data" / "City" / "raw" / "osm" / name
    if out_dir.exists():
        print(f"refusing to overwrite existing raw extract: {out_dir}")
        return 1

    bbox = f"{south:.7f},{west:.7f},{north:.7f},{east:.7f}"
    # Everything in the box, plus the full geometry of ways and relations
    # that cross its edge, with version and timestamp metadata.
    query = f"[out:json][timeout:120];\nnwr({bbox});\nout meta;\n>;\nout meta qt;\n"
    request = urllib.request.Request(
        ENDPOINT,
        data=urllib.parse.urlencode({"data": query}).encode("ascii"),
        headers={"User-Agent": "osm-extract-script/1.0"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        body = response.read()

    parsed = json.loads(body)
    counts = {"node": 0, "way": 0, "relation": 0}
    seen = set()
    for element in parsed["elements"]:
        key = (element["type"], element["id"])
        if key not in seen:
            seen.add(key)
            counts[element["type"]] += 1

    out_dir.mkdir(parents=True)
    (out_dir / "extract.osm.json").write_bytes(body)
    (out_dir / "query.ql").write_text(query, encoding="utf-8", newline="\n")
    source = {
        "provider": "OpenStreetMap contributors, via Overpass API",
        "url": ENDPOINT,
        "retrieved_on": date.today().isoformat(),
        "osm_base_timestamp": parsed.get("osm3s", {}).get("timestamp_osm_base"),
        "license": "ODbL 1.0",
        "attribution": "© OpenStreetMap contributors",
        "source_crs": "EPSG:4326",
        "bbox_south_west_north_east": [south, west, north, east],
        "files": {"extract.osm.json": hashlib.sha256(body).hexdigest()},
        "unique_elements": counts,
        "processing": "none; response body stored byte for byte",
    }
    (out_dir / "source.json").write_text(
        json.dumps(source, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(source, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
