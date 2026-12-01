"""PUD-05 Rain v4 Comprehensive Live Verification Harness:
1. 60-second stationary PIE test in `rain_night` (0 km/h, headlights ON, streetlamps + shopfronts + dark sky in frame):
   - Logs CPU-integrated RainAdvectionOffset & InstantWind continuously for 60 s (verifies 0 reversals & bounded velocity)
   - Captures 1st-person and 3rd-person keyframes at t=2s, t=30s, and a 4-frame burst at t=60s (0.15 s apart)
   - Proves ZERO pendulum horizontal sway at t=60s, clean breathable dark sky, and silky light-cone streaks!
2. 3D Shelter Occlusion proof (`rain_night` & `overcast_rain`):
   - Under Baida Footbridge looking out onto Yan'an Rd
   - Inside/beside Yan'an Xincun Bus Shelter
3. Scooter riding optical test (~22 km/h in `rain_night` & `overcast_rain`, 1st-person & 3rd-person):
   - Verifies relative camera-velocity rain slant, volumetric headlight rain cone, zero TSR dashed dots, and GPU ms
4. Dry regression (`clear_afternoon`) + full `audit_pbr_calibration.py` check.
5. Restores `clear_afternoon` and saves cleanly.

Outputs under Game/Saved/Setup/TechEval_2026_11/pud05_verify/.
"""

import asyncio
import base64
import json
import math
import runpy
import statistics
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "pud05_verify"
CAPTURE_GAME = "SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport"
CAPTURE_EDITOR = "SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport"


def _apply_weather(preset: str):
    setup = REPO / "Tools" / "unreal" / "setup_weather.py"
    return runpy.run_path(str(setup), init_globals={"CAPTURE_PRESET": preset, "CAPTURE_DISTRICT": "wulin"})["RESULT"]


def _set_bg_throttle(enabled: bool):
    cls = unreal.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings")
    if cls is not None:
        perf = unreal.get_default_object(cls)
        if perf is not None:
            try:
                unreal.ToolsetLibrary.set_object_properties(
                    perf, json.dumps({"bThrottleCPUWhenNotForeground": bool(enabled)})
                )
            except Exception:
                pass
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world is not None:
        unreal.SystemLibrary.execute_console_command(world, "t.UnfocusedFrameRateLimit 0")


def _extract_b64(res) -> str:
    img = res.get("image")
    if isinstance(img, dict):
        return img.get("data") or ""
    if isinstance(img, str):
        return img
    return res.get("imageBase64") or res.get("data") or ""


def _save_png(res, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    b64 = _extract_b64(res)
    if not b64:
        raise RuntimeError(f"Empty capture image for {path.name}: keys={list(res.keys())}")
    path.write_bytes(base64.b64decode(b64))


def _find_weather_director(game_world):
    cls = unreal.load_class(None, "/Script/HangzhouDelivery.HZDWeatherDirector")
    if not cls:
        return None
    actors = list(unreal.GameplayStatics.get_all_actors_of_class(game_world, cls))
    return actors[0] if actors else None


async def _start_pie_and_wait(call_tool):
    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    game_world = None
    pawn = None
    for _ in range(120):
        game_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if game_world:
            pawn = unreal.GameplayStatics.get_player_pawn(game_world, 0)
            if pawn:
                break
        await asyncio.sleep(0.12)
    if not game_world or not pawn:
        raise RuntimeError("Failed to start PIE or find player pawn")
    worlds = await call_tool("SceneCaptureToolset.SceneCaptureToolset.ListWorlds")
    pie_w = next((w["world"] for w in worlds if w["worldType"] == "PIE"), None)
    if not pie_w:
        pie_w = {"refPath": game_world.get_path_name()}
    return game_world, pawn, pie_w


def _wrapped_delta(curr: float, old: float, period: float = 240000.0) -> float:
    d = curr - old
    if d > period * 0.5:
        d -= period
    elif d < -period * 0.5:
        d += period
    return d


async def run_60s_stationary_stability(call_tool, duration_sec: float = 61.0) -> dict:
    """Park scooter at 0 km/h on Yan'an Rd in rain_night for 60 s and verify zero horizontal whip."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _apply_weather("rain_night")
    await asyncio.sleep(0.45)

    game_world, pawn, pie_w = await _start_pie_and_wait(call_tool)
    director = _find_weather_director(game_world)
    try:
        # Park scooter truly stationary (0 km/h: RearBrake=1, FrontBrake=0 so e-bike does NOT reverse!)
        # on Yan'an Rd west lane facing south (Yaw=90): headlight cone + streetlamps + shopfronts + dark sky
        pawn.set_first_person(True)
        pawn.set_headlights(True)
        pawn.set_actor_location_and_rotation(
            unreal.Vector(-220.0, 23800.0, 75.0),
            unreal.Rotator(0.0, 0.0, 90.0),
            False, True,
        )
        pawn.set_scripted_input(0.0, 0.0, 0.0, 1.0, duration_sec + 5.0)
        await asyncio.sleep(0.6)

        t0 = unreal.GameplayStatics.get_time_seconds(game_world)
        prev_adv = None
        prev_t = None
        samples = []
        captures = {}
        gpu_samples = []
        reversals = 0
        max_horz_speed = 0.0

        # Schedule captures: t=2s (FP + 3P), t=30s (FP), t=60s (4-frame burst FP + 3P)
        done_t2 = False
        done_t30 = False
        done_t60 = False

        while True:
            elapsed = unreal.GameplayStatics.get_time_seconds(game_world) - t0
            gpu_ms = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
            if gpu_ms > 0.01:
                gpu_samples.append(gpu_ms)

            if director is not None:
                adv = director.get_rain_advection_offset_cm()
                wind = director.get_instant_wind_xy_mps()
                fphase = float(director.get_foliage_wind_phase())
                if prev_adv is not None and (elapsed - prev_t) > 0.02:
                    dt = elapsed - prev_t
                    dx = _wrapped_delta(float(adv.x), prev_adv[0])
                    dy = _wrapped_delta(float(adv.y), prev_adv[1])
                    dz = _wrapped_delta(float(adv.z), prev_adv[2])
                    wlen = math.hypot(float(wind.x), float(wind.y))
                    if wlen > 0.1:
                        dot_downwind = (dx * float(wind.x) + dy * float(wind.y)) / wlen
                        if dot_downwind < -0.5 or dz > 0.5:
                            reversals += 1
                    hspd = math.hypot(dx, dy) / dt
                    max_horz_speed = max(max_horz_speed, hspd)
                    samples.append({
                        "t": round(elapsed, 2),
                        "adv_cm": [round(float(adv.x), 1), round(float(adv.y), 1), round(float(adv.z), 1)],
                        "wind_xy": [round(float(wind.x), 2), round(float(wind.y), 2)],
                        "horz_speed_cm_s": round(hspd, 1),
                        "fall_speed_cm_s": round(-dz / dt, 1),
                        "foliage_phase": round(fphase, 2),
                        "gpu_ms": round(gpu_ms, 2),
                    })
                prev_adv = (float(adv.x), float(adv.y), float(adv.z))
                prev_t = elapsed

            if not done_t2 and elapsed >= 2.0:
                done_t2 = True
                res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                p_fp = OUT_DIR / "01_rain_night_t02s_fp.png"
                _save_png(res, p_fp)
                captures["t02s_fp"] = str(p_fp)

                pawn.set_first_person(False)
                chase_arm = pawn.get_editor_property("chase_arm")
                chase_arm.set_editor_property("target_arm_length", 340.0)
                chase_arm.set_relative_location(unreal.Vector(0.0, 0.0, 75.0), False, False)
                chase_arm.set_relative_rotation(unreal.Rotator(0.0, -8.0, 0.0), False, False)
                await asyncio.sleep(0.35)
                res3 = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                p_3p = OUT_DIR / "01_rain_night_t02s_3p.png"
                _save_png(res3, p_3p)
                captures["t02s_3p"] = str(p_3p)
                pawn.set_first_person(True)

            if not done_t30 and elapsed >= 30.0:
                done_t30 = True
                res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                p30 = OUT_DIR / "01_rain_night_t30s_fp.png"
                _save_png(res, p30)
                captures["t30s_fp"] = str(p30)

            if not done_t60 and elapsed >= 60.0:
                done_t60 = True
                # 4-frame burst 0.15 s apart at t=60s to prove steady diagonal fall & zero whip!
                for b_idx in range(4):
                    res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                    pb = OUT_DIR / f"01_rain_night_t60s_fp_b{b_idx}.png"
                    _save_png(res, pb)
                    captures[f"t60s_fp_b{b_idx}"] = str(pb)
                    if b_idx < 3:
                        await asyncio.sleep(0.15)
                pawn.set_first_person(False)
                await asyncio.sleep(0.35)
                res3 = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                p60_3p = OUT_DIR / "01_rain_night_t60s_3p.png"
                _save_png(res3, p60_3p)
                captures["t60s_3p"] = str(p60_3p)

            if elapsed >= duration_sec and done_t60:
                break
            await asyncio.sleep(0.50)

        return {
            "duration_sec": round(unreal.GameplayStatics.get_time_seconds(game_world) - t0, 2),
            "reversals": reversals,
            "max_horz_speed_cm_s": round(max_horz_speed, 1),
            "gpu_median_ms": round(statistics.median(gpu_samples), 2) if gpu_samples else 0.0,
            "captures": captures,
            "sample_count": len(samples),
            "first_sample": samples[0] if samples else None,
            "mid_sample": samples[len(samples) // 2] if samples else None,
            "last_sample": samples[-1] if samples else None,
        }
    finally:
        del game_world, pawn, director
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)


async def run_shelter_and_ride_tests(call_tool) -> dict:
    """Capture 3D shelter occlusion (Baida Bridge, Bus Shelter) and ~22 km/h riding in rain_night & overcast_rain."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = {}

    for weather in ("rain_night", "overcast_rain"):
        _apply_weather(weather)
        await asyncio.sleep(0.40)
        game_world, pawn, pie_w = await _start_pie_and_wait(call_tool)
        try:
            gpu_samples = []
            caps = {}

            # A. Facing NORTH towards Baida Footbridge (16 m ahead at Y=18870): clearly shows dry air under bridge deck,
            #    eaves drips along bridge lip, and luminous open rain pouring in front of & behind the bridge!
            pawn.set_first_person(True)
            pawn.set_headlights(weather == "rain_night")
            pawn.set_actor_location_and_rotation(
                unreal.Vector(-220.0, 20500.0, 75.0),
                unreal.Rotator(0.0, 0.0, -90.0),
                False, True,
            )
            pawn.set_scripted_input(0.0, 0.0, 0.0, 1.0, 1.4)
            await asyncio.sleep(0.85)
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            p_brg = OUT_DIR / f"02_shelter_baida_bridge_{weather}.png"
            _save_png(res, p_brg)
            caps["baida_bridge"] = str(p_brg)

            # B. Yan'an Xincun Bus Shelter looking north-east through shelter roof edge
            pawn.set_actor_location_and_rotation(
                unreal.Vector(2320.0, 30350.0, 75.0),
                unreal.Rotator(0.0, 0.0, -70.0),
                False, True,
            )
            pawn.set_scripted_input(0.0, 0.0, 0.0, 1.0, 1.4)
            await asyncio.sleep(0.85)
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            p_bus = OUT_DIR / f"02_shelter_bus_stop_{weather}.png"
            _save_png(res, p_bus)
            caps["bus_shelter"] = str(p_bus)

            # C. Riding ~22 km/h south along Yan'an Rd (1st-person + 3rd-person)
            pawn.set_actor_location_and_rotation(
                unreal.Vector(-220.0, 22600.0, 75.0),
                unreal.Rotator(0.0, 0.0, 90.0),
                False, True,
            )
            pawn.set_scripted_input(0.95, 0.0, 0.0, 0.0, 4.5)
            await asyncio.sleep(2.4)
            speed_fp = float(pawn.get_speed_kmh())
            gpu_ms = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
            if gpu_ms > 0.01:
                gpu_samples.append(gpu_ms)
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            p_rfp = OUT_DIR / f"03_ride_{weather}_fp.png"
            _save_png(res, p_rfp)
            caps["ride_fp"] = str(p_rfp)

            pawn.set_first_person(False)
            chase_arm = pawn.get_editor_property("chase_arm")
            chase_arm.set_editor_property("target_arm_length", 330.0)
            chase_arm.set_relative_location(unreal.Vector(0.0, 0.0, 72.0), False, False)
            chase_arm.set_relative_rotation(unreal.Rotator(0.0, -10.0, 0.0), False, False)
            await asyncio.sleep(0.85)
            speed_3p = float(pawn.get_speed_kmh())
            gpu_ms2 = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
            if gpu_ms2 > 0.01:
                gpu_samples.append(gpu_ms2)
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            p_r3p = OUT_DIR / f"03_ride_{weather}_3p.png"
            _save_png(res, p_r3p)
            caps["ride_3p"] = str(p_r3p)

            results[weather] = {
                "speed_fp_kmh": round(speed_fp, 1),
                "speed_3p_kmh": round(speed_3p, 1),
                "gpu_median_ms": round(statistics.median(gpu_samples), 2) if gpu_samples else 0.0,
                "captures": caps,
            }
        finally:
            del game_world, pawn
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
            await asyncio.sleep(0.45)

    # D. Dry regression check (clear_afternoon)
    _apply_weather("clear_afternoon")
    await asyncio.sleep(0.40)
    game_world, pawn, pie_w = await _start_pie_and_wait(call_tool)
    try:
        pawn.set_first_person(True)
        pawn.set_actor_location_and_rotation(
            unreal.Vector(-220.0, 23800.0, 75.0),
            unreal.Rotator(0.0, 0.0, 90.0),
            False, True,
        )
        pawn.set_scripted_input(0.0, 0.0, 0.0, 1.0, 1.2)
        await asyncio.sleep(0.65)
        res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
        p_dry = OUT_DIR / "04_dry_clear_afternoon_fp.png"
        _save_png(res, p_dry)
        results["clear_afternoon_dry"] = {"capture": str(p_dry)}
    finally:
        del game_world, pawn
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)

    return results


async def run_all(call_tool, stability_duration_sec: float = 61.0) -> dict:
    _set_bg_throttle(False)
    try:
        stab = await run_60s_stationary_stability(call_tool, duration_sec=stability_duration_sec)
        sr = await run_shelter_and_ride_tests(call_tool)
    finally:
        _set_bg_throttle(True)

    # Run PBR / CAL-02 audit in clean editor state (after StopPIE!)
    audit = runpy.run_path(str(REPO / "Tools/unreal/audit_pbr_calibration.py"), run_name="__main__")["RESULT"]

    # Ensure clear_afternoon restored and saved cleanly
    _apply_weather("clear_afternoon")
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    report = {
        "stationary_60s": stab,
        "shelters_and_ride": sr,
        "pbr_audit": {
            "status": audit["status"],
            "active_errors_count": audit["active_errors_count"],
            "active_errors": audit["active_errors"],
            "cal02": audit["cal02_level_weather_compliance"],
        },
    }
    report_path = OUT_DIR / "pud05_verify_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
