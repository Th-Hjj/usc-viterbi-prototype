"""High-precision landmark builder for Philip S. Biegler Hall of Engineering + SW USC-Seal Vent Pylon.

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_biegler_hall/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid grounded at z = 0):
    +X : ESE along the 42.7 m main building bar (compass 116.784 deg) -> East Stair Gallery
    -X : WNW out of the West Vertical Soldier-Brick Hero Wall -> Epstein Family Engineering Plaza
    -Y : SSW out of the South eQuad Facade -> Central Lawn
    +Y : NNE out of the North Downey Way Facade -> Downey Way

Photo & LiDAR basis:
    - LA County LARIAC6 2020: main peak 16.93 m (55.55 ft), parapet 15.40 m, SW pylon 9.00 m
    - OSM way/140790293 footprint + 9 visually verified photos in E:/USCViterbiData/refs/equad/buildings/biegler_hall/
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from facade_elements import slots_of
from make_street_furniture import box, loft_faces, tube


# ==============================================================================
# Dimension Constants (local metres, verified against OSM + LARIAC6 + Photos 01-09)
# ==============================================================================
X_WEST_SOUTH = -21.25
X_WEST_NORTH = -20.85
X_EAST = 21.45
Y_SOUTH = -9.33
Y_NORTH = 8.46

# 9 symmetric bays (4 + 1 + 4) between 1.05 m corner piers
X_BAY_START = -20.20
X_BAY_END = 20.40
NUM_BAYS = 9
BAY_W = (X_BAY_END - X_BAY_START) / NUM_BAYS  # 4.5111 m

# Vertical datum (1 semi-sunken basement + 3 full stories + parapet + penthouse)
Z_BASE_TOP = 2.68          # Top of Streamline Moderne white beltcourse
FLOOR_H = 3.94             # 1F / 2F / 3F story height
Z_FLOOR_1 = Z_BASE_TOP
Z_FLOOR_2 = Z_BASE_TOP + FLOOR_H             # 6.62
Z_FLOOR_3 = Z_BASE_TOP + 2 * FLOOR_H         # 10.56
Z_UPPER_HEAD = Z_BASE_TOP + 3 * FLOOR_H      # 14.50
Z_ROOF_DECK = 14.88
Z_PARAPET = 15.40
Z_PARAPET_CAP = 15.54
Z_PENTHOUSE_TOP = 16.93

# West projecting brick hero wall & open 3-level balcony void
X_BRICK_FRONT = -25.29
X_BRICK_BACK = -24.92
Y_BRICK_S = -2.85
Y_BRICK_N = 4.68

# East projecting open stair gallery
X_EAST_STAIR = 24.38
Y_EAST_STAIR_S = -5.27
Y_EAST_STAIR_N = 4.31

# Freestanding SW Ventilation & USC-Seal Pylon
PYLON_CX = -26.15
PYLON_CY = -5.85
PYLON_W = 3.20
PYLON_H_BRICK = 8.88
PYLON_H_TOP = 9.00

FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\georgiab.ttf")
FONT_SERIF_REG = Path(r"C:\Windows\Fonts\georgia.ttf")
FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")


# ==============================================================================
# Low-Level Clean Geometry Helpers (Guaranteed Outward Normals, Zero Z-Fighting)
# ==============================================================================
def add_box(mesh, group: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, slot: int):
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return
    box(mesh, group, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), (x1 - x0, y1 - y0, z1 - z0), slot)


def add_quad_uv(mesh, group: str, p0, p1, p2, p3, uvs, slot: int, smooth: bool = False):
    """Add one right-handed outward quad with explicit UV0 coordinates."""
    if not hasattr(mesh, "uv_faces"):
        mesh.uv_faces = {}
    face_idx = len(mesh.faces)
    mesh.add(group, [p0, p1, p2, p3], [(0, 1, 2, 3)], slot, smooth)
    mesh.uv_faces[face_idx] = list(uvs)


def add_angled_slat(mesh, group: str, p_a: Vector, p_b: Vector, out: Vector, depth: float, thick: float, tilt_deg: float, slot: int):
    """Add one crisp 3D louver blade angled downward along `out` between p_a and p_b."""
    up = Vector((0.0, 0.0, 1.0))
    rad = math.radians(tilt_deg)
    # Cross-section tilted downward toward the exterior (+out, -up)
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
    # Check handedness: (p_b - p_a) x d_vec should align with +t_vec for CCW loft
    line = p_b - p_a
    if line.cross(d_vec).dot(t_vec) < 0:
        profile = list(reversed(profile))
    pts = [tuple(p_a + off) for off in profile] + [tuple(p_b + off) for off in profile]
    mesh.add(group, pts, loft_faces(4, 2), slot)


def add_pipe_railing(
    mesh,
    group: str,
    p0: Vector,
    p1: Vector,
    slot: int,
    height: float = 1.08,
    bars: tuple[float, ...] = (0.24, 0.50, 0.78, 1.06),
    radius: float = 0.022,
    post_spacing: float = 1.60,
    include_ends: tuple[bool, bool] = (True, True),
):
    """Add a sleek 4-bar horizontal white tubular steel railing between p0 and p1 (supports sloped stairs!)."""
    span_xy = math.hypot(p1.x - p0.x, p1.y - p0.y)
    if span_xy < 0.05:
        return
    for bz in bars:
        off = Vector((0.0, 0.0, bz))
        r = radius * (1.22 if bz == bars[-1] else 0.86)
        tube(mesh, group, [(*(p0 + off), r), (*(p1 + off), r)], slot, sides=8)
    segs = max(1, math.ceil(span_xy / post_spacing))
    for i in range(segs + 1):
        if i == 0 and not include_ends[0]:
            continue
        if i == segs and not include_ends[1]:
            continue
        t = i / segs
        base = p0.lerp(p1, t)
        tube(mesh, group, [(*base, radius * 1.08), (*(base + Vector((0.0, 0.0, height))), radius * 1.08)], slot, sides=8)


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
    align_x: str = "LEFT",
    letter_spacing: float = 1.02,
    resolution_u: int = 3,
):
    """Create real beveled 3D extruded typography using Blender's font curve engine and bake into `mesh`.

    Right-handed local transforms guarantee outward-facing normals and upright left-to-right reading:
        face_dir == "-X" (West hero wall):  (fx, fy, fz) -> (ox - fz, oy - fx, oz + fy)
        face_dir == "-Y" (South portal):    (fx, fy, fz) -> (ox + fx, oy - fz, oz + fy)
        face_dir == "+Y" (North portal):    (fx, fy, fz) -> (ox - fx, oy + fz, oz + fy)
    """
    curve = bpy.data.curves.new(name=f"Txt_{text[:12]}", type="FONT")
    curve.body = text
    curve.size = size
    curve.space_character = letter_spacing
    curve.align_x = align_x
    curve.align_y = "BOTTOM_BASELINE"
    curve.resolution_u = resolution_u
    curve.extrude = extrude * 0.5  # Blender extrude extends symmetrically +/- extrude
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
    shift_z = extrude * 0.5 + bevel  # Push back face cleanly onto the standoff plane (fz >= 0)
    verts = []
    for v in tmp_mesh.vertices:
        fx, fy, fz = v.co.x, v.co.y, v.co.z + shift_z
        if face_dir == "-X":
            verts.append((ox - fz, oy - fx, oz + fy))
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


def add_medallion_disc(mesh, group: str, center: Vector, face_dir: str, radius: float, depth: float, rim_slot: int, face_slot: int, sides: int = 24):
    """Build a sculpted circular bronze bezel ring + explicit 0..1 UV medallion face for the USC Seal."""
    if face_dir == "-X":
        out, right, up = Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))
    elif face_dir == "+X":
        out, right, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    elif face_dir == "-Y":
        out, right, up = Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))
    elif face_dir == "+Y":
        out, right, up = Vector((0, 1, 0)), Vector((-1, 0, 0)), Vector((0, 0, 1))
    else:
        raise ValueError(face_dir)

    # Outer bronze stepped circular bezel cylinder (solid backing behind the seal disc)
    r_outer = radius + 0.048
    r_bevel = radius + 0.015
    rings = [
        (0.0, r_outer),
        (depth * 0.65, r_outer),
        (depth, r_bevel),
        (depth, radius * 0.96),
        (depth * 0.72, radius * 0.96),
    ]
    verts = []
    for d_off, rad in rings:
        for j in range(sides):
            ang = math.tau * j / sides
            p = center + out * d_off + right * (rad * math.cos(ang)) + up * (rad * math.sin(ang))
            verts.append(tuple(p))
    faces = loft_faces(sides, len(rings))
    # Verify outward winding on the cylindrical rim
    mesh.add(group + "_Rim", verts, faces, rim_slot, [False] + [True] * (len(faces) - 2) + [False])

    # Explicit 0..1 UV circular seal face (3 cm proud of wall, cleanly recessed inside bronze bevel rim!)
    if not hasattr(mesh, "uv_faces"):
        mesh.uv_faces = {}
    disc_d = depth * 0.86
    disc_verts = [tuple(center + out * disc_d)]
    disc_uvs = [(0.5, 0.5)]
    for j in range(sides):
        ang = math.tau * j / sides
        ca, sa = math.cos(ang), math.sin(ang)
        p = center + out * disc_d + right * (radius * 0.96 * ca) + up * (radius * 0.96 * sa)
        disc_verts.append(tuple(p))
        # Blender UV: u=0 left -> u=1 right; v=0 bottom -> v=1 top (UE flips V so PNG top stays top!)
        disc_uvs.append((0.5 + 0.48 * ca, 0.5 + 0.48 * sa))

    base_face = len(mesh.faces)
    disc_faces = [(0, 1 + j, 1 + (j + 1) % sides) for j in range(sides)]
    mesh.add(group + "_Face", disc_verts, disc_faces, face_slot, False)
    for j in range(sides):
        j_next = (j + 1) % sides
        mesh.uv_faces[base_face + j] = [disc_uvs[0], disc_uvs[1 + j], disc_uvs[1 + j_next]]


# ==============================================================================
# Window Assembly (3+4+3 x 3 Industrial Steel Mullions + Grid-Aligned Room Glass)
# ==============================================================================
def add_window_bay(
    mesh,
    face_dir: str,
    x0: float,
    x1: float,
    y_outer: float,
    z0: float,
    z1: float,
    bay_index: int,
    slots: dict[str, int],
    rows: int = 3,
    is_basement: bool = False,
):
    """Build one recessed multi-pane Streamline Moderne steel window (3+4+3 horizontal x rows vertical)."""
    sign = -1.0 if face_dir == "-Y" else 1.0
    # Strict non-coplanar depths relative to outer pilaster plane y_outer:
    #   glass front face : 0.25 m inset
    #   mullion depth    : 0.23 m -> 0.17 m inset (2 cm clear of glass, 4 cm proud!)
    y_glass_front = y_outer - sign * 0.25
    y_mull_back = y_outer - sign * 0.23
    y_mull_front = y_outer - sign * 0.165
    y_frame_front = y_outer - sign * 0.155

    # 1. Explicit grid-aligned UV quad for M_Arch_InteriorRoomGrid (1 room = BAY_W x FLOOR_H)
    u_left = bay_index * BAY_W + 0.35
    u_right = (bay_index + 1) * BAY_W - 0.35
    v_bot = z0 - Z_BASE_TOP
    v_top = z1 - Z_BASE_TOP
    if face_dir == "-Y":
        add_quad_uv(
            mesh, "WindowGlass",
            (x0, y_glass_front, z0), (x1, y_glass_front, z0),
            (x1, y_glass_front, z1), (x0, y_glass_front, z1),
            [(u_left, v_bot), (u_right, v_bot), (u_right, v_top), (u_left, v_top)],
            slots["BieglerWindowGlass"],
        )
    else:
        add_quad_uv(
            mesh, "WindowGlass",
            (x1, y_glass_front, z0), (x0, y_glass_front, z0),
            (x0, y_glass_front, z1), (x1, y_glass_front, z1),
            [(u_left, v_bot), (u_right, v_bot), (u_right, v_top), (u_left, v_top)],
            slots["BieglerWindowGlass"],
        )

    # 2. Outer perimeter dark olive-charcoal steel window frame (top, bottom, left, right)
    fm = slots["BieglerWindowFrame"]
    ya, yb = sorted((y_mull_back, y_frame_front))
    mya, myb = sorted((y_mull_back, y_mull_front))
    fw = 0.065
    add_box(mesh, "WindowFrame", x0, x1, ya, yb, z0, z0 + fw, fm)
    add_box(mesh, "WindowFrame", x0, x1, ya, yb, z1 - fw, z1, fm)
    add_box(mesh, "WindowFrame", x0, x0 + fw, ya, yb, z0 + fw, z1 - fw, fm)
    add_box(mesh, "WindowFrame", x1 - fw, x1, ya, yb, z0 + fw, z1 - fw, fm)

    # 3. 3+4+3 rhythm: 2 heavy primary vertical mullions + 3 lighter intermediate muntins
    w = x1 - x0
    major_t = (0.30, 0.70)
    for t in major_t:
        xm = x0 + w * t
        add_box(mesh, "WindowMullion", xm - 0.032, xm + 0.032, ya, yb, z0 + fw, z1 - fw, fm)

    # Secondary slim steel muntins matching Photos 05 & 07
    minor_t = (0.15, 0.50, 0.85) if not is_basement else (0.15, 0.50, 0.85)
    for t in minor_t:
        xm = x0 + w * t
        add_box(mesh, "WindowMuntin", xm - 0.015, xm + 0.015, mya, myb, z0 + fw, z1 - fw, fm)

    # Horizontal transoms (rows = 3 -> 2 horizontal bars; basement rows = 2 -> 1 bar)
    h = z1 - z0
    for r in range(1, rows):
        zm = z0 + h * (r / rows)
        th = 0.022 if (rows == 3 and r == 1) else 0.016
        add_box(mesh, "WindowTransom", x0 + fw, x1 - fw, mya, myb, zm - th, zm + th, fm)


# ==============================================================================
# Main Building Shell + South & North 9-Bay Facades + Portals
# ==============================================================================
def build_main_bar(mesh, slots: dict[str, int]):
    stucco = slots["BieglerWhiteStucco"]
    tan = slots["BieglerTanSpandrel"]
    roman = slots["BieglerRomanBrick"]
    roof_mat = slots["BieglerRoofMembrane"]
    louver_dark = slots["BieglerLouverDark"]
    frame_mat = slots["BieglerWindowFrame"]
    sconce_glow = slots["BieglerSconceGlow"]

    # 1. Solid inner structural core (recessed behind all window glass planes & behind both portal foyers!)
    # Split into West wing core, East wing core, and Center core (behind South/North foyers) so foyers stay hollow!
    add_box(mesh, "MainCoreWest", X_WEST_SOUTH, -2.18, Y_SOUTH + 0.30, Y_NORTH - 0.30, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreEast", 2.38, X_EAST, Y_SOUTH + 0.30, Y_NORTH - 0.30, 0.0, Z_ROOF_DECK, stucco)
    # Center bay solid above 1F foyer (Z >= 4.65) and in the interior spine between South & North foyers (Y in [-5.40, +4.60])
    add_box(mesh, "MainCoreCenterMid", -2.18, 2.38, -5.40, 4.60, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreCenterUpper", -2.18, 2.38, Y_SOUTH + 0.30, Y_NORTH - 0.30, 4.65, Z_ROOF_DECK, stucco)
    # North-West step infill where X_WEST_NORTH (-20.85) is slightly east of X_WEST_SOUTH (-21.25)
    # Keep North wing west face cleanly aligned at X_WEST_SOUTH (-21.25) south of Y_BRICK_N and X_WEST_NORTH north of Y_BRICK_N
    # Re-trim: make core start at X_WEST_NORTH on the north side so no overlap with north wing!
    # Wait: MainCoreWest went to X_WEST_SOUTH (-21.25) across full Y -> let's split cleanly so North wing face is exact!

    # Actually let's replace MainCoreWest above cleanly in code below — see clean split right here!
    return


def _build_main_bar_clean(mesh, slots: dict[str, int]):
    stucco = slots["BieglerWhiteStucco"]
    tan = slots["BieglerTanSpandrel"]
    roman = slots["BieglerRomanBrick"]
    roof_mat = slots["BieglerRoofMembrane"]
    louver_dark = slots["BieglerLouverDark"]
    frame_mat = slots["BieglerWindowFrame"]
    sconce_glow = slots["BieglerSconceGlow"]

    # 1. Clean non-overlapping structural inner cores (strictly inset Y in [Y_SOUTH+0.40, Y_NORTH-0.40] -> ZERO overlap with piers or parapets!)
    add_box(mesh, "MainCoreWS", X_WEST_SOUTH, -2.18, Y_SOUTH + 0.40, Y_BRICK_N, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreWN", X_WEST_NORTH, -2.18, Y_BRICK_N, Y_NORTH - 0.40, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreEast", 2.38, X_EAST, Y_SOUTH + 0.40, Y_NORTH - 0.40, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreCenterMid", -2.18, 2.38, -5.40, 4.65, 0.0, Z_ROOF_DECK, stucco)
    add_box(mesh, "MainCoreCenterUpper", -2.18, 2.38, Y_SOUTH + 0.40, Y_NORTH - 0.40, 4.68, Z_ROOF_DECK, stucco)
    # Recessed spandrel/window dark interior backing wall behind South & North windows (inset Y by 0.28..0.40, strictly between corner piers!)
    add_box(mesh, "WindowBackS_W", X_BAY_START + 0.42, -1.64, Y_SOUTH + 0.28, Y_SOUTH + 0.40, 0.0, Z_UPPER_HEAD - 0.80, stucco)
    add_box(mesh, "WindowBackS_E", 1.84, X_BAY_END - 0.42, Y_SOUTH + 0.28, Y_SOUTH + 0.40, 0.0, Z_UPPER_HEAD - 0.80, stucco)
    add_box(mesh, "WindowBackS_C", -1.64, 1.84, Y_SOUTH + 0.28, Y_SOUTH + 0.40, 5.52, Z_UPPER_HEAD - 0.80, stucco)
    add_box(mesh, "WindowBackN_W", X_BAY_START + 0.42, -1.64, Y_NORTH - 0.40, Y_NORTH - 0.28, 0.0, Z_UPPER_HEAD - 0.80, stucco)
    add_box(mesh, "WindowBackN_E", 1.84, X_BAY_END - 0.42, Y_NORTH - 0.40, Y_NORTH - 0.28, 0.0, Z_UPPER_HEAD - 0.80, stucco)
    add_box(mesh, "WindowBackN_C", -1.64, 1.84, Y_NORTH - 0.40, Y_NORTH - 0.28, 5.52, Z_UPPER_HEAD - 0.80, stucco)

    # 2. Recessed Roof Membrane & Parapet Walls (all 4 perimeter parapets + coping cap)
    add_box(mesh, "RoofMembrane", X_WEST_NORTH + 0.20, X_EAST - 0.20, Y_SOUTH + 0.35, Y_NORTH - 0.35, Z_ROOF_DECK - 0.04, Z_ROOF_DECK + 0.04, roof_mat)
    # Perimeter parapet walls (Z_ROOF_DECK -> Z_PARAPET)
    add_box(mesh, "ParapetS", X_WEST_SOUTH, X_EAST, Y_SOUTH, Y_SOUTH + 0.40, Z_UPPER_HEAD - 0.80, Z_PARAPET, stucco)
    add_box(mesh, "ParapetN", X_WEST_NORTH, X_EAST, Y_NORTH - 0.40, Y_NORTH, Z_UPPER_HEAD - 0.80, Z_PARAPET, stucco)
    add_box(mesh, "ParapetWS", X_WEST_SOUTH, X_WEST_SOUTH + 0.40, Y_SOUTH + 0.40, Y_BRICK_N, Z_ROOF_DECK, Z_PARAPET, stucco)
    add_box(mesh, "ParapetWN", X_WEST_NORTH, X_WEST_NORTH + 0.40, Y_BRICK_N, Y_NORTH - 0.40, Z_ROOF_DECK, Z_PARAPET, stucco)
    add_box(mesh, "ParapetE", X_EAST - 0.40, X_EAST, Y_SOUTH + 0.40, Y_NORTH - 0.40, Z_ROOF_DECK, Z_PARAPET, stucco)
    # Overhanging crisp parapet coping trim (Z_PARAPET -> Z_PARAPET_CAP)
    add_box(mesh, "ParapetCapS", X_WEST_SOUTH - 0.05, X_EAST + 0.05, Y_SOUTH - 0.05, Y_SOUTH + 0.45, Z_PARAPET, Z_PARAPET_CAP, stucco)
    add_box(mesh, "ParapetCapN", X_WEST_NORTH - 0.05, X_EAST + 0.05, Y_NORTH - 0.45, Y_NORTH + 0.05, Z_PARAPET, Z_PARAPET_CAP, stucco)
    add_box(mesh, "ParapetCapWS", X_WEST_SOUTH - 0.05, X_WEST_SOUTH + 0.45, Y_SOUTH + 0.45, Y_BRICK_N, Z_PARAPET, Z_PARAPET_CAP, stucco)
    add_box(mesh, "ParapetCapWN", X_WEST_NORTH - 0.05, X_WEST_NORTH + 0.45, Y_BRICK_N, Y_NORTH - 0.45, Z_PARAPET, Z_PARAPET_CAP, stucco)
    add_box(mesh, "ParapetCapE", X_EAST - 0.45, X_EAST + 0.05, Y_SOUTH + 0.45, Y_NORTH - 0.45, Z_PARAPET, Z_PARAPET_CAP, stucco)

    # 3. Central Recessed Rooftop Mechanical/Stair Penthouse (Photo 03 -> reaches exact LARIAC6 16.93 m!)
    px0, px1, py0, py1 = -7.80, 4.40, -5.80, 2.20
    add_box(mesh, "PenthouseBody", px0, px1, py0, py1, Z_ROOF_DECK, Z_PENTHOUSE_TOP - 0.10, stucco)
    add_box(mesh, "PenthouseCoping", px0 - 0.06, px1 + 0.06, py0 - 0.06, py1 + 0.06, Z_PENTHOUSE_TOP - 0.10, Z_PENTHOUSE_TOP, louver_dark)
    add_box(mesh, "PenthouseRoof", px0 + 0.18, px1 - 0.18, py0 + 0.18, py1 - 0.18, Z_PENTHOUSE_TOP - 0.12, Z_PENTHOUSE_TOP - 0.04, roof_mat)
    # Small penthouse louvered vent grill facing south
    add_box(mesh, "PenthouseVent", -3.20, -0.40, py0 - 0.04, py0 + 0.02, Z_ROOF_DECK + 0.65, Z_PENTHOUSE_TOP - 0.45, louver_dark)

    # 4. SOUTH (eQuad) AND NORTH (Downey Way) 9-BAY FACADES
    pilaster_half = 0.42
    for side in ("south", "north"):
        is_south = (side == "south")
        y_out = Y_SOUTH if is_south else Y_NORTH
        sign = -1.0 if is_south else 1.0
        spandrel_mat = tan if is_south else roman
        face_dir = "-Y" if is_south else "+Y"
        x_west_edge = X_WEST_SOUTH if is_south else X_WEST_NORTH

        # Solid wide corner piers at West and East ends (meet MainCore cleanly at Y +/- 0.40 -> ZERO coplanar seams!)
        ya, yb = sorted((y_out, y_out - sign * 0.40))
        z_pil_top = Z_UPPER_HEAD - 0.80
        add_box(mesh, f"CornerPierW_{side}", x_west_edge, X_BAY_START + pilaster_half, ya, yb, 0.0, z_pil_top, stucco)
        add_box(mesh, f"CornerPierE_{side}", X_BAY_END - pilaster_half, X_EAST, ya, yb, 0.0, z_pil_top, stucco)

        # Interior vertical pilasters (stations 1..8, stop cleanly below Parapet frieze -> ZERO coplanar overlap!)
        pya, pyb = sorted((y_out, y_out - sign * 0.28))
        for i in range(1, NUM_BAYS):
            xc = X_BAY_START + i * BAY_W
            # Slightly wider framing piers flanking center entrance Bay 4 (stations 4 & 5)
            pw = 0.52 if i in (4, 5) else pilaster_half
            add_box(mesh, f"Pilaster_{side}", xc - pw, xc + pw, pya, pyb, 0.0, z_pil_top, stucco)
            # Fluted Art Deco ribs on North (Downey Way) pilasters (Photo 07!)
            if not is_south:
                fy0, fy1 = sorted((y_out, y_out + sign * 0.045))
                for off_x in (-pw * 0.56, 0.0, pw * 0.56):
                    add_box(mesh, "NorthFlutes", xc + off_x - 0.065, xc + off_x + 0.065, fy0, fy1, 0.80, z_pil_top - 0.04, stucco)

        # Continuous Streamline Moderne horizontal white beltcourse proud by +0.025 m on front & +0.02 m past end corners
        by0, by1 = sorted((y_out + sign * 0.025, y_out - sign * 0.14))
        add_box(mesh, f"BeltWest_{side}", x_west_edge - 0.02, X_BAY_START + 4 * BAY_W - 0.52, by0, by1, 2.22, Z_BASE_TOP, stucco)
        add_box(mesh, f"BeltEast_{side}", X_BAY_START + 5 * BAY_W + 0.52, X_EAST + 0.02, by0, by1, 2.22, Z_BASE_TOP, stucco)

        # Fill all 9 bays
        sp_a, sp_b = sorted((y_out - sign * 0.12, y_out - sign * 0.30))
        sill_a, sill_b = sorted((y_out - sign * 0.06, y_out - sign * 0.28))
        for b_idx in range(NUM_BAYS):
            pw_l = 0.52 if b_idx == 4 else pilaster_half
            pw_r = 0.52 if b_idx == 4 else pilaster_half
            if b_idx == 3:
                pw_r = 0.52
            if b_idx == 5:
                pw_l = 0.52
            bx0 = X_BAY_START + b_idx * BAY_W + pw_l
            bx1 = X_BAY_START + (b_idx + 1) * BAY_W - pw_r

            # Semi-sunken basement concrete base plinth + window strictly between pilasters (zero overlap!)
            if b_idx != 4:
                add_box(mesh, f"BasePlinth_{side}", bx0, bx1, sp_a, sp_b, 0.0, 0.30, stucco)
                add_window_bay(mesh, face_dir, bx0, bx1, y_out, 0.30, 2.22, b_idx, slots, rows=2, is_basement=True)
                # Inner spandrel backing behind beltcourse so zero gap between basement head & 1F spandrel
                add_box(mesh, f"BeltBack_{side}", bx0, bx1, sp_a, sp_b, 2.22, Z_BASE_TOP, stucco)

            # 1F, 2F, 3F spandrels, concrete sills, and 3+4+3 x 3 windows
            for fl in range(3):
                if b_idx == 4 and fl == 0:
                    continue  # Center entrance portal built separately with recessed foyer!
                zf = Z_BASE_TOP + fl * FLOOR_H
                sill_z = zf + 1.06
                head_z = zf + 3.12
                # Spandrel below window (tan stucco on South, Roman brick on North!)
                sp_bot = zf if not (b_idx == 4 and fl == 1) else 5.52
                if sill_z - 0.11 > sp_bot + 0.02:
                    add_box(mesh, f"Spandrel_{side}", bx0, bx1, sp_a, sp_b, sp_bot, sill_z - 0.11, spandrel_mat)
                # Crisp white concrete sill band
                add_box(mesh, f"WindowSill_{side}", bx0, bx1, sill_a, sill_b, sill_z - 0.11, sill_z, stucco)
                # Window assembly
                add_window_bay(mesh, face_dir, bx0, bx1, y_out, sill_z, head_z, b_idx, slots, rows=3)
                # Upper spandrel lintel above window (on 3F stop cleanly at z_pil_top = Z_UPPER_HEAD - 0.80!)
                sp_top = min(zf + FLOOR_H, z_pil_top)
                if sp_top > head_z + 0.01:
                    add_box(mesh, f"SpandrelHead_{side}", bx0, bx1, sp_a, sp_b, head_z, sp_top, spandrel_mat)

    # Subtle South-West facade bulkhead sconce (visible in Photo 08 along south walk)
    for sx in (-19.65, -2.55, 2.75):
        add_box(mesh, "SouthSconceHood", sx - 0.14, sx + 0.14, Y_SOUTH - 0.14, Y_SOUTH, 2.72, 3.04, frame_mat)
        add_box(mesh, "SouthSconceGlow", sx - 0.10, sx + 0.10, Y_SOUTH - 0.16, Y_SOUTH - 0.12, 2.76, 3.00, sconce_glow)


def build_south_portal(mesh, slots: dict[str, int]):
    """Build South eQuad Central `BIEGLER HALL` Main Portal (Bay 4, Photo 05) with real recessed lit foyer & single-sheet glass."""
    stucco = slots["BieglerWhiteStucco"]
    frame_mat = slots["BieglerWindowFrame"]
    wood = slots["BieglerWoodDoor"]
    glass = slots["BieglerClearGlass"]
    steps_mat = slots["BieglerStepsConcrete"]
    rail_mat = slots["BieglerRailWhite"]
    foyer_wall = slots["BieglerFoyerWall"]
    ceil_glow = slots["BieglerFoyerCeilingGlow"]
    sconce_glow = slots["BieglerSconceGlow"]

    cx = 0.10  # Center of Bay 4: X in [-2.155, +2.356]
    ox0, ox1 = cx - 1.38, cx + 1.38  # Portal opening 2.76 m wide
    y_face = Y_SOUTH - 0.08          # Proud white portal surround at Y = -9.41
    y_door = Y_SOUTH + 0.90          # Recessed doors at Y = -8.43 (0.98 m deep porch reveal!)
    y_foyer_back = -5.45             # 2.98 m deep visible warm foyer behind glass!
    z_land = 0.80                    # Top of 5 concrete entry steps
    z_door_top = 3.16
    z_open_top = 4.62

    # 1. Proud white surround piers (strictly between Bay 4 pilasters [-1.635, +1.835] and stop at z_open_top -> ZERO overlap!)
    bx_l, bx_r = X_BAY_START + 4 * BAY_W + 0.52, X_BAY_START + 5 * BAY_W - 0.52
    add_box(mesh, "SouthPortalSurround", bx_l, ox0, y_face, y_door + 0.04, 0.0, z_open_top, stucco)
    add_box(mesh, "SouthPortalSurround", ox1, bx_r, y_face, y_door + 0.04, 0.0, z_open_top, stucco)
    add_box(mesh, "SouthPortalLintel", bx_l, bx_r, y_face, y_door + 0.04, z_open_top, 5.52, stucco)
    # Crisp Streamline Moderne eyebrow coping trim above "BIEGLER HALL" (proud on front, zero coplanar face!)
    add_box(mesh, "SouthPortalEyebrow", bx_l - 0.10, bx_r + 0.10, y_face - 0.14, y_face, 5.36, 5.54, stucco)
    # Porch soffit underside
    add_box(mesh, "SouthPortalSoffit", ox0, ox1, y_face, y_door, z_open_top - 0.06, z_open_top, stucco)
    add_box(mesh, "SouthPortalCanopyGlow", cx - 0.45, cx + 0.45, y_face + 0.25, y_door - 0.25, z_open_top - 0.09, z_open_top - 0.06, ceil_glow)

    # 2. Real 3D Dark Metallic "BIEGLER HALL" Lettering centered on lintel (Photo 05)
    add_3d_text(
        mesh, "SouthPortalSign", "BIEGLER HALL", FONT_SANS_BOLD,
        size=0.31, extrude=0.045, bevel=0.005, slot=frame_mat,
        face_dir="-Y", origin_xyz=(cx, y_face - 0.015, 4.86),
        align_x="CENTER", letter_spacing=1.18, resolution_u=2,
    )

    # 3. 5 Concrete Entrance Steps + Landing + Side Cheek Walls + White Tubular Handrails
    step_count = 5
    step_run = 0.30
    step_rise = z_land / step_count
    # Porch top landing slab strictly between surround jambs & recessed behind step 0 -> ZERO Y=y_face or Z=z_land Z-fighting!
    add_box(mesh, "SouthSteps", ox0, ox1, y_face + 0.02, y_door + 0.08, 0.0, z_land, steps_mat)
    for s in range(step_count):
        zs_top = z_land - s * step_rise
        ys_front = y_face - (s + 1) * step_run
        add_box(mesh, "SouthSteps", ox0 - 0.18, ox1 + 0.18, ys_front, y_face - s * step_run + 0.02, 0.0, zs_top, steps_mat)
    # Concrete side cheek curbs flanking steps
    y_step_bot = y_face - step_count * step_run
    for side_s in (-1, 1):
        xc_in = cx + side_s * 1.56
        xc_out = cx + side_s * 1.88
        x0_c, x1_c = sorted((xc_in, xc_out))
        add_box(mesh, "SouthStepCheeks", x0_c, x1_c, y_step_bot, y_face + 0.02, 0.0, 0.96, steps_mat)
        # Tubular white steel handrail sloping along stairs
        rx = cx + side_s * 1.44
        add_pipe_railing(
            mesh, "SouthStepRails",
            Vector((rx, y_step_bot + 0.06, 0.0)),
            Vector((rx, y_face - 0.04, z_land)),
            rail_mat, height=0.92, bars=(0.45, 0.90), radius=0.020, post_spacing=0.95,
        )

    # 4. Recessed Walnut Glazed Double Doors + 3x3 Multi-Pane Transom (strictly disjoint jambs/bars -> ZERO overlap!)
    add_box(mesh, "SouthDoorFrame", ox0, ox0 + 0.10, y_door - 0.08, y_door + 0.05, z_land, z_open_top - 0.06, wood)
    add_box(mesh, "SouthDoorFrame", ox1 - 0.10, ox1, y_door - 0.08, y_door + 0.05, z_land, z_open_top - 0.06, wood)
    add_box(mesh, "SouthDoorFrame", ox0 + 0.10, ox1 - 0.10, y_door - 0.08, y_door + 0.05, z_open_top - 0.14, z_open_top - 0.06, wood)
    add_box(mesh, "SouthDoorTransomBar", ox0 + 0.10, ox1 - 0.10, y_door - 0.09, y_door + 0.05, z_door_top - 0.06, z_door_top + 0.08, wood)
    # Center astragal mullion between double doors (stops cleanly at z_door_top - 0.06!)
    add_box(mesh, "SouthDoorCenter", cx - 0.045, cx + 0.045, y_door - 0.07, y_door + 0.04, z_land, z_door_top - 0.06, wood)

    # Each door leaf: bottom walnut kick panel + stiles + 2x3 muntin grid + bronze pull handle (disjoint rails/stiles!)
    for side_s in (-1, 1):
        lx0 = ox0 + 0.10 if side_s < 0 else cx + 0.045
        lx1 = cx - 0.045 if side_s < 0 else ox1 - 0.10
        lm = (lx0 + lx1) * 0.5
        # Solid bottom kick panel (z_land -> z_land + 0.68)
        add_box(mesh, "SouthDoorKick", lx0, lx1, y_door - 0.05, y_door + 0.04, z_land, z_land + 0.68, wood)
        # Side stiles (z_land + 0.68 -> z_door_top - 0.18) & top rail (z_door_top - 0.18 -> z_door_top - 0.06)
        add_box(mesh, "SouthDoorStiles", lx0, lx0 + 0.11, y_door - 0.05, y_door + 0.04, z_land + 0.68, z_door_top - 0.18, wood)
        add_box(mesh, "SouthDoorStiles", lx1 - 0.11, lx1, y_door - 0.05, y_door + 0.04, z_land + 0.68, z_door_top - 0.18, wood)
        add_box(mesh, "SouthDoorStiles", lx0, lx1, y_door - 0.05, y_door + 0.04, z_door_top - 0.18, z_door_top - 0.06, wood)
        # Interior glass muntins (1 vertical + 2 horizontal per leaf, non-overlapping depth)
        add_box(mesh, "SouthDoorMuntin", lm - 0.018, lm + 0.018, y_door - 0.04, y_door + 0.02, z_land + 0.68, z_door_top - 0.18, wood)
        for hz in (z_land + 1.18, z_land + 1.68):
            add_box(mesh, "SouthDoorMuntin", lx0 + 0.11, lm - 0.018, y_door - 0.04, y_door + 0.02, hz - 0.018, hz + 0.018, wood)
            add_box(mesh, "SouthDoorMuntin", lm + 0.018, lx1 - 0.11, y_door - 0.04, y_door + 0.02, hz - 0.018, hz + 0.018, wood)
        # Metallic vertical pull handle
        hx = cx + side_s * 0.14
        tube(mesh, "SouthDoorHandle", [(hx, y_door - 0.10, z_land + 0.88, 0.014), (hx, y_door - 0.10, z_land + 1.24, 0.014)], slots["BieglerGoldLettering"], sides=8)

    # Multi-pane transom grid (3 cols x 3 rows) above doors (offset 5 mm between vert/horiz -> zero overlap!)
    tw = (ox1 - 0.10) - (ox0 + 0.10)
    for k in (1, 2):
        tx = ox0 + 0.10 + tw * (k / 3.0)
        add_box(mesh, "SouthTransomGrid", tx - 0.022, tx + 0.022, y_door - 0.05, y_door + 0.03, z_door_top + 0.08, z_open_top - 0.14, wood)
    th_span = (z_open_top - 0.14) - (z_door_top + 0.08)
    for k in (1, 2):
        tz = z_door_top + 0.08 + th_span * (k / 3.0)
        add_box(mesh, "SouthTransomGrid", ox0 + 0.10, ox1 - 0.10, y_door - 0.04, y_door + 0.02, tz - 0.020, tz + 0.020, wood)

    # 5. SINGLE-SHEET TRANSLUCENT GLASS (BieglerClearGlass -> split_translucency -> M_Arch_GlassClean!)
    # Strictly ONE outward-facing (-Y) quad behind the door stiles/muntins (at y_door + 0.05 -> zero overlap!)
    yg = y_door + 0.055
    add_quad_uv(
        mesh, "SouthPortalClearGlass",
        (ox0 + 0.10, yg, z_land + 0.68), (ox1 - 0.10, yg, z_land + 0.68),
        (ox1 - 0.10, yg, z_open_top - 0.10), (ox0 + 0.10, yg, z_open_top - 0.10),
        [(0.0, 0.0), (2.56, 0.0), (2.56, 3.04), (0.0, 3.04)],
        glass,
    )

    # 6. REAL 3D VISIBLE INTERIOR FOYER (seen cleanly through BieglerClearGlass, strictly clear of MainCore!)
    fx0, fx1 = cx - 2.05, cx + 2.05
    # Foyer floor, ceiling (6 cm clear below MainCoreCenterUpper at 4.68!), back wall (8 cm clear of MainCoreCenterMid at -5.40!), side walls
    add_box(mesh, "SouthFoyerShell", fx0, fx1, y_door + 0.08, y_foyer_back, z_land - 0.12, z_land, foyer_wall)
    add_box(mesh, "SouthFoyerShell", fx0, fx1, y_door + 0.08, y_foyer_back, z_open_top - 0.06, z_open_top, foyer_wall)
    add_box(mesh, "SouthFoyerShell", fx0, fx1, y_foyer_back - 0.15, y_foyer_back - 0.03, z_land, z_open_top - 0.06, foyer_wall)
    add_box(mesh, "SouthFoyerShell", fx0 - 0.12, fx0, y_door + 0.08, y_foyer_back, z_land, z_open_top - 0.06, foyer_wall)
    add_box(mesh, "SouthFoyerShell", fx1, fx1 + 0.12, y_door + 0.08, y_foyer_back, z_land, z_open_top - 0.06, foyer_wall)
    # Warm wood wainscot & framed Viterbi academic directory board on back foyer wall (visual depth cue!)
    add_box(mesh, "SouthFoyerTrim", fx0 + 0.04, fx1 - 0.04, y_foyer_back - 0.20, y_foyer_back - 0.14, z_land, z_land + 1.05, wood)
    add_box(mesh, "SouthFoyerBoard", cx - 0.95, cx + 0.95, y_foyer_back - 0.22, y_foyer_back - 0.15, z_land + 1.35, z_land + 2.45, frame_mat)
    add_box(mesh, "SouthFoyerBoardGold", cx - 0.85, cx + 0.85, y_foyer_back - 0.24, y_foyer_back - 0.20, z_land + 2.24, z_land + 2.38, slots["BieglerGoldLettering"])
    # Two crisp recessed ceiling light troffers (BieglerFoyerCeilingGlow)
    for ty in (y_door + 0.95, y_door + 2.15):
        add_box(mesh, "SouthFoyerTroffer", cx - 0.85, cx + 0.85, ty - 0.28, ty + 0.28, z_open_top - 0.11, z_open_top - 0.06, ceil_glow)
    # Interior sconce glow strips on side walls of foyer
    for side_s in (-1, 1):
        wx = fx0 + 0.04 if side_s < 0 else fx1 - 0.04
        add_box(mesh, "SouthFoyerSconce", wx - 0.03, wx + 0.03, y_door + 1.40, y_door + 1.65, z_land + 2.05, z_land + 2.35, sconce_glow)


def build_north_portal(mesh, slots: dict[str, int]):
    """Build simplified 1940 `920 Downey Way` North Portal (Bay 4, Photo 07) with chevron transom & clean foyer."""
    stucco = slots["BieglerWhiteStucco"]
    roman = slots["BieglerRomanBrick"]
    frame_mat = slots["BieglerWindowFrame"]
    wood = slots["BieglerWoodDoor"]
    glass = slots["BieglerClearGlass"]
    steps_mat = slots["BieglerStepsConcrete"]
    rail_mat = slots["BieglerRailWhite"]
    foyer_wall = slots["BieglerFoyerWall"]
    ceil_glow = slots["BieglerFoyerCeilingGlow"]

    cx = 0.10
    ox0, ox1 = cx - 1.34, cx + 1.34
    y_face = Y_NORTH + 0.06
    y_door = Y_NORTH - 0.90
    y_foyer_back = 4.70
    z_land = 0.80
    z_door_top = 3.16
    z_open_top = 4.65

    # Portal surround (strictly between Bay 4 pilasters and stops at z_open_top -> ZERO coplanar overlap!)
    bx_l, bx_r = X_BAY_START + 4 * BAY_W + 0.52, X_BAY_START + 5 * BAY_W - 0.52
    add_box(mesh, "NorthPortalSurround", bx_l, ox0, y_door - 0.04, y_face, 0.0, z_open_top, stucco)
    add_box(mesh, "NorthPortalSurround", ox1, bx_r, y_door - 0.04, y_face, 0.0, z_open_top, stucco)
    add_box(mesh, "NorthPortalLintel", bx_l, bx_r, y_door - 0.04, y_face, z_open_top, 5.52, stucco)
    # Carved stone ENGINEERING plaque band above lintel (Photo 07)
    add_box(mesh, "NorthPlaqueBand", cx - 1.65, cx + 1.65, y_face - 0.16, y_face - 0.05, 5.65, 6.28, roman)
    add_box(mesh, "NorthPlaqueStone", cx - 1.48, cx + 1.48, y_face - 0.05, y_face + 0.02, 5.76, 6.18, slots["BieglerTanSpandrel"])
    add_3d_text(
        mesh, "NorthPlaqueText", "ENGINEERING", FONT_SANS_BOLD,
        size=0.25, extrude=0.02, bevel=0.002, slot=steps_mat,
        face_dir="+Y", origin_xyz=(cx, y_face + 0.022, 5.86),
        align_x="CENTER", letter_spacing=1.22, resolution_u=2,
    )

    add_3d_text(
        mesh, "NorthPortalSign", "BIEGLER HALL", FONT_SANS_BOLD,
        size=0.30, extrude=0.04, bevel=0.004, slot=frame_mat,
        face_dir="+Y", origin_xyz=(cx, y_face + 0.015, 4.86),
        align_x="CENTER", letter_spacing=1.18, resolution_u=2,
    )

    # 5 Concrete Steps + Cheek Walls + Handrails
    step_count = 5
    step_run = 0.30
    step_rise = z_land / step_count
    # Porch top landing slab strictly between surround jambs & recessed behind step 0 -> ZERO Y=y_face or Z=z_land Z-fighting!
    add_box(mesh, "NorthSteps", ox0, ox1, y_door - 0.08, y_face - 0.02, 0.0, z_land, steps_mat)
    for s in range(step_count):
        zs_top = z_land - s * step_rise
        ys_front = y_face + (s + 1) * step_run
        add_box(mesh, "NorthSteps", ox0 - 0.18, ox1 + 0.18, y_face + s * step_run - 0.02, ys_front, 0.0, zs_top, steps_mat)
    y_step_bot = y_face + step_count * step_run
    for side_s in (-1, 1):
        x0_c, x1_c = sorted((cx + side_s * 1.54, cx + side_s * 1.88))
        add_box(mesh, "NorthStepCheeks", x0_c, x1_c, y_face - 0.02, y_step_bot, 0.0, 0.96, steps_mat)
        rx = cx + side_s * 1.42
        add_pipe_railing(
            mesh, "NorthStepRails",
            Vector((rx, y_step_bot - 0.06, 0.0)),
            Vector((rx, y_face + 0.04, z_land)),
            rail_mat, height=0.92, bars=(0.45, 0.90), radius=0.020, post_spacing=0.95,
        )

    # Simplified Art Deco 5x5 pierced transom grille above North walnut double doors (strictly disjoint -> ZERO overlap!)
    add_box(mesh, "NorthDoorFrame", ox0, ox0 + 0.10, y_door - 0.05, y_door + 0.08, z_land, z_open_top, wood)
    add_box(mesh, "NorthDoorFrame", ox1 - 0.10, ox1, y_door - 0.05, y_door + 0.08, z_land, z_open_top, wood)
    add_box(mesh, "NorthDoorTransom", ox0 + 0.10, ox1 - 0.10, y_door - 0.05, y_door + 0.08, z_door_top - 0.06, z_door_top + 0.08, wood)
    add_box(mesh, "NorthDoorCenter", cx - 0.045, cx + 0.045, y_door - 0.04, y_door + 0.07, z_land, z_door_top - 0.06, wood)
    for side_s in (-1, 1):
        lx0 = ox0 + 0.10 if side_s < 0 else cx + 0.045
        lx1 = cx - 0.045 if side_s < 0 else ox1 - 0.10
        add_box(mesh, "NorthDoorKick", lx0, lx1, y_door - 0.04, y_door + 0.05, z_land, z_land + 0.72, wood)
        add_box(mesh, "NorthDoorStiles", lx0, lx0 + 0.11, y_door - 0.04, y_door + 0.05, z_land + 0.72, z_door_top - 0.18, wood)
        add_box(mesh, "NorthDoorStiles", lx1 - 0.11, lx1, y_door - 0.04, y_door + 0.05, z_land + 0.72, z_door_top - 0.18, wood)
        add_box(mesh, "NorthDoorStiles", lx0, lx1, y_door - 0.04, y_door + 0.05, z_door_top - 0.18, z_door_top - 0.06, wood)

    # Pierced white Art Deco chevron transom screen (non-overlapping depth between vert & horiz fins)
    tw = (ox1 - 0.10) - (ox0 + 0.10)
    for k in range(1, 5):
        tx = ox0 + 0.10 + tw * (k / 5.0)
        add_box(mesh, "NorthChevronGrille", tx - 0.03, tx + 0.03, y_door - 0.03, y_door + 0.10, z_door_top + 0.08, z_open_top - 0.04, stucco)
    th_span = (z_open_top - 0.04) - (z_door_top + 0.08)
    for k in range(1, 5):
        tz = z_door_top + 0.08 + th_span * (k / 5.0)
        add_box(mesh, "NorthChevronGrille", ox0 + 0.10, ox1 - 0.10, y_door - 0.01, y_door + 0.08, tz - 0.028, tz + 0.028, stucco)

    # Single-sheet outward (+Y) clear glass quad behind North doors
    yg = y_door - 0.06
    add_quad_uv(
        mesh, "NorthPortalClearGlass",
        (ox1 - 0.10, yg, z_land + 0.72), (ox0 + 0.10, yg, z_land + 0.72),
        (ox0 + 0.10, yg, z_open_top - 0.08), (ox1 - 0.10, yg, z_open_top - 0.08),
        [(0.0, 0.0), (2.48, 0.0), (2.48, 3.05), (0.0, 3.05)],
        glass,
    )

    # Clean interior North vestibule (ceiling 6 cm clear below 4.68, back wall 7 cm clear of 4.65 -> ZERO MainCore intrusion!)
    fx0, fx1 = cx - 1.95, cx + 1.95
    add_box(mesh, "NorthFoyerShell", fx0, fx1, 4.72, y_door - 0.08, z_land - 0.12, z_land, foyer_wall)
    add_box(mesh, "NorthFoyerShell", fx0, fx1, 4.72, y_door - 0.08, 4.56, 4.62, foyer_wall)
    add_box(mesh, "NorthFoyerShell", fx0, fx1, 4.72, 4.82, z_land, 4.56, foyer_wall)
    add_box(mesh, "NorthFoyerShell", fx0 - 0.12, fx0, 4.72, y_door - 0.08, z_land, 4.56, foyer_wall)
    add_box(mesh, "NorthFoyerShell", fx1, fx1 + 0.12, 4.72, y_door - 0.08, z_land, 4.56, foyer_wall)
    add_box(mesh, "NorthFoyerTroffer", cx - 0.75, cx + 0.75, y_door - 1.55, y_door - 0.95, 4.51, 4.56, ceil_glow)


# ==============================================================================
# West Hero End: Soldier-Brick Blade + 3D Gold Letters + Open Balconies + Lightwell + Stair
# ==============================================================================
def build_west_hero_end(mesh, slots: dict[str, int]):
    stucco = slots["BieglerWhiteStucco"]
    brick = slots["BieglerSoldierBrick"]
    gold = slots["BieglerGoldLettering"]
    frame_mat = slots["BieglerWindowFrame"]
    louver_dark = slots["BieglerLouverDark"]
    rail_mat = slots["BieglerRailWhite"]
    steps_mat = slots["BieglerStepsConcrete"]
    wood = slots["BieglerWoodDoor"]
    sconce_glow = slots["BieglerSconceGlow"]
    ceil_glow = slots["BieglerFoyerCeilingGlow"]

    # 1. Subtle architectural horizontal reveal score lines on North & South windowless white wings (Photos 01, 09)
    for gz in (0.86, 1.16, Z_FLOOR_1, Z_FLOOR_2, Z_FLOOR_3):
        # Hair-thin warm concrete shadow reveals (1.4 cm tall, inset cleanly from edges -> subtle architectural score!)
        add_box(mesh, "WestWingReveal", X_WEST_SOUTH - 0.014, X_WEST_SOUTH + 0.005, Y_SOUTH + 0.04, Y_BRICK_S - 0.06, gz - 0.008, gz + 0.008, steps_mat)
        add_box(mesh, "WestWingReveal", X_WEST_NORTH - 0.014, X_WEST_NORTH + 0.005, Y_BRICK_N + 0.06, Y_NORTH - 0.04, gz - 0.008, gz + 0.008, steps_mat)

    # Symmetrical bulkhead wall sconces on West white wings (Photos 01, 02, 09)
    for wx, wy in ((X_WEST_NORTH, 6.55), (X_WEST_SOUTH, -6.10)):
        add_box(mesh, "WestWingSconceHood", wx - 0.14, wx + 0.01, wy - 0.16, wy + 0.16, 2.42, 2.74, frame_mat)
        add_box(mesh, "WestWingSconceGlow", wx - 0.16, wx - 0.11, wy - 0.12, wy + 0.12, 2.46, 2.70, sconce_glow)
    # Recessed dark metal service/access plaque on North wing (Photo 09)
    add_box(mesh, "WestWingAccess", X_WEST_NORTH - 0.03, X_WEST_NORTH + 0.01, 5.38, 5.86, 1.48, 1.90, louver_dark)

    # 2. West Projecting Soldier-Brick Hero Blade + Crisp White Return Canopy Frame (Photos 01, 02, 04, 08, 09)
    # Structural white backing behind the brick panel (X in [X_BRICK_BACK, X_BRICK_FRONT + 0.16])
    add_box(mesh, "WestBladeBacking", X_BRICK_FRONT + 0.16, X_BRICK_BACK, Y_BRICK_S, Y_BRICK_N, 0.22, 15.32, stucco)
    # Recessed dark concrete shadow plinth under brick blade
    add_box(mesh, "WestBladePlinth", X_BRICK_FRONT + 0.14, X_BRICK_BACK, Y_BRICK_S, Y_BRICK_N, 0.0, 0.22, steps_mat)
    # Vertical Soldier-Course Stack-Bond Brick Hero Face (X = X_BRICK_FRONT = -25.29, Z = 0.22 -> 15.32 m)
    add_box(mesh, "WestHeroSoldierBrick", X_BRICK_FRONT, X_BRICK_FRONT + 0.16, Y_BRICK_S, Y_BRICK_N, 0.22, 15.32, brick)

    # Crisp White Stucco L-Frame / Canopy Surround wrapping top, North & South edges and returning back to main building!
    # Top canopy roof slab spanning from brick front lip (-25.33) all the way back to main wall (-20.85)
    add_box(mesh, "WestCanopyRoof", X_BRICK_FRONT - 0.04, X_WEST_NORTH + 0.05, Y_BRICK_S - 0.16, Y_BRICK_N + 0.16, 15.32, Z_PARAPET_CAP, stucco)
    # North & South thin white frame lips along the sides of the brick blade (Photos 01, 04, 09)
    add_box(mesh, "WestBladeEdgeN", X_BRICK_FRONT - 0.04, X_BRICK_BACK + 0.04, Y_BRICK_N, Y_BRICK_N + 0.16, 0.0, 15.32, stucco)
    add_box(mesh, "WestBladeEdgeS", X_BRICK_FRONT - 0.04, X_BRICK_BACK + 0.04, Y_BRICK_S - 0.16, Y_BRICK_S, 0.0, 15.32, stucco)
    # Recessed soffit downlight strips under the high canopy over the open balcony (visible warm glow in Photo 08/09!)
    add_box(mesh, "WestCanopySoffitGlow", X_BRICK_BACK + 0.65, X_WEST_SOUTH - 0.65, Y_BRICK_S + 0.50, Y_BRICK_N - 0.50, 15.27, 15.32, ceil_glow)

    # 3. Real 3D Beveled Champagne-Gold Serif Typography on West Soldier-Brick Hero Wall (Photos 01, 02, 09!)
    # Standing 3 cm proud of brick plane (X_BRICK_FRONT - 0.03 = -25.32), bold 8 cm depth -> ZERO Z-fighting!
    x_txt = X_BRICK_FRONT - 0.03
    add_3d_text(
        mesh, "HeroSign_USC", "USC", FONT_SERIF_BOLD,
        size=2.05, extrude=0.085, bevel=0.010, slot=gold,
        face_dir="-X", origin_xyz=(x_txt, Y_BRICK_N - 0.62, 12.15),
        align_x="LEFT", letter_spacing=0.98, resolution_u=3,
    )
    add_3d_text(
        mesh, "HeroSign_Viterbi", "Viterbi", FONT_SERIF_BOLD,
        size=1.92, extrude=0.080, bevel=0.010, slot=gold,
        face_dir="-X", origin_xyz=(x_txt, Y_BRICK_N - 0.62, 10.42),
        align_x="LEFT", letter_spacing=0.97, resolution_u=3,
    )
    add_3d_text(
        mesh, "HeroSign_School", "School of Engineering", FONT_SERIF_REG,
        size=0.61, extrude=0.036, bevel=0.0025, slot=gold,
        face_dir="-X", origin_xyz=(x_txt, Y_BRICK_N - 0.62, 9.30),
        align_x="LEFT", letter_spacing=1.05, resolution_u=2,
    )
    add_3d_text(
        mesh, "HeroSign_Epstein", "EPSTEIN FAMILY", FONT_SERIF_REG,
        size=0.35, extrude=0.030, bevel=0.002, slot=gold,
        face_dir="-X", origin_xyz=(x_txt, 0.48, 2.98),
        align_x="LEFT", letter_spacing=1.08, resolution_u=2,
    )
    add_3d_text(
        mesh, "HeroSign_Plaza", "ENGINEERING PLAZA", FONT_SERIF_REG,
        size=0.35, extrude=0.030, bevel=0.002, slot=gold,
        face_dir="-X", origin_xyz=(x_txt, 0.48, 2.52),
        align_x="LEFT", letter_spacing=1.08, resolution_u=2,
    )

    # 4. Open 3-Level Balcony Void Behind Brick Blade (X in [-24.92, -21.25], Y in [-2.85, +4.68])
    # Ground basement door enclosure + 3 elevated cantilevered open corridor decks with white 4-bar guardrails
    add_box(mesh, "WestBalconyGroundWall", X_WEST_SOUTH - 0.12, X_WEST_SOUTH, Y_BRICK_S, Y_BRICK_N, 0.0, Z_FLOOR_1, stucco)
    add_box(mesh, "WestBalconyGroundSlab", X_BRICK_BACK, X_WEST_SOUTH, Y_BRICK_S, Y_BRICK_N, 0.0, 0.08, steps_mat)
    for z_fl in (Z_FLOOR_1, Z_FLOOR_2, Z_FLOOR_3):
        # Thick crisp white cantilevered balcony slab
        add_box(mesh, "WestBalconySlab", X_BRICK_BACK - 0.02, X_WEST_SOUTH + 0.05, Y_BRICK_S, Y_BRICK_N, z_fl - 0.34, z_fl, stucco)
        # Subtle warm balcony ceiling light strip on underside of each slab
        add_box(mesh, "WestBalconyGlow", X_BRICK_BACK + 0.90, X_WEST_SOUTH - 0.90, 0.10, 1.70, z_fl - 0.37, z_fl - 0.34, ceil_glow)
        # White 4-bar tubular steel guardrails on North and South open balcony edges (Photos 01, 04, 06!)
        add_pipe_railing(
            mesh, "WestBalconyRails",
            Vector((X_BRICK_BACK + 0.08, Y_BRICK_N - 0.08, z_fl)),
            Vector((X_WEST_SOUTH - 0.08, Y_BRICK_N - 0.08, z_fl)),
            rail_mat, height=1.08, post_spacing=1.55,
        )
        # On 1F South edge leave a 1.15 m open passage at the top of the exterior stair (X in [-24.15, -22.95])
        if abs(z_fl - Z_FLOOR_1) < 0.05:
            add_pipe_railing(
                mesh, "WestBalconyRails",
                Vector((X_BRICK_BACK + 0.08, Y_BRICK_S + 0.08, z_fl)),
                Vector((-24.15, Y_BRICK_S + 0.08, z_fl)),
                rail_mat, height=1.08, post_spacing=0.90,
            )
            add_pipe_railing(
                mesh, "WestBalconyRails",
                Vector((-22.95, Y_BRICK_S + 0.08, z_fl)),
                Vector((X_WEST_SOUTH - 0.08, Y_BRICK_S + 0.08, z_fl)),
                rail_mat, height=1.08, post_spacing=0.90,
            )
        else:
            add_pipe_railing(
                mesh, "WestBalconyRails",
                Vector((X_BRICK_BACK + 0.08, Y_BRICK_S + 0.08, z_fl)),
                Vector((X_WEST_SOUTH - 0.08, Y_BRICK_S + 0.08, z_fl)),
                rail_mat, height=1.08, post_spacing=1.55,
            )
        # Recessed stairwell corridor door on back white wall (X = X_WEST_SOUTH)
        add_box(mesh, "WestBalconyDoor", X_WEST_SOUTH - 0.07, X_WEST_SOUTH + 0.02, 0.15, 1.65, z_fl, z_fl + 2.24, wood)
        add_box(mesh, "WestBalconyDoorFrame", X_WEST_SOUTH - 0.09, X_WEST_SOUTH + 0.02, 0.08, 1.72, z_fl + 2.24, z_fl + 2.34, frame_mat)

    # 5. West Sunken Lightwell + White 4-Bar Steel Pipe Guardrail + Uplight Trough (Photo 09!)
    lw_x0, lw_x1 = -26.42, X_BRICK_FRONT
    lw_y0, lw_y1 = Y_BRICK_S + 0.02, 3.32
    # Crisp flush concrete perimeter coping rim & recessed dark well floor
    add_box(mesh, "LightwellCurbW", lw_x0, lw_x0 + 0.16, lw_y0, lw_y1, 0.0, 0.07, steps_mat)
    add_box(mesh, "LightwellCurbN", lw_x0 + 0.16, lw_x1, lw_y1 - 0.16, lw_y1, 0.0, 0.07, steps_mat)
    add_box(mesh, "LightwellCurbS", lw_x0 + 0.16, lw_x1, lw_y0, lw_y0 + 0.16, 0.0, 0.07, steps_mat)
    add_box(mesh, "LightwellGrate", lw_x0 + 0.16, lw_x1, lw_y0 + 0.16, lw_y1 - 0.16, 0.0, 0.03, louver_dark)
    # Recessed continuous warm linear uplight fixture strips nestled along brick base (Photo 09!)
    add_box(mesh, "LightwellFixture", X_BRICK_FRONT - 0.34, X_BRICK_FRONT - 0.16, lw_y0 + 0.25, lw_y1 - 0.25, 0.03, 0.065, frame_mat)
    add_box(mesh, "LightwellGlow", X_BRICK_FRONT - 0.31, X_BRICK_FRONT - 0.19, lw_y0 + 0.30, lw_y1 - 0.30, 0.065, 0.085, sconce_glow)
    # White 4-bar steel pipe guardrail wrapping West, North, and South sides of lightwell
    add_pipe_railing(
        mesh, "LightwellRail",
        Vector((lw_x0 + 0.08, lw_y0 + 0.08, 0.07)),
        Vector((lw_x0 + 0.08, lw_y1 - 0.08, 0.07)),
        rail_mat, height=1.02, bars=(0.24, 0.49, 0.74, 1.00), post_spacing=1.55,
    )
    add_pipe_railing(
        mesh, "LightwellRail",
        Vector((lw_x0 + 0.08, lw_y1 - 0.08, 0.07)),
        Vector((lw_x1 - 0.06, lw_y1 - 0.08, 0.07)),
        rail_mat, height=1.02, bars=(0.24, 0.49, 0.74, 1.00), post_spacing=1.20, include_ends=(False, True),
    )
    add_pipe_railing(
        mesh, "LightwellRail",
        Vector((lw_x0 + 0.08, lw_y0 + 0.08, 0.07)),
        Vector((lw_x1 - 0.06, lw_y0 + 0.08, 0.07)),
        rail_mat, height=1.02, bars=(0.24, 0.49, 0.74, 1.00), post_spacing=1.20, include_ends=(False, True),
    )

    # 6. SW Exterior White Straight-Run Staircase (Photos 02, 04, 09!)
    # Descends southward from 1F balcony (Y = Y_BRICK_S, Z = Z_FLOOR_1) down to plaza (Y = -5.15, Z = 0.0)
    # Cleanly positioned at X in [-24.15, -22.95] so it clears the Pylon's East face (-24.55) by 0.40 m!
    st_x0, st_x1 = -24.15, -22.95
    st_y_top, st_y_bot = Y_BRICK_S, -5.15
    n_steps = 15
    dy = (st_y_top - st_y_bot) / n_steps
    dz = Z_FLOOR_1 / n_steps
    for i in range(n_steps):
        y_hi = st_y_top - i * dy
        y_lo = st_y_top - (i + 1) * dy
        z_hi = Z_FLOOR_1 - i * dz
        z_lo = max(0.0, z_hi - 0.34)
        add_box(mesh, "WestExtStairSteps", st_x0 + 0.08, st_x1 - 0.08, y_lo, y_hi + 0.02, z_lo, z_hi, steps_mat)
    # Sloped crisp white cheek stringers on both sides of the stair flight
    for sx in (st_x0, st_x1 - 0.08):
        p_t = Vector((sx, st_y_top, Z_FLOOR_1))
        p_b = Vector((sx, st_y_bot, 0.0))
        # Build stepped white stringer fascia profile cleanly
        pts = [
            (sx, st_y_top, Z_FLOOR_1 + 0.06), (sx, st_y_bot, 0.06),
            (sx, st_y_bot, 0.0), (sx, st_y_top, Z_FLOOR_1 - 0.36),
            (sx + 0.08, st_y_top, Z_FLOOR_1 + 0.06), (sx + 0.08, st_y_bot, 0.06),
            (sx + 0.08, st_y_bot, 0.0), (sx + 0.08, st_y_top, Z_FLOOR_1 - 0.36),
        ]
        mesh.add("WestExtStairStringer", pts, loft_faces(4, 2), stucco)
    # Diagonal 4-bar white steel pipe handrails (distinctive signature visible in Photos 02 & 09!)
    for rx in (st_x0 + 0.04, st_x1 - 0.04):
        add_pipe_railing(
            mesh, "WestExtStairRails",
            Vector((rx, st_y_top, Z_FLOOR_1)),
            Vector((rx, st_y_bot, 0.0)),
            rail_mat, height=1.06, bars=(0.26, 0.52, 0.78, 1.04), radius=0.020, post_spacing=1.20,
        )


# ==============================================================================
# East Projecting Open Stair Gallery (Matches OSM Footprint + Vivian Corridor)
# ==============================================================================
def build_east_stair_gallery(mesh, slots: dict[str, int]):
    stucco = slots["BieglerWhiteStucco"]
    rail_mat = slots["BieglerRailWhite"]
    steps_mat = slots["BieglerStepsConcrete"]

    # End piers & roof slab of east stair box
    add_box(mesh, "EastStairRoof", X_EAST - 0.05, X_EAST_STAIR, Y_EAST_STAIR_S, Y_EAST_STAIR_N, 15.10, Z_PARAPET_CAP, stucco)
    add_box(mesh, "EastStairPierN", X_EAST_STAIR - 0.45, X_EAST_STAIR, Y_EAST_STAIR_N - 0.55, Y_EAST_STAIR_N, 0.0, 15.10, stucco)
    add_box(mesh, "EastStairPierS", X_EAST_STAIR - 0.45, X_EAST_STAIR, Y_EAST_STAIR_S, Y_EAST_STAIR_S + 0.55, 0.0, 15.10, stucco)
    # Central solid vertical spine wall on east face leaving open light slots north & south
    add_box(mesh, "EastStairWall", X_EAST_STAIR - 0.36, X_EAST_STAIR, Y_EAST_STAIR_S + 1.85, Y_EAST_STAIR_N - 1.85, 0.0, 15.10, stucco)
    add_box(mesh, "EastStairBase", X_EAST, X_EAST_STAIR, Y_EAST_STAIR_S, Y_EAST_STAIR_N, 0.0, 0.24, steps_mat)

    for z_fl in (Z_FLOOR_1, Z_FLOOR_2, Z_FLOOR_3):
        add_box(mesh, "EastStairSlab", X_EAST - 0.05, X_EAST_STAIR - 0.04, Y_EAST_STAIR_S, Y_EAST_STAIR_N, z_fl - 0.32, z_fl, stucco)
        add_pipe_railing(
            mesh, "EastStairRails",
            Vector((X_EAST + 0.08, Y_EAST_STAIR_N - 0.08, z_fl)),
            Vector((X_EAST_STAIR - 0.50, Y_EAST_STAIR_N - 0.08, z_fl)),
            rail_mat, height=1.08, post_spacing=1.30,
        )
        add_pipe_railing(
            mesh, "EastStairRails",
            Vector((X_EAST + 0.08, Y_EAST_STAIR_S + 0.08, z_fl)),
            Vector((X_EAST_STAIR - 0.50, Y_EAST_STAIR_S + 0.08, z_fl)),
            rail_mat, height=1.08, post_spacing=1.30,
        )


# ==============================================================================
# Freestanding SW Ventilation & USC-Seal Pylon (Photos 01, 02, 03, 04, 08, 09!)
# ==============================================================================
def build_sw_vent_pylon(mesh, slots: dict[str, int]):
    stucco = slots["BieglerWhiteStucco"]
    brick = slots["BieglerRunningBrick"]
    louver = slots["BieglerLouverDark"]
    gold = slots["BieglerGoldLettering"]
    seal = slots["BieglerUSCSeal"]
    roof_mat = slots["BieglerRoofMembrane"]
    soil = slots["BieglerPlanterSoil"]
    sconce_glow = slots["BieglerSconceGlow"]

    cx, cy = PYLON_CX, PYLON_CY
    hw = PYLON_W * 0.5  # 1.60 m -> core 3.20 x 3.20 m
    x0, x1 = cx - hw, cx + hw
    y0, y1 = cy - hw, cy + hw

    # 1. Recessed Dark Inner Ventilation Plenum Core (Z = 0.0 -> 7.12 m, inset 0.16 m behind brick face)
    add_box(mesh, "PylonPlenum", x0 + 0.16, x1 - 0.16, y0 + 0.16, y1 - 0.16, 0.0, 7.12, louver)

    # 2. Lower Running-Bond Red Brick Dado (Z = 0.72 -> 1.96 m, flush with core 3.20 x 3.20 m, visible in Photo 02 & 09!)
    add_box(mesh, "PylonLowerBrick", x0, x1, y0, y1, 0.0, 1.96, brick)

    # 3. Upper Running-Bond Red Brick Crown Cube (Z = 7.12 -> 8.88 m) + Dark Bronze Coping + Roof Membrane
    add_box(mesh, "PylonCrownBrick", x0, x1, y0, y1, 7.12, PYLON_H_BRICK, brick)
    add_box(mesh, "PylonCoping", x0 - 0.06, x1 + 0.06, y0 - 0.06, y1 + 0.06, PYLON_H_BRICK, PYLON_H_TOP, louver)
    add_box(mesh, "PylonRoof", x0 + 0.15, x1 - 0.15, y0 + 0.15, y1 - 0.15, PYLON_H_TOP - 0.08, PYLON_H_TOP - 0.01, roof_mat)

    # 4. 4 L-Shaped Two-Tier Stepped White Stucco Corner Buttress Piers (Photos 01, 02, 04, 08, 09!)
    # Each corner wraps 0.90 m along X and Y from the outer corner, leaving a crisp 1.40 m louver bay on every face!
    for sx in (-1, 1):
        for sy in (-1, 1):
            # Base plinth footing (Z = 0.0 -> 0.78 m, projects +0.22 m proud of core!)
            px_out = cx + sx * (hw + 0.22)
            py_out = cy + sy * (hw + 0.22)
            px_in = cx + sx * (hw - 0.88)
            py_in = cy + sy * (hw - 0.88)
            # Two overlapping/split clean legs forming L-shape without coplanar fight
            bx0, bx1 = sorted((px_out, px_in))
            by0, by1 = sorted((py_out, cy + sy * (hw - 0.18)))
            add_box(mesh, "PylonPlinth", bx0, bx1, by0, by1, 0.0, 0.78, stucco)
            cx0, cx1 = sorted((px_out, cx + sx * (hw - 0.18)))
            cy0, cy1 = sorted((cy + sy * (hw - 0.18), py_in))
            add_box(mesh, "PylonPlinth", cx0, cx1, cy0, cy1, 0.0, 0.78, stucco)

            # Tier 1 Lower Buttress Shaft (Z = 0.78 -> 4.58 m, projects +0.15 m proud of core!)
            t1_px_out = cx + sx * (hw + 0.15)
            t1_py_out = cy + sy * (hw + 0.15)
            t1_px_in = cx + sx * (hw - 0.84)
            t1_py_in = cy + sy * (hw - 0.84)
            add_box(mesh, "PylonPierT1", *sorted((t1_px_out, t1_px_in)), *sorted((t1_py_out, cy + sy * (hw - 0.14))), 0.78, 4.58, stucco)
            add_box(mesh, "PylonPierT1", *sorted((t1_px_out, cx + sx * (hw - 0.14))), *sorted((cy + sy * (hw - 0.14), t1_py_in)), 0.78, 4.58, stucco)

            # Tier 2 Upper Buttress Shaft (Z = 4.58 -> 7.12 m, steps gracefully inward to +0.08 m proud of core!)
            t2_px_out = cx + sx * (hw + 0.08)
            t2_py_out = cy + sy * (hw + 0.08)
            t2_px_in = cx + sx * (hw - 0.82)
            t2_py_in = cy + sy * (hw - 0.82)
            add_box(mesh, "PylonPierT2", *sorted((t2_px_out, t2_px_in)), *sorted((t2_py_out, cy + sy * (hw - 0.10))), 4.58, 7.12, stucco)
            add_box(mesh, "PylonPierT2", *sorted((t2_px_out, cx + sx * (hw - 0.10))), *sorted((cy + sy * (hw - 0.10), t2_py_in)), 4.58, 7.12, stucco)

    # 5. 34 Real 3D Angled Dark-Bronze Horizontal Louver Blades on ALL 4 Faces (Z = 1.98 -> 6.96 m!)
    louver_half_span = hw - 0.82  # 0.78 m -> 1.56 m clear louver bay width
    n_slats = 34
    z_l_bot, z_l_top = 2.02, 6.92
    # Crisp dark metal head/sill louver surround trims
    add_box(mesh, "PylonLouverSill", x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, 1.94, 2.00, louver)
    add_box(mesh, "PylonLouverHead", x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, 6.96, 7.04, louver)

    louver_faces = [
        (Vector((x0 - 0.01, cy - louver_half_span, 0)), Vector((x0 - 0.01, cy + louver_half_span, 0)), Vector((-1, 0, 0))),  # West
        (Vector((x1 + 0.01, cy + louver_half_span, 0)), Vector((x1 + 0.01, cy - louver_half_span, 0)), Vector((1, 0, 0))),   # East
        (Vector((cx + louver_half_span, y0 - 0.01, 0)), Vector((cx - louver_half_span, y0 - 0.01, 0)), Vector((0, -1, 0))),  # South
        (Vector((cx - louver_half_span, y1 + 0.01, 0)), Vector((cx + louver_half_span, y1 + 0.01, 0)), Vector((0, 1, 0))),   # North
    ]
    for k in range(n_slats):
        zl = z_l_bot + (z_l_top - z_l_bot) * (k / (n_slats - 1))
        for p_a, p_b, out_v in louver_faces:
            add_angled_slat(
                mesh, "PylonLouvers",
                Vector((p_a.x, p_a.y, zl)),
                Vector((p_b.x, p_b.y, zl)),
                out_v, depth=0.14, thick=0.022, tilt_deg=34.0, slot=louver,
            )

    # 6. 4 Sculpted Circular Bronze USC Seal Medallions on ALL 4 Brick Crown Faces (Photos 01, 02, 03, 04, 09!)
    z_seal = 8.04
    seal_r = 0.46
    for fdir, pos in (
        ("-X", Vector((x0, cy, z_seal))),
        ("+X", Vector((x1, cy, z_seal))),
        ("-Y", Vector((cx, y0, z_seal))),
        ("+Y", Vector((cx, y1, z_seal))),
    ):
        add_medallion_disc(mesh, f"USCSeal_{fdir}", pos, fdir, radius=seal_r, depth=0.06, rim_slot=gold, face_slot=seal, sides=24)

    # 7. Crisp White Stucco Base Planter Boxes on West, South & North Faces (Photos 03, 08, 09!)
    planter_h = 0.72
    planter_d = 0.46
    planter_hw = 0.76
    wall_t = 0.10
    # West planter (-X)
    add_box(mesh, "PylonPlanterW", x0 - planter_d, x0, cy - planter_hw, cy + planter_hw, 0.0, planter_h - 0.12, stucco)
    add_box(mesh, "PylonPlanterRimW", x0 - planter_d, x0 - planter_d + wall_t, cy - planter_hw, cy + planter_hw, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimW", x0 - planter_d + wall_t, x0, cy - planter_hw, cy - planter_hw + wall_t, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimW", x0 - planter_d + wall_t, x0, cy + planter_hw - wall_t, cy + planter_hw, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonSoilW", x0 - planter_d + wall_t, x0 - 0.02, cy - planter_hw + wall_t, cy + planter_hw - wall_t, planter_h - 0.12, planter_h - 0.04, soil)

    # South planter (-Y)
    add_box(mesh, "PylonPlanterS", cx - planter_hw, cx + planter_hw, y0 - planter_d, y0, 0.0, planter_h - 0.12, stucco)
    add_box(mesh, "PylonPlanterRimS", cx - planter_hw, cx + planter_hw, y0 - planter_d, y0 - planter_d + wall_t, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimS", cx - planter_hw, cx - planter_hw + wall_t, y0 - planter_d + wall_t, y0, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimS", cx + planter_hw - wall_t, cx + planter_hw, y0 - planter_d + wall_t, y0, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonSoilS", cx - planter_hw + wall_t, cx + planter_hw - wall_t, y0 - planter_d + wall_t, y0 - 0.02, planter_h - 0.12, planter_h - 0.04, soil)

    # North planter (+Y)
    add_box(mesh, "PylonPlanterN", cx - planter_hw, cx + planter_hw, y1, y1 + planter_d, 0.0, planter_h - 0.12, stucco)
    add_box(mesh, "PylonPlanterRimN", cx - planter_hw, cx + planter_hw, y1 + planter_d - wall_t, y1 + planter_d, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimN", cx - planter_hw, cx - planter_hw + wall_t, y1, y1 + planter_d - wall_t, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonPlanterRimN", cx + planter_hw - wall_t, cx + planter_hw, y1, y1 + planter_d - wall_t, planter_h - 0.12, planter_h, stucco)
    add_box(mesh, "PylonSoilN", cx - planter_hw + wall_t, cx + planter_hw - wall_t, y1 + 0.02, y1 + planter_d - wall_t, planter_h - 0.12, planter_h - 0.04, soil)

    # Compact black architectural bullet uplight fixtures on West & South plinth corners (Photo 09!)
    for ux, uy in (
        (x0 - 0.28, cy - 1.38), (x0 - 0.28, cy + 1.38),
        (cx - 1.38, y0 - 0.28), (cx + 1.38, y0 - 0.28),
    ):
        add_box(mesh, "PylonUplightBody", ux - 0.05, ux + 0.05, uy - 0.05, uy + 0.05, 0.0, 0.15, louver)
        add_box(mesh, "PylonUplightLens", ux - 0.035, ux + 0.035, uy - 0.035, uy + 0.035, 0.15, 0.17, sconce_glow)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    _build_main_bar_clean(mesh, slots)
    build_south_portal(mesh, slots)
    build_north_portal(mesh, slots)
    build_west_hero_end(mesh, slots)
    build_east_stair_gallery(mesh, slots)
    build_sw_vent_pylon(mesh, slots)
