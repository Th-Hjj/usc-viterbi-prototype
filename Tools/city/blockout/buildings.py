"""Buildings: which footprints stand on the surface, their facade and their massing."""
import math

from shapely.affinity import rotate, scale, translate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from .geometry import polygons_of, unit_hash
from .mesh import Mesh
from .model import Sites
from .overrides import buildings_off_surface

# Facade styles understood by M_BlkBuilding; the index travels in vertex alpha as index / 8.
FACADE_STYLES = ("punched", "curtain_wall", "residential", "mall", "hotel", "colonnade")
# Wall colours for generic buildings: typical finishes of Chinese city blocks, not taken from
# any particular building. Landmarks get their real colours when they are modelled.
WALL_PALETTE = ((0.78, 0.75, 0.70), (0.62, 0.63, 0.64), (0.70, 0.66, 0.60), (0.80, 0.80, 0.78),
                (0.55, 0.45, 0.38), (0.66, 0.60, 0.52), (0.58, 0.60, 0.57))
CURTAIN_WALL_FRAME = ((0.20, 0.23, 0.26), (0.30, 0.32, 0.34), (0.16, 0.20, 0.24))


def facade_of(building, height, override):
    """Facade style and wall colour for a building, stable for a given entity ID."""
    pick = unit_hash(*[float(ord(ch)) * (i + 1) for i, ch in enumerate(building["id"][-4:])])
    name = building.get("name", "")
    kind = building["class"]
    if "展览馆" in name:
        style = "colonnade"
    elif "酒店" in name or kind == "hotel":
        style = "hotel"
    elif kind in ("commercial", "department_store", "train_station", "transportation"):
        style = "curtain_wall" if height > 60 else "mall"
    elif kind == "office":
        style = "curtain_wall" if pick > 0.4 else "punched"
    elif kind in ("apartments", "residential"):
        style = "residential"
    else:
        style = ("punched", "residential", "hotel", "curtain_wall")[int(pick * 4) % 4] if height > 20 else ("punched", "residential")[int(pick * 2) % 2]
    style = (override or {}).get("facade_style", style)
    palette = CURTAIN_WALL_FRAME if style == "curtain_wall" else WALL_PALETTE
    color = palette[int(unit_hash(pick, height) * len(palette)) % len(palette)]
    return style, color


def tower_shapes(footprint, towers):
    """Tower outlines inside a footprint, squared up with the footprint's own main direction."""
    corners = list(footprint.minimum_rotated_rectangle.exterior.coords)
    angle = math.degrees(math.atan2(corners[1][1] - corners[0][1], corners[1][0] - corners[0][0])) % 90.0
    angle = angle - 90.0 if angle > 45.0 else angle
    minx, miny, maxx, maxy = footprint.bounds
    shapes = []
    for tower in towers:
        cx = minx + tower["anchor"][0] * (maxx - minx)
        cy = miny + tower["anchor"][1] * (maxy - miny)
        if "radius_m" in tower:
            shape = Point(cx, cy).buffer(tower["radius_m"], quad_segs=5)
        else:
            width, depth = tower["size_m"]
            shape = box(-width / 2, -depth / 2, width / 2, depth / 2)
            radius = tower.get("corner_radius_m", 0.0)
            if radius > 0:
                shape = shape.buffer(-radius).buffer(radius, quad_segs=3)
            shape = translate(rotate(shape, angle, origin=(0, 0)), cx, cy)
        shapes.append(shape.intersection(footprint))
    return shapes


def wall_color(value):
    """A wall colour written as #RRGGBB, in the same space as WALL_PALETTE."""
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def read_footprints(inputs):
    not_on_surface = buildings_off_surface(inputs.proposed)
    footprints = [(b, Polygon(b["xy"]).buffer(0)) for b in inputs.layers["buildings"] if b["id"] not in not_on_surface]
    return Sites(footprints=footprints, built_up=unary_union([f for _, f in footprints]))


def build_buildings(inputs, sites, top):
    """The building mesh standing on `top`, the report, and the built-up area inside the square."""
    attributes, frame = inputs.attributes, inputs.frame
    building_mesh = Mesh()
    building_report = []
    for building, footprint in sites.footprints:
        footprint = footprint.intersection(frame)
        if footprint.is_empty:
            continue
        if building["id"] in inputs.authored.replaced_buildings:
            building_report.append({"id": building["id"], "replaced_by_landmark": True})
            continue
        specific = attributes["buildings"].get(building["id"])
        height = specific["height_m"] if specific else attributes["building_defaults"]["by_class"].get(
            building["class"], attributes["building_defaults"]["by_class"]["yes"])
        style, wall = facade_of(building, height, specific)
        massing = attributes.get("massing", {}).get(building["id"])
        automatic = attributes["building_defaults"].get("massing")
        towers = []
        if massing:
            towers = [(shape, tower) for shape, tower in zip(tower_shapes(footprint, massing["towers"]), massing["towers"])]
        elif automatic and height >= automatic["min_height_m"] and footprint.area >= automatic["min_footprint_m2"]:
            plate = footprint.minimum_rotated_rectangle
            factor = math.sqrt(min(automatic["tower_share"] * footprint.area, automatic["tower_max_m2"]) / plate.area)
            towers = [(scale(plate, factor, factor, origin=footprint.centroid).intersection(footprint), {})]
            massing = {"podium_height_m": automatic["podium_height_m"]}
        if towers:
            # The podium is the whole footprint with shopfronts; each tower rises from its roof.
            podium = massing["podium_height_m"]
            podium_wall = wall_color(massing["podium_color"]) if "podium_color" in massing else WALL_PALETTE[0]
            tower_style = massing.get("tower_style", style if style != "mall" else "curtain_wall")
            for polygon in polygons_of(footprint):
                building_mesh.add_prism(polygon, top + podium, top, color=(*podium_wall, FACADE_STYLES.index("mall") / 8.0))
            for shape, tower in towers:
                tower_wall = wall_color(tower["color"]) if "color" in tower else (
                    CURTAIN_WALL_FRAME[0] if tower_style == "curtain_wall" else wall)
                for polygon in polygons_of(shape):
                    building_mesh.add_prism(polygon, top + tower.get("height_m", height), top + tower.get("base_m", podium),
                                            color=(*tower_wall, FACADE_STYLES.index(tower_style) / 8.0))
            building_report.append({"id": building["id"], "height_m": height, "height_basis": "inferred", "facade_style": tower_style,
                                    "podium_height_m": podium, "towers": len(towers)})
            continue
        for polygon in polygons_of(footprint):
            building_mesh.add_prism(polygon, top + height, top, color=(*wall, FACADE_STYLES.index(style) / 8.0))
        building_report.append({"id": building["id"], "height_m": height, "height_basis": "inferred", "facade_style": style})
    area = round(sum(f.intersection(frame).area for _, f in sites.footprints), 1)
    return building_mesh, building_report, area
