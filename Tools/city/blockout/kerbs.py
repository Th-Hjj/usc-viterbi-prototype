"""Kerb stones along every edge of the road surface, and the dropped kerbs at crossings.

Only the plan shapes are made here. surface.py gives them their heights and builds the faces of
the kerb stones, which reach down to the road wherever a kerb stands above it.
"""
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from .constants import CROSSWALK_WIDTH_M
from .geometry import polygons_of
from .model import Ramp

# A ramp's outline starts this far out in the road, so that no strip of kerb is left in front of
# its mouth where the road's edge falls a little short of the kerb line.
RAMP_APRON_M = 0.4
# Where the road's edge is not straight across the mouth, the ramp starts at its far side. If the
# road runs on further than this, there is no kerb to drop.
RAMP_SETBACK_MAX_M = 2.5
# A piece of a clipped ramp narrower than this is left to the ground it was cut from.
RAMP_MIN_WIDTH_M = 0.1
# A crossing end where less than this share of the front slope fits gets no ramp at all.
RAMP_MIN_FRONT = 0.5


def build_ramps(ground, crossings, sites):
    """A three-sided ramp at every kerbed end of every crossing. Fills in ground.ramps and each
    crossing's ramp_built."""
    frame, road_surface, spec = ground.frame, ground.road_surface, ground.spec
    reveal = ground.top - ground.low
    half_band = CROSSWALK_WIDTH_M / 2
    # What a ramp may not take the place of, in the order the lost area is counted.
    barriers = [("road", road_surface), ("water", ground.water), ("building", sites.built_up)]
    ramp_polygons = []
    for crossing in crossings:
        point, (dx, dy), (nx, ny) = crossing.point, crossing.along, crossing.across
        for end, (sign, distance, kerbed) in enumerate(zip((1.0, -1.0), crossing.reach, crossing.has_kerb)):
            if not kerbed:
                continue
            ramp = Ramp(crossing=crossing.source["id"], end=end,
                        foot=(point.x + sign * nx * distance, point.y + sign * ny * distance), along=(dx, dy),
                        up=(sign * nx, sign * ny), half_width=half_band, depth=reveal / spec.ramp_slope,
                        flare=reveal / spec.ramp_side_slope, apron=RAMP_APRON_M, polygons=[], kept=0.0, lost_m2={})
            # The kerb line was found on the crossing's axis. Across the 4 m of the mouth the road's
            # edge can bend away from it, at the corner of a junction above all, and a ramp that
            # started on the line would then begin with a step where the road reaches past it.
            setback = road_reach(ramp, road_surface)
            if setback > RAMP_SETBACK_MAX_M - 0.01:
                ground.ramps_dropped.append({"crossing": ramp.crossing, "end": end,
                                             "why": "the road runs on behind the kerb line: no kerb to drop"})
                continue
            ramp.foot, ramp.apron, ramp.setback = ramp.at(0.0, setback), RAMP_APRON_M + setback, setback
            shape, behind = ramp.outline(), ramp.behind()
            for name, barrier in [("frame", None)] + barriers + [("ramp", unary_union(ramp_polygons))]:
                clipped = shape.intersection(frame) if barrier is None else shape.difference(barrier)
                lost = behind.intersection(shape).area - behind.intersection(clipped).area
                if lost > 0.005:
                    ramp.lost_m2[name] = round(lost, 2)
                shape = clipped
            # A strip a few centimetres wide, left over between two roads, is not part of a ramp.
            parts = [part for part in polygons_of(shape) if not part.buffer(-RAMP_MIN_WIDTH_M / 2).is_empty]
            shape = unary_union(parts)
            ramp.kept = behind.intersection(shape).area / behind.area
            ramp.front_kept = ramp.front().intersection(shape).area / ramp.front().area
            if ramp.front_kept < RAMP_MIN_FRONT:
                ground.ramps_dropped.append({"crossing": ramp.crossing, "end": end, "lost_m2": ramp.lost_m2,
                                             "why": f"only {ramp.front_kept:.0%} of the front slope fits"})
                continue
            ramp.polygons = parts
            ramp_polygons += ramp.polygons
            ground.ramps.append(ramp)
            crossing.ramp_built[end] = True
    ground.ramp_area = unary_union(ramp_polygons)


def road_reach(ramp, road_surface):
    """How far behind the kerb line the road surface reaches across the mouth of a ramp."""
    half = ramp.half_width
    mouth = Polygon([ramp.at(-half, -0.5), ramp.at(half, -0.5), ramp.at(half, RAMP_SETBACK_MAX_M), ramp.at(-half, RAMP_SETBACK_MAX_M)])
    front_of_line = LineString([ramp.at(-half, -0.25), ramp.at(half, -0.25)])
    reach = 0.0
    for part in polygons_of(road_surface.intersection(mouth)):
        # Only road that the mouth opens onto; another road behind the sidewalk is not its edge.
        if part.intersects(front_of_line):
            reach = max(reach, float(ramp.local(part.exterior.coords)[1].max()))
    return reach


def raise_kerbs(ground):
    """Cut the kerb stones out of the raised ground along the road surface, and the ramps with them."""
    # Kerb stones edge everything raised above the road, except where a ramp cuts through.
    ramps = ground.ramp_area
    raised = unary_union([ground.sidewalk, ground.plaza_grand, ground.community_brick, ground.block, ground.turf])
    kerb = raised.intersection(ground.road_surface.buffer(ground.spec.kerb_width_m)).difference(ramps)
    ground.sidewalk_all = unary_union([ground.sidewalk, ground.plaza_grand, ground.community_brick])
    ground.sidewalk = ground.sidewalk.difference(kerb).difference(ramps)
    ground.plaza_grand = ground.plaza_grand.difference(kerb).difference(ramps)
    ground.community_brick = ground.community_brick.difference(kerb).difference(ramps)
    ground.block = ground.block.difference(kerb).difference(ramps)
    ground.turf = ground.turf.difference(kerb).difference(ramps)
    ground.kerb = kerb
