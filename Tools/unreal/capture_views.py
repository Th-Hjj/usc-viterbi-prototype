"""Capture the registered comparison views of the open level.

Run in the editor through MCP execute_python, with the level open and its window visible:

    import runpy
    tool = runpy.run_path(r"<repo>/Tools/unreal/capture_views.py")
    await tool["main"](call_tool, ids=["equad.e-entrance.south"])   # ids=None captures every view

Views are registered in the JSON files of Data/City/views/<district>/ (USC_DISTRICT, default "equad");
every file there is read, so each kind of work can keep its own list.
Each capture goes to Game/Saved/Views/<id>.png. The editor renders an overscanned frame at the
registered pose including roll. Its JSON records the measured lens and offset crop for
Tools/make_comparison.py. Reference images use USC_DATA_ROOT (default E:/USCViterbiData).

The level is captured as it stands: apply the weather you want first (setup_weather.py).
An MCP call times out after about a minute, so capture a few views per call.
"""

import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

import unreal

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "Tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from view_projection import camera_transform, capture_rect, crop_box, perspective_camera, viewport_fov

DISTRICT = os.environ.get("USC_DISTRICT", "equad")
WARM_UP_FRAMES = 12
CAPTURE = "SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport"


def _reference_size(path):
    """Read photo dimensions inside stock UE Python without importing a texture or decoding its pixels."""
    with path.open("rb") as source:
        header = source.read(32)
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            return struct.unpack_from(">II", header, 16)
        if header.startswith((b"GIF87a", b"GIF89a")):
            return struct.unpack_from("<HH", header, 6)
        if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
            chunk = header[12:16]
            if chunk == b"VP8X":
                return (1 + int.from_bytes(header[24:27], "little"), 1 + int.from_bytes(header[27:30], "little"))
            if chunk == b"VP8L" and header[20:21] == b"\x2f":
                dimensions = int.from_bytes(header[21:25], "little")
                return 1 + (dimensions & 0x3fff), 1 + ((dimensions >> 14) & 0x3fff)
            if chunk == b"VP8 " and header[23:26] == b"\x9d\x01\x2a":
                width, height = struct.unpack_from("<HH", header, 26)
                return width & 0x3fff, height & 0x3fff
        if header.startswith(b"\xff\xd8"):
            source.seek(2)
            while source.read(1) == b"\xff":
                marker = source.read(1)
                while marker == b"\xff":
                    marker = source.read(1)
                if not marker or marker in (b"\xd9", b"\xda"):
                    break
                if marker == b"\x01" or 0xd0 <= marker[0] <= 0xd8:
                    continue
                length = int.from_bytes(source.read(2), "big")
                if length < 2:
                    break
                # JPEG start-of-frame segments store precision, height, width before the components.
                if 0xc0 <= marker[0] <= 0xcf and marker[0] not in (0xc4, 0xc8, 0xcc):
                    height, width = struct.unpack(">xHH", source.read(5))
                    return width, height
                source.seek(length - 2, 1)
    # Optional support for formats beyond the project's JPEG, PNG, GIF and WebP reference library.
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError(f"Cannot read reference dimensions from {path}") from exc
    with Image.open(path) as image:
        return image.size


async def _capture_view(call_tool, level, key, view, aspect, warm_up):
    transform = camera_transform(view)
    level.set_level_viewport_camera_info(unreal.Vector(**transform["translation"]),
                                         unreal.Rotator(**transform["rotation"]), key)
    first = await call_tool(CAPTURE, captureTransform=transform)
    rect = capture_rect(first)
    if aspect is None:
        aspect = (rect[2] - rect[0]) / (rect[3] - rect[1])
    lens = viewport_fov(view, rect, aspect, current_setting=level.get_level_viewport_fov(key),
                        measured_fov=perspective_camera(first)["fOV"])
    level.set_level_viewport_fov(lens, key)
    level.editor_invalidate_viewports()
    for _ in range(warm_up):
        await call_tool(CAPTURE, captureTransform=transform)
        await asyncio.sleep(0)
    result = await call_tool(CAPTURE, captureTransform=transform)
    camera = perspective_camera(result)
    rect = capture_rect(result)
    fov = camera["fOV"]
    crop = crop_box(view, rect, fov, aspect)
    png = base64.b64decode(result["image"]["data"], validate=True)
    return png, {
        "id": view["id"], "width": result["width"], "height": result["height"],
        "captured_fov_deg": fov, "wanted_fov_deg": view["fov_deg"],
        "roll_deg": view.get("roll_deg", 0.0),
        "principal_point_fraction": view.get("principal_point_fraction", [0.5, 0.5]),
        "actual": camera, "view_rect_px": rect, "crop": crop, "frame_aspect": aspect,
        "png_sha256": hashlib.sha256(png).hexdigest(),
    }


async def main(call_tool, ids=None, warm_up=WARM_UP_FRAMES):
    registered = [view for file in sorted((REPO / "Data" / "City" / "views" / DISTRICT).glob("*.json"))
                  for view in json.loads(file.read_text(encoding="utf-8"))["views"]]
    views = [view for view in registered if ids is None or view["id"] in ids]
    missing = sorted(set(ids or []) - {view["id"] for view in views})
    if missing:
        raise RuntimeError(f"No such view: {missing}")
    out_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "Views"
    out_dir.mkdir(parents=True, exist_ok=True)
    data_root = Path(os.environ.get("USC_DATA_ROOT", "E:/USCViterbiData"))
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    key = level.get_active_viewport_config_key()
    old_pose = level.get_level_viewport_camera_info(key)
    old_fov = level.get_level_viewport_fov(key)
    if not old_pose or not old_fov:
        raise RuntimeError("No active perspective level viewport available for registered photo capture")
    done = []
    try:
        for view in views:
            view_id = view["id"]
            filename = (view.get("reference") or {}).get("file")
            aspect = None
            if filename and (data_root / filename).is_file():
                width, height = _reference_size(data_root / filename)
                if width <= 0 or height <= 0:
                    raise ValueError(f"{view_id}: invalid reference dimensions {width} x {height}")
                aspect = width / height
            png, record = await _capture_view(call_tool, level, key, view, aspect, warm_up)
            png_temp = out_dir / f"{view_id}.png.tmp"
            record_temp = out_dir / f"{view_id}.json.tmp"
            try:
                png_temp.write_bytes(png)
                record_temp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
                record_temp.replace(out_dir / f"{view_id}.json")
                png_temp.replace(out_dir / f"{view_id}.png")
            finally:
                png_temp.unlink(missing_ok=True)
                record_temp.unlink(missing_ok=True)
            done.append(view_id)
    finally:
        level.set_level_viewport_fov(old_fov, key)
        level.set_level_viewport_camera_info(*old_pose, key)
        level.editor_invalidate_viewports()
    return {"captured": done, "folder": str(out_dir)}
