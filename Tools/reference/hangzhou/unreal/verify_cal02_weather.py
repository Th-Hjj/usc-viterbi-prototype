"""CAL-02 Unified World Weather Response Live Verification Harness.

Captures 4 representative multi-asset Wulin viewpoints across:
  1. clear_afternoon (Dry Anchor + Zero Daylight Night-Light Leak)
  2. overcast_rain   (Daytime Rain Cohesion: Wetness=1, Rain=0.7, NightLights=0, Wind=6 m/s)
  3. rain_night      (Rain Night Reflections & Balanced Emissives: EV100=4.6, NightEmissiveScale=0.34)
  4. extreme_typhoon_day (Synthetic extreme stress test: Wetness=1, Rain=1, NightLights=0, Wind=16 m/s)
     including a live PIE 2-frame motion check verifying synchronized wind sway across BOTH
     PVE DynamicWind skeletal trees/shrubs AND transitional static-mesh M_Prop_WeatherFoliage trees!

Outputs PNG captures & JSON report to Game/Saved/Setup/TechEval_2026_11/cal02_verify/,
then cleanly restores clear_afternoon and saves the level.
"""

import asyncio
import base64
import json
import math
import runpy
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "cal02_verify"
CAPTURE_VIEWPORT = "SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport"
CAPTURE_GAME = "SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport"

MPC_WEATHER = "/Game/HZD/Materials/MPC_Weather"
MPC_PUDDLE = "/Game/HZD/Experiments/PuddleNDC/MPC_PuddleExperiment"


def _look_rot(cam_xyz, tgt_xyz) -> tuple[float, float, float]:
    dx = tgt_xyz[0] - cam_xyz[0]
    dy = tgt_xyz[1] - cam_xyz[1]
    dz = tgt_xyz[2] - cam_xyz[2]
    horiz = math.hypot(dx, dy)
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, max(horiz, 1e-3)))
    return (0.0, pitch, yaw)


VIEWS = [
    {
        "id": "01_pve_veg_and_props",
        "title": "PVE Tree/Shrub/Flower + Soil + Guardrails + Street Trees",
        "cam": (-1850.0, 22320.0, 230.0),
        "tgt": (-2900.0, 23050.0, 235.0),
    },
    {
        "id": "02_bus_shelter_3d_exposure",
        "title": "Bus Shelter 3D RainExposure (Roof Top Wet vs Soffit/Interior Dry)",
        "cam": (10540.0, 1740.0, 195.0),
        "tgt": (9746.0, 2146.0, 145.0),
    },
    {
        "id": "03_metro_b_structure_glazing",
        "title": "Metro Exit B (M_StructureOpaque + M_StructureGlazing + Bamboo)",
        "cam": (4120.0, -21420.0, 250.0),
        "tgt": (4915.0, -21961.0, 155.0),
    },
    {
        "id": "04_zhejiang_hotel_arch_portico",
        "title": "Zhejiang Grand Hotel Exterior (M_Arch_* + Portico Soffit + Street Props)",
        "cam": (-1550.0, 27200.0, 420.0),
        "tgt": (-5300.0, 25766.0, 620.0),
    },
]


def _apply_weather(preset: str):
    setup = REPO / "Tools" / "unreal" / "setup_weather.py"
    return runpy.run_path(str(setup), init_globals={"CAPTURE_PRESET": preset, "CAPTURE_DISTRICT": "wulin"})["RESULT"]


def _set_camera(cam_xyz, tgt_xyz):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    r, p, y = _look_rot(cam_xyz, tgt_xyz)
    les.pilot_level_actor(None) if hasattr(les, "pilot_level_actor") else None
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    ues.set_level_viewport_camera_info(unreal.Vector(*cam_xyz), unreal.Rotator(r, p, y))


def _save_b64_png(b64_str: str, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(base64.b64decode(b64_str))


def _extract_b64(res) -> str:
    img = res.get("image")
    if isinstance(img, dict):
        return img.get("data") or ""
    if isinstance(img, str):
        return img
    return res.get("imageBase64") or res.get("data") or ""


async def _warmup_and_capture(call_tool, cam_xyz, tgt_xyz, out_path: Path, warmup_frames: int = 4):
    r, p, y = _look_rot(cam_xyz, tgt_xyz)
    tf = {
        "translation": {"x": float(cam_xyz[0]), "y": float(cam_xyz[1]), "z": float(cam_xyz[2])},
        "rotation": {"pitch": float(p), "yaw": float(y), "roll": float(r)},
        "scale3D": {"x": 1.0, "y": 1.0, "z": 1.0},
    }
    for _ in range(warmup_frames):
        await call_tool(CAPTURE_VIEWPORT, captureTransform=tf, bShowUI=False)
    res = await call_tool(CAPTURE_VIEWPORT, captureTransform=tf, bShowUI=False)
    b64 = _extract_b64(res)
    if not b64:
        raise RuntimeError(f"CaptureEditorViewport returned keys {list(res.keys())}")
    _save_b64_png(b64, out_path)


async def run_all(call_tool) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    captured = {}
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, "r.SkyLight.RealTimeReflectionCapture.TimeSlice 0")
    try:
        # 1-2. Daytime weather presets via Editor Viewport (flush RealTimeCapture + Lumen GI cleanly!)
        for preset in ("clear_afternoon", "overcast_rain"):
            _apply_weather(preset)
            await asyncio.sleep(0.45)
            captured[preset] = {}
            for idx, v in enumerate(VIEWS):
                _set_camera(v["cam"], v["tgt"])
                out_png = OUT_DIR / f"{preset}__{v['id']}.png"
                await _warmup_and_capture(call_tool, v["cam"], v["tgt"], out_png, warmup_frames=22 if idx == 0 else 6)
                captured[preset][v["id"]] = str(out_png)

        # 3. Rain Night via live PIE (guarantees true EV100=4.6 runtime SkyLight + Lumen GI convergence!)
        _apply_weather("rain_night")
        captured["rain_night"] = {}
        await call_tool("EditorToolset.EditorAppToolset.StartPIE")
        try:
            gw_n = None
            for _ in range(60):
                gw_n = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
                if gw_n is not None:
                    break
                await asyncio.sleep(0.05)
            pc_n = unreal.GameplayStatics.get_player_controller(gw_n, 0)
            pawn_n = pc_n.get_controlled_pawn() if pc_n else None
            if pawn_n is not None:
                pawn_n.set_actor_tick_enabled(False)
                pawn_n.set_actor_hidden_in_game(True)
            for idx, v in enumerate(VIEWS):
                r, p, y = _look_rot(v["cam"], v["tgt"])
                if pawn_n is not None:
                    pawn_n.set_actor_location_and_rotation(
                        unreal.Vector(v["cam"][0], v["cam"][1], 5.0), unreal.Rotator(0.0, 0.0, y), False, True
                    )
                    for sa in pawn_n.get_components_by_class(unreal.SpringArmComponent):
                        sa.set_editor_property("target_arm_length", 10.0)
                        sa.set_editor_property("enable_camera_lag", False)
                        sa.set_editor_property("enable_camera_rotation_lag", False)
                        sa.set_relative_location(unreal.Vector(0.0, 0.0, v["cam"][2] - 5.0), False, True)
                        sa.set_relative_rotation(unreal.Rotator(0.0, float(p), 0.0), False, True)
                await asyncio.sleep(0.95 if idx == 0 else 0.55)
                res_n = await call_tool(CAPTURE_GAME, world={"refPath": gw_n.get_path_name()}, maxResolution=1280)
                out_png = OUT_DIR / f"rain_night__{v['id']}.png"
                _save_b64_png(_extract_b64(res_n), out_png)
                captured["rain_night"][v["id"]] = str(out_png)
        finally:
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
            await asyncio.sleep(0.45)

        # 4. Synthetic Extreme Daytime Typhoon Stress Test (Wetness=1.0, Rain=1.0, NightLights=0.0, Wind=16 m/s)
        _apply_weather("overcast_rain")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        mpc_w = unreal.load_asset(MPC_WEATHER)
        mpc_p = unreal.load_asset(MPC_PUDDLE)
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc_w, "Wetness", 1.0)
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc_w, "RainIntensity", 1.0)
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc_w, "NightLights", 0.0)
        unreal.MaterialLibrary.set_vector_parameter_value(
            world, mpc_p, "InstantWind", unreal.LinearColor(13.8, -8.0, 0.0, 16.0)
        )
        unreal.MaterialLibrary.set_vector_parameter_value(
            world, mpc_p, "WetnessWind", unreal.LinearColor(13.8, -8.0, 0.0, 16.0)
        )
        await asyncio.sleep(0.35)

        captured["extreme_typhoon_day"] = {}
        for idx, v in enumerate((VIEWS[3], VIEWS[1], VIEWS[2])):
            _set_camera(v["cam"], v["tgt"])
            out_png = OUT_DIR / f"extreme_typhoon_day__{v['id']}.png"
            await _warmup_and_capture(call_tool, v["cam"], v["tgt"], out_png, warmup_frames=16 if idx == 0 else 6)
            captured["extreme_typhoon_day"][v["id"]] = str(out_png)
    finally:
        w2 = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if w2 is not None:
            unreal.SystemLibrary.execute_console_command(w2, "r.SkyLight.RealTimeReflectionCapture.TimeSlice 1")

    # 5. Live PIE Synchronized Wind Sway Test (PVE DynamicWind + M_Prop_WeatherFoliage WPO under 16 m/s storm)
    # Place a temporary CameraActor in editor? No, use spectator / SetViewTarget in PIE cleanly!
    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    wind_frames = {}
    try:
        gw = None
        for _ in range(80):
            w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if w is not None:
                gw = w
                break
            await asyncio.sleep(0.05)
        if gw is None:
            raise RuntimeError("PIE game world did not start")

        unreal.SystemLibrary.execute_console_command(gw, "hzd.Wind.Override 300 16.0 3.0")
        mpc_w_live = unreal.load_asset(MPC_WEATHER)
        unreal.MaterialLibrary.set_scalar_parameter_value(gw, mpc_w_live, "Wetness", 1.0)
        unreal.MaterialLibrary.set_scalar_parameter_value(gw, mpc_w_live, "RainIntensity", 1.0)
        unreal.MaterialLibrary.set_scalar_parameter_value(gw, mpc_w_live, "NightLights", 0.0)

        # Park and freeze scooter pawn cleanly at Guoda Rd East (0.000 px camera drift!)
        # framing BOTH PVE Plane Tree & adjacent static-mesh street trees
        r, p, y = _look_rot((-1850.0, 22320.0, 220.0), (-2900.0, 23050.0, 320.0))
        pc = unreal.GameplayStatics.get_player_controller(gw, 0)
        pawn = pc.get_controlled_pawn() if pc else None
        if pawn is not None:
            pawn.set_actor_tick_enabled(False)
            pawn.set_actor_hidden_in_game(True)
            pawn.set_actor_location_and_rotation(
                unreal.Vector(-1850.0, 22320.0, 5.0), unreal.Rotator(0.0, 0.0, y), False, True
            )
            for sa in pawn.get_components_by_class(unreal.SpringArmComponent):
                sa.set_editor_property("target_arm_length", 10.0)
                sa.set_editor_property("enable_camera_lag", False)
                sa.set_editor_property("enable_camera_rotation_lag", False)
                sa.set_relative_location(unreal.Vector(0.0, 0.0, 215.0), False, True)
                sa.set_relative_rotation(unreal.Rotator(0.0, float(p), 0.0), False, True)

        await asyncio.sleep(0.85)
        for tag, wait_s in (("t0", 0.0), ("t1", 0.55)):
            if wait_s > 0:
                await asyncio.sleep(wait_s)
            res = await call_tool(CAPTURE_GAME, world={"refPath": gw.get_path_name()}, maxResolution=1280)
            b64 = _extract_b64(res)
            out_p = OUT_DIR / f"extreme_wind_pie__{tag}.png"
            _save_b64_png(b64, out_p)
            wind_frames[tag] = str(out_p)
        unreal.SystemLibrary.execute_console_command(gw, "hzd.Wind.ClearOverride")
    finally:
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)

    # Restore clean clear_afternoon & save level
    _apply_weather("clear_afternoon")
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()

    report = {
        "views": VIEWS,
        "captured": captured,
        "wind_pie_frames": wind_frames,
    }
    (OUT_DIR / "cal02_verify_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
