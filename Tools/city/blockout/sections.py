"""Cross-section templates: how wide each band of a road is.

The numbers are data: a corridor's bands come from its entry in attributes.json `corridors`, a side
road's carriageway and sidewalk from `road_defaults` and `roads`. This module turns an entry into
offsets from the centreline.
"""
from .model import CrossSection

# Clear strip between the outermost lane and whatever edges the motor lanes, on each side of an island too.
EDGE_STRIP_M = 0.25


def corridor_section(spec):
    """The cross-section of a corridor from its entry in attributes.json."""
    o0 = spec["median_m"] / 2
    lanes, lane = spec["lanes_each_way"], spec["lane_m"]
    lane_centres = [(o0 + (k + 0.5) * lane, lane) for k in range(lanes)]
    lane_lines = [o0 + k * lane for k in range(1, lanes)]
    o1 = o0 + lanes * lane + EDGE_STRIP_M
    aux = None
    if spec.get("aux_lanes_each_way"):
        # A side road for local traffic beyond a planted island: main lanes, island, aux lanes.
        aux_lanes, aux_lane = spec["aux_lanes_each_way"], spec.get("aux_lane_m", lane)
        aux = (o1, o1 + spec["aux_separator_m"])
        lane_centres += [(aux[1] + EDGE_STRIP_M + (k + 0.5) * aux_lane, aux_lane) for k in range(aux_lanes)]
        lane_lines += [aux[1] + EDGE_STRIP_M + k * aux_lane for k in range(1, aux_lanes)]
        o1 = aux[1] + EDGE_STRIP_M + aux_lanes * aux_lane + EDGE_STRIP_M
    o2 = o1 + spec["separator_m"]
    o3 = o2 + spec["bike_m"]
    return CrossSection(median=o0, motor=o1, separator=o2, bike=o3, sidewalk_m=spec["sidewalk_m"], aux=aux,
                        lane_centres=lane_centres, lane_lines=lane_lines, main_lanes=lanes)


def section_class(road):
    # A named service road is an alley people live on; an unnamed one is a driveway inside a plot.
    return "alley" if road["class"] == "service" and road.get("name") else road["class"]


def side_road_section(attributes, road):
    """Carriageway and sidewalk widths of a road that is not a corridor."""
    defaults = attributes["road_defaults"]
    entry = dict(defaults["by_class"][section_class(road)])
    if road.get("oneway") == "yes" and "carriageway_oneway_m" in entry:
        entry["carriageway_m"] = entry["carriageway_oneway_m"]
    if "lanes" in road:
        entry["carriageway_m"] = int(road["lanes"]) * defaults["lane_width_m"] + 2 * defaults["edge_m"]
    entry.update({k: v for k, v in attributes["roads"].get(road["id"], {}).items() if k in entry})
    return entry
