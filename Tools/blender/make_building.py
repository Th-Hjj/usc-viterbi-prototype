"""Build one building asset from its manifest. USC_LANDMARK_PASS=massing builds the silhouette pass only.

Usage (from the repository root):
    blender --background --python Tools/blender/make_building.py -- --manifest Art/Source/landmarks/<asset_id>/asset.json

Each building has its own module `Tools/blender/<slug>_facade.py`, where <slug> is the asset id without
the `lm_` prefix. The module exports one of:
    build_asset(mesh, asset)            called once with the whole manifest
    build_<slug>(mesh, part, slots)     called once per entry of source.parameters.parts
A building never edits this file or another building's module; shared pieces live in facade_grid.py,
facade_elements.py, landmark_geometry.py and mesh_kit.py.
"""
import importlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_kit import begin, finish
from landmark_geometry import uv_metres
from facade_elements import slots_of
from portal_clearance import portals_for


def load_facade_plugin(asset_id):
    """Return ('asset' | 'part', callable) for the building's own module, or (None, None)."""
    slug = asset_id[3:] if asset_id.startswith('lm_') else asset_id
    name = f'{slug}_facade'
    if not (Path(__file__).resolve().parent / f'{name}.py').exists():
        return None, None
    module = importlib.import_module(name)
    if hasattr(module, 'build_asset'):
        return 'asset', module.build_asset
    part_fn = getattr(module, f'build_{slug}', None)
    return ('part', part_fn) if callable(part_fn) else (None, None)


def make(mesh, asset):
    asset_id = asset['asset_id']
    mode, build = load_facade_plugin(asset_id)
    if mode is None:
        slug = asset_id[3:] if asset_id.startswith('lm_') else asset_id
        raise SystemExit(f'{asset_id}: no Tools/blender/{slug}_facade.py exporting build_asset or build_{slug}')
    portals_for(mesh, asset)
    if mode == 'asset':
        build(mesh, asset)
        return
    slots = slots_of(asset)
    for part in asset['source']['parameters']['parts']:
        part['_anchor'] = asset['source']['parameters']['anchor']
        build(mesh, part, slots)


if __name__ == '__main__':
    path, asset, mesh = begin()
    mesh.uv_faces = {}
    make(mesh, asset)
    finish(path, asset, mesh, 200000, lambda obj: uv_metres(mesh, obj))
