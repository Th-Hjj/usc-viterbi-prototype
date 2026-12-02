"""Check the delivered FBX against the generated district ground, and prepare world collision controls.

uv run --with "shapely>=2.1" python Tools/city/check_asset_clearance.py <asset.json> <district/local.json> --ground-slice
"""
import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from shapely import make_valid, union_all
from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point, Polygon, box, shape

from landmark_fbx import clip_z, mesh_faces

REPO = Path(__file__).resolve().parents[2]
EPS = .0001  # FBX positions are single precision. Snap submillimetre plan noise.
ADJACENT_OVERLAP_MIN_M2 = 0.02  # Allow touching party walls; flag genuine volumetric overlap.


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def projection(points):
    xy = points[:, :2]
    if len(xy) < 3:
        return LineString(xy) if len(xy) == 2 else Point(xy[0])
    polygon = Polygon(xy)
    if polygon.area < 1e-10:
        return LineString(xy)
    return polygon if polygon.is_valid else make_valid(polygon)


def geometry_in_band(meshes, bottom, top):
    projections = []
    for vertices, indices, starts, ends, slots, names in meshes:
        z = vertices[indices, 2]
        near = (np.minimum.reduceat(z, starts) <= top) & (np.maximum.reduceat(z, starts) >= bottom)
        for i in np.flatnonzero(near):
            if any(marker in names[slots[i]] for marker in ("Foliage", "Glow", "Leaf", "Soil")):
                continue
            face = vertices[indices[starts[i]:ends[i]]]
            if min(face[:, 2]) < bottom:
                face = clip_z(face, bottom, True)
            if len(face) and max(face[:, 2]) > top:
                face = clip_z(face, top, False)
            if len(face):
                projections.append(projection(face))
    return union_all(projections, grid_size=EPS)


def wall_controls(meshes, asset):
    # Slice real wall faces at rider height. Keep long edges on distinct sides and use
    # a short two-sided world trace; this also works for stone basins and stair plinths.
    candidates = []
    glass = set(asset["ue"].get("split_translucency", []))
    for height in (.84, .38, .18):
        for vertices, indices, starts, ends, slots, names in meshes:
            z = vertices[indices, 2]
            crosses = (np.minimum.reduceat(z, starts) < height) & (np.maximum.reduceat(z, starts) > height)
            for i in np.flatnonzero(crosses):
                slot = names[slots[i]]
                if slot in glass or any(m in slot for m in ("Foliage", "Glow", "Leaf", "Soil")):
                    continue
                face = vertices[indices[starts[i]:ends[i]]]
                a = face
                b = np.roll(face, -1, axis=0)
                mask = (a[:, 2] < height) != (b[:, 2] < height)
                a, b = a[mask], b[mask]
                if len(a) != 2:
                    continue
                edge = a + (b-a) * ((height-a[:, 2]) / (b[:, 2]-a[:, 2]))[:, None]
                dx, dy = edge[1, :2] - edge[0, :2]
                length = math.hypot(dx, dy)
                if length > .08:
                    candidates.append((length, edge.mean(axis=0), np.array([-dy/length, dx/length, 0]), slot))
        if candidates:
            break
    controls = []
    used = []
    # Prefer a physical wall to a glazing sheet. An opaque backing behind a second
    # clear pane can never be the first world hit from outside; glazing gets its own
    # named positive controls at registered doors and closed windows.
    opaque_walls = [r for r in candidates if "glass" not in r[3].lower()]
    for length, mid, normal, slot in sorted(opaque_walls or candidates, key=lambda r: -r[0]):
        if any(np.linalg.norm(mid-p) < 1.5 for p in used):
            continue
        used.append(mid)
        controls.append({"test": "solid", "slot": slot, "from": (mid-normal*.18).tolist(),
                         "to": (mid+normal*.18).tolist()})
        if len(controls) == 4:
            break
    if not controls:
        raise ValueError("No measurable solid wall, pier or rim. Register asset-local ue.collision_probes.")
    return controls


def opening_controls(asset):
    p = asset["source"]["parameters"]
    rows = []
    for portal in p.get("portal_clearances", []):
        if portal["id"] == "projecting_mall_A_clearance":
            # The large cut receives both a stair and a closed lift. Use the actual stair
            # door axis, not the centre of the entire Metro A recess. Surveyed ENU metres.
            axis = np.array([171.328, 179.209]) - p["anchor"]
            heading = math.radians(273.4)
            inward = -np.array([math.sin(heading), math.cos(heading)])
            lateral = np.array([-inward[1], inward[0]])
            # A real centre rail and two side rails divide the ~3 m stairs into two
            # walking lanes. Test the centre of each lane at both body heights.
            for offset in (-.65, .65):
                center = axis + lateral*offset
                for z in (.80, 1.70):
                    rows.append({"test": "clear", "name": "metro_A_threshold", "from": [*(center-inward*.9), z],
                                 "to": [*(center+inward*1.5), z]})
            continue
        if portal["id"] == "north_recess_40m8":  # An upper-storey facade recess, no door.
            continue
        a, b, c, d = np.array(portal["outline"][:4])
        for along in (.35, .65):
            outer, inner = a + (b-a)*along, d + (c-d)*along
            midpoint = (outer+inner)*.5
            axis = (inner-outer) / np.linalg.norm(inner-outer)
            for height in (1.55, 2.05):
                z = portal["z_m"][0] + height
                if portal["id"] in ("office_main_east", "office_main_west"):
                    # Photo 030 registers two glazed revolving-door banks. The public
                    # approach ends in front of their leaves; the glass itself blocks.
                    rows.append({"test":"clear", "name":portal["id"]+"_approach",
                                 "from":[*(midpoint-axis*4.5),z], "to":[*(midpoint-axis*2.25),z]})
                    rows.append({"test":"solid", "name":portal["id"]+"_glazing", "slot":"CenterFritGlass",
                                 "from":[*(midpoint-axis*2.25),z], "to":[*(midpoint-axis*1.55),z]})
                    continue
                # Registered thresholds span the wall. A designed back wall 2.3 m
                # beyond a bridge door is outside the clear walking interface.
                rows.append({"test": "clear", "name": portal["id"], "from": [*(midpoint-axis*.9), z],
                             "to": [*(midpoint+axis*1.5), z]})
    if p.get("mode") == "municipal" or "exit" in p:
        # Exit A's modeled integrated vestibule has a back wall at 3.85 m.
        depth = -1.5 if p.get("exit") == "A" else -4.75
        rows.append({"test": "clear", "name": "entry", "from": [.36, .30, 1.22], "to": [depth, .30, .76]})
    if p.get("bridge") in ("baida", "hangzhou_tower"):
        survey = read(REPO / p["measurements"])["footbridges"][p["bridge"]]
        baida = p["bridge"] == "baida"
        track = np.array(survey["walk_line_xy" if baida else "walk_way_338147199_xy"]) - p["anchor_xy"]
        for i in ([0, 1, 3] if baida else [1, -2]):
            x, y = track[i]
            rows.append({"test": "solid", "name": "pier", "from": [x-.75,y,.84], "to": [x+.75,y,.84]})
        x, y = (track[2]+track[3])*.5 if baida else (track[0]+track[-1])*.5
        rows.append({"test": "solid", "name": "deck", "from": [x,y,p["deck_m"]+.65], "to": [x,y,p["deck_m"]-.55]})
    return rows


def placed(local, row):
    zoom = row[3] if len(row) > 3 else 1.
    return translate(rotate(scale(local, zoom, zoom, origin=(0, 0)), 90-row[2], origin=(0, 0)), row[0], row[1])


def pedestrian_underpasses(meshes, paths, row, sidewalk_z, origin_z, zoom, deck, sidewalk, probes, checks, failures, index):
    if paths is None and deck.intersection(sidewalk).area > .05:
        raise ValueError("Register the bridge's open pedestrian underpasses or explicitly declare an empty list for landings")
    if not paths:
        return
    headroom = 2.6
    low = placed(geometry_in_band(meshes, (sidewalk_z-.15-origin_z)/zoom, (sidewalk_z+headroom-origin_z)/zoom), row)
    for path in paths:
        axis = LineString([path["from"], path["to"]])
        strip = placed(axis.buffer(path["width_m"]/2., cap_style="flat"), row)
        label = path["name"]
        intrusion = strip.intersection(low)
        supported = sidewalk.buffer(EPS).covers(strip) and strip.intersection(deck).area > .05
        checks[label] = {"headroom_m": headroom, "width_m": path["width_m"]*zoom,
                         "on_sidewalk_under_span": supported, "overlap_m2": round(intrusion.area, 4)}
        if not supported or not intrusion.is_empty:
            failures.append({"instance": index, "layer": label, **checks[label]})
        # Check both margins and the centre in the final world, including other actors.
        along = np.subtract(path["to"],path["from"]) / axis.length
        normal = np.array([-along[1],along[0]])
        for offset in (-.4,0.,.4):
            for height in (.4,1.4,2.5):
                first = np.asarray(path["from"]) + normal*offset
                last = np.asarray(path["to"]) + normal*offset
                probes.append({"test":"clear", "name":label, "radius_m":.10,
                               "from":[*first,(sidewalk_z+height-origin_z)/zoom],
                               "to":[*last,(sidewalk_z+height-origin_z)/zoom]})


def adjacent_buildings_zone(local_data, asset):
    """Union footprints of all buildings in local.json except those owned by `asset.entity_ids`."""
    buildings = (local_data or {}).get("layers", {}).get("buildings", [])
    if not buildings:
        return Polygon()
    own_ids = set(asset.get("entity_ids") or [])
    polys = []
    for b in buildings:
        if b.get("id") in own_ids:
            continue
        coords = b.get("xy") or []
        if len(coords) < 3:
            continue
        poly = Polygon(coords, b.get("holes") or [])
        if not poly.is_valid:
            poly = make_valid(poly)
        if not poly.is_empty:
            polys.append(poly)
    return union_all(polys, grid_size=EPS) if polys else Polygon()


def evaluate(asset, block, zones, headroom, margin, base_z, include_walk):
    p = asset.get("source", {}).get("parameters", {})
    bridge = bool(p.get("bridge"))
    access = bridge or "exit" in p or p.get("mode") in {"municipal", "garage"}
    if (not math.isfinite(headroom) or headroom <= 0 or not math.isfinite(margin) or margin < 0
            or not math.isfinite(base_z) or base_z < 0):
        raise ValueError("Clearance limits must be finite and positive (zero horizontal margin is permitted)")
    carriageway = zones.get("carriageway", Polygon())
    cycle_track = zones.get("cycle_track", Polygon())
    drive_parts = [g for g in (carriageway, cycle_track) if not g.is_empty]
    drive = union_all(drive_parts) if drive_parts else Polygon()
    protected = dict(zones) if not access else {k: zones[k] for k in ("carriageway", "cycle_track") if k in zones}
    if not include_walk:
        protected.pop("footway", None)
    aid = asset.get("asset_id")
    registry = REPO / "Data/City/normalized" / block["district"] / "landmark_collision.json"
    survey = read(registry).get(aid, {}) if registry.exists() else {}
    if "polygons" in asset:
        geom = union_all([Polygon(r) for r in asset["polygons"]])
        placements = [[*asset.get("anchor", [0, 0]), 90]]
        meshes, controls = None, []
    else:
        if aid not in block["props"] or not block["props"][aid]:
            raise ValueError(f"No generated placement for {aid}")
        meshes = list(mesh_faces(REPO / asset["export"]["file"], asset))
        placements = block["props"][aid]
        custom = asset["ue"].get("collision_probes", [])
        controls = (custom if any(c["test"] == "solid" for c in custom) else wall_controls(meshes, asset) + custom)
        controls = controls + opening_controls(asset) + survey.get("probes", [])
    rows, failures = [], []
    frame = box(-block["half_extent_m"], -block["half_extent_m"], block["half_extent_m"], block["half_extent_m"])
    sidewalk_z = block["levels_m"]["plaza_and_sidewalk"]
    if bridge:
        # Conservative upper bound over all generated triangle vertices, including road crown.
        road_verts = [v[2] for k in ("carriageway", "cycle") if k in block.get("meshes", {})
                      for v in block["meshes"][k].get("vertices", [])]
        road_top = max(road_verts) if road_verts else sidewalk_z
    for index, row in enumerate(placements):
        zoom = row[3] if len(row) > 3 else 1.
        if not math.isfinite(zoom) or zoom <= 0:
            raise ValueError(f"Invalid instance scale {row}")
        origin_z = sidewalk_z + (row[4] if len(row) > 4 else 0.)
        if meshes is not None:
            # Road paint and the designed drive surface are intentional at garage entrances.
            bottom = .20 if p.get("mode") == "garage" else -.40
            geom = geometry_in_band(meshes, (sidewalk_z + bottom-origin_z)/zoom,
                                    (sidewalk_z+base_z-origin_z)/zoom)
        footprint = placed(geom, row)
        if footprint.is_empty or not frame.buffer(EPS).covers(footprint):
            failures.append({"instance": index, "layer": "empty_or_outside_generated_ground"})
        probes = list(controls)
        checks = {}
        if bridge:
            low_span = placed(geometry_in_band(meshes, (road_top-.5-origin_z)/zoom,
                                               (road_top+headroom-origin_z)/zoom), row)
            # Collect road points below the actual bridge mesh, not under its bounding box.
            deck = p["deck_m"]
            deck_plan = geometry_in_band(meshes, deck-.20, deck+.20)
            deck_world = placed(deck_plan, row)
            crossing = deck_world.intersection(drive)
            pedestrian_underpasses(meshes, survey.get("pedestrian_underpasses"), row, sidewalk_z,
                                   origin_z, zoom, deck_world, zones.get("sidewalk", zones.get("plaza_walk", Polygon())),
                                   probes, checks, failures, index)
            if crossing.area < .05:
                failures.append({"instance": index, "layer": "bridge_has_no_generated_road_crossing"})
            else:
                local = rotate(translate(crossing, -row[0], -row[1]), row[2]-90, origin=(0, 0))
                local = scale(local, 1/zoom, 1/zoom, origin=(0, 0))
                points = [local.representative_point()]
                x0, y0, x1, y1 = local.bounds
                for x in np.arange(x0+1., x1, 2./zoom):
                    for y in np.arange(y0+1., y1, 2./zoom):
                        if local.contains(Point(x, y)):
                            points.append(Point(x, y))
                for pt in points:
                    probes.append({"test": "clear", "name": "under_deck", "from": [pt.x, pt.y, (road_top+.12-origin_z)/zoom],
                                   "to": [pt.x, pt.y, (road_top+headroom-origin_z)/zoom]})
            protected["under_deck"] = drive
        for label, zone in protected.items():
            occupied = low_span if label == "under_deck" else footprint
            if zone.is_empty:
                continue
            # A vertical face has zero area in plan. Its positive length inside the public
            # surface must also fail. Erode only the numerical tolerance to allow touching.
            intrusion = occupied.intersection(zone.buffer(-EPS))
            distance = occupied.distance(zone)
            checks[label] = {"gap_m": round(distance, 4), "overlap_m2": round(intrusion.area, 4)}
            if label == "adjacent_buildings":
                # Touching party walls / shared footprints are valid; flag genuine overlap > 0.02 m^2.
                failed = intrusion.area > ADJACENT_OVERLAP_MIN_M2
            else:
                failed = not intrusion.is_empty or distance + EPS < margin
            if failed:
                witness = intrusion.representative_point() if not intrusion.is_empty else occupied.representative_point()
                failures.append({"instance": index, "layer": label, **checks[label], "witness_xy": list(witness.coords[0])})
        rows.append({"instance": index, "placement": row, "checks": checks, "probes": probes})
    return {"asset_id": aid, "district": block["district"], "status": "fail" if failures else "pass",
            "probes_sha256": digest(registry) if registry.exists() else None,
            "bridge_headroom_m": headroom if bridge else None, "instances": rows, "violations": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("local_json", type=Path)
    parser.add_argument("--blockout", type=Path)
    parser.add_argument("--ground-slice", action="store_true", help="Check delivered low geometry (default)")
    parser.add_argument("--max-base-z", type=float, default=1.)
    parser.add_argument("--min-sidewalk-clearance-m", type=float, default=0.)
    parser.add_argument("--bridge-headroom-m", type=float, default=4.5, help="Project design minimum in metres")
    parser.add_argument("--include-footways", action="store_true", help="Include generated at-grade paths (default)")
    args = parser.parse_args()
    try:
        block_path = args.blockout or args.local_json.with_name("blockout.json")
        block_hash = digest(block_path)
        block = read(block_path)
        if not args.local_json.is_file() or args.local_json.parent.name != block["district"]:
            raise ValueError("local.json and generated blockout must describe the same district")
        if "road_clearance" not in block:
            raise ValueError("Regenerate district blockout.json with build_equad_blockout.py / build_blockout.py to export road_clearance polygons")
        local_data = read(args.local_json)
        manifest_hash = digest(args.asset)
        asset = read(args.asset)
        fbx = REPO / asset["export"]["file"] if "export" in asset else None
        fbx_hash = digest(fbx) if fbx else None
        zones = {k: shape(v) for k, v in block["road_clearance"].items()}
        if local_data.get("layers", {}).get("buildings"):
            adj_zone = adjacent_buildings_zone(local_data, asset)
            if not adj_zone.is_empty:
                zones["adjacent_buildings"] = adj_zone
        result = evaluate(asset, block, zones,
                          args.bridge_headroom_m, args.min_sidewalk_clearance_m, args.max_base_z, True)
        if fbx:
            if (fbx_hash, manifest_hash, block_hash) != (digest(fbx), digest(args.asset), digest(block_path)):
                raise ValueError("An input changed during clearance. Rerun against one complete export")
            result.update(fbx_sha256=fbx_hash, manifest_sha256=manifest_hash, blockout_sha256=block_hash)
            folder = block_path.parent / "landmark_clearance"
            folder.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=folder, encoding="utf-8", delete=False) as tmp:
                json.dump(result, tmp, ensure_ascii=False, allow_nan=False)
            os.replace(tmp.name, folder / (asset["asset_id"] + ".json"))
        printable = {**result, "instances": [{k: (len(v) if k == "probes" else v) for k, v in row.items()}
                                              for row in result["instances"]]}
        print(json.dumps(printable, ensure_ascii=False, allow_nan=False))
        return int(result["status"] != "pass")
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
