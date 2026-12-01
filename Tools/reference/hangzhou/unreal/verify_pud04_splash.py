"""PUD-04 Wheel Splash Dynamic Polish Verification Harness:
1. Scans Yan'an Road hydrology field (using the exact C++ HZDPuddleFieldLibrary) to locate
   verified Damp Crown, Shallow Mid-Road Puddle, and Deep Curb Gutter strips.
2. Runs deterministic PIE scooter rides across 5 proof scenarios:
   - clear_afternoon  : Dry check (0 NDC events, 0 live particles)
   - overcast_rain    : Shallow mid-road puddle vs Deep curb gutter (low-3/4 chase close-up)
   - overcast_rain    : Hard cornering S-lean (~15-20 deg lean) showing asymmetric outside V-fan & tight tire lock
   - rain_night       : Deep gutter + braking/taillight crimson illumination + headlight front bow-wave (zero bloom)
   - overcast_rain_fp : First-person rider view slicing through deep curb water (clean side spray, zero screen blind)
3. Logs exact per-emitter Niagara live particle counts (SplashSheets_VFan, SplashDroplets_Ballistic, SplashMist_Wake),
   regime telemetry, lean/steer angles, and GPU ms under Game/Saved/Setup/TechEval_2026_11/pud04_verify/.
"""

import asyncio
import base64
import json
import runpy
import statistics
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "pud04_verify"
CAPTURE_GAME = "SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport"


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


def _find_splash_niagara_comp(game_world):
    for a in unreal.GameplayStatics.get_all_actors_of_class(game_world, unreal.NiagaraActor):
        nc = a.get_component_by_class(unreal.NiagaraComponent)
        if nc is not None:
            asset = nc.get_asset()
            if asset is not None and "NS_WheelSplash_NDC" in asset.get_path_name():
                return nc
        if "wheel_splash" in a.get_actor_label().lower():
            return nc
    return None


def scan_yanan_hydrology() -> dict:
    """Inspect Yan'an Rd cross-section (-10..+10 m east, -210..-270 m north) to report shallow vs deep puddle lanes."""
    unreal.HZDPuddleFieldLibrary.reload_puddle_field("wulin")
    rows = []
    for x_m in [-9.5, -8.5, -7.5, -6.5, -5.5, -4.5, -3.5, -2.5, -1.5, -0.5, 0.5, 2.0, 4.0, 6.0, 8.0]:
        depths = []
        wets = []
        for y_m in range(-215, -265, -5):
            s = unreal.HZDPuddleFieldLibrary.sample_puddle_at_world_xy(x_m * 100.0, -y_m * 100.0, True, 0.90)
            depths.append(float(s.water_depth))
            wets.append(float(s.kerb_gutter))
        rows.append({
            "x_m": x_m,
            "mean_depth": round(sum(depths) / len(depths), 3),
            "max_depth": round(max(depths), 3),
            "mean_wet": round(sum(wets) / len(wets), 3),
        })
    return {"yanan_cross_section": rows}


async def _run_scenario(
    call_tool,
    scenario_id: str,
    weather: str,
    start_xy_m: tuple,
    start_yaw_deg: float,
    segments: list,
    first_person: bool = False,
    chase_arm_cfg: dict | None = None,
    sample_interval: float = 0.14,
) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _apply_weather(weather)
    await asyncio.sleep(0.35)

    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    game_world = None
    pawn = None
    for _ in range(100):
        game_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if game_world:
            pawn = unreal.GameplayStatics.get_player_pawn(game_world, 0)
            if pawn:
                break
        await asyncio.sleep(0.12)
    if not game_world or not pawn:
        raise RuntimeError(f"Failed to start PIE for {scenario_id}")

    ws_comp = None
    chase_arm = None
    niagara_comp = None
    try:
        pawn.set_first_person(bool(first_person))
        if not first_person:
            chase_arm = pawn.get_editor_property("chase_arm")
            cfg = chase_arm_cfg or {"arm_len": 255.0, "loc": (12.0, -96.0, 50.0), "rot": (0.0, -10.0, 26.0)}
            chase_arm.set_editor_property("target_arm_length", float(cfg["arm_len"]))
            chase_arm.set_relative_location(unreal.Vector(*cfg["loc"]), False, False)
            chase_arm.set_relative_rotation(unreal.Rotator(*cfg["rot"]), False, False)

        ws_comp = pawn.get_editor_property("wheel_splash")
        ws_comp.reset_telemetry()
        niagara_comp = _find_splash_niagara_comp(game_world)

        sx, sy = start_xy_m
        pawn.set_actor_location_and_rotation(
            unreal.Vector(100.0 * sx, -100.0 * sy, 75.0),
            unreal.Rotator(0.0, 0.0, float(start_yaw_deg)),
            False, True,
        )
        pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.35)
        await asyncio.sleep(0.38)
        ws_comp.reset_telemetry()

        worlds = await call_tool("SceneCaptureToolset.SceneCaptureToolset.ListWorlds")
        pie_w = next((w["world"] for w in worlds if w["worldType"] == "PIE"), None)

        frames_dir = OUT_DIR / scenario_id
        frames_dir.mkdir(parents=True, exist_ok=True)
        trace = []
        max_live = 0
        peak_frame = None
        gpu_samples = []
        frame_idx = 0
        t0 = unreal.GameplayStatics.get_time_seconds(game_world)

        for seg in segments:
            seg_name = seg["name"]
            thr = float(seg.get("thr", 0.0))
            steer = float(seg.get("steer", 0.0))
            fbrk = float(seg.get("fbrk", 0.0))
            rbrk = float(seg.get("rbrk", 0.0))
            dur = float(seg["dur"])
            capture = bool(seg.get("capture", True))

            pawn.set_scripted_input(thr, steer, fbrk, rbrk, dur + 0.4)
            seg_start = unreal.GameplayStatics.get_time_seconds(game_world)
            while (unreal.GameplayStatics.get_time_seconds(game_world) - seg_start) < dur:
                now = unreal.GameplayStatics.get_time_seconds(game_world) - t0
                loc = pawn.get_actor_location()
                fd = float(ws_comp.get_front_water_depth())
                rd = float(ws_comp.get_rear_water_depth())
                fr = str(ws_comp.get_front_regime()).split(".")[-1]
                rr = str(ws_comp.get_rear_regime()).split(".")[-1]
                sheets = int(ws_comp.get_last_tick_sheet_count())
                drops = int(ws_comp.get_last_tick_droplet_count())
                mist = int(ws_comp.get_last_tick_mist_count())
                kmh = float(pawn.get_speed_kmh())
                lean = float(pawn.get_lean_deg())
                steer_deg = float(pawn.get_steer_deg())
                live_particles = int(unreal.HZDTechEvalLibrary.get_niagara_active_particle_count(niagara_comp)) if niagara_comp else -1
                diag = str(unreal.HZDTechEvalLibrary.get_niagara_diagnostic_string(niagara_comp)) if niagara_comp else "none"
                gpu_ms = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
                if gpu_ms > 0.01:
                    gpu_samples.append(gpu_ms)

                png_str = None
                if capture and pie_w:
                    cap = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                    img_b64 = cap["image"]["data"] if isinstance(cap["image"], dict) else cap["image"]
                    png_path = frames_dir / f"frame_{frame_idx:03d}_{seg_name}.png"
                    png_path.write_bytes(base64.b64decode(img_b64))
                    png_str = str(png_path)
                    if live_particles >= max_live:
                        max_live = live_particles
                        peak_frame = png_str

                trace.append({
                    "frame": frame_idx,
                    "seg": seg_name,
                    "t": round(now, 2),
                    "x": round(loc.x / 100.0, 2),
                    "y": round(-loc.y / 100.0, 2),
                    "kmh": round(kmh, 1),
                    "lean_deg": round(lean, 1),
                    "steer_deg": round(steer_deg, 1),
                    "front_depth": round(fd, 3),
                    "rear_depth": round(rd, 3),
                    "front_regime": fr,
                    "rear_regime": rr,
                    "sheets": sheets,
                    "drops": drops,
                    "mist": mist,
                    "live_particles": live_particles,
                    "niagara_diag": diag,
                    "png": png_str,
                })
                frame_idx += 1
                await asyncio.sleep(sample_interval)

        pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.3)
        return {
            "scenario": scenario_id,
            "weather": weather,
            "num_frames": frame_idx,
            "total_ndc_events": int(ws_comp.get_total_ndc_events_written()),
            "total_particles_req": int(ws_comp.get_total_splash_particles_requested()),
            "max_live_particles": max_live,
            "peak_frame_png": peak_frame,
            "gpu_median_ms": round(statistics.median(gpu_samples), 3) if gpu_samples else 0.0,
            "trace": trace,
        }
    finally:
        del game_world, pawn, ws_comp, chase_arm, niagara_comp
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)


async def run_all(call_tool) -> dict:
    _set_bg_throttle(False)
    try:
        hydro = scan_yanan_hydrology()

        # 1. Dry Check (clear_afternoon) on deep gutter track — must emit 0 NDC events & 0 live particles!
        s_dry = await _run_scenario(
            call_tool,
            "01_dry_check",
            "clear_afternoon",
            start_xy_m=(-6.8, -236.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "dry_runup", "thr": 1.0, "steer": 0.0, "dur": 2.4, "capture": False},
                {"name": "dry_gutter", "thr": 0.95, "steer": 0.0, "dur": 1.5, "capture": True},
            ],
            sample_interval=0.22,
        )

        # 2a. Overcast Rain: Yan'an Rd Deep Carriageway Curb Basin (x=-1.6, y=-280..-306 -> Damp -> Shallow -> Deep 0.67!)
        s_day_shallow = await _run_scenario(
            call_tool,
            "02a_day_carriageway_basin",
            "overcast_rain",
            start_xy_m=(-1.6, -280.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "01_runup_crown", "thr": 1.0, "steer": 0.0, "dur": 2.7, "capture": False},
                {"name": "02_basin_transition", "thr": 0.95, "steer": 0.0, "dur": 2.6, "capture": True},
            ],
            chase_arm_cfg={"arm_len": 300.0, "loc": (14.0, -124.0, 56.0), "rot": (0.0, -9.0, 31.0)},
            sample_interval=0.14,
        )

        # 2b. Overcast Rain: West Cycleway Shallow -> Deep Gutter (x=-6.8, y=-236..-265 -> Shallow 0.14..0.28 & Deep 0.44..0.80)
        s_day_deep = await _run_scenario(
            call_tool,
            "02b_day_cycleway_gutter",
            "overcast_rain",
            start_xy_m=(-6.8, -236.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "01_runup", "thr": 1.0, "steer": 0.0, "dur": 2.7, "capture": False},
                {"name": "02_deep_curb_gutter", "thr": 0.95, "steer": 0.0, "dur": 2.6, "capture": True},
            ],
            chase_arm_cfg={"arm_len": 300.0, "loc": (14.0, -124.0, 56.0), "rot": (0.0, -9.0, 31.0)},
            sample_interval=0.14,
        )

        # 3. Overcast Rain: Hard Cornering Lean (~14-18 deg) slicing across pooled water (rear-3/4 angle showing wing asymmetry)
        s_day_lean = await _run_scenario(
            call_tool,
            "03_day_cornering_lean",
            "overcast_rain",
            start_xy_m=(-6.8, -236.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "01_runup", "thr": 1.0, "steer": 0.0, "dur": 2.7, "capture": False},
                {"name": "02_hard_right_lean", "thr": 0.95, "steer": 0.55, "dur": 1.05, "capture": True},
                {"name": "03_hard_left_lean", "thr": 0.95, "steer": -0.65, "dur": 1.30, "capture": True},
            ],
            chase_arm_cfg={"arm_len": 295.0, "loc": (0.0, -14.0, 62.0), "rot": (0.0, -10.0, 4.0)},
            sample_interval=0.12,
        )

        # 4. Rain Night (EV100=4.6): Deep Gutter + Rear Braking Taillight Crimson Glow + Headlight Front V-Fan
        s_night = await _run_scenario(
            call_tool,
            "04_rain_night_deep_gutter",
            "rain_night",
            start_xy_m=(-6.8, -236.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "01_runup", "thr": 1.0, "steer": 0.0, "dur": 2.7, "capture": False},
                {"name": "02_deep_cruise_night", "thr": 0.95, "steer": 0.0, "dur": 1.6, "capture": True},
                {"name": "03_brake_red_mist", "thr": 0.10, "steer": 0.0, "fbrk": 0.20, "rbrk": 0.90, "dur": 0.95, "capture": True},
            ],
            chase_arm_cfg={"arm_len": 300.0, "loc": (14.0, -124.0, 56.0), "rot": (0.0, -9.0, 31.0)},
            sample_interval=0.14,
        )

        # 5. First-Person Rider View slicing through deep carriage basin (depth 0.56..0.67!)
        s_fp = await _run_scenario(
            call_tool,
            "05_first_person_deep_gutter",
            "overcast_rain",
            start_xy_m=(-1.6, -280.0),
            start_yaw_deg=90.0,
            segments=[
                {"name": "01_runup_fp", "thr": 1.0, "steer": 0.0, "dur": 2.7, "capture": False},
                {"name": "02_deep_splash_fp", "thr": 0.95, "steer": 0.0, "dur": 2.4, "capture": True},
            ],
            first_person=True,
            sample_interval=0.14,
        )
    finally:
        _set_bg_throttle(True)

    scenarios = [s_dry, s_day_shallow, s_day_deep, s_day_lean, s_night, s_fp]
    summary = {
        "hydrology": hydro,
        "scenarios": {s["scenario"]: {k: v for k, v in s.items() if k != "trace"} for s in scenarios},
    }
    report_path = OUT_DIR / "pud04_verify_report.json"
    report_path.write_text(
        json.dumps({"summary": summary, "traces": {s["scenario"]: s["trace"] for s in scenarios}}, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary
