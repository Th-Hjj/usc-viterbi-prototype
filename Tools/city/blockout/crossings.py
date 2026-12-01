"""Pedestrian crossings: where they span a road, and their stripes.

A crossing is a band of stripes across the carriageway, and at each end that meets a kerb a
dropped kerb (kerbs.py), which is also the only way a small-wheeled bike gets between the road and
the sidewalk. In blockout.json a crossing's `ramps` says at which ends one was built.
"""
import math

from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from .constants import CROSSWALK_WIDTH_M
from .geometry import line_parts
from .mesh import add_strip
from .model import Crossing, CrossingMarks
from .overrides import crossing_changes


def locate(inputs, network, junctions, ground):
    """Every crossing that is built. Records each one on its corridor (Corridor.crossings)."""
    frame, corridors, vehicle_lines = inputs.frame, network.corridors, network.side_roads
    road_surface = ground.road_surface
    half_band = CROSSWALK_WIDTH_M / 2
    found = []
    no_main_span, _, added = crossing_changes(inputs.proposed)
    for crossing in sorted(inputs.layers.get("crossings", []), key=lambda c: c["id"]) + added:
        point = Point(crossing["xy"])
        if not frame.buffer(-6.0).contains(point):
            continue
        # On a corridor the crossing spans the whole roadway, bike lanes included, kerb to kerb.
        near = min(corridors.items(), key=lambda item: item[1].line.distance(point), default=None)
        # A point beside the motor lanes that sits on a side road belongs to that side road's mouth.
        beside = near and near[1].line.distance(point) > near[1].section.motor and any(
            item[1].distance(point) < 3.0 for item in vehicle_lines)
        if near and not beside and near[1].line.distance(point) < near[1].section.bike + 2.0:
            key, corridor = near
            line = corridor.line
            along = line.project(point)
            # A cycle track crossing a side entrance is not a zebra crossing over the main road.
            if crossing["id"] in no_main_span:
                continue
            if any(zone.contains(point) for zone in junctions.zones) or any(abs(along - s) < 9.0 for s in corridor.crossings):
                continue
            corridor.crossings.append(along)
            point = line.interpolate(along)
            a, b = line.interpolate(max(0.0, along - 1.0)), line.interpolate(min(line.length, along + 1.0))
            span = math.hypot(b.x - a.x, b.y - a.y)
            dx, dy = (b.x - a.x) / span, (b.y - a.y) / span
            nx, ny = -dy, dx
            reach = [corridor.section.bike, corridor.section.bike]
            band = LineString([(point.x - nx * reach[1], point.y - ny * reach[1]),
                               (point.x + nx * reach[0], point.y + ny * reach[0])]).buffer(half_band, cap_style="flat")
            found.append(Crossing(source=crossing, road_id="corridor:" + key, point=point, along=(dx, dy), across=(nx, ny),
                                  reach=reach, has_kerb=[True, True], band=band))
            continue
        if not vehicle_lines:
            continue
        road, line, width = min(vehicle_lines, key=lambda item: item[1].distance(point))
        if line.distance(point) > 3.0:
            continue
        along = line.project(point)
        a, b = line.interpolate(max(0.0, along - 1.0)), line.interpolate(min(line.length, along + 1.0))
        span = math.hypot(b.x - a.x, b.y - a.y)
        if span < 1e-6:
            continue
        dx, dy = (b.x - a.x) / span, (b.y - a.y) / span
        nx, ny = -dy, dx
        # Follow the crossing each way until it leaves the road surface. Where it runs into a side
        # road instead of a kerb, stop at this road's own edge and build no ramp on that side.
        reach, has_kerb = [], []
        limit = width / 2 + 2.0
        for sign in (1.0, -1.0):
            ray = LineString([(point.x, point.y), (point.x + sign * nx * 40.0, point.y + sign * ny * 40.0)])
            first = next((g for g in line_parts(ray.intersection(road_surface)) if g.distance(point) < 0.05), None)
            length = first.length if first is not None else 0.0
            has_kerb.append(0.5 <= length <= limit)
            reach.append(min(length, width / 2) if length > limit else length)
        if max(reach) < 1.0:
            continue
        band = LineString([(point.x - nx * reach[1], point.y - ny * reach[1]),
                           (point.x + nx * reach[0], point.y + ny * reach[0])]).buffer(half_band, cap_style="flat")
        found.append(Crossing(source=crossing, road_id=road["id"], point=point, along=(dx, dy), across=(nx, ny),
                              reach=reach, has_kerb=has_kerb, band=band))
    return found


def bands(crossings, frame):
    """The striped areas of all crossings, as one shape inside the square."""
    return unary_union([crossing.band for crossing in crossings]).intersection(frame)


def paint_crossings(inputs, crossings, paint):
    """Zebra stripes. Returns the zones other paint keeps out of, and the report."""
    half_band = CROSSWALK_WIDTH_M / 2
    _, luminous, _ = crossing_changes(inputs.proposed)
    crosswalk_zones, crossing_report = [], []
    for item in crossings:
        crossing, point, (dx, dy), (nx, ny), reach = item.source, item.point, item.along, item.across, item.reach
        offset = -reach[1] + 0.5
        while offset < reach[0] - 0.5:
            cx, cy = point.x + nx * offset, point.y + ny * offset
            if paint.frame.contains(Point(cx, cy)):
                add_strip(paint.white, (cx - dx * half_band, cy - dy * half_band), (cx + dx * half_band, cy + dy * half_band), 0.2, paint.heights)
            offset += 1.0
        crosswalk_zones.append(item.band.buffer(1.5))
        crossing_report.append({"id": crossing["id"], "road": item.road_id, "length_m": round(sum(reach), 1),
                                "xy": [round(point.x, 2), round(point.y, 2)], "across": [round(nx, 4), round(ny, 4)],
                                "reach_m": [round(reach[0], 2), round(reach[1], 2)], "ramps": item.ramp_built,
                                "luminous": crossing["id"] in luminous})
    return CrossingMarks(zones=crosswalk_zones, report=crossing_report)
