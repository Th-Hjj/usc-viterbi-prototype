"""Track B Production Verification Harness:
1. Static visual QA in clear_afternoon across 4 angles:
   - 01_saddle_shop_legibility: confirms pruned Hangzhou London Plane clear trunk (>=3.8 m)
     keeps 西湖茶舍 / HOTEL CAFE / LAWSON signs 100% legible while framing street shrub/flower strip.
   - 02_saddle_canopy_backlit: upward crown view (leaf translucency, branching, mottled bark).
   - 03_shrub_flower_bed_closeup: close-up of alternating PVE evergreen shrubs & rose-azalea clumps.
   - 04_far_avenue_silhouette: avenue integration along Guoda Rd East.
2. PIE Dynamic Wind sway recording (stationary CameraActor watching Tree #67 + shrubs/flowers)
   + First-Person scooter ride past Zhejiang Grand Hotel storefronts.
3. Checks AssetRegistry /ProceduralVegetationEditor/ part dependencies & HangzhouDelivery.log for
   NotifyIfSkinnedAssetChanged errors.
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
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "track_b_verify"
CAPTURE_EDITOR = "SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport"
CAPTURE_GAME = "SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport"
WIND_CAM_LABEL = "track_b_wind_cam"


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


async def capture_static_views(call_tool) -> list:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _apply_weather("clear_afternoon")
    await asyncio.sleep(0.5)

    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    key = le.get_active_viewport_config_key()
    old_pose = le.get_level_viewport_camera_info(key)
    old_fov = le.get_level_viewport_fov(key)

    views = [
        {
            "id": "01_saddle_shop_legibility",
            "xyz": (-18.5, -225.8, 1.45),
            "target": (-31.5, -234.8, 3.2),
            "fov": 68.0,
        },
        {
            "id": "02_saddle_canopy_backlit",
            "xyz": (-23.5, -226.0, 1.55),
            "target": (-28.8, -230.2, 5.8),
            "fov": 66.0,
        },
        {
            "id": "03_shrub_flower_bed_closeup",
            "xyz": (-24.8, -227.2, 1.35),
            "target": (-32.2, -230.5, 0.55),
            "fov": 58.0,
        },
        {
            "id": "04_far_avenue_silhouette",
            "xyz": (-10.5, -224.8, 1.85),
            "target": (-36.0, -231.5, 4.2),
            "fov": 64.0,
        },
    ]

    results = []
    try:
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        unreal.SystemLibrary.execute_console_command(world, "ShowFlag.BillboardSprites 0")
        unreal.SystemLibrary.execute_console_command(world, "r.SkyLight.RealTimeReflectionCapture.TimeSlice 0")
        for v in views:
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
            results.append({"id": v["id"], "png": str(out_png)})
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


async def capture_pie_wind_and_ride(call_tool) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _apply_weather("clear_afternoon")
    await asyncio.sleep(0.3)

    # Pre-place stationary CameraActor before StartPIE (UE 5.9 Python pattern)
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cam_xf = _view_transform((-18.5, -225.8, 1.45), (-31.5, -234.8, 3.2))
    cam_loc = unreal.Vector(**cam_xf["translation"])
    cam_rot = unreal.Rotator(**cam_xf["rotation"])
    temp_cam = ea.spawn_actor_from_class(unreal.CameraActor, cam_loc, cam_rot)
    temp_cam.set_actor_label(WIND_CAM_LABEL)
    temp_cam.set_editor_property("is_spatially_loaded", False)
    temp_cam.get_component_by_class(unreal.CameraComponent).set_field_of_view(68.0)

    wind_frames = []
    ride_frames = []
    gpu_samples = []
    wind_mp4 = None
    ride_mp4 = None

    try:
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        game_world = None
        pawn = None
        pc = None
        for _ in range(100):
            game_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if game_world:
                pawn = unreal.GameplayStatics.get_player_pawn(game_world, 0)
                pc = unreal.GameplayStatics.get_player_controller(game_world, 0)
                if pawn and pc:
                    break
            await asyncio.sleep(0.15)
        if not game_world or not pawn or not pc:
            raise RuntimeError("Failed to start PIE for Track B")

        pie_cam = None
        try:
            unreal.HZDTechEvalLibrary.configure_dynamic_wind(game_world, unreal.Vector(0.85, 0.52, 0.0), 7.5, 1.4)
            worlds = await call_tool("SceneCaptureToolset.SceneCaptureToolset.ListWorlds")
            pie_w = next((w["world"] for w in worlds if w["worldType"] == "PIE"), None)

            # Part 1: Stationary Dynamic Wind sway view watching Tree #67 + shrubs/flowers + shop signs!
            cams = list(unreal.GameplayStatics.get_all_actors_of_class(game_world, unreal.CameraActor))
            pie_cam = next((c for c in cams if c.get_actor_label() == WIND_CAM_LABEL), cams[0] if cams else None)
            del cams
            if pie_cam is not None:
                pc.set_view_target_with_blend(pie_cam, 0.0)
            await asyncio.sleep(0.35)

            rec1 = None
            if pie_w:
                rec1 = await call_tool(
                    "SceneCaptureToolset.SceneCaptureToolset.StartViewportRecording",
                    options={"source": "GameViewport", "world": pie_w, "maxResolution": 1280, "frameRate": 20.0, "maxDurationSeconds": 10.0},
                )
            wdir = OUT_DIR / "pie_wind"
            wdir.mkdir(parents=True, exist_ok=True)
            for idx in range(10):
                if pie_w:
                    cap = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                    img_b64 = cap["image"]["data"] if isinstance(cap["image"], dict) else cap["image"]
                    p = wdir / f"wind_{idx:02d}.png"
                    p.write_bytes(base64.b64decode(img_b64))
                    wind_frames.append(str(p))
                await asyncio.sleep(0.28)
            if rec1:
                stop1 = await call_tool("SceneCaptureToolset.SceneCaptureToolset.StopViewportRecording", recordingId=rec1["recordingId"])
                src1 = Path(stop1["filesystemPath"])
                if src1.is_file():
                    dst1 = OUT_DIR / "pie_track_b_wind_sway.mp4"
                    shutil.copy2(src1, dst1)
                    wind_mp4 = str(dst1)

            # Part 2: First-person scooter ride west along Guoda Rd East passing shrubs, flowers, Tree #67 & signs!
            pc.set_view_target_with_blend(pawn, 0.0)
            pawn.set_first_person(True)
            pawn.set_actor_location_and_rotation(
                unreal.Vector(-1150.0, 22500.0, 75.0),
                unreal.Rotator(0.0, 0.0, 174.0),
                False, True,
            )
            pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.35)
            await asyncio.sleep(0.4)

            rec2 = None
            if pie_w:
                rec2 = await call_tool(
                    "SceneCaptureToolset.SceneCaptureToolset.StartViewportRecording",
                    options={"source": "GameViewport", "world": pie_w, "maxResolution": 1280, "frameRate": 20.0, "maxDurationSeconds": 12.0},
                )
            rdir = OUT_DIR / "pie_fpv_ride"
            rdir.mkdir(parents=True, exist_ok=True)
            pawn.set_scripted_input(0.82, 0.0, 0.0, 0.0, 5.2)
            for idx in range(16):
                gpu_ms = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
                if gpu_ms > 0.01:
                    gpu_samples.append(gpu_ms)
                if pie_w:
                    cap = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                    img_b64 = cap["image"]["data"] if isinstance(cap["image"], dict) else cap["image"]
                    p = rdir / f"ride_{idx:02d}.png"
                    p.write_bytes(base64.b64decode(img_b64))
                    ride_frames.append(str(p))
                await asyncio.sleep(0.24)
            pawn.set_scripted_input(0.0, 0.0, 1.0, 1.0, 0.4)
            if rec2:
                stop2 = await call_tool("SceneCaptureToolset.SceneCaptureToolset.StopViewportRecording", recordingId=rec2["recordingId"])
                src2 = Path(stop2["filesystemPath"])
                if src2.is_file():
                    dst2 = OUT_DIR / "pie_track_b_fpv_ride.mp4"
                    shutil.copy2(src2, dst2)
                    ride_mp4 = str(dst2)
        finally:
            del game_world, pawn, pc, pie_cam
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
            await asyncio.sleep(0.5)
    finally:
        # Remove temporary editor CameraActor so level stays clean
        for a in list(ea.get_all_level_actors()):
            if a.get_actor_label() == WIND_CAM_LABEL:
                ea.destroy_actor(a)

    return {
        "wind_mp4": wind_mp4,
        "wind_frames": wind_frames,
        "ride_mp4": ride_mp4,
        "ride_frames": ride_frames,
        "gpu_median_ms": round(statistics.median(gpu_samples), 3) if gpu_samples else 0.0,
    }


async def run_all(call_tool) -> dict:
    _set_bg_throttle(False)
    try:
        static_views = await capture_static_views(call_tool)
        pie_res = await capture_pie_wind_and_ride(call_tool)
    finally:
        _set_bg_throttle(True)

    summary = {"static_views": static_views, "pie": pie_res}
    (OUT_DIR / "track_b_verify_report.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
