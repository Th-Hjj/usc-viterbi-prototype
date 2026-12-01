"""Automated Tree Canopy-to-Building Penetration & Clearance Auditor (VEG-01).

Dual-mode execution:
1. Offline EQuad-wide batch planner & auditor (no Unreal Editor required):
       uv run --with shapely python Tools/unreal/check_tree_building_clearance.py --offline
   - Scans ALL real tree placements in Data/City/build/<district>/blockout.json
   - Measures exact 2D distance from every tree trunk to the nearest building wall (combining OSM
     footprints with landmark asset.json ground/podium parts outlines)
   - Assigns distance-tiered crown variants (`narrow` <= 2.25 m, `standard` <= 3.55 m, `broad` <= 4.80 m)
   - Writes Data/City/build/<district>/tree_crown_tiers.json and flags any tree with clearance < 0.25 m

2. Live Unreal Editor 3D penetration auditor (run via MCP execute_python / runpy):
       import runpy
       res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\check_tree_building_clearance.py", run_name="__main__")["RESULT"]
   - Inspects every spawned PVE tree actor (`USC.Vegetation.PVE` whose mesh name contains `Tree`)
   - Measures true scaled 3D canopy reach (including Nanite Foliage assembly leaf twigs) from actor bounds
   - Casts 24-azimuth x 5-height-band (3.5, 5.0, 6.5, 8.0, 9.5 m) real world collision line traces against
     all live building / landmark / structure meshes to catch even cantilevered 2F facades & awnings
   - Writes Game/Saved/Setup/tree_building_clearance.json and reports exact `min_clearance_m` & `status`
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

REPO = Path(__file__).resolve().parents[2]
DISTRICT = os.environ.get("USC_DISTRICT", "equad")
REPORT_PATH = REPO / "Game/Saved/Setup/tree_building_clearance.json"

# Canonical Hangzhou urban street-tree crown clearance tiers (VEG-01 -> VEG-04 -> EXP-02)
CROWN_TIERS = {
    "narrow": {
        "max_wall_dist_m": 4.0,
        "max_canopy_radius_m": 2.25,
        "target_height_m": 9.6,
        "asset_path": "/Game/USC/Assets/vegetation/pve_hangzhou_plane_narrow/SKM_PVE_HangzhouPlaneTree_Narrow",
    },
    "standard": {
        "max_wall_dist_m": 6.0,
        "max_canopy_radius_m": 3.55,
        "target_height_m": 10.6,
        "asset_path": "/Game/USC/Assets/vegetation/pve_hangzhou_plane/SKM_PVE_HangzhouPlaneTree",
    },
    "broad": {
        "max_wall_dist_m": 999.0,
        "max_canopy_radius_m": 4.80,
        "target_height_m": 11.4,
        "asset_path": "/Game/USC/Assets/vegetation/pve_hangzhou_plane/SKM_PVE_HangzhouPlaneTree",
    },
}

MIN_REQUIRED_CLEARANCE_M = 0.25

# Prop kind filters: real canopy trees only (excludes tree_pits, street_lights, low shrubs/hedges/turf)
TREE_PROP_PREFIXES = (
    "trees_",
    "veg_avenue_broadleaf",
    "veg_avenue_plane",
    "veg_avenue_young",
    "veg_plaza_broadleaf",
    "veg_ginkgo",
    "veg_zelkova",
    "veg_mall_multistem",
    "bridge_kept_plane",
)
EXCLUDED_BUILDINGS = {
    "bld.equad.equad-square-station",
    "bld.equad.unnamed-008",
    "bld.equad.unnamed-009",
}


def _is_tree_kind(kind: str) -> bool:
    return any(kind.startswith(p) for p in TREE_PROP_PREFIXES)


def _select_tier(wall_dist_m: float) -> str:
    if wall_dist_m < CROWN_TIERS["narrow"]["max_wall_dist_m"]:
        return "narrow"
    if wall_dist_m < CROWN_TIERS["standard"]["max_wall_dist_m"]:
        return "standard"
    return "broad"


# ---------------------------------------------------------------------------
# OFFLINE DISTRICT-WIDE TREE-TO-BUILDING AUDIT & TIER PLANNER
# ---------------------------------------------------------------------------
def run_offline_audit(district: str = DISTRICT) -> dict:
    from shapely.geometry import Point, Polygon
    from shapely.ops import nearest_points

    build_dir = REPO / "Data/City/build" / district
    blk = json.loads((build_dir / "blockout.json").read_text(encoding="utf-8"))
    loc = json.loads((build_dir / "local.json").read_text(encoding="utf-8"))
    lms = json.loads((REPO / "Data/City/normalized" / district / "landmarks.json").read_text(encoding="utf-8"))

    # Build authoritative building footprint list: landmark actual parts where available, else OSM footprint
    replaced_by_lm = {}
    for lm_id, entry in lms.get("kinds", {}).items():
        for bid in entry.get("replaces_buildings", []):
            replaced_by_lm[bid] = lm_id

    wall_polys = []
    # 1. Non-replaced OSM buildings
    for b in loc["layers"]["buildings"]:
        bid = b["id"]
        if bid in EXCLUDED_BUILDINGS or bid in replaced_by_lm:
            continue
        p = Polygon(b["xy"]).buffer(0)
        if not p.is_empty:
            wall_polys.append((bid, p))

    # 2. Landmark footprints (prefer authored asset.json parts outlines over raw OSM box)
    for lm_id, entry in lms.get("kinds", {}).items():
        if lm_id == "lm_equad_fountain":
            continue
        added_part = False
        manifest_rel = entry.get("asset")
        if manifest_rel and (REPO / manifest_rel).is_file():
            m = json.loads((REPO / manifest_rel).read_text(encoding="utf-8"))
            params = m.get("source", {}).get("parameters", {})
            if "anchor" in params and "parts" in params:
                ax, ay = params["anchor"]
                for part in params["parts"]:
                    if "outline" in part:
                        pts = [(x + ax, y + ay) for x, y in part["outline"]]
                        p = Polygon(pts).buffer(0)
                        if not p.is_empty:
                            wall_polys.append((f"{lm_id}:{part.get('id', 'part')}", p))
                            added_part = True
        if not added_part:
            for bid in entry.get("replaces_buildings", []):
                b = next((x for x in loc["layers"]["buildings"] if x["id"] == bid), None)
                if b:
                    wall_polys.append((lm_id, Polygon(b["xy"]).buffer(0)))

    tier_counts = {"narrow": 0, "standard": 0, "broad": 0}
    violations = []
    entries = []

    for kind, items in sorted(blk.get("props", {}).items()):
        if not _is_tree_kind(kind):
            continue
        for idx, item in enumerate(items):
            x, y = float(item[0]), float(item[1])
            pt = Point(x, y)
            best_d, best_name, best_dir_deg = 1e9, None, 0.0
            for bname, poly in wall_polys:
                d = pt.distance(poly)
                if d < best_d:
                    best_d = d
                    best_name = bname
                    _, np_wall = nearest_points(pt, poly)
                    dx, dy = np_wall.x - x, np_wall.y - y
                    best_dir_deg = (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0

            tier = _select_tier(best_d)
            tier_counts[tier] += 1
            max_r = CROWN_TIERS[tier]["max_canopy_radius_m"]
            clearance = best_d - max_r

            rec = {
                "kind": kind,
                "index": idx,
                "xy": [round(x, 2), round(y, 2)],
                "wall_dist_m": round(best_d, 2),
                "wall_dir_deg": round(best_dir_deg, 1),
                "nearest_building": best_name,
                "assigned_tier": tier,
                "max_canopy_radius_m": max_r,
                "projected_clearance_m": round(clearance, 2),
            }
            entries.append(rec)
            if clearance < MIN_REQUIRED_CLEARANCE_M:
                violations.append(rec)

    tiers_out = build_dir / "tree_crown_tiers.json"
    tiers_out.write_text(
        json.dumps(
            {
                "district": district,
                "crown_tiers": CROWN_TIERS,
                "min_required_clearance_m": MIN_REQUIRED_CLEARANCE_M,
                "total_trees": len(entries),
                "tier_counts": tier_counts,
                "violations_count": len(violations),
                "trees": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    entries_sorted = sorted(entries, key=lambda r: r["wall_dist_m"])
    return {
        "mode": "offline",
        "district": district,
        "status": "pass" if not violations else "fail",
        "total_trees_audited": len(entries),
        "tier_counts": tier_counts,
        "violations_count": len(violations),
        "violations": violations,
        "closest_10_trees": entries_sorted[:10],
        "tiers_manifest": str(tiers_out),
    }


# ---------------------------------------------------------------------------
# LIVE UNREAL 3D CANOPY-TO-BUILDING PENETRATION AUDITOR
# ---------------------------------------------------------------------------
def _directional_aabb_reach_cm(tx: float, ty: float, min_x: float, max_x: float, min_y: float, max_y: float, ux: float, uy: float) -> float:
    """Distance from trunk (tx, ty) along unit vector (ux, uy) to the tree's 2D canopy AABB boundary."""
    t_vals = []
    if abs(ux) > 1e-6:
        t_vals.append(((max_x if ux > 0 else min_x) - tx) / ux)
    if abs(uy) > 1e-6:
        t_vals.append(((max_y if uy > 0 else min_y) - ty) / uy)
    pos = [t for t in t_vals if t > 0.0]
    return min(pos) if pos else 0.0


def _is_building_hit_actor(actor) -> bool:
    if actor is None:
        return False
    lbl = actor.get_actor_label()
    tags = [str(t) for t in actor.tags]
    if "USC.Vegetation.PVE" in tags or lbl.startswith(("pve_", "props_prop_tree", "props_veg_", "props_prop_street_lamp", "props_prop_bin", "props_prop_bollard", "props_prop_bench", "props_prop_flower_box")):
        return False
    if lbl.startswith(("props_lm_", "props_str_", "blk_")) or "USC.Blockout" in tags:
        return True
    # Also catch any Manual building/structure mesh actor
    if "USC.Manual" in tags and not isinstance(actor, unreal.Light):
        return True
    return False


def run_unreal_audit(district: str = DISTRICT) -> dict:
    if unreal is None:
        raise RuntimeError("run_unreal_audit must run inside Unreal Editor")

    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    all_actors = list(ea.get_all_level_actors())

    # Collect all live PVE canopy tree actors (exclude low shrubs/flowers/planting beds)
    pve_trees = []
    for a in all_actors:
        tags = [str(t) for t in a.tags]
        lbl = a.get_actor_label()
        lbl_l = lbl.lower()
        if any(skip in lbl_l for skip in ("shrub", "flower", "planting_bed")):
            continue
        if ("USC.Vegetation.PVE" in tags and "plane" in lbl_l) or (a.get_class().get_name() == "USCDynamicWindTreeActor"):
            pve_trees.append(a)

    # Probe parameters: 24 azimuths (every 15 deg) x 6 height bands covering 1F signage through 4F windows
    height_bands_m = (3.5, 5.0, 6.5, 8.0, 9.5, 11.0)
    probe_max_cm = 1400.0
    tree_reports = []
    penetrating_trees = []

    for tree in pve_trees:
        lbl = tree.get_actor_label()
        loc = tree.get_actor_location()
        rot = tree.get_actor_rotation()
        scl = tree.get_actor_scale3d()
        org, ext = tree.get_actor_bounds(False)
        min_x, max_x = org.x - ext.x, org.x + ext.x
        min_y, max_y = org.y - ext.y, org.y + ext.y
        min_z, max_z = org.z - ext.z, org.z + ext.z

        # Prefer exact oriented local-space SKM bounds (avoids sqrt(2) world AABB inflation from arbitrary actor yaw!)
        # Note: verified empirically that SKM.get_bounds() already includes Nanite Foliage assembly leaf twigs.
        skm = None
        if hasattr(unreal, "InstancedSkinnedMeshComponent"):
            ismc = tree.get_component_by_class(unreal.InstancedSkinnedMeshComponent)
            if ismc is not None:
                skm = ismc.get_editor_property("skinned_asset")
        if skm is None:
            skc = tree.get_component_by_class(unreal.SkeletalMeshComponent)
            if skc is not None:
                skm = skc.get_skinned_asset()

        use_oriented = isinstance(skm, unreal.SkeletalMesh)
        if use_oriented:
            sb = skm.get_bounds()
            ox, oy = float(sb.origin.x) * float(scl.x), float(sb.origin.y) * float(scl.y)
            ex, ey = float(sb.box_extent.x) * float(scl.x), float(sb.box_extent.y) * float(scl.y)
            rx_pos = max(10.0, ox + ex)
            rx_neg = max(10.0, ex - ox)
            ry_pos = max(10.0, oy + ey)
            ry_neg = max(10.0, ey - oy)
            max_reach_m = max(rx_pos, rx_neg, ry_pos, ry_neg) / 100.0
            yaw_rad = math.radians(float(rot.yaw))
            cos_y, sin_y = math.cos(yaw_rad), math.sin(yaw_rad)
        else:
            rx_pos = max(10.0, max_x - loc.x)
            rx_neg = max(10.0, loc.x - min_x)
            ry_pos = max(10.0, max_y - loc.y)
            ry_neg = max(10.0, loc.y - min_y)
            max_reach_m = max(rx_pos, rx_neg, ry_pos, ry_neg) / 100.0
            cos_y, sin_y = 1.0, 0.0

        world_aabb_reach_m = max(max_x - loc.x, loc.x - min_x, max_y - loc.y, loc.y - min_y) / 100.0
        worst_clearance_m = 999.0
        worst_hit = None
        hits_within_reach = []

        for z_m in height_bands_m:
            z_cm = loc.z + z_m * 100.0
            if z_cm > max_z + 20.0:
                continue
            start = unreal.Vector(loc.x, loc.y, z_cm)
            for k in range(24):
                ang_deg = k * 15.0
                rad = math.radians(ang_deg)
                ux, uy = math.cos(rad), math.sin(rad)
                end = unreal.Vector(loc.x + ux * probe_max_cm, loc.y + uy * probe_max_cm, z_cm)
                hit = unreal.SystemLibrary.line_trace_single(
                    world,
                    start,
                    end,
                    unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                    True,
                    [tree],
                    unreal.DrawDebugTrace.NONE,
                    True,
                )
                if not hit:
                    continue
                hit_vals = hit.to_tuple()
                blocking = bool(hit_vals[0])
                if not blocking:
                    continue
                dist_cm = float(hit_vals[3])
                hit_actor = hit_vals[9]
                if not _is_building_hit_actor(hit_actor):
                    continue
                # Rotate world ray direction (ux, uy) into tree actor's local XY frame for exact oriented canopy reach
                lux = ux * cos_y + uy * sin_y
                luy = -ux * sin_y + uy * cos_y
                rx = rx_pos if lux >= 0 else rx_neg
                ry = ry_pos if luy >= 0 else ry_neg
                reach_cm = 1.0 / math.hypot(lux / rx, luy / ry)
                clearance_m = (dist_cm - reach_cm) / 100.0

                if clearance_m < worst_clearance_m:
                    worst_clearance_m = clearance_m
                    worst_hit = {
                        "hit_actor": hit_actor.get_actor_label(),
                        "z_m": z_m,
                        "ue_yaw_deg": ang_deg,
                        "wall_dist_m": round(dist_cm / 100.0, 2),
                        "canopy_reach_m": round(reach_cm / 100.0, 2),
                        "clearance_m": round(clearance_m, 2),
                    }
                if clearance_m < MIN_REQUIRED_CLEARANCE_M:
                    hits_within_reach.append({
                        "hit_actor": hit_actor.get_actor_label(),
                        "z_m": z_m,
                        "ue_yaw_deg": ang_deg,
                        "wall_dist_m": round(dist_cm / 100.0, 2),
                        "canopy_reach_m": round(reach_cm / 100.0, 2),
                        "clearance_m": round(clearance_m, 2),
                    })

        passed = (worst_clearance_m >= MIN_REQUIRED_CLEARANCE_M)
        rec = {
            "actor": lbl,
            "local_xy_m": [round(loc.x / 100.0, 2), round(-loc.y / 100.0, 2)],
            "height_m": round((max_z - min_z) / 100.0, 2),
            "oriented_max_canopy_radius_m": round(max_reach_m, 2),
            "world_aabb_max_radius_m": round(world_aabb_reach_m, 2),
            "canopy_center_offset_m": [round((org.x - loc.x) / 100.0, 2), round(-(org.y - loc.y) / 100.0, 2)],
            "min_wall_clearance_m": round(worst_clearance_m, 2) if worst_hit else None,
            "worst_hit": worst_hit,
            "penetration_probes": len(hits_within_reach),
            "status": "pass" if passed else "fail",
        }
        tree_reports.append(rec)
        if not passed:
            penetrating_trees.append(rec)

    # Also verify canonical PVE tier SkeletalMesh assets meet their crown radius budgets & foliage integrity
    asset_tier_checks = []
    asset_tier_failures = 0
    for tier_name, min_r_m in (("narrow", 1.25), ("standard", 2.20)):
        cfg = CROWN_TIERS[tier_name]
        apath = cfg["asset_path"]
        skm = unreal.load_asset(apath) if unreal.EditorAssetLibrary.does_asset_exist(apath) else None
        if not isinstance(skm, unreal.SkeletalMesh):
            asset_tier_checks.append({"tier": tier_name, "asset_path": apath, "status": "missing"})
            asset_tier_failures += 1
            continue
        b = skm.get_bounds()
        ns = skm.get_editor_property("nanite_settings")
        asm_parts = len(list(ns.get_editor_property("nanite_assembly_data").get_editor_property("parts")))
        raw_h = max(100.0, 2.0 * float(b.box_extent.z))
        scale = (cfg["target_height_m"] * 100.0) / raw_h
        max_r_cm = max(
            abs(float(b.origin.x)) + float(b.box_extent.x),
            abs(float(b.origin.y)) + float(b.box_extent.y),
        ) * scale
        max_r_m = max_r_cm / 100.0
        ok = (min_r_m <= max_r_m <= cfg["max_canopy_radius_m"]) and (asm_parts >= 1) and (raw_h >= 650.0)
        if not ok:
            asset_tier_failures += 1
        asset_tier_checks.append({
            "tier": tier_name,
            "asset_path": apath,
            "raw_height_m": round(raw_h / 100.0, 2),
            "assembly_parts": asm_parts,
            "target_height_m": cfg["target_height_m"],
            "computed_scale": round(scale, 4),
            "scaled_max_radius_m": round(max_r_m, 2),
            "budget_max_radius_m": cfg["max_canopy_radius_m"],
            "status": "pass" if ok else "fail",
        })

    # Also run offline EQuad-wide tier check (if shapely available inside UE or skipped cleanly)
    offline_summary = None
    try:
        offline_summary = run_offline_audit(district)
    except Exception as exc:
        offline_summary = {"skipped_in_ue_python": str(exc)}

    report = {
        "mode": "unreal_live",
        "district": district,
        "min_required_clearance_m": MIN_REQUIRED_CLEARANCE_M,
        "status": "pass" if (pve_trees and not penetrating_trees and asset_tier_failures == 0) else "fail",
        "pve_trees_checked": len(pve_trees),
        "penetrating_trees_count": len(penetrating_trees),
        "asset_tier_failures_count": asset_tier_failures,
        "pve_trees": tree_reports,
        "asset_tier_checks": asset_tier_checks,
        "offline_equad_plan": offline_summary,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    if unreal is not None and "--offline" not in sys.argv:
        return run_unreal_audit(DISTRICT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("district", default=DISTRICT, nargs="?")
    parser.add_argument("--offline", action="store_true", help="Run offline EQuad-wide tree tier planner & clearance audit")
    args = parser.parse_args()
    res = run_offline_audit(args.district)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


if __name__ == "__main__":
    RESULT = main()
    if unreal is None and RESULT.get("status") != "pass":
        sys.exit(1)
