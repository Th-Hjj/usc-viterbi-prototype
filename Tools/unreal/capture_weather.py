"""Apply a weather preset and capture the fixed review views of the blockout level.

Run through MCP execute_python, one preset per call (a call times out after about a minute):

    import runpy
    tool = runpy.run_path(r"<repo>/Tools/unreal/capture_weather.py")
    result = await tool["main"](call_tool, "dusk")

Images go to Game/Saved/Setup/N-weather-<preset>-<view>.png. The level is left
on the captured preset and saved, exactly as setup_weather.py leaves it.

Views are in project local metres (x east, y north, z up) with a compass
heading and a pitch, so they stay meaningful when the level is rebuilt.
"""

import asyncio
import base64
import os
import runpy
from pathlib import Path

import unreal

VIEWS = {
    "plaza": {"xyz": (0.0, -62.0, 2.2), "heading_deg": 0.0, "pitch_deg": 6.0},
    "street": {"xyz": (-97.8, -48.0, 1.4), "heading_deg": 358.0, "pitch_deg": 4.0},
    "aerial": {"xyz": (250.0, -300.0, 180.0), "heading_deg": 320.0, "pitch_deg": -24.0},
    # Not on the contact sheet: for checking road layout and markings.
    "junction": {"xyz": (52.0, -52.0, 26.0), "heading_deg": 232.0, "pitch_deg": -28.0},
    "avenue": {"xyz": (-75.0, -99.0, 1.5), "heading_deg": 88.0, "pitch_deg": 3.0},
}
SETTLE_SECONDS = 1.0
WARM_UP_FRAMES = 80
TIME_SLICE_CVAR = "r.SkyLight.RealTimeReflectionCapture.TimeSlice"


async def main(call_tool, preset, views=None):
    os.environ["USC_WEATHER"] = preset
    try:
        applied = runpy.run_path(str(Path(__file__).parent / "setup_weather.py"), run_name="__main__")["RESULT"]
    finally:
        os.environ.pop("USC_WEATHER", None)
    await asyncio.sleep(SETTLE_SECONDS)
    # The sky light normally refreshes its capture a slice per frame. Frames requested one at a
    # time from a background editor viewport do not carry that progress, so the capture would stay
    # on the previous weather; refresh it whole each frame while capturing.
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, TIME_SLICE_CVAR + " 0")
    del world
    out_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Setup"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for name in views or VIEWS:
        view = VIEWS[name]
        x, y, z = view["xyz"]
        transform = {
            "translation": {"x": 100.0 * x, "y": -100.0 * y, "z": 100.0 * z},
            "rotation": {"pitch": view["pitch_deg"], "yaw": view["heading_deg"] - 90.0, "roll": 0.0},
            "scale3D": {"x": 1.0, "y": 1.0, "z": 1.0},
        }
        # An editor viewport in the background only renders when asked to. The real-time sky capture
        # and Lumen spread their update over many frames, so render enough frames for the new
        # lighting to arrive before keeping one. The first view after a preset change needs the most.
        for _ in range(WARM_UP_FRAMES if not files else 4):
            await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport", captureTransform=transform)
        result = await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport", captureTransform=transform)
        path = out_dir / f"N-weather-{preset}-{name}.png"
        path.write_bytes(base64.b64decode(result["image"]["data"]))
        files.append(str(path))
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    unreal.SystemLibrary.execute_console_command(world, TIME_SLICE_CVAR + " 1")
    del world
    return {"applied": applied, "files": files}
