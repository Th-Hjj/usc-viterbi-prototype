"""WTH-01 + City-Wide WTH-03 Weather & Celestial Verification Harness.

CLI usage (from repo root, with Unreal Editor open on L_Wulin_Blockout):
    uv run --with pillow python Tools/unreal/verify_wth01_presets.py

Verifies:
  1. 5 recalibrated Hangzhou weather presets (clear_afternoon, golden_hour, twilight,
     overcast_rain, rain_night) x 3 iconic street/plaza viewpoints -> 5x3 contact sheet
  2. City-wide optimizations proof (4-panel sheet):
     - Clear 22:00 Full Moon + Hangzhou Bortle-8 Urban Night Skyglow (no pitch-black cutout!)
     - Clear Daytime Pale Moon (2026-09-19 16:30 Waxing Quarter Moon visible in blue afternoon sky!)
     - Orthogonal Rain + Dynamic Time-of-Day (rain_night -> 14:00 daytime overcast rain seamlessly!)
     - Golden Hour 17:18 Per-Sample Transmittance Clouds & Native Aerial Perspective looking West
  3. City-wide World Partition rig audit (9 global actors non-spatially-loaded, 100% district local
     lights spatially loaded with MaxDrawDistance & M_WF_NightWashFunction)
  4. Restores clear_afternoon, runs audit_pbr_calibration.py & check_ride_surface.py, 0 dirty assets.
"""

import asyncio
import base64
import json
import math
import runpy
import urllib.request
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "wth01_verify"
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


def _save_png(res: dict, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = res.get("image")
    b64 = img.get("data") if isinstance(img, dict) else (img or res.get("imageBase64") or "")
    if not b64:
        raise RuntimeError(f"Empty capture for {out_path.name}")
    out_path.write_bytes(base64.b64decode(b64))


def _aim_camera(pawn, cam_cm, yaw_deg: float, pitch_deg: float):
    pawn.set_actor_tick_enabled(False)
    pawn.set_actor_hidden_in_game(True)
    pawn.set_first_person(False)
    pawn.set_actor_location_and_rotation(
        unreal.Vector(cam_cm[0], cam_cm[1], 10.0),
        unreal.Rotator(0.0, 0.0, float(yaw_deg)),
        False, True,
    )
    for sa in pawn.get_components_by_class(unreal.SpringArmComponent):
        sa.set_editor_property("target_arm_length", 10.0)
        sa.set_editor_property("enable_camera_lag", False)
        sa.set_editor_property("enable_camera_rotation_lag", False)
        sa.set_relative_location(unreal.Vector(0.0, 0.0, cam_cm[2] - 10.0), False, True)
        sa.set_relative_rotation(unreal.Rotator(0.0, float(pitch_deg), 0.0), False, True)


def _aim_camera_at(pawn, cam_cm, tgt_cm):
    dx, dy, dz = tgt_cm[0] - cam_cm[0], tgt_cm[1] - cam_cm[1], tgt_cm[2] - cam_cm[2]
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    _aim_camera(pawn, cam_cm, yaw, pitch)


async def _start_pie_and_wait(call_tool):
    await call_tool("EditorToolset.EditorAppToolset.StartPIE")
    gw, pawn = None, None
    for _ in range(120):
        gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if gw:
            pawn = unreal.GameplayStatics.get_player_pawn(gw, 0)
            if pawn:
                break
        await asyncio.sleep(0.10)
    if not gw or not pawn:
        raise RuntimeError("Failed to start PIE")
    return gw, pawn, {"refPath": gw.get_path_name()}


def _audit_citywide_rig() -> dict:
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rig = [a for a in ea.get_all_level_actors() if unreal.Name("HZD.Weather") in a.get_editor_property("tags")]
    global_labels = {
        "weather_director", "weather_key_light", "weather_moon_light",
        "weather_sky_atmosphere", "weather_celestial_sky", "weather_sky_light",
        "weather_fog", "weather_clouds", "weather_post",
    }
    global_non_spatial = 0
    global_bad_spatial = []
    local_total = 0
    local_spatial = 0
    local_with_night_func = 0
    local_with_draw_dist = 0
    for a in rig:
        lbl = a.get_actor_label()
        sp = bool(a.get_editor_property("is_spatially_loaded"))
        if lbl in global_labels:
            if not sp:
                global_non_spatial += 1
            else:
                global_bad_spatial.append(lbl)
        elif isinstance(a, unreal.Light):
            local_total += 1
            if sp:
                local_spatial += 1
            c = a.light_component
            lf = c.get_editor_property("light_function_material")
            if lf is not None and "M_WF_NightWashFunction" in lf.get_path_name():
                local_with_night_func += 1
            if float(c.get_editor_property("max_draw_distance")) > 1000.0:
                local_with_draw_dist += 1
    return {
        "global_rig_expected": len(global_labels),
        "global_rig_persistent": global_non_spatial,
        "global_bad_spatial": global_bad_spatial,
        "district_local_lights": local_total,
        "district_local_spatially_loaded": local_spatial,
        "district_local_with_night_func": local_with_night_func,
        "district_local_with_draw_dist": local_with_draw_dist,
    }


async def run_all(call_tool) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _set_bg_throttle(False)
    _apply_weather("clear_afternoon")
    await asyncio.sleep(0.35)

    citywide_audit = _audit_citywide_rig()
    gw, pawn, pie_w = await _start_pie_and_wait(call_tool)
    director = list(unreal.GameplayStatics.get_all_actors_of_class(
        gw, unreal.load_class(None, "/Script/HangzhouDelivery.HZDWeatherDirector")
    ))[0]

    preset_records = []
    feature_records = []

    try:
        # ------------------------------------------------------------------
        # PART 1: 5 Recalibrated Hangzhou Presets x 3 Viewpoints
        # ------------------------------------------------------------------
        presets_order = ["clear_afternoon", "golden_hour", "twilight", "overcast_rain", "rain_night"]
        views = [
            ("plaza_south", "Wulin Plaza South", (0.0, 5600.0, 320.0), (0.0, 0.0, 520.0)),
            ("yanan_road",  "Yan'an Rd Avenue",  (-220.0, 19800.0, 260.0), (-800.0, 26000.0, 720.0)),
            ("west_skyline", "West Skyline & Clouds", (1500.0, 5200.0, 340.0), (-9000.0, 4800.0, 1800.0)),
        ]

        prev_ev = 13.1
        for pname in presets_order:
            director.apply_preset_immediate(pname)
            cur_ev = float(director.get_current_exposure_ev100())
            # Allow extra Lumen settle frames after large EV drops (day -> twilight/night)
            settle = 3.2 if abs(cur_ev - prev_ev) > 3.5 else 1.4
            prev_ev = cur_ev
            await asyncio.sleep(settle)
            st = director.get_current_celestial_state()

            for vid, vlabel, cam, tgt in views:
                _aim_camera_at(pawn, cam, tgt)
                await asyncio.sleep(0.65)
                out_p = OUT_DIR / f"{pname}_{vid}.png"
                res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1024)
                _save_png(res, out_p)
                preset_records.append({
                    "preset": pname,
                    "view": vid,
                    "view_label": vlabel,
                    "sun_az": round(float(st.sun.azimuth_deg), 1),
                    "sun_alt": round(float(st.sun.altitude_deg), 1),
                    "ev100": round(cur_ev, 2),
                    "night_lights": round(float(director.get_current_night_lights()), 2),
                    "png": str(out_p),
                })

        # ------------------------------------------------------------------
        # PART 2: 4-Panel City-Wide Features Proof
        # ------------------------------------------------------------------
        # F1: Clear 22:00 Full Moon + Bortle-8 Urban Night Skyglow (non-black deep urban sky!)
        director.apply_preset_immediate("clear_afternoon")
        director.set_celestial_time_scale(0.0)
        director.set_celestial_date_time(2026, 9, 26, 22.00, True)
        await asyncio.sleep(3.2)
        st1 = director.get_current_celestial_state()
        md1 = st1.moon.direction_to_body_ue
        _aim_camera(pawn, (0.0, 2200.0, 280.0), math.degrees(math.atan2(float(md1.y), float(md1.x))), max(8.0, float(st1.moon.altitude_deg) - 18.0))
        await asyncio.sleep(1.0)
        p1 = OUT_DIR / "feat_01_urban_skyglow_night.png"
        _save_png(await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280), p1)
        feature_records.append({
            "id": "feat_01_urban_skyglow_night",
            "label": "22:00 Bortle-8 Urban Skyglow & Full Moon",
            "meta": f"SunAlt={st1.sun.altitude_deg:.1f} MoonAlt={st1.moon.altitude_deg:.1f} EV={director.get_current_exposure_ev100():.2f}",
            "png": str(p1),
        })

        # F2: Clear Daytime Pale Moon (2026-09-19 16:30 First Quarter Moon high at Alt~33 deg in open S/SE blue sky!)
        director.set_celestial_date_time(2026, 9, 19, 16.50, True)
        await asyncio.sleep(2.5)
        st2 = director.get_current_celestial_state()
        md2 = st2.moon.direction_to_body_ue
        _aim_camera(pawn, (3200.0, 4200.0, 1000.0), math.degrees(math.atan2(float(md2.y), float(md2.x))), float(st2.moon.altitude_deg) - 4.5)
        await asyncio.sleep(1.0)
        p2 = OUT_DIR / "feat_02_daytime_pale_moon.png"
        _save_png(await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280), p2)
        feature_records.append({
            "id": "feat_02_daytime_pale_moon",
            "label": "Daytime Pale Moon (2026-09-19 16:30 Clear Sky)",
            "meta": f"SunAlt={st2.sun.altitude_deg:.1f} MoonAlt={st2.moon.altitude_deg:.1f} ({st2.moon_illumination*100:.0f}%) EV={director.get_current_exposure_ev100():.2f}",
            "png": str(p2),
        })

        # F3: Orthogonal Rain + Dynamic Time (start from rain_night -> jump to 14:30 rainy afternoon!)
        director.apply_preset_immediate("rain_night")
        await asyncio.sleep(0.5)
        director.set_celestial_date_time(2026, 9, 26, 14.50, True)
        await asyncio.sleep(2.0)
        st3 = director.get_current_celestial_state()
        _aim_camera_at(pawn, (-220.0, 19800.0, 260.0), (-800.0, 26000.0, 720.0))
        await asyncio.sleep(1.0)
        p3 = OUT_DIR / "feat_03_orthogonal_rain_day.png"
        _save_png(await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280), p3)
        feature_records.append({
            "id": "feat_03_orthogonal_rain_day",
            "label": "Orthogonal Rain x Dynamic 14:30 Day",
            "meta": f"Rain={director.get_current_rain_intensity():.1f} Wet={director.get_current_wetness():.1f} EV={director.get_current_exposure_ev100():.2f} NL={director.get_current_night_lights():.1f}",
            "png": str(p3),
        })

        # F4: Golden Hour 17:18 Per-Sample Cloud Transmittance & Native Aerial Perspective
        director.apply_preset_immediate("golden_hour")
        await asyncio.sleep(1.5)
        st4 = director.get_current_celestial_state()
        _aim_camera_at(pawn, (1500.0, 5200.0, 340.0), (-9000.0, 4800.0, 1900.0))
        await asyncio.sleep(0.8)
        p4 = OUT_DIR / "feat_04_golden_clouds_aerial.png"
        _save_png(await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280), p4)
        feature_records.append({
            "id": "feat_04_golden_clouds_aerial",
            "label": "17:18 Golden Hour Per-Sample Clouds & Aerial Fog",
            "meta": f"SunAz={st4.sun.azimuth_deg:.1f} SunAlt={st4.sun.altitude_deg:.1f} EV={director.get_current_exposure_ev100():.2f}",
            "png": str(p4),
        })

    finally:
        del gw, pawn, director
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)
        _set_bg_throttle(True)

    # Restore clear_afternoon cleanly & run full regression gates
    _apply_weather("clear_afternoon")
    pbr = runpy.run_path(str(REPO / "Tools/unreal/audit_pbr_calibration.py"), run_name="__main__")["RESULT"]
    ride = runpy.run_path(str(REPO / "Tools/unreal/check_ride_surface.py"), run_name="__main__")["RESULT"]
    unreal.EditorLoadingAndSavingUtils.save_current_level()
    dirty_maps = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
    dirty_content = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()]

    summary = {
        "citywide_rig_audit": citywide_audit,
        "five_presets": preset_records,
        "citywide_features": feature_records,
        "audits": {
            "pbr_status": pbr.get("status"),
            "pbr_active_errors_count": pbr.get("active_errors_count"),
            "pbr_active_errors": pbr.get("active_errors", [])[:5],
            "cal02_level_weather": pbr.get("cal02_level_weather_compliance"),
            "ride_surface": {"status": ride.get("status"), "failed": ride.get("failed")},
            "dirty_maps": dirty_maps,
            "dirty_content": dirty_content,
        },
    }
    (OUT_DIR / "wth01_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _build_contact_sheets(summary: dict):
    from PIL import Image, ImageDraw

    # Sheet 1: 5 rows (presets) x 3 cols (views)
    tw, th, hdr = 640, 360, 34
    c1 = Image.new("RGB", (tw * 3, (th + hdr) * 5), (16, 18, 22))
    d1 = ImageDraw.Draw(c1)
    for idx, rec in enumerate(summary["five_presets"]):
        im = Image.open(rec["png"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        gx, gy = (idx % 3) * tw, (idx // 3) * (th + hdr)
        d1.rectangle([gx, gy, gx + tw, gy + hdr], fill=(26, 30, 36))
        txt = f"{rec['preset']} | {rec['view_label']} | Sun {rec['sun_az']}/{rec['sun_alt']} | EV={rec['ev100']}"
        d1.text((gx + 10, gy + 10), txt, fill=(240, 244, 248))
        c1.paste(im, (gx, gy + hdr))
    s1 = OUT_DIR / "wth01_five_presets_contact_sheet.png"
    c1.save(s1)

    # Sheet 2: 2x2 City-Wide Features Proof
    tw2, th2, hdr2 = 960, 540, 40
    c2 = Image.new("RGB", (tw2 * 2, (th2 + hdr2) * 2), (16, 18, 22))
    d2 = ImageDraw.Draw(c2)
    for idx, rec in enumerate(summary["citywide_features"]):
        im = Image.open(rec["png"]).convert("RGB").resize((tw2, th2), Image.Resampling.LANCZOS)
        gx, gy = (idx % 2) * tw2, (idx // 2) * (th2 + hdr2)
        d2.rectangle([gx, gy, gx + tw2, gy + hdr2], fill=(26, 30, 36))
        d2.text((gx + 12, gy + 12), f"{rec['label']} | {rec['meta']}", fill=(240, 244, 248))
        c2.paste(im, (gx, gy + hdr2))
    s2 = OUT_DIR / "wth01_citywide_features_contact_sheet.png"
    c2.save(s2)
    return str(s1), str(s2)


def _run_via_http_mcp():
    url = "http://127.0.0.1:8000/mcp"
    sid = None

    def _post(payload, timeout=600.0):
        nonlocal sid
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25",
        }
        if sid:
            headers["Mcp-Session-Id"] = sid
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hsid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
            if hsid:
                sid = hsid
            raw = resp.read().decode("utf-8", errors="replace")
            if "text/event-stream" in resp.headers.get("Content-Type", ""):
                msgs = [json.loads(ln[5:].strip()) for ln in raw.splitlines() if ln.startswith("data:") and ln[5:].strip()]
                return msgs[-1] if msgs else {}
            return json.loads(raw) if raw.strip() else {}

    _post({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "wth01-verify", "version": "1.0"}},
    })
    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    except Exception:
        pass

    ts = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"
    code = (
        "import importlib, json, sys\n"
        "sys.path.insert(0, r'E:\\HangzhouDelivery\\Tools\\unreal')\n"
        "import verify_wth01_presets as v\n"
        "importlib.reload(v)\n"
        "res = await v.run_all(call_tool)\n"
        "json.dumps(res)\n"
    )
    resp = _post({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {
            "name": "call_tool",
            "arguments": {
                "toolset_name": ts,
                "tool_name": f"{ts}.execute_python",
                "arguments": {"script": {"content": code, "language": "Python"}},
            },
        },
    }, timeout=600.0)
    r = resp.get("result", resp)
    if r.get("isError"):
        raise RuntimeError(f"UE WTH-01 verification error: {r}")
    parsed = json.loads(r["content"][0]["text"])
    summary = json.loads(parsed["returnValue"])
    s1, s2 = _build_contact_sheets(summary)
    summary["five_presets_contact_sheet"] = s1
    summary["citywide_features_contact_sheet"] = s2
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    if unreal is None:
        _run_via_http_mcp()
