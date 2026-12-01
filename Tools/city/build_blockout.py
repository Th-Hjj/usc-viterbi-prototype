"""Build blockout geometry for a district from normalized data and the attribute layer.

Usage (from the repository root):
    uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_blockout.py <district> [half_extent_m]

Reads Data/City/build/<district>/local.json (run build_local.py first) and
Data/City/normalized/<district>/attributes.json. Writes into
Data/City/build/<district>/ (ignored by Git):
    blockout.json      one triangle mesh per surface kind, local metres,
                       x east, y north, z up; consumed by Tools/blender/make_blockout.py
    ride_surface.json  a report on the ground, sample points with the height the ground
                       has there, and sites for scripted ride tests
    blockout_plan.png  plan with surfaces at their modelled widths

The square of side 2 * half_extent_m around the origin is partitioned into
carriageway, cycle track, kerb, sidewalk and plaza, water and block interior, and
built as one surface without cracks: the road is lowest along every kerb and rises
towards its middle, raised ground is level, and a three-sided ramp leads up at each
crossing. On top of that come lane markings, zebra crossings and a placeholder
fountain, and the positions of street trees, lamps and bus shelters for
Tools/unreal/setup_street_props.py to place as instances. Underground ways
(tunnel=yes) are left out. Tools/city/check_blockout.py checks the result.
"""
import sys
from pathlib import Path

# The generator is the package blockout/ beside this file; its stages are listed in blockout/pipeline.py.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

# The helpers that used to live in this file, still importable from here.
from blockout.buildings import CURTAIN_WALL_FRAME, FACADE_STYLES, WALL_PALETTE, facade_of, tower_shapes, wall_color
from blockout.constants import COLORS, CROSSWALK_WIDTH_M, DASH_M, GAP_M, LINE_WIDTH_M, MARKED, SIMPLIFY_M, SOLID_LANE_M, VEHICLE, WALK
from blockout.geometry import ease, frame_at, line_parts, polygons_of, ribbon, smooth_centreline, span_along, unit_hash
from blockout.inputs import REPO
from blockout.junctions import lane_uses
from blockout.markings import add_arrow, add_painted_line
from blockout.mesh import Mesh, add_arc, add_column, add_solid, add_strip, add_triangle
from blockout.pipeline import run
from blockout.props import TREE_CLEARANCE_M, TREE_SPACING_M


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    district = sys.argv[1]
    half = float(sys.argv[2]) if len(sys.argv) == 3 else 340.0
    return run(district, half)


if __name__ == "__main__":
    sys.exit(main())
