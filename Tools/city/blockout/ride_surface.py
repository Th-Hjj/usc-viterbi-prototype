"""ride_surface.json: what the ground is made of, and points to check it with.

The report says how much of each kind of ground there is, that the kinds tile the square, how
high and how steep each is, and what became of the ramps. The samples are points with the height
the ground has there; whoever holds the built level can drop a ray at each one and compare. The
test sites are places where a scripted ride can try one thing at a time (test_sites.py).
"""
import numpy
import shapely
from shapely.ops import unary_union
from shapely.strtree import STRtree

from . import test_sites
from .geometry import frame_at
from .surface import CONTOUR_STEP_M, area_of

# The kinds of ground as the samples and the report name them: the mesh names, and ramps apart.
NAMES = {
    "carriageway": "carriageway",
    "alley": "alley",
    "cycle_track": "cycle",
    "sidewalk": "sidewalk",
    "plaza_grand": "plaza_grand",
    "community_brick": "community_brick",
    "block": "block",
    "turf": "turf",
    "kerb": "kerb",
    "ramp": "ramp",
    "water": "water",
}
GRID_COUNT = 56
KERB_SITES = 300
# Samples keep this far from every wall, where the height jumps.
STEP_CLEARANCE_M = 0.03


def candidates(result):
    """Points worth checking, before any is ruled out: (x, y, what it is there for)."""
    ground, half, corridors = result.ground, result.inputs.half, result.network.corridors
    points = []
    step = 2 * half / GRID_COUNT
    points += [(-half + (i + 0.5) * step, -half + (j + 0.5) * step, "grid") for i in range(GRID_COUNT) for j in range(GRID_COUNT)]

    # Across kerb lines, at even distances along all of them: the kerb stone, the gutter, the road.
    kerb_lines = [line for line in shapely.get_parts(shapely.line_merge(unary_union(ground.surface.kerb_lines))).tolist()
                  if line.length > 1.0]
    spacing = sum(line.length for line in kerb_lines) / KERB_SITES if kerb_lines else 0.0
    passed = spacing / 2
    for line in kerb_lines:
        while passed < line.length:
            x, y, _, _, nx, ny = frame_at(line, passed)
            points += [(x + nx * offset, y + ny * offset, "kerb") for offset in (-0.4, -0.2, -0.075, 0.075, 0.2, 0.4)]
            passed += spacing
        passed -= line.length

    # Up the middle of every ramp from the road onto the sidewalk, and over both flares.
    for ramp in ground.ramps:
        points += [ramp.at(0.0, t) + ("ramp",) for t in numpy.arange(-0.6, ramp.depth + 0.61, 0.3).tolist()]
        for side in (1.0, -1.0):
            points += [ramp.at(side * (ramp.half_width + ramp.flare * a), ramp.depth * t) + ("ramp",)
                       for a, t in ((0.25, 0.15), (0.5, 0.15), (0.75, 0.1), (0.25, 0.5), (0.5, 0.35), (0.1, 0.8))]

    # Across the whole width of each corridor at four places, kerb to kerb and a little beyond.
    inside = ground.frame.buffer(-10.0)
    for key, corridor in sorted(corridors.items()):
        stations = [s for s in numpy.arange(0.0, corridor.line.length, 1.0).tolist() if inside.contains(corridor.line.interpolate(s))]
        reach = corridor.section.bike + 1.5
        for share in (0.125, 0.375, 0.625, 0.875):
            if not stations:
                break
            x, y, _, _, nx, ny = frame_at(corridor.line, stations[int(share * len(stations))])
            points += [(x + nx * offset, y + ny * offset, "crown") for offset in numpy.arange(-reach, reach + 0.01, 0.75).tolist()]
    return points


def sample_points(result):
    """[x, y, z, surface] for every candidate that is not ruled out, and how many came from where."""
    ground, half = result.ground, result.inputs.half
    points = candidates(result)
    xy = numpy.round(numpy.array([(x, y) for x, y, _ in points]), 3)
    spots = shapely.points(xy)
    keep = (numpy.abs(xy) < half - STEP_CLEARANCE_M).all(axis=1)
    # Not inside a building, where a ray from above meets the roof first.
    built = result.sites.built_up.buffer(STEP_CLEARANCE_M)
    shapely.prepare(built)
    keep &= ~shapely.intersects(built, spots)
    # Not at a wall: a kerb face, the edge of the water, the side of a clipped ramp.
    walls = ground.surface.walls
    if walls:
        tree = STRtree(shapely.linestrings(numpy.array([[(w[0], w[1]), (w[2], w[3])] for w in walls])))
        near, _ = tree.query(spots, predicate="dwithin", distance=STEP_CLEARANCE_M)
        keep[near] = False
    # Not under the placeholder fountain, whose jets arc over the pool.
    if result.meshes["jet"].triangles:
        keep &= numpy.hypot(xy[:, 0], xy[:, 1]) > 15.5
    kinds, heights = ground.sample(xy)
    samples, counts = [], {}
    for index in numpy.flatnonzero(keep).tolist():
        samples.append([float(xy[index][0]) + 0.0, float(xy[index][1]) + 0.0, round(float(heights[index]), 4) + 0.0, NAMES[kinds[index]]])
        counts[points[index][2]] = counts.get(points[index][2], 0) + 1
    return samples, counts


def describe(result):
    """The content of ride_surface.json."""
    data, ground = result.inputs, result.ground
    surface, spec = ground.surface, ground.spec
    shapes = {NAMES[kind]: area_of(getattr(ground, kind)) for kind in (
        "carriageway", "alley", "cycle_track", "sidewalk", "plaza_grand", "community_brick", "block", "turf", "kerb", "water"
    )}
    shapes["ramp"] = area_of(ground.ramp_area)
    covered = unary_union(list(shapes.values()))
    footprints = result.sites.built_up.intersection(data.frame)
    ramps = [{"crossing": ramp.crossing, "end": ramp.end, "foot_xy": [round(ramp.foot[0], 2), round(ramp.foot[1], 2)],
              "set_back_m": round(ramp.setback, 3), "built_share": round(ramp.kept, 3),
              "front_slope_share": round(ramp.front_kept, 3), "lost_m2": ramp.lost_m2,
              "lip_m": round(ramp.lip_m, 4)} for ramp in ground.ramps]
    samples, sample_counts = sample_points(result)
    sites, site_report = test_sites.find(result)
    by_surface = {}
    for sample in samples:
        by_surface[sample[3]] = by_surface.get(sample[3], 0) + 1
    report = {
        "levels_m": {name: value for name, value in data.levels.items() if isinstance(value, (int, float))},
        "surface": {name: getattr(spec, name) for name in spec.__dataclass_fields__},
        "road_height": "levels_m.carriageway + min(crown_rise_cap_m, crossfall * distance to the nearest kerb line)",
        "classes": {NAMES[kind]: values for kind, values in surface.stats.items()},
        "tiling": {
            "frame_m2": round(data.frame.area, 1),
            "sum_of_classes_m2": round(sum(shape.area for shape in shapes.values()), 3),
            "uncovered_m2": round(data.frame.area - covered.area, 4),
            "overlap_m2": round(sum(shape.area for shape in shapes.values()) - covered.area, 4),
            "building_footprints_m2": round(footprints.area, 1),
            "note": "The seven classes tile the square by themselves. Buildings stand on block and sidewalk, which carry on "
                    "underneath them; the footprints are not an eighth class.",
            "under_buildings_m2": {name: round(shape.intersection(footprints).area, 1) for name, shape in shapes.items()
                                   if shape.intersection(footprints).area > 0.05},
        },
        "mesh": {**surface.checks, "crown_cut_off_at_most_m": round(spec.crossfall * CONTOUR_STEP_M, 4)},
        "ramps": {
            "built": len(ramps), "whole": sum(1 for ramp in ramps if ramp["built_share"] > 0.999),
            "clipped": sum(1 for ramp in ramps if ramp["built_share"] <= 0.999),
            "clipped_in_the_front_slope": sum(1 for ramp in ramps if ramp["front_slope_share"] <= 0.999),
            "clipped_by": {cause: sum(1 for ramp in ramps if cause in ramp["lost_m2"]) for cause in ("frame", "road", "water", "building", "ramp")},
            "set_back_more_than_0.1_m": sum(1 for ramp in ramps if ramp["set_back_m"] > 0.1),
            "not_built": ground.ramps_dropped,
            "depth_m": round((ground.top - ground.low) / spec.ramp_slope, 3),
            "flare_m": round((ground.top - ground.low) / spec.ramp_side_slope, 3),
            "highest_lip_m": max((ramp["lip_m"] for ramp in ramps), default=0.0),
            "list": ramps,
        },
        "props_on_sloping_ground": result.settled,
        "samples": {"count": len(samples), "by_purpose": sample_counts, "by_surface": by_surface,
                    "format": "[x east m, y north m, z m, surface]", "kept_clear_of_steps_m": STEP_CLEARANCE_M},
        "test_sites": site_report,
    }
    return {"district": data.district, "half_extent_m": data.half,
            "axes": "x east, y north, z up, metres, relative to Data/City/origin.json",
            "report": report, "samples": samples, "test_sites": sites}
