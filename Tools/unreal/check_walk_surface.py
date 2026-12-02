"""Pedestrian walkway ground-support and eye-height (1.6 m) clearance check for USC eQuad.

Replaces Hangzhou's vehicle-corridor `check_ride_surface.py` for pedestrian campus districts.
Run in the Unreal Editor with the district's level open and no Play In Editor session:

    import runpy
    res = runpy.run_path(
        r"E:\\USCViterbi\\Tools\\unreal\\check_walk_surface.py",
        init_globals={"REVIEW_DISTRICT": "equad"},
    )["RESULT"]

For each sample point around the representative USC eQuad walkway loop:
  1. Floor trace: downward line trace (`TRACE_TYPE_QUERY1`) from `ground_z + 1.2 m` to
     `ground_z - 1.0 m` must hit solid walkable ground within +/-0.18 m of `ground_z`.
  2. Eye-height clearance: 25 cm radius sphere trace (`TRACE_TYPE_QUERY1`) along every
     adjacent loop segment at `z = ground_z + 1.6 m` must hit NOTHING (zero air-walls or
     protruding geometry blocking the pedestrian loop).

Writes report to `Game/Saved/Setup/R-walk-surface.json` and exposes `RESULT` matching
the `landmark_evidence.py` receipt schema.
"""

import json
import os
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

DISTRICT = globals().get("REVIEW_DISTRICT") or os.environ.get("USC_DISTRICT", "equad")
REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "Game" / "Saved" / "Setup" / "R-walk-surface.json"

FLOOR_TRACE_TOP_M = 1.20
FLOOR_TRACE_BOT_M = -1.00
FLOOR_TOLERANCE_M = 0.18
EYE_HEIGHT_M = 1.60
EYE_RADIUS_M = 0.25

# 24-point closed pedestrian walkway loop around USC eQuad (local ENU metres).
# Verified against Data/City/build/equad/blockout.json & local.json:
#   - 100% strictly on open concrete/brick/sidewalk walkways (never inside buildings,
#     fountain basin, 0.46 m stone planters, or central turf)
#   - >= 1.23 m segment clearance to all buildings/fountain/planters, >= 1.46 m to plaza lamps.
EQUAD_WALK_LOOP: list[tuple[float, float, str]] = [
    # Zone 1B North Spine (u=-58.7) -> open cross-lane through Zone 1C (v=26.9) -> Biegler SW concrete approach
    (-39.09, 51.39, "nw_spine_n"),
    (-30.97, 47.05, "nw_terrace_mid_w"),
    (-19.29, 40.80, "nw_terrace_biegler_n"),
    (-22.87, 34.09, "nw_terrace_biegler_s"),
    # Fountain brick apron north & east
    (-33.99, 29.74, "fountain_apron_n"),
    (-27.13, 25.62, "fountain_apron_e"),
    # Central lawn north concrete walk along Biegler Hall
    (-16.54, 19.96, "lawn_north_w"),
    (-5.96, 14.30, "lawn_north_mid_w"),
    (4.62, 8.64, "lawn_north_mid_e"),
    (15.20, 2.98, "lawn_north_e"),
    # Vivian Hall breezeway west approach
    (23.58, -1.49, "vivian_approach_n"),
    (21.49, -7.52, "vivian_breezeway_n"),
    (18.19, -13.70, "vivian_breezeway_s"),
    (14.34, -18.78, "vivian_approach_s"),
    # Central lawn south concrete walk along Neely PCE
    (5.96, -14.30, "lawn_south_e"),
    (-4.62, -8.64, "lawn_south_mid_e"),
    (-15.20, -2.98, "lawn_south_mid_w"),
    (-23.58, 1.49, "lawn_south_w"),
    # Fountain south brick apron & Zone 1B South Promenade (Olin <-> HEDCO)
    (-39.67, 5.33, "fountain_apron_se"),
    (-50.46, 11.67, "hedco_olin_n"),
    (-62.90, 6.26, "spine_south_promenade"),
    # Zone 1B North-South Spine returning straight North from Olin-HEDCO to NW Spine (u=-58.7)!
    (-57.44, 16.50, "spine_mid_s"),
    (-52.25, 26.20, "spine_mid_c"),
    (-45.41, 39.00, "spine_mid_n"),
]


def require(condition, message: str):
    if not condition:
        raise RuntimeError(message)


def to_unreal(x_m: float, y_m: float, z_m: float):
    """Project local ENU metres -> Unreal centimetres (CONVENTIONS §2.3)."""
    return unreal.Vector(100.0 * x_m, -100.0 * y_m, 100.0 * z_m)


def load_walk_loop(district: str) -> list[tuple[float, float, str]]:
    """Load district walk loop from Data/City/build/<district>/walk_loop.json or built-in eQuad loop."""
    custom = REPO / "Data" / "City" / "build" / district / "walk_loop.json"
    if custom.is_file():
        data = json.loads(custom.read_text(encoding="utf-8"))
        rows = data["points"] if isinstance(data, dict) else data
        return [(float(p[0]), float(p[1]), str(p[2]) if len(p) > 2 else f"pt_{i:02d}") for i, p in enumerate(rows)]
    if district == "equad":
        return list(EQUAD_WALK_LOOP)
    raise FileNotFoundError(f"No walk_loop.json found for district {district!r} at {custom}")


def _hit_info(hit):
    """Extract (impact_xyz_m, actor_label) from an Unreal HitResult."""
    vals = hit.to_tuple()
    impact = vals[5] if len(vals) > 5 and isinstance(vals[5], unreal.Vector) else next(
        (v for v in vals if isinstance(v, unreal.Vector)), None
    )
    impact_xyz_m = (
        [round(impact.x / 100.0, 4), round(-impact.y / 100.0, 4), round(impact.z / 100.0, 4)]
        if impact is not None
        else None
    )
    hit_actor = next((v for v in vals if isinstance(v, unreal.Actor)), None)
    hit_comp = next((v for v in vals if isinstance(v, unreal.PrimitiveComponent)), None)
    actor_label = None
    if hit_actor is not None:
        actor_label = hit_actor.get_actor_label()
    elif hit_comp is not None and hit_comp.get_owner() is not None:
        actor_label = hit_comp.get_owner().get_actor_label()
    return impact_xyz_m, actor_label


def check(district: str | None = None) -> dict:
    if unreal is None:
        raise RuntimeError("check_walk_surface.py must run inside Unreal Editor")
    dist = district or DISTRICT
    ue_sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    require(ue_sub.get_game_world() is None, "Stop Play In Editor before checking pedestrian walk surface")
    world = ue_sub.get_editor_world()
    require(world is not None, "No open editor world")

    blockout_path = REPO / "Data" / "City" / "build" / dist / "blockout.json"
    require(blockout_path.is_file(), f"Missing district blockout.json: {blockout_path}")
    blockout = json.loads(blockout_path.read_text(encoding="utf-8"))
    ground_z = float(blockout.get("levels_m", {}).get("plaza_and_sidewalk", 0.0))

    blockout_label = f"blk_{dist}"
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    has_blockout = any(a.get_actor_label() == blockout_label for a in actors)
    del actors
    require(has_blockout, f"No actor labelled {blockout_label} in the open level")

    points = load_walk_loop(dist)
    require(len(points) >= 3, f"Walk loop for {dist} must contain at least 3 points")

    failures = []
    trace_channel = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
    debug_none = unreal.DrawDebugTrace.NONE

    for idx, (x, y, label) in enumerate(points):
        # 1. Floor support check (line trace ground_z + 1.2 m -> ground_z - 1.0 m)
        hit = unreal.SystemLibrary.line_trace_single(
            world,
            to_unreal(x, y, ground_z + FLOOR_TRACE_TOP_M),
            to_unreal(x, y, ground_z + FLOOR_TRACE_BOT_M),
            trace_channel,
            False,
            [],
            debug_none,
            True,
        )
        if hit is None:
            failures.append({
                "check": "floor",
                "point": label,
                "xy": [x, y],
                "expected_z_m": ground_z,
                "measured_z_m": None,
                "hit_actor": None,
            })
        else:
            impact_xyz_m, actor_label = _hit_info(hit)
            measured_z = impact_xyz_m[2] if impact_xyz_m is not None else None
            if measured_z is None or abs(measured_z - ground_z) > FLOOR_TOLERANCE_M:
                failures.append({
                    "check": "floor",
                    "point": label,
                    "xy": [x, y],
                    "expected_z_m": ground_z,
                    "measured_z_m": measured_z,
                    "hit_actor": actor_label,
                })

        # 2. Eye-height pedestrian clearance sweep (25 cm sphere at ground_z + 1.6 m along loop segment)
        nx, ny, next_label = points[(idx + 1) % len(points)]
        eye_z = ground_z + EYE_HEIGHT_M
        seg_hit = unreal.SystemLibrary.sphere_trace_single(
            world,
            to_unreal(x, y, eye_z),
            to_unreal(nx, ny, eye_z),
            EYE_RADIUS_M * 100.0,
            trace_channel,
            False,
            [],
            debug_none,
            True,
        )
        if seg_hit is not None:
            impact_xyz_m, actor_label = _hit_info(seg_hit)
            failures.append({
                "check": "eye_clearance",
                "segment": f"{label}->{next_label}",
                "from_xy": [x, y],
                "to_xy": [nx, ny],
                "z_m": round(eye_z, 3),
                "radius_m": EYE_RADIUS_M,
                "hit_actor": actor_label,
                "hit_xyz_m": impact_xyz_m,
            })

    del world
    total_samples = len(points) * 2
    return {
        "district": dist,
        "status": "passed" if not failures else "failed",
        "samples": total_samples,
        "failed": len(failures),
        "mode": "pedestrian_walk",
        "floor_samples": len(points),
        "segment_samples": len(points),
        "ground_z_m": ground_z,
        "tolerance_m": FLOOR_TOLERANCE_M,
        "eye_height_m": EYE_HEIGHT_M,
        "eye_radius_m": EYE_RADIUS_M,
        "failures": failures,
    }


def main(district: str | None = None) -> dict:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    result = check(district=district)
    REPORT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


RESULT = main() if unreal is not None else None
