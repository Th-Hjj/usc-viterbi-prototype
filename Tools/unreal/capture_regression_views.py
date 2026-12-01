"""Fixed near-view stills for visual regression. Run before and after any material, lighting or post change.

The stills cover the four kinds of picture a change can break: generic buildings, landmarks, ground, night.
They are taken in PIE at the size of the PIE viewport, so the editor window must be visible.

Usage, inside the editor's execute_python tool (it provides call_tool):

    import sys; sys.path.insert(0, r"E:/USCViterbi/Tools/unreal")
    import importlib, capture_regression_views as crv; importlib.reload(crv)
    await crv.run(call_tool, "before")          # writes Game/Saved/Setup/VisualRegression/before/*.png

Compare two labels outside the editor:

    uv run --with pillow --with numpy python Tools/compare_regression_views.py before after
"""
import asyncio
import base64
from pathlib import Path

import unreal

OUT = Path(__file__).resolve().parents[2] / "Game" / "Saved" / "Setup" / "VisualRegression"
FOV = 82.0

# name: ((x, y, z) cm, (pitch, yaw) deg)
VIEWS = {
    "generic_office_a": ((-38000.0, -23000.0, 200.0), (4.0, -40.0)),
    "generic_office_b": ((-36500.0, -23000.0, 200.0), (4.0, -15.0)),
    "tower_a_wall_near": ((-10340.0, -1770.0, 511.0), (8.9, -137.0)),
    "tower_a_wall_far": ((-7419.0, 954.0, 511.0), (8.9, -137.0)),
    "zhejiang_hotel_east": ((300.0, 25800.0, 300.0), (12.0, 180.0)),
    "zhejiang_hotel_far": ((5200.0, 25800.0, 600.0), (12.0, 180.0)),
    "yanan_road_north": ((800.0, 17500.0, 200.0), (-3.0, -90.0)),
    "ground_shadows": ((800.0, 20000.0, 150.0), (-12.0, -90.0)),
}
# Every view is taken under each of these presets.
PRESETS = ("clear_afternoon", "golden_hour", "overcast_rain", "rain_night")
SETTLE_PRESET_S = 15.0  # auto exposure needs this long after a day-to-night switch
SETTLE_VIEW_S = 2.5


async def _ensure_pie():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.is_in_play_in_editor():
        les.editor_request_begin_play()
        for _ in range(150):
            await asyncio.sleep(0.2)
            if les.is_in_play_in_editor():
                break
        await asyncio.sleep(6.0)
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


async def run(call_tool, label, views=None, presets=None, stop_pie=True):
    world = await _ensure_pie()
    pc = unreal.GameplayStatics.get_player_controller(world, 0)
    director = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.USCWeatherDirector)[0]
    director.set_dynamic_time_of_day_enabled(False)
    director.set_wind_override(205.0, 0.0, 0.0)
    cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    if not cams:
        unreal.SystemLibrary.execute_console_command(world, "summon CameraActor", pc)
        await asyncio.sleep(0.5)
        cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    cam = cams[-1]
    cam.camera_component.set_field_of_view(FOV)
    cam.camera_component.set_constraint_aspect_ratio(False)
    pc.set_view_target_with_blend(cam, 0.0)
    out = OUT / label
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for preset in presets or PRESETS:
        director.apply_preset_immediate(preset)
        await asyncio.sleep(SETTLE_PRESET_S)
        for name, (loc, rot) in (views or VIEWS).items():
            cam.set_actor_location(unreal.Vector(*loc), False, False)
            cam.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=rot[0], yaw=rot[1]), False)
            await asyncio.sleep(SETTLE_VIEW_S)
            res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport",
                                  world=world, maxResolution=4096)
            path = out / f"{preset}__{name}.png"
            path.write_bytes(base64.b64decode(res["image"]["data"]))
            written.append(f"{path.name} {res['width']}x{res['height']}")
    director.clear_wind_override()
    if stop_pie:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
    return written
