"""The road network as plan shapes: corridors for the main roads, buffered map lines for the rest."""
from shapely.geometry import LineString, Polygon
from shapely.ops import substring, unary_union

from .constants import ALLEY_CLASSES, MARKED, VEHICLE, WALK
from .geometry import line_parts, smooth_centreline
from .model import Corridor, RoadNetwork
from .sections import corridor_section, side_road_section


def read_corridors(inputs):
    """Corridors, the name of each one's roads, and the IDs of the map roads they replace."""
    layers, attributes = inputs.layers, inputs.attributes
    # Main roads are built as corridors: one smooth centreline and a symmetric cross-section.
    corridor_specs = {k: v for k, v in attributes.get("corridors", {}).items() if not k.startswith("_")}
    corridor_of_name = {name: key for key, spec in corridor_specs.items() for name in spec["names"]}
    grouped = {}
    for road in layers["roads"]:
        key = corridor_of_name.get(road.get("name"))
        if key and road["class"] in MARKED and road.get("tunnel") != "yes":
            grouped.setdefault(key, []).append(road)
    corridors = {}
    for key, members in sorted(grouped.items()):
        spec = corridor_specs[key]
        section = corridor_section(spec)
        corridors[key] = Corridor(key=key, spec=spec, line=smooth_centreline([LineString(r["xy"]) for r in members]),
                                  section=section)
    corridor_ids = {road["id"] for members in grouped.values() for road in members}
    # A road that ends at another one stops at that road's centreline instead of running through it.
    for key in sorted(corridors):
        for other in sorted(corridors):
            if other == key or other in corridor_specs[key].get("through", []):
                continue
            line = corridors[key].line
            meeting = line.intersection(corridors[other].line)
            if meeting.is_empty:
                continue
            where = line.project(meeting if meeting.geom_type == "Point" else meeting.representative_point())
            if where < 60.0:
                corridors[key].line = substring(line, where, line.length)
            elif line.length - where < 60.0:
                corridors[key].line = substring(line, 0.0, where)

    # A road that only joins another road's aux lanes stops at the island, short of the main lanes.
    for key in sorted(corridors):
        for other in corridor_specs[key].get("joins_aux_of", []):
            if other in corridors and corridors[other].section.aux:
                parts = line_parts(corridors[key].line.difference(corridors[other].shape(corridors[other].section.aux[1])))
                if parts:
                    corridors[key].line = max(parts, key=lambda part: part.length)
    return corridors, corridor_of_name, corridor_ids


def build_network(inputs, areas):
    layers, attributes, defaults, frame = inputs.layers, inputs.attributes, inputs.defaults, inputs.frame
    corridors, corridor_of_name, corridor_ids = read_corridors(inputs)

    plaza_drives = set()
    vehicle, main_vehicle, alley_vehicle, cycle, walk, verge = [], [], [], [], [], []
    road_report = []
    for road in layers["roads"]:
        if road.get("tunnel") == "yes" or road["class"] not in defaults["by_class"] or road["id"] in corridor_ids:
            continue
        line = LineString(road["xy"])
        # A driveway across a square is part of the square's paving, not a kerbed road.
        if road["class"] == "service" and line.intersection(areas.plaza_area).length > 0.6 * line.length:
            plaza_drives.add(road["id"])
            continue
        # The map's separate cycle tracks beside a main road are replaced by that corridor's own bike lane.
        if road["class"] == "cycleway" and any(
                line.intersection(c.shape(c.section.bike + 14.0)).length > 0.3 * line.length for c in corridors.values()):
            continue
        entry = side_road_section(attributes, road)
        half_width = entry["carriageway_m"] / 2
        if road["class"] in VEHICLE:
            shape = line.buffer(half_width, cap_style="flat", join_style="round")
            vehicle.append(shape)
            if road["class"] in ALLEY_CLASSES:
                alley_vehicle.append(shape)
            else:
                main_vehicle.append(shape)
            if entry["sidewalk_m"] > 0:
                verge.append(line.buffer(half_width + entry["sidewalk_m"], cap_style="flat", join_style="round"))
            if line.intersects(frame):
                road_report.append({"id": road["id"], "class": road["class"], "carriageway_m": entry["carriageway_m"], "sidewalk_m": entry["sidewalk_m"]})
        elif road["class"] == "cycleway":
            cycle.append(line.buffer(half_width, cap_style="flat", join_style="round"))
        elif (road["class"] in WALK and road.get("bridge") != "yes"
              and attributes["roads"].get(road["id"], {}).get("walk_level") != "indoor_descent"):
            walk.append(line.buffer(half_width, cap_style="round", join_style="round"))

    side_carriageway = unary_union(vehicle) if vehicle else Polygon()
    planters = []
    for corridor in corridors.values():
        o0, o1, o2, o3 = corridor.section.edges
        aux = corridor.section.aux
        # The median and the island between main and aux lanes are raised strips inside the roadway.
        inside = [corridor.shape(o0)] if o0 > 0 else []
        if aux:
            inside.append(corridor.shape(aux[1]).difference(corridor.shape(aux[0])))
        planters += inside
        corridor_motor = corridor.shape(o1).difference(unary_union(inside)) if inside else corridor.shape(o1)
        vehicle.append(corridor_motor)
        main_vehicle.append(corridor_motor)
        if o3 > o2:
            cycle.append(corridor.shape(o3).difference(corridor.shape(o2)))
        verge.append(corridor.shape(o3 + corridor.section.sidewalk_m))
        if o2 > o1:
            planters.append(corridor.shape(o2).difference(corridor.shape(o1)))

    side_roads = [(road, LineString(road["xy"]), side_road_section(attributes, road)["carriageway_m"]) for road in layers["roads"]
                  if road["class"] in VEHICLE and road.get("tunnel") != "yes" and road["id"] not in corridor_ids
                  and road["id"] not in plaza_drives]
    return RoadNetwork(corridors=corridors, corridor_of_name=corridor_of_name, corridor_ids=corridor_ids,
                       plaza_drives=plaza_drives, side_roads=side_roads, side_carriageway=side_carriageway,
                       vehicle=vehicle, main_vehicle=main_vehicle, alley_vehicle=alley_vehicle,
                       cycle=cycle, walk=walk, verge=verge, planters=planters, road_report=road_report)
