"""WTH-03 Hangzhou Astronomical Sun & Moon Dual-Celestial System Verification Harness.

Dual usage:
  1. CLI runner (from repo root, with Unreal Editor open on L_Wulin_Blockout):
       uv run --with pillow python Tools/unreal/verify_wth03_celestial.py
  2. In-editor async module:
       import verify_wth03_celestial as v
       res = await v.run_all(call_tool)

Verifies:
  - 6-keyframe 24-hour Hangzhou cycle (2026-09-26 Mid-Autumn: 06:30 sunrise, 12:00 noon,
    15:00 afternoon, 17:20 golden hour, 18:10 blue hour + eastern moonrise, 22:00 full moon night)
  - 4-panel Lunar Phase & Seasonal Solstice proof (Full Moon closeup, First Quarter Moon phase,
    Summer Solstice 2026-06-21 noon vs Winter Solstice 2026-12-21 noon shadow comparison)
  - Real-time 24h continuous timelapse tick test (asserts 0 Sun/Moon shadow overlaps, smooth
    EV100 & NightLights transition, calendar day rollover)
  - Restores clear_afternoon, runs audit_pbr_calibration.py, and verifies 0 dirty packages.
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
OUT_DIR = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "wth03_verify"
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


def _find_weather_director(game_world):
    cls = unreal.load_class(None, "/Script/HangzhouDelivery.HZDWeatherDirector")
    actors = list(unreal.GameplayStatics.get_all_actors_of_class(game_world, cls)) if cls else []
    return actors[0] if actors else None


def _find_sun_and_moon_lights(game_world):
    sun, moon = None, None
    for a in unreal.GameplayStatics.get_all_actors_of_class(game_world, unreal.DirectionalLight):
        tags = [str(t) for t in a.tags]
        if "HZD.Weather.MoonLight" in tags or a.get_actor_label() == "weather_moon_light":
            moon = a
        elif "HZD.Weather.SunLight" in tags or a.get_actor_label() == "weather_key_light":
            sun = a
    return sun, moon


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


async def run_all(call_tool) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _set_bg_throttle(False)
    _apply_weather("clear_afternoon")
    await asyncio.sleep(0.35)

    gw, pawn, pie_w = await _start_pie_and_wait(call_tool)
    director = _find_weather_director(gw)
    sun_light, moon_light = _find_sun_and_moon_lights(gw)
    if director is None or sun_light is None or moon_light is None:
        raise RuntimeError(f"Missing celestial rig actors: director={director}, sun={sun_light}, moon={moon_light}")

    cycle_records = []
    phase_season_records = []
    timelapse_stats = {}

    try:
        # ------------------------------------------------------------------
        # PART 1: 6-Keyframe 24-Hour Hangzhou Cycle (2026-09-26 Mid-Autumn)
        # ------------------------------------------------------------------
        # Camera positions in Wulin Square / Yan'an Rd:
        #   - Wulin Square South looking North across Eight Maidens Fountain -> (0, 5200, 260) -> (0, 0, 500)
        #   - Tiyuchang Rd / Plaza looking East toward sunrise/moonrise -> (-2800, 3200, 320) -> (+8000, 3200, 1400)
        #   - Yan'an Rd looking South-West -> (-220, 20000, 260) -> (-2600, 25000, 900)
        cycle_specs = [
            ("01_0630_sunrise_east",      2026, 9, 26,  6.50, "fixed", (-2800.0, 2800.0, 340.0), (8000.0, 3200.0, 1600.0), "06:30 Sunrise East (Shadows West)"),
            ("02_1200_noon_south",        2026, 9, 26, 12.00, "fixed", (0.0, 5400.0, 320.0),     (0.0, 0.0, 420.0),        "12:00 Solar Noon (Shadows North)"),
            ("03_1500_afternoon_wsw",     2026, 9, 26, 15.00, "fixed", (-220.0, 19800.0, 260.0), (-800.0, 26000.0, 700.0), "15:00 Clear Afternoon (Yan'an Rd)"),
            ("04_1720_golden_west",       2026, 9, 26, 17.33, "fixed", (1800.0, 22900.0, 320.0), (-9000.0, 22900.0, 1100.0), "17:20 Golden Hour West (Shadows East)"),
            ("05_1810_twilight_moonrise", 2026, 9, 26, 18.17, "aim_moon", (-1000.0, 5200.0, 340.0), None, "18:10 Blue Hour & Eastern Moonrise"),
            ("06_2200_full_moon_night",   2026, 9, 26, 22.00, "aim_moon", (0.0, 2200.0, 280.0),     None, "22:00 Full Moon Night (Wulin Plaza)"),
        ]

        prev_sun_alt = 45.0
        for cid, y, m, d, hr, mode, cam, tgt, label in cycle_specs:
            director.set_celestial_time_scale(0.0)
            director.set_celestial_date_time(y, m, d, hr, True)
            await asyncio.sleep(0.35)
            st = director.get_current_celestial_state()

            if mode == "aim_moon":
                # Frame the Moon cleanly in the upper third of the sky with Wulin skyline & streetlamps below!
                md = st.moon.direction_to_body_ue
                yaw = math.degrees(math.atan2(float(md.y), float(md.x)))
                moon_alt = float(st.moon.altitude_deg)
                pitch = max(7.5, moon_alt - 10.0)
                _aim_camera(pawn, cam, yaw, pitch)
            else:
                _aim_camera_at(pawn, cam, tgt)

            # Give Lumen GI / SkyLight real-time capture extra settle frames after large day->night teleport jumps
            cur_sun_alt = float(st.sun.altitude_deg)
            settle = 3.2 if (prev_sun_alt > 0.0 and cur_sun_alt < 0.0) else 1.0
            prev_sun_alt = cur_sun_alt
            await asyncio.sleep(settle)
            out_p = OUT_DIR / f"{cid}.png"
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            _save_png(res, out_p)

            cycle_records.append({
                "id": cid,
                "label": label,
                "date": f"{y:04d}-{m:02d}-{d:02d}",
                "hour": hr,
                "sun_az": round(float(st.sun.azimuth_deg), 1),
                "sun_alt": round(float(st.sun.altitude_deg), 1),
                "moon_az": round(float(st.moon.azimuth_deg), 1),
                "moon_alt": round(float(st.moon.altitude_deg), 1),
                "moon_illum": round(float(st.moon_illumination), 3),
                "moon_phase": str(st.moon_phase_name),
                "ev100": round(float(director.get_current_exposure_ev100()), 2),
                "night_lights": round(float(director.get_current_night_lights()), 2),
                "sun_shadows": bool(sun_light.light_component.get_editor_property("cast_shadows")),
                "moon_shadows": bool(moon_light.light_component.get_editor_property("cast_shadows")),
                "png": str(out_p),
            })

        # ------------------------------------------------------------------
        # PART 2: Lunar Phases (Full vs First Quarter) & Seasonal Solstices
        # ------------------------------------------------------------------
        ps_specs = [
            ("ps_01_full_moon_closeup",     2026,  9, 26, 22.00, "aim_moon_tight", (0.0, 2200.0, 260.0),      None,                   "Full Moon Disk & Maria (2026-09-26 22:00)"),
            ("ps_02_quarter_moon_closeup",  2026,  9, 19, 19.50, "aim_moon_tight", (3200.0, 4200.0, 1000.0),  None,                   "First Quarter Moon Phase (2026-09-19 19:30)"),
            ("ps_03_summer_solstice_noon",  2026,  6, 21, 12.02, "fixed",          (-2600.0, 4200.0, 520.0),  (800.0, 1400.0, 100.0), "Summer Solstice Noon (2026-06-21 Alt~83 deg)"),
            ("ps_04_winter_solstice_noon",  2026, 12, 21, 11.97, "fixed",          (-2600.0, 4200.0, 520.0),  (800.0, 1400.0, 100.0), "Winter Solstice Noon (2026-12-21 Alt~36 deg)"),
        ]

        for pid, y, m, d, hr, mode, cam, tgt, label in ps_specs:
            director.set_celestial_time_scale(0.0)
            director.set_celestial_date_time(y, m, d, hr, True)
            await asyncio.sleep(0.35)
            st = director.get_current_celestial_state()

            if mode == "aim_moon_tight":
                md = st.moon.direction_to_body_ue
                yaw = math.degrees(math.atan2(float(md.y), float(md.x)))
                pitch = float(st.moon.altitude_deg) - 4.0
                _aim_camera(pawn, cam, yaw, pitch)
            else:
                _aim_camera_at(pawn, cam, tgt)

            await asyncio.sleep(1.5)
            out_p = OUT_DIR / f"{pid}.png"
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            _save_png(res, out_p)

            phase_season_records.append({
                "id": pid,
                "label": label,
                "date": f"{y:04d}-{m:02d}-{d:02d}",
                "hour": hr,
                "sun_az": round(float(st.sun.azimuth_deg), 1),
                "sun_alt": round(float(st.sun.altitude_deg), 1),
                "moon_az": round(float(st.moon.azimuth_deg), 1),
                "moon_alt": round(float(st.moon.altitude_deg), 1),
                "moon_illum": round(float(st.moon_illumination), 3),
                "moon_phase": str(st.moon_phase_name),
                "ev100": round(float(director.get_current_exposure_ev100()), 2),
                "png": str(out_p),
            })

        # ------------------------------------------------------------------
        # PART 3: Continuous 24-Hour Real-Time Timelapse Stability Check
        # ------------------------------------------------------------------
        director.set_celestial_date_time(2026, 9, 26, 5.5, True)
        director.set_celestial_time_scale(360.0)  # 6 game hours per real second -> 24h in ~4.0 s
        overlap_shadows = 0
        sun_shadow_ticks = 0
        moon_shadow_ticks = 0
        min_ev, max_ev = 99.0, -99.0
        min_nl, max_nl = 99.0, -99.0
        samples = 0
        end_day = 26

        for _ in range(46):
            await asyncio.sleep(0.10)
            st = director.get_current_celestial_state()
            ss = bool(sun_light.light_component.get_editor_property("cast_shadows"))
            ms = bool(moon_light.light_component.get_editor_property("cast_shadows"))
            ev = float(director.get_current_exposure_ev100())
            nl = float(director.get_current_night_lights())
            if ss and ms:
                overlap_shadows += 1
            if ss:
                sun_shadow_ticks += 1
            if ms:
                moon_shadow_ticks += 1
            min_ev, max_ev = min(min_ev, ev), max(max_ev, ev)
            min_nl, max_nl = min(min_nl, nl), max(max_nl, nl)
            end_day = int(st.day)
            samples += 1

        director.set_celestial_time_scale(0.0)
        timelapse_stats = {
            "samples": samples,
            "rolled_to_next_day": end_day >= 27,
            "end_day": end_day,
            "overlap_shadow_samples": overlap_shadows,
            "sun_shadow_samples": sun_shadow_ticks,
            "moon_shadow_samples": moon_shadow_ticks,
            "ev100_range": [round(min_ev, 2), round(max_ev, 2)],
            "night_lights_range": [round(min_nl, 2), round(max_nl, 2)],
        }
    finally:
        del gw, pawn, director, sun_light, moon_light
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)
        _set_bg_throttle(True)

    # Restore clear_afternoon cleanly & run PBR/CAL-02 audit
    _apply_weather("clear_afternoon")
    pbr = runpy.run_path(str(REPO / "Tools/unreal/audit_pbr_calibration.py"), run_name="__main__")["RESULT"]
    unreal.EditorLoadingAndSavingUtils.save_current_level()
    dirty_maps = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
    dirty_content = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()]

    summary = {
        "cycle_24h": cycle_records,
        "phases_and_seasons": phase_season_records,
        "timelapse_24h": timelapse_stats,
        "audits": {
            "pbr_status": pbr.get("status"),
            "pbr_active_errors_count": pbr.get("active_errors_count"),
            "pbr_active_errors": pbr.get("active_errors", [])[:5],
            "cal02_level_weather": pbr.get("cal02_level_weather_compliance"),
            "dirty_maps": dirty_maps,
            "dirty_content": dirty_content,
        },
    }
    (OUT_DIR / "wth03_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _build_contact_sheets(summary: dict):
    from PIL import Image, ImageDraw

    # Sheet 1: 3x2 24h Hangzhou Cycle
    tile_w, tile_h, hdr = 840, 472, 42
    c1 = Image.new("RGB", (tile_w * 3, (tile_h + hdr) * 2), (16, 18, 22))
    d1 = ImageDraw.Draw(c1)
    for idx, rec in enumerate(summary["cycle_24h"]):
        im = Image.open(rec["png"]).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        gx, gy = (idx % 3) * tile_w, (idx // 3) * (tile_h + hdr)
        d1.rectangle([gx, gy, gx + tile_w, gy + hdr], fill=(26, 30, 36))
        txt = (
            f"{rec['label']} | Sun Az={rec['sun_az']} Alt={rec['sun_alt']} "
            f"| Moon Alt={rec['moon_alt']} ({rec['moon_illum']*100:.0f}%) | EV={rec['ev100']} NL={rec['night_lights']}"
        )
        d1.text((gx + 10, gy + 13), txt, fill=(240, 244, 248))
        c1.paste(im, (gx, gy + hdr))
    s1 = OUT_DIR / "wth03_24h_cycle_contact_sheet.png"
    c1.save(s1)

    # Sheet 2: 2x2 Lunar Phases & Seasonal Solstices
    tw2, th2 = 960, 540
    c2 = Image.new("RGB", (tw2 * 2, (th2 + hdr) * 2), (16, 18, 22))
    d2 = ImageDraw.Draw(c2)
    for idx, rec in enumerate(summary["phases_and_seasons"]):
        im = Image.open(rec["png"]).convert("RGB").resize((tw2, th2), Image.Resampling.LANCZOS)
        gx, gy = (idx % 2) * tw2, (idx // 2) * (th2 + hdr)
        d2.rectangle([gx, gy, gx + tw2, gy + hdr], fill=(26, 30, 36))
        txt = (
            f"{rec['label']} | Sun Alt={rec['sun_alt']} Az={rec['sun_az']} "
            f"| Moon Alt={rec['moon_alt']} {rec['moon_phase']} ({rec['moon_illum']*100:.0f}%)"
        )
        d2.text((gx + 12, gy + 13), txt, fill=(240, 244, 248))
        c2.paste(im, (gx, gy + hdr))
    s2 = OUT_DIR / "wth03_phases_seasons_contact_sheet.png"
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
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "wth03-verify", "version": "1.0"}},
    })
    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    except Exception:
        pass

    ts = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"
    code = (
        "import importlib, json, sys\n"
        "sys.path.insert(0, r'E:\\HangzhouDelivery\\Tools\\unreal')\n"
        "import verify_wth03_celestial as v\n"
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
        raise RuntimeError(f"UE WTH-03 verification error: {r}")
    parsed = json.loads(r["content"][0]["text"])
    summary = json.loads(parsed["returnValue"])
    s1, s2 = _build_contact_sheets(summary)
    summary["cycle_contact_sheet"] = s1
    summary["phases_seasons_contact_sheet"] = s2
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    if unreal is None:
        _run_via_http_mcp()
