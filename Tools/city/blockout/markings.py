"""Road paint other than zebra stripes: lane lines, stop lines, lane arrows and hatching."""
import math

from shapely.geometry import Point, Polygon
from shapely.ops import substring, unary_union

from .constants import DASH_M, GAP_M, LINE_WIDTH_M, MARKED, SOLID_LANE_M
from .geometry import frame_at, line_parts
from .mesh import add_strip, add_triangle
from .sections import section_class


def add_painted_line(mesh, line, heights, dash=None):
    """Paint along a line: solid, or dashes of dash[0] metres separated by dash[1]."""
    step = sum(dash) if dash else 3.0
    paint = dash[0] if dash else 3.0
    distance = 0.0
    while distance < line.length - 0.2:
        a = line.interpolate(distance)
        b = line.interpolate(min(distance + paint, line.length))
        add_strip(mesh, (a.x, a.y), (b.x, b.y), LINE_WIDTH_M / 2, heights)
        distance += step


def add_arrow(mesh, centre, forward, left, use, heights):
    """A 6 m lane arrow for the movements in `use` (letters L, S, R), pointing along `forward`."""
    def at(u, v):
        return (centre[0] + forward[0] * u + left[0] * v, centre[1] + forward[1] * u + left[1] * v)

    straight = "S" in use
    add_strip(mesh, at(-3.0, 0.0), at(0.6 if straight else 0.9, 0.0), 0.15, heights)
    if straight:
        add_triangle(mesh, [at(0.6, 0.45), at(0.6, -0.45), at(3.0, 0.0)], heights)
    # A turn branches off sideways on a short stem; lower down when the arrow also points ahead.
    branch = -1.0 if straight else 0.75
    for letter, hand in (("L", 1.0), ("R", -1.0)):
        if letter in use:
            add_strip(mesh, at(branch, 0.0), at(branch, 0.5 * hand), 0.15, heights)
            add_triangle(mesh, [at(branch - 0.5, 0.5 * hand), at(branch + 0.5, 0.5 * hand), at(branch, 1.35 * hand)], heights)


def paint_side_roads(inputs, network, junctions, crossing_marks, paint):
    """Lane lines of the roads that are not corridors, and their stop lines at main roads."""
    frame, attributes = inputs.frame, inputs.attributes
    vehicle_lines, corridors = network.side_roads, network.corridors
    white, yellow, inner_frame, heights, marking_report = paint.white, paint.yellow, paint.frame, paint.heights, paint.report
    crosswalk_zones = crossing_marks.zones
    # Lane markings. A junction is a point where three or more road arms meet; lines stop short of it.
    arms = {}
    for road, line, width in vehicle_lines:
        last = len(road["xy"]) - 1
        for index, (x, y) in enumerate(road["xy"]):
            entry = arms.setdefault((round(x, 2), round(y, 2)), [0, 0.0])
            entry[0] += 1 if index in (0, last) else 2
            entry[1] = max(entry[1], width)
    side_junctions = unary_union([Point(key).buffer(width / 2 + 3.0) for key, (count, width) in arms.items() if count >= 3]
                                 + crosswalk_zones)
    # A side road's own paint stops where it reaches a main road's roadway.
    corridor_roadway = unary_union([c.shape(c.section.bike + 0.5) for c in corridors.values()] + junctions.zones + junctions.corners)
    for road, line, width in vehicle_lines:
        if road["class"] not in MARKED or not line.intersects(frame):
            continue
        lanes = int(attributes["roads"].get(road["id"], {}).get("lanes", road.get("lanes", 0))) or max(1, round((width - 0.5) / 3.25))
        lane_width = (width - 0.5) / lanes
        drawn = []
        if road.get("oneway") == "yes":
            drawn += [(-(width - 0.5) / 2 + k * lane_width, white, (DASH_M, GAP_M)) for k in range(1, lanes)]
        else:
            # Opposing traffic is separated by yellow: a double line on four lanes or more.
            drawn += [(o, yellow, None) for o in ((-0.15, 0.15) if lanes >= 4 else (0.0,))]
            for k in range(1, lanes // 2):
                drawn += [(k * lane_width, white, (DASH_M, GAP_M)), (-k * lane_width, white, (DASH_M, GAP_M))]
        for offset, mesh, dash in drawn:
            shifted = line.offset_curve(offset) if abs(offset) > 1e-6 else line
            for part in line_parts(shifted.intersection(inner_frame).difference(side_junctions).difference(corridor_roadway)):
                if part.length < 3.0:
                    continue
                add_painted_line(mesh, part, heights, dash)
                marking_report["yellow_lines" if mesh is yellow else "white_lines"] += 1

    # A stop line where a street or alley runs out into a main road. Driveways have none.
    for road, line, width in vehicle_lines:
        if section_class(road) == "service" or not line.intersects(frame):
            continue
        one_way = road.get("oneway") == "yes"
        for part in line_parts(line.difference(corridor_roadway)):
            if part.length < 8.0:
                continue
            for arriving_forward in (True, False):
                end = Point(part.coords[-1] if arriving_forward else part.coords[0])
                if corridor_roadway.distance(end) > 0.3 or (one_way and not arriving_forward):
                    continue
                station = part.length - 1.5 if arriving_forward else 1.5
                x, y, tx, ty, nx, ny = frame_at(part, station)
                here = Point(x, y)
                if not inner_frame.contains(here) or any(zone.contains(here) for zone in crosswalk_zones):
                    continue
                # Traffic keeps right: on a two-way street the line covers the right-hand half only.
                right = -1.0 if arriving_forward else 1.0
                edge = width / 2 - 0.25
                near = -edge if one_way else 0.15
                add_strip(white, (x + nx * right * near, y + ny * right * near), (x + nx * right * edge, y + ny * right * edge), 0.2, heights)
                marking_report["stop_lines"] = marking_report.get("stop_lines", 0) + 1


def paint_forks(junctions, paint):
    # Hatching in each fork: a triangle pointing at the split, outlined and striped.
    white, heights, marking_report = paint.white, paint.heights, paint.report
    for fork in junctions.forks:
        cx, cy = fork["marking_center_xy"]
        apex_x, apex_y = fork["branch_nodes_xy"][0]
        span = math.hypot(apex_x - cx, apex_y - cy) or 1.0
        ux, uy = (apex_x - cx) / span, (apex_y - cy) / span
        px, py = -uy, ux
        hatch_width, hatch_length = sum(fork["marking_width_range_m"]) / 2, sum(fork["marking_length_range_m"]) / 2
        tip = (cx + ux * hatch_length / 2, cy + uy * hatch_length / 2)
        left = (cx - ux * hatch_length / 2 + px * hatch_width / 2, cy - uy * hatch_length / 2 + py * hatch_width / 2)
        right = (cx - ux * hatch_length / 2 - px * hatch_width / 2, cy - uy * hatch_length / 2 - py * hatch_width / 2)
        for a, b in ((tip, left), (left, right), (right, tip)):
            add_strip(white, a, b, LINE_WIDTH_M / 2, heights)
        distance = 1.5
        while distance < hatch_length - 2.0:
            reach = hatch_width / 2 * (1.0 - distance / hatch_length) - 0.2
            mx, my = cx - ux * (hatch_length / 2 - distance), cy - uy * (hatch_length / 2 - distance)
            add_strip(white, (mx - px * reach, my - py * reach), (mx + px * reach, my + py * reach), 0.22, heights)
            distance += 1.5
        marking_report["hatched_forks"] = marking_report.get("hatched_forks", 0) + 1


def paint_corridors(network, junctions, crossing_marks, paint):
    # Corridor markings: yellow between opposing traffic, white between lanes (dashed, then solid for
    # the last stretch before a stop line, where lanes may no longer be changed), solid white where a
    # bike lane has no raised separator.
    corridors, approaches = network.corridors, junctions.approaches
    white, yellow, inner_frame, heights, marking_report = paint.white, paint.yellow, paint.frame, paint.heights, paint.report
    paint_free = unary_union(junctions.zones + crossing_marks.zones + [network.side_carriageway.buffer(1.5)]
                             + junctions.corners + junctions.fork_zones)
    paintable = inner_frame.difference(paint_free)
    for key, corridor in sorted(corridors.items()):
        spec, line = corridor.spec, corridor.line
        o0, o1, o2, o3 = corridor.section.edges
        no_changing = []
        for approach in approaches[key]:
            ends = sorted((approach.at, approach.at + approach.side * SOLID_LANE_M))
            stretch = substring(line, max(0.0, ends[0]), min(line.length, ends[1]))
            if stretch.length > 1.0:
                inner_edge = approach.lanes[0][0] - approach.lanes[0][1] / 2 - 0.3
                no_changing.append(stretch.buffer(approach.side * (o1 + 0.3), single_sided=True, cap_style="flat").difference(
                    corridor.shape(inner_edge)))
        no_changing = unary_union(no_changing) if no_changing else Polygon()
        drawn = []
        if o0 == 0:
            drawn += [(o, yellow, None) for o in ((-0.15, 0.15) if spec["lanes_each_way"] >= 2 else (0.0,))]
        for offset in corridor.section.lane_lines:
            drawn += [(offset, white, (DASH_M, GAP_M)), (-offset, white, (DASH_M, GAP_M))]
        if o2 == o1 and o3 > o2:
            drawn += [(o1, white, None), (-o1, white, None)]
        for offset, mesh, dash in drawn:
            shifted = line.offset_curve(offset) if abs(offset) > 1e-6 else line
            pieces = [(shifted.intersection(paintable), dash)]
            if dash:
                pieces = [(pieces[0][0].difference(no_changing), dash), (pieces[0][0].intersection(no_changing), None)]
            for geometry, style in pieces:
                for part in line_parts(geometry):
                    if part.length < 3.0:
                        continue
                    add_painted_line(mesh, part, heights, style)
                    marking_report["yellow_lines" if mesh is yellow else "white_lines"] += 1
        for approach in approaches[key]:
            side, travel = approach.side, approach.travel
            x, y, tx, ty, nx, ny = frame_at(line, approach.at)
            if not approach.marked:
                continue
            first_lane, last_lane = approach.lanes[0], approach.lanes[-1]
            inner, outer = side * (first_lane[0] - first_lane[1] / 2 + 0.3), side * (last_lane[0] + last_lane[1] / 2 + 0.05)
            add_strip(white, (x + nx * inner, y + ny * inner), (x + nx * outer, y + ny * outer), 0.2, heights)
            if o3 > o2:
                # Bikes stop at the same line.
                add_strip(white, (x + nx * side * (o2 + 0.15), y + ny * side * (o2 + 0.15)),
                          (x + nx * side * (o3 - 0.15), y + ny * side * (o3 - 0.15)), 0.1, heights)
            marking_report["stop_lines"] = marking_report.get("stop_lines", 0) + 1
            # A 6 m arrow in each approach lane, set back from the stop line.
            for lane, use in enumerate(approach.uses):
                across = side * approach.lanes[lane][0]
                if not inner_frame.contains(Point(x + nx * across + tx * side * 9.0, y + ny * across + ty * side * 9.0)):
                    continue
                add_arrow(white, (x + nx * across + tx * side * 9.0, y + ny * across + ty * side * 9.0),
                          (tx * travel, ty * travel), (nx * travel, ny * travel), use, heights)
                marking_report["arrows"] = marking_report.get("arrows", 0) + 1
                marking_report.setdefault("lane_uses", {}).setdefault(key, set()).add("|".join(approach.uses))
