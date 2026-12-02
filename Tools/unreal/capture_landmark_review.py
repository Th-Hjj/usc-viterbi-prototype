"""Standardized 8-panel (day + converged rain_night) review sheet capturer for landmarks & structures.

Eliminates per-building ad-hoc capture scripts and guarantees:
- Automatic PIE stop before capturing
- Accurate ENU metres -> UE cm transform (supports either `target_xyz` or `heading_deg`+`pitch_deg`)
- `r.SkyLight.RealTimeReflectionCapture.TimeSlice 0` + proper warm-up frames for Lumen/Sky convergence
- Guaranteed `try/finally` restoration of `TimeSlice 1`, `ShowFlag.BillboardSprites 1`, and `clear_afternoon`
- Clean 2-column contact sheet via Pillow (2408px wide by default) with header + per-panel labels

Usage inside Unreal MCP `execute_python`:

    import runpy
    cap = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\capture_landmark_review.py")
    res = await cap["capture_sheets"](
        call_tool,
        asset_id="lm_biegler_hall",
        title="lm_biegler_hall (Biegler Hall of Engineering) — LookDev Verification",
        slug="biegler-hall",
        cameras=[
            {"label": "1. NW Terrace 1.6m Sweep", "xyz": (-35.5, 43.0, 1.6), "target_xyz": (-16.0, 32.0, 6.0)},
            # ... 4, 6, or 8 views (supports `xyz` + `target_xyz` OR `xyz` + `heading_deg` + `pitch_deg`)
        ],
    )

Or pass `cameras_json=r"E:\\USCViterbi\\...\\cameras.json"` instead of inline `cameras`.
Passing `call_tool=None` attempts an in-editor `toolset_registry` fallback if available.
"""

import argparse
import asyncio
import base64
import hashlib
import io
import json
import math
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

TIME_SLICE_CVAR = "r.SkyLight.RealTimeReflectionCapture.TimeSlice"
LUMEN_FAST_CONVERGE_CVARS = (
    ("r.LumenScene.SurfaceCache.Reset", "0", "0"),
    ("r.LumenScene.DirectLighting.UpdateFactor", "1", "32"),
    ("r.LumenScene.Radiosity.UpdateFactor", "1", "64"),
    ("r.LumenScene.SurfaceCache.CardCaptureRefreshFraction", "1", "0.125"),
    ("r.LumenScene.SurfaceCache.CardCaptureFactor", "4", "64"),
)
SETTLE_SECONDS = 0.6
FIRST_VIEW_WARMUP = {"clear_afternoon": 16, "rain_night": 28, "night": 28, "dusk": 28, "twilight": 28}
NEXT_VIEW_WARMUP = {"clear_afternoon": 10, "rain_night": 18, "night": 18, "dusk": 18, "twilight": 18}


def _resolve_call_tool(call_tool):
    """Return the MCP `call_tool` coroutine, or fall back to UE's in-editor `toolset_registry` if available."""
    if call_tool is not None:
        return call_tool
    registry = getattr(unreal, "toolset_registry", None) if unreal is not None else None
    if registry is None:
        try:
            import toolset_registry as registry  # type: ignore[import-not-found]
        except ImportError:
            registry = None
    if registry is not None:
        invoker = getattr(registry, "call_tool", None) or getattr(registry, "invoke_tool", None)
        if invoker is not None:
            async def _fallback(tool_name: str, **kwargs):
                res = invoker(tool_name, **kwargs)
                if asyncio.iscoroutine(res):
                    return await res
                return res

            return _fallback
    raise RuntimeError(
        "`call_tool` is None and no in-editor UE `toolset_registry` fallback is available; "
        "invoke `capture_sheets(call_tool, ...)` from Unreal MCP `execute_python`."
    )


def _surface_check_script(root: Path) -> Path:
    """Use check_ride_surface.py when present (road districts), otherwise check_walk_surface.py (pedestrian plazas)."""
    ride_script = root / "Tools/unreal/check_ride_surface.py"
    if ride_script.is_file():
        return ride_script
    walk_script = root / "Tools/unreal/check_walk_surface.py"
    if walk_script.is_file():
        return walk_script
    raise FileNotFoundError(
        f"Missing surface check script: neither {ride_script} nor {walk_script} exists."
    )


def _apply_weather(preset: str, district: str):
    setup = Path(__file__).with_name("setup_weather.py")
    return runpy.run_path(str(setup), init_globals={"CAPTURE_PRESET": preset, "CAPTURE_DISTRICT": district})["RESULT"]


def _exec_console(cmd: str):
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world:
        unreal.SystemLibrary.execute_console_command(world, cmd)


def _view_to_transform(view: dict) -> dict:
    x, y, z = (float(v) for v in view["xyz"])
    if "target_xyz" in view:
        tx, ty, tz = (float(v) for v in view["target_xyz"])
        dx, dy, dz = tx - x, ty - y, tz - z
        horiz = max(1e-6, math.hypot(dx, dy))
        # ENU (+X east, +Y north, +Z up) -> UE (+X east, +Y south, +Z up)
        ue_dx, ue_dy = dx, -dy
        yaw = math.degrees(math.atan2(ue_dy, ue_dx))
        pitch = math.degrees(math.atan2(dz, horiz))
    else:
        yaw = float(view["heading_deg"]) - 90.0
        pitch = float(view.get("pitch_deg", 0.0))
    return {
        "translation": {"x": 100.0 * x, "y": -100.0 * y, "z": 100.0 * z},
        "rotation": {"pitch": pitch, "yaw": yaw, "roll": float(view.get("roll_deg", 0.0))},
        "scale3D": {"x": 1.0, "y": 1.0, "z": 1.0},
    }


def _bounds_in_view(transform, center, extent, fov, aspect):
    """Conservative frustum-plane test for the placed landmark's world-space box."""
    p, y, r = (math.radians(transform["rotation"][k]) for k in ("pitch", "yaw", "roll"))
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    forward = (cp * cy, cp * sy, sp)
    right = (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)
    up = (-cr * sp * cy - sr * sy, sr * cy - cr * sp * sy, cr * cp)
    tan_x = math.tan(math.radians(fov) / 2)
    planes = [forward]
    for axis, angle in ((right, tan_x), (up, tan_x / aspect)):
        for sign in (-1, 1):
            planes.append(tuple(f * angle + sign * a for f, a in zip(forward, axis)))
    delta = [getattr(center, k) - transform["translation"][k] for k in "xyz"]
    half = (extent.x, extent.y, extent.z)
    return all(sum(n * d + abs(n) * h for n, d, h in zip(plane, delta, half)) >= 0 for plane in planes)


def _check_camera(camera, transform, view_id):
    moved = any(abs(camera["location"][axis] - transform["translation"][axis]) > 0.1 for axis in "xyz")
    rotated = any(abs((camera["rotation"][axis] - angle + 180) % 360 - 180) > 0.05
                  for axis, angle in transform["rotation"].items())
    if camera["projectionMode"] != "Perspective" or moved or rotated:
        raise ValueError(f"Viewport failed to reach {view_id}: {camera}")


def _load_font(size: int):
    from PIL import ImageFont

    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _compose_sheet(panels: list[tuple[str, bytes]], header: str, out_path: Path, cols: int = 2, cell_w: int = 1184, cell_h: int = 666):
    from PIL import Image, ImageDraw

    pad = 16
    label_h = 34
    header_h = 54
    rows = max(1, math.ceil(len(panels) / cols))
    total_w = cols * cell_w + (cols + 1) * pad
    total_h = header_h + rows * (cell_h + label_h + pad) + pad

    canvas = Image.new("RGB", (total_w, total_h), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    f_hdr = _load_font(24)
    f_lbl = _load_font(18)

    draw.rectangle([0, 0, total_w, header_h], fill=(24, 28, 36))
    draw.text((pad, 13), header, fill=(240, 242, 248), font=f_hdr)

    for idx, (label, img_bytes) in enumerate(panels):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = header_h + r * (cell_h + label_h + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + label_h], fill=(30, 34, 44))
        draw.text((x0 + 10, y0 + 6), label, fill=(235, 238, 245), font=f_lbl)

        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        if im.size != (cell_w, cell_h):
            im = im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0, y0 + label_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92, optimize=True)
    return str(out_path)


async def _compose_sheet_async(panels: list[tuple[str, bytes]], header: str, out_path: Path, cols: int = 2, cell_w: int = 1184, cell_h: int = 666):
    try:
        import PIL  # noqa: F401
        return _compose_sheet(panels, header, out_path, cols=cols, cell_w=cell_w, cell_h=cell_h)
    except ImportError:
        pass

    tmp_dir = out_path.parent / f"_tmp_{out_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    manifest_panels = []
    try:
        for idx, (label, img_bytes) in enumerate(panels):
            img_file = tmp_dir / f"panel_{idx:02d}.png"
            img_file.write_bytes(img_bytes)
            manifest_panels.append({"label": label, "path": str(img_file)})
        manifest_path = tmp_dir / "manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "header": header,
                    "out_path": str(out_path),
                    "cols": cols,
                    "cell_w": cell_w,
                    "cell_h": cell_h,
                    "panels": manifest_panels,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        script_path = str(Path(__file__).resolve())
        uv_exe = shutil.which("uv")
        if os.environ.get("USC_PILLOW_PYTHON"):
            cmd = [os.environ["USC_PILLOW_PYTHON"]]
        elif uv_exe:
            cmd = [uv_exe, "run", "--with", "pillow", "python"]
        else:
            cmd = [shutil.which("python") or sys.executable]
        log = tmp_dir / "composer.log"
        # The editor drives asyncio on Slate ticks. It need not provide a subprocess transport.
        with log.open("wb") as output, subprocess.Popen(
                [*cmd, script_path, "--compose", str(manifest_path)], stdout=output, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            while proc.poll() is None:
                await asyncio.sleep(0.1)
        if proc.returncode:
            raise RuntimeError(f"Sheet composer failed (rc={proc.returncode}): {log.read_text(encoding='utf-8', errors='replace')}")
        return str(out_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


async def _ensure_not_in_pie():
    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if le.is_in_play_in_editor():
        le.editor_request_end_play()
        for _ in range(30):
            await asyncio.sleep(0.2)
            if not le.is_in_play_in_editor():
                break
        if le.is_in_play_in_editor():
            raise RuntimeError("PIE still running; cannot capture the editor world")


async def capture_sheets(
    call_tool,
    asset_id: str,
    slug: str,
    title: str | None = None,
    cameras: list[dict] | None = None,
    cameras_json: str | None = None,
    presets: tuple[str, ...] = ("clear_afternoon", "rain_night"),
    restore_preset: str = "clear_afternoon",
    cols: int = 2,
    save_individuals: bool = False,
    review_run: str | None = None,
    district: str | None = None,
    expected_views: int = 8,
):
    district = district or os.environ.get("USC_DISTRICT", "equad")
    call_tool = _resolve_call_tool(call_tool)
    if cameras is None:
        if not cameras_json:
            raise ValueError("Provide either `cameras` list or `cameras_json` file path.")
        cameras = json.loads(Path(cameras_json).read_text(encoding="utf-8"))
    if not cameras:
        raise ValueError("`cameras` must contain at least one view.")

    await _ensure_not_in_pie()
    out_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Setup"
    root = Path(__file__).resolve().parents[2]
    sheets = {}
    if review_run:
        evidence = runpy.run_path(str(root / "Tools/workflows/landmark_evidence.py"))
        out_dir = evidence["review_dir"](root, asset_id, review_run)
        imported = evidence["read_json"](out_dir / "import.json")
        meshes = list((root / "Art/Source").glob(f"*/{asset_id}/asset.json"))
        if len(meshes) != 1:
            raise ValueError(f"Expected one manifest for {asset_id}")
        manifest = evidence["read_json"](meshes[0])
        if imported["asset_id"] != asset_id or imported["run_id"] != review_run:
            raise ValueError("Capture does not match this import")
        presets = evidence["normalize_presets"](presets)
        if restore_preset != "clear_afternoon":
            raise ValueError("Batch review requires clear_afternoon restoration")
        if expected_views not in (4, 6, 8):
            raise ValueError(f"Batch review expected_views must be 4, 6, or 8, got {expected_views}")
        if len(cameras) != expected_views or len({json.dumps(_view_to_transform(v), sort_keys=True) for v in cameras}) != expected_views:
            raise ValueError(f"Batch review requires {expected_views} different viewpoints")
        input_digest = evidence["digest"](out_dir / "import.json")
        replay = root / "Tools/unreal" / ("setup_" + asset_id.split("_", 1)[1] + "_lookdev.py")
        replay_digest = evidence["digest"](replay)
        (out_dir / "review.json").unlink(missing_ok=True)
        actors = {a.get_actor_label(): a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()}
        subject = actors.get("props_" + asset_id)
        if subject is None or "blk_" + district not in actors:
            raise ValueError(f"Open the level containing {asset_id} and blk_{district} before review")
        mesh = unreal.load_asset(imported["asset"])
        if not mesh or mesh.get_num_vertices(0) != imported["verts"] or mesh.get_num_sections(0) != imported["render_sections"]:
            raise ValueError("Live mesh differs from import")
        # Capture the actual outcome of the delivered replay in this world and this attempt.
        del actors, subject, mesh
        replay_ns = runpy.run_path(str(replay), run_name="__main__")
        replay_result = replay_ns.get("RESULT") if isinstance(replay_ns, dict) else None
        replay_meta = {}
        if isinstance(replay_result, dict):
            if "atlas_sync" in replay_result:
                replay_meta["atlas_sync"] = replay_result["atlas_sync"]
            if "lighting" in replay_result:
                replay_meta["lighting"] = replay_result["lighting"]
        subject = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
                       if a.get_actor_label() == "props_" + asset_id)
        center, extent = subject.get_actor_bounds(False)
        render = None
        if manifest["ue"].get("split_translucency"):
            inspect_parts = runpy.run_path(str(root / "Tools/unreal/landmark_render_parts.py"))["verify_placed"]
            render = inspect_parts(manifest)
        elif manifest["ue"].get("nanite"):
            component = subject.get_editor_property("instances")
            supported = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
            for i in range(component.get_num_materials()):
                material = component.get_material(i)
                if not material or material.get_blend_mode() not in supported:
                    raise ValueError(f"Unsupported material on the Nanite body of {asset_id} at slot {i}")
        del subject
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {}
    try:
        _exec_console("ShowFlag.BillboardSprites 0")
        _exec_console(f"{TIME_SLICE_CVAR} 0")
        # Speed up Lumen Surface Cache direct lighting & radiosity refresh so distant camera teleports
        # across 8-stop day->night transitions converge 100% with zero stale daylight patches.
        for cvar, fast_val, _ in LUMEN_FAST_CONVERGE_CVARS:
            _exec_console(f"{cvar} {fast_val}")

        for preset in presets:
            applied = _apply_weather(preset, district)
            if not applied or applied["preset"] != preset:
                raise RuntimeError(f"Weather application failed for {preset}")
            # Yield briefly so Slate clears any save-dialog modal occlusion from setup_weather.py
            for _ in range(15):
                await asyncio.sleep(0.2)
                vps = await call_tool("SceneCaptureToolset.SceneCaptureToolset.ListEditorViewports")
                if any(v.get("bIsVisible") for v in vps):
                    break
            # Hard-flush both Lumen Surface Cache cards and Radiance Cache clipmaps for 1 frame so
            # 100,000 lux daylight radiance NEVER ghosts as blue/white blotches into 0.45 lux rain_night.
            _exec_console("r.LumenScene.SurfaceCache.Reset 1")
            _exec_console("r.Lumen.ScreenProbeGather.RadianceCache 0")
            tf0 = _view_to_transform(cameras[0])
            await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport", captureTransform=tf0)
            _exec_console("r.LumenScene.SurfaceCache.Reset 0")
            _exec_console("r.Lumen.ScreenProbeGather.RadianceCache 1")
            await asyncio.sleep(SETTLE_SECONDS)

            panels = []
            views = []
            for idx, view in enumerate(cameras):
                tf = _view_to_transform(view)
                if idx == 0:
                    warmup = FIRST_VIEW_WARMUP.get(preset, 28)
                else:
                    warmup = NEXT_VIEW_WARMUP.get(preset, 18) if isinstance(NEXT_VIEW_WARMUP, dict) else int(NEXT_VIEW_WARMUP)
                for _ in range(warmup):
                    await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport", captureTransform=tf)
                res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport", captureTransform=tf)
                if review_run:
                    camera = res["metadata"]["camera"]
                    _check_camera(camera, tf, view.get("id", idx + 1))
                    if not _bounds_in_view(tf, center, extent, camera["fOV"], res["width"] / res["height"]):
                        raise ValueError(f"View {idx + 1} does not frame {asset_id}")
                raw = base64.b64decode(res["image"]["data"])
                label = view.get("label") or f"{idx + 1}. View {idx + 1}"
                panels.append((label, raw))
                views.append({"id": view.get("id") or label, "transform": tf,
                              "sha256": hashlib.sha256(raw).hexdigest()})
                if save_individuals:
                    (out_dir / f"O-{slug}-{preset}-{idx + 1:02d}.png").write_bytes(raw)

            suffix = "rework-verified.jpg" if preset == "clear_afternoon" else ("night-verified.jpg" if "night" in preset else f"{preset}-verified.jpg")
            sheet_path = out_dir / (f"{preset}.jpg" if review_run else f"O-{slug}-{suffix}")
            tag = "DAY: clear_afternoon" if preset == "clear_afternoon" else f"CONVERGED {preset.upper()}"
            hdr = f"{title or asset_id} [{tag} | {len(cameras)} Angles]"
            outputs[preset] = await _compose_sheet_async(panels, hdr, sheet_path, cols=cols)
            if review_run:
                sheets[preset] = {"preset": applied["preset"], "views": views, "sha256": evidence["digest"](sheet_path)}
    finally:
        _exec_console("r.Lumen.ScreenProbeGather.RadianceCache 1")
        for cvar, _, default_val in LUMEN_FAST_CONVERGE_CVARS:
            _exec_console(f"{cvar} {default_val}")
        _exec_console(f"{TIME_SLICE_CVAR} 1")
        _exec_console("ShowFlag.BillboardSprites 1")
        if restore_preset:
            restored = _apply_weather(restore_preset, district)

    if review_run:
        surface_script = _surface_check_script(root)
        ride = runpy.run_path(str(surface_script), init_globals={"REVIEW_DISTRICT": district})["RESULT"]
        collision = runpy.run_path(str(root / "Tools/unreal/landmark_collision.py"))["verify_placed"](manifest, district)
        utils = unreal.EditorLoadingAndSavingUtils
        dirty = list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
        receipt = {
            "run_id": review_run, "asset_id": asset_id, "district": district, "import_digest": input_digest,
            "script_digest": replay_digest, "replay_meta": replay_meta,
            "presets": list(presets), "expected_views": expected_views,
            "sheets": sheets, "ride": ride, "walk_surface": ride,
            "collision": collision, "render_parts": render,
            "dirty_packages": [p.get_name() for p in dirty], "restored_preset": restored["preset"],
            "in_pie": unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor(),
        }
        evidence["save_json"](out_dir / "review.json", receipt)

    return {
        "asset_id": asset_id,
        "slug": slug,
        "sheets": outputs,
        "restored_preset": restore_preset,
    }


def _cli_compose(manifest_path: str):
    data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    panels = [(p["label"], Path(p["path"]).read_bytes()) for p in data["panels"]]
    out = _compose_sheet(
        panels,
        header=data["header"],
        out_path=Path(data["out_path"]),
        cols=int(data.get("cols", 2)),
        cell_w=int(data.get("cell_w", 1184)),
        cell_h=int(data.get("cell_h", 666)),
    )
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compose", help="Compose contact sheet from JSON manifest using Pillow")
    args = parser.parse_args()
    if args.compose:
        _cli_compose(args.compose)
