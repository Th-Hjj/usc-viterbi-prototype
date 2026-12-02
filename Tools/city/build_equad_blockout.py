"""Build USC Viterbi eQuad pedestrian-plaza blockout geometry from local.json and attributes.json.

Usage (from the repository root):
    uv run --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_equad_blockout.py

Produces (in Data/City/build/equad/, ignored by Git):
    blockout.json       meshes per material slot + verified building report + USC plaza/fountain light positions
    blockout_plan.png   top-down verification plan of paving zones, fountain, lawn, lamps, and buildings

Replaces Hangzhou's Chinese vehicle-corridor ground builder (Tools/city/blockout/) with a flat,
crack-free pedestrian campus quad partition aligned to USC's 118.13 deg / 28.13 deg grid while
preserving full schema compatibility with make_blockout.py, build_weather_materials.py, and setup_weather.py.
"""

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
import numpy
from shapely.geometry import LineString, Point, Polygon, box, mapping
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blockout.buildings import FACADE_STYLES
from blockout.geometry import polygons_of
from blockout.mesh import Mesh
from blockout.overrides import read_authored

REPO = Path(__file__).resolve().parents[2]
DISTRICT = "equad"
HALF_EXTENT_M = 220.0

# Campus grid orthonormal basis from area.equad.grass-001 north edge (118.13 deg ESE / 28.13 deg NNE)
UX, UY = 0.8819, -0.4715
VX, VY = 0.4715, 0.8819


def uv_to_xy(u: float, v: float) -> tuple[float, float]:
    return (u * UX + v * VX, u * UY + v * VY)


def uv_rect(u0: float, u1: float, v0: float, v1: float) -> Polygon:
    return Polygon([
        uv_to_xy(u0, v0),
        uv_to_xy(u1, v0),
        uv_to_xy(u1, v1),
        uv_to_xy(u0, v1),
    ])


def hex_to_linear(hex_str: str) -> tuple[float, float, float]:
    """Convert sRGB #RRGGBB to linear RGB for UE vertex colors (clamped to physically safe albedo)."""
    srgb = [int(hex_str[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    lin = [((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in srgb]
    return tuple(round(max(0.03, min(0.75, c)), 4) for c in lin)


def add_flat_surface(mesh: Mesh, geom, z: float):
    """Triangulate a 2D Shapely geometry into upward-facing flat triangles at height z."""
    if geom is None or geom.is_empty:
        return
    for poly in polygons_of(geom):
        mesh.add_prism(poly, top=z, bottom=z)


def add_building_prism(mesh: Mesh, geom, top_z: float, bot_z: float, hex_color: str, style: str = "punched"):
    if geom is None or geom.is_empty or top_z <= bot_z:
        return
    r, g, b = hex_to_linear(hex_color)
    alpha = FACADE_STYLES.index(style) / 8.0
    for poly in polygons_of(geom):
        mesh.add_prism(poly, top=top_z, bottom=bot_z, color=(r, g, b, alpha))


def build_vivian_hall(mesh: Mesh, footprint: Polygon, spec: dict):
    """William Pereira 1966 Vivian Hall: 7.62 m brick podium wings + open 3x3 pilotis + 8-story tower + twin brick cores.

    All sub-volumes are strictly disjoint in plan/height (zero coplanar Z-fighting faces under HWRT/VSM).
    """
    podium_h = float(spec.get("podium_m", 7.62))
    tower_top = float(spec.get("tower_top_m", 34.3))
    cores_top = float(spec.get("cores_top_m", 37.89))

    brick_hex = "#B86B52"
    precast_hex = "#EAE5D8"

    # Twin red-brick stair/elevator end towers rising to 37.89 m
    north_core = uv_rect(29.0, 45.2, 15.85, 22.4)
    south_core = uv_rect(29.0, 45.2, -21.2, -14.25)
    cores_union = unary_union([north_core, south_core])

    # Subtract cores cleanly from 1-story brick podium wings so zero wall faces overlap coplanarly!
    north_podium = footprint.intersection(uv_rect(21.0, 54.0, 18.4, 40.0)).difference(cores_union)
    south_podium = footprint.intersection(uv_rect(21.0, 54.0, -45.0, -16.8)).difference(cores_union)
    add_building_prism(mesh, north_podium, podium_h, 0.0, brick_hex, "punched")
    add_building_prism(mesh, south_podium, podium_h, 0.0, brick_hex, "punched")

    add_building_prism(mesh, north_core, cores_top, 0.0, brick_hex, "punched")
    add_building_prism(mesh, south_core, cores_top, 0.0, brick_hex, "punched")

    # Central precast concrete brise-soleil tower lifted above the 7.62 m open breezeway (5 cm clear of core faces!)
    tower_box = uv_rect(28.4, 45.8, -14.20, 15.80)
    add_building_prism(mesh, tower_box, tower_top, podium_h, precast_hex, "punched")

    # Iconic open-air rooftop white concrete sky-beam bridging the twin brick cores
    sky_beam = uv_rect(29.4, 31.2, -14.20, 15.80)
    add_building_prism(mesh, sky_beam, 37.1, 36.1, precast_hex, "punched")
    for v_pier in (-9.5, -3.0, 3.5, 10.5):
        add_building_prism(mesh, uv_rect(29.6, 31.0, v_pier - 0.5, v_pier + 0.5), 36.1, tower_top, precast_hex, "punched")

    # 3 x 3 = 9 slender chamfered white concrete pilotis columns in the 7.62 m open ground breezeway
    for u_col in (29.4, 37.1, 44.8):
        for v_col in (-13.0, 0.8, 14.6):
            add_building_prism(mesh, uv_rect(u_col - 0.48, u_col + 0.48, v_col - 0.48, v_col + 0.48),
                               podium_h, 0.0, precast_hex, "colonnade")


def build_olin_hall(mesh: Mesh, footprint: Polygon, spec: dict):
    """William Pereira 1963 Olin Hall pinwheel: two 5-story white wings (22.59 m) + two 1-story dark brick wings (5.90 m)."""
    tall_h = float(spec.get("height_m", 22.59))
    low_h = float(spec.get("low_wing_m", 5.90))
    precast_hex = "#E5DFD0"
    dark_brick_hex = "#7A3B2E"

    east_tall = footprint.intersection(uv_rect(-87.5, -74.5, -6.2, 34.0))
    west_tall = footprint.intersection(uv_rect(-114.5, -100.8, -37.5, 3.0))
    tall_union = unary_union([east_tall, west_tall])
    se_auditorium = footprint.intersection(uv_rect(-97.0, -72.5, -40.5, -15.3)).difference(tall_union)
    nw_wing = footprint.intersection(uv_rect(-116.5, -91.0, 11.8, 37.0)).difference(tall_union)

    known = unary_union([east_tall, west_tall, se_auditorium, nw_wing])
    center_link = footprint.difference(known)

    add_building_prism(mesh, east_tall, tall_h, 0.0, precast_hex, "punched")
    add_building_prism(mesh, west_tall, tall_h, 0.0, precast_hex, "punched")
    add_building_prism(mesh, se_auditorium, low_h, 0.0, dark_brick_hex, "punched")
    add_building_prism(mesh, nw_wing, low_h, 0.0, dark_brick_hex, "punched")
    add_building_prism(mesh, center_link, 5.0, 0.0, precast_hex, "punched")
    # Central stair/elevator core linking the two 5-story bars (strictly inside center_link, zero overlap with tall wings!)
    core = center_link.intersection(uv_rect(-100.7, -87.6, -5.9, 5.9))
    add_building_prism(mesh, core, tall_h, 5.0, "#38424A", "curtain_wall")


def build_biegler_hall(mesh: Mesh, footprint: Polygon, spec: dict, extra_pylon: dict):
    """Biegler Hall (15.4 m parapet + 16.93 m roof penthouse + west terracotta billboard wall + SW 9.28 m vent pylon)."""
    parapet_h = float(spec.get("parapet_m", 15.4))
    peak_h = float(spec.get("height_m", 16.93))
    stucco_hex = "#E3E1DA"
    brick_hex = "#A66C53"

    west_blade = footprint.intersection(uv_rect(-34.0, -28.4, 15.0, 36.0))
    main_bar = footprint.difference(west_blade)
    add_building_prism(mesh, main_bar, parapet_h, 0.0, stucco_hex, "punched")
    add_building_prism(mesh, west_blade, parapet_h, 0.0, brick_hex, "punched")

    # Small recessed mechanical/stair penthouse reaching 16.93 m
    penthouse = footprint.intersection(uv_rect(-15.0, 2.0, 21.0, 29.0))
    add_building_prism(mesh, penthouse, peak_h, parapet_h, stucco_hex, "punched")

    # Freestanding SW ventilation & USC seal pylon (LARIAC6 BLD_ID=202000140246, omitted from OSM)
    px, py = extra_pylon["center_xy"]
    pu = px * UX + py * UY
    pv = px * VX + py * VY
    su, sv = extra_pylon["size_uv_m"]
    ph = float(extra_pylon["height_m"])
    pylon_poly = uv_rect(pu - su / 2, pu + su / 2, pv - sv / 2, pv + sv / 2)
    add_building_prism(mesh, pylon_poly, ph - 1.8, 0.0, "#E3E1DA", "punched")
    add_building_prism(mesh, pylon_poly, ph, ph - 1.8, brick_hex, "punched")


def build_neely_hedco(mesh: Mesh, footprint: Polygon, spec: dict):
    """Split OSM merged polygon into 1982 HEDCO (NW red brick) + bridge + 1958 Neely PCE (SE white concrete + brick tower)."""
    parapet_h = float(spec.get("parapet_m", 14.2))
    peak_h = float(spec.get("height_m", 16.92))

    hedco = footprint.intersection(uv_rect(-55.0, -33.0, -45.0, -14.0))
    pce_east_tower = footprint.intersection(uv_rect(11.4, 19.0, -39.0, -20.0))
    pce_main = footprint.difference(unary_union([hedco, pce_east_tower]))

    add_building_prism(mesh, hedco, parapet_h, 0.0, "#A85D46", "punched")
    add_building_prism(mesh, pce_main, parapet_h, 0.0, "#D6D3CB", "punched")
    add_building_prism(mesh, pce_east_tower, peak_h, 0.0, "#965442", "punched")


def build_fountain(stone_mesh: Mesh, water_mesh: Mesh, jet_mesh: Mesh, fspec: dict):
    """Build the square stepped cantilevered concrete cascading fountain at (-40.5, 23.0) aligned to quad UV."""
    fx, fy = fspec["center_xy"]
    fu = fx * UX + fy * UY
    fv = fy * VY + fx * VX
    half_s = fspec["outer_size_m"] / 2.0
    cw = fspec["curb_width_m"]
    ch = fspec["curb_height_m"]
    wz = fspec["water_z_m"]

    outer = uv_rect(fu - half_s, fu + half_s, fv - half_s, fv + half_s)
    inner = uv_rect(fu - half_s + cw, fu + half_s - cw, fv - half_s + cw, fv + half_s - cw)
    curb = outer.difference(inner)
    for poly in polygons_of(curb):
        stone_mesh.add_prism(poly, top=ch, bottom=0.0)

    # Recessed water pool floor/surface
    add_flat_surface(water_mesh, inner, wz)

    # Asymmetric cantilevered cascading concrete slabs (referencing equad_fountain_01.jpg & equad_overview_01.jpg)
    trays = [
        # (du0, du1, dv0, dv1, z_bot, z_top)
        (-3.6, 2.2, -3.2, 2.4, 0.06, 0.34),
        (-2.6, 3.5, -2.2, 3.2, 0.34, 0.58),
        (-3.3, -0.3, -2.5, 0.7, 0.58, 0.92),   # West upper jet tray
        (0.5, 3.3, -0.8, 2.5, 0.58, 0.96),     # East upper jet tray
    ]
    for du0, du1, dv0, dv1, zb, zt in trays:
        slab = uv_rect(fu + du0, fu + du1, fv + dv0, fv + dv1)
        for poly in polygons_of(slab):
            stone_mesh.add_prism(poly, top=zt, bottom=zb)

    # Two clusters of foaming vertical water jet plumes on the upper trays
    jet_centers = [
        # West tray (5 jets)
        (-2.6, -1.0, 0.92, 1.52), (-1.8, -1.0, 0.92, 1.60), (-1.0, -1.0, 0.92, 1.52),
        (-2.2, -0.2, 0.92, 1.48), (-1.4, -0.2, 0.92, 1.48),
        # East tray (6 jets)
        (1.2, 0.2, 0.96, 1.58), (1.9, 0.2, 0.96, 1.66), (2.6, 0.2, 0.96, 1.58),
        (1.2, 1.2, 0.96, 1.54), (1.9, 1.2, 0.96, 1.62), (2.6, 1.2, 0.96, 1.54),
    ]
    for du, dv, zb, zt in jet_centers:
        col = uv_rect(fu + du - 0.14, fu + du + 0.14, fv + dv - 0.14, fv + dv + 0.14)
        for poly in polygons_of(col):
            jet_mesh.add_prism(poly, top=zt, bottom=zb)

    # Return outer footprint so paving excludes the water basin cleanly, plus 4 subtle under-slab fountain lights
    lights = [
        [*uv_to_xy(fu - 1.4, fv + 1.1), 0.44],
        [*uv_to_xy(fu + 1.4, fv - 1.1), 0.44],
        [*uv_to_xy(fu - 1.6, fv - 1.2), 0.34],
        [*uv_to_xy(fu + 1.6, fv + 1.2), 0.34],
    ]
    return outer, [[round(c, 2) for c in p] for p in lights]


def main() -> int:
    build_dir = REPO / "Data" / "City" / "build" / DISTRICT
    local = json.loads((build_dir / "local.json").read_text(encoding="utf-8"))
    attrs = json.loads((REPO / "Data" / "City" / "normalized" / DISTRICT / "attributes.json").read_text(encoding="utf-8"))
    layers = local["layers"]
    frame = box(-HALF_EXTENT_M, -HALF_EXTENT_M, HALF_EXTENT_M, HALF_EXTENT_M)

    meshes = {
        name: Mesh()
        for name in ("plaza_grand", "community_brick", "sidewalk", "carriageway", "turf", "water", "stone", "jet", "building")
    }

    # Read authored overrides (landmarks.json + placements.json) before building placeholders
    authored = read_authored(REPO / "Data" / "City" / "normalized" / DISTRICT)
    replace_planters = any(bool(v.get("replaces_planter_placeholders")) for v in authored.kinds.values())

    # 1. Stepped Cascading Fountain geometry (or buried slot-preservation stubs when str_equad_fountain replaces it)
    fspec = attrs["plaza"]["fountain"]
    fx, fy = fspec["center_xy"]
    fu = fx * UX + fy * UY
    fv = fy * VY + fx * VX
    if authored.replace_fountain:
        half_s = fspec["outer_size_m"] / 2.0
        fountain_outer = uv_rect(fu - half_s, fu + half_s, fv - half_s, fv + half_s)
        fountain_lights = [
            [round(c, 2) for c in p]
            for p in (
                [*uv_to_xy(fu - 1.4, fv + 1.1), 0.44],
                [*uv_to_xy(fu + 1.4, fv - 1.1), 0.44],
                [*uv_to_xy(fu - 1.6, fv - 1.2), 0.34],
                [*uv_to_xy(fu + 1.6, fv + 1.2), 0.34],
            )
        ]
        # Keep FBX material slot indices 0..8 stable with buried 1 m quads at Z = -5.0 m (must exceed polygons_of area floor)
        stub = uv_rect(fu - 0.50, fu + 0.50, fv - 0.50, fv + 0.50)
        add_flat_surface(meshes["water"], stub, -5.0)
        add_flat_surface(meshes["jet"], stub, -5.0)
        if replace_planters:
            add_flat_surface(meshes["stone"], stub, -5.0)
    else:
        fountain_outer, fountain_lights = build_fountain(meshes["stone"], meshes["water"], meshes["jet"], fspec)

    # 2. Ground partition (strictly disjoint 2D regions covering the exact 440 m x 440 m frame -> ZERO Z-fighting)
    # 4-Building Vertical-Slice Mode: keep ONLY the 3 straight campus avenues framing the 4-building block
    # (Downey Way N, Watt Way E, McClintock Ave W — excluding parking loop service-016 & distant stubs!).
    core_perimeter_roads = {
        "road.equad.downey-way.s01",
        "road.equad.watt-way.s01",
        "road.equad.mcclintock-ave.s01",
    }
    road_polys = []
    for r in layers["roads"]:
        if r.get("id") in core_perimeter_roads and len(r.get("xy", [])) >= 2:
            road_polys.append(LineString(r["xy"]).buffer(5.5 / 2.0, cap_style=2))
    # Keep roads strictly outside the Epstein Plaza interior core box
    plaza_core = uv_rect(-74.0, 23.0, -17.0, 38.0)
    carriageway_full = (unary_union(road_polys).intersection(frame).difference(plaza_core)
                        if road_polys else Polygon())

    # Authentic USC campus raised concrete road curbs (0.22 m wide, Z=-0.06..+0.02 m -> zero floating road step!)
    road_curbs = (carriageway_full.buffer(0.22, cap_style=2, join_style=2)
                  .difference(carriageway_full).intersection(frame).difference(plaza_core))

    # Authentic USC terracotta-brick pedestrian crosswalk across Downey Way directly feeding Zone 1B Spine
    # (Watt Way crosswalk omitted since outer Rapp Hall precinct is removed -> clean uninterrupted Watt Way!).
    crosswalk_zones = uv_rect(-61.2, -56.0, 41.5, 50.0)
    road_crosswalk_brick = carriageway_full.intersection(crosswalk_zones)
    road_crosswalk_trim = (carriageway_full.intersection(crosswalk_zones.buffer(0.26, cap_style=2, join_style=2))
                           .difference(road_crosswalk_brick))
    carriageway = carriageway_full.difference(road_crosswalk_brick).difference(road_crosswalk_trim)

    # Tight unified 4-building Epstein Plaza core block (Olin, Biegler, Neely/HEDCO, Vivian ONLY!):
    # Everything outside this block (North of Downey Way, East of Watt Way, West of McClintock, South of Bloom Walk)
    # is pure, clean, unified campus park turf with ZERO stray building pads or outer concrete aprons!
    campus_paved_envelope = uv_rect(-123.2, 56.0, -49.8, 42.4)
    outer_park_turf = frame.difference(campus_paved_envelope)

    grass_polys = [Polygon(a["xy"]).buffer(0) for a in layers["areas"] if a["class"] in ("grass", "park")]
    # Olin Hall East sunken green lawn/garden strips strictly CLEAR of East ADA bridge foot (v in [-13.6, -6.2])
    # and strictly west of Zone 1A Olin Patio bar counter (u = -68.8)!
    olin_green_north = uv_rect(-73.5, -69.0, -6.2, 35.0)
    olin_green_south = uv_rect(-73.5, -69.0, -15.0, -13.6)

    # 3 crisp rectangular green dividing hedge/tree islands separating Zone 1A (Olin Patio) from Zone 1B (N-S Spine)!
    # Matches aerial_plaza_zoom.png & Google Photo 4 (u in [-63.6, -62.22], with 1.8 m cross-walk openings between islands!)
    nw_divider_islands = unary_union([
        uv_rect(-63.6, -62.22, 15.8, 21.0),
        uv_rect(-63.6, -62.22, 23.0, 28.2),
        uv_rect(-63.6, -62.22, 30.2, 35.0),
    ])

    # Flush terracotta-brick threshold bands (Vivian Hall West terrace apron + Biegler South entrance threshold)
    vivian_west_brick_apron = uv_rect(15.2, 19.8, -11.5, 11.5)
    biegler_south_porch = uv_rect(-5.8, 0.2, 10.0, 16.0)
    biegler_south_brick_threshold = uv_rect(-5.5, 0.0, 10.0, 12.2)
    brick_thresholds = unary_union([vivian_west_brick_apron, biegler_south_brick_threshold])

    # Recessed concrete bench alcoves tucked cleanly into Central Lawn N & S planting beds for CS-138 backed benches
    north_bench_pads = unary_union([uv_rect(u - 1.25, u + 1.25, 10.0, 11.15) for u in (-15.0, -9.5, 4.0, 10.0)])
    south_bench_pads = unary_union([uv_rect(u - 1.25, u + 1.25, -11.10, -9.5) for u in (-14.5, -3.5, 3.5)])

    # Dedicated rectilinear planting beds (ZERO ugly L-notches or round blobs at seams!):
    #   - Central Lawn N/S beds strictly starting at u = -27.0 (ZERO L-notch west of Biegler SW corner!)
    #   - Downey Way North hedge strictly EAST of Zone 1B Spine (u in [-54.4, -34.2]) so crosswalk flows straight in!
    #   - Olin SE brick wall & HEDCO West foundation beds flanking Zone 1B South Promenade (u in [-62.4, -55.6])!
    lawn_north_bed = uv_rect(-27.0, 16.5, 10.0, 16.0).difference(
        unary_union([biegler_south_porch, north_bench_pads, vivian_west_brick_apron])
    )
    lawn_south_bed = uv_rect(-27.0, 16.5, -16.5, -9.5).difference(
        unary_union([south_bench_pads, vivian_west_brick_apron])
    )
    downey_north_hedge_bed = uv_rect(-54.4, -34.2, 35.0, 37.6)
    olin_se_door_walk = uv_rect(-73.8, -62.4, -37.0, -33.6)
    olin_se_bed = uv_rect(-73.6, -62.82, -45.5, -15.0).difference(olin_se_door_walk)
    hedco_west_bed = uv_rect(-55.18, -49.2, -45.5, -15.0)

    turf_raw = (
        unary_union(
            grass_polys
            + [
                olin_green_north,
                olin_green_south,
                nw_divider_islands,
                lawn_north_bed,
                lawn_south_bed,
                downey_north_hedge_bed,
                olin_se_bed,
                hedco_west_bed,
                outer_park_turf,
            ]
        )
        .intersection(frame)
        .difference(fountain_outer)
        .difference(carriageway_full)
        .difference(road_curbs)
    )

    # Slim, authentic Epstein Plaza charcoal-brick linear accent bands (0.42 m wide, 100% aligned to Master Zoning Grid!)
    accent_band_polys = [
        # Zone 1B Continuous North-South Campus Pedestrian Spine border strips (u = -62.22..-61.80 & u = -55.60..-55.18)
        # Running uninterrupted from Downey Way South edge (v = 41.8) across NW Plaza & Brick Plaza to Bloom Walk (v = -46.2)!
        uv_rect(-62.22, -61.80, -15.0, 41.8),
        uv_rect(-62.82, -62.40, -46.2, -15.0),
        uv_rect(-55.60, -55.18, -46.2, 41.8),
        # Zone 1A (Olin Patio, West of Spine) horizontal charcoal strips
        uv_rect(-69.0, -63.6, 19.29, 19.71),
        uv_rect(-69.0, -63.6, 24.79, 25.21),
        uv_rect(-69.0, -63.6, 30.29, 30.71),
        uv_rect(-69.0, -63.6, 35.29, 35.71),
        # Zone 1C (Biegler/Epstein NW Cafe Terrace, East of Spine) crisp grid strips (matches aerial_plaza_zoom.png!)
        uv_rect(-55.18, -33.0, 19.79, 20.21),
        uv_rect(-55.18, -33.0, 25.59, 26.01),
        uv_rect(-55.18, -33.0, 31.39, 31.81),
        uv_rect(-47.81, -47.39, 14.5, 35.0),
        uv_rect(-40.61, -40.19, 14.5, 35.0),
        # Crisp 0.42 m concrete-to-brick transition band at v = 14.29..14.71 (continuous from Olin garden to u = -27.0!)
        uv_rect(-69.0, -27.0, 14.29, 14.71),
        # Crisp 0.42 m South brick-to-concrete threshold at v = -15.21..-14.79
        uv_rect(-69.0, -27.0, -15.21, -14.79),
        # Brick Fountain Plaza axial 0.42 m charcoal-brick strips framing Fountain edges & Central Lawn threshold
        uv_rect(-52.18, -51.76, -15.0, 14.29),
        uv_rect(-41.36, -40.94, -15.0, 14.29),
        uv_rect(-69.0, -27.00, 6.39, 6.81),
        uv_rect(-69.0, -27.00, -4.43, -4.01),
        uv_rect(-27.42, -27.00, -15.0, 14.29),
    ]
    stone_bands = (unary_union(accent_band_polys)
                   .intersection(frame).difference(fountain_outer).difference(turf_raw)
                   .difference(carriageway_full).difference(road_curbs))

    # UNIFIED PLAZA CONCRETE (`BlkPlazaGrand` — ZERO mismatched grey `BlkSidewalk` seams ANYWHERE inside the 4-building core block!):
    # Every hard concrete ground area inside `campus_paved_envelope` (NW Terrace, Zone 1B Spine, South Bloom Walk edge,
    # Central Lawn walks, Vivian breezeway, and 4-building perimeter walks) shares one seamless `BlkPlazaGrand` finish!
    brick_plaza = (unary_union([uv_rect(-69.0, -27.0, -15.0, 14.5), brick_thresholds])
                   .intersection(frame).difference(fountain_outer).difference(turf_raw)
                   .difference(carriageway_full).difference(road_curbs).difference(stone_bands))

    plaza_grand = (campus_paved_envelope
                   .intersection(frame).difference(fountain_outer).difference(turf_raw)
                   .difference(brick_plaza).difference(carriageway_full).difference(road_curbs).difference(stone_bands))

    used_ground = unary_union([fountain_outer, turf_raw, carriageway_full, road_curbs, plaza_grand, brick_plaza, stone_bands])
    sidewalk = frame.difference(used_ground)

    add_flat_surface(meshes["turf"], turf_raw, 0.0)
    add_flat_surface(meshes["plaza_grand"], plaza_grand, 0.0)
    add_flat_surface(meshes["community_brick"], brick_plaza, 0.0)
    add_flat_surface(meshes["stone"], stone_bands, 0.0)
    if sidewalk is not None and not sidewalk.is_empty and sidewalk.area >= 0.5:
        add_flat_surface(meshes["sidewalk"], sidewalk, 0.0)
    else:
        # Keep FBX material slot index 2 (BlkSidewalk) stable with a buried 1 m quad at Z = -5.0 m
        add_flat_surface(meshes["sidewalk"], uv_rect(fu - 0.50, fu + 0.50, fv - 0.50, fv + 0.50), -5.0)
    add_flat_surface(meshes["carriageway"], carriageway, -0.06)
    # Extrude crisp 22 cm campus concrete curbs sealing the 6 cm asphalt-to-sidewalk step + flush USC brick crosswalks!
    for poly in polygons_of(road_curbs):
        meshes["plaza_grand"].add_prism(poly, top=0.02, bottom=-0.06)
    for poly in polygons_of(road_crosswalk_brick):
        meshes["community_brick"].add_prism(poly, top=-0.048, bottom=-0.06)
    for poly in polygons_of(road_crosswalk_trim):
        meshes["plaza_grand"].add_prism(poly, top=-0.048, bottom=-0.06)

    # Low perimeter stone seat-wall planter outlines in the brick fountain plaza (suppressed when Phase 5 planters active)
    if not replace_planters:
        for u0, u1, v0, v1 in (
            (-61.5, -55.5, 5.5, 11.0),
            (-61.5, -55.5, -9.0, -3.5),
            (-35.0, -29.0, -10.5, -5.5),
        ):
            for poly in polygons_of(uv_rect(u0, u1, v0, v1)):
                meshes["stone"].add_prism(poly, top=0.46, bottom=0.0)

    # 3. Buildings — Commercial Vertical-Slice Mode: ONLY keep the curated landmarks in landmarks.json!
    #    Drop all unmodeled placeholder blockout prisms (keeping a buried 1 m slot-stub so BlkBuilding index 8 stays stable).
    bldg_specs = attrs["buildings"]
    defaults = attrs["building_defaults"]
    building_report = []
    built_area = 0.0
    building_footprints = []
    # 4-Building Vertical-Slice Mode: omit ALL unmodeled OSM building placeholders once the 4 core buildings are authored!
    omit_unmodeled_placeholders = len(authored.replaced_buildings) >= 4

    # Generic USC campus brick/concrete palette for fallback if fewer than 10 landmarks are registered
    bg_palette = ("#B2664C", "#DDD7C9", "#A85E47", "#D2C9BA", "#C2775B")

    for idx, b in enumerate(layers["buildings"]):
        poly = Polygon(b["xy"]).buffer(0).intersection(frame)
        if poly.is_empty or poly.area < 2.0:
            continue
        bid = b["id"]
        spec = bldg_specs.get(bid, {})
        if bid in authored.replaced_buildings:
            building_footprints.append(poly)
            building_report.append({
                "id": bid,
                "height_m": float(spec.get("height_m", defaults["fallback_height_m"])),
                "height_basis": spec.get("basis", "map"),
                "replaced_by_landmark": True,
            })
            continue
        if omit_unmodeled_placeholders:
            building_report.append({
                "id": bid,
                "height_m": float(spec.get("height_m", defaults["fallback_height_m"])),
                "height_basis": spec.get("basis", "inferred"),
                "omitted_placeholder": True,
            })
            continue
        building_footprints.append(poly)
        built_area += poly.area

        if bid == "bld.equad.vivian-hall":
            build_vivian_hall(meshes["building"], poly, spec)
            building_report.append({"id": bid, "height_m": spec["height_m"], "height_basis": spec["basis"], "massing": "custom_vivian"})
        elif bid == "bld.equad.olin-hall":
            build_olin_hall(meshes["building"], poly, spec)
            building_report.append({"id": bid, "height_m": spec["height_m"], "height_basis": spec["basis"], "massing": "custom_olin"})
        elif bid == "bld.equad.biegler-hall":
            build_biegler_hall(meshes["building"], poly, spec, attrs["extra_structures"]["biegler_vent_pylon"])
            building_report.append({"id": bid, "height_m": spec["height_m"], "height_basis": spec["basis"], "massing": "custom_biegler_and_pylon"})
        elif bid == "bld.equad.neely-petroleum":
            build_neely_hedco(meshes["building"], poly, spec)
            building_report.append({"id": bid, "height_m": spec["height_m"], "height_basis": spec["basis"], "massing": "custom_hedco_pce"})
        else:
            if "height_m" in spec:
                h = float(spec["height_m"])
                basis = spec["basis"]
            elif b.get("height") is not None:
                h = float(b["height"])
                basis = "map"
            elif b.get("building:levels") is not None:
                h = round(float(b["building:levels"]) * defaults["meters_per_level"], 1)
                basis = "inferred"
            else:
                h = float(defaults["fallback_height_m"])
                basis = "inferred"
            wall_hex = spec.get("wall_hex", bg_palette[idx % len(bg_palette)])
            style = spec.get("facade_style", "punched")
            add_building_prism(meshes["building"], poly, h, 0.0, wall_hex, style)
            building_report.append({"id": bid, "height_m": h, "height_basis": basis, "facade_style": style})

    # Keep FBX material slot index 8 (BlkBuilding) stable when all 42 unmodeled placeholders are omitted
    if not meshes["building"].triangles:
        b_stub = uv_rect(fu - 0.50, fu + 0.50, fv - 0.50, fv + 0.50)
        add_building_prism(meshes["building"], b_stub, -4.9, -5.0, "#DDD7C9", "punched")

    # 4. Plaza acorn lamp & fountain light positions + authored landmark instances
    plaza_lamps = [[round(uv_to_xy(u, v)[0], 2), round(uv_to_xy(u, v)[1], 2), 0.0]
                   for u, v in attrs["plaza"]["plaza_lamps_uv"]]

    props = {
        "prop_plaza_globe_lamp": plaza_lamps,
        "fountain_lights": fountain_lights,
        "street_lights": [],
    }
    prop_assets = {}
    for name, entry in sorted(authored.kinds.items()):
        instances = [list(item) for item in entry.get("instances", [])]
        for item in instances:
            if not (isinstance(item, list) and 3 <= len(item) <= 5 and all(isinstance(v, (int, float)) for v in item)):
                raise ValueError(f"landmarks/placements: {name} instance {item!r} is not [x, y, heading_deg, scale?, z_m?]")
        props[name] = instances
        if "asset" in entry:
            if not (REPO / entry["asset"]).is_file():
                raise ValueError(f"landmarks/placements: {name} manifest missing: {entry['asset']}")
            prop_assets[name] = entry["asset"]

    # 4b. Pedestrian plaza clearance polygons (open walkable paving carved around buildings & architectural pads)
    def local_rect_world(ax, ay, heading_deg, x0, x1, y0, y1):
        rad = math.radians(90.0 - heading_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return Polygon([(ax + lx * ca - ly * sa, ay + lx * sa + ly * ca) for lx, ly in corners])

    arch_pads = [p.buffer(0.45) for p in building_footprints]
    for name, entry in sorted(authored.kinds.items()):
        pads = entry.get("clearance_pads_local") or []
        if not pads:
            continue
        for inst in entry.get("instances", []):
            bx, by, bhdg = inst[0], inst[1], inst[2]
            for x0, x1, y0, y1 in pads:
                arch_pads.append(local_rect_world(bx, by, bhdg, float(x0), float(x1), float(y0), float(y1)))
    building_exclusion = unary_union(arch_pads) if arch_pads else Polygon()
    walkable_plaza = (unary_union([plaza_grand, brick_plaza, sidewalk])
                      .difference(building_exclusion)
                      .difference(fountain_outer)
                      .difference(turf_raw)
                      .difference(carriageway))

    # 5. Write blockout.json (schema-compatible with make_blockout.py, setup_weather.py & check_asset_clearance.py)
    surface_areas = {
        "plaza_grand": round(plaza_grand.area, 1),
        "community_brick": round(brick_plaza.area, 1),
        "sidewalk": round(sidewalk.area, 1),
        "carriageway": round(carriageway.area, 1),
        "turf": round(turf_raw.area, 1),
        "water": round(fountain_outer.area, 1),
        "building": round(built_area, 1),
    }

    output = {
        "district": DISTRICT,
        "half_extent_m": HALF_EXTENT_M,
        "axes": "x east, y north, z up, metres, relative to Data/City/origin.json",
        "levels_m": attrs["levels_m"],
        "meshes": {
            name: {
                "vertices": m.vertices,
                "triangles": m.triangles,
                **({"colors": m.colors} if m.colors else {}),
            }
            for name, m in meshes.items()
        },
        "surface_area_m2": surface_areas,
        "road_clearance": {
            "carriageway": mapping(carriageway),
            "cycle_track": mapping(Polygon()),
            "sidewalk": mapping(walkable_plaza),
            "footway": mapping(Polygon()),
        },
        "roads": [],
        "buildings": building_report,
        "props": props,
        "prop_assets": prop_assets,
    }

    out_json = build_dir / "blockout.json"
    out_json.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")

    # 6. Render top-down verification plan (zoomed cleanly onto eQuad [-140, +120])
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(14, 14), dpi=130)
    draw_layers = [
        (sidewalk, "#d8d4cc", "Campus Walk"),
        (carriageway, "#55585c", "Perimeter Street"),
        (plaza_grand, "#e6e1d6", "NW Concrete Terrace / Lawn Walks"),
        (brick_plaza, "#b9644d", "Terracotta Brick Fountain Plaza & Thresholds"),
        (stone_bands, "#3b3532", "Charcoal Brick Bands (0.42 m)"),
        (turf_raw, "#5a8f49", "Central Lawn / Turf"),
        (fountain_outer, "#3d85a6", "Stepped Cascading Fountain"),
    ]
    def _fill_poly_with_holes(ax_obj, poly: Polygon, **kwargs):
        p = orient(poly, sign=1.0)
        verts = []
        codes = []
        for ring in [p.exterior, *p.interiors]:
            coords = list(ring.coords)
            verts.extend(coords)
            codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(coords) - 2) + [MplPath.CLOSEPOLY])
        ax_obj.add_patch(PathPatch(MplPath(verts, codes), **kwargs))

    for geom, col, _ in draw_layers:
        for poly in polygons_of(geom):
            _fill_poly_with_holes(ax, poly, facecolor=col, edgecolor="none")
    for b in layers["buildings"]:
        poly = Polygon(b["xy"]).buffer(0).intersection(frame)
        if poly.is_empty:
            continue
        rep = next((r for r in building_report if r["id"] == b["id"]), {})
        h = rep.get("height_m", 0)
        is_lm = bool(rep.get("replaced_by_landmark"))
        is_omitted = bool(rep.get("omitted_placeholder"))
        for p in polygons_of(poly):
            xs, ys = p.exterior.xy
            if is_omitted:
                ax.plot(xs, ys, color="#555555", linewidth=0.5, linestyle=":", alpha=0.45)
            else:
                ax.fill(
                    xs, ys,
                    facecolor="#c48a47" if is_lm else "#7a7268",
                    edgecolor="#ffd166" if is_lm else "#2b2723",
                    linewidth=1.6 if is_lm else 0.8,
                    alpha=0.88,
                )
        if not is_omitted and poly.area > 300:
            rp = poly.representative_point()
            short = (b.get("name") or b["id"]).replace(" of Engineering", "").replace(" Building", "")
            tag = " [LM]" if is_lm else ""
            ax.text(rp.x, rp.y, f"{short}{tag}\n{h:g} m", fontsize=6.5, color="white", ha="center", va="center", clip_on=True)
    # Mark Biegler SW vent pylon, plaza lamps, and fountain lights
    px, py = attrs["extra_structures"]["biegler_vent_pylon"]["center_xy"]
    ax.plot(px, py, marker="s", color="#d4af37", markersize=7, label="Biegler SW Vent Pylon (9.28 m)")
    ax.plot([p[0] for p in plaza_lamps], [p[1] for p in plaza_lamps], "o", color="#ffaa00", markersize=5, label=f"USC Acorn Lamps ({len(plaza_lamps)})")
    ax.plot([p[0] for p in fountain_lights], [p[1] for p in fountain_lights], "^", color="#00e5ff", markersize=6, label="Fountain Lights (4)")
    ax.plot(0, 0, "+", color="red", markersize=18, markeredgewidth=2, label="Origin (0, 0)")

    ax.set_aspect("equal")
    ax.set_xlim(-145, 115)
    ax.set_ylim(-110, 150)
    ax.grid(True, color="black", alpha=0.12, linewidth=0.5)
    ax.legend(loc="upper right", fontsize=8, framealpha=0.9)
    ax.set_title("USC Viterbi eQuad 白模平面图（验证版：LARIAC6 实测楼高 + 广场三区铺装 + 喷泉与灯位）", fontsize=11)
    plan_path = build_dir / "blockout_plan.png"
    fig.savefig(plan_path, bbox_inches="tight")
    plt.close(fig)

    print(json.dumps({
        "blockout_json": str(out_json.relative_to(REPO)),
        "plan_png": str(plan_path.relative_to(REPO)),
        "buildings": len(building_report),
        "plaza_lamps": len(plaza_lamps),
        "fountain_lights": len(fountain_lights),
        "surface_area_m2": surface_areas,
        "triangles": {k: len(v.triangles) for k, v in meshes.items()},
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
