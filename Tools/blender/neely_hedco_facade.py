"""High-precision dual-era landmark builder for `lm_neely_hedco`:
  - West Wing (1982): HEDCO Chemical Engineering Building (HED, architect Samuel E. Lunden)
  - East Wing (1958): Jerry & Nancy Neely Petroleum Engineering Building (PCE, Smith, Powell & Morgridge)

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_neely_hedco/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM polygon centroid grounded at z = 0):
    Anchor      : (-30.548, -16.631) in eQuad local coords (Data/City/origin.json)
    Heading     : 118.000 deg (exact length-weighted fit = 117.9999 deg)
    +X (ESE)    : 118.000 deg -> from HEDCO West Wing across bridge & PCE toward Vivian Hall
    +Y (NNE)    :  28.000 deg -> North Hero Facade facing eQuad Cascading Fountain & Central Lawn
    -Y (SSW)    : 208.000 deg -> South Facade facing Bloom Walk & Seaver Science Center
    -X (WNW)    : 298.000 deg -> West Facade facing Olin Hall & West Plaza Entrance
    +Z (Up)     : 0.00 m ground -> 14.05/14.20 m parapets -> 15.85 m HEDCO brick towers -> 16.92 m PCE East tower

Photo & LiDAR basis:
    - OpenStreetMap way/406923913 (36-vertex merged polygon, 69.54 m x 24.25 m, area 1170.69 m2)
    - LA County LARIAC6 2020 LiDAR: BLD_ID 474208829793, max height 55.52 ft = 16.92 m
    - 8 verified photos in E:/USCViterbiData/refs/equad/buildings/neely_petroleum/ + equad_overview_02.jpg
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from facade_elements import slots_of
from make_street_furniture import box, loft_faces, pillar, tube


# ==============================================================================
# Dimension Constants (Local Metres — Verified to <= 5 cm Against 36-Vtx OSM Polygon)
# ==============================================================================
# --- 1982 HEDCO Chemical Engineering (West Wing, X in [-33.35, -14.02]) ---
X_HED_W_OUT = -33.35     # West brick fin tips (v10-v11, v14-v15)
X_HED_W_BAY = -32.94     # West louver/fascia outer plane (v12-v13)
X_HED_W_WALL = -31.99    # West recessed window wall (0.95 m deep shadow pocket!)
X_HED_NW_OUT = -30.47    # NW brick corner tower west face (v16-v17)
X_HED_N_FIN_W = -29.56   # Inner edge of NW brick fin (v18-v19)
X_HED_SW_OUT = -29.17    # SW brick tower west face (v08-v09, carries HEDCO plaque)
X_HED_S_FIN_W = -28.34   # Inner edge of SW brick fin (v06-v07)
X_HED_N_FIN_E = -19.60   # Inner edge of NE brick fin (v20-v21)
X_HED_NE_STEP = -18.68   # Outer edge of NE brick fin (v22-v23)
X_HED_S_FIN_E = -18.31   # Inner edge of SE brick fin (v04-v05)
X_HED_SE_STEP = -17.36   # Outer edge of SE brick fin (v02-v03)
X_HED_EAST = -14.02      # HEDCO east wall at u = -33.1 architectural split (v24-v25)

Y_HED_S_OUT = -11.61     # South brick fin tips (v07-v08)
Y_HED_S_BAY = -11.33     # South louver/fascia outer plane (v05-v06)
Y_HED_S_WALL = -10.38    # South recessed window wall (0.95 m deep shadow pocket)
Y_HED_SW_NOTCH = -5.49   # SW reentrant corner notch (v09-v10)
Y_HED_W_FIN_S = -4.49    # Inner edge of West-South brick fin (v11-v12)
Y_HED_W_FIN_N = 5.30     # Inner edge of West-North brick fin (v13-v14)
Y_HED_NW_NOTCH = 6.29    # NW reentrant corner notch (v15-v16)
Y_HED_NE_NORTH = 9.94    # NE brick wing north face (v23-v24)
Y_HED_N_WALL = 11.10     # North recessed window wall (0.95 m deep shadow pocket)
Y_HED_N_BAY = 12.05      # North louver/fascia outer plane (v19-v20)
Y_HED_N_OUT = 12.63      # North brick fin tips (v17-v18, v21-v22)

# HEDCO vertical datum
Z_HED_PLINTH = 0.45
Z_HED_LOBBY_CEIL = 3.80
HED_FLOOR_H = 4.32       # M_Arch_InteriorRoomGrid RoomHeight for HedcoWindowGlass
HED_ROOM_W = 2.49        # M_Arch_InteriorRoomGrid RoomWidth for HedcoWindowGlass (4 rooms per 9.96 m bay)
Z_HED_ROOF = 13.55
Z_HED_PARAPET = 14.05
Z_HED_TOWER = 15.85
Z_HED_TOWER_CAP = 15.90

# --- Architectural Shadow Reveal + Connecting Neck + PCE West Open Stair ---
X_SEAM_E = -13.78        # 0.24 m dark bronze vertical shadow reveal [-14.02, -13.78]
X_BRIDGE_E = -10.15      # East end of connecting neck / West edge of PCE stair (v26-v27)
Y_BRIDGE_S = -7.48       # South wall of bridge & stair (v01-v02)
Y_BRIDGE_N = 0.38        # North wall of connecting neck (v25-v26)
Z_BRIDGE_TOP = 13.60

X_PCE_WEST = -6.76       # West edge of PCE 9-bay main bar (v00, v28-v29)
Y_PCE_STAIR_N = 7.43     # Open 3-story exterior stair loggia north face (v27-v28)

# --- 1958 Neely Petroleum Engineering (East Wing, X in [-6.76, +36.19]) ---
X_PCE_BAY_START = -6.36  # Centerline of Pier 0 (outer West edge = -6.76)
X_PCE_BAY_END = 33.00    # Centerline of Pier 9 (outer East edge = +33.40 = v30)
PCE_NUM_BAYS = 9         # 9 symmetric bays on North (4 + 1 center portal + 4); 7 on South
PCE_BAY_W = (X_PCE_BAY_END - X_PCE_BAY_START) / PCE_NUM_BAYS  # 4.373333 m
X_PCE_NORTH_E = 33.40    # East end of North main concrete bar (v30-v31)
X_PCE_SOUTH_E = 30.50    # East end of South facade / SE brick tower (v34-v35)
X_PCE_TOWER_E = 36.19    # East face of projecting East brick stair tower (v32-v33)

Y_PCE_SOUTH = -8.97      # South Bloom Walk facade (v00-v35)
Y_PCE_SE_STEP = -3.80    # South face of East projecting tower (v33-v34)
Y_PCE_TOWER_GLASS = -1.55  # Split between South glass stair shaft & North red-brick tower
Y_PCE_COL_BACK = 6.15    # Ground-level shaded North colonnade back wall (2.02 m deep!)
Y_PCE_TOWER_N = 7.13     # North face of East projecting tower (v31-v32)
Y_PCE_NORTH = 8.17       # North eQuad Hero Facade (v29-v30)

# PCE vertical datum (matches Biegler Hall across central lawn + exact LARIAC6 16.92 m peak)
Z_PCE_BASE = 0.36
PCE_FLOOR_H = 4.24       # M_Arch_InteriorRoomGrid RoomHeight for PceWindowGlass
Z_PCE_COL_CEIL = 3.84    # Ground-level shaded colonnade & foyer ceiling soffit
Z_PCE_ROOF = 13.68
Z_PCE_PARAPET = 14.20
Z_PCE_CAP = 14.32
Z_PCE_PEAK = 16.92       # Exact LA County LARIAC6 LiDAR 55.52 ft peak on East Brick Tower!

FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")
FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\georgiab.ttf")


# ==============================================================================
# Low-Level Geometry Primitives (Right-Handed Outward Normals, Zero Z-Fighting)
# ==============================================================================
def add_box(mesh, group: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, slot: int):
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return
    box(mesh, group, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), (x1 - x0, y1 - y0, z1 - z0), slot)


def add_quad_uv(mesh, group: str, p0, p1, p2, p3, uvs, slot: int, smooth: bool = False):
    """Add one single-sheet right-handed outward quad with explicit UV0 coordinates."""
    if not hasattr(mesh, "uv_faces"):
        mesh.uv_faces = {}
    face_idx = len(mesh.faces)
    mesh.add(group, [p0, p1, p2, p3], [(0, 1, 2, 3)], slot, smooth)
    mesh.uv_faces[face_idx] = list(uvs)


def add_cardinal_quad(
    mesh,
    group: str,
    face_dir: str,
    plane_coord: float,
    span0: float,
    span1: float,
    z0: float,
    z1: float,
    uv_u0: float,
    uv_u1: float,
    uv_v0: float,
    uv_v1: float,
    slot: int,
):
    """Add one single-sheet outward-facing quad on a cardinal plane (+Y, -Y, +X, -X) with explicit UVs."""
    uvs = [(uv_u0, uv_v0), (uv_u1, uv_v0), (uv_u1, uv_v1), (uv_u0, uv_v1)]
    if face_dir == "+Y":
        add_quad_uv(
            mesh, group,
            (span1, plane_coord, z0), (span0, plane_coord, z0),
            (span0, plane_coord, z1), (span1, plane_coord, z1),
            uvs, slot,
        )
    elif face_dir == "-Y":
        add_quad_uv(
            mesh, group,
            (span0, plane_coord, z0), (span1, plane_coord, z0),
            (span1, plane_coord, z1), (span0, plane_coord, z1),
            uvs, slot,
        )
    elif face_dir == "-X":
        add_quad_uv(
            mesh, group,
            (plane_coord, span1, z0), (plane_coord, span0, z0),
            (plane_coord, span0, z1), (plane_coord, span1, z1),
            uvs, slot,
        )
    elif face_dir == "+X":
        add_quad_uv(
            mesh, group,
            (plane_coord, span0, z0), (plane_coord, span1, z0),
            (plane_coord, span1, z1), (plane_coord, span0, z1),
            uvs, slot,
        )
    else:
        raise ValueError(f"Unsupported face_dir: {face_dir}")


def add_angled_slat(
    mesh,
    group: str,
    p_a: Vector,
    p_b: Vector,
    out: Vector,
    depth: float,
    thick: float,
    tilt_deg: float,
    slot: int,
):
    """Add one crisp 3D horizontal louver blade angled slightly downward along `out`."""
    up = Vector((0.0, 0.0, 1.0))
    rad = math.radians(tilt_deg)
    d_vec = out * math.cos(rad) - up * math.sin(rad)
    t_vec = out * math.sin(rad) + up * math.cos(rad)
    hd = depth * 0.5
    ht = thick * 0.5
    profile = [
        -d_vec * hd - t_vec * ht,
        +d_vec * hd - t_vec * ht,
        +d_vec * hd + t_vec * ht,
        -d_vec * hd + t_vec * ht,
    ]
    line = p_b - p_a
    if line.cross(d_vec).dot(t_vec) < 0:
        profile = list(reversed(profile))
    pts = [tuple(p_a + off) for off in profile] + [tuple(p_b + off) for off in profile]
    mesh.add(group, pts, loft_faces(4, 2), slot)


def add_louver_grille(
    mesh,
    group: str,
    face_dir: str,
    wall_coord: float,
    s0: float,
    s1: float,
    z0: float,
    z1: float,
    n_slats: int,
    frame_slot: int,
    slat_slot: int,
    depth: float = 0.08,
):
    """Add a framed 3D angled mechanical louver grille mounted cleanly proud of `wall_coord` (zero coplanar overlap)."""
    is_x = face_dir in ("-X", "+X")
    sign = 1.0 if face_dir in ("+X", "+Y") else -1.0
    out_v = Vector((sign, 0.0, 0.0)) if is_x else Vector((0.0, sign, 0.0))
    fw = 0.055

    def b(d0, d1, a0, a1, za, zb, sl):
        c0, c1 = sorted((wall_coord + sign * d0, wall_coord + sign * d1))
        if is_x:
            add_box(mesh, group, c0, c1, a0, a1, za, zb, sl)
        else:
            add_box(mesh, group, a0, a1, c0, c1, za, zb, sl)

    # Dark recessed backing plate (1.5 cm proud of wall) + crisp perimeter frame (1.5 -> depth)
    b(0.005, 0.020, s0 + fw, s1 - fw, z0 + fw, z1 - fw, frame_slot)
    b(0.005, depth, s0, s1, z0, z0 + fw, frame_slot)
    b(0.005, depth, s0, s1, z1 - fw, z1, frame_slot)
    b(0.005, depth, s0, s0 + fw, z0 + fw, z1 - fw, frame_slot)
    b(0.005, depth, s1 - fw, s1, z0 + fw, z1 - fw, frame_slot)

    # 3D angled louver blades spanning inside the perimeter frame
    d_mid = depth * 0.62
    for k in range(n_slats):
        zl = (z0 + fw + 0.04) + ((z1 - fw - 0.04) - (z0 + fw + 0.04)) * (k / max(1, n_slats - 1))
        if is_x:
            pa = Vector((wall_coord + sign * d_mid, s0 + fw + 0.01, zl))
            pb = Vector((wall_coord + sign * d_mid, s1 - fw - 0.01, zl))
        else:
            pa = Vector((s0 + fw + 0.01, wall_coord + sign * d_mid, zl))
            pb = Vector((s1 - fw - 0.01, wall_coord + sign * d_mid, zl))
        add_angled_slat(mesh, group + "_Slats", pa, pb, out_v, depth=depth * 0.72, thick=0.018, tilt_deg=30.0, slot=slat_slot)


def add_concrete_stair_flight_y(
    mesh,
    group: str,
    x0: float,
    x1: float,
    y_start: float,
    y_end: float,
    z_start: float,
    z_end: float,
    n_steps: int,
    tread_slot: int,
    soffit_slot: int,
    slab_t: float = 0.22,
    z_floor_clamp: float = -1e9,
):
    """Build one watertight poured-in-place monolithic concrete stair flight climbing along Y.

    Every face is strictly convex with verified right-handed outward normals:
      - Treads & risers receive `tread_slot` (brushed concrete steps)
      - Smooth sloped soffit underside & cheek stringer walls receive `soffit_slot` (cream concrete)
    Zero floating blocks, zero internal coplanar faces, flush junction with landing undersides.
    """
    dir_y = 1.0 if y_end > y_start else -1.0
    dy = (y_end - y_start) / n_steps
    dz = (z_end - z_start) / n_steps

    verts = []
    faces = []
    f_slots = []

    def emit_quad(p0, p1, p2, p3, target_n, slot):
        v0, v1, v2, v3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
        n = (v1 - v0).cross(v2 - v0)
        if n.length < 1e-10:
            return
        base = len(verts)
        if n.dot(target_n) >= 0.0:
            verts.extend((p0, p1, p2, p3))
        else:
            verts.extend((p0, p3, p2, p1))
        faces.append((base, base + 1, base + 2, base + 3))
        f_slots.append(slot)

    n_west = Vector((-1.0, 0.0, 0.0))
    n_east = Vector((1.0, 0.0, 0.0))
    n_up = Vector((0.0, 0.0, 1.0))
    n_riser = Vector((0.0, -dir_y, 0.0))
    n_end = Vector((0.0, dir_y, 0.0))

    for i in range(n_steps):
        ya = y_start + i * dy
        yb = y_start + (i + 1) * dy
        z_prev = z_start + i * dz
        z_top = z_start + (i + 1) * dz
        zb_a = max(z_floor_clamp, z_prev - slab_t)
        zb_b = max(z_floor_clamp, z_top - slab_t)

        # Riser (vertical face at y = ya facing -dir_y)
        emit_quad(
            (x0, ya, z_prev), (x1, ya, z_prev), (x1, ya, z_top), (x0, ya, z_top),
            n_riser, tread_slot,
        )
        # Tread (horizontal top at z = z_top facing +Z)
        emit_quad(
            (x0, ya, z_top), (x1, ya, z_top), (x1, yb, z_top), (x0, yb, z_top),
            n_up, tread_slot,
        )
        # Smooth sloped underside soffit segment (facing downward & slightly +dir_y)
        n_sof = Vector((0.0, dir_y * (zb_b - zb_a), -abs(dy)))
        emit_quad(
            (x0, ya, zb_a), (x1, ya, zb_a), (x1, yb, zb_b), (x0, yb, zb_b),
            n_sof, soffit_slot,
        )
        # West & East monolithic cheek walls (strictly convex trapezoid per step)
        emit_quad(
            (x0, ya, zb_a), (x0, yb, zb_b), (x0, yb, z_top), (x0, ya, z_top),
            n_west, soffit_slot,
        )
        emit_quad(
            (x1, ya, zb_a), (x1, yb, zb_b), (x1, yb, z_top), (x1, ya, z_top),
            n_east, soffit_slot,
        )

    # Start & end vertical closure faces joining cleanly into landing slabs
    zb_0 = max(z_floor_clamp, z_start - slab_t)
    if z_start - zb_0 > 1e-4:
        emit_quad(
            (x0, y_start, zb_0), (x1, y_start, zb_0), (x1, y_start, z_start), (x0, y_start, z_start),
            n_riser, soffit_slot,
        )
    zb_n = max(z_floor_clamp, z_end - slab_t)
    if z_end - zb_n > 1e-4:
        emit_quad(
            (x0, y_end, zb_n), (x1, y_end, zb_n), (x1, y_end, z_end), (x0, y_end, z_end),
            n_end, soffit_slot,
        )

    mesh.add(group, verts, faces, f_slots, False)


def add_pipe_railing(
    mesh,
    group: str,
    p0: Vector,
    p1: Vector,
    slot: int,
    height: float = 1.04,
    bars: tuple[float, ...] = (0.32, 0.68, 1.02),
    radius: float = 0.020,
    post_spacing: float = 1.45,
    include_ends: tuple[bool, bool] = (True, True),
):
    """Add a clean horizontal tubular steel guardrail or stair handrail between p0 and p1."""
    span_xy = math.hypot(p1.x - p0.x, p1.y - p0.y)
    if span_xy < 0.05:
        return
    for bz in bars:
        off = Vector((0.0, 0.0, bz))
        r = radius * (1.20 if bz == bars[-1] else 0.84)
        tube(mesh, group, [(*(p0 + off), r), (*(p1 + off), r)], slot, sides=8)
    segs = max(1, math.ceil(span_xy / post_spacing))
    for i in range(segs + 1):
        if i == 0 and not include_ends[0]:
            continue
        if i == segs and not include_ends[1]:
            continue
        t = i / segs
        base = p0.lerp(p1, t)
        tube(mesh, group, [(*base, radius * 1.05), (*(base + Vector((0.0, 0.0, height))), radius * 1.05)], slot, sides=8)


def add_3d_text(
    mesh,
    group: str,
    text: str,
    font_path: Path,
    size: float,
    extrude: float,
    bevel: float,
    slot: int,
    face_dir: str,
    origin_xyz: tuple[float, float, float],
    align_x: str = "CENTER",
    letter_spacing: float = 1.08,
    resolution_u: int = 2,
):
    """Create beveled 3D extruded signage using Blender's font curve engine with right-handed transforms."""
    curve = bpy.data.curves.new(name=f"Txt_{text[:12]}", type="FONT")
    curve.body = text
    curve.size = size
    curve.space_character = letter_spacing
    curve.align_x = align_x
    curve.align_y = "BOTTOM_BASELINE"
    curve.resolution_u = resolution_u
    curve.extrude = extrude * 0.5
    curve.bevel_depth = bevel
    curve.bevel_resolution = 1
    if font_path.is_file():
        curve.font = bpy.data.fonts.load(str(font_path), check_existing=True)

    obj = bpy.data.objects.new(name=f"TxtObj_{text[:12]}", object_data=curve)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    tmp_mesh = eval_obj.to_mesh()

    ox, oy, oz = origin_xyz
    shift_z = extrude * 0.5 + bevel
    verts = []
    for v in tmp_mesh.vertices:
        fx, fy, fz = v.co.x, v.co.y, v.co.z + shift_z
        if face_dir == "-X":
            verts.append((ox - fz, oy - fx, oz + fy))
        elif face_dir == "+X":
            verts.append((ox + fz, oy + fx, oz + fy))
        elif face_dir == "-Y":
            verts.append((ox + fx, oy - fz, oz + fy))
        elif face_dir == "+Y":
            verts.append((ox - fx, oy + fz, oz + fy))
        else:
            raise ValueError(f"Unsupported face_dir: {face_dir}")

    faces = [tuple(p.vertices) for p in tmp_mesh.polygons if len(p.vertices) >= 3]
    if verts and faces:
        mesh.add(group, verts, faces, slot, False)

    eval_obj.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)


# ==============================================================================
# Reusable Architectural Window & Louver Assemblies
# ==============================================================================
def add_hedco_louvered_bay(
    mesh,
    face_dir: str,
    wall_coord: float,
    fascia_coord: float,
    span0: float,
    span1: float,
    slots: dict[str, int],
    skip_ground_floor: bool = False,
):
    """Build one complete 3-story HEDCO louvered window bay (recessed ribbon windows + projecting
    cream concrete canopies + signature 5 horizontal brushed-aluminum sun-shading louver blades).

    Strictly non-coplanar depths relative to recessed wall plane `wall_coord`:
        core wall        : wall_coord
        cream spandrel   : wall_coord -> wall_coord + 0.08 * sign
        glass plane      : wall_coord + 0.04 * sign (single outward quad with grid-aligned UVs)
        bronze mullions  : wall_coord + 0.06 * sign -> wall_coord + 0.16 * sign (clear of glass by 2 cm!)
        concrete fascia  : wall_coord -> fascia_coord (0.95 m projection!)
        5 aluminum blades: fascia_coord - 0.16 * sign -> fascia_coord - 0.02 * sign
    """
    cream = slots["HedcoCreamConcrete"]
    louver_mat = slots["HedcoAluminumLouver"]
    bronze = slots["HedcoBronzeFrame"]
    glass = slots["HedcoWindowGlass"]

    is_x_face = face_dir in ("-X", "+X")
    sign = 1.0 if face_dir in ("+X", "+Y") else -1.0
    out_vec = Vector((sign, 0.0, 0.0)) if is_x_face else Vector((0.0, sign, 0.0))
    span_len = span1 - span0

    def box_local(group, d0, d1, s0, s1, z0, z1, slot):
        c0, c1 = sorted((wall_coord + sign * d0, wall_coord + sign * d1))
        if is_x_face:
            add_box(mesh, group, c0, c1, s0, s1, z0, z1, slot)
        else:
            add_box(mesh, group, s0, s1, c0, c1, z0, z1, slot)

    proj = abs(fascia_coord - wall_coord)  # 0.95 m

    # Floor definitions: (fl_idx, z_floor, z_sill, z_head, z_fascia_bot, z_fascia_top, louver_zs)
    floors = [
        (0, 0.00, 0.82, 2.94, 3.82, 4.50, (2.96, 3.14, 3.32, 3.50, 3.68)),
        (1, 4.50, 5.76, 7.92, 8.14, 8.82, (7.28, 7.46, 7.64, 7.82, 8.00)),
        (2, 8.82, 10.08, 12.24, 12.60, Z_HED_PARAPET, (11.74, 11.92, 12.10, 12.28, 12.46)),
    ]

    for fl_idx, z_fl, z_sill, z_head, z_fb, z_ft, lzs in floors:
        # 1. Projecting cream concrete fascia canopy beam (always built, including over 1F North lobby!)
        # Inset span by 0.005 m from adjacent brick towers to avoid any touching coplanar side artifacts
        box_local("HedcoFasciaBeam", 0.0, proj, span0 + 0.005, span1 - 0.005, z_fb, z_ft, cream)

        # 2. 5 Signature Horizontal Brushed-Aluminum Sun-Shading Louver Blades!
        # On North 1F lobby entry, raise louvers slightly (3.16..3.74) for generous 3.10 m pedestrian headroom.
        use_lzs = (3.16, 3.305, 3.45, 3.595, 3.74) if (skip_ground_floor and fl_idx == 0) else lzs
        d_louver_c = proj - 0.09
        for zl in use_lzs:
            if is_x_face:
                pa = Vector((wall_coord + sign * d_louver_c, span0 + 0.03, zl))
                pb = Vector((wall_coord + sign * d_louver_c, span1 - 0.03, zl))
            else:
                pa = Vector((span0 + 0.03, wall_coord + sign * d_louver_c, zl))
                pb = Vector((span1 - 0.03, wall_coord + sign * d_louver_c, zl))
            add_angled_slat(mesh, "HedcoLouvers", pa, pb, out_vec, depth=0.135, thick=0.042, tilt_deg=12.0, slot=louver_mat)

        # Vertical aluminum hanger struts & horizontal outrigger brackets supporting the 5 blades (5 stations)
        n_hangers = 5
        z_h_bot = use_lzs[0] - 0.03
        z_h_top = z_fb - 0.005  # stops 5 mm below fascia soffit -> zero coplanar face!
        for k in range(n_hangers):
            ts = (k + 0.5) / n_hangers
            sc = span0 + span_len * ts
            # Vertical drop strut behind blades
            box_local("HedcoLouverBrackets", proj - 0.21, proj - 0.16, sc - 0.022, sc + 0.022, z_h_bot, z_h_top, louver_mat)
            # Horizontal tie-back outrigger arm at top & bottom of louver rack
            box_local("HedcoLouverBrackets", 0.08, proj - 0.21, sc - 0.020, sc + 0.020, z_h_top - 0.05, z_h_top, louver_mat)
            box_local("HedcoLouverBrackets", 0.08, proj - 0.21, sc - 0.018, sc + 0.018, z_h_bot, z_h_bot + 0.04, louver_mat)

        if skip_ground_floor and fl_idx == 0:
            continue  # Ground floor North bay opens into the deeply recessed glazed HEDCO NW/North Lobby!

        # 3. Recessed Cream Concrete Spandrel Wall + Crisp Window Sill + Upper Head Apron
        if fl_idx == 0:
            # Ground plinth & lower spandrel
            box_local("HedcoBasePlinth", 0.0, 0.12, span0 + 0.005, span1 - 0.005, 0.0, Z_HED_PLINTH, cream)
            box_local("HedcoSpandrel", 0.0, 0.08, span0 + 0.005, span1 - 0.005, Z_HED_PLINTH, z_sill - 0.07, cream)
        else:
            box_local("HedcoSpandrel", 0.0, 0.08, span0 + 0.005, span1 - 0.005, z_fl, z_sill - 0.07, cream)
        # Projecting concrete sill ledge (proud 4 cm over spandrel)
        box_local("HedcoWindowSill", 0.0, 0.13, span0 + 0.005, span1 - 0.005, z_sill - 0.07, z_sill, cream)
        # Recessed upper apron above window head up to fascia soffit
        if z_fb > z_head + 0.01:
            box_local("HedcoSpandrelHead", 0.0, 0.08, span0 + 0.005, span1 - 0.005, z_head, z_fb, cream)

        # 4. Grid-Aligned Ribbon Window Glass (4 rooms across ~9.9 m bay -> RoomWidth = 2.49 m, RoomHeight = 4.32 m)
        n_rooms = 4
        room_w = span_len / n_rooms
        g_coord = wall_coord + sign * 0.04
        v_bot = fl_idx * HED_FLOOR_H + (z_sill - z_fl)
        v_top = fl_idx * HED_FLOOR_H + (z_head - z_fl)
        for r_idx in range(n_rooms):
            rs0 = span0 + r_idx * room_w
            rs1 = span0 + (r_idx + 1) * room_w
            add_cardinal_quad(
                mesh, "HedcoRibbonGlass", face_dir, g_coord, rs0, rs1, z_sill, z_head,
                r_idx * HED_ROOM_W, (r_idx + 1) * HED_ROOM_W, v_bot, v_top, glass,
            )

        # 5. Dark Bronze Ribbon Window Perimeter Frame + 8-Pane Vertical Mullions (clear of glass by >= 2 cm!)
        fw = 0.055
        box_local("HedcoWindowFrame", 0.06, 0.16, span0 + 0.005, span1 - 0.005, z_sill, z_sill + fw, bronze)
        box_local("HedcoWindowFrame", 0.06, 0.16, span0 + 0.005, span1 - 0.005, z_head - fw, z_head, bronze)
        box_local("HedcoWindowFrame", 0.06, 0.16, span0 + 0.005, span0 + fw, z_sill + fw, z_head - fw, bronze)
        box_local("HedcoWindowFrame", 0.06, 0.16, span1 - fw, span1 - 0.005, z_sill + fw, z_head - fw, bronze)
        n_panes = 8
        for p in range(1, n_panes):
            sp = span0 + span_len * (p / n_panes)
            half_m = 0.036 if (p % 2 == 0) else 0.022  # Major room dividers + minor pane mullions
            box_local("HedcoWindowMullion", 0.06, 0.15, sp - half_m, sp + half_m, z_sill + fw, z_head - fw, bronze)
        # Subtle upper operable transom bar (inset 1 cm behind vertical mullions -> zero overlap!)
        z_tr = z_sill + (z_head - z_sill) * 0.72
        box_local("HedcoWindowTransom", 0.06, 0.13, span0 + fw, span1 - fw, z_tr - 0.016, z_tr + 0.016, bronze)


def add_hedco_corner_window_strip(mesh, x_face: float, x_back: float, y0: float, y1: float, slots: dict[str, int]):
    """Build HEDCO's signature narrow vertical cream-concrete reentrant corner strip with 3 stacked tall windows (Photo 08)."""
    cream = slots["HedcoCreamConcrete"]
    bronze = slots["HedcoBronzeFrame"]
    glass = slots["HedcoWindowGlass"]

    # Backing core inset 0.18 m behind outer cream strip face
    add_box(mesh, "HedcoCornerStripBack", x_face + 0.18, x_back, y0, y1, 0.0, Z_HED_PARAPET, cream)
    # 3 stacked vertical window openings on 1F, 2F, 3F
    wins = [(0.95, 2.95), (5.55, 7.65), (9.95, 12.10)]
    z_cursor = 0.0
    wy0, wy1 = y0 + 0.11, y1 - 0.11
    for fl_idx, (wz0, wz1) in enumerate(wins):
        # Solid cream concrete spandrel below window
        add_box(mesh, "HedcoCornerStripWall", x_face, x_face + 0.18, y0, y1, z_cursor, wz0, cream)
        # Left & right narrow cream vertical jamb walls flanking the window
        add_box(mesh, "HedcoCornerStripJamb", x_face, x_face + 0.18, y0, wy0, wz0, wz1, cream)
        add_box(mesh, "HedcoCornerStripJamb", x_face, x_face + 0.18, wy1, y1, wz0, wz1, cream)
        # Dark bronze perimeter frame (inset 0.04..0.14 m)
        fw = 0.045
        add_box(mesh, "HedcoCornerWinFrame", x_face + 0.04, x_face + 0.14, wy0, wy1, wz0, wz0 + fw, bronze)
        add_box(mesh, "HedcoCornerWinFrame", x_face + 0.04, x_face + 0.14, wy0, wy1, wz1 - fw, wz1, bronze)
        add_box(mesh, "HedcoCornerWinFrame", x_face + 0.04, x_face + 0.14, wy0, wy0 + fw, wz0 + fw, wz1 - fw, bronze)
        add_box(mesh, "HedcoCornerWinFrame", x_face + 0.04, x_face + 0.14, wy1 - fw, wy1, wz0 + fw, wz1 - fw, bronze)
        # Recessed grid-aligned glass quad at x_face + 0.16 (2 cm behind frame!)
        add_cardinal_quad(
            mesh, "HedcoCornerWinGlass", "-X", x_face + 0.16, wy0 + fw, wy1 - fw, wz0 + fw, wz1 - fw,
            0.25, 1.05, fl_idx * HED_FLOOR_H + 0.8, fl_idx * HED_FLOOR_H + 2.9, glass,
        )
        z_cursor = wz1
    # Top cream parapet strip above 3F window
    add_box(mesh, "HedcoCornerStripWall", x_face, x_face + 0.18, y0, y1, z_cursor, Z_HED_PARAPET, cream)


def add_pce_window_5x4(
    mesh,
    face_dir: str,
    y_outer: float,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    bay_index: int,
    floor_index: int,
    slots: dict[str, int],
    cols: int = 5,
    rows: int = 4,
):
    """Build one iconic 1958 Neely PCE silver anodized aluminum 5x4 multi-pane window (Photos 02, 04, 06, 10).

    Strict non-coplanar offsets inward from outer pilaster face `y_outer`:
        glass quad         : y_outer - 0.24 * sign (single outward quad, RoomWidth=4.3733 m, RoomHeight=4.24 m)
        mullions/transoms  : y_outer - 0.22 * sign -> y_outer - 0.15 * sign (clear of glass by 2 cm!)
        outer frame        : y_outer - 0.22 * sign -> y_outer - 0.13 * sign
    """
    alu = slots["PceAluminumFrame"]
    glass = slots["PceWindowGlass"]
    sign = 1.0 if face_dir == "+Y" else -1.0

    y_glass = y_outer - sign * 0.24
    fa, fb = sorted((y_outer - sign * 0.22, y_outer - sign * 0.13))
    va, vb = sorted((y_outer - sign * 0.22, y_outer - sign * 0.15))
    ha, hb = sorted((y_outer - sign * 0.21, y_outer - sign * 0.16))  # 1 cm inset from vertical mullions -> zero overlap!

    # 1. Explicit grid-aligned UV quad for M_Arch_InteriorRoomGrid (1 room = PCE_BAY_W x PCE_FLOOR_H)
    u_l = bay_index * PCE_BAY_W + 0.37
    u_r = (bay_index + 1) * PCE_BAY_W - 0.37
    v_b = floor_index * PCE_FLOOR_H + (z0 - (Z_PCE_BASE + floor_index * PCE_FLOOR_H))
    v_t = v_b + (z1 - z0)
    add_cardinal_quad(mesh, "PceWindowGlass", face_dir, y_glass, x0, x1, z0, z1, u_l, u_r, v_b, v_t, glass)

    # 2. Outer perimeter silver anodized aluminum frame (strictly disjoint corners!)
    fw = 0.052
    add_box(mesh, "PceWindowFrame", x0, x1, fa, fb, z0, z0 + fw, alu)
    add_box(mesh, "PceWindowFrame", x0, x1, fa, fb, z1 - fw, z1, alu)
    add_box(mesh, "PceWindowFrame", x0, x0 + fw, fa, fb, z0 + fw, z1 - fw, alu)
    add_box(mesh, "PceWindowFrame", x1 - fw, x1, fa, fb, z0 + fw, z1 - fw, alu)

    # 3. 4 vertical intermediate mullions (5 equal glass columns)
    w = x1 - x0
    for c in range(1, cols):
        xm = x0 + w * (c / cols)
        add_box(mesh, "PceWindowMullion", xm - 0.021, xm + 0.021, va, vb, z0 + fw, z1 - fw, alu)

    # 4. 3 horizontal transoms (4 equal glass rows; center transom slightly bolder like Photo 04!)
    h = z1 - z0
    for r in range(1, rows):
        zm = z0 + h * (r / rows)
        ht = 0.024 if r == 2 else 0.017
        add_box(mesh, "PceWindowTransom", x0 + fw, x1 - fw, ha, hb, zm - ht, zm + ht, alu)


# ==============================================================================
# Part 1: 1982 HEDCO Chemical Engineering Building (West Wing)
# ==============================================================================
def build_hedco_west_wing(mesh, slots: dict[str, int]):
    brick = slots["HedcoRedBrick"]
    cream = slots["HedcoCreamConcrete"]
    bronze = slots["HedcoBronzeFrame"]
    glass = slots["HedcoWindowGlass"]
    clear_glass = slots["NeelyHedcoClearGlass"]
    sign_mat = slots["NeelyHedcoBronzeSign"]
    steps_mat = slots["NeelyHedcoStepsConcrete"]
    roof_mat = slots["NeelyHedcoRoofMembrane"]
    mech_mat = slots["NeelyHedcoMechMetal"]
    lobby_wall = slots["NeelyHedcoLobbyWall"]
    lobby_wood = slots["NeelyHedcoLobbyWood"]
    fix_glow = slots["NeelyHedcoFixtureGlow"]
    lobby_glow = slots["NeelyHedcoLobbyGlow"]

    # 1. Strictly disjoint inner structural core zones (Z = 0 -> Z_HED_ROOF = 13.55 m)
    # Central main volume (strictly inside all 4 corner notches and behind all 3 window bays!)
    add_box(mesh, "HedcoCoreCenter", X_HED_S_FIN_W, X_HED_S_FIN_E, Y_HED_S_WALL, 7.20, 0.0, Z_HED_ROOF, cream)
    # West bay structural backing (recessed behind West ribbon window plane X_HED_W_WALL = -31.99)
    add_box(mesh, "HedcoCoreWest", X_HED_W_WALL, X_HED_S_FIN_W, Y_HED_W_FIN_S, Y_HED_W_FIN_N, 0.0, Z_HED_ROOF, cream)
    # NW interior spacer behind corner window strip
    add_box(mesh, "HedcoCoreNWSpacer", X_HED_N_FIN_W, X_HED_S_FIN_W, Y_HED_W_FIN_N, 7.20, 0.0, Z_HED_ROOF, cream)
    # North upper structural backing (starts cleanly at Z_HED_LOBBY_CEIL + 0.02 = 3.82 m so 1F NW/North Lobby stays HOLLOW!)
    add_box(mesh, "HedcoCoreNorthUpper", X_HED_N_FIN_W, X_HED_N_FIN_E, 7.20, Y_HED_N_WALL, Z_HED_LOBBY_CEIL + 0.02, Z_HED_ROOF, cream)
    # NE interior block between North bay east fin and East wing
    add_box(mesh, "HedcoCoreNEInner", X_HED_N_FIN_E, X_HED_S_FIN_E, 7.20, Y_HED_NE_NORTH, 0.0, Z_HED_ROOF, brick)

    # 2. HEDCO East Brick Wing (X in [-18.31, -14.02], Y in [-7.48, +9.94]) facing eQuad courtyard & seam at X=-14.02!
    # Base cream plinth (inset 3 cm on exposed +Y, +X, -Y faces)
    add_box(mesh, "HedcoEastPlinth", X_HED_S_FIN_E, X_HED_EAST - 0.03, Y_BRIDGE_S + 0.03, Y_HED_NE_NORTH - 0.03, 0.0, Z_HED_PLINTH, cream)
    # Solid brick body up to roof coping band (Z = 0.45 -> 13.70)
    add_box(mesh, "HedcoEastBrickBody", X_HED_S_FIN_E, X_HED_EAST, Y_BRIDGE_S, Y_HED_NE_NORTH, Z_HED_PLINTH, 13.70, brick)
    # Crisp cream concrete roof parapet band matching HEDCO main parapet (13.70 -> 14.05)
    add_box(mesh, "HedcoEastParapet", X_HED_S_FIN_E, X_HED_EAST, Y_BRIDGE_S, Y_HED_NE_NORTH, 13.70, Z_HED_PARAPET, cream)
    # Architectural dark-bronze recessed-style framed vertical stairwell/lab slit windows on North (+Y) & East (+X) courtyard walls
    # Mounted cleanly proud (0.02..0.10 m) with zero coplanar overlap against brick wall!
    for wx0, wx1 in ((-17.55, -16.65), (-15.70, -14.80)):
        for fl_idx, (wz0, wz1) in enumerate(((1.10, 2.95), (5.65, 7.65), (9.95, 11.95))):
            add_box(mesh, "HedcoEastSlitFrame", wx0, wx1, Y_HED_NE_NORTH, Y_HED_NE_NORTH + 0.09, wz0, wz0 + 0.05, bronze)
            add_box(mesh, "HedcoEastSlitFrame", wx0, wx1, Y_HED_NE_NORTH, Y_HED_NE_NORTH + 0.09, wz1 - 0.05, wz1, bronze)
            add_box(mesh, "HedcoEastSlitFrame", wx0, wx0 + 0.05, Y_HED_NE_NORTH, Y_HED_NE_NORTH + 0.09, wz0 + 0.05, wz1 - 0.05, bronze)
            add_box(mesh, "HedcoEastSlitFrame", wx1 - 0.05, wx1, Y_HED_NE_NORTH, Y_HED_NE_NORTH + 0.09, wz0 + 0.05, wz1 - 0.05, bronze)
            add_cardinal_quad(
                mesh, "HedcoEastSlitGlass", "+Y", Y_HED_NE_NORTH + 0.02, wx0 + 0.05, wx1 - 0.05, wz0 + 0.05, wz1 - 0.05,
                0.2, 1.0, fl_idx * HED_FLOOR_H + 1.0, fl_idx * HED_FLOOR_H + 2.9, glass,
            )
    for wy0, wy1 in ((2.10, 3.30), (5.50, 6.70)):
        for fl_idx, (wz0, wz1) in enumerate(((1.10, 2.95), (5.65, 7.65), (9.95, 11.95))):
            add_box(mesh, "HedcoCourtSlitFrame", X_HED_EAST, X_HED_EAST + 0.09, wy0, wy1, wz0, wz0 + 0.05, bronze)
            add_box(mesh, "HedcoCourtSlitFrame", X_HED_EAST, X_HED_EAST + 0.09, wy0, wy1, wz1 - 0.05, wz1, bronze)
            add_box(mesh, "HedcoCourtSlitFrame", X_HED_EAST, X_HED_EAST + 0.09, wy0, wy0 + 0.05, wz0 + 0.05, wz1 - 0.05, bronze)
            add_box(mesh, "HedcoCourtSlitFrame", X_HED_EAST, X_HED_EAST + 0.09, wy1 - 0.05, wy1, wz0 + 0.05, wz1 - 0.05, bronze)
            add_cardinal_quad(
                mesh, "HedcoCourtSlitGlass", "+X", X_HED_EAST + 0.02, wy0 + 0.05, wy1 - 0.05, wz0 + 0.05, wz1 - 0.05,
                0.2, 1.3, fl_idx * HED_FLOOR_H + 1.0, fl_idx * HED_FLOOR_H + 2.9, glass,
            )

    # 3. HEDCO's 6 Iconic Monumental Red-Brick Corner Towers & Blades (Rise to Z = 15.85 m, +1.80 m above parapet!)
    # 3a. SW West-Facing Brick Blade (v10 -> v09, left wall in Photos 01, 06, 08)
    add_box(mesh, "HedcoBrickPlinthSW1", X_HED_W_OUT + 0.03, X_HED_SW_OUT, Y_HED_SW_NOTCH + 0.03, Y_HED_W_FIN_S, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoBrickTowerSW1", X_HED_W_OUT, X_HED_SW_OUT, Y_HED_SW_NOTCH, Y_HED_W_FIN_S, Z_HED_PLINTH, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapSW1", X_HED_W_OUT - 0.02, X_HED_SW_OUT + 0.02, Y_HED_SW_NOTCH - 0.02, Y_HED_W_FIN_S + 0.02, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)
    # Subtle dark bronze drainage scupper near roof line (visible in Photo 08!)
    add_box(mesh, "HedcoScupperSW1", -31.15, -30.85, Y_HED_SW_NOTCH - 0.04, Y_HED_SW_NOTCH, 14.08, 14.18, bronze)

    # 3b. SW Corner Vertical Cream Window Strip (v09 inner corner, Photo 08!)
    add_hedco_corner_window_strip(mesh, X_HED_SW_OUT, X_HED_S_FIN_W, -6.37, Y_HED_SW_NOTCH, slots)

    # 3c. SW South-Facing Brick Tower (v09 -> v08, carries 'THE HEDCO FOUNDATION BUILDING' in Photos 01, 06, 07, 08!)
    add_box(mesh, "HedcoBrickPlinthSW2", X_HED_SW_OUT + 0.03, X_HED_S_FIN_W, Y_HED_S_OUT + 0.03, -6.37, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoBrickTowerSW2", X_HED_SW_OUT, X_HED_S_FIN_W, Y_HED_S_OUT, -6.37, Z_HED_PLINTH, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapSW2", X_HED_SW_OUT - 0.02, X_HED_S_FIN_W + 0.02, Y_HED_S_OUT - 0.02, -6.35, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)
    add_box(mesh, "HedcoScupperSW2", X_HED_SW_OUT - 0.04, X_HED_SW_OUT, -9.15, -8.85, 14.08, 14.18, bronze)
    # Photo-verified 3D dark bronze lettering on SW brick wall facing Bloom Walk / West (-X)
    add_3d_text(
        mesh, "HedcoSignSW_1", "THE HEDCO FOUNDATION", FONT_SANS_BOLD,
        size=0.21, extrude=0.032, bevel=0.003, slot=sign_mat,
        face_dir="-X", origin_xyz=(X_HED_SW_OUT - 0.015, -8.99, 7.65),
        align_x="CENTER", letter_spacing=1.08, resolution_u=2,
    )
    add_3d_text(
        mesh, "HedcoSignSW_2", "BUILDING", FONT_SANS_BOLD,
        size=0.21, extrude=0.032, bevel=0.003, slot=sign_mat,
        face_dir="-X", origin_xyz=(X_HED_SW_OUT - 0.015, -8.99, 7.30),
        align_x="CENTER", letter_spacing=1.10, resolution_u=2,
    )

    # 3d. SE South-East Brick Fin (v04 -> v03 -> v02, visible on right of Photos 06 & 07!)
    add_box(mesh, "HedcoBrickPlinthSE", X_HED_S_FIN_E, X_HED_SE_STEP - 0.03, Y_HED_S_OUT + 0.03, Y_BRIDGE_S, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoBrickTowerSE", X_HED_S_FIN_E, X_HED_SE_STEP, Y_HED_S_OUT, Y_BRIDGE_S, Z_HED_PLINTH, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapSE", X_HED_S_FIN_E - 0.02, X_HED_SE_STEP + 0.02, Y_HED_S_OUT - 0.02, Y_BRIDGE_S + 0.02, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)

    # 3e. NW West-Facing Brick Blade (v14 -> v15 -> v16)
    add_box(mesh, "HedcoBrickPlinthNW1", X_HED_W_OUT + 0.03, X_HED_NW_OUT, Y_HED_W_FIN_N, Y_HED_NW_NOTCH - 0.03, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoBrickTowerNW1", X_HED_W_OUT, X_HED_NW_OUT, Y_HED_W_FIN_N, Y_HED_NW_NOTCH, Z_HED_PLINTH, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapNW1", X_HED_W_OUT - 0.02, X_HED_NW_OUT + 0.02, Y_HED_W_FIN_N - 0.02, Y_HED_NW_NOTCH + 0.02, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)
    # Clean interior structural fill between NW blade (-30.47) and NW spacer (-29.56)
    add_box(mesh, "HedcoNWInnerFill", X_HED_NW_OUT, X_HED_N_FIN_W, Y_HED_W_FIN_N, Y_HED_NW_NOTCH, 0.0, Z_HED_ROOF, brick)

    # 3f. NW Corner Entry Tower (v16 -> v17 -> v18, directly facing eQuad Cascading Fountain!)
    # Corner vertical cream window strip matching SW notch (Y in [6.29, 7.18])
    add_hedco_corner_window_strip(mesh, X_HED_NW_OUT, X_HED_N_FIN_W, Y_HED_NW_NOTCH, 7.18, slots)
    # Ground-floor grounded red-brick entry piers flanking the recessed NW Fountain Entry (Y in [8.10, 11.65] open!)
    add_box(mesh, "HedcoNWEntryPierS_P", X_HED_NW_OUT + 0.03, X_HED_N_FIN_W, 7.18, 8.10, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoNWEntryPierS", X_HED_NW_OUT, X_HED_N_FIN_W, 7.18, 8.10, Z_HED_PLINTH, Z_HED_LOBBY_CEIL + 0.02, brick)
    add_box(mesh, "HedcoNWEntryPierN_P", X_HED_NW_OUT + 0.03, X_HED_N_FIN_W, 11.65, Y_HED_N_OUT - 0.03, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoNWEntryPierN", X_HED_NW_OUT, X_HED_N_FIN_W, 11.65, Y_HED_N_OUT, Z_HED_PLINTH, Z_HED_LOBBY_CEIL + 0.02, brick)
    # Upper continuous red-brick NW Corner Tower rising to Z = 15.85 m above the recessed glazed corner entry!
    add_box(mesh, "HedcoBrickTowerNW2", X_HED_NW_OUT, X_HED_N_FIN_W, 7.18, Y_HED_N_OUT, Z_HED_LOBBY_CEIL + 0.02, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapNW2", X_HED_NW_OUT - 0.02, X_HED_N_FIN_W + 0.02, 7.16, Y_HED_N_OUT + 0.02, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)
    # Bold 3D dark-bronze signage facing the eQuad Cascading Fountain (-X)
    add_3d_text(
        mesh, "HedcoSignNW_1", "HEDCO", FONT_SANS_BOLD,
        size=0.46, extrude=0.042, bevel=0.004, slot=sign_mat,
        face_dir="-X", origin_xyz=(X_HED_NW_OUT - 0.015, 9.90, 7.55),
        align_x="CENTER", letter_spacing=1.12, resolution_u=2,
    )
    add_3d_text(
        mesh, "HedcoSignNW_2", "CHEMICAL ENGINEERING", FONT_SANS_BOLD,
        size=0.25, extrude=0.034, bevel=0.003, slot=sign_mat,
        face_dir="-X", origin_xyz=(X_HED_NW_OUT - 0.015, 9.90, 7.05),
        align_x="CENTER", letter_spacing=1.06, resolution_u=2,
    )

    # 3g. NE North-East Brick Fin (v21 -> v22 -> v23)
    add_box(mesh, "HedcoBrickPlinthNE", X_HED_N_FIN_E, X_HED_NE_STEP - 0.03, Y_HED_NE_NORTH, Y_HED_N_OUT - 0.03, 0.0, Z_HED_PLINTH, cream)
    add_box(mesh, "HedcoBrickTowerNE", X_HED_N_FIN_E, X_HED_NE_STEP, Y_HED_NE_NORTH, Y_HED_N_OUT, Z_HED_PLINTH, Z_HED_TOWER, brick)
    add_box(mesh, "HedcoTowerCapNE", X_HED_N_FIN_E - 0.02, X_HED_NE_STEP + 0.02, Y_HED_NE_NORTH - 0.02, Y_HED_N_OUT + 0.02, Z_HED_TOWER, Z_HED_TOWER_CAP, bronze)

    # 4. HEDCO's 3 Louvered 3-Story Facade Bays (North Hero, West Fountain Approach, South Bloom Walk)
    add_hedco_louvered_bay(mesh, "+Y", Y_HED_N_WALL, Y_HED_N_BAY, X_HED_N_FIN_W, X_HED_N_FIN_E, slots, skip_ground_floor=True)
    add_hedco_louvered_bay(mesh, "-X", X_HED_W_WALL, X_HED_W_BAY, Y_HED_W_FIN_S, Y_HED_W_FIN_N, slots, skip_ground_floor=False)
    add_hedco_louvered_bay(mesh, "-Y", Y_HED_S_WALL, Y_HED_S_BAY, X_HED_S_FIN_W, X_HED_S_FIN_E, slots, skip_ground_floor=False)

    # Crisp 3D bronze signage mounted on the North eQuad 1F concrete entry fascia (facing +Y toward Plaza!)
    add_3d_text(
        mesh, "HedcoSignNorth", "HEDCO CHEMICAL ENGINEERING", FONT_SANS_BOLD,
        size=0.28, extrude=0.036, bevel=0.003, slot=sign_mat,
        face_dir="+Y", origin_xyz=((X_HED_N_FIN_W + X_HED_N_FIN_E) * 0.5, Y_HED_N_BAY + 0.015, 4.02),
        align_x="CENTER", letter_spacing=1.10, resolution_u=2,
    )

    # 5. HEDCO Deep Recessed NW & North Glazed Corner Entry + Real 3D Visible Warm Lobby!
    # Exterior shaded porch paving flush at z = 0.0 -> 0.08 m (strictly disjoint around HedcoNWCornerReturn -> ZERO coplanar overlap!)
    add_box(mesh, "HedcoLobbyPorchN", -29.10, X_HED_N_FIN_E, 10.80, Y_HED_N_BAY - 0.02, 0.0, 0.08, steps_mat)
    add_box(mesh, "HedcoLobbyPorchN_NW", X_HED_N_FIN_W, -29.10, 11.65, Y_HED_N_BAY - 0.02, 0.0, 0.08, steps_mat)
    add_box(mesh, "HedcoLobbyPorchW", X_HED_NW_OUT + 0.02, X_HED_N_FIN_W, 8.10, 11.65, 0.0, 0.08, steps_mat)
    add_box(mesh, "HedcoLobbyPorchW_In", X_HED_N_FIN_W, -29.20, 8.10, 10.78, 0.0, 0.08, steps_mat)
    # Recessed porch soffit underside + warm recessed exterior downlight strips (disjoint around HedcoNWCornerReturn!)
    add_box(mesh, "HedcoLobbyPorchSoffitN", -29.10, X_HED_N_FIN_E - 0.02, 10.80, Y_HED_N_WALL, Z_HED_LOBBY_CEIL - 0.04, Z_HED_LOBBY_CEIL + 0.02, cream)
    add_box(mesh, "HedcoLobbyPorchSoffitW", X_HED_NW_OUT + 0.02, X_HED_N_FIN_W, 8.10, 11.65, Z_HED_LOBBY_CEIL - 0.04, Z_HED_LOBBY_CEIL + 0.02, cream)
    add_box(mesh, "HedcoLobbyPorchSoffitW_In", X_HED_N_FIN_W, -29.20, 8.10, 10.78, Z_HED_LOBBY_CEIL - 0.04, Z_HED_LOBBY_CEIL + 0.02, cream)
    add_box(mesh, "HedcoPorchGlowN", -27.20, -22.00, 11.22, 11.52, Z_HED_LOBBY_CEIL - 0.07, Z_HED_LOBBY_CEIL - 0.04, fix_glow)
    add_box(mesh, "HedcoPorchGlowW", -30.15, -29.85, 8.85, 10.90, Z_HED_LOBBY_CEIL - 0.07, Z_HED_LOBBY_CEIL - 0.04, fix_glow)

    # 5a. North Recessed Curtain Wall (Y = +10.80, X in [-29.10, -19.62], Z = 0.08 -> 3.76 m; cleanly East of HedcoNWCornerReturn!)
    nx0, nx1 = -29.10, X_HED_N_FIN_E - 0.02
    yn_f0, yn_f1 = 10.78, 10.90
    z_l0, z_l1 = 0.08, Z_HED_LOBBY_CEIL - 0.04
    z_door_h = 2.48
    # Perimeter frame + transom bar
    add_box(mesh, "HedcoNorthCW", nx0, nx1, yn_f0, yn_f1, z_l0, z_l0 + 0.07, bronze)
    add_box(mesh, "HedcoNorthCW", nx0, nx1, yn_f0, yn_f1, z_l1 - 0.07, z_l1, bronze)
    add_box(mesh, "HedcoNorthCW", nx0, nx0 + 0.08, yn_f0, yn_f1, z_l0 + 0.07, z_l1 - 0.07, bronze)
    add_box(mesh, "HedcoNorthCW", nx1 - 0.08, nx1, yn_f0, yn_f1, z_l0 + 0.07, z_l1 - 0.07, bronze)
    add_box(mesh, "HedcoNorthCW", nx0 + 0.08, nx1 - 0.08, yn_f0, yn_f1, z_door_h - 0.04, z_door_h + 0.05, bronze)
    # 5 vertical dark bronze curtain-wall mullions (framing center double glass doors at X in [-25.58, -23.58]!)
    for mx in (-27.60, -25.58, -24.58, -23.58, -21.56):
        hw = 0.045 if abs(mx + 24.58) > 0.2 else 0.030
        z_top_m = z_l1 - 0.07 if abs(mx + 24.58) > 0.2 else z_door_h - 0.04
        add_box(mesh, "HedcoNorthCWMull", mx - hw, mx + hw, yn_f0, yn_f1 + 0.02, z_l0 + 0.07, z_top_m, bronze)
    # Double door bottom rails + metallic pull handles
    add_box(mesh, "HedcoNorthDoorKick", -25.54, -23.62, yn_f0 + 0.01, yn_f1 - 0.01, z_l0 + 0.07, z_l0 + 0.28, bronze)
    for hx in (-24.74, -24.42):
        tube(mesh, "HedcoNorthDoorPull", [(hx, yn_f1 + 0.05, z_l0 + 0.92, 0.014), (hx, yn_f1 + 0.05, z_l0 + 1.32, 0.014)], sign_mat, sides=8)
    # SINGLE-SHEET OUTWARD (+Y) CLEAR GLASS QUAD (NeelyHedcoClearGlass -> split_translucency -> M_Arch_GlassClean!)
    add_cardinal_quad(
        mesh, "HedcoNorthClearGlass", "+Y", yn_f0 - 0.03, nx0 + 0.08, nx1 - 0.08, z_l0 + 0.07, z_l1 - 0.07,
        0.0, nx1 - nx0 - 0.16, 0.0, z_l1 - z_l0 - 0.14, clear_glass,
    )

    # 5b. NW Corner Recessed Fountain-Facing Glazed Entry (X = -29.20, Y in [8.10, 10.78], Z = 0.08 -> 3.76 m)
    # Close the short north return corner pier cleanly between X=-29.56..-29.10 and Y=10.78..11.65 (ZERO coplanar overlap with HedcoNorthCW!)
    add_box(mesh, "HedcoNWCornerReturn", -29.56, -29.10, 10.78, 11.65, 0.0, Z_HED_LOBBY_CEIL + 0.02, brick)
    # Inner bronze corner closure post neatly joining HedcoNWCW and HedcoNorthCW behind the glass planes
    add_box(mesh, "HedcoNWCornerPost", -29.14, -29.02, 10.72, 10.78, z_l0, z_l1, bronze)
    wy_l0, wy_l1 = 8.10, 10.78
    xw_f0, xw_f1 = -29.26, -29.14
    add_box(mesh, "HedcoNWCW", xw_f0, xw_f1, wy_l0, wy_l1, z_l0, z_l0 + 0.07, bronze)
    add_box(mesh, "HedcoNWCW", xw_f0, xw_f1, wy_l0, wy_l1, z_l1 - 0.07, z_l1, bronze)
    add_box(mesh, "HedcoNWCW", xw_f0, xw_f1, wy_l0, wy_l0 + 0.08, z_l0 + 0.07, z_l1 - 0.07, bronze)
    add_box(mesh, "HedcoNWCW", xw_f0, xw_f1, wy_l1 - 0.08, wy_l1, z_l0 + 0.07, z_l1 - 0.07, bronze)
    add_box(mesh, "HedcoNWCW", xw_f0, xw_f1, wy_l0 + 0.08, wy_l1 - 0.08, z_door_h - 0.04, z_door_h + 0.05, bronze)
    # Center astragal for double entrance doors facing the Cascading Fountain!
    ym_c = (wy_l0 + wy_l1) * 0.5
    add_box(mesh, "HedcoNWCWMull", xw_f0 - 0.02, xw_f1, ym_c - 0.032, ym_c + 0.032, z_l0 + 0.07, z_door_h - 0.04, bronze)
    add_box(mesh, "HedcoNWDoorKick", xw_f0 + 0.01, xw_f1 - 0.01, wy_l0 + 0.08, wy_l1 - 0.08, z_l0 + 0.07, z_l0 + 0.28, bronze)
    for hy in (ym_c - 0.16, ym_c + 0.16):
        tube(mesh, "HedcoNWDoorPull", [(xw_f0 - 0.05, hy, z_l0 + 0.92, 0.014), (xw_f0 - 0.05, hy, z_l0 + 1.32, 0.014)], sign_mat, sides=8)
    # SINGLE-SHEET OUTWARD (-X) CLEAR GLASS QUAD (NeelyHedcoClearGlass!)
    add_cardinal_quad(
        mesh, "HedcoNWClearGlass", "-X", xw_f1 + 0.03, wy_l0 + 0.08, wy_l1 - 0.08, z_l0 + 0.07, z_l1 - 0.07,
        0.0, wy_l1 - wy_l0 - 0.16, 0.0, z_l1 - z_l0 - 0.14, clear_glass,
    )

    # 5c. Real 3D Visible Warm-Lit HEDCO Interior Lobby (X in [-29.10, -19.62], Y in [7.24, 10.72], Z = 0.08 -> 3.76 m)
    # Warm travertine interior floor, ceiling (6 cm clear below HedcoCoreNorthUpper at 3.82!), south back wall, west/east side walls
    add_box(mesh, "HedcoLobbyFloor", -29.10, -19.62, 7.24, 10.72, 0.0, 0.08, lobby_wall)
    add_box(mesh, "HedcoLobbyCeil", -29.10, -19.62, 7.24, 10.72, z_l1 - 0.04, z_l1, lobby_wall)
    add_box(mesh, "HedcoLobbyBackWall", -29.10, -19.62, 7.24, 7.36, 0.08, z_l1 - 0.04, lobby_wall)
    add_box(mesh, "HedcoLobbyEastWall", -19.74, -19.62, 7.36, 10.72, 0.08, z_l1 - 0.04, lobby_wall)
    add_box(mesh, "HedcoLobbyWestStub", -29.26, -29.10, 7.36, 8.10, 0.08, z_l1 - 0.04, lobby_wall)
    # Warm walnut architectural wainscot & vertical acoustic slat accent panel on visible South back wall (Y = 7.36..7.44)
    add_box(mesh, "HedcoLobbyWoodPanel", -27.80, -21.20, 7.36, 7.42, 0.08, 3.10, lobby_wood)
    for sx_i in range(18):
        sx = -27.60 + sx_i * 0.36
        add_box(mesh, "HedcoLobbyWoodSlats", sx - 0.04, sx + 0.04, 7.42, 7.48, 0.18, 3.00, lobby_wood)
    # Framed bronze Chemical Engineering department plaque on back wall
    add_box(mesh, "HedcoLobbyPlaque", -25.40, -23.70, 7.48, 7.53, 1.55, 2.35, sign_mat)
    # Sleek walnut reception / academic showcase counter inside HEDCO lobby (real 3D interior parallax!)
    add_box(mesh, "HedcoLobbyDeskBase", -26.80, -23.80, 8.20, 8.85, 0.08, 0.92, lobby_wood)
    add_box(mesh, "HedcoLobbyDeskTop", -26.86, -23.74, 8.16, 8.92, 0.92, 0.98, lobby_wall)
    # Two interior structural travertine columns with crisp bronze base reveal
    for cx in (-26.40, -22.50):
        add_box(mesh, "HedcoLobbyColBase", cx - 0.25, cx + 0.25, 9.04, 9.54, 0.08, 0.22, bronze)
        add_box(mesh, "HedcoLobbyCol", cx - 0.24, cx + 0.24, 9.05, 9.53, 0.22, z_l1 - 0.04, lobby_wall)
    # 3 recessed warm interior ceiling light troffers with dark bronze bezel rims (NeelyHedcoLobbyGlow!)
    for lx in (-27.30, -24.58, -21.60):
        add_box(mesh, "HedcoLobbyTrofferRim", lx - 0.90, lx + 0.90, 8.30, 9.50, z_l1 - 0.06, z_l1 - 0.04, bronze)
        add_box(mesh, "HedcoLobbyTroffer", lx - 0.84, lx + 0.84, 8.36, 9.44, z_l1 - 0.09, z_l1 - 0.06, lobby_glow)

    # 6. HEDCO Roof Deck (Strictly Partitioned Inside All 4 Reentrant Corner Notches & NE Step -> ZERO Overhang!)
    add_box(mesh, "HedcoRoofCenterS", X_HED_S_FIN_W + 0.12, X_HED_S_FIN_E - 0.12, Y_HED_S_WALL + 0.12, Y_HED_NE_NORTH - 0.12, Z_HED_ROOF, Z_HED_ROOF + 0.06, roof_mat)
    add_box(mesh, "HedcoRoofCenterN", X_HED_S_FIN_W + 0.12, X_HED_N_FIN_E - 0.12, Y_HED_NE_NORTH - 0.12, Y_HED_N_WALL - 0.12, Z_HED_ROOF, Z_HED_ROOF + 0.06, roof_mat)
    add_box(mesh, "HedcoRoofWest", X_HED_W_WALL + 0.12, X_HED_S_FIN_W + 0.12, Y_HED_W_FIN_S + 0.12, Y_HED_W_FIN_N - 0.12, Z_HED_ROOF, Z_HED_ROOF + 0.06, roof_mat)
    add_box(mesh, "HedcoRoofEast", X_HED_S_FIN_E - 0.12, X_HED_EAST - 0.18, Y_BRIDGE_S + 0.18, Y_HED_NE_NORTH - 0.18, Z_HED_ROOF, Z_HED_ROOF + 0.06, roof_mat)
    # Clean roof parapet seal above NW inner brick fill (strictly inside X in [X_HED_NW_OUT, X_HED_N_FIN_W] -> zero notch poke!)
    add_box(mesh, "HedcoNWInnerRoofCap", X_HED_NW_OUT, X_HED_N_FIN_W, Y_HED_W_FIN_N, Y_HED_NW_NOTCH, Z_HED_ROOF, Z_HED_PARAPET, cream)
    # Compact recessed rooftop HVAC penthouse with real 3D louver grilles (lower than 15.85 m brick corner towers!)
    add_box(mesh, "HedcoRoofPenthouse", -27.10, -20.50, -3.20, 3.60, Z_HED_ROOF + 0.06, 15.25, cream)
    add_box(mesh, "HedcoRoofPentCap", -27.16, -20.44, -3.26, 3.66, 15.25, 15.38, mech_mat)
    add_louver_grille(mesh, "HedcoRoofPentLouvN", "+Y", 3.60, -26.20, -21.40, 13.95, 14.95, 7, bronze, mech_mat, depth=0.08)
    add_louver_grille(mesh, "HedcoRoofPentLouvW", "-X", -27.10, -2.30, 2.70, 13.95, 14.95, 7, bronze, mech_mat, depth=0.08)


# ==============================================================================
# Part 2: Architectural Seam + Connecting Neck + PCE West Open Exterior Stairwell
# ==============================================================================
def build_seam_and_bridge(mesh, slots: dict[str, int]):
    conc = slots["PceCreamConcrete"]
    bronze = slots["HedcoBronzeFrame"]
    alu = slots["PceAluminumFrame"]
    glass = slots["PceWindowGlass"]
    steps_mat = slots["NeelyHedcoStepsConcrete"]
    roof_mat = slots["NeelyHedcoRoofMembrane"]
    fix_glow = slots["NeelyHedcoFixtureGlow"]

    # 1. Crisp 24 cm Dark-Bronze Architectural Shadow Reveal / Expansion Joint at u = -33.1 (X in [-14.02, -13.78])
    # Recessed 22 cm inward on North & South faces so 1982 Red-Brick HEDCO and 1958 Cream Concrete PCE separate cleanly!
    add_box(mesh, "HedcoPceShadowReveal", X_HED_EAST, X_SEAM_E, Y_BRIDGE_S + 0.22, Y_BRIDGE_N - 0.22, 0.0, Z_BRIDGE_TOP - 0.08, bronze)

    # 2. Connecting Bridge / Hyphen (X in [-13.78, -10.15], Y in [-7.48, +0.38], Z = 0 -> 13.60 m)
    # Recessed inner core strictly 0.30 m behind exterior faces (6 cm clear behind window glass at 0.24 m!)
    add_box(mesh, "BridgeCoreUpper", X_SEAM_E, X_BRIDGE_E, Y_BRIDGE_S + 0.30, Y_BRIDGE_N - 0.30, 3.20, Z_BRIDGE_TOP - 0.40, conc)
    add_box(mesh, "BridgeCoreLower", X_SEAM_E, X_BRIDGE_E, Y_BRIDGE_S + 1.25, Y_BRIDGE_N - 0.30, 0.0, 3.20, conc)
    # Bridge roof parapet & membrane
    add_box(mesh, "BridgeParapetN", X_SEAM_E, X_BRIDGE_E, Y_BRIDGE_N - 0.30, Y_BRIDGE_N, Z_BRIDGE_TOP - 0.40, Z_BRIDGE_TOP, conc)
    add_box(mesh, "BridgeParapetS", X_SEAM_E, X_BRIDGE_E, Y_BRIDGE_S, Y_BRIDGE_S + 0.30, Z_BRIDGE_TOP - 0.40, Z_BRIDGE_TOP, conc)
    add_box(mesh, "BridgeRoofMembrane", X_SEAM_E + 0.05, X_BRIDGE_E - 0.05, Y_BRIDGE_S + 0.30, Y_BRIDGE_N - 0.30, Z_BRIDGE_TOP - 0.40, Z_BRIDGE_TOP - 0.32, roof_mat)
    # Bridge North & South concrete spandrels + framing piers + recessed corridor link windows (3 floors!)
    for side_dir, y_f in (("+Y", Y_BRIDGE_N), ("-Y", Y_BRIDGE_S)):
        s = 1.0 if side_dir == "+Y" else -1.0
        ya, yb = sorted((y_f, y_f - s * 0.20))
        add_box(mesh, f"BridgePierW_{side_dir}", X_SEAM_E, X_SEAM_E + 0.42, ya, yb, 0.0 if s > 0 else 3.20, Z_BRIDGE_TOP - 0.40, conc)
        add_box(mesh, f"BridgePierE_{side_dir}", X_BRIDGE_E - 0.42, X_BRIDGE_E, ya, yb, 0.0 if s > 0 else 3.20, Z_BRIDGE_TOP - 0.40, conc)
        for fl in range(3):
            zf = Z_PCE_BASE + fl * PCE_FLOOR_H
            wz0, wz1 = zf + 0.62, zf + 3.18
            if side_dir == "-Y" and fl == 0:
                # Shaded ground-level south pass-through porch (visible in Photo 01 far right!)
                add_box(mesh, "BridgeSouthPorchFloor", X_SEAM_E, X_BRIDGE_E, Y_BRIDGE_S, Y_BRIDGE_S + 1.25, 0.0, 0.08, steps_mat)
                add_box(mesh, "BridgeSouthPorchGlow", -12.60, -11.30, Y_BRIDGE_S + 0.45, Y_BRIDGE_S + 0.75, 3.16, 3.20, fix_glow)
                add_box(mesh, "BridgeSouthDoor", -12.50, -11.40, Y_BRIDGE_S + 1.18, Y_BRIDGE_S + 1.25, 0.08, 2.35, bronze)
                continue
            sp_bot = 0.0 if fl == 0 else zf - 0.42
            add_box(mesh, f"BridgeSpandrel_{side_dir}", X_SEAM_E + 0.42, X_BRIDGE_E - 0.42, ya, yb, sp_bot, wz0, conc)
            add_pce_window_5x4(mesh, side_dir, y_f, X_SEAM_E + 0.42, X_BRIDGE_E - 0.42, wz0, wz1, 0, fl, slots, cols=3, rows=3)
            sp_top = min(Z_BRIDGE_TOP - 0.40, zf + PCE_FLOOR_H - 0.42)
            if sp_top > wz1 + 0.01:
                add_box(mesh, f"BridgeSpandrelTop_{side_dir}", X_SEAM_E + 0.42, X_BRIDGE_E - 0.42, ya, yb, wz1, sp_top, conc)

    # 3. PCE West Open 3-Story Exterior Stairwell / Loggia Bay (X in [-10.15, -6.76], Y in [-7.48, +7.43], Photo 10!)
    # Open stairwell bay extends deeply from Y_PCE_STAIR_BACK = +1.85 to Y_PCE_STAIR_N = +7.43 (5.58 m deep x 2.99 m wide!)
    y_stair_back = 1.85
    # Enclosed South stair core (strictly 0.30 m behind South face -> 6 cm clear behind glass!)
    add_box(mesh, "PceWestStairCore", X_BRIDGE_E, X_PCE_WEST, Y_BRIDGE_S + 0.30, y_stair_back, 0.0, Z_PCE_ROOF, conc)
    # South facade wall of West stair bay (matches Photo 01 right edge white wall!)
    add_box(mesh, "PceWestStairSouthPierW", X_BRIDGE_E, X_BRIDGE_E + 0.55, Y_BRIDGE_S, Y_BRIDGE_S + 0.24, 0.0, Z_PCE_ROOF, conc)
    add_box(mesh, "PceWestStairSouthPierE", X_PCE_WEST - 0.55, X_PCE_WEST, Y_BRIDGE_S, Y_BRIDGE_S + 0.24, 0.0, Z_PCE_ROOF, conc)
    for fl in range(3):
        zf = Z_PCE_BASE + fl * PCE_FLOOR_H
        wz0, wz1 = zf + 0.62, zf + 3.18
        sp_b = 0.0 if fl == 0 else zf - 0.42
        add_box(mesh, "PceWestStairSpandrelS", X_BRIDGE_E + 0.55, X_PCE_WEST - 0.55, Y_BRIDGE_S, Y_BRIDGE_S + 0.24, sp_b, wz0, conc)
        add_pce_window_5x4(mesh, "-Y", Y_BRIDGE_S, X_BRIDGE_E + 0.55, X_PCE_WEST - 0.55, wz0, wz1, 0, fl, slots, cols=3, rows=4)
        sp_t = min(Z_PCE_ROOF, zf + PCE_FLOOR_H - 0.42)
        if sp_t > wz1 + 0.01:
            add_box(mesh, "PceWestStairSpandrelSTop", X_BRIDGE_E + 0.55, X_PCE_WEST - 0.55, Y_BRIDGE_S, Y_BRIDGE_S + 0.24, wz1, sp_t, conc)
    # Photo-verified metallic plaque on PCE West-end South white wall (Photo 07 right!)
    add_3d_text(
        mesh, "PceWestWallSign1", "PETROLEUM & CHEMICAL", FONT_SANS_BOLD,
        size=0.14, extrude=0.020, bevel=0.002, slot=slots["NeelyHedcoBronzeSign"],
        face_dir="-Y", origin_xyz=((X_BRIDGE_E + X_PCE_WEST) * 0.5, Y_BRIDGE_S - 0.015, 4.46),
        align_x="CENTER", letter_spacing=1.06, resolution_u=2,
    )
    add_3d_text(
        mesh, "PceWestWallSign2", "ENGINEERING", FONT_SANS_BOLD,
        size=0.14, extrude=0.020, bevel=0.002, slot=slots["NeelyHedcoBronzeSign"],
        face_dir="-Y", origin_xyz=((X_BRIDGE_E + X_PCE_WEST) * 0.5, Y_BRIDGE_S - 0.015, 4.24),
        align_x="CENTER", letter_spacing=1.08, resolution_u=2,
    )

    # Iconic Open North 3-Story Exterior Switchback Stairwell Loggia (X in [-10.15, -6.76], Y in [+1.85, +7.43], Photo 10!)
    # Verified directly from pce_hed_10_flickr_equad.jpg:
    #   - 2 cantilevered mid-height North return landings (Z_mid1=2.54 m, Z_mid2=6.72 m) with 4-bar dark steel guardrails
    #   - 2F & 3F floor landings cut cleanly to Y in [1.85, 3.15] in front of back doors -> 100% OPEN stairwell shaft [3.15, 7.43]!
    #   - 2 gentle monolithic concrete flights per story (3.08 m run -> 33.8-38.2 deg, >= 2.20 m clear headroom everywhere!)
    x_st_w = -9.75
    x_st_e = X_PCE_WEST            # -6.76 (2.99 m clear width)
    y_back_edge = 3.15             # 1.30 m deep unobstructed back door landing [1.85, 3.15]
    y_mid_edge = 6.23              # 1.20 m deep cantilevered North mid-landing [6.23, 7.43]; flight run = 3.08 m!
    slab_t = 0.22
    z_1f = 0.12
    z_2f = Z_PCE_BASE + PCE_FLOOR_H        # 4.60 m
    z_3f = Z_PCE_BASE + 2 * PCE_FLOOR_H    # 8.84 m
    z_mid1 = 2.54                          # underside 2.32 m -> 2.20 m clear 1F walk-through headroom!
    z_mid2 = 6.72                          # exact midpoint of 2F->3F, matching Photo 10!
    x_w0, x_w1 = x_st_w, -8.41             # West upper flight (1.34 m wide)
    x_e0, x_e1 = -8.10, x_st_e             # East lower flight (1.34 m wide); 0.31 m open center well
    x_rw = x_w1 - 0.05                     # -8.46 West flight inner handrail
    x_re = x_e0 + 0.05                     # -8.05 East flight inner handrail
    y_r_back = y_back_edge - 0.03          # 3.12 (inset 3 cm onto back landing concrete)
    y_r_mid = y_mid_edge + 0.03            # 6.26 (inset 3 cm onto mid-landing concrete)

    # Crisp West concrete cheek blade wall (X in [-10.15, -9.75], full stairwell depth)
    add_box(mesh, "PceWestStairBladeW", X_BRIDGE_E, x_st_w, y_stair_back, Y_PCE_STAIR_N, 0.0, Z_PCE_ROOF, conc)
    # Continuous ground floor paving slab across full stairwell bay
    add_box(mesh, "PceWestStairFloor1F", x_st_w, x_st_e, y_stair_back, Y_PCE_STAIR_N, 0.0, z_1f, steps_mat)

    # 2F & 3F Back Door Corridor Landing Slabs ONLY (Y in [1.85, 3.15] -> shaft [3.15, 7.43] stays 100% OPEN!)
    for z_fl in (z_2f, z_3f):
        add_box(mesh, "PceWestStairBackLanding", x_st_w, x_st_e, y_stair_back, y_back_edge, z_fl - slab_t, z_fl, conc)
        add_box(mesh, "PceWestStairDoorGlow", -8.95, -7.55, 2.30, 2.70, z_fl - slab_t - 0.04, z_fl - slab_t, fix_glow)

    # Mid-Height North Cantilevered Return Landings (1F->2F at 2.54 m, 2F->3F at 6.72 m, Y in [6.23, 7.43])
    for z_mid in (z_mid1, z_mid2):
        add_box(mesh, "PceWestStairMidLanding", x_st_w, x_st_e, y_mid_edge, Y_PCE_STAIR_N, z_mid - slab_t, z_mid, conc)
        add_box(mesh, "PceWestStairGlow", -8.95, -7.55, 6.62, 7.04, z_mid - slab_t - 0.04, z_mid - slab_t, fix_glow)
        # Iconic North open-edge dark steel 4-bar safety guardrail (Photo 10!)
        add_pipe_railing(
            mesh, "PceWestStairRail",
            Vector((x_st_w + 0.03, Y_PCE_STAIR_N - 0.10, z_mid)),
            Vector((x_st_e - 0.04, Y_PCE_STAIR_N - 0.10, z_mid)),
            bronze, height=1.06, bars=(0.28, 0.56, 0.82, 1.04), radius=0.018, post_spacing=1.0,
        )
        # Short inner-well return guardrail bridging the 0.31 m open slot between lower & upper flight rails
        add_pipe_railing(
            mesh, "PceWestStairWellReturn",
            Vector((x_rw, y_r_mid, z_mid)),
            Vector((x_re, y_r_mid, z_mid)),
            bronze, height=1.04, bars=(0.28, 0.56, 0.82, 1.02), radius=0.017, post_spacing=0.6,
            include_ends=(False, False),
        )
    # East safety guardrail on Mid-Landing 1 (Z=2.54 m) overlooking the open 1F North colonnade archway (Z <= 3.84 m)
    add_pipe_railing(
        mesh, "PceWestStairRail",
        Vector((x_st_e - 0.04, y_mid_edge + 0.03, z_mid1)),
        Vector((x_st_e - 0.04, Y_PCE_STAIR_N - 0.10, z_mid1)),
        bronze, height=1.06, bars=(0.28, 0.56, 0.82, 1.04), radius=0.018, post_spacing=0.85,
        include_ends=(True, False),
    )

    # 2F back landing inner-well return guardrail connecting Upper Flight 1 top post to Lower Flight 2 bottom post
    add_pipe_railing(
        mesh, "PceWestStairWellReturn",
        Vector((x_rw, y_r_back, z_2f)),
        Vector((x_re, y_r_back, z_2f)),
        bronze, height=1.04, bars=(0.28, 0.56, 0.82, 1.02), radius=0.017, post_spacing=0.6,
        include_ends=(False, False),
    )
    # 3F top landing safety guardrail across the East stairwell opening (leaves West arrival [x_st_w..x_rw] clear!)
    add_pipe_railing(
        mesh, "PceWestStairTopGuard",
        Vector((x_rw, y_r_back, z_3f)),
        Vector((x_st_e - 0.04, y_r_back, z_3f)),
        bronze, height=1.06, bars=(0.28, 0.56, 0.82, 1.04), radius=0.018, post_spacing=0.85,
        include_ends=(False, True),
    )

    # Monolithic Poured-in-Place Concrete Switchback Stair Flights (2 gentle half-flights per story, zero collisions!)
    story_specs = [
        # (z_bot, z_mid, z_top, n_lower, n_upper, z_clamp_lower)
        (z_1f, z_mid1, z_2f, 12, 11, z_1f),
        (z_2f, z_mid2, z_3f, 11, 11, -1e9),
    ]
    for zb, zm, zt, n_lo, n_hi, z_clamp in story_specs:
        # Lower Half-Flight (East side, climbs South -> North from back landing to mid-landing; soffit matches Photo 10!)
        add_concrete_stair_flight_y(
            mesh, "PceWestStairSteps", x_e0, x_e1, y_back_edge, y_mid_edge, zb, zm,
            n_steps=n_lo, tread_slot=steps_mat, soffit_slot=conc, slab_t=slab_t, z_floor_clamp=z_clamp,
        )
        add_pipe_railing(
            mesh, "PceWestStairFlightRail",
            Vector((x_re, y_r_back, zb)),
            Vector((x_re, y_r_mid, zm)),
            bronze, height=1.04, bars=(0.28, 0.56, 0.82, 1.02), radius=0.017, post_spacing=1.05,
        )
        # Upper Half-Flight (West side, climbs North -> South from mid-landing back up to next floor landing!)
        add_concrete_stair_flight_y(
            mesh, "PceWestStairSteps", x_w0, x_w1, y_mid_edge, y_back_edge, zm, zt,
            n_steps=n_hi, tread_slot=steps_mat, soffit_slot=conc, slab_t=slab_t,
        )
        add_pipe_railing(
            mesh, "PceWestStairFlightRail",
            Vector((x_rw, y_r_mid, zm)),
            Vector((x_rw, y_r_back, zt)),
            bronze, height=1.04, bars=(0.28, 0.56, 0.82, 1.02), radius=0.017, post_spacing=1.05,
        )

    # Back stairwell entrance doors on 1F, 2F, 3F at Y = y_stair_back (100% unobstructed on 1.30 m deep landings!)
    for z_fl in (z_1f, z_2f, z_3f):
        add_box(mesh, "PceWestStairDoorFrame", -9.05, -8.95, y_stair_back, y_stair_back + 0.10, z_fl, z_fl + 2.42, bronze)
        add_box(mesh, "PceWestStairDoorFrame", -7.55, -7.45, y_stair_back, y_stair_back + 0.10, z_fl, z_fl + 2.42, bronze)
        add_box(mesh, "PceWestStairDoorFrame", -8.95, -7.55, y_stair_back, y_stair_back + 0.10, z_fl + 2.32, z_fl + 2.42, bronze)
        add_box(mesh, "PceWestStairDoorLeaf", -8.95, -7.55, y_stair_back, y_stair_back + 0.06, z_fl, z_fl + 0.96, conc)
        add_box(mesh, "PceWestStairDoorFrame", -8.28, -8.22, y_stair_back + 0.06, y_stair_back + 0.09, z_fl + 0.96, z_fl + 2.32, bronze)
        add_cardinal_quad(
            mesh, "PceWestStairDoorGlass", "+Y", y_stair_back + 0.055, -8.95, -7.55, z_fl + 0.96, z_fl + 2.32,
            0.0, 1.40, 0.96, 2.32, glass,
        )
        add_box(mesh, "PceWestStairDoorBar", -8.92, -7.58, y_stair_back + 0.06, y_stair_back + 0.11, z_fl + 0.94, z_fl + 1.00, alu)

    # Continuous roof overhang & parapet crowning the West open stair loggia (matches Photo 10!)
    add_box(mesh, "PceWestStairRoof", X_BRIDGE_E, X_PCE_WEST, Y_BRIDGE_S, Y_PCE_STAIR_N, Z_PCE_ROOF, Z_PCE_PARAPET, conc)
    add_box(mesh, "PceWestStairRoofCap", X_BRIDGE_E - 0.04, X_PCE_WEST, Y_BRIDGE_S - 0.04, Y_PCE_STAIR_N + 0.04, Z_PCE_PARAPET, Z_PCE_CAP, conc)
    add_box(mesh, "PceWestStairTopGlow", -8.95, -7.55, 5.80, 6.40, Z_PCE_ROOF - 0.04, Z_PCE_ROOF, fix_glow)
    add_box(mesh, "PceWestStairTopGlow", -8.95, -7.55, 2.30, 2.70, Z_PCE_ROOF - 0.04, Z_PCE_ROOF, fix_glow)


# ==============================================================================
# Part 3: 1958 Neely Petroleum Engineering Building (East Wing + East/SE Brick Tower)
# ==============================================================================
def build_pce_east_wing(mesh, slots: dict[str, int]):
    conc = slots["PceCreamConcrete"]
    brick = slots["PceTowerBrick"]
    alu = slots["PceAluminumFrame"]
    glass = slots["PceWindowGlass"]
    frosted = slots["PceFrostedStairGlass"]
    clear_glass = slots["NeelyHedcoClearGlass"]
    sign_mat = slots["NeelyHedcoBronzeSign"]
    steps_mat = slots["NeelyHedcoStepsConcrete"]
    roof_mat = slots["NeelyHedcoRoofMembrane"]
    mech_mat = slots["NeelyHedcoMechMetal"]
    lobby_wall = slots["NeelyHedcoLobbyWall"]
    lobby_wood = slots["NeelyHedcoLobbyWood"]
    fix_glow = slots["NeelyHedcoFixtureGlow"]
    lobby_glow = slots["NeelyHedcoLobbyGlow"]
    bronze = slots["HedcoBronzeFrame"]

    # Bay 4 centerline X bounds (dead center of 9-bay North facade!)
    b4_x0 = X_PCE_BAY_START + 4 * PCE_BAY_W   # +11.1333
    b4_x1 = X_PCE_BAY_START + 5 * PCE_BAY_W   # +15.5067
    b4_cx = (b4_x0 + b4_x1) * 0.5             # +13.3200
    foyer_x0, foyer_x1 = b4_cx - 3.30, b4_cx + 3.30  # 6.60 m wide interior foyer behind Bay 4!
    foyer_y_back = 2.30

    # Bay 7 pier right edge on South facade (separates 7 concrete bays from SE brick+glass tower!)
    x_south_bays_end = X_PCE_BAY_START + 7 * PCE_BAY_W + 0.39  # +24.643 m

    # 1. Strictly Disjoint Inner Structural Core Zones (ZERO overlap with colonnade, foyer, or East/SE brick tower!)
    # 1F cores (stop at Y_PCE_COL_BACK = +6.15 so North Colonnade is 2.02 m deep!)
    add_box(mesh, "PceCore1F_W", X_PCE_WEST, foyer_x0, Y_PCE_SOUTH + 0.28, Y_PCE_COL_BACK, 0.0, Z_PCE_COL_CEIL, conc)
    add_box(mesh, "PceCore1F_CenterBack", foyer_x0, foyer_x1, Y_PCE_SOUTH + 0.28, foyer_y_back, 0.0, Z_PCE_COL_CEIL, conc)
    add_box(mesh, "PceCore1F_E", foyer_x1, x_south_bays_end, Y_PCE_SOUTH + 0.28, Y_PCE_COL_BACK, 0.0, Z_PCE_COL_CEIL, conc)
    add_box(mesh, "PceCore1F_NE", x_south_bays_end, X_PCE_SOUTH_E, Y_PCE_SE_STEP, Y_PCE_COL_BACK, 0.0, Z_PCE_COL_CEIL, conc)
    # 2F-3F cores (extend forward to Y_PCE_NORTH - 0.28 = +7.89 m above the shaded North colonnade & foyer!)
    add_box(mesh, "PceCoreUpper_Main", X_PCE_WEST, x_south_bays_end, Y_PCE_SOUTH + 0.28, Y_PCE_NORTH - 0.28, Z_PCE_COL_CEIL, Z_PCE_ROOF, conc)
    add_box(mesh, "PceCoreUpper_NE", x_south_bays_end, X_PCE_SOUTH_E, Y_PCE_SE_STEP, Y_PCE_NORTH - 0.28, Z_PCE_COL_CEIL, Z_PCE_ROOF, conc)
    add_box(mesh, "PceCoreUpper_Bay8", X_PCE_SOUTH_E, X_PCE_NORTH_E, Y_PCE_COL_BACK, Y_PCE_NORTH - 0.28, Z_PCE_COL_CEIL, Z_PCE_ROOF, conc)

    # 2. NORTH eQuad HERO FACADE (9 Symmetric Modular Bays + Shaded Ground Colonnade + Main Portal, Y = +8.17 m!)
    # 2a. 10 Continuous Vertical Precast Concrete Structural Columns (i = 0..9)
    z_col_top = 13.10
    for i in range(PCE_NUM_BAYS + 1):
        xc = X_PCE_BAY_START + i * PCE_BAY_W
        hw = 0.40 if i in (0, PCE_NUM_BAYS) else 0.37
        # Grounded base plinth collar (0 -> 0.14 m, concrete step stone) + freestanding column shaft (0.14 -> 3.84 m) -> ZERO overlap!
        add_box(mesh, "PceNorthColBase", xc - hw, xc + hw, Y_PCE_NORTH - 0.62, Y_PCE_NORTH, 0.0, 0.14, steps_mat)
        add_box(mesh, "PceNorthCol1F", xc - hw, xc + hw, Y_PCE_NORTH - 0.62, Y_PCE_NORTH, 0.14, Z_PCE_COL_CEIL, conc)
        # Upper 2F-3F vertical pilaster (Z = Z_PCE_COL_CEIL -> 13.10, meets core cleanly at Y_PCE_NORTH - 0.28!)
        add_box(mesh, "PceNorthPilasterUpper", xc - hw, xc + hw, Y_PCE_NORTH - 0.28, Y_PCE_NORTH, Z_PCE_COL_CEIL, z_col_top, conc)
    # Close Bay 8 East parapet return strictly above PceCoreUpper_Bay8 (Z in [13.68, 14.20]) & south of PceParapetN (Y <= 7.81) -> ZERO coplanar overlap!
    add_box(mesh, "PceBay8EastReturn", X_PCE_NORTH_E - 0.36, X_PCE_NORTH_E, Y_PCE_TOWER_N, Y_PCE_NORTH - 0.36, Z_PCE_ROOF, Z_PCE_PARAPET, conc)

    # 2b. Ground-Level Shaded North Colonnade Walkway, Soffit Light Strips, and Recessed 1F Lab Windows
    # Continuous inner walkway strictly BEHIND the freestanding columns (Y in [6.15, 7.55]) -> ZERO Z-fighting at column feet!
    add_box(mesh, "PceColonnadeWalkW", X_PCE_WEST, b4_x0 + 0.37, Y_PCE_COL_BACK, Y_PCE_NORTH - 0.62, 0.0, 0.08, steps_mat)
    add_box(mesh, "PceColonnadeWalkE", b4_x1 - 0.37, X_PCE_NORTH_E, Y_PCE_COL_BACK, Y_PCE_NORTH - 0.62, 0.0, 0.08, steps_mat)

    for b_idx in range(PCE_NUM_BAYS):
        hw_l = 0.40 if b_idx == 0 else 0.37
        hw_r = 0.40 if b_idx == PCE_NUM_BAYS - 1 else 0.37
        bx0 = X_PCE_BAY_START + b_idx * PCE_BAY_W + hw_l
        bx1 = X_PCE_BAY_START + (b_idx + 1) * PCE_BAY_W - hw_r
        bcx = (bx0 + bx1) * 0.5

        # Threshold paving slab strictly between adjacent freestanding columns (Y in [7.55, 8.15], skip Bay 4 stairs!)
        if b_idx != 4:
            add_box(mesh, "PceColonnadeThreshold", bx0, bx1, Y_PCE_NORTH - 0.62, Y_PCE_NORTH - 0.02, 0.0, 0.08, steps_mat)

        # Warm linear soffit light strip centered in every colonnade bay (with sleek bezel rim, 2 cm below soffit!)
        add_box(mesh, "PceColonnadeSoffitRim", bcx - 0.99, bcx + 0.99, 6.91, 7.29, Z_PCE_COL_CEIL - 0.025, Z_PCE_COL_CEIL, alu)
        add_box(mesh, "PceColonnadeSoffitGlow", bcx - 0.95, bcx + 0.95, 6.95, 7.25, Z_PCE_COL_CEIL - 0.05, Z_PCE_COL_CEIL - 0.025, fix_glow)

        # Recessed 1F Laboratory Window along colonnade back wall Y_PCE_COL_BACK = +6.15 (skip center Bay 4 portal!)
        if b_idx != 4:
            # Apron wall below window & header above window (proud 0.16 m from colonnade back wall)
            add_box(mesh, "PceCol1F_Apron", bx0, bx1, Y_PCE_COL_BACK, Y_PCE_COL_BACK + 0.18, 0.08, 0.98, conc)
            add_box(mesh, "PceCol1F_Sill", bx0, bx1, Y_PCE_COL_BACK, Y_PCE_COL_BACK + 0.24, 0.98, 1.06, conc)
            add_pce_window_5x4(mesh, "+Y", Y_PCE_COL_BACK + 0.28, bx0, bx1, 1.06, 3.54, b_idx, 0, slots, cols=5, rows=4)
            add_box(mesh, "PceCol1F_Head", bx0, bx1, Y_PCE_COL_BACK, Y_PCE_COL_BACK + 0.18, 3.54, Z_PCE_COL_CEIL, conc)

        # 2F & 3F Horizontal Precast Spandrels, Sills, and Iconic 5x4 Aluminum Windows on North Facade (Y_PCE_NORTH = +8.17)
        # Spandrel above 1F colonnade (Z = 3.84 -> 5.14)
        add_box(mesh, "PceNorthSpandrel2F", bx0, bx1, Y_PCE_NORTH - 0.28, Y_PCE_NORTH - 0.10, Z_PCE_COL_CEIL, 5.14, conc)
        add_box(mesh, "PceNorthSill2F", bx0, bx1, Y_PCE_NORTH - 0.28, Y_PCE_NORTH - 0.04, 5.14, 5.22, conc)
        add_pce_window_5x4(mesh, "+Y", Y_PCE_NORTH, bx0, bx1, 5.22, 7.78, b_idx, 1, slots, cols=5, rows=4)

        # Spandrel between 2F & 3F (Z = 7.78 -> 9.38)
        add_box(mesh, "PceNorthSpandrel3F", bx0, bx1, Y_PCE_NORTH - 0.28, Y_PCE_NORTH - 0.10, 7.78, 9.38, conc)
        add_box(mesh, "PceNorthSill3F", bx0, bx1, Y_PCE_NORTH - 0.28, Y_PCE_NORTH - 0.04, 9.38, 9.46, conc)
        add_pce_window_5x4(mesh, "+Y", Y_PCE_NORTH, bx0, bx1, 9.46, 12.02, b_idx, 2, slots, cols=5, rows=4)

        # Upper lintel spandrel above 3F window up to parapet (12.02 -> 13.10)
        add_box(mesh, "PceNorthSpandrelHead", bx0, bx1, Y_PCE_NORTH - 0.28, Y_PCE_NORTH - 0.10, 12.02, z_col_top, conc)

    # 2c. Main North eQuad Portal Entry (Center Bay 4: Steps + Handrails + Cantilever Canopy + Clear Glass + 3D Foyer!)
    px0, px1 = b4_x0 + 0.37, b4_x1 - 0.37  # Clear opening 3.633 m wide (X in [11.503, 15.137])
    z_land = 0.48
    # 3 Broad concrete entry steps tucked cleanly inside the 2.02 m colonnade (strictly between Bay 4 columns px0..px1 -> ZERO column Z-fighting!)
    add_box(mesh, "PcePortalLanding", px0, px1, Y_PCE_COL_BACK, 7.25, 0.0, z_land, steps_mat)
    for st in range(3):
        zt = z_land - (st + 1) * (z_land / 4.0)
        ys0 = 7.25 + st * 0.30
        ys1 = ys0 + 0.30
        add_box(mesh, "PcePortalSteps", px0, px1, ys0, ys1, 0.0, zt, steps_mat)
    # Two crisp anodized tubular steel stair handrails flanking the entry steps
    for rx in (px0 + 0.14, px1 - 0.14):
        add_pipe_railing(
            mesh, "PcePortalHandrails",
            Vector((rx, 8.10, 0.08)),
            Vector((rx, 7.28, z_land)),
            alu, height=0.92, bars=(0.45, 0.90), radius=0.018, post_spacing=0.90,
        )

    # Mid-Century Cantilevered Concrete Entry Canopy above Bay 4 (Z = 3.88 -> 4.62 m -> 3.88 m clear height!)
    can_x0, can_x1 = b4_cx - 3.72, b4_cx + 3.72  # 7.44 m wide canopy fascia centered on Bay 4!
    add_box(mesh, "PcePortalCanopy", can_x0, can_x1, Y_PCE_NORTH, Y_PCE_NORTH + 0.82, 3.88, 4.62, conc)
    add_box(mesh, "PcePortalCanopyTrim", can_x0 - 0.03, can_x1 + 0.03, Y_PCE_NORTH, Y_PCE_NORTH + 0.85, 4.58, 4.66, alu)
    add_box(mesh, "PcePortalCanopyGlow", b4_cx - 2.20, b4_cx + 2.20, Y_PCE_NORTH + 0.28, Y_PCE_NORTH + 0.56, 3.84, 3.88, fix_glow)
    # Crisp 3D Beveled Bronze Signage on the Entry Canopy Fascia facing eQuad Central Lawn (+Y)!
    add_3d_text(
        mesh, "PcePortalSign1", "NEELY", FONT_SANS_BOLD,
        size=0.29, extrude=0.038, bevel=0.003, slot=sign_mat,
        face_dir="+Y", origin_xyz=(b4_cx, Y_PCE_NORTH + 0.835, 4.27),
        align_x="CENTER", letter_spacing=1.22, resolution_u=2,
    )
    add_3d_text(
        mesh, "PcePortalSign2", "PETROLEUM & CHEMICAL ENGINEERING", FONT_SANS_BOLD,
        size=0.23, extrude=0.032, bevel=0.003, slot=sign_mat,
        face_dir="+Y", origin_xyz=(b4_cx, Y_PCE_NORTH + 0.835, 3.96),
        align_x="CENTER", letter_spacing=1.08, resolution_u=2,
    )

    # Recessed Glazed Aluminum Portal Curtain Wall + Double Doors (at Y = +6.15, Z = 0.48 -> 3.84 m)
    yp_f0, yp_f1 = Y_PCE_COL_BACK - 0.04, Y_PCE_COL_BACK + 0.08
    z_pt = Z_PCE_COL_CEIL
    z_pdoor = 2.74
    add_box(mesh, "PcePortalFrame", px0, px1, yp_f0, yp_f1, z_land, z_land + 0.07, alu)
    add_box(mesh, "PcePortalFrame", px0, px1, yp_f0, yp_f1, z_pt - 0.07, z_pt, alu)
    add_box(mesh, "PcePortalFrame", px0, px0 + 0.08, yp_f0, yp_f1, z_land + 0.07, z_pt - 0.07, alu)
    add_box(mesh, "PcePortalFrame", px1 - 0.08, px1, yp_f0, yp_f1, z_land + 0.07, z_pt - 0.07, alu)
    add_box(mesh, "PcePortalTransom", px0 + 0.08, px1 - 0.08, yp_f0, yp_f1, z_pdoor - 0.04, z_pdoor + 0.05, alu)
    # Flanking sidelight mullions + center double-door astragal
    for mx in (b4_cx - 0.94, b4_cx, b4_cx + 0.94):
        is_c = abs(mx - b4_cx) < 0.05
        hw = 0.030 if is_c else 0.042
        add_box(mesh, "PcePortalMullion", mx - hw, mx + hw, yp_f0, yp_f1 + 0.02, z_land + 0.07, (z_pdoor - 0.04) if is_c else (z_pt - 0.07), alu)
    # Double door bottom kick rails + bronze pull handles
    add_box(mesh, "PcePortalDoorKick", b4_cx - 0.90, b4_cx + 0.90, yp_f0 + 0.01, yp_f1 - 0.01, z_land + 0.07, z_land + 0.28, alu)
    for hx in (b4_cx - 0.16, b4_cx + 0.16):
        tube(mesh, "PcePortalPull", [(hx, yp_f1 + 0.05, z_land + 0.88, 0.014), (hx, yp_f1 + 0.05, z_land + 1.28, 0.014)], sign_mat, sides=8)
    # SINGLE-SHEET OUTWARD (+Y) CLEAR GLASS QUAD (NeelyHedcoClearGlass!)
    add_cardinal_quad(
        mesh, "PcePortalClearGlass", "+Y", yp_f0 - 0.03, px0 + 0.08, px1 - 0.08, z_land + 0.07, z_pt - 0.07,
        0.0, px1 - px0 - 0.16, 0.0, z_pt - z_land - 0.14, clear_glass,
    )

    # Real 3D Visible Warm-Lit PCE Main Foyer behind NeelyHedcoClearGlass (X in [10.06, 16.58], Y in [2.34, 6.07], ceiling 6 cm clear below PceCoreUpper_Main at 3.84!)
    z_fc_top = z_pt - 0.06  # 3.78 m (6 cm clear below PceCoreUpper_Main at 3.84!)
    z_fc_bot = z_pt - 0.12  # 3.72 m interior foyer ceiling plane
    add_box(mesh, "PceFoyerFloor", foyer_x0 + 0.04, foyer_x1 - 0.04, foyer_y_back + 0.04, yp_f0 - 0.04, 0.0, z_land, lobby_wall)
    add_box(mesh, "PceFoyerCeil", foyer_x0 + 0.04, foyer_x1 - 0.04, foyer_y_back + 0.04, yp_f0 - 0.04, z_fc_bot, z_fc_top, lobby_wall)
    add_box(mesh, "PceFoyerBackWall", foyer_x0 + 0.04, foyer_x1 - 0.04, foyer_y_back + 0.04, foyer_y_back + 0.14, z_land, z_fc_bot, lobby_wall)
    add_box(mesh, "PceFoyerSideW", foyer_x0 + 0.04, foyer_x0 + 0.14, foyer_y_back + 0.14, yp_f0 - 0.04, z_land, z_fc_bot, lobby_wall)
    add_box(mesh, "PceFoyerSideE", foyer_x1 - 0.14, foyer_x1 - 0.04, foyer_y_back + 0.14, yp_f0 - 0.04, z_land, z_fc_bot, lobby_wall)
    # Close interior wall wings on North side of foyer flanking the Bay 4 opening (2 cm clear of Y_PCE_COL_BACK!)
    add_box(mesh, "PceFoyerFrontStubW", foyer_x0 + 0.14, px0, yp_f0 - 0.14, Y_PCE_COL_BACK - 0.02, z_land, z_fc_bot, lobby_wall)
    add_box(mesh, "PceFoyerFrontStubE", px1, foyer_x1 - 0.14, yp_f0 - 0.14, Y_PCE_COL_BACK - 0.02, z_land, z_fc_bot, lobby_wall)
    # Walnut acoustic wood-slat feature wall + bronze department directory + mid-century bench + 2 warm troffers!
    add_box(mesh, "PceFoyerWoodBack", b4_cx - 2.45, b4_cx + 2.45, foyer_y_back + 0.14, foyer_y_back + 0.20, z_land, z_land + 2.75, lobby_wood)
    for slat_i in range(15):
        sx = (b4_cx - 2.30) + slat_i * 0.328
        add_box(mesh, "PceFoyerWoodSlats", sx - 0.035, sx + 0.035, foyer_y_back + 0.20, foyer_y_back + 0.25, z_land + 0.10, z_land + 2.68, lobby_wood)
    add_box(mesh, "PceFoyerBoardFrame", b4_cx - 1.18, b4_cx + 1.18, foyer_y_back + 0.25, foyer_y_back + 0.30, z_land + 1.15, z_land + 2.22, sign_mat)
    add_box(mesh, "PceFoyerBoardInlay", b4_cx - 1.08, b4_cx + 1.08, foyer_y_back + 0.30, foyer_y_back + 0.32, z_land + 1.25, z_land + 2.12, lobby_wall)
    # Mid-century foyer bench along back wall (visible through clear portal glass!)
    add_box(mesh, "PceFoyerBenchLegs", b4_cx - 1.05, b4_cx - 0.95, foyer_y_back + 0.55, foyer_y_back + 1.05, z_land, z_land + 0.42, bronze)
    add_box(mesh, "PceFoyerBenchLegs", b4_cx + 0.95, b4_cx + 1.05, foyer_y_back + 0.55, foyer_y_back + 1.05, z_land, z_land + 0.42, bronze)
    add_box(mesh, "PceFoyerBenchSeat", b4_cx - 1.15, b4_cx + 1.15, foyer_y_back + 0.52, foyer_y_back + 1.08, z_land + 0.42, z_land + 0.50, lobby_wood)
    for ty in (3.55, 4.95):
        add_box(mesh, "PceFoyerTrofferRim", b4_cx - 1.40, b4_cx + 1.40, ty - 0.34, ty + 0.34, z_fc_bot - 0.02, z_fc_bot, alu)
        add_box(mesh, "PceFoyerTroffer", b4_cx - 1.34, b4_cx + 1.34, ty - 0.28, ty + 0.28, z_fc_bot - 0.05, z_fc_bot - 0.02, lobby_glow)

    # 3. SOUTH BLOOM WALK FACADE (7 Modular Concrete Bays 0..6, Y = -8.97 m — exact Photo 04 rhythm!)
    for i in range(8):
        xc = X_PCE_BAY_START + i * PCE_BAY_W
        hw = 0.40 if i == 0 else (0.39 if i == 7 else 0.37)
        add_box(mesh, "PceSouthPilaster", xc - hw, xc + hw, Y_PCE_SOUTH, Y_PCE_SOUTH + 0.28, 0.0, z_col_top, conc)
    for b_idx in range(7):
        hw_l = 0.40 if b_idx == 0 else 0.37
        hw_r = 0.39 if b_idx == 6 else 0.37
        bx0 = X_PCE_BAY_START + b_idx * PCE_BAY_W + hw_l
        bx1 = X_PCE_BAY_START + (b_idx + 1) * PCE_BAY_W - hw_r
        for fl in range(3):
            zf = Z_PCE_BASE + fl * PCE_FLOOR_H
            wz0, wz1 = zf + 0.62, zf + 3.18
            sp_b = 0.0 if fl == 0 else zf - 0.46
            add_box(mesh, "PceSouthSpandrel", bx0, bx1, Y_PCE_SOUTH + 0.10, Y_PCE_SOUTH + 0.28, sp_b, wz0 - 0.08, conc)
            add_box(mesh, "PceSouthSill", bx0, bx1, Y_PCE_SOUTH + 0.04, Y_PCE_SOUTH + 0.28, wz0 - 0.08, wz0, conc)
            add_pce_window_5x4(mesh, "-Y", Y_PCE_SOUTH, bx0, bx1, wz0, wz1, b_idx, fl, slots, cols=5, rows=4)
        # Upper lintel above 3F window up to parapet
        add_box(mesh, "PceSouthSpandrelHead", bx0, bx1, Y_PCE_SOUTH + 0.10, Y_PCE_SOUTH + 0.28, 12.02, z_col_top, conc)

    # 4. PCE Main Roof Parapet, Coping & Membrane (Z = 13.10 -> 14.32 m)
    add_box(mesh, "PceParapetN", X_PCE_WEST, X_PCE_NORTH_E, Y_PCE_NORTH - 0.36, Y_PCE_NORTH, z_col_top, Z_PCE_PARAPET, conc)
    add_box(mesh, "PceParapetCapN", X_PCE_WEST, X_PCE_NORTH_E + 0.04, Y_PCE_NORTH - 0.40, Y_PCE_NORTH + 0.04, Z_PCE_PARAPET, Z_PCE_CAP, conc)
    add_box(mesh, "PceParapetS", X_PCE_WEST, x_south_bays_end, Y_PCE_SOUTH, Y_PCE_SOUTH + 0.36, z_col_top, Z_PCE_PARAPET, conc)
    add_box(mesh, "PceParapetCapS", X_PCE_WEST, x_south_bays_end + 0.04, Y_PCE_SOUTH - 0.04, Y_PCE_SOUTH + 0.40, Z_PCE_PARAPET, Z_PCE_CAP, conc)
    add_box(mesh, "PceParapetW", X_PCE_WEST, X_PCE_WEST + 0.36, Y_PCE_SOUTH + 0.36, Y_PCE_NORTH - 0.36, Z_PCE_ROOF, Z_PCE_PARAPET, conc)
    # Recessed roof membrane (strictly inside parapets & west of East Brick Tower)
    add_box(mesh, "PceRoofMembrane1", X_PCE_WEST + 0.36, x_south_bays_end, Y_PCE_SOUTH + 0.36, Y_PCE_NORTH - 0.36, Z_PCE_ROOF, Z_PCE_ROOF + 0.06, roof_mat)
    add_box(mesh, "PceRoofMembrane2", x_south_bays_end, X_PCE_SOUTH_E, Y_PCE_SE_STEP, Y_PCE_NORTH - 0.36, Z_PCE_ROOF, Z_PCE_ROOF + 0.06, roof_mat)

    # 5. SE RED-BRICK + 5-PANEL VERTICAL FROSTED GLASS STAIR TOWER & '923' ENTRANCE (Photo 04!)
    # X in [x_south_bays_end (+24.643), X_PCE_SOUTH_E (+30.50)], Y in [Y_PCE_SOUTH (-8.97), Y_PCE_SE_STEP (-3.80)], Z = 0 -> 14.00 m
    se_x0, se_x1 = x_south_bays_end, X_PCE_SOUTH_E
    se_split = 28.32  # Left 3.46 m running-bond red brick + Right 1.96 m vertical 5-panel glass stair shaft + 923 door!
    z_se_top = 13.98
    # White precast concrete vertical border ribs & top cornice frame (Photo 04!)
    add_box(mesh, "PceSETowerFrameL", se_x0, se_x0 + 0.22, Y_PCE_SOUTH, Y_PCE_SE_STEP, 0.0, z_se_top - 0.22, conc)
    add_box(mesh, "PceSETowerFrameR", se_x1 - 0.22, se_x1, Y_PCE_SOUTH, Y_PCE_SE_STEP, 0.0, z_se_top - 0.22, conc)
    add_box(mesh, "PceSETowerCap", se_x0, se_x1, Y_PCE_SOUTH - 0.02, Y_PCE_SE_STEP, z_se_top - 0.22, z_se_top, conc)
    # Left 3.46 m Full-Height USC Red-Brick Wall (recessed 2 cm behind concrete border -> zero coplanar overlap!)
    add_box(mesh, "PceSETowerBrick", se_x0 + 0.22, se_split, Y_PCE_SOUTH + 0.02, Y_PCE_SE_STEP, 0.0, z_se_top - 0.22, brick)
    # 3D Louvered attic vent near top of red brick panel (Photo 04!)
    add_louver_grille(mesh, "PceSETowerVent", "-Y", Y_PCE_SOUTH + 0.02, se_x0 + 0.68, se_x0 + 1.28, 12.86, 13.40, 5, bronze, mech_mat, depth=0.06)
    # Photo-verified 3D dark-bronze lettering on SE red-brick wall (Photo 04 eye level!)
    add_3d_text(
        mesh, "PceSESign1", "NEELY PETROLEUM", FONT_SANS_BOLD,
        size=0.19, extrude=0.024, bevel=0.002, slot=sign_mat,
        face_dir="-Y", origin_xyz=((se_x0 + 0.22 + se_split) * 0.5, Y_PCE_SOUTH + 0.005, 4.35),
        align_x="CENTER", letter_spacing=1.08, resolution_u=2,
    )
    add_3d_text(
        mesh, "PceSESign2", "ENGINEERING", FONT_SANS_BOLD,
        size=0.19, extrude=0.024, bevel=0.002, slot=sign_mat,
        face_dir="-Y", origin_xyz=((se_x0 + 0.22 + se_split) * 0.5, Y_PCE_SOUTH + 0.005, 4.02),
        align_x="CENTER", letter_spacing=1.12, resolution_u=2,
    )
    # Right 1.96 m Vertical 5-Stack Frosted Glass Stair Shaft (Z = 3.20 -> 13.76 m) + Recessed '923' Entry (Z = 0 -> 3.20 m)
    gx0, gx1 = se_split, se_x1 - 0.22
    # Solid interior backing behind frosted stair glass (Z = 3.20 -> 13.76)
    add_box(mesh, "PceSEStairShaftCore", gx0, gx1, Y_PCE_SOUTH + 0.22, Y_PCE_SE_STEP, 3.20, z_se_top - 0.22, conc)
    # 5 Stacked Aluminum-Framed Milky/Frosted Stair Panels (Photo 04!)
    n_panels = 5
    z_g_bot, z_g_top = 3.20, z_se_top - 0.22
    ph = (z_g_top - z_g_bot) / n_panels
    for k in range(n_panels):
        pz0 = z_g_bot + k * ph
        pz1 = pz0 + ph
        add_box(mesh, "PceSEStairTransom", gx0, gx1, Y_PCE_SOUTH + 0.06, Y_PCE_SOUTH + 0.16, pz0, pz0 + 0.06, alu)
        add_cardinal_quad(
            mesh, "PceSEStairFrosted", "-Y", Y_PCE_SOUTH + 0.18, gx0 + 0.04, gx1 - 0.04, pz0 + 0.06, pz1 - 0.02,
            0.0, gx1 - gx0 - 0.08, 0.0, ph - 0.08, frosted,
        )
    add_box(mesh, "PceSEStairTopBar", gx0, gx1, Y_PCE_SOUTH + 0.06, Y_PCE_SOUTH + 0.16, z_g_top - 0.06, z_g_top, alu)
    add_box(mesh, "PceSEStairJambL", gx0, gx0 + 0.05, Y_PCE_SOUTH + 0.06, Y_PCE_SOUTH + 0.16, z_g_bot, z_g_top, alu)
    add_box(mesh, "PceSEStairJambR", gx1 - 0.05, gx1, Y_PCE_SOUTH + 0.06, Y_PCE_SOUTH + 0.16, z_g_bot, z_g_top, alu)

    # Recessed '923' South Double-Door Entrance + Warm Vestibule (Z = 0 -> 3.20 m, Photo 04!)
    y_923_door = Y_PCE_SOUTH + 0.72
    add_box(mesh, "Pce923PorchFloor", gx0, gx1, Y_PCE_SOUTH, y_923_door, 0.0, 0.08, steps_mat)
    add_box(mesh, "Pce923PorchSoffit", gx0, gx1, Y_PCE_SOUTH, y_923_door, 3.12, 3.20, conc)
    add_box(mesh, "Pce923PorchGlow", gx0 + 0.40, gx1 - 0.40, Y_PCE_SOUTH + 0.25, Y_PCE_SOUTH + 0.50, 3.09, 3.12, fix_glow)
    # Aluminum transom + double glass doors
    add_box(mesh, "Pce923Header", gx0, gx1, y_923_door - 0.04, y_923_door + 0.06, 2.38, 3.12, bronze)
    add_3d_text(
        mesh, "Pce923Number", "923", FONT_SANS_BOLD,
        size=0.18, extrude=0.022, bevel=0.002, slot=alu,
        face_dir="-Y", origin_xyz=((gx0 + gx1) * 0.5, y_923_door - 0.05, 2.52),
        align_x="CENTER", letter_spacing=1.10, resolution_u=2,
    )
    add_box(mesh, "Pce923DoorFrame", gx0, gx0 + 0.07, y_923_door - 0.04, y_923_door + 0.06, 0.08, 2.38, alu)
    add_box(mesh, "Pce923DoorFrame", gx1 - 0.07, gx1, y_923_door - 0.04, y_923_door + 0.06, 0.08, 2.38, alu)
    gm = (gx0 + gx1) * 0.5
    add_box(mesh, "Pce923DoorAstragal", gm - 0.03, gm + 0.03, y_923_door - 0.04, y_923_door + 0.06, 0.08, 2.38, alu)
    add_box(mesh, "Pce923DoorKick", gx0 + 0.07, gx1 - 0.07, y_923_door - 0.03, y_923_door + 0.05, 0.08, 0.30, alu)
    # Single-sheet outward (-Y) clear glass quad behind 923 doors
    add_cardinal_quad(
        mesh, "Pce923ClearGlass", "-Y", y_923_door + 0.07, gx0 + 0.07, gx1 - 0.07, 0.30, 2.38,
        0.0, gx1 - gx0 - 0.14, 0.0, 2.08, clear_glass,
    )
    # Warm interior stair vestibule behind 923 doors (Y in [-8.18, -3.80])
    add_box(mesh, "Pce923VestFloor", gx0, gx1, y_923_door + 0.08, Y_PCE_SE_STEP, 0.0, 0.08, lobby_wall)
    add_box(mesh, "Pce923VestBack", gx0, gx1, Y_PCE_SE_STEP - 0.18, Y_PCE_SE_STEP, 0.08, 3.12, lobby_wall)
    add_box(mesh, "Pce923VestSideL", gx0, gx0 + 0.10, y_923_door + 0.08, Y_PCE_SE_STEP - 0.18, 0.08, 3.12, lobby_wall)
    add_box(mesh, "Pce923VestSideR", gx1 - 0.10, gx1, y_923_door + 0.08, Y_PCE_SE_STEP - 0.18, 0.08, 3.12, lobby_wall)
    add_box(mesh, "Pce923VestGlow", gm - 0.45, gm + 0.45, -7.20, -6.20, 3.06, 3.12, lobby_glow)

    # 6. EAST PROJECTING RED-BRICK & VERTICAL GLASS END STAIR TOWER (X in [+30.50, +36.19], Y in [-3.80, +7.13], Z -> 16.92 m!)
    # Exact match to Photo 05 (facing Vivian Hall & SE passage) + exact LARIAC6 16.92 m peak!
    # 6a. South White-Framed Vertical Stair Window Wing (Y in [-3.80, -1.55], Z = 0 -> 14.20 m, Photo 05!)
    # Note: ALL vertical framing piers stop cleanly at Z_PCE_ROOF (13.68 m) where PceEastGlassRoof begins -> ZERO Z-fighting!
    add_box(mesh, "PceEastGlassCore", X_PCE_SOUTH_E, X_PCE_TOWER_E - 0.28, Y_PCE_SE_STEP + 0.28, Y_PCE_TOWER_GLASS, 0.0, Z_PCE_ROOF, conc)
    add_box(mesh, "PceEastGlassFrameN", X_PCE_TOWER_E - 0.28, X_PCE_TOWER_E, Y_PCE_TOWER_GLASS - 0.24, Y_PCE_TOWER_GLASS, 0.0, Z_PCE_ROOF, conc)
    add_box(mesh, "PceEastGlassFrameSE", X_PCE_TOWER_E - 0.28, X_PCE_TOWER_E, Y_PCE_SE_STEP, Y_PCE_SE_STEP + 0.28, 0.0, Z_PCE_ROOF, conc)
    add_box(mesh, "PceEastGlassFrameSW", X_PCE_SOUTH_E, X_PCE_SOUTH_E + 0.65, Y_PCE_SE_STEP, Y_PCE_SE_STEP + 0.28, 0.0, Z_PCE_ROOF, conc)
    add_box(mesh, "PceEastGlassRoof", X_PCE_SOUTH_E, X_PCE_TOWER_E, Y_PCE_SE_STEP, Y_PCE_TOWER_GLASS, Z_PCE_ROOF, Z_PCE_PARAPET, conc)
    add_box(mesh, "PceEastGlassCap", X_PCE_SOUTH_E, X_PCE_TOWER_E + 0.04, Y_PCE_SE_STEP - 0.04, Y_PCE_TOWER_GLASS, Z_PCE_PARAPET, Z_PCE_CAP, conc)
    # South (-Y) 3-story recessed aluminum lab/stair windows on SE return wall (X in [31.15, 35.91], Y = -3.80)
    for fl in range(3):
        zf = Z_PCE_BASE + fl * PCE_FLOOR_H
        wz0, wz1 = zf + 0.62, zf + 3.18
        sp_b = 0.0 if fl == 0 else zf - 0.46
        add_box(mesh, "PceEastSouthSpandrel", X_PCE_SOUTH_E + 0.65, X_PCE_TOWER_E - 0.28, Y_PCE_SE_STEP + 0.10, Y_PCE_SE_STEP + 0.28, sp_b, wz0 - 0.08, conc)
        add_box(mesh, "PceEastSouthSill", X_PCE_SOUTH_E + 0.65, X_PCE_TOWER_E - 0.28, Y_PCE_SE_STEP + 0.04, Y_PCE_SE_STEP + 0.28, wz0 - 0.08, wz0, conc)
        add_pce_window_5x4(mesh, "-Y", Y_PCE_SE_STEP, X_PCE_SOUTH_E + 0.65, X_PCE_TOWER_E - 0.28, wz0, wz1, 8, fl, slots, cols=4, rows=4)
    add_box(mesh, "PceEastSouthHead", X_PCE_SOUTH_E + 0.65, X_PCE_TOWER_E - 0.28, Y_PCE_SE_STEP + 0.10, Y_PCE_SE_STEP + 0.28, 12.02, Z_PCE_ROOF, conc)
    # East (+X) 3-story vertical silver-aluminum stair window bay facing Vivian Hall (Photo 05!)
    ey0, ey1 = Y_PCE_SE_STEP + 0.28, Y_PCE_TOWER_GLASS - 0.24
    add_box(mesh, "PceEastGlassBase", X_PCE_TOWER_E - 0.28, X_PCE_TOWER_E, ey0, ey1, 0.0, 0.90, conc)
    add_cardinal_quad(
        mesh, "PceEastStairGlass", "+X", X_PCE_TOWER_E - 0.22, ey0, ey1, 0.90, Z_PCE_ROOF,
        0.0, ey1 - ey0, 0.90, Z_PCE_ROOF, glass,
    )
    # Crisp silver anodized horizontal transoms & vertical mullions on East stair glazing
    for k in range(6):
        zt = 0.90 + (Z_PCE_ROOF - 0.90) * (k / 5.0)
        add_box(mesh, "PceEastStairTransom", X_PCE_TOWER_E - 0.20, X_PCE_TOWER_E - 0.06, ey0, ey1, zt - 0.035, zt + 0.035, alu)
    for k in range(1, 3):
        ym = ey0 + (ey1 - ey0) * (k / 3.0)
        add_box(mesh, "PceEastStairMullion", X_PCE_TOWER_E - 0.19, X_PCE_TOWER_E - 0.08, ym - 0.02, ym + 0.02, 0.90, Z_PCE_ROOF, alu)

    # 6b. Main Monumental East Red-Brick Stair & Mechanical Tower (Reaches Exact 16.92 m LARIAC6 Peak!)
    # Strictly partitioned into 3 disjoint blocks so zero overlap with North Bay 8 colonnade or parapet!
    # Block 1: Projecting East face X in [33.40, 36.19], Y in [-1.55, +7.13], Z = 0.45 -> 16.80 (on 0.45 m plinth)
    add_box(mesh, "PceEastTowerPlinth", X_PCE_NORTH_E, X_PCE_TOWER_E - 0.03, Y_PCE_TOWER_GLASS, Y_PCE_TOWER_N - 0.03, 0.0, 0.45, conc)
    add_box(mesh, "PceEastTowerBrickE", X_PCE_NORTH_E, X_PCE_TOWER_E, Y_PCE_TOWER_GLASS, Y_PCE_TOWER_N, 0.45, Z_PCE_PEAK - 0.12, brick)
    # Block 2: Inner West tower body X in [30.50, 33.40], Y in [-1.55, +6.15], Z = 0.0 -> 16.80
    add_box(mesh, "PceEastTowerBrickW", X_PCE_SOUTH_E, X_PCE_NORTH_E, Y_PCE_TOWER_GLASS, Y_PCE_COL_BACK, 0.0, Z_PCE_PEAK - 0.12, brick)
    # Block 3: Upper crown over Bay 8 roof X in [30.50, 33.40], Y in [+6.15, +7.13], Z = Z_PCE_CAP -> 16.80
    add_box(mesh, "PceEastTowerBrickCrown", X_PCE_SOUTH_E, X_PCE_NORTH_E, Y_PCE_COL_BACK, Y_PCE_TOWER_N, Z_PCE_CAP, Z_PCE_PEAK - 0.12, brick)
    # Crisp dark bronze coping cap reaching exact 16.92 m + recessed roof membrane
    add_box(mesh, "PceEastTowerCoping", X_PCE_SOUTH_E - 0.04, X_PCE_TOWER_E + 0.04, Y_PCE_TOWER_GLASS - 0.04, Y_PCE_TOWER_N + 0.04, Z_PCE_PEAK - 0.12, Z_PCE_PEAK, bronze)
    add_box(mesh, "PceEastTowerRoof", X_PCE_SOUTH_E + 0.25, X_PCE_TOWER_E - 0.25, Y_PCE_TOWER_GLASS + 0.25, Y_PCE_TOWER_N - 0.25, Z_PCE_PEAK - 0.18, Z_PCE_PEAK - 0.11, roof_mat)
    # Architectural East brick pilaster accent ribs + 3D framed louvered mechanical exhaust grille facing Vivian Hall (+X)!
    for py in (0.40, 5.20):
        add_box(mesh, "PceEastTowerRib", X_PCE_TOWER_E, X_PCE_TOWER_E + 0.08, py - 0.22, py + 0.22, 0.45, Z_PCE_PEAK - 0.14, brick)
    add_louver_grille(mesh, "PceEastTowerVent", "+X", X_PCE_TOWER_E, 1.35, 4.25, 14.65, 16.15, 10, bronze, mech_mat, depth=0.09)
    # Vertical recessed-frame stairwell slit window facing North (+Y, toward eQuad) on East brick tower!
    add_box(mesh, "PceEastNorthSlitF", 34.25, 35.35, Y_PCE_TOWER_N, Y_PCE_TOWER_N + 0.09, 1.40, 1.46, alu)
    add_box(mesh, "PceEastNorthSlitF", 34.25, 35.35, Y_PCE_TOWER_N, Y_PCE_TOWER_N + 0.09, 13.74, 13.80, alu)
    add_box(mesh, "PceEastNorthSlitF", 34.25, 34.31, Y_PCE_TOWER_N, Y_PCE_TOWER_N + 0.09, 1.46, 13.74, alu)
    add_box(mesh, "PceEastNorthSlitF", 35.29, 35.35, Y_PCE_TOWER_N, Y_PCE_TOWER_N + 0.09, 1.46, 13.74, alu)
    for zt in (4.54, 7.62, 10.70):
        add_box(mesh, "PceEastNorthSlitBar", 34.31, 35.29, Y_PCE_TOWER_N, Y_PCE_TOWER_N + 0.08, zt - 0.025, zt + 0.025, alu)
    add_cardinal_quad(
        mesh, "PceEastNorthSlitGlass", "+Y", Y_PCE_TOWER_N + 0.02, 34.31, 35.29, 1.46, 13.74,
        0.0, 0.98, 1.46, 13.74, glass,
    )

    # 7. PCE Rooftop Laboratory Mechanical Penthouse & Chemical Fume-Hood Exhaust Stacks (Research Report §3.8!)
    # Recessed >= 2.8 m inside parapets so clean from ground while authentic in elevated/3-quarter views!
    add_box(mesh, "PceRoofMechHouse", 1.80, 18.20, -4.40, 2.60, Z_PCE_ROOF + 0.06, 15.65, conc)
    add_box(mesh, "PceRoofMechCap", 1.74, 18.26, -4.46, 2.66, 15.65, 15.76, mech_mat)
    add_louver_grille(mesh, "PceRoofMechLouvN", "+Y", 2.60, 3.20, 16.80, 14.15, 15.35, 8, bronze, mech_mat, depth=0.08)
    add_louver_grille(mesh, "PceRoofMechLouvS", "-Y", -4.40, 3.20, 16.80, 14.15, 15.35, 8, bronze, mech_mat, depth=0.08)
    # 4 Clean cylindrical chemical-lab exhaust stacks on PCE roof (peak Z = 16.45 m, below 16.92 m tower!)
    for sx in (5.20, 8.60, 12.00, 15.40):
        pillar(
            mesh, "PceLabExhaustStacks",
            [(15.76, 0.34), (16.40, 0.32), (16.46, 0.36)],
            slot=mech_mat, cx=sx, cy=-0.90, sides=12,
        )


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_hedco_west_wing(mesh, slots)
    build_seam_and_bridge(mesh, slots)
    build_pce_east_wing(mesh, slots)
