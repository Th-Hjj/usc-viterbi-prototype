"""Where roads meet: junction zones, kerb returns, forked mouths, and the approaches to each junction."""
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .constants import CROSSWALK_WIDTH_M
from .geometry import frame_at, heading_of, line_parts, polygons_of, span_along
from .model import Approach, Junctions
from .overrides import forked_mouths


def find_junctions(inputs, network, sites):
    corridors = network.corridors
    junction_zones, junction_pairs = [], []
    # Where two corridors cross, the whole overlap of their roadways is open carriageway.
    ordered = sorted(corridors)
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            # Where a road joins only the aux lanes, the junction is that strip; the island and the
            # main lanes run past it unbroken.
            side_only = next((main for stem, main in ((first, second), (second, first))
                              if main in corridors[stem].spec.get("joins_aux_of", []) and corridors[main].section.aux), None)
            core = corridors[side_only].shape(corridors[side_only].section.aux[1]) if side_only else Polygon()
            overlap = corridors[first].shape(corridors[first].section.bike).intersection(
                corridors[second].shape(corridors[second].section.bike)).difference(core)
            if not overlap.is_empty:
                junction_zones.append(overlap.buffer(2.0).difference(core))
                junction_pairs.append((first, second, junction_zones[-1], side_only))

    # Kerb returns: where a side road meets another road, or two main roads cross, the corner of the
    # kerb is rounded instead of square. Closing the outline of all roadways finds those corners.
    radius = inputs.defaults.get("corner_radius_m", 0.0)
    roadway = unary_union([network.side_carriageway] + [c.shape(c.section.bike) for c in corridors.values()] + junction_zones)
    corners = [p for p in polygons_of(roadway.buffer(radius).buffer(-radius).difference(roadway))
               if p.area < 80.0 and not p.intersects(sites.built_up)] if radius > 0 else []

    # Where a side road splits into two one-way branches before it meets the main road, the mouth
    # is one wide flare with painted hatching in the middle, not a raised island.
    forks = forked_mouths(inputs.proposed)
    fork_zones = [Polygon(j["branch_nodes_xy"]).buffer(4.5) for j in forks]
    return Junctions(zones=junction_zones, pairs=junction_pairs, corners=corners, forks=forks, fork_zones=fork_zones)


def lane_uses(lanes, left, straight, right):
    """Which movements each approach lane serves, from the centre of the road outwards."""
    if not (left or straight or right):
        straight = True
    if lanes == 1:
        return [("L" if left else "") + ("S" if straight else "") + ("R" if right else "")]
    if straight:
        uses = ["S"] * lanes
        if left:
            uses[0] = "L" if lanes >= 3 else "LS"
        if right:
            uses[-1] = "SR"
        return uses
    # The stem of a T-junction: the inner lanes turn left, the outer ones right.
    turning_left = (lanes + 1) // 2 if left and right else (lanes if left else 0)
    return ["L"] * turning_left + ["R"] * (lanes - turning_left)


def find_approaches(network, junctions, marking_frame):
    """Fill in junctions.approaches. Needs every corridor's crossings (crossings.locate) first."""
    corridors = network.corridors
    half_band = CROSSWALK_WIDTH_M / 2
    # Approaches: every place a corridor's traffic arrives at a junction. Each has a stop line, and
    # its lanes are assigned to the movements the junction offers.
    approaches = {key: [] for key in corridors}
    for first, second, zone, side_only in junctions.pairs:
        centre = zone.centroid
        for key, other in ((first, second), (second, first)):
            corridor, across_line = corridors[key], corridors[other].line
            line = corridor.line
            meeting = across_line.project(centre)
            # The arms of the crossing road that actually leave this junction; a road that ends here has one.
            arms = [across_line.interpolate(meeting + reach) for reach in (-35.0, 35.0)
                    if (meeting > 40.0 if reach < 0 else across_line.length - meeting > 40.0)]
            if side_only == key:
                # Only the aux lanes on the junction's side arrive here; the main lanes pass by.
                x, y, _, _, nx, ny = frame_at(line, line.project(centre))
                zone_side = 1.0 if (centre.x - x) * nx + (centre.y - y) * ny > 0 else -1.0
                spans = [(span_along(line, zone), (zone_side,))]
                lanes = corridor.section.lane_centres[corridor.section.main_lanes:]
            else:
                spans = [(sorted((line.project(Point(inside.coords[0])), line.project(Point(inside.coords[-1])))), (-1.0, 1.0))
                         for inside in line_parts(line.intersection(zone))]
                lanes = corridor.section.lane_centres
            for (enter, leave), sides in spans:
                # Traffic keeps right: towards the junction it is on the right of its own direction.
                for station, side in ((enter, -1.0), (leave, 1.0)):
                    if side not in sides:
                        continue
                    # The stop line is a metre short of the junction, or of the crossing in front of it.
                    ahead = [abs(s - station) for s in corridor.crossings if 0.0 <= (s - station) * side < 25.0]
                    at = station + side * (max(ahead) + half_band + 1.0 if ahead else 1.0)
                    if not 1.0 < at < line.length - 1.0:
                        continue
                    travel = -side
                    x, y, tx, ty, nx, ny = frame_at(line, at)
                    # The forked road itself has no single approach; its branches are one-way.
                    if any(network.corridor_of_name.get(fork.get("where")) == key and zone.distance(Point(x, y)) < 12.0
                           for fork, zone in zip(junctions.forks, junctions.fork_zones)):
                        continue
                    turns = [(arm.x - centre.x) * nx * travel + (arm.y - centre.y) * ny * travel for arm in arms]
                    beyond = line.length - leave if travel > 0 else enter
                    if side_only == key:
                        # The joining road is on the right; the aux lanes carry on past it.
                        movements = (False, True, True)
                    elif side_only == other:
                        # Aux lanes are one-way: the only way out of the joining road is to the right.
                        movements = (False, False, True)
                    else:
                        movements = (any(t > 0 for t in turns), beyond > 25.0, any(t < 0 for t in turns))
                    approaches[key].append(Approach(at=at, side=side, travel=travel, xy=(x, y), lanes=lanes,
                                                    heading=heading_of(tx * travel, ty * travel),
                                                    uses=lane_uses(len(lanes), *movements),
                                                    marked=marking_frame.contains(Point(x, y))))
    junctions.approaches = approaches
