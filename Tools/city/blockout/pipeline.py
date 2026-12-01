"""The stages of a blockout build, in order.

Each stage reads what earlier ones produced (see model.py). The ground is first a set of plan
shapes; surface.build turns them into one surface with heights, and everything after that (paint,
props, the verification data) takes its heights from model.Ground.
"""
from . import (buildings, crossings, fountain, ground, inputs, junctions, kerbs, markings, network, output, overrides, props,
               ride_surface, stations, surface)
from .constants import CROSSWALK_WIDTH_M
from .mesh import Mesh
from .model import Blockout, Paint


def build(district, half):
    """Build a district's blockout in memory."""
    data = inputs.load(district, half)

    # Roads as plan shapes.
    areas = ground.read_areas(data)
    sites = buildings.read_footprints(data)
    roads = network.build_network(data, areas)
    meetings = junctions.find_junctions(data, roads, sites)
    stops = stations.place_stations(data, roads, meetings, sites)

    # The ground: plan shapes, then crossings opened through raised ground, ramps and kerb stones,
    # and all of it laid into one surface.
    land = ground.partition(data, roads, meetings, stops, areas)
    zebras = crossings.locate(data, roads, meetings, land)
    land.open_crossings(crossings.bands(zebras, data.frame))
    kerbs.build_ramps(land, zebras, sites)
    kerbs.raise_kerbs(land)
    meshes = surface.build(land)

    # Paint lies on the road surface, a little above it. Paint has width, so marks are kept a
    # little inside the frame.
    lift = data.surface.mark_lift_m
    paint = Paint(white=Mesh(), yellow=Mesh(), heights=lambda xy: land.road_heights(xy) + lift,
                  frame=data.frame.buffer(-CROSSWALK_WIDTH_M))
    zebra_marks = crossings.paint_crossings(data, zebras, paint)
    markings.paint_side_roads(data, roads, meetings, zebra_marks, paint)
    junctions.find_approaches(roads, meetings, paint.frame)
    markings.paint_forks(meetings, paint)
    markings.paint_corridors(roads, meetings, zebra_marks, paint)
    meshes["mark_white"] = paint.white
    meshes["mark_yellow"] = paint.yellow

    surfaces, areas_m2 = ground.plan_areas(land)
    meshes["building"], building_report, areas_m2["building"] = buildings.build_buildings(data, sites, land.top)

    rule_made = props.place_props(data, roads, meetings, stops, areas, sites, land)
    placed, prop_assets, suppressed, settled = overrides.apply_authored(rule_made.kinds, data.authored, data.repo, land)

    meshes["jet"], meshes["stone"] = fountain.placeholder(land.water, data.levels["water"], data.authored.replace_fountain)

    result = Blockout(inputs=data, network=roads, junctions=meetings, stations=stops, sites=sites, ground=land,
                      paint=paint, surfaces=surfaces, meshes=meshes, areas=areas_m2, building_report=building_report,
                      crossings=zebras, crossing_report=zebra_marks.report, props=placed, prop_assets=prop_assets,
                      suppressed=suppressed, settled=settled, tree_count=rule_made.tree_count)
    result.ride_surface = ride_surface.describe(result)
    return result


def run(district, half):
    """Build a district's blockout and write it into Data/City/build/<district>/."""
    result = build(district, half)
    output.write_json(result)
    output.write_ride_surface(result)
    output.write_plan(result)
    try:
        from .puddle_hydro import build_puddle_hydro_prior
        build_puddle_hydro_prior(result)
    except ImportError:
        pass  # Optional when scipy/pillow are not installed in minimal blockout invocations
    output.print_summary(result)
    return 0
