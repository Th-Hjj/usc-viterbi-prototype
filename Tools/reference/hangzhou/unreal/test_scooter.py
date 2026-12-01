"""Scripted ride tests for AHZDScooterPawn in a blockout level (Docs/VERTICAL_SLICE.md section 6).

Run in the editor with the district's blockout level open, through MCP execute_python:

    import runpy
    tests = runpy.run_path(r"<repo>/Tools/unreal/test_scooter.py")
    result = await tests["main"](call_tool)
    result

It starts Play In Editor if needed, drives the player's bike with SetScriptedInput, and writes
Game/Saved/Setup/M-scooter-tests.json. Positions are project local metres (x east, y north),
headings are compass degrees, times are game-world seconds, and pitch figures are relative to
the pitch at rest.

Where to ride comes from Data/City/build/<district>/ride_surface.json (`test_sites`, written by
Tools/city/build_blockout.py): a long straight, an open level area, a plain kerb, a dropped kerb
and a wall. Each kind lists several candidates; the first one found clear in the world is used,
so the tests keep working when the district changes. The model itself, without a level, is
covered by the HZD.EBike automation tests.
"""

import asyncio
import json
import math
import os
from pathlib import Path

import unreal

G = 9.81
SAMPLE_SECONDS = 0.02
DISTRICT = os.environ.get("HZD_DISTRICT", "wulin")
# GB 17761-2024 6.1.2 table 1, dry road, from 25 km/h.
BOTH_BRAKES_LIMIT_M = 7.0
REAR_BRAKE_LIMIT_M = 15.0


def _project():
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def _pawn():
    return unreal.GameplayStatics.get_player_pawn(_world(), 0)


def _now():
    return unreal.GameplayStatics.get_time_seconds(_world())


def _xyz(pawn):
    location = pawn.get_actor_location()
    return location.x / 100.0, -location.y / 100.0, location.z / 100.0


def _here():
    x, y, z = _xyz(_pawn())
    return {"x": x, "y": y, "z": z}


def _to_unreal(x, y, z):
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def _ahead(x, y, heading_deg, distance):
    return x + distance * math.sin(math.radians(heading_deg)), y + distance * math.cos(math.radians(heading_deg))


def _ground(x, y):
    """Height of whatever a wheel would stand on at (x, y), or None."""
    hit = unreal.SystemLibrary.line_trace_single(
        _world(), _to_unreal(x, y, 3.0), _to_unreal(x, y, -3.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        False, [_pawn()], unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    return next(v for v in hit.to_tuple() if isinstance(v, unreal.Vector)).z / 100.0


def _clear(x, y, heading_deg, length, height=0.9, radius=0.45):
    """True when nothing stands in a rider-sized corridor from (x, y) for `length` metres."""
    ground = _ground(x, y)
    if ground is None:
        return False
    end = _ahead(x, y, heading_deg, length)
    hit = unreal.SystemLibrary.sphere_trace_single(
        _world(), _to_unreal(x, y, ground + height), _to_unreal(end[0], end[1], ground + height), 100.0 * radius,
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [_pawn()], unreal.DrawDebugTrace.NONE, True)
    return hit is None


def _sites():
    path = _project().parent / "Data" / "City" / "build" / DISTRICT / "ride_surface.json"
    return json.loads(path.read_text(encoding="utf-8"))["test_sites"]


def _pick(kind, is_clear):
    candidates = _sites()[kind]
    for site in candidates:
        if is_clear(site):
            return site
    raise RuntimeError(f"None of the {len(candidates)} '{kind}' test sites is clear in this level")


def _straight():
    return _pick("straight", lambda s: _clear(*s["start"], s["heading_deg"], s["length_m"]))


def _open_area():
    def clear(site):
        (x, y), r = site["centre"], site["radius_m"]
        return all(_clear(*_ahead(x, y, a + 180.0, r), a, 2.0 * r) for a in (0.0, 45.0, 90.0, 135.0))
    return _pick("open_area", clear)


async def _place(x, y, heading_deg):
    """Put the bike at rest at local (x, y), facing compass heading_deg (0 north, 90 east)."""
    pawn = _pawn()
    pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 1.5)
    await asyncio.sleep(1.2)
    ground = _ground(x, y)
    height = pawn.get_actor_location().z + 5.0 if ground is None else 100.0 * ground + 82.0
    pawn.set_actor_location_and_rotation(unreal.Vector(100.0 * x, -100.0 * y, height), unreal.Rotator(0.0, 0.0, heading_deg - 90.0), False, True)
    await asyncio.sleep(1.0)


async def _drive(throttle, steer, front, rear, seconds, until=None):
    """Hold the inputs for `seconds` of game time, sampling state; stop early when until(sample) is true."""
    pawn = _pawn()
    pawn.set_scripted_input(throttle, steer, front, rear, seconds + 1.0)
    start = _now()
    samples = []
    while True:
        x, y, z = _xyz(pawn)
        sample = {"t": _now() - start, "x": x, "y": y, "z": z, "kmh": pawn.get_speed_kmh(), "lean": pawn.get_lean_deg(),
                  "steer": pawn.get_steer_deg(), "pitch": pawn.get_pitch_deg(),
                  "front_n": pawn.get_front_wheel_load_n(), "rear_n": pawn.get_rear_wheel_load_n()}
        samples.append(sample)
        if sample["t"] >= seconds or (until and until(sample)):
            break
        await asyncio.sleep(SAMPLE_SECONDS)
    pawn.set_scripted_input(0.0, 0.0, 0.0, 0.0, 0.0)
    return samples


def _path_length(samples):
    return sum(math.dist((a["x"], a["y"]), (b["x"], b["y"])) for a, b in zip(samples, samples[1:]))


def _advance(samples, heading_deg):
    """Distance made good along the heading."""
    dx, dy = samples[-1]["x"] - samples[0]["x"], samples[-1]["y"] - samples[0]["y"]
    return dx * math.sin(math.radians(heading_deg)) + dy * math.cos(math.radians(heading_deg))


async def test_acceleration():
    site = _straight()
    await _place(*site["start"], site["heading_deg"])
    samples = await _drive(1.0, 0.0, 0.0, 0.0, 9.0)
    # The controller fades power out just below the limit, so the bike settles slightly under 25 km/h.
    reached = next((s for s in samples if s["kmh"] >= 24.0), None)
    first_second = next(s for s in samples if s["t"] >= 1.0)
    return {
        "site": site,
        "seconds_0_to_24_kmh": round(reached["t"], 2) if reached else None,
        "top_speed_kmh": round(max(s["kmh"] for s in samples), 2),
        "speed_after_1_s_kmh": round(first_second["kmh"], 2),
        "distance_in_9_s_m": round(_path_length(samples), 1),
        "max_squat_pitch_deg": round(max(s["pitch"] for s in samples) - samples[0]["pitch"], 2),
    }


async def _brake_run(front, rear, limit_m):
    site = _straight()
    await _place(*site["start"], site["heading_deg"])
    rest_pitch = _pawn().get_pitch_deg()
    await _drive(1.0, 0.0, 0.0, 0.0, 12.0, until=lambda s: s["t"] > 7.0)
    samples = await _drive(0.0, 0.0, front, rear, 12.0, until=lambda s: abs(s["kmh"]) < 0.05)
    entry = samples[0]["kmh"] / 3.6
    distance = _path_length(samples)
    return {
        "entry_speed_kmh": round(samples[0]["kmh"], 2),
        "stopping_distance_m": round(distance, 2),
        "gb_17761_limit_m": limit_m,
        "within_limit": distance <= limit_m,
        "stopping_time_s": round(samples[-1]["t"], 2),
        "mean_deceleration_mps2": round(entry * entry / (2 * distance), 2) if distance > 0 else None,
        "max_dive_pitch_deg": round(min(s["pitch"] for s in samples) - rest_pitch, 2),
        "peak_front_load_n": round(max(s["front_n"] for s in samples)),
        "min_rear_load_n": round(min(s["rear_n"] for s in samples)),
    }


async def test_brake_both():
    return await _brake_run(1.0, 1.0, BOTH_BRAKES_LIMIT_M)


async def test_brake_rear_only():
    return await _brake_run(0.0, 1.0, REAR_BRAKE_LIMIT_M)


async def test_slalom():
    """Flicked from side to side at speed, the bike countersteers into each turn and never gets away."""
    site = _straight()
    await _place(*site["start"], site["heading_deg"])
    await _drive(1.0, 0.0, 0.0, 0.0, 12.0, until=lambda s: s["t"] > 6.0)
    samples = []
    for turn in range(6):
        samples += await _drive(1.0, 0.45 if turn % 2 else -0.45, 0.0, 0.0, 1.2)
    await _drive(1.0, 0.0, 0.0, 0.0, 1.5)
    upright = _pawn().get_lean_deg()
    return {
        "speed_kmh": round(sum(s["kmh"] for s in samples) / len(samples), 2),
        "max_lean_deg": round(max(abs(s["lean"]) for s in samples), 2),
        "max_handlebar_deg": round(max(abs(s["steer"]) for s in samples), 2),
        "lean_after_release_deg": round(upright, 2),
    }


async def test_steady_circle():
    site = _open_area()
    (x, y), radius = site["centre"], site["radius_m"]
    # A right-hand circle is centred to the right of where it starts.
    await _place(*_ahead(x, y, 270.0, min(4.0, radius - 7.0)), 0.0)
    samples = await _drive(1.0, 1.0, 0.0, 0.0, 16.0)
    tail = [s for s in samples if s["t"] > 9.0]
    measured = (max(s["x"] for s in tail) - min(s["x"] for s in tail) + max(s["y"] for s in tail) - min(s["y"] for s in tail)) / 4.0
    speed = sum(s["kmh"] for s in tail) / len(tail) / 3.6
    lean = sum(s["lean"] for s in tail) / len(tail)
    return {
        "site": site,
        "speed_kmh": round(speed * 3.6, 2), "radius_m": round(measured, 2), "lean_deg": round(lean, 2),
        "lean_from_speed_and_radius_deg": round(math.degrees(math.atan(speed * speed / (measured * G))), 2),
        "lateral_acceleration_g": round(speed * speed / measured / G, 3),
        "countersteer_deg": round(min(s["steer"] for s in samples), 2),
    }


async def test_low_speed_turn():
    site = _open_area()
    await _place(*site["centre"], 0.0)
    # Enough throttle to overcome rolling resistance and creep at walking pace.
    samples = await _drive(0.12, 1.0, 0.0, 0.0, 14.0)
    tail = [s for s in samples if s["t"] > 6.0]
    diameter = (max(s["x"] for s in tail) - min(s["x"] for s in tail) + max(s["y"] for s in tail) - min(s["y"] for s in tail)) / 2.0
    return {"speed_kmh": round(tail[-1]["kmh"], 2), "turning_circle_diameter_m": round(diameter, 2),
            "handlebar_deg": round(tail[-1]["steer"], 1)}


def _kerb():
    def clear(site):
        (x, y), h = site["road_point"], site["heading_deg"]
        return _clear(x, y, h, site["kerb_distance_m"] + 4.0)
    return _pick("kerb", clear)


async def test_kerb_down():
    site = _kerb()
    heading = site["heading_deg"]
    top = _ahead(*site["road_point"], heading, site["kerb_distance_m"] + 4.0)
    await _place(*top, heading + 180.0)
    origin = _here()
    samples = await _drive(0.6, 0.0, 0.0, 0.0, 8.0, until=lambda s: _advance([origin, s], heading + 180.0) > 8.0)
    return {
        "site": site,
        "crossed": _advance(samples, heading + 180.0) > 7.0,
        "height_drop_m": round(origin["z"] - samples[-1]["z"], 3),
        "pitch_range_deg": [round(min(s["pitch"] for s in samples) - samples[0]["pitch"], 2),
                            round(max(s["pitch"] for s in samples) - samples[0]["pitch"], 2)],
        "peak_front_load_n": round(max(s["front_n"] for s in samples)),
        "speed_at_kerb_kmh": round(max(s["kmh"] for s in samples), 1),
    }


async def test_kerb_up():
    """Ride straight at a full-height kerb: the bike mounts it, by design (ClimbableStepM)."""
    site = _kerb()
    heading = site["heading_deg"]
    await _place(*site["road_point"], heading)
    origin = _here()
    wanted = site["kerb_distance_m"] + 3.0
    samples = await _drive(1.0, 0.0, 0.0, 0.0, 6.0, until=lambda s: _advance([origin, s], heading) > wanted)
    return {
        "advance_m": round(_advance(samples, heading), 2),
        "height_gain_m": round(samples[-1]["z"] - origin["z"], 3),
        # The road is crowned, so the climb from where the run starts is less than the kerb's own height.
        "mounted": _advance(samples, heading) > site["kerb_distance_m"] + 2.0 and samples[-1]["z"] > origin["z"] + 0.03,
        "speed_at_kerb_kmh": round(max(s["kmh"] for s in samples), 1),
        "peak_front_load_n": round(max(s["front_n"] for s in samples)),
        "max_pitch_deg": round(max(s["pitch"] for s in samples) - samples[0]["pitch"], 2),
    }


async def test_ramp_up():
    """Ride from the carriageway up a dropped kerb onto the sidewalk: no jolt, only a slope."""
    site = _pick("ramp", lambda s: _clear(*s["road_point"], s["heading_deg"], s["kerb_distance_m"] + s["ramp_depth_m"] + 2.0))
    heading = site["heading_deg"]
    await _place(*site["road_point"], heading)
    origin = _here()
    wanted = site["kerb_distance_m"] + site["ramp_depth_m"] + 1.5
    samples = await _drive(0.6, 0.0, 0.0, 0.0, 9.0, until=lambda s: _advance([origin, s], heading) > wanted)
    return {
        "site": site,
        "advance_m": round(_advance(samples, heading), 2),
        "height_gain_m": round(samples[-1]["z"] - origin["z"], 3),
        "reached_sidewalk": _advance(samples, heading) > site["kerb_distance_m"] + site["ramp_depth_m"] + 1.0 and samples[-1]["z"] > origin["z"] + 0.03,
        "peak_front_load_n": round(max(s["front_n"] for s in samples)),
        "max_pitch_deg": round(max(s["pitch"] for s in samples) - samples[0]["pitch"], 2),
    }


async def test_wall_blocks():
    """Ride straight at a building: it must stop the bike, and the bike must not climb it."""
    site = _pick("wall", lambda s: _clear(*s["start"], s["heading_deg"], s["wall_distance_m"] - 1.5))
    heading = site["heading_deg"]
    await _place(*site["start"], heading)
    samples = await _drive(1.0, 0.0, 0.0, 0.0, 7.0)
    furthest = max(_advance([samples[0], s], heading) for s in samples)
    return {
        "site": site,
        "furthest_advance_m": round(furthest, 2),
        "stopped_by_wall": furthest <= site["wall_distance_m"] + 0.1,
        "height_gain_m": round(max(s["z"] for s in samples) - samples[0]["z"], 3),
        "end_speed_kmh": round(samples[-1]["kmh"], 1),
    }


TESTS = [test_acceleration, test_brake_both, test_brake_rear_only, test_slalom, test_steady_circle, test_low_speed_turn,
         test_kerb_down, test_kerb_up, test_ramp_up, test_wall_blocks]


async def main(call_tool, only=None):
    if not _world():
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        for _ in range(100):
            if _world() and _pawn():
                break
            await asyncio.sleep(0.2)
    pawn = _pawn()
    if pawn is None or pawn.get_class().get_name() != "HZDScooterPawn":
        raise RuntimeError("The player is not on an HZDScooterPawn; open a level that uses HZDGameMode")
    del pawn
    report = _project() / "Saved" / "Setup" / "M-scooter-tests.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    # An MCP call times out after about a minute, so the tests are usually run a few at a time
    # with `only`; results accumulate in the report.
    results = json.loads(report.read_text(encoding="utf-8")) if only and report.exists() else {}
    for test in TESTS:
        if only and test.__name__ not in only:
            continue
        results[test.__name__] = await test()
        report.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {name: results[name] for name in results if not only or name in only}
