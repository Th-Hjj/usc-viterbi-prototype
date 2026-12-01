"""Pinhole projection shared by the live viewport capture and the photo comparison."""

import math


def camera_transform(view):
    x, y, z = view["xyz"]
    return {
        "translation": {"x": 100 * x, "y": -100 * y, "z": 100 * z},
        "rotation": {"pitch": view["pitch_deg"], "yaw": view["heading_deg"] - 90,
                     "roll": view.get("roll_deg", 0.0)},
        "scale3D": {"x": 1.0, "y": 1.0, "z": 1.0},
    }


def capture_rect(result):
    """Use the rendered camera rectangle, which can be smaller than the PNG in a letterboxed viewport."""
    width, height = result["width"], result["height"]
    metadata = result["metadata"]
    if "viewRectMin" in metadata and "viewRectMax" in metadata:
        lo, hi = metadata["viewRectMin"], metadata["viewRectMax"]
        rect = (lo["x"], lo["y"], hi["x"], hi["y"])
    else:
        rect = (0, 0, width, height)
    return checked_rect(rect, (width, height))


def perspective_camera(result):
    camera = result["metadata"].get("camera")
    if not camera or camera.get("projectionMode") != "Perspective":
        raise ValueError("The active viewport must report a perspective camera")
    return camera


def checked_rect(rect, size):
    left, top, right, bottom = rect
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError(f"Image rectangle {tuple(rect)} is outside the {size[0]} x {size[1]} capture")
    return tuple(rect)


def _half_fov_tangent(degrees):
    if not 0 < degrees < 180:
        raise ValueError(f"Horizontal FOV must be in (0, 180) degrees, got {degrees}")
    return math.tan(math.radians(degrees) / 2)


def _photo_frame(view, aspect):
    cx, cy = view.get("principal_point_fraction", (0.5, 0.5))
    if not all(math.isfinite(x) for x in (cx, cy, aspect)) or aspect <= 0:
        raise ValueError(f"Invalid photo frame: principal point {(cx, cy)}, aspect {aspect}")
    return _half_fov_tangent(view["fov_deg"]), cx, cy


def viewport_fov(view, rect, aspect, *, current_setting=None, measured_fov=None):
    """Overscan enough to fit the offset photo around the viewport's centred optical axis."""
    tangent, cx, cy = _photo_frame(view, aspect)
    left, top, right, bottom = rect
    viewport_aspect = (right - left) / (bottom - top)
    scale = max(2 * max(cx, 1 - cx), 2 * max(cy, 1 - cy) * viewport_aspect / aspect)
    # An editor viewport can maintain the vertical FOV. Its lens setting and measured
    # horizontal FOV then differ by a fixed tangent ratio for this viewport aspect.
    if current_setting is not None:
        scale *= _half_fov_tangent(current_setting) / _half_fov_tangent(measured_fov)
    # Keep the original photo-fit margin for pixel rounding. UE accepts 5..170 degrees.
    fov = math.degrees(2 * math.atan(tangent * scale * 1.018))
    return min(170.0, max(5.0, fov))


def crop_box(view, rect, actual_fov, aspect):
    """Return the registered photo window in raw PNG pixels, using the measured horizontal FOV."""
    tangent, cx, cy = _photo_frame(view, aspect)
    left, top, right, bottom = rect
    width = (right - left) * tangent / _half_fov_tangent(actual_fov)
    height = width / aspect
    mid_x, mid_y = (left + right) / 2, (top + bottom) / 2
    box = (round(mid_x - cx * width), round(mid_y - cy * height),
           round(mid_x + (1 - cx) * width), round(mid_y + (1 - cy) * height))
    if not (left <= box[0] < box[2] <= right and top <= box[1] < box[3] <= bottom):
        raise ValueError(f"Registered crop {box} does not fit viewport {tuple(rect)} at "
                         f"{actual_fov:.3f} degrees. Recapture this view with enough overscan.")
    return box
