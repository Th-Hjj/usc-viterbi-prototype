"""PUD-06 Speed Coupling + CAL-02 Closure Live PIE Verification Harness.

Dual usage:
  1. CLI runner (from repo root, with Unreal Editor open on L_Wulin_Blockout):
       uv run --with pillow python Tools/unreal/verify_pud06_speed_coupling.py
     Dispatches `await run_all(call_tool)` inside Unreal's execute_python (so PIE ticks at
     full frame rate during asyncio.sleep and CaptureGameViewport returns native PNG bytes),
     then stitches 2x2 annotated contact sheets with Pillow.
  2. In-editor async module:
       import verify_pud06_speed_coupling as v
       res = await v.run_all(call_tool)
"""

import asyncio
import base64
import json
import math
import runpy
import statistics
import urllib.request
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None


REPO = Path(__file__).resolve().parents[2]
OUT_PUD06 = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "pud06_verify"
OUT_CAL02 = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "cal02_closure_verify"
UE_LOG = REPO / "Game" / "Saved" / "Logs" / "HangzhouDelivery.log"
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
        raise RuntimeError(f"Empty capture for {out_path.name}: keys={list(res.keys())}")
    out_path.write_bytes(base64.b64decode(b64))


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
        raise RuntimeError("Failed to start PIE or find player pawn")
    return gw, pawn, {"refPath": gw.get_path_name()}


async def run_pud06_speed_ladder(call_tool) -> dict:
    """Test 4 / 9 / 18 / max(~25-28) km/h over Yan'an Rd West Cycleway deep puddle in overcast_rain."""
    OUT_PUD06.mkdir(parents=True, exist_ok=True)
    unreal.HZDPuddleFieldLibrary.reload_puddle_field("wulin")

    _apply_weather("overcast_rain")
    await asyncio.sleep(0.35)
    gw, pawn, pie_w = await _start_pie_and_wait(call_tool)

    bands = [
        {"id": "01_speed_04kmh", "label": "4 km/h (<6.5 km/h Zero-Splash)", "target_kmh": 4.2, "start_y": -249.0, "full_thr": False, "max_gt": 5.5},
        {"id": "02_speed_09kmh", "label": "9 km/h (Ankle-Height Micro-Spray)", "target_kmh": 9.2, "start_y": -246.5, "full_thr": False, "max_gt": 5.5},
        {"id": "03_speed_18kmh", "label": "18 km/h (Medium Twin V-Fan)", "target_kmh": 18.0, "start_y": -239.0, "full_thr": False, "max_gt": 5.5},
        {"id": "04_speed_max",   "label": "Full Cruise ~25-28 km/h (Full Splash+Mist)", "target_kmh": 28.0, "start_y": -226.0, "full_thr": True, "max_gt": 6.5},
    ]

    results = {}
    ws = None
    nc = None
    try:
        pawn.set_first_person(False)
        pawn.set_headlights(False)
        arm = pawn.get_editor_property("chase_arm")
        arm.set_editor_property("target_arm_length", 290.0)
        arm.set_relative_location(unreal.Vector(14.0, -118.0, 52.0), False, False)
        arm.set_relative_rotation(unreal.Rotator(0.0, -9.0, 30.0), False, False)
        ws = pawn.get_editor_property("wheel_splash")
        nc = _find_splash_niagara_comp(gw)

        for b in bands:
            # Place scooter north of deep gutter strip (x=-6.8 m, heading south Yaw=90) and stop cleanly
            pawn.set_actor_location_and_rotation(
                unreal.Vector(-680.0, -b["start_y"] * 100.0, 75.0),
                unreal.Rotator(0.0, 0.0, 90.0),
                False, True,
            )
            pawn.set_scripted_input(0.0, 0.0, 0.0, 1.0, 0.7)
            await asyncio.sleep(0.75)
            ws.reset_telemetry()

            target = float(b["target_kmh"])
            full_thr = bool(b["full_thr"])
            gt0 = float(unreal.GameplayStatics.get_time_seconds(gw))

            in_band_samples = []
            best_sample = None
            best_score = -1e9
            out_png = OUT_PUD06 / f"{b['id']}.png"
            deep_reset_done = False
            deep_events_after_reset = 0
            deep_live_max = 0
            deep_sheets_max = 0
            deep_drops_max = 0
            deep_mist_max = 0
            last_sample = None

            while (float(unreal.GameplayStatics.get_time_seconds(gw)) - gt0) < b["max_gt"]:
                kmh = float(pawn.get_speed_kmh())
                if full_thr:
                    thr, rbrk = 1.0, 0.0
                else:
                    err = target - kmh
                    if err > 0.35:
                        thr = min(1.0, max(0.06, 0.10 + err * 0.14))
                        rbrk = 0.0
                    elif err < -0.45:
                        thr = 0.0
                        rbrk = min(0.85, max(0.08, (-err) * 0.16))
                    else:
                        thr = 0.04 if target < 6.0 else (0.14 if target < 12.0 else 0.36)
                        rbrk = 0.0
                pawn.set_scripted_input(thr, 0.0, 0.0, rbrk, 0.30)

                loc = pawn.get_actor_location()
                y_m = -float(loc.y) / 100.0
                fd = float(ws.get_front_water_depth())
                rd = float(ws.get_rear_water_depth())
                sheets = int(ws.get_last_tick_sheet_count())
                drops = int(ws.get_last_tick_droplet_count())
                mist = int(ws.get_last_tick_mist_count())
                live = int(unreal.HZDTechEvalLibrary.get_niagara_active_particle_count(nc)) if nc else -1
                ndc_tot = int(ws.get_total_ndc_events_written())

                st = {
                    "gt": round(float(unreal.GameplayStatics.get_time_seconds(gw)) - gt0, 2),
                    "x_m": round(float(loc.x) / 100.0, 2),
                    "y_m": round(y_m, 2),
                    "kmh": round(kmh, 2),
                    "fd": round(fd, 3),
                    "rd": round(rd, 3),
                    "fr": str(ws.get_front_regime()).split(".")[-1],
                    "rr": str(ws.get_rear_regime()).split(".")[-1],
                    "sheets": sheets,
                    "drops": drops,
                    "mist": mist,
                    "live": live,
                    "ndc_total": ndc_tot,
                }
                last_sample = st

                in_deep = max(fd, rd) >= 0.42
                if target < 6.0:
                    speed_ok = 2.8 <= kmh <= 5.5
                elif full_thr:
                    speed_ok = kmh >= 22.0
                else:
                    speed_ok = abs(kmh - target) <= 1.8

                if in_deep and speed_ok:
                    if not deep_reset_done and target < 6.0:
                        ws.reset_telemetry()
                        deep_reset_done = True
                    in_band_samples.append(st)
                    deep_events_after_reset = int(ws.get_total_ndc_events_written())
                    deep_live_max = max(deep_live_max, live)
                    deep_sheets_max = max(deep_sheets_max, sheets)
                    deep_drops_max = max(deep_drops_max, drops)
                    deep_mist_max = max(deep_mist_max, mist)

                    score = (0.0 if target < 6.0 else float(live)) + max(fd, rd) * 25.0 - abs(kmh - target) * 3.0
                    if score > best_score:
                        res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                        _save_png(res, out_png)
                        best_score = score
                        best_sample = st
                    if len(in_band_samples) >= 10:
                        break

                if y_m < -274.0:
                    break
                await asyncio.sleep(0.08)

            if best_sample is None:
                res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
                _save_png(res, out_png)
                best_sample = last_sample or {}

            results[b["id"]] = {
                "label": b["label"],
                "target_kmh": target,
                "in_band_count": len(in_band_samples),
                "best_sample": best_sample,
                "deep_events_after_reset": deep_events_after_reset,
                "deep_live_max": deep_live_max,
                "deep_sheets_max": deep_sheets_max,
                "deep_drops_max": deep_drops_max,
                "deep_mist_max": deep_mist_max,
                "png": str(out_png),
            }
    finally:
        del gw, pawn, ws, nc
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)

    return results


async def run_cal02_closure_checks(call_tool) -> dict:
    """Capture PVE foliage in golden_hour (backlit & sunlit), clear_afternoon, overcast_rain + VSM log scan."""
    OUT_CAL02.mkdir(parents=True, exist_ok=True)
    log_offset = UE_LOG.stat().st_size if UE_LOG.is_file() else 0

    shots = [
        ("01_pve_golden_hour_backlit", "golden_hour", (-1820.0, 22720.0, 220.0), (-2804.0, 22999.0, 480.0)),
        ("02_pve_golden_hour_sunlit",  "golden_hour", (-3600.0, 22480.0, 240.0), (-2804.0, 22999.0, 460.0)),
        ("03_pve_clear_afternoon",     "clear_afternoon", (-1820.0, 22720.0, 175.0), (-2804.0, 22999.0, 430.0)),
        ("04_pve_overcast_rain_wet",   "overcast_rain", (-1820.0, 22720.0, 175.0), (-2804.0, 22999.0, 430.0)),
    ]

    captures = {}
    last_weather = None
    for shot_id, weather, cam, tgt in shots:
        if weather != last_weather:
            _apply_weather(weather)
            last_weather = weather
            await asyncio.sleep(0.35)
        gw, pawn, pie_w = await _start_pie_and_wait(call_tool)
        try:
            dx, dy, dz = tgt[0] - cam[0], tgt[1] - cam[1], tgt[2] - cam[2]
            yaw = math.degrees(math.atan2(dy, dx))
            pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
            pawn.set_actor_tick_enabled(False)
            pawn.set_actor_hidden_in_game(True)
            pawn.set_first_person(False)
            pawn.set_actor_location_and_rotation(
                unreal.Vector(cam[0], cam[1], 10.0),
                unreal.Rotator(0.0, 0.0, yaw),
                False, True,
            )
            for sa in pawn.get_components_by_class(unreal.SpringArmComponent):
                sa.set_editor_property("target_arm_length", 10.0)
                sa.set_editor_property("enable_camera_lag", False)
                sa.set_editor_property("enable_camera_rotation_lag", False)
                sa.set_relative_location(unreal.Vector(0.0, 0.0, cam[2] - 10.0), False, True)
                sa.set_relative_rotation(unreal.Rotator(0.0, float(pitch), 0.0), False, True)
            await asyncio.sleep(1.4)
            res = await call_tool(CAPTURE_GAME, world=pie_w, maxResolution=1280)
            out_p = OUT_CAL02 / f"{shot_id}.png"
            _save_png(res, out_p)
            captures[shot_id] = str(out_p)
        finally:
            del gw, pawn
            await call_tool("EditorToolset.EditorAppToolset.StopPIE")
            await asyncio.sleep(0.45)

    # Stress-test VSM shadow marking by riding down Yan'an Rd under street tree canopy in golden_hour
    _apply_weather("golden_hour")
    await asyncio.sleep(0.35)
    gw, pawn, _ = await _start_pie_and_wait(call_tool)
    gpu_samples = []
    try:
        pawn.set_first_person(True)
        pawn.set_actor_location_and_rotation(
            unreal.Vector(-220.0, 21000.0, 75.0),
            unreal.Rotator(0.0, 0.0, 90.0),
            False, True,
        )
        pawn.set_scripted_input(1.0, 0.0, 0.0, 0.0, 4.0)
        for _ in range(16):
            await asyncio.sleep(0.25)
            gm = float(unreal.HZDTechEvalLibrary.get_gpu_frame_time_ms())
            if gm > 0.01:
                gpu_samples.append(gm)
    finally:
        del gw, pawn
        await call_tool("EditorToolset.EditorAppToolset.StopPIE")
        await asyncio.sleep(0.45)

    new_log = ""
    if UE_LOG.is_file():
        with UE_LOG.open("rb") as f:
            f.seek(log_offset)
            new_log = f.read().decode("utf-8", errors="replace")
    vsm_overflow_lines = [
        ln.strip() for ln in new_log.splitlines()
        if "Non-Nanite Marking Job Queue overflow" in ln or ("VSM" in ln and "overflow" in ln.lower())
    ]

    return {
        "captures": captures,
        "vsm_overflow_count": len(vsm_overflow_lines),
        "vsm_overflow_samples": vsm_overflow_lines[:5],
        "new_log_bytes": len(new_log),
        "ride_gpu_median_ms": round(statistics.median(gpu_samples), 2) if gpu_samples else 0.0,
    }


async def run_all(call_tool) -> dict:
    _set_bg_throttle(False)
    try:
        pud06 = await run_pud06_speed_ladder(call_tool)
        cal02 = await run_cal02_closure_checks(call_tool)
        _apply_weather("clear_afternoon")
        await asyncio.sleep(0.3)

        pbr = runpy.run_path(str(REPO / "Tools/unreal/audit_pbr_calibration.py"), run_name="__main__")["RESULT"]
        ride = runpy.run_path(str(REPO / "Tools/unreal/check_ride_surface.py"), run_name="__main__")["RESULT"]

        unreal.EditorLoadingAndSavingUtils.save_current_level()
        dirty_maps = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()]
        dirty_content = [p.get_path_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()]

        summary = {
            "pud06": pud06,
            "cal02": cal02,
            "audits": {
                "pbr_status": pbr.get("status"),
                "pbr_active_errors_count": pbr.get("active_errors_count"),
                "pbr_active_errors": pbr.get("active_errors", [])[:5],
                "pbr_level_weather": pbr.get("level_weather_compliance"),
                "ride_surface": ride if isinstance(ride, dict) else str(ride),
                "dirty_maps": dirty_maps,
                "dirty_content": dirty_content,
            },
        }
        OUT_PUD06.mkdir(parents=True, exist_ok=True)
        (OUT_PUD06 / "s2_final_verify_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return summary
    finally:
        _set_bg_throttle(True)


# ---------------------------------------------------------------------------
# Standalone CLI runner (dispatches run_all inside UE via HTTP MCP + builds contact sheets)
# ---------------------------------------------------------------------------
def _build_contact_sheets(summary: dict):
    from PIL import Image, ImageDraw

    # 1. PUD-06 2x2 Speed Ladder Contact Sheet
    pud06 = summary["pud06"]
    band_ids = ["01_speed_04kmh", "02_speed_09kmh", "03_speed_18kmh", "04_speed_max"]
    tile_w, tile_h, hdr = 960, 540, 40
    canvas = Image.new("RGB", (tile_w * 2, (tile_h + hdr) * 2), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)
    for idx, bid in enumerate(band_ids):
        info = pud06[bid]
        bs = info["best_sample"]
        im = Image.open(info["png"]).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        gx, gy = (idx % 2) * tile_w, (idx // 2) * (tile_h + hdr)
        draw.rectangle([gx, gy, gx + tile_w, gy + hdr], fill=(28, 32, 38))
        txt = (
            f"{info['label']}  |  {bs.get('kmh', 0):.1f} km/h  |  depth={max(bs.get('fd',0), bs.get('rd',0)):.2f}  "
            f"|  S/D/M={bs.get('sheets',0)}/{bs.get('drops',0)}/{bs.get('mist',0)}  live={bs.get('live',0)}"
        )
        draw.text((gx + 14, gy + 12), txt, fill=(240, 244, 248))
        canvas.paste(im, (gx, gy + hdr))
    pud_sheet = OUT_PUD06 / "pud06_speed_ladder_contact_sheet.png"
    canvas.save(pud_sheet)

    # 2. CAL-02 2x2 PVE Foliage LookDev Contact Sheet
    cal02 = summary["cal02"]
    shot_ids = [
        ("01_pve_golden_hour_backlit", "Golden Hour Backlit (pve_wulin_plane_showcase)"),
        ("02_pve_golden_hour_sunlit",  "Golden Hour Sunlit Side (Zero Tree #67 Overlap)"),
        ("03_pve_clear_afternoon",     "Clear Afternoon Sunlit Canopy"),
        ("04_pve_overcast_rain_wet",   "Overcast Rain Wet Foliage Sheen"),
    ]
    canvas2 = Image.new("RGB", (tile_w * 2, (tile_h + hdr) * 2), (18, 20, 24))
    draw2 = ImageDraw.Draw(canvas2)
    vsm_cnt = cal02.get("vsm_overflow_count", -1)
    for idx, (sid, label) in enumerate(shot_ids):
        im = Image.open(cal02["captures"][sid]).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        gx, gy = (idx % 2) * tile_w, (idx // 2) * (tile_h + hdr)
        draw2.rectangle([gx, gy, gx + tile_w, gy + hdr], fill=(28, 32, 38))
        draw2.text((gx + 14, gy + 12), f"{label}  |  VSM overflows={vsm_cnt}", fill=(240, 244, 248))
        canvas2.paste(im, (gx, gy + hdr))
    cal_sheet = OUT_CAL02 / "cal02_pve_foliage_contact_sheet.png"
    canvas2.save(cal_sheet)
    return str(pud_sheet), str(cal_sheet)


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
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "s2-verify", "version": "1.0"}},
    })
    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    except Exception:
        pass

    ts = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"
    code = (
        "import importlib, json, sys\n"
        "sys.path.insert(0, r'E:\\HangzhouDelivery\\Tools\\unreal')\n"
        "import verify_pud06_speed_coupling as v\n"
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
        raise RuntimeError(f"UE verification error: {r}")
    parsed = json.loads(r["content"][0]["text"])
    summary = json.loads(parsed["returnValue"])
    pud_sheet, cal_sheet = _build_contact_sheets(summary)
    summary["pud06_contact_sheet"] = pud_sheet
    summary["cal02_contact_sheet"] = cal_sheet
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    if unreal is None:
        _run_via_http_mcp()
