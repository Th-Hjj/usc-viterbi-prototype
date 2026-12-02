"""Quick flicker measurement in PIE: the camera creeps sideways a few centimetres per frame and the frames are
compared afterwards. Far slower than riding, so anything that changes a lot between two frames is flicker.

    import sys; sys.path.insert(0, r"E:/USCViterbi/Tools/unreal")
    import importlib, far_card_shots as fcs, flicker_probe as fp; importlib.reload(fp)
    v = fcs.views_for("props_lm_guoda_city_plaza", distances=(150.0,), height_m=40)   # before PIE starts
    await fp.run(call_tool, "guoda", v["obl50_150"], "base", stop_pie=False)
    await fp.run(call_tool, "guoda", v["obl50_150"], "geo", min_pixels=0.05, stop_pie=False)
    await fp.run(call_tool, "guoda", v["obl50_150"], "norefl", commands=["r.Lumen.Reflections.Allow 0"],
                 undo=["r.Lumen.Reflections.Allow 1"])

Frames go to Game/Saved/Flicker/<label>/<condition>_<k>.png; then, outside the editor:

    uv run --with pillow --with numpy python Tools/flicker_compare.py Game/Saved/Flicker/<label>

Rain streaks are switched off for the run (they are moving content, not flicker).
"""
import asyncio
import base64
import math
from pathlib import Path

import unreal

OUT = Path(__file__).resolve().parents[2] / "Game" / "Saved" / "Flicker"
MPC_SHARED = "/Game/USC/Weather/MPC_WindRain"
STEP_CM = 3.0


async def run(call_tool, label, view, condition, preset="rain_night", min_pixels=1.5, commands=(), undo=(),
              frames=10, settle=None, stop_pie=True, fov=82.0, step_cm=STEP_CM):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    fresh = not les.is_in_play_in_editor()
    if fresh:
        les.editor_request_begin_play()
        for _ in range(150):
            await asyncio.sleep(0.2)
            if les.is_in_play_in_editor():
                break
        await asyncio.sleep(6.0)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    pc = unreal.GameplayStatics.get_player_controller(world, 0)
    director = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.USCWeatherDirector)[0]
    director.set_dynamic_time_of_day_enabled(False)
    director.set_wind_override(205.0, 0.0, 0.0)
    director.apply_preset_immediate(preset)
    run_cmd = lambda c: unreal.SystemLibrary.execute_console_command(world, c, pc)
    run_cmd("usc.Rain.Density 0")
    mpc = unreal.load_asset(MPC_SHARED)
    unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "FarCardMinPixels", float(min_pixels))
    cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    if not cams:
        run_cmd("summon CameraActor")
        await asyncio.sleep(0.5)
        cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    cam = cams[-1]
    cam.camera_component.set_field_of_view(fov)
    cam.camera_component.set_constraint_aspect_ratio(False)
    pc.set_view_target_with_blend(cam, 0.0)
    pos, target = view
    dx, dy, dz = (target[i] - pos[i] for i in range(3))
    pitch, yaw = math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx))
    right = (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)))
    cam.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False)
    cam.set_actor_location(unreal.Vector(*pos), False, False)
    for c in commands:
        run_cmd(c)
    out = OUT / label
    out.mkdir(parents=True, exist_ok=True)
    try:
        await asyncio.sleep(settle if settle is not None else (25.0 if fresh else 4.0))
        for k in range(frames):
            cam.set_actor_location(unreal.Vector(pos[0] + right[0] * step_cm * k, pos[1] + right[1] * step_cm * k, pos[2]), False, False)
            await asyncio.sleep(0.3)
            res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport", world=world, maxResolution=4096)
            (out / f"{condition}_{k}.png").write_bytes(base64.b64decode(res["image"]["data"]))
    finally:
        for c in undo:
            run_cmd(c)
        unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "FarCardMinPixels", 1.5)
        if stop_pie:
            run_cmd("usc.Rain.ClearDensity")
            director.clear_wind_override()
            les.editor_request_end_play()
    return str(out)
