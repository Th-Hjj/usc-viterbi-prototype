"""Places where a scripted ride can try one thing at a time, for ride_surface.json `test_sites`.

Every kind is a list of up to LIMIT candidates, best first; the test checks each in the built
level and takes the first that is clear. What counts as in the way here: raised ground where the
road should be level, buildings (the footprints of those a landmark replaces too), ramps and
crossings where a plain kerb is wanted, and every placed instance in `props`, taken as a disc
because its extent is not known here.
"""
import math

import numpy
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import substring, unary_union

from .geometry import frame_at, heading_of, line_parts, polygons_of
from .surface import area_of

LIMIT = 6
PROP_RADIUS_M = 1.0
LANDMARK_RADIUS_M = 2.5         # kinds named lm_ or str_
SIDE_CLEAR_M = 1.2
STRAIGHT_MIN_M = 110.0
OPEN_MIN_RADIUS_M = 11.0


def strip(origin, forward, start, end, half_width):
    """The rectangle from `start` to `end` metres ahead of a point, `half_width` to each side."""
    (x, y), (fx, fy) = origin, forward
    lx, ly = -fy, fx
    return Polygon([(x + fx * start - lx * half_width, y + fy * start - ly * half_width),
                    (x + fx * end - lx * half_width, y + fy * end - ly * half_width),
                    (x + fx * end + lx * half_width, y + fy * end + ly * half_width),
                    (x + fx * start + lx * half_width, y + fy * start + ly * half_width)])


def discs(props, skip=()):
    """Every placed instance as a disc."""
    return unary_union([Point(item[0], item[1]).buffer(LANDMARK_RADIUS_M if name.startswith(("lm_", "str_")) else PROP_RADIUS_M, quad_segs=4)
                        for name, items in sorted(props.items()) if name not in skip for item in items])


def spread(found, apart_m, where):
    """The first LIMIT of a best-first list that are at least `apart_m` from one another."""
    chosen = []
    for item in found:
        if all(math.dist(where(item), where(other)) >= apart_m for other in chosen):
            chosen.append(item)
        if len(chosen) == LIMIT:
            break
    return chosen


def straights(result, in_the_way):
    """Straight runs along the middle of a motor lane, in the direction traffic takes there."""
    clear_m = SIDE_CLEAR_M + 0.3
    road = area_of(result.ground.carriageway).difference(in_the_way)
    shapely.prepare(road)
    found = []
    for key, corridor in sorted(result.network.corridors.items()):
        for side in (1.0, -1.0):
            for offset, _ in corridor.section.lane_centres:
                for lane in line_parts(corridor.line.offset_curve(side * offset)):
                    # Traffic keeps right: left of the centreline it runs against the line's direction.
                    forward = corridor.line.project(Point(lane.coords[-1])) > corridor.line.project(Point(lane.coords[0]))
                    if forward == (side > 0):
                        lane = LineString(lane.coords[::-1])

                    def fits(at, length):
                        chord = LineString([lane.interpolate(at), lane.interpolate(at + length)])
                        return (road.contains(chord.buffer(clear_m, cap_style="flat"))
                                and substring(lane, at, at + length).hausdorff_distance(chord) < 0.5)

                    best, at = None, 0.0
                    while at + STRAIGHT_MIN_M <= lane.length:
                        if not fits(at, STRAIGHT_MIN_M):
                            at += 10.0
                            continue
                        length = STRAIGHT_MIN_M
                        while at + length + 10.0 <= lane.length and fits(at, length + 10.0):
                            length += 10.0
                        if best is None or length > best[1]:
                            best = (at, length)
                        # A run that starts inside this one ends where this one ends.
                        at += length
                    if best:
                        a, b = lane.interpolate(best[0]), lane.interpolate(best[0] + best[1])
                        found.append({"start": [round(a.x, 2), round(a.y, 2)], "heading_deg": heading_of(b.x - a.x, b.y - a.y),
                                      "length_m": round(best[1], 1), "corridor": key, "lane_offset_m": round(side * offset, 2),
                                      "clear_each_side_m": clear_m})
    found.sort(key=lambda item: -item["length_m"])
    # Lanes of one road run side by side; two of them say little more than one.
    chosen = []
    for item in found:
        if sum(1 for other in chosen if other["corridor"] == item["corridor"]) < 2:
            chosen.append(item)
    return chosen[:LIMIT], len(found)


def open_areas(result, in_the_way):
    """Level ground clear in a circle: paving first, then the level middle of a wide carriageway."""
    ground = result.ground
    built_buf = result.sites.built_up.buffer(0.5)
    plaza_free = area_of(ground.plaza_grand).difference(in_the_way).difference(built_buf)
    paving_free = area_of(ground.sidewalk).difference(in_the_way).difference(built_buf)
    plateau = area_of(ground.carriageway).difference(
        unary_union(ground.surface.kerb_lines).buffer(ground.spec.cap_distance_m)).difference(in_the_way)
    found = []
    for surface, free in (("plaza_grand", plaza_free), ("sidewalk", paving_free), ("carriageway", plateau)):
        while len(found) < 2 * LIMIT:
            free = unary_union([part for part in polygons_of(free) if part.area > math.pi * OPEN_MIN_RADIUS_M ** 2])
            if free.is_empty:
                break
            reach = shapely.maximum_inscribed_circle(free, tolerance=0.25)
            # Half a metre is kept back: the circle was found on outlines, not on the built level.
            radius = math.floor((reach.length - 0.5) * 10) / 10
            if radius < OPEN_MIN_RADIUS_M:
                break
            centre = reach.coords[0]
            found.append({"centre": [round(centre[0], 2), round(centre[1], 2)], "radius_m": radius, "surface": surface})
            free = free.difference(Point(centre).buffer(reach.length))
    return found[:LIMIT], len(found)


def kerbs(result, in_the_way):
    """A plain kerb to ride at squarely: level road in front, level paving behind, nothing near."""
    ground = result.ground
    road = area_of(ground.road_surface).difference(in_the_way)
    paving = unary_union([
        area_of(ground.sidewalk), area_of(ground.plaza_grand), area_of(ground.community_brick), area_of(ground.kerb)
    ]).difference(in_the_way).difference(result.sites.built_up)
    avoid = unary_union([ground.ramp_area] + [crossing.band for crossing in result.crossings])
    shapely.prepare(road)
    shapely.prepare(paving)
    found = []
    for line in shapely.get_parts(shapely.line_merge(unary_union(ground.surface.kerb_lines))).tolist():
        for at in numpy.arange(2.0, line.length - 2.0, 4.0).tolist():
            x, y, _, _, nx, ny = frame_at(line, at)
            for out in ((nx, ny), (-nx, -ny)):
                # `out` points from the kerb into the road.
                if not road.contains(strip((x, y), out, 0.1, 6.5, SIDE_CLEAR_M)):
                    continue
                back = (-out[0], -out[1])
                depth = next((d for d in (15.0, 10.0, 8.0, 6.0, 5.0)
                              if paving.contains(strip((x, y), back, 0.1, ground.spec.kerb_width_m + d, SIDE_CLEAR_M))), None)
                if depth is None or strip((x, y), out, -ground.spec.kerb_width_m - 5.0, 6.5, SIDE_CLEAR_M).distance(avoid) < 4.0:
                    continue
                found.append({"road_point": [round(x + out[0] * 5.0, 2), round(y + out[1] * 5.0, 2)],
                              "heading_deg": heading_of(back[0], back[1]), "kerb_distance_m": 5.0, "sidewalk_depth_m": depth})
    found.sort(key=lambda item: -item["sidewalk_depth_m"])
    return spread(found, 40.0, lambda item: item["road_point"]), len(found)


def ramps(result, in_the_way_but_bollards):
    """Ramps built whole and flush, with road to come from and paving to arrive on.

    The bollards across the top of a ramp are left out of what is in the way: they stand 0.67 m
    either side of the middle so that a bike rides between them, and as discs of a metre they
    would close every ramp there is. The gap is given with each candidate.
    """
    ground = result.ground
    road = area_of(ground.road_surface).difference(in_the_way_but_bollards)
    paving = unary_union([
        area_of(ground.sidewalk), area_of(ground.plaza_grand), area_of(ground.community_brick)
    ]).difference(in_the_way_but_bollards).difference(result.sites.built_up)
    bollards = result.props.get("bollards", [])
    found = []
    for ramp in ground.ramps:
        if ramp.kept <= 0.999 or ramp.lip_m > 0.0005:
            continue
        clear = next((half for half in (2.0, 1.6, SIDE_CLEAR_M)
                      if road.contains(strip(ramp.foot, ramp.up, -7.0, -0.05, half))
                      and paving.contains(strip(ramp.foot, ramp.up, ramp.depth + 0.05, ramp.depth + 3.0, half))), None)
        if clear is None:
            continue
        beside = [abs(float(ramp.local([(b[0], b[1])])[0][0])) for b in bollards
                  if ramp.depth < float(ramp.local([(b[0], b[1])])[1][0]) < ramp.depth + 3.0]
        start = ramp.at(0.0, -6.0)
        found.append({"crossing": ramp.crossing, "road_point": [round(start[0], 2), round(start[1], 2)],
                      "heading_deg": heading_of(ramp.up[0], ramp.up[1]), "kerb_distance_m": 6.0, "ramp_depth_m": round(ramp.depth, 3),
                      "clear_each_side_m": clear, "bollard_gap_m": round(2 * min(beside), 2) if beside else None})
    found.sort(key=lambda item: (-item["clear_each_side_m"], item["crossing"]))
    return found[:LIMIT], len(found)


def walls(result, in_the_way):
    """A building face to ride into squarely, over level ground with no kerb on the way."""
    ground, data = result.ground, result.inputs
    paving = unary_union([
        area_of(ground.sidewalk), area_of(ground.plaza_grand), area_of(ground.community_brick)
    ]).difference(in_the_way).difference(result.sites.built_up)
    level = unary_union([
        area_of(ground.sidewalk), area_of(ground.plaza_grand), area_of(ground.community_brick),
        area_of(ground.block), area_of(ground.turf), area_of(ground.kerb)
    ]).difference(in_the_way).difference(result.sites.built_up)
    shapely.prepare(paving)
    shapely.prepare(level)
    found = []
    for building, footprint in result.sites.footprints:
        if building["id"] in data.authored.replaced_buildings:
            continue
        best = None
        for polygon in polygons_of(footprint.intersection(data.frame)):
            ring = list(orient(polygon, 1.0).exterior.coords)
            for (px, py), (qx, qy) in zip(ring, ring[1:]):
                length = math.hypot(qx - px, qy - py)
                if length < 4.0:
                    continue
                # The outline runs counter-clockwise, so the outside is to the right of each edge.
                out = ((qy - py) / length, -(qx - px) / length)
                middle = ((px + qx) / 2, (py + qy) / 2)
                path = strip(middle, out, 0.3, 9.5, SIDE_CLEAR_M)
                rank = 0 if paving.contains(path) else 1 if level.contains(path) else None
                if rank is not None and (best is None or (rank, -length) < best[0]):
                    best = ((rank, -length), {
                        "start": [round(middle[0] + out[0] * 8.0, 2), round(middle[1] + out[1] * 8.0, 2)],
                        "heading_deg": heading_of(-out[0], -out[1]), "wall_distance_m": 8.0, "building": building["id"],
                        "ground": "sidewalk" if rank == 0 else "sidewalk and block", "wall_length_m": round(length, 1)})
        if best:
            found.append(best)
    found.sort(key=lambda item: (item[0], item[1]["building"]))
    return [item[1] for item in found[:LIMIT]], len(found)


def find(result):
    """The test sites, and for the report how many of each kind there were to choose from."""
    in_the_way = discs(result.props)
    kinds = {"straight": straights(result, in_the_way), "open_area": open_areas(result, in_the_way),
             "kerb": kerbs(result, in_the_way), "ramp": ramps(result, discs(result.props, skip=("bollards",))),
             "wall": walls(result, in_the_way)}
    why_none = {
        "straight": f"no motor lane of a corridor runs straight for {STRAIGHT_MIN_M:g} m on carriageway with {SIDE_CLEAR_M + 0.3:g} m clear each side",
        "open_area": f"no paving or level carriageway is clear in a circle of {OPEN_MIN_RADIUS_M:g} m",
        "kerb": "no kerb has 6.5 m of clear road in front, 5 m of clear paving behind and no ramp or crossing within 4 m",
        "ramp": "no ramp was built whole and flush with 7 m of clear road before it and 3 m of clear paving beyond it",
        "wall": "no face of a building that still has blockout massing has 9.5 m of clear level ground in front of it"}
    report = {name: {"found": count, "listed": len(sites), **({} if sites else {"why_none": why_none[name]})}
              for name, (sites, count) in kinds.items()}
    report["obstacles"] = (f"instances in props as discs of {PROP_RADIUS_M:g} m, {LANDMARK_RADIUS_M:g} m for kinds named lm_ or str_; "
                           "building footprints, those of replaced buildings too; for ramps the bollards across their own top are left out")
    return {name: sites for name, (sites, _) in kinds.items()}, report
