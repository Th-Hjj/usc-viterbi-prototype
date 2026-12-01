"""Writers: blockout.json, ride_surface.json, the plan drawing and the summary printed at the end."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy
from shapely.geometry import mapping
from shapely.ops import unary_union

from .constants import COLORS
from .geometry import polygons_of


def write_json(result):
    """blockout.json: one triangle mesh per surface kind, plus the reports other tools read."""
    inputs, corridors, approaches = result.inputs, result.network.corridors, result.junctions.approaches
    # Shared paving also covers plazas and forecourts. Preserve only the portions that
    # the generated street network allocated to a sidewalk or a separate pedestrian path.
    paving = result.ground.sidewalk_all
    verge = unary_union(result.network.verge + result.stations.verges + result.stations.islands)
    output = {
        "district": inputs.district,
        "half_extent_m": inputs.half,
        "axes": "x east, y north, z up, metres, relative to Data/City/origin.json",
        "levels_m": inputs.levels,
        "surface": {name: getattr(inputs.surface, name) for name in inputs.surface.__dataclass_fields__},
        "materials": {name: list(COLORS[name]) for name in result.meshes},
        "meshes": {name: {"vertices": m.vertices, "triangles": m.triangles, **({"colors": m.colors} if m.colors else {})}
                   for name, m in result.meshes.items()},
        "surface_area_m2": result.areas,
        "road_clearance": {
            "carriageway": mapping(unary_union([result.ground.carriageway, result.ground.alley])),
            "alley": mapping(result.ground.alley),
            "cycle_track": mapping(result.ground.cycle_track),
            "sidewalk": mapping(paving.intersection(verge)),
            "footway": mapping(paving.intersection(unary_union(result.network.walk))),
        },
        "roads": result.network.road_report,
        "buildings": result.building_report,
        "crossings": result.crossing_report,
        "corridors": {key: {"road_width_m": round(2 * c.section.bike, 2), "length_m": round(c.line.length, 1),
                            "lanes_each_way": c.spec["lanes_each_way"], "bike_m": c.spec["bike_m"],
                            "aux_lanes_each_way": c.spec.get("aux_lanes_each_way", 0)}
                      for key, c in sorted(corridors.items())},
        "props": result.props,
        "prop_assets": result.prop_assets,
        "approaches": [{"corridor": key, "xy": [round(a.xy[0], 1), round(a.xy[1], 1)], "heading_deg": a.heading,
                        "lanes_from_centre": a.uses} for key in sorted(approaches) for a in approaches[key]],
        "stations": [{"stop": s.stop, "corridor": s.corridor, "island_m": [round(s.range[0], 1), round(s.range[1], 1)],
                      "bike_lane_in_building_m2": s.bike_lane_in_building_m2} for s in result.stations.stations],
    }
    (inputs.build_dir / "blockout.json").write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


def write_ride_surface(result):
    """ride_surface.json: the report on the ground, sample points with their heights, test sites."""
    (result.inputs.build_dir / "ride_surface.json").write_text(
        json.dumps(result.ride_surface, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")


def write_plan(result):
    """blockout_plan.png: the surfaces at their modelled widths, with props and lane assignments."""
    inputs, half, props = result.inputs, result.inputs.half, result.props
    layers, frame, approaches = inputs.layers, inputs.frame, result.junctions.approaches
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axes = plt.subplots(figsize=(16, 16), dpi=120)
    for name in ("block", "turf", "community_brick", "sidewalk", "plaza_grand", "water", "cycle", "alley", "carriageway"):
        for polygon in polygons_of(result.surfaces[name]):
            path = matplotlib.path.Path.make_compound_path(
                matplotlib.path.Path(numpy.asarray(polygon.exterior.coords)[:, :2]),
                *[matplotlib.path.Path(numpy.asarray(r.coords)[:, :2]) for r in polygon.interiors])
            axes.add_patch(matplotlib.patches.PathPatch(path, facecolor=COLORS[name], edgecolor="none"))
    for building, footprint in result.sites.footprints:
        for polygon in polygons_of(footprint.intersection(frame)):
            xs, ys = polygon.exterior.xy
            axes.fill(xs, ys, facecolor=COLORS["building"], edgecolor="#5a544c", linewidth=0.5)
            height = next((r.get("height_m", 0) for r in result.building_report if r["id"] == building["id"]), 0)
            if polygon.area > 400:
                axes.text(polygon.representative_point().x, polygon.representative_point().y,
                          f"{building.get('name', '')}\n{height:g} m", fontsize=6, ha="center", va="center", clip_on=True)
    for stop in layers["stops"]:
        axes.plot(*stop["xy"], marker="s", color="#ffd23f", markersize=5)
    for entrance in layers["entrances"]:
        axes.plot(*entrance["xy"], marker="^", color="#ff5a3c", markersize=5)
    # Street furniture and lane assignments, so the plan can be checked against maps and photographs.
    prop_marks = {"trees_a": ("o", "#2f7d32", 3), "trees_b": ("o", "#6fae4f", 3), "street_lights": ("*", "#ffb300", 6),
                  "plaza_lamps": ("*", "#ff7043", 5), "bus_shelters": ("s", "#00bcd4", 7), "signals": ("P", "#e53935", 6),
                  "bollards": (".", "#ffffff", 2), "bins": ("D", "#8d6e63", 3), "flower_boxes": ("D", "#ec407a", 3),
                  "benches": ("_", "#5d4037", 6)}
    for name in sorted(inputs.authored.kinds):
        prop_marks.setdefault(name, ("x", "#e040fb", 4))
    for name, (marker, colour, size) in prop_marks.items():
        if props.get(name):
            axes.plot([item[0] for item in props[name]], [item[1] for item in props[name]], linestyle="none",
                      marker=marker, color=colour, markersize=size, label=f"{name} ({len(props[name])})")
    for key in sorted(approaches):
        for approach in approaches[key]:
            axes.text(approach.xy[0], approach.xy[1], "|".join(approach.uses), fontsize=5, color="#ffeb3b",
                      ha="center", va="center", clip_on=True)
    for station in result.stations.stations:
        axes.text(station.shelter[0], station.shelter[1] + 4.0, station.stop.split(".", 2)[2], fontsize=5,
                  color="#00e5ff", ha="center", clip_on=True)
    for item in result.crossing_report:
        axes.text(item["xy"][0], item["xy"][1], item["id"][-3:], fontsize=5, color="#ff80ab", ha="center", va="center", clip_on=True)
    axes.legend(loc="upper left", fontsize=6, framealpha=0.8)
    axes.plot(0, 0, marker="+", color="red", markersize=20, markeredgewidth=2)
    axes.set_aspect("equal")
    axes.set_xlim(-half, half)
    axes.set_ylim(-half, half)
    axes.set_xticks(range(int(-half // 50 * 50), int(half) + 1, 50))
    axes.set_yticks(range(int(-half // 50 * 50), int(half) + 1, 50))
    axes.tick_params(labelsize=6)
    axes.grid(True, color="white", alpha=0.15, linewidth=0.5)
    axes.set_title(f"{inputs.district} 白模平面 · 按建模宽度 · 高度与宽度均为 inferred · 数据 © OpenStreetMap contributors", fontsize=10)
    figure.savefig(inputs.build_dir / "blockout_plan.png", bbox_inches="tight")


def print_summary(result):
    corridors, stations, meshes = result.network.corridors, result.stations.stations, result.meshes
    print(json.dumps({
        "surface_area_m2": result.areas,
        "triangles": {name: len(m.triangles) for name, m in meshes.items()},
        "vertices": {name: len(m.vertices) for name, m in meshes.items()},
        "buildings": len(result.building_report),
        "vehicle_roads_in_frame": len(result.network.road_report),
        "trees": result.tree_count,
        "crossings": len(result.crossing_report),
        "ramps": {name: value for name, value in result.ride_surface["report"]["ramps"].items() if name != "list"},
        "ground": {"classes": result.ride_surface["report"]["classes"], "tiling": {
            name: value for name, value in result.ride_surface["report"]["tiling"].items() if name.endswith("_m2") and name != "under_buildings_m2"},
            "mesh": result.ride_surface["report"]["mesh"]},
        "props_on_sloping_ground": result.settled,
        "samples": result.ride_surface["report"]["samples"]["count"],
        "test_sites": result.ride_surface["report"]["test_sites"],
        "markings": {k: ({c: sorted(u) for c, u in v.items()} if isinstance(v, dict) else v) for k, v in result.paint.report.items()},
        "stations": [(s.stop, s.corridor, round(s.range[1] - s.range[0]), s.bike_lane_in_building_m2) for s in stations],
        "corner_fillets": len(result.junctions.corners),
        "corridors": {key: round(2 * c.section.bike, 1) for key, c in sorted(corridors.items())},
        "props": {name: len(items) for name, items in result.props.items()},
        "props_suppressed": {name: count for name, count in result.suppressed.items() if count},
    }, ensure_ascii=False, indent=2))
