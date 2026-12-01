"""Build local-coordinate data and a plan image from normalized GeoJSON.

Usage (from the repository root):
    uv run --with pyproj --with matplotlib python Tools/city/build_local.py <district>

Reads Data/City/origin.json and Data/City/normalized/<district>/*.geojson, and
writes into Data/City/build/<district>/ (ignored by Git):
    local.json   every feature in local metres (x east, y north), with the
                 length of each line and the area of each polygon
    plan.png     plan view, north up, 50 m grid, origin marked

Overrides and gameplay layers do not exist yet; when they do, they are merged
here in the order fixed by CONVENTIONS section 4.
"""
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer

REPO = Path(__file__).resolve().parents[2]

ROAD_STYLE = {
    "trunk": ("#b0413e", 3.0), "trunk_link": ("#b0413e", 1.6),
    "primary": ("#d98032", 3.0), "secondary": ("#d9a832", 2.6), "secondary_link": ("#d9a832", 1.4),
    "tertiary": ("#6f6f6f", 2.2), "unclassified": ("#6f6f6f", 1.6), "service": ("#9a9a9a", 1.0),
    "cycleway": ("#2f7fbf", 1.0), "pedestrian": ("#8a6fb0", 1.0),
    "footway": ("#4d9a5a", 0.6), "steps": ("#4d9a5a", 0.6),
}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    district = sys.argv[1]
    origin = json.loads((REPO / "Data" / "City" / "origin.json").read_text(encoding="utf-8"))
    source_dir = REPO / "Data" / "City" / "normalized" / district
    out_dir = REPO / "Data" / "City" / "build" / district
    project = Transformer.from_crs("EPSG:4326", origin["crs"], always_xy=True).transform

    def local(lonlat):
        east, north = project(lonlat[0], lonlat[1])
        return [round(east - origin["easting_m"], 3), round(north - origin["northing_m"], 3)]

    layers = {}
    for path in sorted(source_dir.glob("*.geojson")):
        features = []
        for item in json.loads(path.read_text(encoding="utf-8"))["features"]:
            geometry = item["geometry"]
            entry = dict(item["properties"])
            if geometry["type"] == "Point":
                entry["xy"] = local(geometry["coordinates"])
            elif geometry["type"] == "LineString":
                entry["xy"] = [local(p) for p in geometry["coordinates"]]
                entry["length_m"] = round(sum(math.dist(a, b) for a, b in zip(entry["xy"], entry["xy"][1:])), 2)
            else:
                ring = [local(p) for p in geometry["coordinates"][0]]
                entry["xy"] = ring
                entry["area_m2"] = round(abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2, 1)
            features.append(entry)
        layers[path.stem] = features

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "local.json").write_text(
        json.dumps({"origin": origin, "layers": layers}, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8", newline="\n",
    )

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axes = plt.subplots(figsize=(16, 16), dpi=130)
    for area in layers.get("areas", []):
        color = "#bcd7ea" if area["class"] == "water" else ("#cfe3c4" if area["class"] == "park" else "#efe6cf")
        axes.fill(*zip(*area["xy"]), color=color, zorder=1)
    for building in layers.get("buildings", []):
        xs, ys = zip(*building["xy"])
        axes.fill(xs, ys, facecolor="#d8d2cc", edgecolor="#8c8279", linewidth=0.6, zorder=2)
        if "name" in building and building["area_m2"] > 300:
            axes.text(sum(xs[:-1]) / (len(xs) - 1), sum(ys[:-1]) / (len(ys) - 1), building["name"],
                      fontsize=6.5, ha="center", va="center", color="#3d3833", zorder=6, clip_on=True)
    labelled = set()
    for road in sorted(layers.get("roads", []), key=lambda r: ROAD_STYLE.get(r["class"], ("", 1))[1]):
        color, width = ROAD_STYLE.get(road["class"], ("#9a9a9a", 0.8))
        underground = road.get("tunnel") == "yes"
        axes.plot(*zip(*road["xy"]), color=color, linewidth=width, zorder=3,
                  linestyle=":" if underground else "-", alpha=0.55 if underground else 1.0)
        name = road.get("name")
        if name and name not in labelled and road["length_m"] > 60 and not underground:
            middle = road["xy"][len(road["xy"]) // 2]
            axes.text(middle[0], middle[1], name, fontsize=8, color="#202020", zorder=7, clip_on=True,
                      bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.7, "pad": 0.6})
            labelled.add(name)
    for stop in layers.get("stops", []):
        axes.plot(*stop["xy"], marker="s", color="#1f5fa8", markersize=5, zorder=8)
        axes.text(stop["xy"][0] + 4, stop["xy"][1] + 4, stop["id"].split(".", 2)[2], fontsize=5.5, color="#1f5fa8", zorder=8)
    for entrance in layers.get("entrances", []):
        axes.plot(*entrance["xy"], marker="^", color="#a8321f", markersize=5, zorder=8)
        axes.text(entrance["xy"][0] + 4, entrance["xy"][1] - 8, "地铁 " + entrance.get("ref", "?"), fontsize=5.5, color="#a8321f", zorder=8)
    axes.plot(0, 0, marker="+", color="red", markersize=22, markeredgewidth=2, zorder=9)
    axes.text(6, -14, "原点 (0, 0)\n" + origin.get("chosen_near", ""), fontsize=8, color="red", zorder=9)

    axes.set_aspect("equal")
    axes.set_xlim(-420, 420)
    axes.set_ylim(-420, 420)
    ticks = range(-400, 401, 50)
    axes.set_xticks(ticks)
    axes.set_yticks(ticks)
    axes.tick_params(labelsize=6)
    axes.grid(True, color="#000000", alpha=0.08, linewidth=0.5)
    axes.set_xlabel("x 东 (m)")
    axes.set_ylabel("y 北 (m)")
    axes.set_title(f"{district} 平面图 · 本地坐标 · 北向上 · 网格 50 m · 数据 © OpenStreetMap contributors (ODbL)", fontsize=10)
    figure.savefig(out_dir / "plan.png", bbox_inches="tight")

    print(json.dumps({name: len(items) for name, items in layers.items()}, ensure_ascii=False))
    print(f"wrote {out_dir / 'local.json'} and plan.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
