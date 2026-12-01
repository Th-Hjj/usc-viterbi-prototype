"""PIE stills for checking far cards (Tools/unreal/far_cards.py): same camera, several FarCardMinPixels values.

0.05 keeps the real parts everywhere, 50 shows the baked cards everywhere, 1.5 is what the game uses. The three
should look alike; where they do not, the card is wrong there.

    import sys; sys.path.insert(0, r"E:/USCViterbi/Tools/unreal")
    import importlib, far_card_shots as fcs; importlib.reload(fcs)
    await fcs.by_min_pixels(call_tool, "check", ["front_050", "obl50_100"], [0.05, 1.5, 50])
    await fcs.by_min_pixels(call_tool, "night", ["front_110"], [1.5], preset="rain_night", settle=30.0, stop_pie=False)

Stills go to Game/Saved/FarCards/shots/<label>/. Night needs a long first settle: start PIE with one throwaway
shot as in the second line, then take the real ones (Lumen keeps daylight for a while).
The named positions (front_050, obl50_100, ...) are those of the Zhejiang Grand Hotel tower. For any other building:

    v = fcs.views_for("props_lm_hangzhou_tower_a")                  # before PIE starts
    await fcs.by_min_pixels(call_tool, "tower_a", list(v)[:2], [0.05, 1.5, 50], views=v, stop_pie=False)
    await fcs.by_min_pixels(call_tool, "tower_a", list(v)[2:], [0.05, 1.5, 50], views=v, settle=3.0)
(two calls: four views at three values take longer than one tool call may last)
"""
import asyncio
import base64
import json
import math
from pathlib import Path

import unreal

OUT = Path(__file__).resolve().parents[2] / "Game" / "Saved" / "FarCards" / "shots"
TARGET = (-2895.0, 25766.0, 5600.0)  # middle of the curved east front
# name: camera position in cm; the camera always looks at TARGET
VIEWS = {
    "front_060": (3100.0, 25766.0, 2200.0),
    "front_110": (8100.0, 25766.0, 400.0),
    "front_230": (20100.0, 25766.0, 4500.0),
    "oblique_100": (1500.0, 17000.0, 300.0),
    "oblique_190": (2500.0, 8000.0, 300.0),
}


AB_TARGET = (-2895.0, 25766.0, 4500.0)


def ab_positions():
    """Camera positions at several ground distances from the tower front: straight on and 50 degrees off."""
    out = {}
    for d in (35, 50, 70, 100, 150):
        out[f"front_{d:03d}"] = (AB_TARGET[0] + d * 100.0, AB_TARGET[1], 1500.0)
        out[f"obl50_{d:03d}"] = (AB_TARGET[0] + d * 100.0 * math.cos(math.radians(50)),
                                 AB_TARGET[1] - d * 100.0 * math.sin(math.radians(50)), 1500.0)
    return out


MPC_SHARED = "/Game/USC/Weather/MPC_WindRain"


def views_for(actor_label, distances=(60.0, 120.0), height_m=None):
    """Camera positions for any building that has far cards: straight at its largest carded wall and 50 degrees
    off, from each distance (metres). The camera is level with the middle of that wall unless height_m (above the
    actor's base) says otherwise: at street height a neighbour is usually in the way, or the camera ends up
    inside one. Call before PIE starts. Returns {name: (position, target)} to pass to by_min_pixels as `views`."""
    import far_cards as fc
    actor, comp, source, nm = fc._context(actor_label)
    a = json.loads((nm["work"] / "analysis.json").read_text())
    r = max(a["regions"], key=lambda r: (r["rect"][2] - r["rect"][0]) * (r["rect"][3] - r["rect"][1]))
    cu, cv = (r["rect"][0] + r["rect"][2]) / 2, (r["rect"][1] + r["rect"][3]) / 2
    local = [r["origin"][k] + r["u"][k] * cu + r["v"][k] * cv for k in range(3)]
    t = comp.get_instance_transform(0, world_space=True) if hasattr(actor, "instances") else actor.get_actor_transform()
    centre = t.transform_location(unreal.Vector(*local))
    normal = unreal.MathLibrary.transform_direction(t, unreal.Vector(*r["n"]))
    base = math.degrees(math.atan2(normal.y, normal.x))
    out = {}
    for d in distances:
        for name, off in (("front", 0.0), ("obl50", 50.0)):
            yaw = math.radians(base + off)
            z = centre.z if height_m is None else t.translation.z + height_m * 100.0
            out[f"{name}_{int(d):03d}"] = ((centre.x + math.cos(yaw) * d * 100.0, centre.y + math.sin(yaw) * d * 100.0, z),
                                           (centre.x, centre.y, centre.z))
    return out


async def by_min_pixels(call_tool, label, names, values, preset="clear_afternoon", settle=12.0, stop_pie=True, frames=1, views=None):
    """Same camera, FarCardMinPixels set to each value in turn. 0.05 keeps the real parts everywhere,
    50 shows the baked cards everywhere, and the value in between is what the game uses."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.is_in_play_in_editor():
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
    mpc = unreal.load_asset(MPC_SHARED)
    cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    if not cams:
        unreal.SystemLibrary.execute_console_command(world, "summon CameraActor", pc)
        await asyncio.sleep(0.5)
        cams = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.CameraActor)
    cam = cams[-1]
    cam.camera_component.set_field_of_view(82.0)
    cam.camera_component.set_constraint_aspect_ratio(False)
    pc.set_view_target_with_blend(cam, 0.0)
    out = OUT / label
    out.mkdir(parents=True, exist_ok=True)
    positions = dict(ab_positions(), **VIEWS)
    first = True
    for name in names or list(views):
        if views and name in views:
            pos, target = views[name]
        else:
            pos, target = positions[name], (TARGET if name in VIEWS else AB_TARGET)
        dx, dy, dz = (target[i] - pos[i] for i in range(3))
        pitch, yaw = math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx))
        right = (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)))
        cam.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False)
        for value in values:
            unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "FarCardMinPixels", float(value))
            for k in range(frames):
                cam.set_actor_location(unreal.Vector(pos[0] + right[0] * 15.0 * k, pos[1] + right[1] * 15.0 * k, pos[2]), False, False)
                await asyncio.sleep((settle if first else 2.5) if k == 0 else 0.35)
                first = False
                res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureGameViewport", world=world, maxResolution=4096)
                (out / f"{preset}__{name}_mp{value}_{k}.png").write_bytes(base64.b64decode(res["image"]["data"]))
    unreal.MaterialLibrary.set_scalar_parameter_value(world, mpc, "FarCardMinPixels", 1.5)
    director.clear_wind_override()
    if stop_pie:
        les.editor_request_end_play()
    return str(out)
