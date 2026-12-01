"""Corrections laid over the map data: proposed.json, placements.json and landmarks.json.

proposed.json is the fact check of the district; only the kinds of entry read here are wired in.
placements.json and landmarks.json are authored content in one shared format.
"""
import json

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .model import Authored


def read_authored(normalized_dir):
    # Authored content: placements.json holds street-level detail, landmarks.json the landmark
    # models. They share one format and are kept apart so that two people can work at once.
    authored_files = {name: json.loads((normalized_dir / name).read_text(encoding="utf-8"))
                      for name in ("placements.json", "landmarks.json") if (normalized_dir / name).exists()}
    authored_kinds, authored_suppress, authored_ground, replaced_buildings = {}, [], [], set()
    replace_fountain = False
    for file_name, content in authored_files.items():
        for name, entry in content.get("kinds", {}).items():
            if name in authored_kinds:
                raise ValueError(f"{file_name}: kind {name} is already defined in another authored file")
            authored_kinds[name] = entry
            replaced_buildings.update(entry.get("replaces_buildings", []))
            replace_fountain = replace_fountain or bool(entry.get("replaces_fountain_placeholder"))
        authored_suppress += content.get("suppress", [])
        authored_ground += content.get("ground", [])
    return Authored(kinds=authored_kinds, suppress=authored_suppress, ground=authored_ground,
                    replaced_buildings=replaced_buildings, replace_fountain=replace_fountain)


def paved_forecourts(proposed, authored):
    """Forecourts known to be paved, which the map does not draw as squares."""
    forecourts = [Polygon(g["polygon_xy"]).buffer(0) for g in proposed.get("ground", [])
                  if "polygon_xy" in g and "硬铺" in g.get("surface", "")]
    forecourts += [Polygon(g["polygon_xy"]).buffer(0) for g in authored.ground if g["surface"] == "paving"]
    return forecourts


def lawns_and_beds(authored):
    """Separate authored lawns (turf) and planting beds (soil) cleanly."""
    lawn_polys = [Polygon(g["polygon_xy"]).buffer(0) for g in authored.ground if g["surface"] == "lawn"]
    bed_polys = [Polygon(g["polygon_xy"]).buffer(0) for g in authored.ground if g["surface"] == "bed"]
    lawns = unary_union(lawn_polys) if lawn_polys else Polygon()
    beds = unary_union(bed_polys) if bed_polys else Polygon()
    return lawns, beds


def soil(authored):
    """Lawns and planting beds are soil even where the map draws a square or a sidewalk."""
    lawns, beds = lawns_and_beds(authored)
    return unary_union([lawns, beds]) if not (lawns.is_empty and beds.is_empty) else Polygon()


def buildings_off_surface(proposed):
    """IDs of mapped buildings that do not stand on the surface: underground outlines, and parts
    that overlap a building they belong to."""
    not_on_surface = set()
    for override in proposed.get("building_overrides", []):
        if override.get("action") == "exclude_from_surface":
            not_on_surface.add(override["id"])
        elif override.get("action") == "group_overlapping_parts":
            not_on_surface.update(override.get("part_ids", []))
    return not_on_surface


def forked_mouths(proposed):
    """Junctions where a side road splits into two one-way branches before it meets the main road."""
    return [j for j in proposed.get("junctions", []) if "branch_nodes_xy" in j]


def crossing_changes(proposed):
    """Crossings not to span a main road with, crossings that are luminous, and crossings to add."""
    changes = proposed.get("crossings", [])
    no_main_span = {name for c in changes if c.get("action") == "remove_main_span"
                    for name in [c["id"]] + c.get("other_nodes", [])}
    luminous = {c["id"] for c in changes if c.get("luminous")}
    added = [{"id": f"proposed.crossing-{index:03d}", "xy": c["xy"]}
             for index, c in enumerate(changes, 1) if c.get("action") == "add"]
    return no_main_span, luminous, added


def settle(ground, name, items, rule_made, settled):
    """Give the instances of one kind that stand on sloping ground their height.

    Tools/unreal/setup_street_props.py puts an instance at sidewalk level plus its fifth element,
    so that element is the height of the ground under the instance above the sidewalk. A rule-made
    instance on the road or on a ramp gets one. An authored instance is touched only where it
    stands on the road and was authored at the flat level the carriageway used to have; the others
    on the road are noted and left as they were written.
    """
    if not items:
        return items
    road, top, old_road = ("carriageway", "alley", "cycle_track"), ground.top, ground.low - ground.top
    kinds, heights = ground.sample([(item[0], item[1]) for item in items])
    out = []
    for item, kind, height in zip(items, kinds, heights.tolist()):
        lift = item[4] if len(item) > 4 else None
        if kind in road + ("ramp",) and (rule_made or (kind in road and lift is not None and abs(lift - old_road) < 1e-9)):
            new = round(height - top, 4) + 0.0
            settled.append({"kind": name, "xy": [item[0], item[1]], "surface": kind, "made_by": "rule" if rule_made else "authored",
                            "z_m_before": lift, "z_m": new})
            item = list(item[:3]) + [item[3] if len(item) > 3 else 1.0, new]
        elif kind in road:
            settled.append({"kind": name, "xy": [item[0], item[1]], "surface": kind, "made_by": "authored",
                            "z_m_before": lift, "z_m": lift, "left_as_authored": True})
        out.append(item)
    return out


def apply_authored(rule_props, authored, repo, ground):
    """Rule-made props with the authored content laid over them: (props, prop_assets, suppressed, settled)."""
    # Authored placements (placements.json and landmarks.json, see read_authored) take over from the rules
    # wherever someone has checked the real place: `suppress` clears rule-made props out of an area,
    # and each authored kind adds its own instances. A kind that the rules do not know brings its
    # own asset manifest.
    props, prop_assets, suppressed, settled = {}, {}, {}, []
    for name, items in rule_props.items():
        zones = [Polygon(z["polygon_xy"]) for z in authored.suppress if z["kinds"] == "all" or name in z["kinds"]]
        zone = unary_union(zones) if zones else Polygon()
        props[name] = [item for item in items if not zone.contains(Point(item[0], item[1]))]
        suppressed[name] = len(items) - len(props[name])
        props[name] = settle(ground, name, props[name], True, settled)
    for name, entry in sorted(authored.kinds.items()):
        instances = [list(item) for item in entry.get("instances", [])]
        for item in instances:
            if not (isinstance(item, list) and 3 <= len(item) <= 5 and all(isinstance(v, (int, float)) for v in item)):
                raise ValueError(f"authored placements: {name} instance {item!r} is not [x, y, heading_deg, scale?, z_m?]")
        props[name] = props.get(name, []) + settle(ground, name, instances, False, settled)
        if "asset" in entry:
            if not (repo / entry["asset"]).is_file():
                raise ValueError(f"authored placements: {name} names a manifest that does not exist: {entry['asset']}")
            prop_assets[name] = entry["asset"]
        elif name not in rule_props:
            raise ValueError(f"authored placements: {name} is not a rule-made kind, so it needs an 'asset' manifest path")
    return props, prop_assets, suppressed, settled
