"""Put each captured view beside its reference photograph.

    uv run --with pillow python Tools/make_comparison.py equad [view_id ...]

Reads every JSON file in Data/City/views/<district>/ and the captures made by Tools/unreal/capture_views.py
in Game/Saved/Views/. Each capture is cropped from the editor viewport's field of view to the
view's registered horizontal field of view, and to the reference's aspect ratio when there is a
reference image. Output: Game/Saved/Views/<id>_compare.png, reference on the left, game on the
right. Without a reference image the cropped capture is written alone.

Reference images are not in the repository: a view's reference.file is a path below the data
root (USC_DATA_ROOT, default E:/USCViterbiData), normally refs/<district>/<name>.
"""

import hashlib
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image

from view_projection import checked_rect, crop_box

REPO = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("USC_DATA_ROOT", "E:/USCViterbiData"))
HEIGHT = 900


def crop_to_fov(image, captured_fov, wanted_fov, aspect, principal_point=(0.5, 0.5)):
    view = {"fov_deg": wanted_fov, "principal_point_fraction": principal_point}
    return image.crop(crop_box(view, (0, 0, *image.size), captured_fov, aspect))


def _same_frame(view, recorded):
    wanted = recorded.get("wanted_fov_deg", recorded.get("fov_deg"))
    if wanted is None or not math.isclose(view["fov_deg"], wanted, abs_tol=1e-5):
        return False
    point = view.get("principal_point_fraction", (0.5, 0.5))
    previous = recorded.get("principal_point_fraction", (0.5, 0.5))
    return len(previous) == 2 and all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(point, previous))


def registered_frame(image, record, view, reference_aspect=None):
    recorded_view = record.get("view", record)
    if recorded_view.get("id", view["id"]) != view["id"]:
        raise ValueError("Camera record belongs to another view")
    actual = record.get("actual", {})
    roll = actual.get("rotation", {}).get("roll", record.get("roll_deg"))
    if roll is not None and abs((roll - view.get("roll_deg", 0) + 180) % 360 - 180) > 0.01:
        raise ValueError("Registered roll has changed. Recapture this view.")

    if "image_crop_px" in record:
        # Historical photo-fit exports store the cropped PNG; coordinates refer to its larger source.
        box = checked_rect(record["image_crop_px"], record["uncropped_size"])
        framed_size = (box[2] - box[0], box[3] - box[1])
        if not _same_frame(view, record):
            raise ValueError("Photo framing changed since the cropped PNG was made. Recapture this view.")
        if reference_aspect and abs(framed_size[0] - framed_size[1] * reference_aspect) > 1 + reference_aspect:
            raise ValueError("The current reference aspect differs from the cropped PNG. Recapture this view.")
        if image.size == framed_size:
            return image
        if image.size == tuple(record["uncropped_size"]):
            return image.crop(box)
        raise ValueError("PNG dimensions match neither the recorded crop nor its original viewport")

    # Both raw formats exist on disk: the generic width/height/FOV sidecar and EQuad's native/actual/crop.
    native = record["native"] if "native" in record else (record["width"], record["height"])
    if tuple(native) != image.size:
        raise ValueError(f"PNG dimensions {image.size} differ from the camera record {tuple(native)}")
    rect = checked_rect(record.get("view_rect_px", (0, 0, *image.size)), image.size)
    if reference_aspect is None and "crop" in record:
        stored_box = checked_rect(record["crop"], image.size)
        if _same_frame(view, recorded_view):
            return image.crop(stored_box)
        width, height = stored_box[2] - stored_box[0], stored_box[3] - stored_box[1]
        reference_aspect = record.get("frame_aspect", width / height)
    aspect = reference_aspect or (rect[2] - rect[0]) / (rect[3] - rect[1])
    fov = record["captured_fov_deg"] if "captured_fov_deg" in record else actual["fOV"]
    return image.crop(crop_box(view, rect, fov, aspect))


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    district, wanted = sys.argv[1], set(sys.argv[2:])
    registry = {"views": [view for file in sorted((REPO / "Data" / "City" / "views" / district).glob("*.json"))
                          for view in json.loads(file.read_text(encoding="utf-8"))["views"]]}
    folder = REPO / "Game" / "Saved" / "Views"
    written = []
    failed = False
    for view in registry["views"]:
        if wanted and view["id"] not in wanted:
            continue
        capture, record = folder / f"{view['id']}.png", folder / f"{view['id']}.json"
        if not capture.exists() or not record.exists():
            print(f"{view['id']}: not captured yet")
            continue
        metadata = json.loads(record.read_text(encoding="utf-8"))
        reference_file = (view.get("reference") or {}).get("file")
        reference = DATA_ROOT / reference_file if reference_file else None
        if reference is not None and reference.exists():
            with Image.open(reference) as source:
                photo = source.convert("RGB")
        else:
            photo = None
            if reference is not None:
                print(f"{view['id']}: reference image not found at {reference}")
        try:
            with capture.open("rb") as stream:
                if "png_sha256" in metadata:
                    if hashlib.sha256(stream.read()).hexdigest() != metadata["png_sha256"]:
                        raise ValueError("PNG hash differs from its camera record. Recapture this view.")
                    stream.seek(0)
                with Image.open(stream) as source:
                    photo_aspect = photo.width / photo.height if photo else None
                    game = registered_frame(source, metadata, view, photo_aspect).convert("RGB")
        except ValueError as exc:
            print(f"{view['id']}: {exc}", file=sys.stderr)
            failed = True
            continue
        if view.get("roll_deg") and not any(key in metadata for key in ("actual", "roll_deg", "image_crop_px")):
            print(f"{view['id']}: legacy camera record has no measured roll; verify this angle on recapture")
        aspect = photo.width / photo.height if photo else game.width / game.height
        game = game.resize((round(HEIGHT * aspect), HEIGHT), Image.LANCZOS)
        if photo is None:
            sheet = game
        else:
            photo = photo.resize((round(HEIGHT * aspect), HEIGHT), Image.LANCZOS)
            sheet = Image.new("RGB", (photo.width + game.width + 8, HEIGHT), "white")
            sheet.paste(photo, (0, 0))
            sheet.paste(game, (photo.width + 8, 0))
        target = folder / f"{view['id']}_compare.png"
        sheet.save(target)
        written.append(str(target))
        print(f"{view['id']}: {target}")
    return 0 if written and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
