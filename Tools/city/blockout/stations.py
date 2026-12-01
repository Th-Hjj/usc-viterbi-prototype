"""Bus stop islands and the bike lane detours behind them."""
import math

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .constants import CROSSWALK_WIDTH_M
from .geometry import ease, frame_at, polygons_of, ribbon, span_along
from .model import Station, Stations


def blocked_spans(inputs, network, junctions):
    """For each corridor and side, the stretches along it where a station may not stand."""
    corridors = network.corridors
    half_band = CROSSWALK_WIDTH_M / 2
    blocked = {key: {1.0: [], -1.0: []} for key in corridors}
    for key, corridor in corridors.items():
        line, outer = corridor.line, corridor.section.bike
        reach = corridor.shape(outer + 4.0)

        def block(geometry, margin, sides=(1.0, -1.0)):
            span = span_along(line, geometry)
            if span:
                for side in sides:
                    blocked[key][side].append((span[0] - margin, span[1] + margin))

        for zone in junctions.zones:
            block(zone.intersection(reach), 4.0)
        for piece in polygons_of(network.side_carriageway.intersection(reach)):
            x, y, _, _, nx, ny = frame_at(line, line.project(piece.centroid))
            across = (piece.centroid.x - x) * nx + (piece.centroid.y - y) * ny
            block(piece, 1.0, (1.0, -1.0) if abs(across) < 2.0 else ((1.0,) if across > 0 else (-1.0,)))
        for crossing in inputs.layers.get("crossings", []):
            point = Point(crossing["xy"])
            if line.distance(point) < outer + 2.0:
                along = line.project(point)
                for side in (1.0, -1.0):
                    blocked[key][side].append((along - half_band - 1.0, along + half_band + 1.0))
    return blocked


def place_stations(inputs, network, junctions, sites):
    # Bus stop islands. The platform stands at the outer edge of the motor lanes: on a road with a
    # separator it is that separator, widened and paved; elsewhere it stands beside the lane. Bikes
    # pass behind it. A station keeps clear of junctions, side-road mouths and crossings.
    corridors, frame = network.corridors, inputs.frame
    blocked = blocked_spans(inputs, network, junctions)

    station_specs = inputs.attributes.get("stations", {})
    stations, islands, station_cycles, verges = [], [], [], []
    for stop in sorted(inputs.layers.get("stops", []), key=lambda item: item["id"]):
        spec = {**station_specs.get("defaults", {}), **station_specs.get(stop["id"], {})}
        point = Point(spec.get("center_xy", stop["xy"]))
        key = min(corridors, key=lambda k: corridors[k].line.distance(point), default=None)
        if key is None or corridors[key].line.distance(point) > corridors[key].section.bike + 6.0:
            continue
        corridor = corridors[key]
        line = corridor.line
        o0, o1, o2, o3 = corridor.section.edges
        along = line.project(point)
        x, y, _, _, nx, ny = frame_at(line, along)
        side = 1.0 if (point.x - x) * nx + (point.y - y) * ny >= 0 else -1.0
        aux = corridor.section.aux
        inner = bool(aux) and abs((point.x - x) * nx + (point.y - y) * ny) < (aux[1] + o1) / 2
        # Stops of one name on the same side and kerb share a station.
        if any(s.corridor == key and s.side == side and s.inner == inner
               and s.range[0] - 20.0 < along < s.range[1] + 20.0 for s in stations):
            continue
        width, taper = spec["island_width_m"], spec["taper_m"]
        if inner:
            # Buses on the main lanes stop at the island between the main and the aux lanes; a
            # stretch of it is paved as the platform.
            low_end, high_end = 4.0, line.length - 4.0
            for start, end in sorted(blocked[key][side]):
                if end <= along or (start < along and along - start > end - along):
                    low_end = max(low_end, end)
                else:
                    high_end = min(high_end, start)
            length = min(spec["island_length_m"], high_end - low_end)
            if length < 20.0:
                continue
            middle = min(max(along, low_end + length / 2), high_end - length / 2)
            a, b = middle - length / 2, middle + length / 2
            x, y, _, _, nx, ny = frame_at(line, min(max(along, a + 8.0), b - 8.0))
            sx, sy = x + nx * side * (aux[0] + aux[1]) / 2, y + ny * side * (aux[0] + aux[1]) / 2
            if not frame.buffer(-8.0).contains(Point(sx, sy)):
                continue
            islands.append(ribbon(line, a, b, lambda s, v=aux[0]: v, lambda s, v=aux[1]: v, side))
            stations.append(Station(stop=stop["id"], corridor=key, side=side, range=(a, b), inner=True,
                                    shelter=[round(sx, 2), round(sy, 2), round(math.degrees(math.atan2(-nx * side, -ny * side)) % 360.0, 1), stop["id"]],
                                    bike_lane_in_building_m2=0.0))
            continue
        low_end, high_end = taper + 2.0, line.length - taper - 2.0
        for start, end in sorted(blocked[key][side]):
            if end <= along or (start < along and along - start > end - along):
                low_end = max(low_end, end + taper)
            else:
                high_end = min(high_end, start - taper)
        length = min(spec["island_length_m"], high_end - low_end)
        if length < 20.0:
            continue
        middle = min(max(along, low_end + length / 2), high_end - length / 2)
        a, b = middle - length / 2, middle + length / 2
        bike_edge = max(o3, o1 + width + spec["bike_behind_m"])

        def island_edge(s, a=a, b=b, o1=o1, o2=o2, width=width):
            return o2 + (o1 + width - o2) * ease(min(s - a, b - s) / 4.0)

        def bike_outer(s, a=a, b=b, o3=o3, bike_edge=bike_edge, taper=taper):
            return o3 + (bike_edge - o3) * ease(min(s - (a - taper), (b + taper) - s) / taper)

        shelter_at = min(max(along, a + 8.0), b - 8.0)
        x, y, _, _, nx, ny = frame_at(line, shelter_at)
        sx, sy = x + nx * side * (o1 + width - 1.0), y + ny * side * (o1 + width - 1.0)
        if not frame.buffer(-8.0).contains(Point(sx, sy)):
            continue
        island = ribbon(line, a, b, lambda s, o1=o1: o1, island_edge, side)
        behind = ribbon(line, a - taper, b + taper, lambda s, a=a, b=b, o2=o2, f=island_edge: f(s) if a <= s <= b else o2, bike_outer, side)
        islands.append(island)
        station_cycles.append(behind)
        verges.append(ribbon(line, a - taper, b + taper, lambda s, o3=o3: o3, lambda s, f=bike_outer: f(s) + 2.5, side))
        blocked[key][side].append((a - taper, b + taper))
        stations.append(Station(stop=stop["id"], corridor=key, side=side, range=(a, b), inner=False,
                                shelter=[round(sx, 2), round(sy, 2), round(math.degrees(math.atan2(-nx * side, -ny * side)) % 360.0, 1), stop["id"]],
                                bike_lane_in_building_m2=round(behind.intersection(sites.built_up).area, 1)))
    island_area = unary_union(islands) if islands else Polygon()
    return Stations(stations=stations, islands=islands, island_area=island_area, cycles=station_cycles, verges=verges)
