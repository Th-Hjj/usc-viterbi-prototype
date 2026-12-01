"""Check a built blockout from its files alone, without the generator.

Usage (from the repository root, after Tools/city/build_blockout.py):
    uv run --with numpy python Tools/city/check_blockout.py <district> [build_dir]

Reads blockout.json and ride_surface.json from Data/City/build/<district>/ (or build_dir) and the
blockout's asset manifest, prints what it measured as JSON and exits with 1 if a check failed:

    ground      the ground meshes close: every edge of a top face or wall is shared by two triangles
                and their plan areas add up to the square
    samples     every sample point of ride_surface.json lies on a ground triangle at its height
    paint       every mark lies above the road, and not far above
    sites       every test site of ride_surface.json has under it the ground it promises
    files       what Tools/blender/make_blockout.py and the Tools/unreal scripts read is there
"""
import json
import math
import sys
from pathlib import Path

import numpy

REPO = Path(__file__).resolve().parents[2]
GROUND = ("carriageway", "alley", "cycle", "sidewalk", "plaza_grand", "community_brick", "block", "turf", "water", "kerb")
PAINT = ("mark_white", "mark_yellow")
# The mesh that carries each kind of ground a sample can name.
MESH_OF_SURFACE = {
    "carriageway": "carriageway",
    "alley": "alley",
    "cycle": "cycle",
    "sidewalk": "sidewalk",
    "plaza_grand": "plaza_grand",
    "community_brick": "community_brick",
    "block": "block",
    "turf": "turf",
    "water": "water",
    "kerb": "kerb",
    "ramp": "kerb",
}
SAMPLE_TOLERANCE_M = 0.01
PAINT_GAP_M = (0.0, 0.02)
CELL_M = 4.0


class Tops:
    """The upward faces of some meshes, findable by plan position."""

    def __init__(self, meshes, names):
        corners, self.mesh = [], []
        for name in names:
            vertices = numpy.array(meshes[name]["vertices"], dtype=float).reshape(-1, 3)
            triangles = numpy.array(meshes[name]["triangles"], dtype=int).reshape(-1, 3)
            corners.append(vertices[triangles])
            self.mesh += [name] * len(triangles)
        self.corners = numpy.concatenate(corners)
        a, b, c = self.corners[:, 0], self.corners[:, 1], self.corners[:, 2]
        self.doubled = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
        self.flat = numpy.flatnonzero(numpy.abs(self.doubled) > 1e-9)
        self.cells = {}
        low = numpy.floor(self.corners[:, :, :2].min(axis=1) / CELL_M).astype(int)
        high = numpy.floor(self.corners[:, :, :2].max(axis=1) / CELL_M).astype(int)
        for index in self.flat.tolist():
            for i in range(low[index][0], high[index][0] + 1):
                for j in range(low[index][1], high[index][1] + 1):
                    self.cells.setdefault((i, j), []).append(index)

    def hits(self, x, y):
        """(height, mesh name) of every top face over a point."""
        found = []
        for index in self.cells.get((math.floor(x / CELL_M), math.floor(y / CELL_M)), []):
            a, b, c = self.corners[index]
            u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / self.doubled[index]
            v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / self.doubled[index]
            if u >= -1e-7 and v >= -1e-7 and u + v <= 1 + 1e-7:
                found.append((a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]), self.mesh[index]))
        return found


def check_ground(blockout, tops):
    half = blockout["half_extent_m"]
    edges = {}
    faults = {"triangles_with_a_repeated_corner": 0}
    for name in GROUND:
        vertices = numpy.rint(numpy.array(blockout["meshes"][name]["vertices"], dtype=float).reshape(-1, 3) * 10000).astype(numpy.int64)
        for triangle in blockout["meshes"][name]["triangles"]:
            corner = [tuple(vertices[i].tolist()) for i in triangle]
            if len(set(corner)) < 3:
                faults["triangles_with_a_repeated_corner"] += 1
                continue
            for p, q in ((corner[0], corner[1]), (corner[1], corner[2]), (corner[2], corner[0])):
                # An upright edge is shared along its length by walls of different heights; only edges
                # that run somewhere in plan can leave the surface open.
                if p[:2] != q[:2]:
                    key = (p, q) if p < q else (q, p)
                    edges[key] = edges.get(key, 0) + 1
    on_outline = lambda p: abs(abs(p[0]) - half * 10000) < 5 or abs(abs(p[1]) - half * 10000) < 5
    single = [key for key, count in edges.items() if count == 1]
    # The outline of the square is the one place where the surface is meant to end: at the foot
    # of the skirt, or where a road face reaches the outline at the gutter level and needs none.
    open_edges = [key for key in single if not (on_outline(key[0]) and on_outline(key[1]))]
    area = float(numpy.abs(tops.doubled[tops.flat]).sum() / 2)
    rise = tops.corners[:, :, 2].max(axis=1) - tops.corners[:, :, 2].min(axis=1)
    a, b, c = tops.corners[:, 0], tops.corners[:, 1], tops.corners[:, 2]
    normal_x = (b[:, 1] - a[:, 1]) * (c[:, 2] - a[:, 2]) - (b[:, 2] - a[:, 2]) * (c[:, 1] - a[:, 1])
    normal_y = (b[:, 2] - a[:, 2]) * (c[:, 0] - a[:, 0]) - (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2])
    slope = numpy.hypot(normal_x, normal_y) / numpy.maximum(numpy.abs(tops.doubled), 1e-12)
    road = numpy.isin(numpy.array(tops.mesh), ("carriageway", "alley", "cycle"))
    upward = numpy.abs(tops.doubled) > 1e-9
    # A wall has to look out from the higher ground over the lower: step 2 cm to each side of it
    # and compare the ground there. Beyond the outline of the square there is none, which is lower.
    # Steps of a millimetre or two are not judged; the slope of the ground beside them is as large.
    walls = numpy.flatnonzero(~upward & (numpy.hypot(normal_x, normal_y) > 1e-9))
    backwards = 0
    for index in walls.tolist():
        length = math.hypot(normal_x[index], normal_y[index])
        x, y = tops.corners[index][:, 0].mean(), tops.corners[index][:, 1].mean()
        ahead = max((hit[0] for hit in tops.hits(x + normal_x[index] / length * 0.02, y + normal_y[index] / length * 0.02)), default=-1e9)
        behind = max((hit[0] for hit in tops.hits(x - normal_x[index] / length * 0.02, y - normal_y[index] / length * 0.02)), default=-1e9)
        backwards += ahead > behind + 0.002
    steep = road & upward & (slope > 0.03)
    return {
        "edges": len(edges), "open_edges": len(open_edges), "edges_shared_by_more_than_two": sum(1 for count in edges.values() if count > 2),
        **faults,
        "wall_triangles": len(walls), "walls_facing_the_higher_side": int(backwards),
        "plan_area_of_top_faces_m2": round(area, 3), "square_m2": (2 * half) ** 2, "area_difference_m2": round(area - (2 * half) ** 2, 3),
        "road_facets_steeper_than_3_percent": int(steep.sum()),
        "highest_rise_within_one_of_them_m": round(float(rise[steep].max(initial=0.0)), 4),
        "steepest_road_facet_wider_than_5_cm": round(float(slope[road & upward & (numpy.abs(tops.doubled) / numpy.maximum(
            numpy.linalg.norm(tops.corners[:, :, :2] - numpy.roll(tops.corners[:, :, :2], 1, axis=1), axis=2).max(axis=1), 1e-9) > 0.05)].max(initial=0.0)), 4),
    }, open_edges[:5]


def check_samples(ride, tops):
    worst, missing, doubled_up, wrong_mesh = 0.0, 0, 0, 0
    by_surface = {}
    for x, y, z, surface in ride["samples"]:
        hits = tops.hits(x, y)
        if not hits:
            missing += 1
            continue
        # A ray from above stops at the highest face. On an edge between two kinds of ground at one
        # height either mesh may be the one that is hit.
        height = max(hits)[0]
        doubled_up += height - min(hits)[0] > 0.001
        wrong_mesh += all(mesh != MESH_OF_SURFACE[surface] for at, mesh in hits if height - at <= 0.001)
        worst = max(worst, abs(height - z))
        by_surface[surface] = max(by_surface.get(surface, 0.0), abs(height - z))
    return {"samples": len(ride["samples"]), "worst_error_m": round(worst, 5),
            "worst_error_by_surface_m": {name: round(value, 5) for name, value in sorted(by_surface.items())},
            "samples_over_no_triangle": missing, "samples_over_faces_at_two_heights": int(doubled_up),
            "samples_on_another_mesh_than_named": int(wrong_mesh)}


def check_paint(blockout, tops):
    gaps, off_road = [], 0
    for name in PAINT:
        vertices = numpy.array(blockout["meshes"][name]["vertices"], dtype=float).reshape(-1, 3)
        for triangle in blockout["meshes"][name]["triangles"]:
            a, b, c = vertices[triangle]
            # The corners pulled a little inwards, the middles of the sides and the middle of the face.
            for wa, wb, wc in ((0.98, 0.01, 0.01), (0.01, 0.98, 0.01), (0.01, 0.01, 0.98), (0.5, 0.5, 0.0), (0.0, 0.5, 0.5),
                               (0.5, 0.0, 0.5), (1 / 3, 1 / 3, 1 / 3)):
                point = a * wa + b * wb + c * wc
                hits = [height for height, mesh in tops.hits(point[0], point[1]) if mesh in ("carriageway", "alley", "cycle")]
                if hits:
                    gaps.append(point[2] - max(hits))
                else:
                    off_road += 1
    return {"points": len(gaps), "smallest_gap_m": round(min(gaps), 5), "largest_gap_m": round(max(gaps), 5),
            "mean_gap_m": round(sum(gaps) / len(gaps), 5), "points_not_over_road": off_road}


def check_sites(blockout, ride, tops):
    """The ground under each test site, read off the meshes: (how many of each kind, what is wrong)."""
    top, low = blockout["levels_m"]["plaza_and_sidewalk"], blockout["levels_m"]["carriageway"]
    roofs = Tops(blockout["meshes"], ("building",))
    faults = []

    def ground(x, y):
        return max(tops.hits(x, y), default=(None, None))

    def ahead(start, heading, distance, aside=0.0):
        east, north = math.sin(math.radians(heading)), math.cos(math.radians(heading))
        return start[0] + east * distance + north * aside, start[1] + north * distance - east * aside

    sites = ride["test_sites"]
    for index, site in enumerate(sites["straight"]):
        if site["length_m"] < 110 or any(ground(*ahead(site["start"], site["heading_deg"], d, aside))[1] != "carriageway"
                                         for d in numpy.arange(0.0, site["length_m"] + 0.01, 2.0) for aside in (-1.2, 0.0, 1.2)):
            faults.append(f"straight {index} leaves the carriageway or is shorter than 110 m")
    for index, site in enumerate(sites["open_area"]):
        around = [ground(site["centre"][0] + site["radius_m"] * r * math.cos(a), site["centre"][1] + site["radius_m"] * r * math.sin(a))
                  for r in (0.0, 0.5, 1.0) for a in numpy.arange(0.0, 6.28, 0.2)]
        if site["radius_m"] < 11 or any(mesh != site["surface"] or abs(height - around[0][0]) > 0.001 for height, mesh in around):
            faults.append(f"open_area {index} is not level {site['surface']} for its radius")
    for index, site in enumerate(sites["kerb"]):
        before = [ground(*ahead(site["road_point"], site["heading_deg"], d, aside)) for d in (0.0, 2.0, 4.0, site["kerb_distance_m"] - 0.1)
                  for aside in (-1.2, 0.0, 1.2)]
        after = [ground(*ahead(site["road_point"], site["heading_deg"], site["kerb_distance_m"] + d, aside))
                 for d in (0.1, 1.0, 3.0, 5.0) for aside in (-1.2, 0.0, 1.2)]
        if (any(mesh not in ("carriageway", "alley", "cycle") for _, mesh in before)
                or any(mesh not in ("kerb", "sidewalk", "plaza_grand", "community_brick") or height != top for height, mesh in after)
                or abs(before[-1][0] - low) > 0.005):
            faults.append(f"kerb {index} is not road, then a full kerb, then level paving")
    for index, site in enumerate(sites["ramp"]):
        run = site["kerb_distance_m"] + site["ramp_depth_m"]
        profile = [ground(*ahead(site["road_point"], site["heading_deg"], d))[0] for d in numpy.arange(0.0, run + 3.0, 0.1)]
        steps = numpy.diff(profile)
        if (abs(profile[-1] - top) > 1e-6 or steps.max() > 0.012 or abs(profile[int(round(site["kerb_distance_m"] * 10)) - 1] - low) > 0.003
                or ground(*site["road_point"])[1] not in ("carriageway", "alley", "cycle")):
            faults.append(f"ramp {index} is not a smooth climb from the road to the paving")
    for index, site in enumerate(sites["wall"]):
        path = [ground(*ahead(site["start"], site["heading_deg"], d, aside)) for d in numpy.arange(0.0, site["wall_distance_m"] - 0.2, 0.5)
                for aside in (-1.2, 0.0, 1.2)]
        if any(height != top for height, _ in path) or not roofs.hits(*ahead(site["start"], site["heading_deg"], site["wall_distance_m"] + 0.5)):
            faults.append(f"wall {index} has no level ground before it or no building at its end")
    return {**{name: len(found) for name, found in sites.items()}, "faults": faults}


def check_files(blockout, ride, district, text):
    asset = json.loads((REPO / "Art" / "Source" / "blockout" / f"blk_{district}" / "asset.json").read_text(encoding="utf-8"))
    half = blockout["half_extent_m"]
    slots = [slot["surface"] for slot in asset["material_slots"]]
    points = numpy.concatenate([numpy.array(blockout["meshes"][name]["vertices"], dtype=float).reshape(-1, 3)
                                for name in slots if name in blockout["meshes"]])
    size = points.max(axis=0) - points.min(axis=0)
    faults = []
    faults += [f"mesh {name} is missing" for name in slots if name not in blockout["meshes"]]
    if abs(size[0] - 2 * half) > 0.01 or abs(size[1] - 2 * half) > 0.01:
        faults.append(f"plan size is {size[:2].tolist()}, make_blockout.py expects {2 * half} m square")
    for name, mesh in blockout["meshes"].items():
        corners = [tuple(sorted(triangle)) for triangle in mesh["triangles"]]
        if any(len(set(corner)) < 3 for corner in corners):
            faults.append(f"mesh {name} has a triangle that uses a vertex twice")
        if len(set(corners)) != len(corners):
            faults.append(f"mesh {name} has the same triangle twice")
        if mesh["triangles"] and max(max(triangle) for triangle in mesh["triangles"]) >= len(mesh["vertices"]):
            faults.append(f"mesh {name} points at a vertex that is not there")
        if "colors" in mesh and len(mesh["colors"]) != len(mesh["vertices"]):
            faults.append(f"mesh {name} has {len(mesh['colors'])} colours for {len(mesh['vertices'])} vertices")
    faults += [f"levels_m.{name} is missing" for name in ("plaza_and_sidewalk", "carriageway", "water") if name not in blockout["levels_m"]]
    faults += [f"building {b.get('id')} has neither height_m nor replaced_by_landmark" for b in blockout["buildings"]
               if "height_m" not in b and not b.get("replaced_by_landmark")]
    for kind, items in blockout["props"].items():
        for item in items:
            numbers = lambda values: all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values)
            if not (3 <= len(item) <= 5 and numbers(item[:3]) and (len(item) < 4 or numbers(item[3:4]) or isinstance(item[3], str))
                    and numbers(item[4:5])):
                faults.append(f"props.{kind} has an instance setup_street_props.py cannot read: {item}")
                break
    for crossing in blockout["crossings"]:
        if not ({"id", "road", "xy", "across", "reach_m", "ramps"} <= set(crossing) and len(crossing["ramps"]) == 2):
            faults.append(f"crossing {crossing.get('id')} lacks a field test_scooter.py reads")
    built = sum(sum(crossing["ramps"]) for crossing in blockout["crossings"])
    if built != ride["report"]["ramps"]["built"]:
        faults.append(f"crossings say {built} ramps were built, the report says {ride['report']['ramps']['built']}")
    if "-0.0," in text or "-0.0]" in text:
        faults.append("a negative zero is written out")
    heights = numpy.concatenate([numpy.array(mesh["vertices"], dtype=float).reshape(-1, 3)[:, 2] for mesh in blockout["meshes"].values()])
    if numpy.abs(heights * 10000 - numpy.rint(heights * 10000)).max() > 1e-6:
        faults.append("a height has more than four decimals")
    return {"material_slots": slots, "plan_size_m": [round(float(size[0]), 3), round(float(size[1]), 3)],
            "height_span_m": [round(float(points[:, 2].min()), 4), round(float(points[:, 2].max()), 4)],
            "manifest_up_m": asset["dimensions_m"]["up"], "ramps_built": built, "faults": faults}


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    district = sys.argv[1]
    build_dir = Path(sys.argv[2]) if len(sys.argv) == 3 else REPO / "Data" / "City" / "build" / district
    text = (build_dir / "blockout.json").read_text(encoding="utf-8")
    blockout = json.loads(text)
    ride = json.loads((build_dir / "ride_surface.json").read_text(encoding="utf-8"))
    tops = Tops(blockout["meshes"], GROUND)
    ground, open_edges = check_ground(blockout, tops)
    samples = check_samples(ride, tops)
    paint = check_paint(blockout, tops)
    sites = check_sites(blockout, ride, tops)
    files = check_files(blockout, ride, district, text)
    failed = []
    if ground["open_edges"] or ground["edges_shared_by_more_than_two"] or ground["triangles_with_a_repeated_corner"] or ground["walls_facing_the_higher_side"]:
        failed.append("ground: the surface does not close")
    if abs(ground["area_difference_m2"]) > 0.5:
        failed.append("ground: the top faces do not add up to the square")
    if samples["worst_error_m"] > SAMPLE_TOLERANCE_M or samples["samples_over_no_triangle"] or samples["samples_on_another_mesh_than_named"]:
        failed.append("samples: a sample is not on the ground it names, at its height")
    if not (PAINT_GAP_M[0] < paint["smallest_gap_m"] and paint["largest_gap_m"] <= PAINT_GAP_M[1]):
        failed.append("paint: a mark dips into the road or floats above it")
    if sites["faults"]:
        failed.append("sites: a test site does not have the ground it promises")
    if files["faults"]:
        failed.append("files: a reader would not find what it reads")
    print(json.dumps({"ground": ground, "first_open_edges": open_edges, "samples": samples, "paint": paint, "sites": sites, "files": files,
                      "triangles": {name: len(mesh["triangles"]) for name, mesh in blockout["meshes"].items()},
                      "vertices": {name: len(mesh["vertices"]) for name, mesh in blockout["meshes"].items()},
                      "failed": failed}, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
