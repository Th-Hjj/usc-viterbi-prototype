"""On-disk contract between Interchange, the viewport capture and the batch runner."""
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path


PRESETS = ("clear_afternoon", "rain_night")


def digest(path):
    with Path(path).open("rb") as source:
        sha = hashlib.sha256()
        for data in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(data)
        return sha.hexdigest()


def review_dir(root, asset_id, run_id):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", asset_id) or not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("Invalid review asset or run ID")
    return root / "Game/Saved/Setup/landmark_reviews" / asset_id / run_id


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        name = Path(temp.name)
        temp.write(data)
    try:
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def save_json(path, data):
    write_atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def read_json(path):
    return json.loads(path.read_bytes())


def validate(root, manifest, district, run_id, result):
    """Fail closed when a producer, artifact or paired camera no longer matches."""
    aid = manifest["asset_id"]
    folder = review_dir(root, aid, run_id)
    imported = read_json(folder / "import.json")
    capture = read_json(folder / "review.json")
    def require(condition, detail):
        if not condition:
            raise ValueError(f"{aid}: {detail}")

    fbx = (root / manifest["export"]["file"]).resolve(strict=True)
    asset_name = manifest["ue"]["asset_name"]
    ue_path = f"{manifest['ue']['content_path']}/{asset_name}.{asset_name}"
    for record in (imported, capture):
        require(record["asset_id"] == aid and record["run_id"] == run_id, "foreign receipt")
    require(result["asset_id"] == aid and imported["asset"] == ue_path, "unexpected asset")
    require((root / imported["source"]).resolve() == fbx, "wrong FBX source")
    require(digest(fbx) == imported["fbx_sha256"] == result["fbx_sha256"], "FBX hash changed")
    require(capture["import_digest"] == digest(folder / "import.json"), "reimported after capture")
    require(imported["verts"] > 0 and imported["verts"] == result["verts"]
            and imported["render_sections"] > 0, "invalid LOD0 readback")
    script = root / "Tools/unreal" / ("setup_" + re.sub(r"^(lm_|str_)", "", aid) + "_lookdev.py")
    require((root / result["material_script"]).resolve() == script.resolve(), "wrong replay script")
    require(capture["script_digest"] == digest(script), "LookDev script changed after capture")
    compile(script.read_bytes(), str(script), "exec")
    ride, collision = capture["ride"], capture["collision"]
    require(capture["district"] == district and ride["district"] == district, "district mismatch")
    require(ride["status"] == "passed" and ride["failed"] == 0 and ride["samples"] > 0, "ground collision failed")
    require(collision["status"] == "passed" and collision["asset_id"] == aid
            and collision["district"] == district, "asset collision failed")
    require(collision["offline_clearance_status"] == "pass", "delivered geometry intrudes on the street")
    if manifest["ue"].get("split_translucency"):
        pixels = capture["render_parts"]["depth_pixels"]
        require(pixels["nanite_on"] > 0 and pixels["nanite_off"] == 0, "body is using Nanite fallback")
    require(capture["in_pie"] is False and capture["dirty_packages"] == []
            and capture["restored_preset"] == "clear_afternoon", "editor closeout failed")
    require(result["clearance_pass"] and result["ride_surface_pass"] and not result["in_pie"]
            and result["dirty_packages"] == 0, "director reported failed checks")
    require(set(capture["sheets"]) == set(PRESETS), "both weather presets required")
    camera_sets = []
    image_sets = []
    sheet_hashes = set()
    for preset, field in zip(PRESETS, ("day_sheet", "night_sheet")):
        sheet = capture["sheets"][preset]
        path = folder / (preset + ".jpg")
        require((root / result[field]).resolve() == path.resolve(strict=True), "wrong sheet path")
        require(digest(path) == sheet["sha256"] and sheet["preset"] == preset, "sheet mismatch")
        sheet_hashes.add(sheet["sha256"])
        views = sheet["views"]
        poses = [json.dumps(v["transform"], sort_keys=True) for v in views]
        ids = [v["id"] for v in views]
        raw = [v["sha256"] for v in views]
        require(len(views) == len(set(poses)) == len(set(ids)) == len(set(raw)) == 8,
                "eight distinct cameras and rendered panels required")
        camera_sets.append(list(zip(ids, poses)))
        image_sets.append(raw)
    require(camera_sets[0] == camera_sets[1], "day/night viewpoints differ")
    require(len(sheet_hashes) == 2 and all(day != night for day, night in zip(*image_sets)),
            "repeated image between weather presets")


def update_row(path, item, expected, status, details=None):
    # Replace only this row. Preserve other agents' notes and the file's newline convention.
    raw = path.read_bytes()
    lines = raw.decode("utf-8").splitlines(keepends=True)
    matches = []
    for i, line in enumerate(lines):
        cells = line.split("|")
        if len(cells) >= 11 and cells[4].strip(" `") == item["asset_id"]:
            matches.append((i, cells))
    if len(matches) != 1:
        raise ValueError(f"Missing or duplicate queue row for {item['asset_id']}")
    i, cells = matches[0]
    if cells[3].strip(" `") != expected or expected == "done":
        raise ValueError(f"Queue state changed for {item['asset_id']}")
    cells[3] = f" `{status}` "
    for column, value in (details or {}).items():
        cells[column] = " " + " ".join(str(value).splitlines()).replace("|", "／") + " "
    lines[i] = "|".join(cells)
    if raw != path.read_bytes():
        raise RuntimeError("Queue changed during update; retry with the latest file")
    write_atomic(path, "".join(lines).encode("utf-8"))


@contextmanager
def batch_lock(root):
    # An OS file lock is released on cancellation and process exit, including on Windows.
    path = root / "Game/Saved/Setup/landmark_reviews/batch.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as fd:
        if fd.tell() == 0:
            fd.write(b"0")
            fd.flush()
        fd.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("A landmark batch is already using this project") from exc
        yield
