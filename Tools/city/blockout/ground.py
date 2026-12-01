"""Ground surfaces: the square partitioned into carriageway, alley, cycle track, paving tiers,
green beds/turf and water.

Only plan shapes are made here. Kerb stones and the ramps through them are cut out in kerbs.py,
and surface.py turns all of it into one surface with heights (see model.Ground).
"""
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .geometry import polygons_of
from .model import Areas, Ground
from .overrides import lawns_and_beds, paved_forecourts


def read_areas(inputs):
    plazas = [Polygon(a["xy"]).buffer(0) for a in inputs.layers["areas"] if a["class"] == "square"]
    waters = [Polygon(a["xy"]).buffer(0) for a in inputs.layers["areas"] if a["class"] == "water"]
    lawns, beds = lawns_and_beds(inputs.authored)
    soil_all = unary_union([lawns, beds]) if not (lawns.is_empty and beds.is_empty) else Polygon()
    return Areas(plazas=plazas, plaza_area=unary_union(plazas), forecourts=paved_forecourts(inputs.proposed, inputs.authored),
                 soil=soil_all, lawns=lawns, beds=beds, waters=waters)


def _zoning_shapes(inputs, non_road, areas, network):
    """Automatic semantic paving zones from OSM plazas, authored forecourts, and building_typology.json.
    Returns (plaza_grand_mask, community_brick_mask) within non_road so material boundaries follow
    road kerbs or clean property lines rather than arbitrary buffers."""
    typology = inputs.typology or {}
    by_id = {b["id"]: b.get("typology") for b in typology.get("existing_buildings", []) if "id" in b}
    bldg_polys = {}
    for b in inputs.layers.get("buildings", []):
        bid = b.get("id")
        if bid in by_id and len(b.get("xy", [])) >= 3:
            poly = Polygon(b["xy"]).buffer(0)
            if not poly.is_empty:
                bldg_polys[bid] = (by_id[bid], poly)

    grand_types = {"LM", "COM-MID"}
    comm_types = {"RES-OLD", "RES-HIGH", "PUB-CIVIC"}

    comm_seed_polys = []
    for zone in typology.get("infill_zones", []):
        if zone.get("primary_typology") in ("RES-OLD", "RES-HIGH", "PUB-CIVIC", "COM-LOW"):
            pts = zone.get("polygon_xy", [])
            if len(pts) >= 3:
                poly = Polygon(pts).buffer(0)
                if not poly.is_empty:
                    comm_seed_polys.append(poly)
    for _, (t, poly) in bldg_polys.items():
        if t in comm_types:
            minx, miny, maxx, maxy = poly.bounds
            comm_seed_polys.append(box(minx - 10.0, miny - 10.0, maxx + 10.0, maxy + 10.0))

    # Main corridor municipal sidewalks stay crisp municipal granite (sidewalk), never residential brick.
    corridor_verge = (unary_union([c.shape(c.section.bike + c.section.sidewalk_m) for c in network.corridors.values()])
                      if network.corridors else Polygon())
    plaza_union = unary_union(areas.plazas + areas.forecourts) if (areas.plazas or areas.forecourts) else Polygon()
    comm_seed = unary_union(comm_seed_polys) if comm_seed_polys else Polygon()

    grand_parts, comm_parts = [], []
    for island in polygons_of(non_road):
        if island.area < 1.0:
            continue
        island_types = set()
        island_grand_boxes = []
        for _, (t, poly) in bldg_polys.items():
            if t == "EXCLUDED":
                continue
            if island.intersects(poly) and island.intersection(poly).area > 0.25 * poly.area:
                island_types.add(t)
                if t in grand_types:
                    minx, miny, maxx, maxy = poly.bounds
                    island_grand_boxes.append(box(minx - 24.0, miny - 24.0, maxx + 24.0, maxy + 24.0))

        plaza_hit = island.intersection(plaza_union) if not plaza_union.is_empty else Polygon()
        comm_hit = island.intersection(comm_seed).difference(corridor_verge) if not comm_seed.is_empty else Polygon()

        has_grand = bool(island_grand_boxes) or (plaza_hit.area > 0.25 * island.area)
        has_non_grand = bool(island_types - grand_types) or (comm_hit.area > 0.15 * island.area)

        if has_grand and not has_non_grand:
            # Pure landmark / commercial plaza city block: seamless grand granite from kerb to kerb.
            grand_parts.append(island)
        elif has_grand:
            if not comm_hit.is_empty:
                comm_parts.append(comm_hit)
            g_area = unary_union([plaza_hit] + [island.intersection(b) for b in island_grand_boxes])
            if not comm_hit.is_empty:
                g_area = g_area.difference(comm_hit)
            if not g_area.is_empty:
                grand_parts.append(g_area)
        else:
            if not plaza_hit.is_empty:
                grand_parts.append(plaza_hit)
            if not comm_hit.is_empty:
                comm_parts.append(comm_hit.difference(plaza_hit) if not plaza_hit.is_empty else comm_hit)

    plaza_grand_mask = unary_union(grand_parts) if grand_parts else Polygon()
    community_brick_mask = unary_union(comm_parts).difference(plaza_grand_mask) if comm_parts else Polygon()
    return plaza_grand_mask, community_brick_mask


def partition(inputs, network, junctions, stations, areas):
    frame = inputs.frame
    island_area = stations.island_area
    water = unary_union(areas.waters).intersection(frame)

    # 1. Road network: main/arterial carriageway vs backstreet/residential concrete alley vs cycle track.
    main_vehicle = network.main_vehicle + junctions.zones + junctions.corners + junctions.fork_zones
    carriageway = unary_union(main_vehicle).intersection(frame).difference(water).difference(island_area)
    alley_raw = unary_union(network.alley_vehicle) if network.alley_vehicle else Polygon()
    alley = alley_raw.intersection(frame).difference(carriageway).difference(water).difference(island_area)
    road_motor = unary_union([carriageway, alley])
    cycle_track = unary_union(network.cycle + stations.cycles).difference(island_area).intersection(frame).difference(road_motor).difference(water)
    road_surface = unary_union([carriageway, alley, cycle_track])

    # 2. Explicit green areas: raised roadway planters + authored beds -> block (soil); authored lawns -> turf.
    planter = unary_union(network.planters).intersection(frame).difference(road_surface).difference(water).difference(island_area)
    turf = areas.lawns.intersection(frame).difference(road_surface).difference(water).difference(planter)
    beds = areas.beds.intersection(frame).difference(road_surface).difference(water).difference(turf)
    block = unary_union([planter, beds])

    # 3. Walkable urban hardscape partitioned cleanly without fallback seams:
    #    plaza_grand (landmark/square granite) | community_brick (residential/civic brick) | sidewalk (municipal granite default).
    non_road = frame.difference(road_surface).difference(water)
    hardscape = non_road.difference(turf).difference(block)
    plaza_mask, comm_mask = _zoning_shapes(inputs, non_road, areas, network)
    plaza_grand = hardscape.intersection(plaza_mask)
    community_brick = hardscape.intersection(comm_mask).difference(plaza_grand)
    sidewalk = hardscape.difference(plaza_grand).difference(community_brick)

    return Ground(frame=frame, levels=inputs.levels, spec=inputs.surface,
                  carriageway=carriageway, alley=alley, cycle_track=cycle_track,
                  sidewalk=sidewalk, plaza_grand=plaza_grand, community_brick=community_brick,
                  block=block, turf=turf, water=water, planter=planter, road_surface=road_surface)


def plan_areas(ground):
    """The plan shape of every kind of ground, and its area, for the plan drawing and the report."""
    surfaces = {
        "carriageway": ground.carriageway,
        "alley": ground.alley,
        "cycle": ground.cycle_track,
        "sidewalk": ground.sidewalk,
        "plaza_grand": ground.plaza_grand,
        "community_brick": ground.community_brick,
        "block": ground.block,
        "turf": ground.turf,
        "water": ground.water,
    }
    areas = {name: round(geometry.area, 1) for name, geometry in surfaces.items()}
    areas["kerb"] = round(ground.kerb.area, 1)
    areas["ramp"] = round(ground.ramp_area.area, 1)
    return surfaces, areas
