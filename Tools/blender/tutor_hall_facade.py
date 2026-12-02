"""High-precision P1 Midground landmark builder for Ronald Tutor Hall of Engineering (RTH).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_tutor_hall/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid (-115.362, -24.818) grounded at z = 0):
    +X : ESE along Bloom Walk (compass 118.13 deg) -> Stepped Red-Brick East Corner Tower
    -X : WNW (compass 298.13 deg) -> Curved McClintock Ave Facade
    +Y : NNE (compass 28.13 deg) -> North Bloom Walk / Olin Hall / eQuad Hero Facade
    -Y : SSW (compass 208.13 deg) -> South Tutor Hall Cafe Courtyard
    +Z : Up (0.00 m ground -> 28.81 m top of 5 signature white lab exhaust chimneys)

Architectural basis:
    - AC Martin Partners (2005), 5 levels + penthouse mechanical screen + 5 lab exhaust stacks
    - OSM way/406923927@v6 footprint (56.04 m x 39.44 m, 1811.3 m2) + LA County LARIAC6 2020 LiDAR (28.81 m)
    - 10 verified reference photos in E:/USCViterbiData/refs/equad/buildings/tutor_hall/
    - Unified M_Arch_InteriorRoomGrid UVs on TutorWindowGlass & TutorStairGlass: RoomWidth = 5.40 m, RoomHeight = 4.35 m
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from facade_elements import slots_of
from make_street_furniture import box, loft_faces, tube


# ==============================================================================
# Exact Footprint & Vertical Datum Constants (local metres, hdg = 118.13 deg)
# ==============================================================================
# North Cantilevered Sandstone & Glass Bay (v31 -> v00, 3F-5F overhang)
X_NW_WEST = -27.25
X_NW_EAST = 1.91
Y_NW_FRONT = 17.54
Y_NW_BACK = 10.90

# Recessed North Ground Base beneath cantilever (1F-2F, matches rth_10 & rth_16)
X_NW_BASE_W = -24.28
Y_NW_BASE_N = 15.44

# Vertical Glazed Stairwell Slot (step between NW Cantilever & NE Brick Wing, rth_05)
X_STAIR_W = 1.91
X_STAIR_E = 3.75

# North-East Red-Brick 4-Bay Wing (v01 -> v02)
X_NE_EAST = 24.59
Y_NE_FRONT = 15.92

# Stepped Red-Brick East Corner Tower (v02 -> v09, rth_03)
Y_ET_NORTH = 10.98
X_ET_EAST = 28.77
Y_ET_SOUTH = -6.98
X_SET_MID_EAST = 25.95
Y_SET_MID_SOUTH = -10.93
X_SET_EAST = 25.17
X_SET_WEST = 20.20

# South Courtyard Facade (v09 -> v10)
Y_SOUTH = -16.93
X_SOUTH_WEST = -22.84
Y_SOUTH_UPPER = -16.25  # 2F-5F wall stepped cleanly behind 2F terrace rail (rth_03, rth_18)
Y_SOUTH_CAFE = -14.80   # 1F recessed colonnade storefront

# SW 1-Story Cafe Entrance Canopy Porch (v10 -> v19, rth_19)
X_SW_PORCH_W = -25.32
Y_SW_PORCH_S = -20.66
X_SW_RETURN_W = -24.10
Y_SW_RETURN_N = -8.72

# Exact 6 OSM arc vertices along West Curved McClintock Ave Drum (v22 -> v27, inset 9 cm so mullions stay inside OSM!)
WEST_ARC_XY: tuple[tuple[float, float], ...] = (
    (-26.32, -8.72),
    (-26.70, -6.31),
    (-27.00, -3.11),
    (-27.12, 1.16),
    (-26.38, 7.64),
    (-25.92, 9.30),
)
X_WEST_CORE = -22.84

# Unified Vertical Datum (Floors 2-5 exact uniform FLOOR_H = 4.35 m for InteriorRoomGrid!)
Z_GROUND = 0.00
Z_L2 = 4.75             # 1F = 4.75 m
FLOOR_H = 4.35          # 2F, 3F, 4F, 5F = 4.35 m each
Z_L3 = Z_L2 + FLOOR_H             # 9.10 m (exact North cantilever soffit height!)
Z_L4 = Z_L2 + 2 * FLOOR_H         # 13.45 m
Z_L5 = Z_L2 + 3 * FLOOR_H         # 17.80 m
Z_ROOF_LINE = Z_L2 + 4 * FLOOR_H  # 22.15 m
Z_ROOF_DECK = 22.30
Z_PARAPET = 22.90
Z_SE_TOWER = 25.45      # Tier 1 stepped SE red-brick corner tower
Z_PENTHOUSE = 25.85     # Central banded brick+sandstone penthouse screen (gives crisp 2.96 m chimney exposure!)
Z_E_TOWER = 26.65       # Tier 2 stepped East main red-brick tower
Z_CHIMNEY_TOP = 28.81   # Exact LARIAC6 LiDAR peak height (5 white lab exhaust chimneys)

# Unified M_Arch_InteriorRoomGrid cell dimensions
ROOM_W = 5.40
ROOM_H = FLOOR_H        # 4.35 m

FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")


# ==============================================================================
# Low-Level Clean Geometry Primitives (Zero Z-Fighting, Guaranteed Outward Normals)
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


def add_glass_quad(
    mesh,
    group: str,
    face_dir: str,
    coord_const: float,
    span_a: float,
    span_b: float,
    z0: float,
    z1: float,
    u0: float,
    u1: float,
    slot: int,
):
    """Add one outward-facing glass quad with RoomGrid-aligned UV0 (v = z - Z_L2)."""
    v0 = z0 - Z_L2
    v1 = z1 - Z_L2
    uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if face_dir == "+Y":
        # Outward +Y: looking from +Y toward -Y, left is +X (span_b), right is -X (span_a)
        add_quad_uv(
            mesh, group,
            (span_b, coord_const, z0), (span_a, coord_const, z0),
            (span_a, coord_const, z1), (span_b, coord_const, z1),
            uvs, slot,
        )
    elif face_dir == "-Y":
        # Outward -Y: looking from -Y toward +Y, left is -X (span_a), right is +X (span_b)
        add_quad_uv(
            mesh, group,
            (span_a, coord_const, z0), (span_b, coord_const, z0),
            (span_b, coord_const, z1), (span_a, coord_const, z1),
            uvs, slot,
        )
    elif face_dir == "+X":
        # Outward +X: looking from +X toward -X, left is -Y (span_a), right is +Y (span_b)
        add_quad_uv(
            mesh, group,
            (coord_const, span_a, z0), (coord_const, span_b, z0),
            (coord_const, span_b, z1), (coord_const, span_a, z1),
            uvs, slot,
        )
    elif face_dir == "-X":
        # Outward -X: looking from -X toward +X, left is +Y (span_b), right is -Y (span_a)
        add_quad_uv(
            mesh, group,
            (coord_const, span_b, z0), (coord_const, span_a, z0),
            (coord_const, span_a, z1), (coord_const, span_b, z1),
            uvs, slot,
        )
    else:
        raise ValueError(f"Unsupported face_dir: {face_dir}")


def add_striped_sandstone_pier(
    mesh,
    group: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    stone_slot: int,
    brick_slot: int,
    n_stripes: int = 5,
    stripe_h: float = 0.075,
    inset_brick: float = 0.012,
    exposed_faces: str = "+Y",
):
    """Stack strictly disjoint sandstone blocks & thin recessed red-brick inlay courses (ZERO coplanar faces!)."""
    span = z1 - z0
    if span < 0.20 or n_stripes <= 0:
        add_box(mesh, group, x0, x1, y0, y1, z0, z1, stone_slot)
        return
    step = span / (n_stripes + 1)
    cur_z = z0
    for k in range(1, n_stripes + 1):
        zc = z0 + k * step
        zb0 = max(cur_z + 0.02, zc - stripe_h * 0.5)
        zb1 = min(z1 - 0.02, zc + stripe_h * 0.5)
        if zb0 > cur_z + 1e-4:
            add_box(mesh, group, x0, x1, y0, y1, cur_z, zb0, stone_slot)
        # Slightly inset brick stripe along exposed exterior face(s) for crisp mortar shadow line!
        bx0 = x0 + (inset_brick if "-X" in exposed_faces else 0.0)
        bx1 = x1 - (inset_brick if "+X" in exposed_faces else 0.0)
        by0 = y0 + (inset_brick if "-Y" in exposed_faces else 0.0)
        by1 = y1 - (inset_brick if "+Y" in exposed_faces else 0.0)
        add_box(mesh, group + "_BrickInlay", bx0, bx1, by0, by1, zb0, zb1, brick_slot)
        cur_z = zb1
    if z1 > cur_z + 1e-4:
        add_box(mesh, group, x0, x1, y0, y1, cur_z, z1, stone_slot)


def add_pipe_railing(
    mesh,
    group: str,
    p0: Vector,
    p1: Vector,
    slot: int,
    height: float = 1.04,
    bars: tuple[float, ...] = (0.36, 0.70, 1.02),
    radius: float = 0.022,
    post_spacing: float = 1.90,
):
    """Lightweight tubular architectural guardrail between p0 and p1."""
    span_xy = math.hypot(p1.x - p0.x, p1.y - p0.y)
    if span_xy < 0.08:
        return
    for bz in bars:
        off = Vector((0.0, 0.0, bz))
        r = radius * (1.20 if bz == bars[-1] else 0.82)
        tube(mesh, group, [(*(p0 + off), r), (*(p1 + off), r)], slot, sides=6)
    segs = max(1, math.ceil(span_xy / post_spacing))
    for i in range(segs + 1):
        t = i / segs
        base = p0.lerp(p1, t)
        tube(mesh, group, [(*base, radius), (*(base + Vector((0.0, 0.0, height))), radius)], slot, sides=6)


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
    letter_spacing: float = 1.12,
    resolution_u: int = 1,
):
    """Lightweight beveled 3D architectural metal signage baked cleanly into mesh."""
    curve = bpy.data.curves.new(name=f"Txt_{text[:12]}", type="FONT")
    curve.body = text
    curve.size = size
    curve.space_character = letter_spacing
    curve.align_x = align_x
    curve.align_y = "BOTTOM_BASELINE"
    curve.resolution_u = resolution_u
    curve.extrude = extrude * 0.5
    curve.bevel_depth = bevel
    curve.bevel_resolution = 0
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
        if face_dir == "+Y":
            verts.append((ox - fx, oy + fz, oz + fy))
        elif face_dir == "-Y":
            verts.append((ox + fx, oy - fz, oz + fy))
        elif face_dir == "-X":
            verts.append((ox - fz, oy - fx, oz + fy))
        else:
            raise ValueError(f"Unsupported face_dir: {face_dir}")

    faces = [tuple(p.vertices) for p in tmp_mesh.polygons if len(p.vertices) >= 3]
    if verts and faces:
        mesh.add(group, verts, faces, slot, False)

    eval_obj.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)


# ==============================================================================
# Reusable Architectural Window & Curtain-Wall Bay Modules (Strictly Non-Coplanar)
# ==============================================================================
def add_curtain_wall_bay(
    mesh,
    group: str,
    face_dir: str,
    wall_plane: float,
    span_a: float,
    span_b: float,
    z_floor: float,
    z_next: float,
    bay_index: int,
    slots: dict[str, int],
    n_panes: int = 6,
    spandrel_h: float = 0.78,
    slab_h: float = 0.44,
    include_eyebrow: bool = True,
):
    """Build one AC Martin cantilevered sandstone/grey-spandrel/aluminum curtain-wall bay (rth_05, rth_10).

    Depth planes measured inward from `wall_plane` along outward normal (strictly >= 2.5 cm apart!):
      eyebrow sunshade lip : -0.02 -> -0.18
      grey stone spandrel  : -0.20 -> -0.38 (split into clean ashlar stone blocks with 1.5 cm shadow joints)
      heavy center mullion : -0.22 -> -0.34
      slim vertical mullion: -0.25 -> -0.34
      horizontal transom   : -0.27 -> -0.35
      glass plane (single) : -0.38 (exact RoomGrid UV0!)
    """
    grey = slots["TutorGreySpandrel"]
    alum = slots["TutorAluminumFrame"]
    glass = slots["TutorWindowGlass"]
    sign = 1.0 if face_dir in ("+Y", "+X") else -1.0

    z_sp_bot = z_floor + slab_h
    z_sp_top = z_sp_bot + spandrel_h
    z_win_bot = z_sp_top
    z_win_top = z_next
    w = span_b - span_a
    if w < 0.40 or z_win_top - z_win_bot < 0.40:
        return

    def _put_box(lbl: str, s0: float, s1: float, d_near: float, d_far: float, zb: float, zt: float, sl: int):
        c0, c1 = sorted((wall_plane - sign * d_near, wall_plane - sign * d_far))
        if face_dir in ("+Y", "-Y"):
            add_box(mesh, lbl, s0, s1, c0, c1, zb, zt, sl)
        else:
            add_box(mesh, lbl, c0, c1, s0, s1, zb, zt, sl)

    # 1. Light warm-grey precast stone spandrel blocks (4 clean ashlar blocks on full bay, 2 on half-bay)
    n_blocks = 4 if w > 3.6 else 2
    gap = 0.016
    bw = (w - (n_blocks - 1) * gap) / n_blocks
    # Recessed dark shadow backing behind ashlar joints (depth 0.36..0.44 -> zero coplanar overlap!)
    _put_box(group + "_SpandrelBack", span_a, span_b, 0.36, 0.44, z_sp_bot, z_sp_top, slots["TutorDarkFrame"])
    for b_i in range(n_blocks):
        bs0 = span_a + b_i * (bw + gap)
        bs1 = bs0 + bw
        _put_box(group + "_GreySpandrel", bs0, bs1, 0.20, 0.36, z_sp_bot, z_sp_top - 0.04, grey)
    # Crisp silver aluminum sill flashing atop grey spandrel
    _put_box(group + "_AlumSill", span_a, span_b, 0.19, 0.36, z_sp_top - 0.04, z_sp_top + 0.04, alum)

    # 2. Outer perimeter aluminum head & side jambs
    fw = 0.065
    _put_box(group + "_AlumFrame", span_a, span_b, 0.22, 0.35, z_win_top - fw, z_win_top, alum)
    _put_box(group + "_AlumFrame", span_a, span_a + fw, 0.22, 0.35, z_win_bot + 0.04, z_win_top - fw, alum)
    _put_box(group + "_AlumFrame", span_b - fw, span_b, 0.22, 0.35, z_win_bot + 0.04, z_win_top - fw, alum)

    # 3. Architectural dual-blade aluminum solar eyebrow sunshade fins below window head (rth_05, rth_10!)
    if include_eyebrow:
        z_eye = z_win_top - 0.44
        # Outer & inner crisp horizontal brise-soleil blades + end outrigger brackets
        _put_box(group + "_SunshadeFin", span_a + fw, span_b - fw, 0.03, 0.14, z_eye - 0.022, z_eye + 0.022, alum)
        _put_box(group + "_SunshadeFin", span_a + fw, span_b - fw, 0.17, 0.25, z_eye - 0.022, z_eye + 0.022, alum)
        for bx in (span_a + fw + 0.06, (span_a + span_b) * 0.5, span_b - fw - 0.06):
            _put_box(group + "_SunshadeArm", bx - 0.025, bx + 0.025, 0.03, 0.25, z_eye - 0.045, z_eye - 0.022, alum)

    # 4. Vertical mullions: heavy center mullion (for even n_panes >= 4) + slim pane mullions
    inner_w = w - 2 * fw
    for k in range(1, n_panes):
        sm = span_a + fw + inner_w * (k / n_panes)
        is_center = (n_panes >= 4 and k == n_panes // 2)
        hw = 0.048 if is_center else 0.022
        d_f = 0.21 if is_center else 0.25
        _put_box(group + "_AlumMullion", sm - hw, sm + hw, d_f, 0.35, z_win_bot + 0.04, z_win_top - fw, alum)

    # 5. Upper clerestory horizontal aluminum transom bar (strictly non-coplanar on front AND back vs mullions!)
    z_tr = z_win_bot + (z_win_top - z_win_bot) * 0.78
    _put_box(group + "_AlumTransom", span_a + fw, span_b - fw, 0.27, 0.33, z_tr - 0.028, z_tr + 0.028, alum)

    # 6. Single outward-facing curtain-wall glass quad with grid-aligned RoomWidth x RoomHeight UVs!
    u_margin = 0.28
    u0 = bay_index * ROOM_W + u_margin
    u1 = (bay_index + 1) * ROOM_W - u_margin
    add_glass_quad(
        mesh, group + "_Glass", face_dir,
        wall_plane - sign * 0.38,
        span_a + 0.02, span_b - 0.02,
        z_win_bot + 0.02, z_win_top - 0.02,
        u0, u1, glass,
    )


def add_punched_window(
    mesh,
    group: str,
    face_dir: str,
    wall_plane: float,
    span_a: float,
    span_b: float,
    z0: float,
    z1: float,
    u0: float,
    u1: float,
    slots: dict[str, int],
    add_stone_sill: bool = True,
):
    """Build one deeply punched brick-wall vertical lab/studio window with dark olive frame & stone sill."""
    dark = slots["TutorDarkFrame"]
    alum = slots["TutorAluminumFrame"]
    stone = slots["TutorSandstone"]
    glass = slots["TutorWindowGlass"]
    sign = 1.0 if face_dir in ("+Y", "+X") else -1.0

    def _put_box(lbl: str, s0: float, s1: float, d_near: float, d_far: float, zb: float, zt: float, sl: int):
        c0, c1 = sorted((wall_plane - sign * d_near, wall_plane - sign * d_far))
        if face_dir in ("+Y", "-Y"):
            add_box(mesh, lbl, s0, s1, c0, c1, zb, zt, sl)
        else:
            add_box(mesh, lbl, c0, c1, s0, s1, zb, zt, sl)

    # Deep brick-opening reveal jambs are formed by adjacent brick piers; frame sits cleanly recessed 0.22..0.32 m!
    # Stone sill sits cleanly ON TOP of z0 (z0 -> z0 + 0.08) so ZERO coplanar overlap with brick wall below z0!
    z_frame_bot = z0
    if add_stone_sill:
        _put_box(group + "_Sill", span_a, span_b, -0.05, 0.31, z0, z0 + 0.08, stone)
        z_frame_bot = z0 + 0.08
    # Recessed dark aluminum perimeter frame (strictly above stone sill!)
    fw = 0.060
    _put_box(group + "_Frame", span_a, span_b, 0.22, 0.31, z_frame_bot, z_frame_bot + fw, dark)
    _put_box(group + "_Frame", span_a, span_b, 0.22, 0.31, z1 - fw, z1, dark)
    _put_box(group + "_Frame", span_a, span_a + fw, 0.22, 0.31, z_frame_bot + fw, z1 - fw, dark)
    _put_box(group + "_Frame", span_b - fw, span_b, 0.22, 0.31, z_frame_bot + fw, z1 - fw, dark)
    # Upper hopper transom bar (offset cleanly from frame depth -> zero coplanar!)
    z_tr = z_frame_bot + (z1 - z_frame_bot) * 0.74
    _put_box(group + "_Transom", span_a + fw, span_b - fw, 0.24, 0.30, z_tr - 0.025, z_tr + 0.025, alum)
    # Single outward glass sheet at 0.34 m inset (3 cm behind frame back -> zero overlap!)
    add_glass_quad(
        mesh, group + "_Glass", face_dir,
        wall_plane - sign * 0.34,
        span_a + 0.02, span_b - 0.02,
        z_frame_bot + 0.02, z1 - 0.02,
        u0, u1, glass,
    )


def add_vertical_glass_slot(
    mesh,
    group: str,
    face_dir: str,
    wall_plane: float,
    span_a: float,
    span_b: float,
    z_bot: float,
    z_top: float,
    bay_index: int,
    slots: dict[str, int],
    n_vert_div: int = 1,
):
    """Build a full-height vertical stairwell/corner glazing slot with aluminum floor transoms (rth_05, rth_03)."""
    alum = slots["TutorAluminumFrame"]
    dark = slots["TutorDarkFrame"]
    glass = slots["TutorStairGlass"]
    sign = 1.0 if face_dir in ("+Y", "+X") else -1.0

    def _put_box(lbl: str, s0: float, s1: float, d_near: float, d_far: float, zb: float, zt: float, sl: int):
        c0, c1 = sorted((wall_plane - sign * d_near, wall_plane - sign * d_far))
        if face_dir in ("+Y", "-Y"):
            add_box(mesh, lbl, s0, s1, c0, c1, zb, zt, sl)
        else:
            add_box(mesh, lbl, c0, c1, s0, s1, zb, zt, sl)

    # Recessed opaque backing behind slot (inset 1 cm inside slot bounds -> ZERO coplanar touch with adjacent walls!)
    _put_box(group + "_Back", span_a + 0.01, span_b - 0.01, 0.42, 0.50, z_bot + 0.01, z_top - 0.01, dark)

    fw = 0.075
    _put_box(group + "_Jamb", span_a + 0.01, span_a + fw, 0.16, 0.29, z_bot + 0.01, z_top - 0.01, alum)
    _put_box(group + "_Jamb", span_b - fw, span_b - 0.01, 0.16, 0.29, z_bot + 0.01, z_top - 0.01, alum)
    _put_box(group + "_Head", span_a + fw, span_b - fw, 0.16, 0.29, z_top - fw, z_top - 0.01, alum)
    _put_box(group + "_Sill", span_a + fw, span_b - fw, 0.16, 0.29, z_bot + 0.01, z_bot + fw, alum)

    # Optional center vertical mullion for wider stairwell slots
    if n_vert_div >= 2:
        for k in range(1, n_vert_div):
            sm = span_a + (span_b - span_a) * (k / n_vert_div)
            _put_box(group + "_Mullion", sm - 0.025, sm + 0.025, 0.20, 0.29, z_bot + fw, z_top - fw, alum)

    # Horizontal floor-slab spandrel transoms & intermediate muntins aligned cleanly with Z_L2..Z_ROOF_LINE
    floor_zs = [Z_L2, Z_L3, Z_L4, Z_L5, Z_ROOF_LINE]
    for zf in floor_zs:
        if z_bot + 0.30 < zf < z_top - 0.30:
            _put_box(group + "_SlabBar", span_a + fw, span_b - fw, 0.15, 0.28, zf - 0.16, zf + 0.16, alum)
        # Subtle mid-floor horizontal glazing bar
        zm = zf - FLOOR_H * 0.5
        if z_bot + 0.30 < zm < z_top - 0.30:
            _put_box(group + "_MidBar", span_a + fw, span_b - fw, 0.22, 0.28, zm - 0.022, zm + 0.022, alum)

    # Split glass per floor band so every story aligns cleanly with RoomGrid V!
    cuts = [z_bot + 0.04] + [zf for zf in floor_zs if z_bot + 0.30 < zf < z_top - 0.30] + [z_top - 0.04]
    u0 = bay_index * ROOM_W + 0.60
    u1 = bay_index * ROOM_W + min(ROOM_W - 0.60, 0.60 + max(1.0, span_b - span_a))
    for za, zb in zip(cuts[:-1], cuts[1:]):
        if zb - za < 0.25:
            continue
        add_glass_quad(
            mesh, group + "_Glass", face_dir,
            wall_plane - sign * 0.34,
            span_a + 0.04, span_b - 0.04,
            za, zb, u0, u1, glass,
        )


# ==============================================================================
# 1. Disjoint Inner Structural Cores & Main Roof Deck
# ==============================================================================
def build_structural_cores(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]
    roof = slots["TutorRoofMembrane"]

    # Strictly disjoint interior core volumes inset >= 0.44 m behind every facade plane AND stopping cleanly
    # at Z_CORE_TOP = Z_ROOF_DECK - 0.12 (22.18 m) so MainRoof_* slabs (22.18 -> 22.30 m) NEVER share a coplanar face!
    z_core_top = Z_ROOF_DECK - 0.12
    # A. Central main block core spanning under NE wing, South wing, and central footprint
    add_box(mesh, "CoreMain_1F", X_SOUTH_WEST + 0.44, X_SET_WEST, Y_SOUTH_CAFE + 0.38, Y_NW_BASE_N - 0.44, Z_GROUND, Z_L2, brick)
    add_box(mesh, "CoreMain_Upper", X_SOUTH_WEST + 0.44, X_SET_WEST, Y_SOUTH_UPPER + 0.44, Y_NW_BASE_N - 0.44, Z_L2, z_core_top, brick)

    # B. North-East inner backing behind NE 4-bay wing (X in [+3.75, +24.15], Y in [+15.00, +15.48])
    add_box(mesh, "CoreNE_Back", X_STAIR_E, X_NE_EAST - 0.44, Y_NW_BASE_N - 0.44, Y_NE_FRONT - 0.44, Z_GROUND, z_core_top, brick)
    # Connector behind NE corner transition (X in [+20.20, +24.15], Y in [+10.98, +15.00])
    add_box(mesh, "CoreNE_Corner", X_SET_WEST, X_NE_EAST - 0.44, Y_ET_NORTH, Y_NW_BASE_N - 0.44, Z_GROUND, z_core_top, brick)

    # C. Upper NW Cantilever interior backing (starts cleanly ABOVE 0.44 m soffit slab & inside EastStep -> ZERO overlap!)
    add_box(mesh, "CoreNWCant_N", X_NW_WEST + 0.44, X_NW_EAST - 0.46, Y_NW_BASE_N - 0.44, Y_NW_FRONT - 0.44, Z_L3 + 0.44, z_core_top, stone)
    # West cantilever overhang interior backing (starts cleanly ABOVE 0.44 m soffit slab!)
    add_box(mesh, "CoreNWCant_W", X_NW_WEST + 0.44, X_SOUTH_WEST + 0.44, Y_NW_BACK + 0.44, Y_NW_BASE_N - 0.44, Z_L3 + 0.44, z_core_top, stone)

    # D. Recessed NW Ground Base west extension (strictly disjoint from NWBase_CornerStone & NWBase_WestStone!)
    add_box(mesh, "CoreNWBase_W", X_NW_BASE_W + 0.44, X_SOUTH_WEST + 0.44, 9.32, Y_NW_BASE_N - 0.44, Z_GROUND, Z_L3, stone)

    # E. Strictly disjoint main recessed flat TPO roof membrane (Z = z_core_top -> Z_ROOF_DECK = 22.18 -> 22.30 m!)
    #    Split into 3 non-overlapping rectangles covering the entire main roof inside perimeter parapets:
    #    1) Central roof: X in [-22.40, +21.40], Y in [-15.81, +15.48]
    #    2) NW cantilever roof: X in [-26.77, +1.43], Y in [+15.48, +17.06] + West wing [-26.77, -22.40], Y in [+10.90, +15.48]
    #    3) NE corner wing roof: X in [+21.40, +24.15], Y in [+10.98, +15.48]
    add_box(mesh, "MainRoof_Center", X_SOUTH_WEST + 0.44, 21.40, Y_SOUTH_UPPER + 0.44, Y_NE_FRONT - 0.44, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "MainRoof_NWFront", X_NW_WEST + 0.48, X_NW_EAST - 0.48, Y_NE_FRONT - 0.44, Y_NW_FRONT - 0.48, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "MainRoof_NWWest", X_NW_WEST + 0.48, X_SOUTH_WEST + 0.44, Y_NW_BACK + 0.44, Y_NE_FRONT - 0.44, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "MainRoof_NECorner", 21.40, X_NE_EAST - 0.44, Y_ET_NORTH, Y_NE_FRONT - 0.44, z_core_top, Z_ROOF_DECK, roof)


# ==============================================================================
# 2. HERO NORTH FACADE: Cantilevered Sandstone & Glass Bay + Double-Height Entry
# ==============================================================================
def build_north_cantilever_hero(mesh, slots: dict[str, int]):
    stone = slots["TutorSandstone"]
    brick = slots["TutorRedBrick"]
    alum = slots["TutorAluminumFrame"]
    dark = slots["TutorDarkFrame"]
    steps_mat = slots["TutorStepsStone"]
    sign_mat = slots["TutorMetalSign"]
    glow = slots["TutorEntryGlow"]
    stair_glass = slots["TutorStairGlass"]

    # ------------------------------------------------------------------
    # A. 3-STORY CANTILEVERED SANDSTONE & GLASS BAY (3F-5F: Z = 9.10 -> 22.90 m)
    #    Exact layout matching rth_05 & rth_10:
    #    5 full bays (5.38 m each, X: -27.25 -> -0.35) + 1 East half-bay (-0.35 -> +1.91)
    # ------------------------------------------------------------------
    slab_h = 0.44
    pier_w = 0.58
    pier_half = pier_w * 0.5
    bay_edges_x = [-27.25, -21.87, -16.49, -11.11, -5.73, -0.35, 1.91]

    # 1. Cantilever Underside Soffit Slab (Z = 9.10 -> 9.54 m) + bold horizontal floor slab eyebrow fins!
    #    Strictly disjoint N & W soffit rectangles (zero corner overlap!)
    add_box(mesh, "NWCant_SoffitN", X_NW_WEST, X_NW_EAST, Y_NW_BASE_N, Y_NW_FRONT, Z_L3, Z_L3 + slab_h, stone)
    add_box(mesh, "NWCant_SoffitW", X_NW_WEST, X_NW_BASE_W, Y_NW_BACK, Y_NW_BASE_N, Z_L3, Z_L3 + slab_h, stone)

    # Recessed warm soffit downlight fixtures along the cantilevered underside (rth_10, rth_20!)
    for lx in (-25.50, -21.00, -16.50, -12.00, -9.20, -5.20, -0.80):
        add_box(mesh, "NWCant_DownlightRim", lx - 0.14, lx + 0.14, Y_NW_FRONT - 1.14, Y_NW_FRONT - 0.86, Z_L3 - 0.03, Z_L3, dark)
        add_box(mesh, "NWCant_DownlightGlow", lx - 0.10, lx + 0.10, Y_NW_FRONT - 1.10, Y_NW_FRONT - 0.90, Z_L3 - 0.045, Z_L3 - 0.03, glow)

    # Projecting horizontal sandstone slab fins at 4F (13.45), 5F (17.80), and Roof Cornice Parapet (22.15 -> 22.76, coping 22.76 -> 22.90)!
    for z_slab, top_h in ((Z_L4, slab_h), (Z_L5, slab_h), (Z_ROOF_LINE, Z_PARAPET - 0.14 - Z_ROOF_LINE)):
        # Front North fin (projects flush to Y_NW_FRONT = +17.54, back at +17.06)
        add_box(mesh, "NWCant_SlabFinN", X_NW_WEST, X_NW_EAST, Y_NW_FRONT - 0.48, Y_NW_FRONT, z_slab, z_slab + top_h, stone)
        # West return fin (wraps around NW corner to Y_NW_BACK = +10.90!)
        add_box(mesh, "NWCant_SlabFinW", X_NW_WEST, X_NW_WEST + 0.48, Y_NW_BACK, Y_NW_FRONT - 0.48, z_slab, z_slab + top_h, stone)
        # East return fin (wraps around NE cantilever step back to Y_NE_FRONT = +15.92!)
        add_box(mesh, "NWCant_SlabFinE", X_NW_EAST - 0.48, X_NW_EAST, Y_NE_FRONT - 0.20, Y_NW_FRONT - 0.48, z_slab, z_slab + top_h, stone)
        # Crisp projecting drip-edge coping cap strictly ON TOP of roof parapet (22.76 -> 22.90, ZERO overlap!)
        if z_slab == Z_ROOF_LINE:
            add_box(mesh, "NWCant_CopingN", X_NW_WEST - 0.05, X_NW_EAST + 0.05, Y_NW_FRONT - 0.52, Y_NW_FRONT + 0.05, Z_PARAPET - 0.14, Z_PARAPET, stone)
            add_box(mesh, "NWCant_CopingW", X_NW_WEST - 0.05, X_NW_WEST + 0.52, Y_NW_BACK - 0.05, Y_NW_FRONT - 0.52, Z_PARAPET - 0.14, Z_PARAPET, stone)
            add_box(mesh, "NWCant_CopingE", X_NW_EAST - 0.52, X_NW_EAST + 0.05, Y_NE_FRONT - 0.20, Y_NW_FRONT - 0.52, Z_PARAPET - 0.14, Z_PARAPET, stone)

    # 2. 3 Stories (3F, 4F, 5F) of Striped Sandstone Piers & 6-Pane Curtain-Wall Bays (rth_05, rth_10)
    for fl_idx, z_fl in enumerate((Z_L3, Z_L4, Z_L5)):
        z_bot = z_fl + slab_h
        z_top = z_fl + FLOOR_H

        # Vertical striped sandstone piers (inset 0.10 m behind slab fin nose -> crisp architectural shadow!)
        y_pier_f = Y_NW_FRONT - 0.10
        y_pier_b = Y_NW_FRONT - 0.46
        for i, xp in enumerate(bay_edges_x):
            if i == 0:
                px0, px1 = xp, xp + 0.72
                exp_f = "+Y-X"
            elif i == len(bay_edges_x) - 1:
                px0, px1 = xp - 0.62, xp
                exp_f = "+Y+X"
            else:
                px0, px1 = xp - pier_half, xp + pier_half
                exp_f = "+Y"
            add_striped_sandstone_pier(
                mesh, "NWCant_Pier", px0, px1, y_pier_b, y_pier_f, z_bot, z_top,
                stone, brick, n_stripes=6, stripe_h=0.065, inset_brick=0.012, exposed_faces=exp_f,
            )

        # Curtain-wall glass bays between piers (5 full 6-pane bays + 1 East 3-pane half-bay!)
        for b_i in range(len(bay_edges_x) - 1):
            bx0 = (bay_edges_x[b_i] + 0.72) if b_i == 0 else (bay_edges_x[b_i] + pier_half)
            bx1 = (bay_edges_x[b_i + 1] - 0.62) if (b_i == len(bay_edges_x) - 2) else (bay_edges_x[b_i + 1] - pier_half)
            n_panes = 3 if b_i == len(bay_edges_x) - 2 else 6
            add_curtain_wall_bay(
                mesh, "NWCant_Bay", "+Y", Y_NW_FRONT, bx0, bx1, z_fl, z_top,
                bay_index=b_i, slots=slots, n_panes=n_panes, spandrel_h=0.78, slab_h=slab_h, include_eyebrow=True,
            )

        # West Return Wall of NW Cantilever (X = X_NW_WEST, Y in [Y_NW_BACK, Y_NW_FRONT - 0.46], 1 crisp glass bay!)
        add_striped_sandstone_pier(
            mesh, "NWCant_WestPierS", X_NW_WEST + 0.10, X_NW_WEST + 0.46, Y_NW_BACK, Y_NW_BACK + 0.80, z_bot, z_top,
            stone, brick, n_stripes=6, stripe_h=0.065, inset_brick=0.012, exposed_faces="-X",
        )
        add_curtain_wall_bay(
            mesh, "NWCant_WestBay", "-X", X_NW_WEST, Y_NW_BACK + 0.80, Y_NW_FRONT - 0.72, z_fl, z_top,
            bay_index=6, slots=slots, n_panes=6, spandrel_h=0.78, slab_h=slab_h, include_eyebrow=True,
        )
        # Clean solid buff-sandstone East return wall at cantilever step (X = X_NW_EAST, Y: 15.92 -> 17.08)
        add_striped_sandstone_pier(
            mesh, "NWCant_EastStep", X_NW_EAST - 0.46, X_NW_EAST - 0.08, Y_NE_FRONT - 0.16, y_pier_b, z_bot, z_top,
            stone, brick, n_stripes=6, stripe_h=0.065, inset_brick=0.012, exposed_faces="+X",
        )

    # ------------------------------------------------------------------
    # B. RECESSED NORTH GROUND BASE (1F + 2F, Z = 0.00 -> 9.10 m, Y = +15.44 m)
    #    Matches rth_10_acmartin_01.jpg, rth_20_viterbi_flickr_bloomwalk_entry.jpg, rth_16!
    # ------------------------------------------------------------------
    z_stone_top = 5.10
    y_f = Y_NW_BASE_N
    y_b = Y_NW_BASE_N - 0.44  # Exact match with CoreMain_1F / CoreNWBase_W back plane (15.00 m -> ZERO overlap!)

    # 1. NW Corner Ground Wall & Vertical Corner Glass Slit (X: -24.28 -> -21.25)
    add_striped_sandstone_pier(
        mesh, "NWBase_CornerStone", X_NW_BASE_W, -22.25, y_b, y_f, Z_GROUND, z_stone_top,
        stone, brick, n_stripes=5, stripe_h=0.070, inset_brick=0.012, exposed_faces="+Y-X",
    )
    add_box(mesh, "NWBase_CornerBrick", X_NW_BASE_W, -22.25, y_b, y_f, z_stone_top, Z_L3, brick)
    # Tall narrow vertical glass slit near NW corner (rth_10 right, rth_16 center!)
    add_vertical_glass_slot(
        mesh, "NWBase_CornerSlit", "+Y", y_f, -22.25, -21.25, Z_GROUND + 0.50, Z_L3, bay_index=7, slots=slots, n_vert_div=1,
    )
    add_box(mesh, "NWBase_CornerSlitPlinth", -22.25, -21.25, y_b, y_f, Z_GROUND, 0.50, stone)

    # 2. Signature `RONALD TUTOR HALL` Sandstone & Red-Brick-Inlay Wall (X: -21.25 -> -14.80)
    #    Lower half (0.00 -> 3.90): sandstone with 5 crisp horizontal red-brick stripes (rth_10, rth_20!)
    #    Sign band (3.90 -> 5.10): smooth honed sandstone concrete panel bearing 3D metal lettering!
    #    Upper half (5.10 -> 9.10): USC warm variegated red brick up to cantilever soffit!
    add_striped_sandstone_pier(
        mesh, "NWBase_SignWallLow", -21.25, -14.80, y_b, y_f, Z_GROUND, 3.85,
        stone, brick, n_stripes=5, stripe_h=0.068, inset_brick=0.012, exposed_faces="+Y",
    )
    add_box(mesh, "NWBase_SignPanel", -21.25, -14.80, y_b, y_f, 3.85, z_stone_top, stone)
    add_box(mesh, "NWBase_SignBrick", -21.25, -14.80, y_b, y_f, z_stone_top, Z_L3, brick)

    # Real 3D Brushed-Metal `RONALD TUTOR HALL` Sign Lettering (crisp & readable from Bloom Walk, rth_10 & rth_20!)
    add_3d_text(
        mesh, "NorthSign_RTH", "RONALD TUTOR HALL", FONT_SANS_BOLD,
        size=0.39, extrude=0.042, bevel=0.003, slot=sign_mat,
        face_dir="+Y", origin_xyz=(-18.02, y_f + 0.014, 4.30),
        align_x="CENTER", letter_spacing=1.08, resolution_u=1,
    )
    # Low sandstone planter retaining bench in front of sign wall (rth_10, rth_20, strictly inside Y <= 17.54!)
    add_box(mesh, "NWBase_PlanterWall", -21.10, -14.60, y_f, y_f + 1.15, Z_GROUND, 0.84, steps_mat)

    # 3. Double-Height North Main Entry Portal (X: -14.80 -> -6.60, rth_10, rth_20!)
    #    Flanked by narrow sidelight glass strips + bold monumental sandstone portal piers!
    z_portal_top = 7.25
    z_land = 0.78
    # West narrow sidelight (-14.80 -> -14.32) & West sandstone portal pier (-14.32 -> -13.10)
    add_vertical_glass_slot(
        mesh, "NorthEntry_SideW", "+Y", y_f, -14.80, -14.32, z_land, z_portal_top, bay_index=8, slots=slots,
    )
    add_box(mesh, "NorthEntry_SideWBase", -14.80, -14.32, y_b, y_f, Z_GROUND, z_land, stone)
    add_box(mesh, "NorthEntry_SideWHead", -14.80, -14.32, y_b, y_f, z_portal_top, Z_L3, brick)
    add_box(mesh, "NorthEntry_PierW", -14.32, -13.10, y_b, y_f + 0.14, Z_GROUND, z_portal_top, stone)
    add_box(mesh, "NorthEntry_PierWHead", -14.32, -13.10, y_b, y_f, z_portal_top, Z_L3, brick)

    # East sandstone portal pier (-8.30 -> -7.08) & East narrow sidelight (-7.08 -> -6.60)
    add_box(mesh, "NorthEntry_PierE", -8.30, -7.08, y_b, y_f + 0.14, Z_GROUND, z_portal_top, stone)
    add_box(mesh, "NorthEntry_PierEHead", -8.30, -7.08, y_b, y_f, z_portal_top, Z_L3, brick)
    add_vertical_glass_slot(
        mesh, "NorthEntry_SideE", "+Y", y_f, -7.08, -6.60, z_land, z_portal_top, bay_index=8, slots=slots,
    )
    add_box(mesh, "NorthEntry_SideEBase", -7.08, -6.60, y_b, y_f, Z_GROUND, z_land, stone)
    add_box(mesh, "NorthEntry_SideEHead", -7.08, -6.60, y_b, y_f, z_portal_top, Z_L3, brick)

    # Brick frieze & recessed entry soffit lintel above main entry (-13.10 -> -8.30)
    add_box(mesh, "NorthEntry_LintelBrick", -13.10, -8.30, y_b, y_f, z_portal_top, Z_L3, brick)
    add_box(mesh, "NorthEntry_Soffit", -13.10, -8.30, y_b, y_f + 0.08, z_portal_top - 0.16, z_portal_top, stone)
    # Warm lobby entrance soffit light strip (M_Arch_FixtureGlow!)
    add_box(mesh, "NorthEntry_SoffitGlow", -12.40, -9.00, y_f - 0.34, y_f - 0.10, z_portal_top - 0.19, z_portal_top - 0.16, glow)

    # Recessed Aluminum Double-Pair Entry Doors + Tall 2x2 Upper Lobby Transom (X: -13.10 -> -8.30, rth_10, rth_20!)
    y_door = y_f - 0.34
    z_door_top = 3.45
    # Heavy aluminum door surround & transom header bar
    add_box(mesh, "NorthEntry_Frame", -13.10, -13.00, y_door - 0.06, y_door + 0.08, z_land, z_portal_top - 0.16, alum)
    add_box(mesh, "NorthEntry_Frame", -8.40, -8.30, y_door - 0.06, y_door + 0.08, z_land, z_portal_top - 0.16, alum)
    add_box(mesh, "NorthEntry_TransomHeader", -13.00, -8.40, y_door - 0.07, y_door + 0.10, z_door_top - 0.12, z_door_top + 0.12, alum)
    # 4 aluminum glazed door leaves (center pair + 2 outer leaves, matching rth_10 & rth_20!)
    for d_i in range(4):
        dx0 = -13.00 + d_i * (4.60 / 4.0)
        dx1 = dx0 + (4.60 / 4.0)
        add_box(mesh, "NorthEntry_DoorStile", dx0, dx0 + 0.09, y_door - 0.04, y_door + 0.06, z_land, z_door_top - 0.12, alum)
        add_box(mesh, "NorthEntry_DoorStile", dx1 - 0.09, dx1, y_door - 0.04, y_door + 0.06, z_land, z_door_top - 0.12, alum)
        add_box(mesh, "NorthEntry_DoorKick", dx0 + 0.09, dx1 - 0.09, y_door - 0.04, y_door + 0.05, z_land, z_land + 0.24, alum)
        add_box(mesh, "NorthEntry_DoorMidBar", dx0 + 0.09, dx1 - 0.09, y_door - 0.04, y_door + 0.06, z_land + 1.02, z_land + 1.12, alum)
    # Upper tall double-height 2x2 aluminum transom grid (rth_10, rth_20)
    add_box(mesh, "NorthEntry_UpperMullV", -10.74, -10.66, y_door - 0.05, y_door + 0.07, z_door_top + 0.12, z_portal_top - 0.16, alum)
    add_box(mesh, "NorthEntry_UpperMullH", -13.00, -8.40, y_door - 0.04, y_door + 0.05, 5.25, 5.33, alum)
    # Opaque RoomGrid warm lobby glass sheet behind aluminum frames (at y_door - 0.08 -> zero overlap!)
    add_glass_quad(
        mesh, "NorthEntry_LobbyGlass", "+Y", y_door - 0.08,
        -13.02, -8.38, z_land + 0.22, z_portal_top - 0.18,
        9 * ROOM_W + 0.30, 10 * ROOM_W - 0.30, stair_glass,
    )

    # 5 Wide Concrete Entry Steps + Landing + Stainless Handrails (Y: +15.44 -> +17.04, strictly disjoint steps!)
    add_box(mesh, "NorthEntry_Landing", -13.10, -8.30, y_door - 0.10, y_f + 0.20, Z_GROUND, z_land, steps_mat)
    n_steps = 5
    step_run = 0.28
    step_rise = z_land / n_steps
    for s in range(n_steps):
        zs = z_land - s * step_rise
        ys0 = y_f + 0.20 + s * step_run
        ys1 = y_f + 0.20 + (s + 1) * step_run
        add_box(mesh, "NorthEntry_Steps", -13.45, -7.95, ys0, ys1, Z_GROUND, zs, steps_mat)
    y_step_edge = y_f + 0.20 + n_steps * step_run  # 17.04 m (50 cm inside OSM overhang!)
    # 4 clean stainless stair handrails matching rth_10 & rth_20
    for rx in (-13.30, -11.55, -9.85, -8.10):
        add_pipe_railing(
            mesh, "NorthEntry_Rails",
            Vector((rx, y_step_edge - 0.05, 0.0)),
            Vector((rx, y_f + 0.16, z_land)),
            alum, height=0.92, bars=(0.90,), radius=0.020, post_spacing=0.90,
        )

    # 4. East Ground Section between Main Entry & Stairwell Slot (X: -6.60 -> +1.91, Z: 0.00 -> 9.10 m)
    add_striped_sandstone_pier(
        mesh, "NWBase_EastLow", -6.60, X_NW_EAST, y_b, y_f, Z_GROUND, z_stone_top,
        stone, brick, n_stripes=5, stripe_h=0.068, inset_brick=0.012, exposed_faces="+Y",
    )
    # Upper 2F red-brick band with 2 punched vertical windows
    add_box(mesh, "NWBase_EastBrickSill", -6.60, X_NW_EAST, y_b, y_f, z_stone_top, 5.75, brick)
    add_box(mesh, "NWBase_EastBrickHead", -6.60, X_NW_EAST, y_b, y_f, 8.20, Z_L3, brick)
    win_spans_e = [(-5.40, -3.50), (-1.90, 0.00)]
    cur_x = -6.60
    for w_i, (wx0, wx1) in enumerate(win_spans_e):
        add_box(mesh, "NWBase_EastBrickPier", cur_x, wx0, y_b, y_f, 5.75, 8.20, brick)
        add_punched_window(
            mesh, "NWBase_EastWin", "+Y", y_f, wx0, wx1, 5.75, 8.20,
            (10 + w_i) * ROOM_W + 1.0, (10 + w_i) * ROOM_W + 3.0, slots,
        )
        cur_x = wx1
    add_box(mesh, "NWBase_EastBrickPier", cur_x, X_NW_EAST, y_b, y_f, 5.75, 8.20, brick)

    # 5. Recessed West Return of NW Ground Base (X = -24.28, Y: 9.32 -> 15.44, rth_16 & rth_04!)
    add_striped_sandstone_pier(
        mesh, "NWBase_WestStone", X_NW_BASE_W, X_NW_BASE_W + 0.44, 10.90, y_b, Z_GROUND, z_stone_top,
        stone, brick, n_stripes=5, stripe_h=0.068, inset_brick=0.012, exposed_faces="-X",
    )
    add_box(mesh, "NWBase_WestBrick", X_NW_BASE_W, X_NW_BASE_W + 0.44, 10.90, y_b, z_stone_top, Z_L3, brick)
    # Recessed West entry porch & signature round sandstone column under NW corner (rth_04, rth_16!)
    add_box(mesh, "NWWestEntry_Wall", X_NW_BASE_W, X_NW_BASE_W + 0.44, 9.32, 10.90, Z_L2, Z_L3, brick)
    add_glass_quad(
        mesh, "NWWestEntry_Glass", "-X", X_NW_BASE_W + 0.36, 9.45, 10.80, Z_GROUND + 0.15, Z_L2 - 0.15,
        12 * ROOM_W + 0.4, 12 * ROOM_W + 2.0, stair_glass,
    )
    # Round sandstone entry column cleanly under North corner of West Curved Drum (-25.45, 8.65, strictly INSIDE OSM v27!)
    tube(mesh, "NWWestEntry_Column", [(-25.45, 8.65, Z_GROUND, 0.38), (-25.45, 8.65, Z_L2 - 0.40, 0.38)], stone, sides=16)


# ==============================================================================
# 3. VERTICAL STAIRWELL SLOT + NORTH-EAST 4-BAY RED-BRICK WING (rth_05)
# ==============================================================================
def build_northeast_brick_wing(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]

    # 1. Signature Full-Height Vertical Glazed Stairwell Slot (X: 1.91 -> 3.75, Y = +15.92, rth_05!)
    add_vertical_glass_slot(
        mesh, "NE_StairwellSlot", "+Y", Y_NE_FRONT, X_STAIR_W, X_STAIR_E,
        Z_GROUND + 0.15, Z_ROOF_LINE, bay_index=13, slots=slots, n_vert_div=2,
    )
    add_box(mesh, "NE_StairwellPlinth", X_STAIR_W, X_STAIR_E, Y_NE_FRONT - 0.44, Y_NE_FRONT, Z_GROUND, 0.15, stone)
    # Parapet coping bridging stairwell slot cleanly at Z_ROOF_LINE -> Z_PARAPET
    add_box(mesh, "NE_StairwellParapet", X_STAIR_W, X_STAIR_E, Y_NE_FRONT - 0.44, Y_NE_FRONT + 0.04, Z_ROOF_LINE, Z_PARAPET, stone)

    # 2. North-East 4-Bay Red-Brick Wing (X: 3.75 -> 24.59, Y = +15.92, length 20.84 m)
    y_f = Y_NE_FRONT
    y_b = Y_NE_FRONT - 0.44
    belt_h = 0.36
    # 4 balanced bays between X=4.45 and X=23.49 (each bay 4.76 m, corner brick pier 1.10 m at NE corner!)
    x_bay_start = 4.45
    bay_span = 4.76
    n_bays = 4

    # Floors 1-4: Red brick + horizontal sandstone belt courses + paired deeply recessed windows!
    floor_bands = [
        (Z_GROUND, Z_L2, 0.90, 3.65, True),
        (Z_L2, Z_L3, 0.85, 3.25, False),
        (Z_L3, Z_L4, 0.85, 3.25, False),
        (Z_L4, Z_L5, 0.85, 3.25, False),
    ]
    for fl_idx, (z0, z1, sill_off, head_off, is_1f) in enumerate(floor_bands):
        z_belt0 = z1 - belt_h
        # Continuous projecting horizontal buff-sandstone belt course (proud +0.06 m -> zero coplanar!)
        add_box(mesh, f"NE_Belt_F{fl_idx+1}", X_STAIR_E, X_NE_EAST + 0.06, y_b, y_f + 0.06, z_belt0, z1, stone)
        z_win0 = z0 + sill_off
        z_win1 = z0 + head_off
        # Lower wall band below window sills (sandstone plinth dado on 1F, warm red brick on 2F-4F!)
        if is_1f:
            add_striped_sandstone_pier(
                mesh, "NE_1F_Dado", X_STAIR_E, X_NE_EAST, y_b, y_f, z0, z_win0,
                stone, brick, n_stripes=2, stripe_h=0.065, inset_brick=0.010, exposed_faces="+Y",
            )
        else:
            add_box(mesh, f"NE_BrickLow_F{fl_idx+1}", X_STAIR_E, X_NE_EAST, y_b, y_f, z0, z_win0, brick)
        # Upper brick lintel header between window tops and sandstone belt course
        add_box(mesh, f"NE_BrickHead_F{fl_idx+1}", X_STAIR_E, X_NE_EAST, y_b, y_f, z_win1, z_belt0, brick)

        # Paired vertical windows across all 4 bays (strictly disjoint brick piers between openings!)
        cur_x = X_STAIR_E
        for b_i in range(n_bays):
            bx = x_bay_start + b_i * bay_span
            # Two crisp vertical windows per bay (1.32 m wide each, separated by 0.64 m brick pier, rth_05!)
            w1a, w1b = bx + 0.44, bx + 1.76
            w2a, w2b = bx + 2.40, bx + 3.72
            add_box(mesh, f"NE_BrickPier_F{fl_idx+1}", cur_x, w1a, y_b, y_f, z_win0, z_win1, brick)
            add_punched_window(
                mesh, "NE_Win", "+Y", y_f, w1a, w1b, z_win0, z_win1,
                (14 + b_i) * ROOM_W + 0.45, (14 + b_i) * ROOM_W + 2.35, slots,
                add_stone_sill=(not is_1f),
            )
            add_box(mesh, f"NE_BrickMidPier_F{fl_idx+1}", w1b, w2a, y_b, y_f, z_win0, z_win1, brick)
            add_punched_window(
                mesh, "NE_Win", "+Y", y_f, w2a, w2b, z_win0, z_win1,
                (14 + b_i) * ROOM_W + 3.05, (14 + b_i) * ROOM_W + 4.95, slots,
                add_stone_sill=(not is_1f),
            )
            cur_x = w2b
        add_box(mesh, f"NE_BrickEndPier_F{fl_idx+1}", cur_x, X_NE_EAST, y_b, y_f, z_win0, z_win1, brick)

    # Floor 5 (Z_L5 -> Z_ROOF_LINE): Continuous Green-Grey Curtain-Wall Ribbon + Grey Spandrel + Sandstone Piers (rth_05!)
    # Top sandstone roof parapet & coping cap (Z_ROOF_LINE -> Z_PARAPET)
    add_box(mesh, "NE_Parapet", X_STAIR_E, X_NE_EAST, y_b, y_f + 0.04, Z_ROOF_LINE, Z_PARAPET - 0.14, stone)
    add_box(mesh, "NE_ParapetCoping", X_STAIR_E, X_NE_EAST + 0.06, y_b - 0.04, y_f + 0.10, Z_PARAPET - 0.14, Z_PARAPET, stone)
    # 5F striped sandstone bay piers & 4 continuous 4-pane ribbon bays
    pier_xs = [X_STAIR_E] + [x_bay_start + k * bay_span for k in range(1, n_bays)] + [X_NE_EAST]
    for i, xp in enumerate(pier_xs):
        if i == 0:
            px0, px1 = xp, xp + 0.68
        elif i == len(pier_xs) - 1:
            px0, px1 = xp - 1.10, xp
        else:
            px0, px1 = xp - 0.28, xp + 0.28
        add_striped_sandstone_pier(
            mesh, "NE_5F_Pier", px0, px1, y_b, y_f, Z_L5, Z_ROOF_LINE,
            stone, brick, n_stripes=5, stripe_h=0.065, inset_brick=0.012, exposed_faces="+Y",
        )
    for b_i in range(n_bays):
        bx0 = (pier_xs[b_i] + 0.68) if b_i == 0 else (pier_xs[b_i] + 0.28)
        bx1 = (pier_xs[b_i + 1] - 1.10) if (b_i == n_bays - 1) else (pier_xs[b_i + 1] - 0.28)
        add_curtain_wall_bay(
            mesh, "NE_5F_Ribbon", "+Y", y_f, bx0, bx1, Z_L5, Z_ROOF_LINE,
            bay_index=14 + b_i, slots=slots, n_panes=4, spandrel_h=0.72, slab_h=0.0, include_eyebrow=False,
        )

    # 3. East Return Wall of NE Wing (X = X_NE_EAST = +24.59, Y: +10.98 -> +15.92, v02 -> v03, faces eQuad!)
    xr_f = X_NE_EAST
    xr_b = X_NE_EAST - 0.44
    # Vertical glass corner slit at Y in [11.16, 12.14] right where East Tower steps out!
    add_vertical_glass_slot(
        mesh, "NE_EastReturnSlit", "+X", xr_f, Y_ET_NORTH + 0.18, Y_ET_NORTH + 1.16,
        Z_GROUND + 0.20, Z_ROOF_LINE, bay_index=18, slots=slots,
    )
    add_box(mesh, "NE_EastReturnSlitBase", xr_b, xr_f, Y_ET_NORTH + 0.18, Y_ET_NORTH + 1.16, Z_GROUND, 0.20, stone)
    # Solid brick + sandstone belt course return from Y = +12.14 -> +15.48 (stops cleanly at y_b of North facade!)
    for fl_idx, (z0, z1) in enumerate(((Z_GROUND, Z_L2), (Z_L2, Z_L3), (Z_L3, Z_L4), (Z_L4, Z_L5))):
        z_belt0 = z1 - belt_h
        add_box(mesh, f"NE_EastRetBrick_F{fl_idx+1}", xr_b, xr_f, Y_ET_NORTH + 1.16, y_b, z0, z_belt0, brick)
        add_box(mesh, f"NE_EastRetBelt_F{fl_idx+1}", xr_b, xr_f + 0.06, Y_ET_NORTH, y_b, z_belt0, z1, stone)
    # 5F return brick pier + glass bay + parapet coping
    add_box(mesh, "NE_EastRet5F_Brick", xr_b, xr_f, Y_ET_NORTH + 1.16, y_b, Z_L5, Z_ROOF_LINE, brick)
    add_box(mesh, "NE_EastRetParapet", xr_b, xr_f + 0.04, Y_ET_NORTH, y_b, Z_ROOF_LINE, Z_PARAPET - 0.14, stone)
    add_box(mesh, "NE_EastRetCoping", xr_b - 0.04, xr_f + 0.10, Y_ET_NORTH, y_b - 0.04, Z_PARAPET - 0.14, Z_PARAPET, stone)


# ==============================================================================
# 4. STEPPED RED-BRICK EAST CORNER TOWER (Tier 2 @ 26.65 m + Tier 1 SE @ 25.45 m, rth_03)
# ==============================================================================
def build_stepped_east_tower(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]
    dark = slots["TutorDarkFrame"]
    roof = slots["TutorRoofMembrane"]

    belt_h = 0.36
    belt_zs = (Z_L2, Z_L3, Z_L4, Z_L5, Z_ROOF_LINE, 24.48)

    # ------------------------------------------------------------------
    # A. TIER 2: EAST PROJECTING MAIN RED-BRICK TOWER (X: 21.40 -> 28.77, Y: -6.98 -> +10.98, Z: 0 -> 26.65 m)
    #    Exact match to v03..v06! Proud 3.75 m above 5F roof cornice!
    # ------------------------------------------------------------------
    tx0, tx1 = 21.40, X_ET_EAST
    ty0, ty1 = Y_ET_SOUTH, Y_ET_NORTH
    z_crown_bot = Z_E_TOWER - 0.62  # 26.03 m

    # Inner tower core (inset 0.30 m on East & North faces so recessed reveals & stair slot stay clean!)
    add_box(mesh, "EastTower_Core", tx0, tx1 - 0.30, ty0 + 0.30, ty1 - 0.30, Z_GROUND, z_crown_bot, brick)
    # South return wall at Y = ty0 (X: X_SET_MID_EAST -> tx1, flush to East face)
    add_box(mesh, "EastTower_SouthCore", tx0, tx1 - 0.30, ty0, ty0 + 0.30, Z_GROUND, z_crown_bot, brick)

    # Stacked horizontal brick courses & projecting buff-sandstone belt courses on East (+X) & North (+Y) & South (-Y)!
    band_cuts = [Z_GROUND] + list(belt_zs) + [z_crown_bot]
    for b_idx, (za, zb) in enumerate(zip(band_cuts[:-1], band_cuts[1:])):
        is_belt_top = (zb in belt_zs)
        z_brick_top = (zb - belt_h) if is_belt_top else zb

        # East face (+X = 28.77): divided into 3 sculpted vertical brick panels by 2 recessed shadow reveals!
        # Reveals at Y in [4.80, 5.45] and Y in [-2.05, -1.40] (inset 0.24 m -> crisp architectural light-and-shadow!)
        east_segs = [(ty0, -2.05), (-1.40, 4.80), (5.45, ty1)]
        for s_a, s_b in east_segs:
            # Ground-floor dark louvered service portal on south-east segment
            if b_idx == 0 and s_a == ty0:
                add_box(mesh, "EastTower_BrickE", tx1 - 0.30, tx1, s_a, -5.60, za, z_brick_top, brick)
                add_box(mesh, "EastTower_BrickE", tx1 - 0.30, tx1, -3.50, s_b, za, z_brick_top, brick)
                add_box(mesh, "EastTower_BrickE", tx1 - 0.30, tx1, -5.60, -3.50, 3.20, z_brick_top, brick)
                add_box(mesh, "EastTower_ServiceDoor", tx1 - 0.26, tx1 - 0.08, -5.60, -3.50, za, 3.20, dark)
            else:
                add_box(mesh, "EastTower_BrickE", tx1 - 0.30, tx1, s_a, s_b, za, z_brick_top, brick)

        # North face (+Y = +10.98, X: 24.59 -> 28.47): Red brick flanking a signature vertical glass slot (X: 25.10 -> 26.05)!
        if za >= Z_L2 - 0.05 and z_brick_top <= 24.15:
            add_box(mesh, "EastTower_BrickN", X_NE_EAST, 25.10, ty1 - 0.30, ty1, za, z_brick_top, brick)
            add_box(mesh, "EastTower_BrickN", 26.05, tx1 - 0.30, ty1 - 0.30, ty1, za, z_brick_top, brick)
        else:
            add_box(mesh, "EastTower_BrickN", X_NE_EAST, tx1 - 0.30, ty1 - 0.30, ty1, za, z_brick_top, brick)

        # Continuous projecting horizontal buff-sandstone belt course wrapping N, E, S (strictly disjoint -> ZERO overlap!)
        if is_belt_top:
            add_box(mesh, "EastTower_BeltE", tx1 - 0.30, tx1 + 0.07, ty0 - 0.07, ty1 + 0.07, zb - belt_h, zb, stone)
            add_box(mesh, "EastTower_BeltN", X_NE_EAST, tx1 - 0.30, ty1 - 0.30, ty1 + 0.07, zb - belt_h, zb, stone)
            add_box(mesh, "EastTower_BeltS", X_SET_MID_EAST + 0.07, tx1 - 0.30, ty0 - 0.07, ty0, zb - belt_h, zb, stone)
            if zb > Z_ROOF_DECK:
                add_box(mesh, "EastTower_BeltW", tx0 - 0.07, tx0, ty0, ty1 + 0.07, zb - belt_h, zb, stone)

    # Signature vertical glass slot on North face of East Tower (facing eQuad / Bloom Walk!)
    add_vertical_glass_slot(
        mesh, "EastTower_NorthGlassSlot", "+Y", ty1, 25.10, 26.05, Z_L2, 24.12, bay_index=19, slots=slots,
    )

    # Hollow 4-Side Buff-Sandstone Crown Parapet & Overhanging Coping (Z = 26.03 -> 26.65 m) + Recessed Roof Deck!
    # Strictly disjoint perimeter walls (pw = 0.42 m) so RoofDeck sits cleanly recessed inside with ZERO coplanar Z-fight!
    pw = 0.42
    z_et_deck = z_crown_bot + 0.14
    add_box(mesh, "EastTower_RoofDeck", tx0 + pw, tx1 - pw, ty0 + pw, ty1 - pw, z_crown_bot, z_et_deck, roof)
    # 4 Disjoint Parapet Walls (z_crown_bot -> Z_E_TOWER - 0.14)
    z_et_cap = Z_E_TOWER - 0.14
    add_box(mesh, "EastTower_ParapetN", tx0, tx1, ty1 - pw, ty1, z_crown_bot, z_et_cap, stone)
    add_box(mesh, "EastTower_ParapetS", tx0, tx1, ty0, ty0 + pw, z_crown_bot, z_et_cap, stone)
    add_box(mesh, "EastTower_ParapetE", tx1 - pw, tx1, ty0 + pw, ty1 - pw, z_crown_bot, z_et_cap, stone)
    add_box(mesh, "EastTower_ParapetW", tx0, tx0 + pw, ty0 + pw, ty1 - pw, z_crown_bot, z_et_cap, stone)
    # 4 Disjoint Overhanging Coping Caps (z_et_cap -> Z_E_TOWER)
    add_box(mesh, "EastTower_CopingN", tx0 - 0.07, tx1 + 0.07, ty1 - pw - 0.04, ty1 + 0.07, z_et_cap, Z_E_TOWER, stone)
    add_box(mesh, "EastTower_CopingS", tx0 - 0.07, tx1 + 0.07, ty0 - 0.07, ty0 + pw + 0.04, z_et_cap, Z_E_TOWER, stone)
    add_box(mesh, "EastTower_CopingE", tx1 - pw - 0.04, tx1 + 0.07, ty0 + pw + 0.04, ty1 - pw - 0.04, z_et_cap, Z_E_TOWER, stone)
    add_box(mesh, "EastTower_CopingW", tx0 - 0.07, tx0 + pw + 0.04, ty0 + pw + 0.04, ty1 - pw - 0.04, z_et_cap, Z_E_TOWER, stone)

    # ------------------------------------------------------------------
    # B. TIER 1: SE STEPPED RED-BRICK CORNER TOWER (Z: 0 -> 25.45 m, rth_03!)
    #    Matches v06..v09:
    #      Mid-step: X in [20.20, 25.95], Y in [-10.93, -6.98]
    #      SE block: X in [20.20, 25.17], Y in [-16.93, -10.93]
    # ------------------------------------------------------------------
    z_se_crown = Z_SE_TOWER - 0.56  # 24.89 m
    se_belt_zs = (Z_L2, Z_L3, Z_L4, Z_L5, Z_ROOF_LINE)
    se_cuts = [Z_GROUND] + list(se_belt_zs) + [z_se_crown]

    for za, zb in zip(se_cuts[:-1], se_cuts[1:]):
        is_belt = (zb in se_belt_zs)
        z_bt = (zb - belt_h) if is_belt else zb
        # Mid-step block (X: 20.20 -> 25.95, Y: -10.93 -> -6.98)
        add_box(mesh, "SETower_MidBrick", X_SET_WEST, X_SET_MID_EAST, Y_SET_MID_SOUTH, Y_ET_SOUTH, za, z_bt, brick)
        # SE corner block (X: 20.20 -> 25.17, Y: -16.93 -> -10.93)
        add_box(mesh, "SETower_CornerBrick", X_SET_WEST, X_SET_EAST, Y_SOUTH, Y_SET_MID_SOUTH, za, z_bt, brick)
        if is_belt:
            add_box(mesh, "SETower_MidBelt", X_SET_WEST, X_SET_MID_EAST + 0.07, Y_SET_MID_SOUTH, Y_ET_SOUTH, zb - belt_h, zb, stone)
            add_box(mesh, "SETower_MidBeltStep", X_SET_EAST + 0.07, X_SET_MID_EAST + 0.07, Y_SET_MID_SOUTH - 0.07, Y_SET_MID_SOUTH, zb - belt_h, zb, stone)
            add_box(mesh, "SETower_CornerBelt", X_SET_WEST - 0.05, X_SET_EAST + 0.07, Y_SOUTH - 0.07, Y_SET_MID_SOUTH, zb - belt_h, zb, stone)

    # Tier 1 Hollow Parapet Crown & Recessed Roof Membrane (ZERO coplanar faces!)
    z_se_cap = Z_SE_TOWER - 0.14
    add_box(mesh, "SETower_MidDeck", X_SET_WEST + pw, X_SET_MID_EAST - pw, Y_SET_MID_SOUTH + pw, Y_ET_SOUTH, z_se_crown, z_se_crown + 0.12, roof)
    add_box(mesh, "SETower_CornerDeck", X_SET_WEST + pw, X_SET_EAST - pw, Y_SOUTH + pw, Y_SET_MID_SOUTH + pw, z_se_crown, z_se_crown + 0.12, roof)
    # Perimeter parapet walls around stepped SE tower top (strictly disjoint!)
    add_box(mesh, "SETower_ParapetS", X_SET_WEST, X_SET_EAST, Y_SOUTH, Y_SOUTH + pw, z_se_crown, z_se_cap, stone)
    add_box(mesh, "SETower_ParapetW", X_SET_WEST, X_SET_WEST + pw, Y_SOUTH + pw, Y_ET_SOUTH, z_se_crown, z_se_cap, stone)
    add_box(mesh, "SETower_ParapetE1", X_SET_EAST - pw, X_SET_EAST, Y_SOUTH + pw, Y_SET_MID_SOUTH + pw, z_se_crown, z_se_cap, stone)
    add_box(mesh, "SETower_ParapetE2", X_SET_MID_EAST - pw, X_SET_MID_EAST, Y_SET_MID_SOUTH, Y_ET_SOUTH, z_se_crown, z_se_cap, stone)
    add_box(mesh, "SETower_ParapetStep", X_SET_EAST, X_SET_MID_EAST - pw, Y_SET_MID_SOUTH, Y_SET_MID_SOUTH + pw, z_se_crown, z_se_cap, stone)
    # Overhanging coping cap (z_se_cap -> Z_SE_TOWER, strictly disjoint!)
    add_box(mesh, "SETower_CopingS", X_SET_WEST - 0.06, X_SET_EAST + 0.07, Y_SOUTH - 0.07, Y_SOUTH + pw + 0.04, z_se_cap, Z_SE_TOWER, stone)
    add_box(mesh, "SETower_CopingW", X_SET_WEST - 0.06, X_SET_WEST + pw + 0.04, Y_SOUTH + pw + 0.04, Y_ET_SOUTH, z_se_cap, Z_SE_TOWER, stone)
    add_box(mesh, "SETower_CopingE1", X_SET_EAST - pw - 0.04, X_SET_EAST + 0.07, Y_SOUTH + pw + 0.04, Y_SET_MID_SOUTH - 0.06, z_se_cap, Z_SE_TOWER, stone)
    add_box(mesh, "SETower_CopingE2", X_SET_MID_EAST - pw - 0.04, X_SET_MID_EAST + 0.07, Y_SET_MID_SOUTH - 0.06, Y_ET_SOUTH, z_se_cap, Z_SE_TOWER, stone)
    add_box(mesh, "SETower_CopingStep", X_SET_EAST - pw - 0.04, X_SET_MID_EAST - pw - 0.04, Y_SET_MID_SOUTH - 0.06, Y_SET_MID_SOUTH + pw + 0.04, z_se_cap, Z_SE_TOWER, stone)


# ==============================================================================
# 5. SOUTH COURTYARD FACADE + 2F TERRACE + SW GLASS WING & CAFE PORCH (rth_03, rth_18, rth_19)
# ==============================================================================
def build_south_courtyard_facade(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]
    alum = slots["TutorAluminumFrame"]
    dark = slots["TutorDarkFrame"]
    glass = slots["TutorWindowGlass"]

    belt_h = 0.36
    x_slot_w = 19.00
    x_5bay_w = -9.60
    n_bays = 5
    bay_w = (x_slot_w - x_5bay_w) / n_bays  # 5.72 m each

    # 1. SE Vertical Corner Glazing Slot (X: 19.00 -> 20.20, Y = Y_SOUTH_UPPER, rth_03!)
    add_vertical_glass_slot(
        mesh, "South_SEGlassSlot", "-Y", Y_SOUTH_UPPER, x_slot_w, X_SET_WEST,
        Z_L2 + 0.25, Z_ROOF_LINE, bay_index=20, slots=slots,
    )
    add_box(mesh, "South_SEGlassParapet", x_slot_w, X_SET_WEST, Y_SOUTH_UPPER, Y_SOUTH_UPPER + 0.44, Z_ROOF_LINE, Z_PARAPET, stone)

    # 2. 1F Recessed Tutor Hall Cafe Colonnade & Projecting 2F Buff-Sandstone Terrace Fascia (X: -22.84 -> +20.20, rth_03, rth_18)
    #    Continuous 2F terrace deck (3.72 -> 4.75) + raised outer parapet curb (4.75 -> 4.95 strictly south of Y_SOUTH_UPPER -> ZERO overlap!)
    add_box(mesh, "South_2FTerraceSlab", X_SOUTH_WEST, X_SET_WEST, Y_SOUTH, Y_SOUTH_CAFE + 0.38, 3.72, Z_L2, stone)
    add_box(mesh, "South_2FTerraceCurb", X_SOUTH_WEST, X_SET_WEST, Y_SOUTH, Y_SOUTH_UPPER, Z_L2, 4.95, stone)
    #    Colonnade striped sandstone piers along Y = -16.93 (Z: 0 -> 3.72 m)
    col_xs = [-22.35, -16.20, -9.60, -3.88, 1.84, 7.56, 13.28, 19.65]
    for cx in col_xs:
        add_striped_sandstone_pier(
            mesh, "South_ColonnadePier", cx - 0.42, cx + 0.42, Y_SOUTH, Y_SOUTH + 0.84, Z_GROUND, 3.72,
            stone, brick, n_stripes=4, stripe_h=0.068, inset_brick=0.012, exposed_faces="-Y+X-X",
        )
    #    1F recessed brick & cafe window wall along Y = Y_SOUTH_CAFE (-14.80)
    add_box(mesh, "South_CafePlinth", X_SOUTH_WEST + 0.44, X_SET_WEST, Y_SOUTH_CAFE, Y_SOUTH_CAFE + 0.38, Z_GROUND, 0.55, brick)
    add_box(mesh, "South_CafeLintel", X_SOUTH_WEST + 0.44, X_SET_WEST, Y_SOUTH_CAFE, Y_SOUTH_CAFE + 0.38, 3.35, 3.72, brick)
    for b_i in range(7):
        wx0 = -21.50 + b_i * 5.80
        wx1 = wx0 + 4.40
        add_box(mesh, "South_CafePier", wx0 - 1.40 if b_i > 0 else X_SOUTH_WEST + 0.44, wx0, Y_SOUTH_CAFE, Y_SOUTH_CAFE + 0.38, 0.55, 3.35, brick)
        add_glass_quad(
            mesh, "South_CafeGlass", "-Y", Y_SOUTH_CAFE + 0.14, wx0, wx1, 0.55, 3.35,
            (21 + b_i) * ROOM_W + 0.35, (22 + b_i) * ROOM_W - 0.35, glass,
        )
        add_box(mesh, "South_CafeFrame", wx0, wx1, Y_SOUTH_CAFE + 0.04, Y_SOUTH_CAFE + 0.12, 0.55, 0.62, dark)
        add_box(mesh, "South_CafeFrame", wx0, wx1, Y_SOUTH_CAFE + 0.04, Y_SOUTH_CAFE + 0.12, 3.28, 3.35, dark)
        add_box(mesh, "South_CafeMull", (wx0 + wx1) * 0.5 - 0.035, (wx0 + wx1) * 0.5 + 0.035, Y_SOUTH_CAFE + 0.04, Y_SOUTH_CAFE + 0.12, 0.62, 3.28, dark)
    add_box(mesh, "South_CafeEndPier", -21.50 + 6 * 5.80 + 4.40, X_SET_WEST, Y_SOUTH_CAFE, Y_SOUTH_CAFE + 0.38, 0.55, 3.35, brick)

    #    Lightweight 2F terrace metallic guardrail along Y = -16.82 (Z: 4.95 -> 5.95 m, rth_03, rth_18)
    add_pipe_railing(
        mesh, "South_TerraceRail",
        Vector((X_SOUTH_WEST + 0.15, Y_SOUTH + 0.12, 4.95)),
        Vector((X_SET_WEST - 0.15, Y_SOUTH + 0.12, 4.95)),
        alum, height=1.00, bars=(0.35, 0.68, 0.98), radius=0.020, post_spacing=2.40,
    )

    # 3. 2F-4F South 5-Bay Red-Brick Paired-Window Facade (X: -9.60 -> +19.00, Y = Y_SOUTH_UPPER = -16.25, rth_03!)
    y_f = Y_SOUTH_UPPER
    y_b = Y_SOUTH_UPPER + 0.44
    for fl_idx, z0 in enumerate((Z_L2, Z_L3, Z_L4)):
        z1 = z0 + FLOOR_H
        z_belt0 = z1 - belt_h
        z_win0 = z0 + 0.85
        z_win1 = z0 + 3.25
        # Continuous horizontal buff-sandstone belt course
        add_box(mesh, f"South_Belt_F{fl_idx+2}", x_5bay_w, x_slot_w, y_f - 0.06, y_b, z_belt0, z1, stone)
        # Lower brick wall band & upper brick lintel
        add_box(mesh, f"South_BrickLow_F{fl_idx+2}", x_5bay_w, x_slot_w, y_f, y_b, z0 + (0.20 if fl_idx == 0 else 0.0), z_win0, brick)
        add_box(mesh, f"South_BrickHead_F{fl_idx+2}", x_5bay_w, x_slot_w, y_f, y_b, z_win1, z_belt0, brick)

        cur_x = x_5bay_w
        for b_i in range(n_bays):
            bx = x_5bay_w + b_i * bay_w
            w1a, w1b = bx + 0.85, bx + 2.25
            w2a, w2b = bx + 3.15, bx + 4.55
            add_box(mesh, f"South_BrickPier_F{fl_idx+2}", cur_x, w1a, y_f, y_b, z_win0, z_win1, brick)
            add_punched_window(
                mesh, "South_Win", "-Y", y_f, w1a, w1b, z_win0, z_win1,
                (28 + b_i) * ROOM_W + 0.45, (28 + b_i) * ROOM_W + 2.35, slots,
            )
            add_box(mesh, f"South_BrickMid_F{fl_idx+2}", w1b, w2a, y_f, y_b, z_win0, z_win1, brick)
            add_punched_window(
                mesh, "South_Win", "-Y", y_f, w2a, w2b, z_win0, z_win1,
                (28 + b_i) * ROOM_W + 3.05, (28 + b_i) * ROOM_W + 4.95, slots,
            )
            cur_x = w2b
        add_box(mesh, f"South_BrickEnd_F{fl_idx+2}", cur_x, x_slot_w, y_f, y_b, z_win0, z_win1, brick)

    # 4. 5F Continuous Ribbon Glazing & Sandstone Roof Parapet across full South Facade (X: -22.84 -> +19.00)
    add_box(mesh, "South_Parapet", X_SOUTH_WEST, x_slot_w, y_f - 0.04, y_b, Z_ROOF_LINE, Z_PARAPET - 0.14, stone)
    add_box(mesh, "South_Coping", X_SOUTH_WEST, x_slot_w + 0.04, y_f - 0.10, y_b + 0.04, Z_PARAPET - 0.14, Z_PARAPET, stone)
    for b_i in range(n_bays):
        bx0 = x_5bay_w + b_i * bay_w
        bx1 = bx0 + bay_w
        add_box(mesh, "South_5F_Pier", bx0, bx0 + 0.56, y_f, y_b, Z_L5, Z_ROOF_LINE, stone)
        add_curtain_wall_bay(
            mesh, "South_5F_Ribbon", "-Y", y_f, bx0 + 0.56, bx1 - (0.56 if b_i == n_bays - 1 else 0.0),
            Z_L5, Z_ROOF_LINE, bay_index=28 + b_i, slots=slots, n_panes=4, spandrel_h=0.52, slab_h=0.0, include_eyebrow=False,
        )
    add_box(mesh, "South_5F_EndPier", x_slot_w - 0.56, x_slot_w, y_f, y_b, Z_L5, Z_ROOF_LINE, stone)

    # 5. SW Sandstone-and-Glass 2-Bay Wing (X: -22.84 -> -9.60, 2F-5F, rth_03 far left & rth_19)
    sw_bay_w = (x_5bay_w - X_SOUTH_WEST) / 2.0  # 6.62 m each
    for z_fl in (Z_L2, Z_L3, Z_L4, Z_L5):
        z_top = z_fl + FLOOR_H
        add_box(mesh, "SW_SlabBand", X_SOUTH_WEST, x_5bay_w, y_f - 0.08, y_b, z_fl, z_fl + 0.36, stone)
        # Strictly disjoint piers: left (-22.84..-22.12), center (-16.56..-15.88), right (-9.94..-9.60)
        for px0, px1 in ((X_SOUTH_WEST, X_SOUTH_WEST + 0.72), (X_SOUTH_WEST + sw_bay_w - 0.34, X_SOUTH_WEST + sw_bay_w + 0.34), (x_5bay_w - 0.34, x_5bay_w)):
            add_striped_sandstone_pier(
                mesh, "SW_Pier", px0, px1, y_f, y_b, z_fl + 0.36, z_top,
                stone, brick, n_stripes=5, stripe_h=0.068, inset_brick=0.012, exposed_faces="-Y",
            )
        for b_i, (bx0, bx1) in enumerate(((X_SOUTH_WEST + 0.72, X_SOUTH_WEST + sw_bay_w - 0.34), (X_SOUTH_WEST + sw_bay_w + 0.34, x_5bay_w - 0.34))):
            add_curtain_wall_bay(
                mesh, "SW_CurtainBay", "-Y", y_f, bx0, bx1, z_fl, z_top,
                bay_index=33 + b_i, slots=slots, n_panes=4, spandrel_h=0.68, slab_h=0.36, include_eyebrow=False,
            )

    # 6. SW 1-Story Cafe Entrance Canopy Porch (X: -25.32 -> -22.84, Y: -20.66 -> -16.93, Z: 0 -> 4.95 m, rth_19!)
    #    Piers sit cleanly ON TOP of SWPorch_Slab (Z: 0.20 -> 3.72 m -> ZERO coplanar base faces!)
    add_box(mesh, "SWPorch_Slab", X_SW_PORCH_W, X_SOUTH_WEST, Y_SW_PORCH_S, Y_SOUTH, Z_GROUND, 0.20, slots["TutorStepsStone"])
    add_box(mesh, "SWPorch_Roof", X_SW_PORCH_W, X_SOUTH_WEST, Y_SW_PORCH_S, Y_SOUTH, 3.72, 4.95, stone)
    add_striped_sandstone_pier(
        mesh, "SWPorch_PierSW", X_SW_PORCH_W, X_SW_PORCH_W + 0.88, Y_SW_PORCH_S, Y_SW_PORCH_S + 0.88, 0.20, 3.72,
        stone, brick, n_stripes=4, stripe_h=0.068, inset_brick=0.012, exposed_faces="-X-Y+X",
    )
    add_striped_sandstone_pier(
        mesh, "SWPorch_PierNW", X_SW_PORCH_W, X_SW_PORCH_W + 0.88, Y_SOUTH - 0.88, Y_SOUTH, 0.20, 3.72,
        stone, brick, n_stripes=4, stripe_h=0.068, inset_brick=0.012, exposed_faces="-X+Y",
    )
    add_pipe_railing(
        mesh, "SWPorch_RailS",
        Vector((X_SW_PORCH_W + 0.12, Y_SW_PORCH_S + 0.12, 4.95)),
        Vector((X_SOUTH_WEST - 0.12, Y_SW_PORCH_S + 0.12, 4.95)),
        alum, height=1.00, bars=(0.48, 0.98), radius=0.020, post_spacing=1.50,
    )
    add_pipe_railing(
        mesh, "SWPorch_RailW",
        Vector((X_SW_PORCH_W + 0.12, Y_SW_PORCH_S + 0.12, 4.95)),
        Vector((X_SW_PORCH_W + 0.12, Y_SOUTH - 0.12, 4.95)),
        alum, height=1.00, bars=(0.48, 0.98), radius=0.020, post_spacing=1.50,
    )


# ==============================================================================
# 6. WEST CURVED ZEBRA-BANDED MCCLINTOCK AVE WING (rth_04, rth_19, Exact OSM Arc v22..v27)
# ==============================================================================
def _add_extruded_poly_band(mesh, group: str, xy_ccw: list[tuple[float, float]], z0: float, z1: float, wall_slot: int, cap_slot: int):
    """Extrude a clean closed CCW horizontal polygon from z0 to z1 with guaranteed outward normals & metre UVs."""
    n = len(xy_ccw)
    pts = [(x, y, z0) for x, y in xy_ccw] + [(x, y, z1) for x, y in xy_ccw]
    # Side quads + bottom/top polygon caps (fan from centroid for convex-ish shape or direct n-gon)
    faces = []
    mats = []
    if not hasattr(mesh, "uv_faces"):
        mesh.uv_faces = {}
    start_f = len(mesh.faces)
    u = 0.0
    for i in range(n):
        j = (i + 1) % n
        seg_l = math.hypot(xy_ccw[j][0] - xy_ccw[i][0], xy_ccw[j][1] - xy_ccw[i][1])
        f_idx = start_f + len(faces)
        faces.append((i, j, n + j, n + i))
        mats.append(wall_slot)
        mesh.uv_faces[f_idx] = [(u, z0), (u + seg_l, z0), (u + seg_l, z1), (u, z1)]
        u += seg_l
    # Bottom cap (CW when viewed from +Z so normal points -Z) & top cap (CCW so normal points +Z)
    faces.append(tuple(reversed(range(n))))
    mats.append(cap_slot)
    faces.append(tuple(range(n, 2 * n)))
    mats.append(cap_slot)
    mesh.add(group, pts, faces, mats, False)


def build_west_curved_wing(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]
    alum = slots["TutorAluminumFrame"]
    glass = slots["TutorWindowGlass"]
    roof = slots["TutorRoofMembrane"]

    # 1. SW Transition Wall & Vertical Corner Glass Slot (v19..v21, X: -24.10 -> -22.84, strictly disjoint from SW wing!)
    add_box(mesh, "West_SWBrick", X_SW_RETURN_W, X_SOUTH_WEST, Y_SOUTH_UPPER, Y_SW_RETURN_N, Z_GROUND, Z_ROOF_LINE, brick)
    add_box(mesh, "West_SWParapet", X_SW_RETURN_W, X_SOUTH_WEST, Y_SOUTH_UPPER, Y_SW_RETURN_N, Z_ROOF_LINE, Z_PARAPET, stone)
    # Narrow full-height vertical glass seam between SW brick return and curved West drum (rth_19!)
    add_vertical_glass_slot(
        mesh, "West_SWGlassSeam", "-X", X_SW_RETURN_W, Y_SW_RETURN_N - 1.35, Y_SW_RETURN_N - 0.15,
        Z_GROUND + 0.30, Z_ROOF_LINE, bay_index=35, slots=slots,
    )

    # 2. Exact Curved West Drum along OSM arc v22..v27 closed back at X = X_WEST_CORE (-22.84)
    #    Order CCW: v27 -> v26 -> v25 -> v24 -> v23 -> v22 -> (-22.84, -8.72) -> (-22.84, 9.30)
    arc_ccw = list(reversed(WEST_ARC_XY)) + [(X_WEST_CORE + 0.44, -8.72), (X_WEST_CORE + 0.44, 9.30)]

    # Ground Floor 1F (recessed slightly inward by 1.2 m along arc for covered McClintock walkway, rth_04!)
    arc_1f_ccw = [(x + 1.15, y) for x, y in reversed(WEST_ARC_XY)] + [(X_WEST_CORE + 0.44, -8.72), (X_WEST_CORE + 0.44, 9.30)]
    _add_extruded_poly_band(mesh, "WestCurved_1FRecess", arc_1f_ccw, Z_GROUND, Z_L2 - 0.40, stone, stone)

    # Iconic Wide Alternating Horizontal Buff-Sandstone & Red-Brick Zebra Bands (Floors 2-5, rth_04, rth_19!)
    # Each story: wide sandstone band (1.15 m) + red brick band (3.20 m), capped by sandstone parapet (22.15 -> 22.90)
    for fl_idx, z_fl in enumerate((Z_L2, Z_L3, Z_L4, Z_L5)):
        z_stone_bot = z_fl - 0.40
        z_stone_top = z_fl + 0.85
        z_brick_top = z_fl + FLOOR_H - 0.40
        _add_extruded_poly_band(mesh, f"WestCurved_Stone_F{fl_idx+2}", arc_ccw, z_stone_bot, z_stone_top, stone, stone)
        _add_extruded_poly_band(mesh, f"WestCurved_Brick_F{fl_idx+2}", arc_ccw, z_stone_top, z_brick_top, brick, brick)

        # Clean curved multi-pane window ribbons across the 3 central arc chords (v23->v24, v24->v25, v25->v26, rth_04!)
        zw0 = z_stone_top + 0.08
        zw1 = z_brick_top - 0.08
        for seg_i in (1, 2, 3):
            pa = Vector((WEST_ARC_XY[seg_i][0], WEST_ARC_XY[seg_i][1], 0.0))
            pb = Vector((WEST_ARC_XY[seg_i + 1][0], WEST_ARC_XY[seg_i + 1][1], 0.0))
            seg_v = pb - pa
            seg_l = seg_v.length
            u_dir = seg_v / seg_l
            # Outward normal pointing roughly -X (left of v22->v27 which goes +Y)
            out_n = Vector((-u_dir.y, u_dir.x, 0.0))
            # Project glass slightly proud (+0.04 m) inside a clean aluminum surround (+0.09 m) so ZERO coplanar fight with curved brick!
            p_a = pa + u_dir * 0.22 + out_n * 0.04
            p_b = pb - u_dir * 0.22 + out_n * 0.04
            u0 = (36 + seg_i) * ROOM_W + 0.30
            u1 = (37 + seg_i) * ROOM_W - 0.30
            # Outward CCW quad (normal = out_n = (-u_dir.y, u_dir.x, 0)): (p_b, p_a, p_a+z, p_b+z)
            # Check cross: (p_a - p_b) x (0,0,1) = (-u_dir) x Z = (-u_dir.y, u_dir.x, 0) = out_n! Exact!
            add_quad_uv(
                mesh, "WestCurved_Glass",
                (p_b.x, p_b.y, zw0), (p_a.x, p_a.y, zw0),
                (p_a.x, p_a.y, zw1), (p_b.x, p_b.y, zw1),
                [(u0, zw0 - Z_L2), (u1, zw0 - Z_L2), (u1, zw1 - Z_L2), (u0, zw1 - Z_L2)],
                glass,
            )
            # Lightweight aluminum window perimeter & center mullion bars proud of glass (+0.07 m -> 3 cm clear!)
            for frac in (0.0, 0.5, 1.0):
                pm = (pa + u_dir * (0.22 + frac * (seg_l - 0.44))) + out_n * 0.075
                tube(mesh, "WestCurved_Mull", [(pm.x, pm.y, zw0, 0.040), (pm.x, pm.y, zw1, 0.040)], alum, sides=6)
            for zbar in (zw0, zw1):
                qa = pa + u_dir * 0.20 + out_n * 0.085
                qb = pb - u_dir * 0.20 + out_n * 0.085
                tube(mesh, "WestCurved_Bar", [(qa.x, qa.y, zbar, 0.045), (qb.x, qb.y, zbar, 0.045)], alum, sides=6)

    # Top parapet & recessed roof membrane over West curved drum (Z = 21.75 -> 22.90 m)
    _add_extruded_poly_band(mesh, "WestCurved_Parapet", arc_ccw, Z_ROOF_LINE - 0.40, Z_PARAPET, stone, roof)


# ==============================================================================
# 7. SIGNATURE ROOFTOP SILHOUETTE: Banded Penthouse Screen + 5 White Exhaust Chimneys!
# ==============================================================================
def add_lab_exhaust_chimney(mesh, group: str, cx: float, cy: float, slots: dict[str, int], sides: int = 24):
    """Build one iconic smooth white tapered Strobic-Air laboratory exhaust chimney (rth_05, peak = 28.81 m!)."""
    white = slots["TutorChimneyWhite"]
    dark = slots["TutorDarkFrame"]

    # Outer smooth cylindrical fan base -> flange collar -> tapered conical nozzle -> top bevel rim -> inner throat
    # Stations: (z, radius) — continuous single revolution shell, strictly outward-verified normals!
    outer_profile = [
        (24.30, 0.90),  # Seated cleanly inside penthouse roof deck (24.40)
        (25.70, 0.90),  # Cylindrical fan plenum inside mechanical screen
        (25.74, 0.96),  # Flange ring bottom
        (25.88, 0.96),  # Flange ring top
        (25.92, 0.89),  # Base of exposed tapered exhaust stack (just above 25.85 screen coping!)
        (28.60, 0.66),  # Bold tapered cylindrical exhaust stack (matches rth_05!)
        (28.65, 0.71),  # Top nozzle reinforcement collar lip
        (28.79, 0.70),  # Top rim outer chamfer
        (Z_CHIMNEY_TOP, 0.64),  # Exact peak Z = 28.81 m!
        (Z_CHIMNEY_TOP, 0.56),  # Inner nozzle rim edge
    ]
    verts = []
    for z, r in outer_profile:
        for j in range(sides):
            ang = math.tau * j / sides
            verts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z))
    faces = loft_faces(sides, len(outer_profile))
    # loft_faces: faces[0] is bottom cap, faces[-1] is top cap; omit top cap & replace with dark recessed bore!
    outer_faces = faces[:-1]
    smooth_flags = [False] + [True] * (len(outer_faces) - 1)
    mesh.add(group + "_Outer", verts, outer_faces, white, smooth_flags)

    # Dark recessed interior exhaust bore descending inside nozzle (Z: 28.81 -> 27.55 m, visible from high angles!)
    bore_profile = [
        (Z_CHIMNEY_TOP, 0.555),
        (27.55, 0.52),
    ]
    bverts = []
    for z, r in bore_profile:
        for j in range(sides):
            ang = math.tau * j / sides
            bverts.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z))
    # Reverse winding so bore wall normal faces INWARD toward chimney centerline + cap floor facing +Z!
    bfaces = []
    for j in range(sides):
        jn = (j + 1) % sides
        bfaces.append((j, sides + j, sides + jn, jn))
    bfaces.append(tuple(range(sides, 2 * sides)))  # Floor disc facing +Z
    mesh.add(group + "_Bore", bverts, bfaces, dark, [True] * sides + [False])


def build_rooftop_penthouse_and_chimneys(mesh, slots: dict[str, int]):
    brick = slots["TutorRedBrick"]
    stone = slots["TutorSandstone"]
    dark = slots["TutorDarkFrame"]
    roof = slots["TutorRoofMembrane"]
    white = slots["TutorChimneyWhite"]

    # 1. Central Mechanical Penthouse Screen Enclosure (X: -19.50 -> +21.33, Y: -9.80 -> +10.40)
    #    Stops cleanly at X = +21.33 (flush against East Tower belt face at 21.33 -> ZERO coplanar overlap!)
    px0, px1 = -19.50, 21.33
    py0, py1 = -9.80, 10.40
    wall_t = 0.42

    # Recessed dark louvered ventilation base skirt (Z: 22.30 -> 23.12 m, inset 0.14 m -> crisp rth_05 shadow band!)
    add_box(mesh, "Penthouse_LouverBase", px0 + 0.14, px1, py0 + 0.14, py1 - 0.14, Z_ROOF_DECK, 23.12, dark)
    # Crisp horizontal metallic louver ribs along North & West penthouse skirt (visible above 5F cornice in rth_05!)
    for lz in (22.52, 22.74, 22.96):
        add_box(mesh, "Penthouse_LouverBarN", px0 + 0.24, px1 - 0.10, py1 - 0.14, py1 - 0.05, lz - 0.03, lz + 0.03, slots["TutorAluminumFrame"])
        add_box(mesh, "Penthouse_LouverBarW", px0 + 0.05, px0 + 0.14, py0 + 0.24, py1 - 0.24, lz - 0.03, lz + 0.03, slots["TutorAluminumFrame"])

    # 4-Band Horizontal Red-Brick & Buff-Sandstone Penthouse Screen Wall (exact rth_05 silhouette, top = 25.85 m!)
    # Strictly disjoint stacked rings around North, South, West perimeters (East abuts East Tower!)
    screen_bands = [
        (23.12, 24.04, brick, 0.0, "BrickLow"),
        (24.04, 24.78, stone, 0.04, "StoneBand"),
        (24.78, 25.48, brick, 0.0, "BrickHigh"),
        (25.48, Z_PENTHOUSE, stone, 0.07, "StoneCoping"),
    ]
    for z0, z1, sl, out_off, tag in screen_bands:
        # North screen wall (HERO skyline edge seen over Olin Hall from eQuad!)
        add_box(mesh, f"PenthouseN_{tag}", px0 - out_off, px1, py1 - wall_t, py1 + out_off, z0, z1, sl)
        # South screen wall
        add_box(mesh, f"PenthouseS_{tag}", px0 - out_off, px1, py0 - out_off, py0 + wall_t, z0, z1, sl)
        # West screen wall (cleanly between N & S inner faces -> ZERO corner overlap!)
        add_box(mesh, f"PenthouseW_{tag}", px0 - out_off, px0 + wall_t, py0 + wall_t, py1 - wall_t, z0, z1, sl)

    # Recessed mechanical roof deck inside penthouse screen (Z = 24.28 -> 24.40 m)
    add_box(mesh, "Penthouse_RoofDeck", px0 + wall_t, px1, py0 + wall_t, py1 - wall_t, 24.28, 24.40, roof)

    # 2. THE 5 SIGNATURE WHITE CYLINDRICAL LAB EXHAUST CHIMNEYS (rth_05, peak = 28.81 m!)
    #    Evenly spaced row parallel to Bloom Walk / eQuad sightline: X = -8.5, -6.0, -3.5, -1.0, +1.5; Y = +4.20
    #    Positioned at Y = +4.20 so all 5 tall tapered white stacks read boldly from eye-level eQuad plaza views!
    chimney_xs = (-8.50, -6.00, -3.50, -1.00, 1.50)
    chimney_y = 4.20
    # Shared structural rooftop steel plenum curb tying all 5 stacks cleanly onto penthouse deck
    add_box(mesh, "ChimneyPlenumCurb", -9.90, 2.90, chimney_y - 1.25, chimney_y + 1.25, 24.40, 25.05, white)
    for idx, cx in enumerate(chimney_xs):
        add_lab_exhaust_chimney(mesh, f"LabChimney_{idx+1}", cx, chimney_y, slots, sides=24)

    # 3. Clean recessed rooftop mechanical air-handler units tucked inside penthouse (realistic from high/aerial views!)
    add_box(mesh, "Penthouse_AHU1", -17.80, -11.60, -6.80, 4.80, 24.40, 25.55, white)
    add_box(mesh, "Penthouse_AHU2", 5.60, 17.50, -6.20, 4.80, 24.40, 25.48, white)
    add_box(mesh, "Penthouse_AHU1Louv", -17.20, -12.20, 4.78, 4.88, 24.65, 25.32, dark)
    add_box(mesh, "Penthouse_AHU2Louv", 6.40, 16.80, 4.78, 4.88, 24.62, 25.28, dark)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_structural_cores(mesh, slots)
    build_north_cantilever_hero(mesh, slots)
    build_northeast_brick_wing(mesh, slots)
    build_stepped_east_tower(mesh, slots)
    build_south_courtyard_facade(mesh, slots)
    build_west_curved_wing(mesh, slots)
    build_rooftop_penthouse_and_chimneys(mesh, slots)
