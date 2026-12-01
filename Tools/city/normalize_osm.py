"""Normalize a raw OSM extract into Data/City/normalized/<district>/ (CONVENTIONS sections 3 and 4).

Usage (from the repository root, standard library only):
    python Tools/city/normalize_osm.py <district> <raw_extract_folder_name>
    e.g. python Tools/city/normalize_osm.py equad equad_2026-11-23

Inputs
    Data/City/raw/osm/<extract>/extract.osm.json and source.json (bounding box)
    Data/City/normalized/<district>/names.json     hand-assigned name -> ID slug
    Data/City/normalized/<district>/id_registry.json (created on first run)

Stable IDs. The registry maps an OSM reference such as "way/123" to the entity
ID it was given. An ID is assigned once, on the first run that sees the
element, and is read back from the registry on every later run, so IDs never
depend on element order after that. Registry entries are never removed or
reused; elements that disappeared upstream are reported.

A named road or building whose name is missing from names.json stops the run:
slugs are assigned by a person, not transliterated automatically.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

ROAD_TAGS = ("lanes", "oneway", "cycleway", "bridge", "tunnel", "layer", "surface", "maxspeed", "service", "access", "bicycle", "foot")
BUILDING_TAGS = ("addr:street", "addr:housenumber", "amenity", "shop", "tourism", "historic",
                 "height", "building:levels", "roof:shape", "ref", "start_date")
SKIPPED_HIGHWAYS = ("platform", "elevator")
AREA_KINDS = (("place", "square"), ("natural", "water"), ("leisure", "park"), ("leisure", "garden"),
              ("landuse", "grass"), ("amenity", "fountain"))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    district, extract_name = sys.argv[1], sys.argv[2]
    raw_dir = REPO / "Data" / "City" / "raw" / "osm" / extract_name
    out_dir = REPO / "Data" / "City" / "normalized" / district
    source = json.loads((raw_dir / "source.json").read_text(encoding="utf-8"))
    south, west, north, east = source["bbox_south_west_north_east"]
    names = json.loads((out_dir / "names.json").read_text(encoding="utf-8"))
    registry_path = out_dir / "id_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else {}
    used_ids = set(registry.values())

    elements = json.loads((raw_dir / "extract.osm.json").read_text(encoding="utf-8"))["elements"]
    nodes, ways, relations = {}, {}, {}
    for element in elements:
        if element["type"] == "node":
            nodes[element["id"]] = element
        elif element["type"] == "way":
            ways[element["id"]] = element
        elif element["type"] == "relation":
            relations[element["id"]] = element

    def in_box(node):
        return south <= node["lat"] <= north and west <= node["lon"] <= east

    def coords(way):
        return [[round(nodes[n]["lon"], 7), round(nodes[n]["lat"], 7)] for n in way["nodes"]]

    def sort_key(points):
        return (round(sum(p[0] for p in points) / len(points), 7), round(sum(p[1] for p in points) / len(points), 7))

    def claim(ref, make_id):
        """Return the registered ID for ref, or register the first free candidate."""
        if ref in registry:
            return registry[ref]
        number = 1
        while True:
            candidate = make_id(number)
            if candidate not in used_ids:
                registry[ref] = candidate
                used_ids.add(candidate)
                return candidate
            number += 1

    def base_properties(entity_id, element, extra):
        tags = element.get("tags", {})
        properties = {"id": entity_id}
        if "name" in tags:
            properties["name"] = tags["name"]
        properties.update(extra)
        properties["basis"] = "map"
        properties["source_refs"] = [f"osm:{element['type']}/{element['id']}@v{element.get('version')}"]
        return properties

    def feature(geometry_type, coordinates, properties):
        return {"type": "Feature", "properties": properties, "geometry": {"type": geometry_type, "coordinates": coordinates}}

    layers = defaultdict(list)
    missing_names = defaultdict(set)
    skipped = defaultdict(int)

    ways_in_box = [w for w in ways.values() if any(in_box(nodes[n]) for n in w["nodes"])]
    ways_in_box.sort(key=lambda w: (sort_key(coords(w)), w["id"]))

    for way in ways_in_box:
        tags = way.get("tags", {})
        ref = f"way/{way['id']}"
        points = coords(way)
        closed = len(points) >= 4 and points[0] == points[-1]
        name = tags.get("name")

        if "highway" in tags:
            kind = tags["highway"]
            if kind in SKIPPED_HIGHWAYS:
                skipped[f"highway={kind}"] += 1
                continue
            if name is not None and name not in names["roads"]:
                missing_names["roads"].add(name)
                continue
            if name is not None:
                slug = names["roads"][name]
                entity_id = claim(ref, lambda n: f"road.{district}.{slug}.s{n:02d}")
            else:
                slug = kind.replace("_", "-")
                entity_id = claim(ref, lambda n: f"road.{district}.{slug}-{n:03d}")
            extra = {"class": kind}
            extra.update({k: tags[k] for k in ROAD_TAGS if k in tags})
            layers["roads"].append(feature("LineString", points, base_properties(entity_id, way, extra)))
        elif "building" in tags:
            if not closed:
                skipped["building not closed"] += 1
                continue
            if name is not None and name not in names["buildings"]:
                missing_names["buildings"].add(name)
                continue
            slug = names["buildings"].get(name) if name is not None else None
            if slug is not None:
                entity_id = claim(ref, lambda n: f"bld.{district}.{slug}" if n == 1 else f"bld.{district}.{slug}-{n}")
            else:
                entity_id = claim(ref, lambda n: f"bld.{district}.unnamed-{n:03d}")
            extra = {"class": tags["building"]}
            extra.update({k: tags[k] for k in BUILDING_TAGS if k in tags})
            layers["buildings"].append(feature("Polygon", [points], base_properties(entity_id, way, extra)))
        else:
            kind = next((v for k, v in AREA_KINDS if tags.get(k) == v), None)
            if kind is None or not closed:
                skipped["way without a normalized category"] += 1
                continue
            slug = names["areas"].get(name) if name is not None else None
            if slug is not None:
                entity_id = claim(ref, lambda n: f"area.{district}.{slug}" if n == 1 else f"area.{district}.{slug}-{n}")
            else:
                entity_id = claim(ref, lambda n: f"area.{district}.{kind}-{n:03d}")
            layers["areas"].append(feature("Polygon", [points], base_properties(entity_id, way, {"class": kind})))

    # A building with a courtyard is mapped as a multipolygon relation: one outer ring plus inner rings.
    for relation in sorted(relations.values(), key=lambda r: r["id"]):
        tags = relation.get("tags", {})
        if "building" not in tags:
            continue
        rings = {"outer": [], "inner": []}
        complete = True
        for member in relation.get("members", []):
            way = ways.get(member["ref"]) if member["type"] == "way" else None
            if member.get("role") not in rings:
                continue
            points = coords(way) if way is not None else []
            if len(points) >= 4 and points[0] == points[-1]:
                rings[member["role"]].append((way, points))
            else:
                complete = False
        if not complete or len(rings["outer"]) != 1:
            skipped["building relation without one closed outer ring"] += 1
            continue
        outer_way, outer = rings["outer"][0]
        if not any(in_box(nodes[n]) for n in outer_way["nodes"]):
            continue
        ref = f"relation/{relation['id']}"
        name = tags.get("name")
        if name is not None and name not in names["buildings"]:
            missing_names["buildings"].add(name)
            continue
        slug = names["buildings"].get(name) if name is not None else None
        if slug is not None:
            entity_id = claim(ref, lambda n: f"bld.{district}.{slug}" if n == 1 else f"bld.{district}.{slug}-{n}")
        else:
            entity_id = claim(ref, lambda n: f"bld.{district}.unnamed-{n:03d}")
        extra = {"class": tags["building"]}
        extra.update({k: tags[k] for k in BUILDING_TAGS if k in tags})
        inners = [points for _, points in sorted(rings["inner"], key=lambda item: item[0]["id"])]
        layers["buildings"].append(feature("Polygon", [outer] + inners, base_properties(entity_id, relation, extra)))

    nodes_in_box = sorted((n for n in nodes.values() if n.get("tags") and in_box(n)), key=lambda n: (n["lon"], n["lat"], n["id"]))
    for node in nodes_in_box:
        tags = node["tags"]
        ref = f"node/{node['id']}"
        point = [round(node["lon"], 7), round(node["lat"], 7)]
        if tags.get("highway") == "bus_stop":
            name = tags.get("name")
            if name not in names["stops"]:
                missing_names["stops"].add(str(name))
                continue
            slug = names["stops"][name]
            entity_id = claim(ref, lambda n: f"stop.{district}.{slug}.p{n}")
            layers["stops"].append(feature("Point", point, base_properties(entity_id, node, {"class": "bus_stop"})))
        elif tags.get("railway") == "subway_entrance":
            parent = names["subway_station_building"]
            stem = "ent" + parent[len("bld"):]
            if "ref" in tags:
                letter = re.sub(r"[^a-z0-9]", "", tags["ref"].lower())
                entity_id = claim(ref, lambda n: f"{stem}.{letter}" if n == 1 else f"{stem}.{letter}-{n}")
            else:
                entity_id = claim(ref, lambda n: f"{stem}.x{n}")
            extra = {"class": "subway_entrance", "parent_id": parent}
            extra.update({k: tags[k] for k in ("ref", "wheelchair") if k in tags})
            layers["entrances"].append(feature("Point", point, base_properties(entity_id, node, extra)))
        elif tags.get("highway") == "crossing":
            # A crossing is one arm of a junction or a mid-block crossing, so it takes the junction type.
            entity_id = claim(ref, lambda n: f"xing.{district}.crosswalk-{n:03d}")
            extra = {"class": "crosswalk"}
            extra.update({k: tags[k] for k in ("crossing", "crossing:markings", "crossing:signals", "tactile_paving") if k in tags})
            layers["crossings"].append(feature("Point", point, base_properties(entity_id, node, extra)))
        elif tags.get("natural") == "tree":
            entity_id = claim(ref, lambda n: f"prop.{district}.tree-{n:03d}")
            extra = {"class": "tree"}
            extra.update({k: tags[k] for k in ("species", "genus", "leaf_type", "leaf_cycle") if k in tags})
            layers["props"].append(feature("Point", point, base_properties(entity_id, node, extra)))
        elif ref in names["props"]:
            entity_id = claim(ref, lambda n: names["props"][ref])
            kind = tags.get("amenity") or tags.get("tourism") or "prop"
            layers["props"].append(feature("Point", point, base_properties(entity_id, node, {"class": kind})))

    if missing_names:
        print("names.json is missing slugs; nothing was written:")
        for group, values in missing_names.items():
            print(f"  {group}: {sorted(values)}")
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for layer, features in sorted(layers.items()):
        features.sort(key=lambda f: f["properties"]["id"])
        lines = ",\n".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in features)
        text = '{"type":"FeatureCollection","source_extract":"' + extract_name + '","features":[\n' + lines + "\n]}\n"
        (out_dir / f"{layer}.geojson").write_text(text, encoding="utf-8", newline="\n")
        summary[layer] = len(features)
    registry_path.write_text(
        json.dumps(dict(sorted(registry.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n"
    )

    present = {r for r in registry if (r.startswith("way/") and int(r[4:]) in ways) or (r.startswith("node/") and int(r[5:]) in nodes)
               or (r.startswith("relation/") and int(r[9:]) in relations)}
    print(json.dumps({
        "features": summary,
        "registry_entries": len(registry),
        "registered_but_absent_from_extract": sorted(set(registry) - present),
        "skipped": dict(skipped),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
