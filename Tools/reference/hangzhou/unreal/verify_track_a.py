"""Track A Production Verification Harness:
1. Full-Wulin multi-shelter static verification (Baida Bridge, Hangzhou Tower Bridge in far north Wulin,
   Yanan Xincun Bus Shelter, Zhejiang Grand Hotel east canopy in rain_night).
2. Deterministic PIE scooter ride verification across:
   - overcast_rain (curb gutter splash + zero bloom blowout)
   - rain_night    (curb gutter splash lit by streetlamps & headlight, zero neon bloom)
   - clear_afternoon (dry check: 0 NDC events, 0 live splash particles)
3. Saves keyframes + MP4s + verification JSON under Game/Saved/Setup/TechEval_2026_11/track_a_verify/.
"""

import asyncio
import base64
import json
import math
import runpy
import shutil
import statistics
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "track_a_verify"
PUDDLE_MPC_PATH = "/Game/HZD/Experiments/PuddleNDC/MPC_PuddleExperiment"
CAPTURE_EDITOR = "SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport"
CAPTURE_GAME = "SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport"


def _apply_weather(preset: str):
    setup = REPO / "Tools" / "unreal" / "setup_weather.py"
    return runpy.run_path(str(setup), init_globals={"CAPTURE_PRESET": preset, "CAPTURE_DISTRICT": "wulin"})["RESULT"]


def _view_transform(xyz_m, target_m):
    x, y, z = xyz_m
    tx, ty, tz = target_m
    dx, dy, dz = tx - x, ty - y, tz - z
    horiz = max(1e-6, math.hypot(dx, dy))
    yaw = math.degrees(math.atan2(-dy, dx))
    pitch = math.degrees(math.atan2(dz, horiz))
    return {
        "translation": {"x": 100.0 * x, "y": -100.0 * y, "z": 100.0 * z},
        "rotation": {"pitch": pitch, "yaw": yaw, "roll": 0.0},
        "scale3D": {"x": 1.0, "y": 1.0, "z": 1.0},
    }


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
        unreal.SystemLibrary.execute_console_command(world, f"t.UnfocusedFrameRateLimit {0 if not enabled else 0}")


async def capture_static_coverage(call_tool) -> list:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    key = le.get_active_viewport_config_key()
    old_pose = le.get_level_viewport_camera_info(key)
    old_fov = le.get_level_viewport_fov(key)

    views = [
        {
            "id": "01_baida_bridge_curb_crown",
            "weather": "overcast_rain",
            "xyz": (-2.4, -208.0, 2.3),
            "target": (1.8, -188.5, 0.2),
            "fov": 72.0,
        },
        {
            "id": "02_hz_tower_bridge_north_wulin",
            "weather": "overcast_rain",
            "xyz": (-145.0, 240.0, 2.6),
            "target": (-174.0, 241.0, 0.4),
            "fov": 72.0,
        },
        {
            "id": "03_yanan_xincun_bus_shelter",
            "weather": "overcast_rain",
            "xyz": (15.5, -313.0, 2.1),
            "target": (24.5, -301.5, 0.3),
            "fov": 68.0,
        },
        {
            "id": "04_hotel_east_canopy_rain_night",
            "weather": "rain_night",
            "xyz": (-16.5, -256.5, 2.2),
            "target": (-33.0, -267.5, 0.8),
            "fov": 72.0,
        },
    ]

    results = []
    current_weather = None
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        unreal.SystemLibrary.execute_console_command(world, "ShowFlag.BillboardSprites 0")
        unreal.SystemLibrary.execute_console_command(world, "r.SkyLight.RealTimeReflectionCapture.TimeSlice 0")
        puddle_mpc = unreal.load_asset(PUDDLE_MPC_PATH)
        unreal.MaterialLibrary.set_scalar_parameter_value(world, puddle_mpc, "UseGeometricPuddles", 1.0)

        for v in views:
            if v["weather"] != current_weather:
                _apply_weather(v["weather"])
                current_weather = v["weather"]
                await asyncio.sleep(0.5)
            xf = _view_transform(v["xyz"], v["target"])
            le.set_level_viewport_fov(v["fov"], key)
            le.set_level_viewport_camera_info(
                unreal.Vector(**xf["translation"]),
                unreal.Rotator(**xf["rotation"]),
                key,
            )
            le.editor_invalidate_viewports()
            for _ in range(8):
                await call_tool(CAPTURE_EDITOR, captureTransform=xf)
                await asyncio.sleep(0.03)
            cap = await call_tool(CAPTURE_EDITOR, captureTransform=xf)
            out_png = OUT_DIR / f"static_{v['id']}.png"
            out_png.write_bytes(base64.b64decode(cap["image"]["data"]))
            results.append({"id": v["id"], "weather": v["weather"], "png": str(out_png)})
    finally:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        unreal.SystemLibrary.execute_console_command(world, "r.SkyLight.RealTimeReflectionCapture.TimeSlice 1")
        unreal.SystemLibrary.execute_console_command(world, "ShowFlag.BillboardSprites 1")
        if old_fov:
            le.set_level_viewport_fov(old_fov, key)
        if old_pose:
            le.set_level_viewport_camera_info(*old_pose, key)
        le.editor_invalidate_viewports()
    return results


async def run_pie_ride(call_tool, weather: str, dry_check: bool = False) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _apply_weather(weather)
    await asyncio.sleep(0.4)

    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    game_world = None
    pawn = None
    for _ in range(100):
        game_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if game_world:
            pawn = unreal.GameplayStatics.get_player_pawn(game_world, 0)
            if pawn:
                break
        await asyncio.sleep(0.15)
    if not game_world or not pawn:
        raise RuntimeError(f"Failed to start PIE for {weather}")

    ws_comp = None
    chase_arm = None
    niagara_comp = None
    try:
        pawn.set_first_person(False)
        chase_arm = pawn.get_editor_property("chase_arm")
        chase_arm.set_editor_property("target_arm_length", 310.0)
        chase_arm.set_relative_location(unreal.Vector(15.0, -105.0, 66.0), False, False)
        chase_arm.set_relative_rotation(unreal.Rotator(0.0, -15.0, 24.0), False, False)

        # Do NOT force hzd.WheelSplash.Mode or UseGeometricPuddles here — test true production defaults!
        ws_comp = pawn.get_editor_property("wheel_splash")
        ws_comp.reset_telemetry()
        n_actors = list(unreal.GameplayStatics.get_all_actors_of_class(game_world, unreal.NiagaraActor))
        niagara_comp = n_actors[0].get_component_by_class(unreal.NiagaraComponent) if n_actors else None
        del n_actors

        # Spawn under Baida Footbridge canopy on Yan'an Rd west lane, facing south (Yaw=90)
        start_x, start_y = -1.2, -188.6
        pawn.set_actor_location_and_rotation(
            unreal.Vector(100.0 * start_x, -100.0 * start_y, 75.0),
            unreal.Rotator(0.0, 0.0, 90.0),
            False, True,
        )
        pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.45)
        await asyncio.sleep(0.45)

        worlds = await call_tool("SceneCaptureToolset.SceneCaptureToolset.ListWorlds")
        pie_w = next((w["world"] for w in worlds if w["worldType"] == "PIE"), None)
        rec = None
        if pie_w and not dry_check:
            rec = await call_tool(
                "SceneCaptureToolset.SceneCaptureToolset.StartViewportRecording",
                options={
                    "source": "GameViewport",
                    "world": pie_w,
                    "maxResolution": 1280,
                    "frameRate": 20.0,
                    "maxDurationSeconds": 25.0,
                },
            )

        if dry_check:
            segments = [
                ("01_enter_gutter_dry", 0.92, 0.48, 1.3),
                ("02_ride_gutter_dry", 0.88, -0.45, 1.3),
            ]
        else:
            segments = [
                ("01_canopy_to_crown", 0.95, 0.0, 1.6),
                ("02_enter_curb_puddle", 0.90, 0.50, 1.05),
                ("03_straighten_in_puddle", 0.85, -0.52, 1.05),
                ("04_ride_curb_puddle", 0.88, 0.0, 1.5),
                ("05_exit_to_crown", 0.85, -0.45, 1.3),
            ]

        frames_dir = OUT_DIR / f"pie_{weather}"
        frames_dir.mkdir(parents=True, exist_ok=True)
        trace = []
        max_live = 0
        peak_frame = None
        gpu_samples = []
        frame_idx = 0
        t0 = unreal.GameplayStatics.get_time_seconds(game_world)

        for seg_name, thr, steer, dur in segments:
            pawn.set_scripted_input(thr, steer, 0.0, 0.0, dur + 0.5)
            seg_start = unreal.GameplayStatics.get_time_seconds(game_world)
            while (unreal.GameplayStatics.get_time_seconds(game_world) - seg_start) < dur:
                now = unreal.GameplayStatics.get_time_seconds(game_world) - t0
                loc = pawn.get_actor_location()
                fd = float(ws_comp.get_front_water_depth())
                rd = float(ws_comp.get_rear_water_depth())
                fe = float(ws_comp.get_front_rain_exposure())
                re = float(ws_comp.get_rear_rain_exposure())
                ev_total = int(ws_comp.get_total_ndc_events_written())
                tick_spawn = int(ws_comp.get_last_tick_spawn_count())
                kmh = float(pawn.get_speed_kmh())
                live_particles = int(unreal.HZDTechEvalLibrary.get_niagara_active_particle_count(niagara_comp)) if niagara_comp else 0
                gpu_ms = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
                if gpu_ms > 0.01:
                    gpu_samples.append(gpu_ms)

                sample = {
                    "frame": frame_idx,
                    "seg": seg_name,
                    "t": round(now, 2),
                    "x": round(loc.x / 100.0, 2),
                    "y": round(-loc.y / 100.0, 2),
                    "kmh": round(kmh, 1),
                    "front_depth": round(fd, 3),
                    "rear_depth": round(rd, 3),
                    "front_exp": round(fe, 3),
                    "rear_exp": round(re, 3),
                    "tick_spawn": tick_spawn,
                    "ndc_events": ev_total,
                    "live_particles": live_particles,
                }
                trace.append(sample)

                if pie_w:
                    cap = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                    img_b64 = cap["image"]["data"] if isinstance(cap["image"], dict) else cap["image"]
                    png_path = frames_dir / f"frame_{frame_idx:03d}_{seg_name}.png"
                    png_path.write_bytes(base64.b64decode(img_b64))
                    if live_particles >= max_live:
                        max_live = live_particles
                        peak_frame = str(png_path)
                frame_idx += 1
                await asyncio.sleep(0.18)

        pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.4)
        mp4_out = None
        if rec:
            stop_res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.StopViewportRecording", recordingId=rec["recordingId"])
            src_mp4 = Path(stop_res["filesystemPath"])
            if src_mp4.is_file():
                dst_mp4 = OUT_DIR / f"pie_track_a_{weather}.mp4"
                shutil.copy2(src_mp4, dst_mp4)
                mp4_out = str(dst_mp4)

        return {
            "weather": weather,
            "mp4": mp4_out,
            "num_frames": frame_idx,
            "total_ndc_events": int(ws_comp.get_total_ndc_events_written()),
            "total_particles_req": int(ws_comp.get_total_splash_particles_requested()),
            "max_live_particles": max_live,
            "peak_frame_png": peak_frame,
            "gpu_median_ms": round(statistics.median(gpu_samples), 3) if gpu_samples else 0.0,
            "canopy_phase_events": max((s["ndc_events"] for s in trace if s["seg"] == "01_canopy_to_crown"), default=0),
            "trace": trace,
        }
    finally:
        del game_world, pawn, ws_comp, chase_arm, niagara_comp
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.5)


async def run_all(call_tool) -> dict:
    _set_bg_throttle(False)
    try:
        static_res = await capture_static_coverage(call_tool)
        rain_day = await run_pie_ride(call_tool, "overcast_rain", dry_check=False)
        rain_night = await run_pie_ride(call_tool, "rain_night", dry_check=False)
        dry_check = await run_pie_ride(call_tool, "clear_afternoon", dry_check=True)
    finally:
        _set_bg_throttle(True)

    summary = {
        "static_views": static_res,
        "pie_overcast_rain": {k: v for k, v in rain_day.items() if k != "trace"},
        "pie_rain_night": {k: v for k, v in rain_night.items() if k != "trace"},
        "pie_clear_afternoon_dry": {k: v for k, v in dry_check.items() if k != "trace"},
    }
    (OUT_DIR / "track_a_verify_report.json").write_text(
        json.dumps({"summary": summary, "traces": {
            "overcast_rain": rain_day["trace"],
            "rain_night": rain_night["trace"],
            "clear_afternoon": dry_check["trace"],
        }}, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary
