"""Shared LookDev reliability helpers for UE 5.9 scripts (CAL-03).

Guarantees:
1. Hash-tracked PNG texture sync (`ensure_texture_synced`): automatically reimports a Texture2D whenever
   the source PNG bytes on disk change (comparing SHA-256 against UE asset metadata tag `USC.SourcePngSha256`
   and a local digest cache), eliminating stale sign atlases across LookDev reruns.
2. Consistent replay digest recording under `Game/Saved/Setup/lookdev_digests/` so review receipts bind
   exact PNG SHA-256 digests and actual LightFunction assignments.
"""

import hashlib
import json
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

REPO = Path(__file__).resolve().parents[2]
DIGEST_DIR = REPO / "Game/Saved/Setup/lookdev_digests"
META_KEY_SHA256 = "USC.SourcePngSha256"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _digest_cache_path(tex_folder: str, tex_name: str) -> Path:
    safe = (tex_folder.strip("/").replace("/", "__") + "__" + tex_name)
    return DIGEST_DIR / f"{safe}.json"


def _read_cached_sha(tex, tex_folder: str, tex_name: str) -> str | None:
    if tex is not None and unreal is not None:
        try:
            tag = unreal.EditorAssetLibrary.get_metadata_tag(tex, META_KEY_SHA256)
            if tag:
                return str(tag).strip()
        except Exception:
            pass
    cache = _digest_cache_path(tex_folder, tex_name)
    if cache.is_file():
        try:
            return json.loads(cache.read_text(encoding="utf-8")).get("png_sha256")
        except Exception:
            pass
    return None


def _write_cached_sha(tex, tex_folder: str, tex_name: str, png_path: Path, digest: str) -> bool:
    meta_updated = False
    if tex is not None and unreal is not None:
        try:
            unreal.EditorAssetLibrary.set_metadata_tag(tex, META_KEY_SHA256, digest)
            meta_updated = True
        except Exception:
            pass
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    _digest_cache_path(tex_folder, tex_name).write_text(
        json.dumps(
            {
                "texture": f"{tex_folder}/{tex_name}",
                "png_path": str(png_path),
                "png_sha256": digest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return meta_updated


def ensure_texture_synced(
    png_path: Path,
    tex_folder: str,
    tex_name: str,
    *,
    srgb: bool = True,
    compression=None,
    lod_group=None,
    never_stream: bool = True,
    clamp: bool = True,
    force: bool = False,
) -> tuple:
    """Import or reimport `png_path` into `tex_folder/tex_name` whenever the PNG SHA-256 changes.

    Returns `(Texture2D, sync_info_dict)`.
    """
    if unreal is None:
        raise RuntimeError("ensure_texture_synced must run inside Unreal Editor")
    if not png_path.is_file():
        raise FileNotFoundError(f"Missing source texture PNG: {png_path}")

    eal = unreal.EditorAssetLibrary
    tex_path = f"{tex_folder}/{tex_name}"
    current_sha = sha256_file(png_path)
    existed = eal.does_asset_exist(tex_path)
    existing_tex = unreal.load_asset(tex_path) if existed else None
    previous_sha = _read_cached_sha(existing_tex, tex_folder, tex_name) if existed else None

    needs_import = force or (not existed) or (previous_sha != current_sha)
    if needs_import:
        if not eal.does_directory_exist(tex_folder):
            eal.make_directory(tex_folder)
        task = unreal.AssetImportTask()
        task.filename = str(png_path)
        task.destination_path = tex_folder
        task.destination_name = tex_name
        task.replace_existing = True
        task.automated = True
        task.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    tex = unreal.load_asset(tex_path)
    if not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"Missing Texture2D after import: {tex_path}")

    if compression is None:
        compression = unreal.TextureCompressionSettings.TC_DEFAULT
    if lod_group is None:
        lod_group = unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR

    desired = [
        ("srgb", bool(srgb)),
        ("compression_settings", compression),
        ("lod_group", lod_group),
        ("never_stream", bool(never_stream)),
    ]
    if clamp:
        desired.extend(
            [
                ("address_x", unreal.TextureAddress.TA_CLAMP),
                ("address_y", unreal.TextureAddress.TA_CLAMP),
            ]
        )

    changed = False
    for prop, val in desired:
        if tex.get_editor_property(prop) != val:
            tex.set_editor_property(prop, val)
            changed = True

    if needs_import or previous_sha != current_sha:
        if _write_cached_sha(tex, tex_folder, tex_name, png_path, current_sha):
            changed = True

    if changed or needs_import:
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"Failed to save synced texture {tex_path}")

    return tex, {
        "texture_path": tex_path,
        "png_path": str(png_path),
        "png_sha256": current_sha,
        "previous_sha256": previous_sha,
        "reimported": bool(needs_import),
    }


def write_replay_receipt(asset_id: str, payload: dict) -> str:
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    out = DIGEST_DIR / f"{asset_id}_replay.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(out)
