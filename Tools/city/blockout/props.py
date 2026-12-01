"""Where street furniture stands by rule: trees, lamps, bus shelters, signals, bollards and the rest.

Only positions are produced; Tools/unreal/setup_street_props.py places the models. Every list is
[x, y, heading_deg] or [x, y, heading_deg, scale]; a heading is the compass direction the prop's
local +X faces. Rules follow what stands where on these streets
(Data/City/raw/research/equad_landmarks/street_character.md); exact positions are generated.
"""
import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

from .constants import VEHICLE
from .geometry import clear_of, frame_at, heading_of, line_parts, polygons_of, unit_hash
from .model import RuleProps
from .sections import side_road_section

TREE_SPACING_M = 11.0
TREE_CLEARANCE_M = 8.5


def tree_candidates(inputs, network, areas):
    """Candidate tree positions: (in paving, in planted strips)."""
    # Street trees: placeholders for the planting that gives these streets their look. One row on each
    # side of every road that has a sidewalk, and one around the edge of each square.
    candidates = []
    # Trees that stand in planted strips (separators, medians) rather than in the paving.
    strip_candidates = []
    for key, corridor in sorted(network.corridors.items()):
        outer = corridor.section.bike
        o0, o1, o2, _ = corridor.section.edges
        aux = corridor.section.aux
        in_separator = corridor.spec.get("trees") == "separator" and o2 > o1
        if corridor.spec.get("median_trees") and o0 > 0:
            distance = TREE_SPACING_M / 2
            while distance < corridor.line.length:
                strip_candidates.append(corridor.line.interpolate(distance))
                distance += TREE_SPACING_M
        if corridor.spec.get("aux_trees") and aux:
            for side in (1.0, -1.0):
                for part in line_parts(corridor.line.offset_curve(side * sum(aux) / 2)):
                    distance = TREE_SPACING_M / 2
                    while distance < part.length:
                        strip_candidates.append(part.interpolate(distance))
                        distance += TREE_SPACING_M
        for side in (1.0, -1.0):
            row = corridor.line.offset_curve(side * ((o1 + o2) / 2 if in_separator else outer + 1.3))
            for part in line_parts(row):
                distance = TREE_SPACING_M / 2
                while distance < part.length:
                    (strip_candidates if in_separator else candidates).append(part.interpolate(distance))
                    distance += TREE_SPACING_M
    for road in sorted(inputs.layers["roads"], key=lambda r: r["id"]):
        if (road.get("tunnel") == "yes" or road["class"] not in VEHICLE or road["id"] in network.corridor_ids
                or road["id"] in network.plaza_drives):
            continue
        entry = side_road_section(inputs.attributes, road)
        if entry["sidewalk_m"] <= 0:
            continue
        line = LineString(road["xy"])
        setback = entry["carriageway_m"] / 2 + min(1.5, entry["sidewalk_m"] / 2)
        for side in (1.0, -1.0):
            row = line.parallel_offset(setback, "left" if side > 0 else "right")
            for part in (row.geoms if hasattr(row, "geoms") else [row]):
                distance = TREE_SPACING_M / 2
                while distance < part.length:
                    candidates.append(part.interpolate(distance))
                    distance += TREE_SPACING_M
    for plaza in areas.plazas:
        ring = plaza.buffer(-5.0)
        for part in polygons_of(ring):
            distance = 0.0
            while distance < part.exterior.length:
                candidates.append(part.exterior.interpolate(distance))
                distance += TREE_SPACING_M * 1.2
    return candidates, strip_candidates


def kerb_lamps(inputs, network, paved_only):
    street_lights = []
    for key, corridor in sorted(network.corridors.items()):
        outer = corridor.section.bike
        for side in (1.0, -1.0):
            # Lamps stand at the kerb, staggered between the two sides.
            for part in line_parts(corridor.line.offset_curve(side * (outer + 0.6))):
                distance = 9.0 if side > 0 else 26.0
                while distance < part.length:
                    lamp = part.interpolate(distance)
                    if inputs.frame.buffer(-5.0).contains(lamp) and paved_only.contains(lamp):
                        # The lamp's arm reaches over the road: its heading points at the centreline.
                        toward = corridor.line.interpolate(corridor.line.project(lamp))
                        heading = math.degrees(math.atan2(toward.x - lamp.x, toward.y - lamp.y)) % 360.0
                        street_lights.append([round(lamp.x, 2), round(lamp.y, 2), round(heading, 1)])
                    distance += 34.0
    return street_lights


def plant_trees(inputs, ground, built, paved_only, clear, candidates, strip_candidates):
    """Trees that survive the placement rules, and the positions of those that stand in planted strips."""
    # Trees are placed as instances of the street-tree models, so only positions are produced here:
    # x, y, a heading and a scale, both varied by position so that reruns give the same row.
    planted, trees, in_strips = [], [], set()
    for point, in_strip in [(c, True) for c in strip_candidates] + [(c, False) for c in candidates]:
        x, y = round(point.x, 2), round(point.y, 2)
        if max(abs(x), abs(y)) > inputs.half - 4 or clear.contains(point):
            continue
        if in_strip:
            # A strip narrows to nothing at junctions and crossings; a tree needs soil around it.
            if not ground.planter.buffer(-0.25).contains(point):
                continue
            in_strips.add((x, y))
        elif not paved_only.contains(point) or unary_union([ground.carriageway, ground.alley]).distance(point) < 0.8:
            continue
        if ground.water.distance(point) < 8.0 or built.distance(point) < 2.5:
            continue
        if any(math.hypot(x - px, y - py) < TREE_CLEARANCE_M for px, py in planted):
            continue
        planted.append((x, y))
        trees.append([x, y, round(360.0 * unit_hash(x, y), 1), round(0.72 + 0.3 * unit_hash(y, x, 5.0), 3)])
    return trees, in_strips


def shelters(inputs, ground, stations, paved_only):
    # Shelters stand on the bus stop islands, open side to the road.
    bus_shelters = [station.shelter for station in stations.stations]
    station_specs = inputs.attributes.get("stations", {})
    road_surface = ground.road_surface
    # A stop that has no island stands on the sidewalk at the nearest kerb, on the side it is known to be.
    kerb_edges = unary_union([polygon.boundary for polygon in polygons_of(paved_only)]).intersection(road_surface.buffer(0.4))
    compass = {"东": (1.0, 0.0), "西": (-1.0, 0.0), "南": (0.0, -1.0), "北": (0.0, 1.0)}
    for stop in sorted(inputs.layers.get("stops", []), key=lambda item: item["id"]):
        spec = station_specs.get(stop["id"], {})
        if spec.get("form") != "kerbside" or any(s.stop == stop["id"] for s in stations.stations):
            continue
        x, y = spec.get("center_xy", stop["xy"])
        edges = kerb_edges
        if spec.get("side") in compass:
            # Only kerbs on the named side of the stop point; the point itself is often in the road.
            ex, ey = compass[spec["side"]]
            edges = edges.intersection(box(x - 60, y - 60, x + 60, y + 60).intersection(
                Polygon([(x - ey * 200, y + ex * 200), (x + ey * 200, y - ex * 200),
                         (x + ey * 200 + ex * 200, y - ex * 200 + ey * 200), (x - ey * 200 + ex * 200, y + ex * 200 + ey * 200)])))
        if edges.is_empty:
            continue
        kerb = nearest_points(edges, Point(x, y))[0]
        if kerb.distance(Point(x, y)) > 25.0:
            continue
        # Step back from the kerb into the paving, away from the road.
        best = max(((road_surface.distance(Point(kerb.x + 1.4 * math.cos(a), kerb.y + 1.4 * math.sin(a))), a)
                    for a in (math.radians(d) for d in range(0, 360, 15))
                    if paved_only.contains(Point(kerb.x + 1.4 * math.cos(a), kerb.y + 1.4 * math.sin(a)))), default=None)
        if best is None or not inputs.frame.buffer(-8.0).contains(kerb):
            continue
        sx, sy = kerb.x + 1.4 * math.cos(best[1]), kerb.y + 1.4 * math.sin(best[1])
        if all(math.hypot(sx - other[0], sy - other[1]) > 15.0 for other in bus_shelters):
            bus_shelters.append([round(sx, 2), round(sy, 2), heading_of(-math.cos(best[1]), -math.sin(best[1])), stop["id"]])
    return bus_shelters


def signal_sites(network, junctions):
    """A signal pole at the kerb beside every painted stop line, its arm reaching over the approach."""
    sites = []
    for key, corridor in sorted(network.corridors.items()):
        o3 = corridor.section.bike
        for approach in junctions.approaches[key]:
            if not approach.marked:
                continue
            x, y, _, _, nx, ny = frame_at(corridor.line, approach.at)
            side = approach.side
            sites.append([round(x + nx * side * (o3 + 0.7), 2), round(y + ny * side * (o3 + 0.7), 2),
                          round(math.degrees(math.atan2(-nx * side, -ny * side)) % 360.0, 1)])
    return sites


def place_props(inputs, network, junctions, stations, areas, sites, ground):
    attributes = inputs.attributes
    built = sites.built_up
    paved_only = ground.sidewalk_all.difference(built).difference(ground.ramp_area.buffer(1.0))
    candidates, strip_candidates = tree_candidates(inputs, network, areas)
    street_lights = kerb_lamps(inputs, network, paved_only)
    planting = attributes.get("planting", {})
    clear = unary_union([Polygon(zone["polygon_xy"]) for zone in planting.get("clear_zones", [])]) if planting.get("clear_zones") else Polygon()
    trees, in_strips = plant_trees(inputs, ground, built, paved_only, clear, candidates, strip_candidates)

    bus_shelters = shelters(inputs, ground, stations, paved_only)

    signals = []
    for site in signal_sites(network, junctions):
        if clear_of(site, signals, 4.0) and clear_of(site, bus_shelters, 6.0) and not built.buffer(0.5).contains(Point(site[0], site[1])):
            signals.append(site)

    # Beside each shelter: the stop sign at the downstream end and a litter bin at the other.
    bus_stop_signs, bins = [], []
    for x, y, heading, _ in bus_shelters:
        fx, fy = math.sin(math.radians(heading)), math.cos(math.radians(heading))
        ax, ay = fy, -fx
        bus_stop_signs.append([round(x + ax * 5.2 + fx * 0.3, 2), round(y + ay * 5.2 + fy * 0.3, 2), heading])
        bins.append([round(x - ax * 5.2, 2), round(y - ay * 5.2, 2), heading])

    # At each dropped kerb: bollards across the top of the ramp to keep cars off the sidewalk, a
    # bin on one flank and a planter box on the other, both on level paving just past the flares.
    # The gaps between bollards are 1.3 m, too narrow for a car, and one of them is on the centre
    # line, so a bike riding straight up the ramp passes through.
    bollards, flower_boxes = [], []
    for ramp in ground.ramps:
        (kx, ky), (dx, dy), (ox, oy) = ramp.foot, ramp.along, ramp.up
        facing = heading_of(-ox, -oy)
        top, flank = ramp.depth + 0.3, ramp.half_width + ramp.flare
        for across in (-2.0, -0.67, 0.67, 2.0):
            bollards.append([round(kx + ox * top + dx * across, 2), round(ky + oy * top + dy * across, 2), facing])
        bin_at = [round(kx + ox * 1.0 + dx * (flank + 1.0), 2), round(ky + oy * 1.0 + dy * (flank + 1.0), 2), facing]
        box_at = [round(kx + ox * 0.9 - dx * (flank + 1.3), 2), round(ky + oy * 0.9 - dy * (flank + 1.3), 2), facing]
        if paved_only.contains(Point(bin_at[0], bin_at[1])) and clear_of(bin_at, bins, 8.0) and clear_of(bin_at, signals, 1.5):
            bins.append(bin_at)
        boxes = attributes.get("furniture", {}).get("flower_boxes", {})
        known = "near_xy" not in boxes or math.hypot(box_at[0] - boxes["near_xy"][0], box_at[1] - boxes["near_xy"][1]) < boxes["radius_m"]
        if known and paved_only.contains(Point(box_at[0], box_at[1])) and clear_of(box_at, signals, 1.5):
            flower_boxes.append(box_at)

    # Around each square: low lamps, and benches facing in.
    plaza_lamps, benches = [], []
    for plaza in areas.plazas:
        centre = plaza.centroid
        for inset, spacing, start, out in ((9.0, 24.0, 0.0, plaza_lamps), (6.5, 21.0, 10.0, benches)):
            for ring in polygons_of(plaza.buffer(-inset)):
                distance = start
                while distance < ring.exterior.length:
                    spot = ring.exterior.interpolate(distance)
                    distance += spacing
                    if not paved_only.contains(spot) or ground.water.distance(spot) < 10.0 or clear.contains(spot):
                        continue
                    out.append([round(spot.x, 2), round(spot.y, 2), heading_of(centre.x - spot.x, centre.y - spot.y)])

    # Props must not stand inside one another: a shelter keeps lamps and trees clear of its length,
    # and a tree keeps clear of posts and benches.
    street_lights = [lamp for lamp in street_lights if clear_of(lamp, bus_shelters, 6.5) and clear_of(lamp, signals, 2.5)]
    posts = street_lights + signals + plaza_lamps + bus_stop_signs + benches + bins
    trees = [tree for tree in trees if clear_of(tree, bus_shelters, 8.0) and clear_of(tree, posts, 3.0)]
    # Two forms of plane tree share the rows; the smaller one is the minority.
    trees_a = [tree for tree in trees if unit_hash(tree[0] * 1.7, tree[1] * 0.3) >= 0.38]
    trees_b = [[t[0], t[1], t[2], round(t[3] + 0.2, 3)] for t in trees if unit_hash(t[0] * 1.7, t[1] * 0.3) < 0.38]
    # Every tree stands in a pit, squared up with the road it lines.
    tree_pits = []
    for tree in trees:
        # A tree in a planted strip shares its soil; only a tree in paving has a pit of its own.
        if (tree[0], tree[1]) in in_strips:
            continue
        spot = Point(tree[0], tree[1])
        near = min(network.corridors.values(), key=lambda c: c.line.distance(spot), default=None)
        heading = 0.0
        if near is not None and near.line.distance(spot) < near.section.bike + 4.0:
            along = near.line.project(spot)
            a, b = near.line.interpolate(max(0.0, along - 0.5)), near.line.interpolate(min(near.line.length, along + 0.5))
            heading = heading_of(b.x - a.x, b.y - a.y)
        tree_pits.append([tree[0], tree[1], heading])
    rule_props = {"trees_a": trees_a, "trees_b": trees_b, "tree_pits": tree_pits, "street_lights": street_lights,
                  "plaza_lamps": plaza_lamps, "bus_shelters": bus_shelters, "bus_stop_signs": bus_stop_signs, "bins": bins,
                  "signals": signals, "bollards": bollards, "flower_boxes": flower_boxes, "benches": benches}
    return RuleProps(kinds=rule_props, tree_count=len(trees))
