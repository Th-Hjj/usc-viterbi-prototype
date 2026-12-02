"""High-precision landmark builder for Olin Hall of Engineering (OHE — William Pereira 1963 Pinwheel).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_olin_hall/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid (-83.992, 43.181) grounded z = 0):
    +X : ESE (compass 117.448 deg) -> Epstein Family Engineering Plaza (eQuad)
    +Y : NNE (compass  27.448 deg) -> Downey Way / Seeley G. Mudd Building
    -X : WNW (compass 297.448 deg) -> McClintock Avenue (3650 main street entrance)
    -Y : SSW (compass 207.448 deg) -> Bloom Walk / Ronald Tutor Hall

Architectural & Survey Basis:
    - OpenStreetMap relation/1905843 (outer way/140790315 + inner courtyards way/140790304 & way/140790312)
    - LA County LARIAC6 (2020) LiDAR:
        * 5-story precast wings BLD_ID=202000140327 -> peak 74.10 ft = 22.59 m (main parapet 21.38 m + brick elevator penthouse 22.59 m)
        * 1-story SE & NW dark brick auditorium wings BLD_ID=473927829950 -> 19.36 ft = 5.90 m
    - 9 visually verified photos in E:/USCViterbiData/refs/equad/buildings/olin_hall/
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from facade_elements import slots_of
from make_street_furniture import box, loft_faces, tube


# ==============================================================================
# Dimension & Module Constants (strictly matched to OSM relation/1905843 & LARIAC6)
# ==============================================================================
# Uniform Pereira Precast Grid Module (shared across ALL upper bays for M_Arch_InteriorRoomGrid!)
BAY_W = 1.925          # Exact RoomWidth (m): 20 * 1.925 = 38.500 m
FLOOR_H = 4.04         # Exact RoomHeight (m): 5 * 4.04 = 20.200 m

# Vertical Elevation Datum (Z = 0.00 m flush ground seating)
Z_PLINTH_TOP = 0.40    # Top of ground base plinth / 1F arch sill
Z_STORIES_TOP = Z_PLINTH_TOP + 5 * FLOOR_H  # 20.60 m
Z_ROOF_DECK = 20.86
Z_PARAPET = 21.30
Z_PARAPET_CAP = 21.38
Z_PENTHOUSE_TOP = 22.59  # Exact LARIAC6 peak (74.10 ft)

# 1-Story Brick Auditorium Wings (SE OHE 122/136 & NW symmetric twin)
Z_LOW_PLINTH = 0.58
Z_LOW_BRICK_TOP = 5.32
Z_LOW_FASCIA_TOP = 5.82
Z_LOW_COPING_TOP = 5.90  # Exact LARIAC6 1-story roof (19.36 ft)
Z_LOW_ROOF_DECK = 5.48

# NE 5-Story Precast White-Grid Wing (fronting eQuad & NW Umbrella Terrace)
NE_X0, NE_X1 = 7.88, 19.34
NE_Y0, NE_Y1 = -4.25, 34.82
NE_BAY_Y0 = -3.965     # 20 bays -> +34.535 m (leaves 0.285 m crisp end piers)

# SW 5-Story Precast White-Grid Wing (along McClintock Ave, East face visible from eQuad bridge!)
SW_X0, SW_X1 = -19.08, -7.25
SW_Y0, SW_Y1 = -35.12, 4.14
SW_BAY_Y0 = -34.74     # 20 bays -> +3.760 m

# Central 5-Story Glazed Stair / Elevator Link Core (4 cm clear of both 5F wings -> ZERO coplanar faces!)
CORE_X0, CORE_X1 = -7.21, 7.84
CORE_Y0, CORE_Y1 = -3.80, 4.44

# SE 1-Story Dark Red-Brick Auditorium Wing (fronting SW eQuad & Bloom Walk)
SE_X0, SE_X1 = -2.33, 20.38
SE_Y0, SE_Y1 = -37.80, -14.55

# NW 1-Story Dark Red-Brick Wing (McClintock Ave & Downey Way corner)
NW_X0, NW_X1 = -20.78, 3.36
NW_Y0, NW_Y1 = 13.98, 37.43

# East Open-Sky ADA Concrete Ramp Bridge, Sunlit Central Courtyard Deck & SW 1F Pilotis Breezeway
E_BRIDGE_CY = -9.40
E_COURT_X0, E_COURT_X1 = -7.25, -1.80    # Open sunlit central courtyard landing deck (5.45 m deep!)
E_COURT_Y0, E_COURT_Y1 = -14.48, -3.92   # 7 cm clear of SE_Y1 (-14.55) & 12 cm clear of CORE_Y0 (-3.80)
Z_LOBBY_FLOOR = 0.64                     # Continuous level elevation of bridge crest, courtyard deck & SW 1F foyer
Z_BREEZE_SOFFIT = 3.88                   # SW 5F wing 1F open pilotis soffit underside (3.24 m clear headroom -> 4.44 m 2F slab)
Z_CANOPY_BOT = 3.96                      # West McClintock `3650` canopy underside
Z_CANOPY_TOP = 4.68                      # West McClintock `3650` canopy roof top

# West McClintock Covered Entry Canopy & Sculptural Step Bridge
W_CANOPY_X0, W_CANOPY_X1 = -8.94, -4.74
W_CANOPY_Y0, W_CANOPY_Y1 = 4.16, 13.96   # 2 cm clear of SW_Y1 & NW_Y0

FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")
FONT_SANS_REG = Path(r"C:\Windows\Fonts\arial.ttf")
FONT_SERIF_BOLD = Path(r"C:\Windows\Fonts\georgiab.ttf")
FONT_SERIF_REG = Path(r"C:\Windows\Fonts\georgia.ttf")


# ==============================================================================
# Clean Low-Level Geometry Primitives (Right-Handed Outward Normals, Zero Overlap)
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


def add_sloped_prism_x(
    mesh,
    group: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0_bot: float,
    z0_top: float,
    z1_bot: float,
    z1_top: float,
    slot: int,
):
    """Add a closed 6-face sloped architectural prism running along X with strictly outward normals."""
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4:
        return
    # Vertices: 0..3 at y0 (South, -Y), 4..7 at y1 (North, +Y)
    # Cross-section in (X, Z) ordered CCW when viewed from -Y looking +Y: (x0,bot) -> (x1,bot) -> (x1,top) -> (x0,top)
    verts = [
        (x0, y0, z0_bot), (x1, y0, z1_bot), (x1, y0, z1_top), (x0, y0, z0_top),
        (x0, y1, z0_bot), (x1, y1, z1_bot), (x1, y1, z1_top), (x0, y1, z0_top),
    ]
    faces = [
        (0, 1, 2, 3),  # South (-Y): (x1-x0) x (top-bot) = (+X) x (+Z) = -Y (outward!)
        (7, 6, 5, 4),  # North (+Y): outward!
        (4, 5, 1, 0),  # Bottom (-Z): (+X) x (-Y) = -Z (outward!)
        (3, 2, 6, 7),  # Top (+Z): (+X) x (+Y) = +Z (outward!)
        (4, 0, 3, 7),  # West (-X): (-Y) x (+Z) = -X (outward!)
        (1, 5, 6, 2),  # East (+X): (+Y) x (+Z) = +X (outward!)
    ]
    mesh.add(group, verts, faces, slot, False)


def add_cyl_planter(
    mesh,
    group: str,
    cx: float,
    cy: float,
    r_out: float,
    r_in: float,
    z0: float,
    z1: float,
    slot_rim: int,
    slot_soil: int,
    sides: int = 20,
):
    """Build a crisp cylindrical mid-century precast concrete planter drum with recessed soil bed."""
    z_soil = max(z0 + 0.04, z1 - 0.10)
    ang = [2.0 * math.pi * i / sides for i in range(sides)]
    co = [math.cos(a) for a in ang]
    si = [math.sin(a) for a in ang]

    # Concrete shell rings: 0=outer_bot, 1=outer_top, 2=inner_top, 3=inner_soil
    verts = (
        [(cx + r_out * co[i], cy + r_out * si[i], z0) for i in range(sides)]
        + [(cx + r_out * co[i], cy + r_out * si[i], z1) for i in range(sides)]
        + [(cx + r_in * co[i], cy + r_in * si[i], z1) for i in range(sides)]
        + [(cx + r_in * co[i], cy + r_in * si[i], z_soil) for i in range(sides)]
    )
    faces = []
    smooth = []
    for i in range(sides):
        j = (i + 1) % sides
        # Outer cylindrical wall (outward normal)
        faces.append((i, j, sides + j, sides + i)); smooth.append(True)
        # Top annular rim (+Z normal)
        faces.append((sides + i, sides + j, 2 * sides + j, 2 * sides + i)); smooth.append(False)
        # Inner upper lip wall (inward toward axis)
        faces.append((2 * sides + i, 2 * sides + j, 3 * sides + j, 3 * sides + i)); smooth.append(True)
    mesh.add(group, verts, faces, slot_rim, smooth)

    # Recessed planter soil disk (+Z normal)
    soil_verts = [(cx, cy, z_soil)] + [(cx + r_in * co[i], cy + r_in * si[i], z_soil) for i in range(sides)]
    soil_faces = [(0, 1 + i, 1 + ((i + 1) % sides)) for i in range(sides)]
    mesh.add(f"{group}_Soil", soil_verts, soil_faces, slot_soil, False)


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
    resolution_u: int = 2,
    ink_anchor_u: str | None = None,
) -> tuple[float, float, float, float]:
    """Create real beveled 3D extruded typography using Blender's font curve engine and bake into `mesh`.

    Right-handed local transforms guarantee outward-facing normals and upright left-to-right reading:
        face_dir == "+X" (East eQuad):    (fx, fy, fz) -> (ox + fz, oy + fx, oz + fy)
        face_dir == "-X" (West McClint):  (fx, fy, fz) -> (ox - fz, oy - fx, oz + fy)
        face_dir == "-Y" (South Bloom):   (fx, fy, fz) -> (ox + fx, oy - fz, oz + fy)
        face_dir == "+Y" (North Downey):  (fx, fy, fz) -> (ox - fx, oy + fz, oz + fy)

    Optional `ink_anchor_u` ("LEFT" or "RIGHT") shifts horizontal glyph ink so the exact outermost
    rendered ink vertex sits at `origin_xyz` along the text reading axis, returning `(u_min, u_max, z_min, z_max)`.
    """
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
    raw_xs = [v.co.x for v in tmp_mesh.vertices]
    raw_ys = [v.co.y for v in tmp_mesh.vertices]
    shift_x = 0.0
    if raw_xs:
        if ink_anchor_u == "LEFT":
            shift_x = -min(raw_xs)
        elif ink_anchor_u == "RIGHT":
            shift_x = -max(raw_xs)

    verts = []
    for v in tmp_mesh.vertices:
        fx, fy, fz = v.co.x + shift_x, v.co.y, v.co.z + shift_z
        if face_dir == "+X":
            verts.append((ox + fz, oy + fx, oz + fy))
        elif face_dir == "-X":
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

    if raw_xs and raw_ys:
        if face_dir == "+X":
            bounds = (oy + min(raw_xs) + shift_x, oy + max(raw_xs) + shift_x, oz + min(raw_ys), oz + max(raw_ys))
        elif face_dir == "-X":
            bounds = (oy - max(raw_xs) - shift_x, oy - min(raw_xs) - shift_x, oz + min(raw_ys), oz + max(raw_ys))
        elif face_dir == "-Y":
            bounds = (ox + min(raw_xs) + shift_x, ox + max(raw_xs) + shift_x, oz + min(raw_ys), oz + max(raw_ys))
        else:
            bounds = (ox - max(raw_xs) - shift_x, ox - min(raw_xs) - shift_x, oz + min(raw_ys), oz + max(raw_ys))
    else:
        bounds = (0.0, 0.0, oz, oz)

    eval_obj.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)
    return bounds


# ==============================================================================
# Signature 1963 William Pereira Arched Precast Concrete Bay Module
# ==============================================================================
def add_pereira_arched_bay(
    mesh,
    group: str,
    origin: Vector,
    u_axis: Vector,
    out_axis: Vector,
    width: float,
    height: float,
    depth: float,
    bay_idx: int,
    floor_idx: int,
    slots: dict[str, int],
    *,
    is_upper_rail: bool = True,
    simplified: bool = False,
    cap_sides: tuple[bool, bool, bool, bool] = (False, False, False, False),
):
    """Build ONE deep sculpted Pereira curved-haunch precast concrete bay + recessed window wall + bay safety rail.

    Basis (u_axis, +Z, out_axis) is strictly right-handed: u_axis x (+Z) = out_axis.
    All faces have verified outward normals and ZERO coplanar seams between adjacent bays.
    `OlinWindowGlass` UV0 is explicitly aligned to BAY_W x FLOOR_H for M_Arch_InteriorRoomGrid.
    """
    precast = slots["OlinPrecastCream"]
    frame_mat = slots["OlinWindowFrame"]
    glass_mat = slots["OlinWindowGlass"]
    rail_mat = slots["OlinBayRailDark"]

    up = Vector((0.0, 0.0, 1.0))

    # Concrete frame cross-section parameters (adjacent cells meet flush without overlap!)
    fin_h = 0.085        # Half vertical pier thickness -> 0.17 m full fin between bays
    slab_b = 0.120       # Half horizontal floor slab below opening
    slab_t = 0.120       # Half horizontal floor slab above opening -> 0.24 m full slab

    s_l = fin_h
    s_r = width - fin_h
    t_b = slab_b
    t_t = height - slab_t

    # Signature Pereira concave elliptical haunch radii (larger sweeping arch on top, tighter cove on bottom)
    rs_t, rt_t = 0.30, 0.46
    rs_b, rt_b = 0.21, 0.26
    nt = 3 if simplified else 5
    nb = 2 if simplified else 4

    def p3(s: float, t: float, d: float) -> tuple[float, float, float]:
        p = origin + u_axis * s + up * t + out_axis * d
        return (p.x, p.y, p.z)

    # Build CCW inner arched opening loop in (s, t) starting from Bottom-Right arc
    br = [
        (s_r - rs_b + rs_b * math.cos(-math.pi * 0.5 + math.pi * 0.5 * k / nb),
         t_b + rt_b + rt_b * math.sin(-math.pi * 0.5 + math.pi * 0.5 * k / nb))
        for k in range(nb + 1)
    ]
    tr = [
        (s_r - rs_t + rs_t * math.cos(math.pi * 0.5 * k / nt),
         t_t - rt_t + rt_t * math.sin(math.pi * 0.5 * k / nt))
        for k in range(nt + 1)
    ]
    tl = [
        (s_l + rs_t + rs_t * math.cos(math.pi * 0.5 + math.pi * 0.5 * k / nt),
         t_t - rt_t + rt_t * math.sin(math.pi * 0.5 + math.pi * 0.5 * k / nt))
        for k in range(nt + 1)
    ]
    bl = [
        (s_l + rs_b + rs_b * math.cos(math.pi + math.pi * 0.5 * k / nb),
         t_b + rt_b + rt_b * math.sin(math.pi + math.pi * 0.5 * k / nb))
        for k in range(nb + 1)
    ]

    inner_2d = br + tr + tl + bl
    m = len(inner_2d)

    # Outer rectangle anchor points on the front face (indices m .. m + 11)
    outer_pts_2d = [
        (0.0, 0.0),               # m+0: O_BL corner
        (s_l + rs_b, 0.0),        # m+1: bottom straight start
        (s_r - rs_b, 0.0),        # m+2: bottom straight end
        (width, 0.0),             # m+3: O_BR corner
        (width, t_b + rt_b),      # m+4: right straight start
        (width, t_t - rt_t),      # m+5: right straight end
        (width, height),          # m+6: O_TR corner
        (s_r - rs_t, height),     # m+7: top straight start (right)
        (s_l + rs_t, height),     # m+8: top straight end (left)
        (0.0, height),            # m+9: O_TL corner
        (0.0, t_t - rt_t),        # m+10: left straight start (top)
        (0.0, t_b + rt_b),        # m+11: left straight end (bottom)
    ]

    # Vertex table:
    #   0 .. m-1         : inner loop at front (d = 0)
    #   m .. 2m-1        : inner loop at back  (d = -depth)
    #   2m .. 2m+11      : outer front perimeter anchors (d = 0)
    #   2m+12 .. 2m+15   : outer 4 corners at back (d = -depth) for optional outer perimeter side caps
    verts = (
        [p3(s, t, 0.0) for s, t in inner_2d]
        + [p3(s, t, -depth) for s, t in inner_2d]
        + [p3(s, t, 0.0) for s, t in outer_pts_2d]
        + [p3(0.0, 0.0, -depth), p3(width, 0.0, -depth), p3(width, height, -depth), p3(0.0, height, -depth)]
    )

    o0 = 2 * m
    ob0 = 2 * m + 12
    idx_br0 = 0
    idx_br1 = nb
    idx_tr0 = nb + 1
    idx_tr1 = nb + 1 + nt
    idx_tl0 = idx_tr1 + 1
    idx_tl1 = idx_tl0 + nt
    idx_bl0 = idx_tl1 + 1
    idx_bl1 = idx_bl0 + nb

    faces = []
    smooth_flags = []

    # 1. Front annular arched precast face (all strictly CCW -> outward +out_axis normal!)
    # 4 straight frame bars
    faces.append((o0 + 1, o0 + 2, idx_br0, idx_bl1)); smooth_flags.append(False)  # Bottom bar
    faces.append((o0 + 4, o0 + 5, idx_tr0, idx_br1)); smooth_flags.append(False)  # Right pier
    faces.append((o0 + 7, o0 + 8, idx_tl0, idx_tr1)); smooth_flags.append(False)  # Top bar
    faces.append((o0 + 10, o0 + 11, idx_bl0, idx_tl1)); smooth_flags.append(False)  # Left pier

    # 4 concave curved haunch corner fans (zero degenerate edges!)
    # BR corner (o0 + 3)
    faces.append((o0 + 2, o0 + 3, idx_br0)); smooth_flags.append(False)
    for k in range(nb):
        faces.append((o0 + 3, idx_br0 + k + 1, idx_br0 + k)); smooth_flags.append(False)
    faces.append((o0 + 3, o0 + 4, idx_br1)); smooth_flags.append(False)

    # TR corner (o0 + 6)
    faces.append((o0 + 5, o0 + 6, idx_tr0)); smooth_flags.append(False)
    for k in range(nt):
        faces.append((o0 + 6, idx_tr0 + k + 1, idx_tr0 + k)); smooth_flags.append(False)
    faces.append((o0 + 6, o0 + 7, idx_tr1)); smooth_flags.append(False)

    # TL corner (o0 + 9)
    faces.append((o0 + 8, o0 + 9, idx_tl0)); smooth_flags.append(False)
    for k in range(nt):
        faces.append((o0 + 9, idx_tl0 + k + 1, idx_tl0 + k)); smooth_flags.append(False)
    faces.append((o0 + 9, o0 + 10, idx_tl1)); smooth_flags.append(False)

    # BL corner (o0 + 0)
    faces.append((o0 + 11, o0 + 0, idx_bl0)); smooth_flags.append(False)
    for k in range(nb):
        faces.append((o0 + 0, idx_bl0 + k + 1, idx_bl0 + k)); smooth_flags.append(False)
    faces.append((o0 + 0, o0 + 1, idx_bl1)); smooth_flags.append(False)

    # 2. Inner arched reveal tunnel sweeping back by `depth` (strictly inward-into-air normals!)
    straight_edges = {idx_br1, idx_tr1, idx_tl1, idx_bl1}
    for k in range(m):
        kn = (k + 1) % m
        faces.append((k, kn, m + kn, m + k))
        smooth_flags.append(k not in straight_edges)

    # 3. Optional outer perimeter return caps (only on boundary cells of the facade grid!)
    cap_bot, cap_top, cap_left, cap_right = cap_sides
    if cap_bot:
        # Bottom exterior soffit (normal -Z): (+u) x (-out)? Wait: (-out) x (+u) = +Z, so (+u) x (-out) = -Z!
        # Quad (O_BL_front, O_BL_back, O_BR_back, O_BR_front): edge1=-out, edge2=+u -> (-out)x(+u) = +Z? Wait:
        # Check: u x (+Z) = out => out x u = +Z => (-out) x u = -Z! So (O_BL_f, O_BL_b, O_BR_b, O_BR_f) has normal -Z!
        faces.append((o0 + 0, ob0 + 0, ob0 + 1, o0 + 3)); smooth_flags.append(False)
    if cap_top:
        # Top exterior cap (normal +Z): reverse of bottom
        faces.append((o0 + 9, o0 + 6, ob0 + 2, ob0 + 3)); smooth_flags.append(False)
    if cap_left:
        # Left exterior cap (normal -u): (+Z) x (-out) = -u!
        faces.append((o0 + 0, o0 + 9, ob0 + 3, ob0 + 0)); smooth_flags.append(False)
    if cap_right:
        # Right exterior cap (normal +u): (-out) x (+Z) = +u!
        faces.append((o0 + 3, ob0 + 1, ob0 + 2, o0 + 6)); smooth_flags.append(False)

    mesh.add(group, verts, faces, precast, smooth_flags)

    # 4. Recessed Dark-Bronze Aluminum Window Wall + Explicit Grid-Aligned `OlinWindowGlass`
    # Strictly non-coplanar depths relative to precast back (`-depth`):
    #   Glass plane       : d_glass = -depth - 0.04
    #   Mullions / frame  : d in [-depth - 0.02, -depth + 0.07] (2 cm proud of glass!)
    d_glass = -depth - 0.04
    d_mull_back = -depth - 0.02
    d_mull_front = -depth + 0.07

    def add_local_box(s0: float, s1: float, t0: float, t1: float, d0: float, d1: float, mat_slot: int, grp: str):
        p_a = origin + u_axis * s0 + up * t0 + out_axis * d0
        p_b = origin + u_axis * s1 + up * t1 + out_axis * d1
        add_box(
            mesh, grp,
            min(p_a.x, p_b.x), max(p_a.x, p_b.x),
            min(p_a.y, p_b.y), max(p_a.y, p_b.y),
            min(p_a.z, p_b.z), max(p_a.z, p_b.z),
            mat_slot,
        )

    # Explicit grid-aligned UV quad for M_Arch_InteriorRoomGrid (1 room = BAY_W x FLOOR_H)
    u0 = bay_idx * BAY_W + s_l
    u1 = bay_idx * BAY_W + s_r
    v0 = floor_idx * FLOOR_H + t_b
    v1 = floor_idx * FLOOR_H + t_t
    # CCW facing +out_axis: (s_l, t_b) -> (s_r, t_b) -> (s_r, t_t) -> (s_l, t_t)
    add_quad_uv(
        mesh, "WindowGlass",
        p3(s_l, t_b, d_glass), p3(s_r, t_b, d_glass),
        p3(s_r, t_t, d_glass), p3(s_l, t_t, d_glass),
        [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
        glass_mat,
    )

    # Dark-bronze aluminum window frame (perimeter + lower kick spandrel + center vertical mullion + upper transom)
    fw = 0.055
    kick_h = 0.30
    transom_t = t_b + (t_t - t_b) * 0.68
    # Bottom kick spandrel panel (solid dark bronze aluminum plate seen in ohe_01 & ohe_10)
    add_local_box(s_l, s_r, t_b, t_b + kick_h, d_mull_back, d_mull_front, frame_mat, "WindowFrame")
    # Top head & side jambs
    add_local_box(s_l, s_r, t_t - fw, t_t, d_mull_back, d_mull_front, frame_mat, "WindowFrame")
    add_local_box(s_l, s_l + fw, t_b + kick_h, t_t - fw, d_mull_back, d_mull_front, frame_mat, "WindowFrame")
    add_local_box(s_r - fw, s_r, t_b + kick_h, t_t - fw, d_mull_back, d_mull_front, frame_mat, "WindowFrame")
    # Center vertical mullion (strictly disjoint from split horizontal transom -> ZERO coplanar overlap!)
    s_mid = width * 0.5
    add_local_box(s_mid - 0.024, s_mid + 0.024, t_b + kick_h, t_t - fw, d_mull_back, d_mull_front - 0.008, frame_mat, "WindowMullion")
    # Upper horizontal transom bar split cleanly left & right of center mullion
    add_local_box(s_l + fw, s_mid - 0.024, transom_t - 0.026, transom_t + 0.026, d_mull_back + 0.01, d_mull_front - 0.016, frame_mat, "WindowTransom")
    add_local_box(s_mid + 0.024, s_r - fw, transom_t - 0.026, transom_t + 0.026, d_mull_back + 0.01, d_mull_front - 0.016, frame_mat, "WindowTransom")

    # 5. Twin Slim Horizontal Charcoal-Steel Maintenance Gallery Safety Bars (Floors 2..5, ohe_01 & ohe_12!)
    if is_upper_rail and not simplified:
        d_rail = -0.22
        for rt in (t_b + 0.50, t_b + 0.96):
            add_local_box(s_l, s_r, rt - 0.018, rt + 0.018, d_rail - 0.018, d_rail + 0.018, rail_mat, "BaySafetyRail")
    elif is_upper_rail and simplified:
        d_rail = -0.22
        add_local_box(s_l, s_r, t_b + 0.94, t_b + 0.98, d_rail - 0.018, d_rail + 0.018, rail_mat, "BaySafetyRail")


# ==============================================================================
# 5-Story Terracotta Vertically-Fluted End Walls (ohe_01, ohe_08, ohe_03)
# ==============================================================================
def add_terracotta_end_wall(
    mesh,
    group: str,
    x0: float,
    x1: float,
    y_out: float,
    sign_y: float,  # -1.0 for South-facing end wall, +1.0 for North-facing end wall
    slots: dict[str, int],
    *,
    thick: float = 0.285,
    simplified: bool = False,
):
    """Build one 5-story warm terracotta-red vertically-fluted end wall framed in crisp cream precast borders."""
    precast = slots["OlinPrecastCream"]
    terra = slots["OlinTerracottaWall"]

    border_w = 0.64
    ya, yb = sorted((y_out, y_out - sign_y * thick))

    # Left & right vertical crisp cream precast border piers (Z = 0 -> Z_STORIES_TOP)
    add_box(mesh, f"{group}_BorderW", x0, x0 + border_w, ya, yb, 0.0, Z_STORIES_TOP, precast)
    add_box(mesh, f"{group}_BorderE", x1 - border_w, x1, ya, yb, 0.0, Z_STORIES_TOP, precast)

    # Bottom cream precast concrete plinth (Z = 0 -> 0.48 m)
    add_box(mesh, f"{group}_Plinth", x0 + border_w, x1 - border_w, ya, yb, 0.0, 0.48, precast)

    # Recessed warm terracotta panel backing (6 cm recessed behind cream border plane -> crisp shadow frame!)
    tya, tyb = sorted((y_out - sign_y * 0.06, y_out - sign_y * thick))
    add_box(mesh, f"{group}_TerraPanel", x0 + border_w, x1 - border_w, tya, tyb, 0.48, Z_STORIES_TOP, terra)

    # Crisp subtle vertical fluted ribs across the terracotta panel (catching grazing LA sun in ohe_01 & ohe_08!)
    if not simplified:
        rya, ryb = sorted((y_out - sign_y * 0.025, y_out - sign_y * 0.06))
        span = (x1 - border_w) - (x0 + border_w)
        n_ribs = max(6, round(span / 0.56))
        pitch = span / n_ribs
        for k in range(n_ribs):
            rx = x0 + border_w + (k + 0.5) * pitch
            add_box(mesh, f"{group}_TerraRib", rx - 0.14, rx + 0.14, rya, ryb, 0.52, Z_STORIES_TOP - 0.04, terra)


# ==============================================================================
# Build NE & SW 5-Story Precast White-Grid Wings + Rooftop Brick Penthouse
# ==============================================================================
def build_ne_5f_wing(mesh, slots: dict[str, int]):
    """Build the Hero NE 5-Story Precast White-Grid Wing (direct East eQuad hero + West courtyard face)."""
    precast = slots["OlinPrecastCream"]
    terra = slots["OlinTerracottaWall"]
    roof_light = slots["OlinRoofLight"]
    frame_mat = slots["OlinWindowFrame"]

    arch_depth = 1.12
    # 1. Solid inner structural core (strictly below Z_ROOF_DECK - 0.06 and inside parapets -> ZERO overlap!)
    add_box(mesh, "NE_CoreMain", NE_X0 + arch_depth + 0.14, NE_X1 - arch_depth - 0.14, NE_Y0 + 0.30, NE_Y1 - 0.30, 0.0, Z_ROOF_DECK - 0.06, precast)
    # West backing block in central-core junction zone (stops at Z_STORIES_TOP -> zero overlap with ParapetW!)
    add_box(mesh, "NE_CoreCoreJunction", NE_X0, NE_X0 + arch_depth + 0.14, NE_Y0 + 0.30, CORE_Y1 + 0.04, 0.0, Z_STORIES_TOP, precast)
    # Recessed dark backing wall directly behind East & West glass panes (strictly inside bay span & below 20.58!)
    add_box(mesh, "NE_GlassBackE", NE_X1 - arch_depth - 0.14, NE_X1 - arch_depth - 0.08, NE_BAY_Y0, NE_BAY_Y0 + 20 * BAY_W, Z_PLINTH_TOP, Z_STORIES_TOP - 0.02, frame_mat)
    add_box(mesh, "NE_GlassBackW", NE_X0 + arch_depth + 0.08, NE_X0 + arch_depth + 0.14, NE_BAY_Y0 + 5 * BAY_W, NE_BAY_Y0 + 20 * BAY_W, Z_PLINTH_TOP, Z_STORIES_TOP - 0.02, frame_mat)

    # Transition precast pier on West face between Core North edge (Y=4.48) and West arched Bay 5 (Y=5.66)
    add_box(mesh, "NE_WestTransitionPier", NE_X0, NE_X0 + arch_depth + 0.14, CORE_Y1 + 0.04, NE_BAY_Y0 + 5 * BAY_W, 0.0, Z_STORIES_TOP, precast)

    # 2. Recessed Concrete Base Plinths under East & West Arched Grids (inset 12 cm for crisp overhang shadow!)
    add_box(mesh, "NE_BasePlinthE", NE_X1 - arch_depth - 0.14, NE_X1 - 0.12, NE_BAY_Y0, NE_BAY_Y0 + 20 * BAY_W, 0.0, Z_PLINTH_TOP, precast)
    add_box(mesh, "NE_BasePlinthW", NE_X0 + 0.12, NE_X0 + arch_depth + 0.14, NE_BAY_Y0 + 5 * BAY_W, NE_BAY_Y0 + 20 * BAY_W, 0.0, Z_PLINTH_TOP, precast)

    # 3. East Hero Facade: 20 Bays x 5 Floors Sculpted Pereira Arched Precast Grid (directly fronting eQuad!)
    # Basis: u_axis = +Y, out_axis = +X (u x Z = +X right-handed!)
    for fl in range(5):
        zf = Z_PLINTH_TOP + fl * FLOOR_H
        for b in range(20):
            yb = NE_BAY_Y0 + b * BAY_W
            add_pereira_arched_bay(
                mesh, "NE_EastArchGrid",
                origin=Vector((NE_X1, yb, zf)),
                u_axis=Vector((0.0, 1.0, 0.0)),
                out_axis=Vector((1.0, 0.0, 0.0)),
                width=BAY_W,
                height=FLOOR_H,
                depth=arch_depth,
                bay_idx=b,
                floor_idx=fl,
                slots=slots,
                is_upper_rail=(fl >= 1),
                simplified=False,
                cap_sides=(fl == 0, False, False, False),
            )

    # 4. West Courtyard Facade: 15 Bays (b = 5..19) x 5 Floors Sculpted Pereira Arched Precast Grid
    # Basis: u_axis = -Y, out_axis = -X (u x Z = -X right-handed!)
    for fl in range(5):
        zf = Z_PLINTH_TOP + fl * FLOOR_H
        for b in range(5, 20):
            yb_start = NE_BAY_Y0 + (b + 1) * BAY_W
            add_pereira_arched_bay(
                mesh, "NE_WestArchGrid",
                origin=Vector((NE_X0, yb_start, zf)),
                u_axis=Vector((0.0, -1.0, 0.0)),
                out_axis=Vector((-1.0, 0.0, 0.0)),
                width=BAY_W,
                height=FLOOR_H,
                depth=arch_depth,
                bay_idx=b,
                floor_idx=fl,
                slots=slots,
                is_upper_rail=(fl >= 1),
                simplified=False,
                cap_sides=(fl == 0, False, False, False),
            )

    # 5. South & North 5-Story Warm Terracotta Vertically-Fluted End Walls (thick=0.285 exact match to NE_BAY_Y0!)
    add_terracotta_end_wall(mesh, "NE_SouthEnd", NE_X0, NE_X1, NE_Y0, -1.0, slots, thick=0.285, simplified=False)
    add_terracotta_end_wall(mesh, "NE_NorthEnd", NE_X0, NE_X1, NE_Y1, +1.0, slots, thick=0.285, simplified=False)

    # 6. Top Roof Parapet Fascia (Z = 20.60 -> 21.30), Coping Cap (21.30 -> 21.38) & Reflective Roof Membrane
    pw = 0.42
    # Perimeter parapet walls strictly sitting on Z_STORIES_TOP (20.60) -> ZERO coplanar faces!
    add_box(mesh, "NE_ParapetE", NE_X1 - pw, NE_X1, NE_Y0, NE_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "NE_ParapetW", NE_X0, NE_X0 + pw, NE_Y0, NE_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "NE_ParapetS", NE_X0 + pw, NE_X1 - pw, NE_Y0, NE_Y0 + pw, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "NE_ParapetN", NE_X0 + pw, NE_X1 - pw, NE_Y1 - pw, NE_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    # Continuous roof slab backing behind parapet down to roof deck
    add_box(mesh, "NE_RoofDeckSlab", NE_X0 + pw, NE_X1 - pw, NE_Y0 + pw, NE_Y1 - pw, Z_ROOF_DECK - 0.06, Z_ROOF_DECK, roof_light)
    # Overhanging crisp parapet coping cap (Z_PARAPET -> Z_PARAPET_CAP = 21.38 m)
    add_box(mesh, "NE_CopingE", NE_X1 - pw - 0.04, NE_X1 + 0.04, NE_Y0 - 0.04, NE_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "NE_CopingW", NE_X0 - 0.04, NE_X0 + pw + 0.04, NE_Y0 - 0.04, NE_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "NE_CopingS", NE_X0 + pw + 0.04, NE_X1 - pw - 0.04, NE_Y0 - 0.04, NE_Y0 + pw + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "NE_CopingN", NE_X0 + pw + 0.04, NE_X1 - pw - 0.04, NE_Y1 - pw - 0.04, NE_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)

    # 7. Rooftop Red-Brick Elevator Penthouse (clearly visible on eQuad skyline in ohe_02! Reaches exact LARIAC6 22.59 m!)
    px0, px1, py0, py1 = 10.30, 15.90, 11.20, 17.40
    add_box(mesh, "NE_PenthouseBody", px0, px1, py0, py1, Z_ROOF_DECK, Z_PENTHOUSE_TOP - 0.14, terra)
    # 4 perimeter coping rims + recessed reflective roof membrane inside (zero buried coplanar box!)
    cw_p = 0.24
    add_box(mesh, "NE_PenthouseCopingE", px1 - cw_p, px1 + 0.06, py0 - 0.06, py1 + 0.06, Z_PENTHOUSE_TOP - 0.14, Z_PENTHOUSE_TOP, precast)
    add_box(mesh, "NE_PenthouseCopingW", px0 - 0.06, px0 + cw_p, py0 - 0.06, py1 + 0.06, Z_PENTHOUSE_TOP - 0.14, Z_PENTHOUSE_TOP, precast)
    add_box(mesh, "NE_PenthouseCopingS", px0 + cw_p, px1 - cw_p, py0 - 0.06, py0 + cw_p, Z_PENTHOUSE_TOP - 0.14, Z_PENTHOUSE_TOP, precast)
    add_box(mesh, "NE_PenthouseCopingN", px0 + cw_p, px1 - cw_p, py1 - cw_p, py1 + 0.06, Z_PENTHOUSE_TOP - 0.14, Z_PENTHOUSE_TOP, precast)
    add_box(mesh, "NE_PenthouseRoof", px0 + cw_p, px1 - cw_p, py0 + cw_p, py1 - cw_p, Z_PENTHOUSE_TOP - 0.14, Z_PENTHOUSE_TOP - 0.06, roof_light)
    # Small louvered dark bronze mechanical vent on South side of penthouse
    add_box(mesh, "NE_PenthouseVent", 11.80, 14.40, py0 - 0.04, py0, Z_ROOF_DECK + 0.45, Z_PENTHOUSE_TOP - 0.40, frame_mat)


def build_sw_5f_wing(mesh, slots: dict[str, int]):
    """Build the SW 5-Story Precast White-Grid Wing + Hero Open 1F Pilotis Breezeway Main Entry (ohe_01!)."""
    precast = slots["OlinPrecastCream"]
    roof_light = slots["OlinRoofLight"]
    frame_mat = slots["OlinWindowFrame"]
    rail_metal = slots["OlinGuardrailMetal"]
    clear_glass = slots["OlinClearGlass"]
    deck_mat = slots["OlinConcreteDeck"]
    sign_mat = slots["OlinSignMetal"]
    foyer_wall = slots["OlinFoyerWall"]
    foyer_wood = slots["OlinFoyerWood"]
    sconce_glow = slots["OlinSconceGlow"]
    canopy_glow = slots["OlinCanopyGlow"]
    foyer_glow = slots["OlinFoyerCeilingGlow"]

    arch_depth = 1.12
    z_1f_top = Z_PLINTH_TOP + FLOOR_H  # 4.44 m (exact base of 2F arched bays)
    port_y0 = SW_BAY_Y0 + 10 * BAY_W   # -15.490 m
    port_y1 = SW_BAY_Y0 + 16 * BAY_W   #  -3.940 m

    # 1. Solid inner structural core (strictly below Z_ROOF_DECK - 0.06 & cleanly carved for deep 1F walnut foyer!)
    add_box(mesh, "SW_CoreMainUpper", SW_X0 + arch_depth + 0.14, SW_X1 - arch_depth - 0.14, SW_Y0 + 0.40, SW_Y1 - 0.40, z_1f_top, Z_ROOF_DECK - 0.06, precast)
    add_box(mesh, "SW_CoreMain1F_S", SW_X0 + arch_depth + 0.14, SW_X1 - arch_depth - 0.14, SW_Y0 + 0.40, port_y0, 0.0, z_1f_top, precast)
    # Recessed 1F backing core west of the deep walnut foyer (X = -12.60) + North core flush at port_y1 (-3.94)
    add_box(mesh, "SW_CoreMain1F_Back", SW_X0 + arch_depth + 0.14, -12.60, port_y0, SW_Y1 - 0.40, 0.0, z_1f_top, precast)
    add_box(mesh, "SW_CoreMain1F_North", -12.60, SW_X1 - arch_depth - 0.14, port_y1, SW_Y1 - 0.40, 0.0, z_1f_top, precast)
    # East backing block in central-core junction zone (stops at Z_STORIES_TOP -> zero overlap with ParapetE!)
    add_box(mesh, "SW_CoreJunction", SW_X1 - arch_depth - 0.14, SW_X1, CORE_Y0 - 0.04, SW_Y1 - 0.40, 0.0, Z_STORIES_TOP, precast)
    # Dark backing planes behind East & West glazing (stop at Z_STORIES_TOP - 0.02!)
    add_box(mesh, "SW_GlassBackE_Up", SW_X1 - arch_depth - 0.14, SW_X1 - arch_depth - 0.08, SW_BAY_Y0, port_y1, z_1f_top, Z_STORIES_TOP - 0.02, frame_mat)
    add_box(mesh, "SW_GlassBackE_1F", SW_X1 - arch_depth - 0.14, SW_X1 - arch_depth - 0.08, SW_BAY_Y0, port_y0, Z_PLINTH_TOP, z_1f_top, frame_mat)
    add_box(mesh, "SW_GlassBackW", SW_X0 + arch_depth + 0.08, SW_X0 + arch_depth + 0.14, SW_BAY_Y0, SW_BAY_Y0 + 20 * BAY_W, Z_PLINTH_TOP, Z_STORIES_TOP - 0.02, frame_mat)

    # Short transition pier on East face between Bay 15 end (-3.94) and Core South edge (-3.84)
    add_box(mesh, "SW_EastTransPier", SW_X1 - arch_depth - 0.14, SW_X1, port_y1, CORE_Y0 - 0.04, 0.0, Z_STORIES_TOP, precast)

    # 2. Recessed Concrete Base Plinths
    add_box(mesh, "SW_BasePlinthE", SW_X1 - arch_depth - 0.14, SW_X1 - 0.12, SW_BAY_Y0, port_y0, 0.0, Z_PLINTH_TOP, precast)
    add_box(mesh, "SW_BasePlinthW", SW_X0 + 0.12, SW_X0 + arch_depth + 0.14, SW_BAY_Y0, SW_BAY_Y0 + 20 * BAY_W, 0.0, Z_PLINTH_TOP, precast)

    # 3. East Courtyard-Facing Hero Facade (directly seen straight ahead down Open East Bridge in ohe_01!)
    for fl in range(5):
        zf = Z_PLINTH_TOP + fl * FLOOR_H
        for b in range(16):
            if fl == 0 and b >= 10:
                continue  # Ground floor open pilotis breezeway & main entry lobby built below (matches ohe_01!)
            yb = SW_BAY_Y0 + b * BAY_W
            add_pereira_arched_bay(
                mesh, "SW_EastArchGrid",
                origin=Vector((SW_X1, yb, zf)),
                u_axis=Vector((0.0, 1.0, 0.0)),
                out_axis=Vector((1.0, 0.0, 0.0)),
                width=BAY_W,
                height=FLOOR_H,
                depth=arch_depth,
                bay_idx=b,
                floor_idx=fl,
                slots=slots,
                is_upper_rail=(fl >= 1),
                simplified=False,
                cap_sides=(fl == 0, False, False, False),
            )

    # ------------------------------------------------------------------
    # 3b. HERO SW 5F WING 1F OPEN PILOTIS BREEZEWAY & RECESSED MAIN LOBBY (ohe_01 center!)
    # ------------------------------------------------------------------
    # Spans Bays 10..15 (Y in [-15.49, -3.94], width 11.55 m) directly beneath the SW 2F-5F arched precast grid!
    # Continuous Z = 0.64 m floor seamlessly meets the open sunlit central courtyard deck at X = -7.25 m.
    cy = E_BRIDGE_CY
    x_soffit_front = SW_X1 + 0.20   # -7.05 m (crisp 20 cm cantilevered modernist brow beneath 2F arches!)
    x_sf = -9.75                    # Recessed dark-bronze glazed storefront (2.70 m sheltered depth under soffit!)
    x_foyer_back = -12.60           # Deep back wall of warm mid-century walnut interior foyer (2.75 m deep!)

    # Elevated structural footing & broom-finish concrete breezeway / lobby floor (Z = 0.00 -> 0.64 m)
    add_box(mesh, "SW_BreezeFooting", x_foyer_back, SW_X1, port_y0, port_y1, 0.0, Z_LOBBY_FLOOR - 0.10, precast)
    add_box(mesh, "SW_BreezeFloor", x_foyer_back, SW_X1, port_y0, port_y1, Z_LOBBY_FLOOR - 0.10, Z_LOBBY_FLOOR, deck_mat)

    # Bold horizontal cream precast soffit & cantilevered 2F spandrel fascia (Z = 3.88 -> 4.44 m, ohe_01!)
    add_box(mesh, "SW_BreezeSoffit", x_foyer_back, x_soffit_front, port_y0, port_y1, Z_BREEZE_SOFFIT, z_1f_top, precast)

    # 6 crisp recessed soffit downlights in 2 parallel architectural rows under the open pilotis porch (OlinCanopyGlow)
    for gx in (-8.95, -7.85):
        for gy in (-12.40, -9.40, -6.40):
            add_box(mesh, "SW_BreezeFixtureTrim", gx - 0.20, gx + 0.20, gy - 0.20, gy + 0.20, Z_BREEZE_SOFFIT - 0.03, Z_BREEZE_SOFFIT, frame_mat)
            add_box(mesh, "SW_BreezeCanopyGlow", gx - 0.15, gx + 0.15, gy - 0.15, gy + 0.15, Z_BREEZE_SOFFIT - 0.05, Z_BREEZE_SOFFIT - 0.03, canopy_glow)

    # Flanking open concrete pilotis end piers (ZERO center column blocking the walkway -> exact match to ohe_01!)
    # South pilotis pier seals Bay 9 (+Y edge at -15.49) & aligns flush with open courtyard South edge (-14.48)!
    add_box(mesh, "SW_BreezePierS", x_sf, SW_X1, port_y0, E_COURT_Y0, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT, precast)
    # Freestanding sculptural North corner pilotis pier (leaves North glazed recess open toward bike racks & glass core!)
    add_box(mesh, "SW_BreezePierN", SW_X1 - 0.60, SW_X1, -4.54, port_y1, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT, precast)
    # Flanking architectural dark-bronze bulkhead sconces on East faces of both pilotis piers (facing +X down bridge!)
    for sy_sc in (-14.98, -4.24):
        add_box(mesh, "SW_BreezeSconceHood", SW_X1, SW_X1 + 0.14, sy_sc - 0.15, sy_sc + 0.15, 2.40, 2.74, frame_mat)
        add_box(mesh, "SW_BreezeSconceGlow", SW_X1 + 0.12, SW_X1 + 0.17, sy_sc - 0.11, sy_sc + 0.11, 2.44, 2.70, sconce_glow)

    # Recessed Dark-Bronze Aluminum Glazed Entrance Storefront & Double Doors (X = -9.75, Y in [-14.48, -4.02])
    sf_y0, sf_y1 = E_COURT_Y0, port_y1 - 0.08  # -14.48 -> -4.02 (10.46 m wide glazed entry wall!)
    door_y0, door_y1 = cy - 1.38, cy + 1.38    # -10.78 -> -8.02 (2.76 m wide central double doors on bridge axis!)
    z_door_top = Z_LOBBY_FLOOR + 2.34          # 2.98 m

    add_box(mesh, "SW_SF_Head", x_sf - 0.05, x_sf + 0.06, sf_y0, sf_y1, Z_BREEZE_SOFFIT - 0.10, Z_BREEZE_SOFFIT, frame_mat)
    # North return side frame closing the 8 cm reveal to SW_EastTransPier
    add_box(mesh, "SW_SF_NorthJamb", x_sf - 0.05, x_sf + 0.06, sf_y1, port_y1, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT, frame_mat)
    mull_specs = [
        (sf_y0 + 0.05, 0.05, Z_BREEZE_SOFFIT - 0.10),
        (sf_y0 + 1.24, 0.032, Z_BREEZE_SOFFIT - 0.10),
        (sf_y0 + 2.46, 0.032, Z_BREEZE_SOFFIT - 0.10),
        (door_y0, 0.055, Z_BREEZE_SOFFIT - 0.10),
        (cy, 0.036, z_door_top - 0.05),
        (door_y1, 0.055, Z_BREEZE_SOFFIT - 0.10),
        (sf_y1 - 2.66, 0.032, Z_BREEZE_SOFFIT - 0.10),
        (sf_y1 - 1.34, 0.032, Z_BREEZE_SOFFIT - 0.10),
        (sf_y1 - 0.05, 0.05, Z_BREEZE_SOFFIT - 0.10),
    ]
    for ym, hw, z_top in mull_specs:
        add_box(mesh, "SW_SF_Mullion", x_sf - 0.05, x_sf + 0.06, ym - hw, ym + hw, Z_LOBBY_FLOOR, z_top, frame_mat)
    full_mulls = [(ym, hw) for ym, hw, zt in mull_specs if zt > z_door_top]
    for (y_a, hw_a), (y_b, hw_b) in zip(full_mulls, full_mulls[1:]):
        ya_c, yb_c = y_a + hw_a, y_b - hw_b
        add_box(mesh, "SW_SF_Transom", x_sf - 0.03, x_sf + 0.04, ya_c, yb_c, z_door_top - 0.05, z_door_top + 0.07, frame_mat)
        if not (y_a >= door_y0 - 0.01 and y_b <= door_y1 + 0.01):
            add_box(mesh, "SW_SF_Sill", x_sf - 0.03, x_sf + 0.04, ya_c, yb_c, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + 0.12, frame_mat)

    # Double glazed aluminum door leaves (kick plates, stiles, top rails, push bars & brushed aluminum pulls!)
    for d0, d1, h_sign in ((door_y0 + 0.055, cy - 0.036, -1), (cy + 0.036, door_y1 - 0.055, +1)):
        add_box(mesh, "SW_Door_Kick", x_sf - 0.03, x_sf + 0.04, d0, d1, Z_LOBBY_FLOOR + 0.02, Z_LOBBY_FLOOR + 0.28, frame_mat)
        add_box(mesh, "SW_Door_StileL", x_sf - 0.03, x_sf + 0.04, d0, d0 + 0.09, Z_LOBBY_FLOOR + 0.28, z_door_top - 0.12, frame_mat)
        add_box(mesh, "SW_Door_StileR", x_sf - 0.03, x_sf + 0.04, d1 - 0.09, d1, Z_LOBBY_FLOOR + 0.28, z_door_top - 0.12, frame_mat)
        add_box(mesh, "SW_Door_TopRail", x_sf - 0.03, x_sf + 0.04, d0, d1, z_door_top - 0.12, z_door_top - 0.05, frame_mat)
        add_box(mesh, "SW_Door_PushBar", x_sf + 0.03, x_sf + 0.08, d0 + 0.10, d1 - 0.10, Z_LOBBY_FLOOR + 0.96, Z_LOBBY_FLOOR + 1.03, rail_metal)
        hy = cy + h_sign * 0.16
        tube(
            mesh, "SW_Door_PullHandle",
            [(x_sf + 0.10, hy, Z_LOBBY_FLOOR + 0.86, 0.015), (x_sf + 0.10, hy, Z_LOBBY_FLOOR + 1.24, 0.015)],
            rail_metal, sides=8,
        )

    # SINGLE-SHEET OUTWARD-FACING (+X) TRANSLUCENT GLASS QUAD (OlinClearGlass -> split_translucency -> M_Arch_GlassClean!)
    # Strictly ONE plane at X = -9.82 (7 cm behind storefront mullions -> ZERO 6-sided glass box, ZERO overlap!)
    x_cg = x_sf - 0.07  # -9.82 m
    add_quad_uv(
        mesh, "SW_LobbyClearGlass",
        (x_cg, sf_y0 + 0.05, Z_LOBBY_FLOOR + 0.10), (x_cg, sf_y1 - 0.05, Z_LOBBY_FLOOR + 0.10),
        (x_cg, sf_y1 - 0.05, Z_BREEZE_SOFFIT - 0.08), (x_cg, sf_y0 + 0.05, Z_BREEZE_SOFFIT - 0.08),
        [(0.0, 0.0), (sf_y1 - sf_y0 - 0.10, 0.0), (sf_y1 - sf_y0 - 0.10, Z_BREEZE_SOFFIT - Z_LOBBY_FLOOR - 0.18), (0.0, Z_BREEZE_SOFFIT - Z_LOBBY_FLOOR - 0.18)],
        clear_glass,
    )

    # Real 3D Visible Warm Mid-Century Interior Entrance Foyer (X in [-12.60, -9.86], visible straight down bridge!)
    fx0, fx1 = x_foyer_back, x_cg - 0.04  # -12.60 -> -9.86 (2.74 m deep!)
    fy0, fy1 = sf_y0, sf_y1               # -14.48 -> -4.02
    add_box(mesh, "SW_FoyerCeiling", fx0, fx1, fy0, fy1, Z_BREEZE_SOFFIT - 0.08, Z_BREEZE_SOFFIT, foyer_wall)
    add_box(mesh, "SW_FoyerWallS", fx0, fx1, port_y0, fy0, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT, foyer_wall)
    add_box(mesh, "SW_FoyerWallN", fx0, fx1, fy1, port_y1, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT, foyer_wall)
    add_box(mesh, "SW_FoyerBackWall", fx0, fx0 + 0.24, fy0, fy1, Z_LOBBY_FLOOR, Z_BREEZE_SOFFIT - 0.08, foyer_wall)
    # Warm mid-century American walnut feature paneling & 23 vertical architectural wood slats on back lobby wall
    add_box(mesh, "SW_FoyerWoodPanel", fx0 + 0.24, fx0 + 0.30, cy - 3.80, cy + 3.80, Z_LOBBY_FLOOR + 0.10, Z_BREEZE_SOFFIT - 0.22, foyer_wood)
    for k in range(-11, 12):
        sy = cy + k * 0.33
        add_box(mesh, "SW_FoyerWoodSlat", fx0 + 0.30, fx0 + 0.35, sy - 0.035, sy + 0.035, Z_LOBBY_FLOOR + 0.12, Z_BREEZE_SOFFIT - 0.24, foyer_wood)
    # Framed recessed Viterbi academic directory display case centered on back walnut wall (crisp architectural depth!)
    dy0, dy1 = cy - 1.32, cy + 1.32
    dz0, dz1 = Z_LOBBY_FLOOR + 1.14, Z_LOBBY_FLOOR + 2.38
    add_box(mesh, "SW_FoyerDirBack", fx0 + 0.35, fx0 + 0.38, dy0 + 0.06, dy1 - 0.06, dz0 + 0.06, dz1 - 0.06, foyer_wall)
    # 4 perimeter dark-bronze frame bars (disjoint -> zero overlap!)
    add_box(mesh, "SW_FoyerDirFrameB", fx0 + 0.35, fx0 + 0.42, dy0, dy1, dz0, dz0 + 0.06, frame_mat)
    add_box(mesh, "SW_FoyerDirFrameT", fx0 + 0.35, fx0 + 0.42, dy0, dy1, dz1 - 0.06, dz1, frame_mat)
    add_box(mesh, "SW_FoyerDirFrameL", fx0 + 0.35, fx0 + 0.42, dy0, dy0 + 0.06, dz0 + 0.06, dz1 - 0.06, frame_mat)
    add_box(mesh, "SW_FoyerDirFrameR", fx0 + 0.35, fx0 + 0.42, dy1 - 0.06, dy1, dz0 + 0.06, dz1 - 0.06, frame_mat)
    # Bronze header plaque + subtle column divider strip inside the directory case
    add_box(mesh, "SW_FoyerDirHeader", fx0 + 0.38, fx0 + 0.41, dy0 + 0.10, dy1 - 0.10, dz1 - 0.24, dz1 - 0.09, sign_mat)
    add_box(mesh, "SW_FoyerDirRule", fx0 + 0.38, fx0 + 0.40, cy - 0.015, cy + 0.015, dz0 + 0.10, dz1 - 0.28, frame_mat)
    # 4 crisp recessed warm interior linear ceiling light troffers (OlinFoyerCeilingGlow!)
    for ty in (-13.00, -10.60, -8.20, -5.80):
        add_box(mesh, "SW_FoyerTroffer", -11.65, -10.65, ty - 0.32, ty + 0.32, Z_BREEZE_SOFFIT - 0.13, Z_BREEZE_SOFFIT - 0.08, foyer_glow)

    # 4. West McClintock-Facing Facade: 20 Bays x 5 Floors (clean simplified Pereira grid per "只做看得到的")
    for fl in range(5):
        zf = Z_PLINTH_TOP + fl * FLOOR_H
        for b in range(20):
            yb_start = SW_BAY_Y0 + (b + 1) * BAY_W
            add_pereira_arched_bay(
                mesh, "SW_WestArchGrid",
                origin=Vector((SW_X0, yb_start, zf)),
                u_axis=Vector((0.0, -1.0, 0.0)),
                out_axis=Vector((-1.0, 0.0, 0.0)),
                width=BAY_W,
                height=FLOOR_H,
                depth=arch_depth,
                bay_idx=b,
                floor_idx=fl,
                slots=slots,
                is_upper_rail=(fl >= 1),
                simplified=True,
                cap_sides=(fl == 0, False, False, False),
            )

    # 5. North & South 5-Story Terracotta End Walls (thick=0.38 exact match to SW_BAY_Y0!)
    add_terracotta_end_wall(mesh, "SW_NorthEnd", SW_X0, SW_X1, SW_Y1, +1.0, slots, thick=0.38, simplified=False)
    add_terracotta_end_wall(mesh, "SW_SouthEnd", SW_X0, SW_X1, SW_Y0, -1.0, slots, thick=0.38, simplified=True)

    # 6. Top Roof Parapet, Coping Cap (21.38 m) & Reflective Roof Membrane
    pw = 0.42
    add_box(mesh, "SW_ParapetE", SW_X1 - pw, SW_X1, SW_Y0, SW_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "SW_ParapetW", SW_X0, SW_X0 + pw, SW_Y0, SW_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "SW_ParapetS", SW_X0 + pw, SW_X1 - pw, SW_Y0, SW_Y0 + pw, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "SW_ParapetN", SW_X0 + pw, SW_X1 - pw, SW_Y1 - pw, SW_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "SW_RoofDeckSlab", SW_X0 + pw, SW_X1 - pw, SW_Y0 + pw, SW_Y1 - pw, Z_ROOF_DECK - 0.06, Z_ROOF_DECK, roof_light)
    add_box(mesh, "SW_CopingE", SW_X1 - pw - 0.04, SW_X1 + 0.04, SW_Y0 - 0.04, SW_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "SW_CopingW", SW_X0 - 0.04, SW_X0 + pw + 0.04, SW_Y0 - 0.04, SW_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "SW_CopingS", SW_X0 + pw + 0.04, SW_X1 - pw - 0.04, SW_Y0 - 0.04, SW_Y0 + pw + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "SW_CopingN", SW_X0 + pw + 0.04, SW_X1 - pw - 0.04, SW_Y1 - pw - 0.04, SW_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)


# ==============================================================================
# Central 5-Story Glazed Stair / Elevator Link Core (ohe_08 & ohe_03!)
# ==============================================================================
def build_central_core_link(mesh, slots: dict[str, int]):
    """Build the recessed 5-story aluminum-and-glass stair/elevator link joining NE and SW wings."""
    precast = slots["OlinPrecastCream"]
    frame_mat = slots["OlinWindowFrame"]
    glass_mat = slots["OlinWindowGlass"]
    roof_light = slots["OlinRoofLight"]

    # Recessed solid interior core spine (strictly below Z_ROOF_DECK - 0.06 -> ZERO overlap with Core_RoofDeck!)
    add_box(mesh, "Core_InnerSpine", CORE_X0, CORE_X1, CORE_Y0 + 0.45, CORE_Y1 - 0.45, 0.0, Z_ROOF_DECK - 0.06, precast)

    # Top roof parapet & reflective roof deck matching the 5-story wings (Z = 20.60 -> 21.38 m)
    add_box(mesh, "Core_ParapetS", CORE_X0, CORE_X1, CORE_Y0, CORE_Y0 + 0.42, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "Core_ParapetN", CORE_X0, CORE_X1, CORE_Y1 - 0.42, CORE_Y1, Z_STORIES_TOP, Z_PARAPET, precast)
    add_box(mesh, "Core_CopingS", CORE_X0, CORE_X1, CORE_Y0 - 0.04, CORE_Y0 + 0.46, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "Core_CopingN", CORE_X0, CORE_X1, CORE_Y1 - 0.46, CORE_Y1 + 0.04, Z_PARAPET, Z_PARAPET_CAP, precast)
    add_box(mesh, "Core_RoofDeck", CORE_X0 + 0.02, CORE_X1 - 0.02, CORE_Y0 + 0.42, CORE_Y1 - 0.42, Z_ROOF_DECK - 0.06, Z_ROOF_DECK, roof_light)

    # South (-Y, directly visible beside NE terracotta wall in ohe_08!) & North (+Y) 5-story curtain walls
    span_x = CORE_X1 - CORE_X0
    n_bays = 8
    pitch_x = span_x / n_bays

    for side in ("south", "north"):
        is_south = (side == "south")
        y_face = CORE_Y0 if is_south else CORE_Y1
        sign = -1.0 if is_south else 1.0
        y_glass = y_face - sign * 0.14
        my0, my1 = sorted((y_face - sign * 0.12, y_face + sign * 0.03))
        sy0, sy1 = sorted((y_face - sign * 0.10, y_face - sign * 0.01))

        # Ground base sill plinth (Z = 0 -> 0.40 m)
        py0, py1 = sorted((y_face - sign * 0.45, y_face - sign * 0.06))
        add_box(mesh, f"Core_Plinth_{side}", CORE_X0, CORE_X1, py0, py1, 0.0, Z_PLINTH_TOP, precast)

        # Full-height vertical extruded aluminum curtain wall fins (ohe_08!)
        for k in range(n_bays + 1):
            xm = CORE_X0 + k * pitch_x
            hw = 0.055 if k in (0, n_bays) else 0.042
            xa = max(CORE_X0, xm - hw)
            xb = min(CORE_X1, xm + hw)
            add_box(mesh, f"Core_VertFin_{side}", xa, xb, my0, my1, Z_PLINTH_TOP, Z_STORIES_TOP, frame_mat)

        # Floor-by-floor horizontal spandrel bands + intermediate transoms (strictly BETWEEN vertical fins -> ZERO overlap!)
        for fl in range(5):
            zf0 = Z_PLINTH_TOP + fl * FLOOR_H
            zf1 = zf0 + FLOOR_H
            zt = zf0 + FLOOR_H * 0.68
            for b in range(n_bays):
                hw_l = 0.055 if b == 0 else 0.042
                hw_r = 0.055 if b == n_bays - 1 else 0.042
                bx0 = CORE_X0 + b * pitch_x + hw_l
                bx1 = CORE_X0 + (b + 1) * pitch_x - hw_r
                add_box(mesh, f"Core_FloorBand_{side}", bx0, bx1, sy0, sy1, zf0, zf0 + 0.34, frame_mat)
                add_box(mesh, f"Core_Transom_{side}", bx0, bx1, sy0, sy1, zt - 0.022, zt + 0.022, frame_mat)
                u0 = b * BAY_W + 0.04
                u1 = (b + 1) * BAY_W - 0.04
                v0 = fl * FLOOR_H + 0.34
                v1 = (fl + 1) * FLOOR_H
                if is_south:
                    add_quad_uv(
                        mesh, f"Core_Glass_{side}",
                        (bx0, y_glass, zf0 + 0.34), (bx1, y_glass, zf0 + 0.34),
                        (bx1, y_glass, zf1), (bx0, y_glass, zf1),
                        [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                        glass_mat,
                    )
                else:
                    add_quad_uv(
                        mesh, f"Core_Glass_{side}",
                        (bx1, y_glass, zf0 + 0.34), (bx0, y_glass, zf0 + 0.34),
                        (bx0, y_glass, zf1), (bx1, y_glass, zf1),
                        [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                        glass_mat,
                    )


# ==============================================================================
# Twin 1-Story Deep Red-Brick Auditorium Wings (SE OHE 122/136 & NW Symmetric Twin)
# ==============================================================================
def build_1f_brick_wings(mesh, slots: dict[str, int]):
    """Build SE 1F Brick Auditorium (hero fronting SW eQuad & East bridge) + NW 1F Brick Wing + N/S Connectors."""
    precast = slots["OlinPrecastCream"]
    brick = slots["OlinDarkBrick"]
    frame_mat = slots["OlinWindowFrame"]
    glass_mat = slots["OlinWindowGlass"]
    roof_terra = slots["OlinRoofTerracotta"]
    sign_mat = slots["OlinSignMetal"]
    sign_gold = slots["OlinSignGold"]
    deck_mat = slots["OlinConcreteDeck"]
    sconce_glow = slots["OlinSconceGlow"]

    # ------------------------------------------------------------------
    # 1. SE 1-STORY DARK RED-BRICK AUDITORIUM WING (Z = 0.00 -> 5.90 m)
    # ------------------------------------------------------------------
    # Recessed cream concrete foundation plinth (inset 10 cm, cleanly split around SE side exit portal!)
    add_box(mesh, "SE_PlinthCore", SE_X0 + 0.10, SE_X1 - 0.45, SE_Y0 + 0.10, SE_Y1 - 0.10, 0.0, Z_LOW_PLINTH, precast)
    add_box(mesh, "SE_PlinthEast_N", SE_X1 - 0.45, SE_X1 - 0.10, -33.40, SE_Y1 - 0.10, 0.0, Z_LOW_PLINTH, precast)
    add_box(mesh, "SE_PlinthEast_S", SE_X1 - 0.45, SE_X1 - 0.10, SE_Y0 + 0.10, -35.80, 0.0, Z_LOW_PLINTH, precast)

    # Main solid deep dark red-brown brick mass (recessed 0.85 m along North glazed gallery zone)
    # Split cleanly around East side exit portal (Y in [-35.80, -33.40], X in [19.95, 20.38]) so zero coplanar faces!
    add_box(mesh, "SE_BrickCore", SE_X0, SE_X1 - 0.45, SE_Y0, SE_Y1 - 0.85, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    # East wall segments flanking SE side exit door
    add_box(mesh, "SE_BrickEast_N", SE_X1 - 0.45, SE_X1, -33.40, SE_Y1 - 0.85, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    add_box(mesh, "SE_BrickEast_S", SE_X1 - 0.45, SE_X1, SE_Y0, -35.80, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    add_box(mesh, "SE_BrickEast_Head", SE_X1 - 0.45, SE_X1, -35.80, -33.40, 2.86, Z_LOW_BRICK_TOP, brick)

    # SE East brick wall (SE_X1 = 20.38) is 100% flush, unbroken warm red-brown running-bond brick (verified in Oct 20, 2026 SNC_3104 & SNC_3459-cr -> ZERO pilasters!)
    # Subtle rhythmic vertical brick pilasters on South Bloom Walk elevation only
    for px in (1.2, 5.0, 8.8, 12.6, 16.4):
        add_box(mesh, "SE_SouthBrickPilaster", px - 0.18, px + 0.18, SE_Y0 - 0.04, SE_Y0, Z_LOW_PLINTH + 0.02, Z_LOW_BRICK_TOP - 0.02, brick)

    # Recessed Glazed Side Exit Door Portal near SE East corner (Y in [-35.80, -33.40], strictly disjoint from plinth!)
    add_box(mesh, "SE_SideExitPad", SE_X1 - 0.45, SE_X1 + 0.25, -35.80, -33.40, 0.0, 0.10, deck_mat)
    add_box(mesh, "SE_SideExitFrame", SE_X1 - 0.44, SE_X1 - 0.34, -35.80, -35.72, 0.10, 2.86, frame_mat)
    add_box(mesh, "SE_SideExitFrame", SE_X1 - 0.44, SE_X1 - 0.34, -33.48, -33.40, 0.10, 2.86, frame_mat)
    add_box(mesh, "SE_SideExitFrame", SE_X1 - 0.44, SE_X1 - 0.34, -35.72, -33.48, 2.76, 2.86, frame_mat)
    add_box(mesh, "SE_SideExitCenter", SE_X1 - 0.42, SE_X1 - 0.34, -34.64, -34.56, 0.10, 2.76, frame_mat)
    add_box(mesh, "SE_SideExitBar", SE_X1 - 0.41, SE_X1 - 0.35, -35.72, -33.48, 1.02, 1.12, frame_mat)
    add_quad_uv(
        mesh, "SE_SideExitGlass",
        (SE_X1 - 0.43, -35.72, 0.16), (SE_X1 - 0.43, -33.48, 0.16),
        (SE_X1 - 0.43, -33.48, 2.76), (SE_X1 - 0.43, -35.72, 2.76),
        [(0.0, 0.0), (1.925, 0.0), (1.925, 2.60), (0.0, 2.60)],
        glass_mat,
    )
    # Compact architectural bulkhead sconce above SE side exit
    add_box(mesh, "SE_SideSconceHood", SE_X1, SE_X1 + 0.14, -34.76, -34.44, 3.04, 3.30, frame_mat)
    add_box(mesh, "SE_SideSconceGlow", SE_X1 + 0.12, SE_X1 + 0.16, -34.72, -34.48, 3.08, 3.26, sconce_glow)

    # Official Oct 20, 2026 3D beveled champagne-gold classical serif signage on SE East brick wall (SNC_3459-cr & USC-Stevens-homepage-slider-image!)
    # Facing +X toward eQuad: reading left-to-right runs South (-Y) -> North (+Y), balanced across the 18.85 m solid brick span (Y in [-33.40, -14.55]).
    # Georgia cap height is ~0.69 * curve.size: size=1.12/1.02/0.40 yields ~0.77 m / 0.70 m / 0.28 m real cap heights (~11 / 10 / 4 brick courses!).
    # Pin-mounted 1.8 cm proud of SE_X1 = 20.38 with 5.5 cm relief depth; `S` of `School` aligns STRICTLY under `S` of `Stevens`!
    x_sign = SE_X1 + 0.018
    y_school_right = SE_Y1 - 3.60  # -18.15 m (balanced ~3.6 m from NE corner and ~4.3 m from SE exit door)
    y_s_left, _, _, _ = add_3d_text(
        mesh, "SE_EastSign_School", "School of Computing and Artificial Intelligence", FONT_SERIF_REG,
        size=0.400, extrude=0.052, bevel=0.0030, slot=sign_gold,
        face_dir="+X", origin_xyz=(x_sign, y_school_right, 2.66),
        align_x="LEFT", letter_spacing=1.01, resolution_u=2, ink_anchor_u="RIGHT",
    )
    add_3d_text(
        mesh, "SE_EastSign_Stevens", "Stevens", FONT_SERIF_REG,
        size=1.020, extrude=0.058, bevel=0.0052, slot=sign_gold,
        face_dir="+X", origin_xyz=(x_sign, y_s_left, 3.16),
        align_x="LEFT", letter_spacing=1.00, resolution_u=3, ink_anchor_u="LEFT",
    )
    add_3d_text(
        mesh, "SE_EastSign_USC", "USC", FONT_SERIF_BOLD,
        size=1.120, extrude=0.058, bevel=0.0052, slot=sign_gold,
        face_dir="+X", origin_xyz=(x_sign, y_s_left - 0.18, 3.16),
        align_x="LEFT", letter_spacing=0.98, resolution_u=3, ink_anchor_u="RIGHT",
    )

    # North Bridge-Facing Facade of SE 1F Auditorium (Y = -14.55, HERO CLOSE-UP in ohe_01 & ohe_09!)
    # East corner brick wrap (X in [19.65, 20.38])
    add_box(mesh, "SE_NorthCornerE", 19.65, SE_X1, SE_Y1 - 0.85, SE_Y1, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    # West brick pier flanking East canopy & West courtyard wall (X in [-2.33, 10.025])
    add_box(mesh, "SE_NorthBrickW", SE_X0, 10.025, SE_Y1 - 0.85, SE_Y1, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)

    # Continuous 5-Bay Glazed Auditorium Gallery Window Ribbon (X in [10.025, 19.65] = 5 * 1.925 m = 9.625 m!)
    gx0, gx1 = 10.025, 19.650
    z_sill, z_head = 0.88, 0.88 + FLOOR_H  # 0.88 -> 4.92 m (EXACT FLOOR_H = 4.04 m for M_Arch_InteriorRoomGrid!)
    # Cream concrete knee wall sill (strictly above Z_LOW_PLINTH -> zero overlap with SE_PlinthCore!) + upper soffit
    add_box(mesh, "SE_GallerySill", gx0, gx1, SE_Y1 - 0.85, SE_Y1 - 0.10, Z_LOW_PLINTH, z_sill, precast)
    add_box(mesh, "SE_GallerySoffit", gx0, gx1, SE_Y1 - 0.85, SE_Y1, z_head, Z_LOW_BRICK_TOP, precast)
    # Dark bronze window framing + 5 primary mullions + 5 intermediate slim muntins + upper transom
    add_box(mesh, "SE_GalleryFrameBot", gx0, gx1, SE_Y1 - 0.34, SE_Y1 - 0.22, z_sill, z_sill + 0.06, frame_mat)
    add_box(mesh, "SE_GalleryFrameTop", gx0, gx1, SE_Y1 - 0.34, SE_Y1 - 0.22, z_head - 0.06, z_head, frame_mat)
    add_box(mesh, "SE_GalleryTransom", gx0, gx1, SE_Y1 - 0.32, SE_Y1 - 0.24, 3.84, 3.92, frame_mat)
    for k in range(11):
        xm = gx0 + k * (BAY_W * 0.5)
        hw = 0.042 if (k % 2 == 0) else 0.022
        add_box(mesh, "SE_GalleryMullion", xm - hw, xm + hw, SE_Y1 - 0.34, SE_Y1 - 0.20, z_sill + 0.06, z_head - 0.06, frame_mat)
    # Explicit grid-aligned OlinWindowGlass quads facing +Y toward the East concrete ramp bridge!
    y_gg = SE_Y1 - 0.36
    for b in range(5):
        bx0 = gx0 + b * BAY_W
        bx1 = bx0 + BAY_W
        add_quad_uv(
            mesh, "SE_GalleryGlass",
            (bx1, y_gg, z_sill + 0.06), (bx0, y_gg, z_sill + 0.06),
            (bx0, y_gg, z_head - 0.06), (bx1, y_gg, z_head - 0.06),
            [(b * BAY_W, 0.06), ((b + 1) * BAY_W, 0.06), ((b + 1) * BAY_W, FLOOR_H - 0.06), (b * BAY_W, FLOOR_H - 0.06)],
            glass_mat,
        )

    # Crisp Overhanging Cream-White Precast Roof Fascia & Coping Cornice (Z = 5.32 -> 5.90 m, ohe_01 & ohe_09!)
    ov = 0.08
    fw_l = 0.42
    # Perimeter fascia walls (Z = 5.32 -> 5.82)
    add_box(mesh, "SE_FasciaE", SE_X1 + ov - fw_l, SE_X1 + ov, SE_Y0 - ov, SE_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "SE_FasciaW", SE_X0 - ov, SE_X0 - ov + fw_l, SE_Y0 - ov, SE_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "SE_FasciaS", SE_X0 - ov + fw_l, SE_X1 + ov - fw_l, SE_Y0 - ov, SE_Y0 - ov + fw_l, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "SE_FasciaN", SE_X0 - ov + fw_l, SE_X1 + ov - fw_l, SE_Y1 + ov - fw_l, SE_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    # Crisp stepped top coping cap (Z = 5.82 -> 5.90 m exact!)
    add_box(mesh, "SE_CopingE", SE_X1 + ov - fw_l - 0.03, SE_X1 + ov + 0.03, SE_Y0 - ov - 0.03, SE_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "SE_CopingW", SE_X0 - ov - 0.03, SE_X0 - ov + fw_l + 0.03, SE_Y0 - ov - 0.03, SE_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "SE_CopingS", SE_X0 - ov + fw_l + 0.03, SE_X1 + ov - fw_l - 0.03, SE_Y0 - ov - 0.03, SE_Y0 - ov + fw_l + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "SE_CopingN", SE_X0 - ov + fw_l + 0.03, SE_X1 + ov - fw_l - 0.03, SE_Y1 + ov - fw_l - 0.03, SE_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    # Recessed terracotta/rust-red gravel flat roof membrane (visible from elevated eQuad angles!)
    add_box(mesh, "SE_RoofMembrane", SE_X0 - ov + fw_l, SE_X1 + ov - fw_l, SE_Y0 - ov + fw_l, SE_Y1 + ov - fw_l, Z_LOW_ROOF_DECK - 0.08, Z_LOW_ROOF_DECK, roof_terra)

    # ------------------------------------------------------------------
    # 2. NW 1-STORY DARK RED-BRICK WING (180-deg symmetric twin, ohe_03 & ohe_04!)
    # ------------------------------------------------------------------
    add_box(mesh, "NW_Plinth", NW_X0 + 0.10, NW_X1 - 0.10, NW_Y0 + 0.10, NW_Y1 - 0.10, 0.0, Z_LOW_PLINTH, precast)
    add_box(mesh, "NW_BrickCore", NW_X0, NW_X1, NW_Y0 + 0.85, NW_Y1, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    # South courtyard-facing wall along West entry bridge (X in [-20.78, -9.0] brick + glazed gallery [-9.0, 3.36])
    add_box(mesh, "NW_SouthBrickW", NW_X0, -19.80, NW_Y0, NW_Y0 + 0.85, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    add_box(mesh, "NW_SouthBrickE", -10.175, NW_X1, NW_Y0, NW_Y0 + 0.85, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
    # Glazed gallery window strip facing South courtyard/bridge (5 bays * 1.925 m = 9.625 m)
    wgx0, wgx1 = -19.80, -10.175
    add_box(mesh, "NW_GallerySill", wgx0, wgx1, NW_Y0 + 0.10, NW_Y0 + 0.85, Z_LOW_PLINTH, z_sill, precast)
    add_box(mesh, "NW_GallerySoffit", wgx0, wgx1, NW_Y0, NW_Y0 + 0.85, z_head, Z_LOW_BRICK_TOP, precast)
    for k in range(6):
        xm = wgx0 + k * BAY_W
        add_box(mesh, "NW_GalleryMullion", xm - 0.04, xm + 0.04, NW_Y0 + 0.20, NW_Y0 + 0.34, z_sill, z_head, frame_mat)
    y_wgg = NW_Y0 + 0.36
    for b in range(5):
        bx0 = wgx0 + b * BAY_W
        bx1 = bx0 + BAY_W
        add_quad_uv(
            mesh, "NW_GalleryGlass",
            (bx0, y_wgg, z_sill), (bx1, y_wgg, z_sill),
            (bx1, y_wgg, z_head), (bx0, y_wgg, z_head),
            [(b * BAY_W, 0.0), ((b + 1) * BAY_W, 0.0), ((b + 1) * BAY_W, FLOOR_H), (b * BAY_W, FLOOR_H)],
            glass_mat,
        )
    # West McClintock Ave dark-bronze 3D "OLIN HALL OF ENGINEERING" signage (ohe_03 & ohe_04!)
    add_3d_text(
        mesh, "NW_WestBrickSign", "OLIN HALL OF ENGINEERING", FONT_SANS_BOLD,
        size=0.36, extrude=0.04, bevel=0.004, slot=sign_mat,
        face_dir="-X", origin_xyz=(NW_X0 - 0.015, 24.50, 3.82),
        align_x="CENTER", letter_spacing=1.14, resolution_u=2,
    )
    # NW roof fascia, coping & rust-red gravel roof membrane
    add_box(mesh, "NW_FasciaE", NW_X1 + ov - fw_l, NW_X1 + ov, NW_Y0 - ov, NW_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "NW_FasciaW", NW_X0 - ov, NW_X0 - ov + fw_l, NW_Y0 - ov, NW_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "NW_FasciaS", NW_X0 - ov + fw_l, NW_X1 + ov - fw_l, NW_Y0 - ov, NW_Y0 - ov + fw_l, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "NW_FasciaN", NW_X0 - ov + fw_l, NW_X1 + ov - fw_l, NW_Y1 + ov - fw_l, NW_Y1 + ov, Z_LOW_BRICK_TOP, Z_LOW_FASCIA_TOP, precast)
    add_box(mesh, "NW_CopingE", NW_X1 + ov - fw_l - 0.03, NW_X1 + ov + 0.03, NW_Y0 - ov - 0.03, NW_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "NW_CopingW", NW_X0 - ov - 0.03, NW_X0 - ov + fw_l + 0.03, NW_Y0 - ov - 0.03, NW_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "NW_CopingS", NW_X0 - ov + fw_l + 0.03, NW_X1 + ov - fw_l - 0.03, NW_Y0 - ov - 0.03, NW_Y0 - ov + fw_l + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "NW_CopingN", NW_X0 - ov + fw_l + 0.03, NW_X1 + ov - fw_l - 0.03, NW_Y1 + ov - fw_l - 0.03, NW_Y1 + ov + 0.03, Z_LOW_FASCIA_TOP, Z_LOW_COPING_TOP, precast)
    add_box(mesh, "NW_RoofMembrane", NW_X0 - ov + fw_l, NW_X1 + ov - fw_l, NW_Y0 - ov + fw_l, NW_Y1 + ov - fw_l, Z_LOW_ROOF_DECK - 0.08, Z_LOW_ROOF_DECK, roof_terra)

    # ------------------------------------------------------------------
    # 3. TWIN 1-STORY END CONNECTORS (OSM vertices 0-1-2 & 10-11-12, 2 cm clear of neighbors & copings!)
    # ------------------------------------------------------------------
    for cname, cx0, cx1, cy0, cy1 in (
        ("ConnNorth", 3.49, 7.84, 29.02, 32.05),
        ("ConnSouth", -7.21, -2.46, -32.71, -29.69),
    ):
        add_box(mesh, f"{cname}_Plinth", cx0, cx1, cy0 + 0.08, cy1 - 0.08, 0.0, Z_LOW_PLINTH, precast)
        add_box(mesh, f"{cname}_Brick", cx0, cx1, cy0, cy1, Z_LOW_PLINTH, Z_LOW_BRICK_TOP, brick)
        add_box(mesh, f"{cname}_Fascia", cx0, cx1, cy0 - 0.06, cy1 + 0.06, Z_LOW_BRICK_TOP, Z_LOW_COPING_TOP, precast)


# ==============================================================================
# Hero Open-Sky Sculptural Concrete ADA Ramp Bridge, Sunlit Central Courtyard & Sunken Gardens
# ==============================================================================
def build_east_entry_portal_and_ramp(mesh, slots: dict[str, int]):
    """Build the 100% open-sky East ADA ramp bridge -> open sunlit central courtyard deck -> sunken gardens (ohe_01/08/09!)."""
    precast = slots["OlinPrecastCream"]
    frame_mat = slots["OlinWindowFrame"]
    rail_metal = slots["OlinGuardrailMetal"]
    bay_rail_dark = slots["OlinBayRailDark"]
    deck_mat = slots["OlinConcreteDeck"]
    soil_mat = slots["OlinPlanterSoil"]
    sconce_glow = slots["OlinSconceGlow"]

    cy = E_BRIDGE_CY         # -9.40 m
    x_court0 = E_COURT_X0    # -7.25 m (meets SW 5F wing 1F open pilotis breezeway floor seamlessly!)
    x_court1 = E_COURT_X1    # -1.80 m (bridge widens into sunlit open central courtyard landing!)
    cy0 = E_COURT_Y0         # -14.48 m (7 cm clear of SE_Y1 = -14.55)
    cy1 = E_COURT_Y1         #  -3.92 m (12 cm clear of CORE_Y0 = -3.80)
    x_bend = 11.60           # Top crest of East ADA ramp slope (Z = 0.64 m)
    x_foot = 20.38           # Bottom of ADA slope (flush with SE brick front plane!)
    x_lip = 20.54            # Smooth feather onto eQuad plaza!
    w_half = 1.70            # Clear walkway width 3.40 m (Y in [-11.10, -7.70])
    pw_half = 0.15           # Parapet cheek wall thickness 0.30 m each side -> outer Y in [-11.40, -7.40]
    par_h_top = 0.74         # Top of cream concrete cheek parapet above deck (Z = 1.38 m on level span)
    slot_h = 0.24            # Height of Pereira's iconic rhythmic pierced drainage/light slots

    def deck_z(x: float) -> float:
        if x <= x_bend:
            return Z_LOBBY_FLOOR
        t = max(0.0, min(1.0, (x - x_bend) / (x_foot - x_bend)))
        return Z_LOBBY_FLOOR * (1.0 - t) + 0.04 * t

    def deck_bot_z(x: float) -> float:
        if x <= x_bend:
            return Z_LOBBY_FLOOR - 0.28
        t = max(0.0, min(1.0, (x - x_bend) / (x_foot - x_bend)))
        return (Z_LOBBY_FLOOR - 0.28) * (1.0 - t)

    # ------------------------------------------------------------------
    # 1. OPEN-AIR SUNLIT CENTRAL COURTYARD LANDING DECK (X in [-7.25, -1.80], Z = 0.64 m)
    # ------------------------------------------------------------------
    # Floating broom-finish concrete terrace slab (Z = 0.36 -> 0.64 m) over inset concrete base skirt (Z = 0.00 -> 0.36 m)
    add_box(mesh, "EastCourtDeck", x_court0, x_court1, cy0, cy1, Z_LOBBY_FLOOR - 0.28, Z_LOBBY_FLOOR, deck_mat)
    add_box(mesh, "EastCourtSkirt", x_court0 + 0.12, x_court1 - 0.18, cy0 + 0.18, cy1 - 0.08, 0.0, Z_LOBBY_FLOOR - 0.28, precast)
    # Crisp flush closure curb along North junction to Central 5F Core (strictly 1 cm south of Core_VertFin at -3.83!)
    add_box(mesh, "EastCourtCoreTrim", x_court0 + 0.04, x_court1, cy1, CORE_Y0 - 0.04, 0.0, Z_LOBBY_FLOOR, precast)

    # 90-degree East return pierced concrete parapets at X in [-2.10, -1.80] (ohe_01 center: where student sits!)
    # South return parapet (Y in [-14.48, -11.10])
    add_box(mesh, "EastCourtReturnBeamS", x_court1 - 0.30, x_court1, cy0, cy - w_half, Z_LOBBY_FLOOR + slot_h, Z_LOBBY_FLOOR + par_h_top, precast)
    for wy0, wy1 in ((cy0, cy0 + 0.30), (-13.05, -12.75), (cy - w_half - 0.30, cy - w_half)):
        add_box(mesh, "EastCourtReturnWebS", x_court1 - 0.30, x_court1, wy0, wy1, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + slot_h, precast)
    # North return parapet (Y in [-7.70, -3.92])
    add_box(mesh, "EastCourtReturnBeamN", x_court1 - 0.30, x_court1, cy + w_half, cy1, Z_LOBBY_FLOOR + slot_h, Z_LOBBY_FLOOR + par_h_top, precast)
    for wy0, wy1 in ((cy + w_half, cy + w_half + 0.30), (-5.96, -5.66), (cy1 - 0.30, cy1)):
        add_box(mesh, "EastCourtReturnWebN", x_court1 - 0.30, x_court1, wy0, wy1, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + slot_h, precast)

    # South open drop-off edge curb + sleek tubular stainless safety guardrail overlooking South inner garden courtyard (ohe_01 left!)
    guard_x0, guard_x1 = x_court0 + 0.04, x_court1 - 0.32
    add_box(mesh, "EastCourtSouthCurb", guard_x0, guard_x1, cy0, cy0 + 0.22, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + 0.14, precast)
    gy_rail = cy0 + 0.11
    for rz in (Z_LOBBY_FLOOR + 0.42, Z_LOBBY_FLOOR + 0.72, Z_LOBBY_FLOOR + 1.02):
        tube(mesh, "EastCourtGuardRail", [(guard_x0 + 0.04, gy_rail, rz, 0.020), (guard_x1 - 0.02, gy_rail, rz, 0.020)], rail_metal, sides=8)
    for k in range(5):
        gx_post = guard_x0 + 0.12 + (guard_x1 - guard_x0 - 0.24) * (k / 4.0)
        tube(mesh, "EastCourtGuardPost", [(gx_post, gy_rail, Z_LOBBY_FLOOR + 0.14, 0.016), (gx_post, gy_rail, Z_LOBBY_FLOOR + 1.02, 0.016)], rail_metal, sides=6)

    # Sleek modern inverted-U bike rack alcove tucked cleanly on North courtyard terrace (ohe_01 center-right!)
    # Strictly North of Y = -6.05 -> leaves central 3.40 m bridge promenade 100% unobstructed!
    add_box(mesh, "EastCourtBikeBaseW", -6.10, -2.65, -5.85, -5.73, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + 0.03, bay_rail_dark)
    add_box(mesh, "EastCourtBikeBaseE", -6.10, -2.65, -4.65, -4.53, Z_LOBBY_FLOOR, Z_LOBBY_FLOOR + 0.03, bay_rail_dark)
    for k in range(6):
        bx = -5.85 + k * 0.59
        r_bk = 0.020
        zb0 = Z_LOBBY_FLOOR + 0.03
        zb1 = Z_LOBBY_FLOOR + 0.76
        tube(
            mesh, "EastCourtBikeHoop",
            [
                (bx, -5.79, zb0, r_bk),
                (bx, -5.79, zb1 - 0.14, r_bk),
                (bx, -5.62, zb1, r_bk),
                (bx, -4.76, zb1, r_bk),
                (bx, -4.59, zb1 - 0.14, r_bk),
                (bx, -4.59, zb0, r_bk),
            ],
            bay_rail_dark, sides=8,
        )

    # ------------------------------------------------------------------
    # 2. CONTINUOUS OPEN-SKY SCULPTURAL CONCRETE ADA RAMP BRIDGE (X = -1.80 -> 20.54 m!)
    # ------------------------------------------------------------------
    # Level open-air bridge span (X = -1.80 -> 11.60, Z = 0.64 m) + sloped ADA ramp (11.60 -> 20.38) + threshold lip (20.54)
    add_box(mesh, "EastBridgeDeckLevel", x_court1, x_bend, cy - w_half, cy + w_half, Z_LOBBY_FLOOR - 0.28, Z_LOBBY_FLOOR, deck_mat)
    add_sloped_prism_x(
        mesh, "EastBridgeDeckSlope",
        x_bend, x_foot, cy - w_half, cy + w_half,
        Z_LOBBY_FLOOR - 0.28, Z_LOBBY_FLOOR,
        0.00, 0.04,
        deck_mat,
    )
    add_sloped_prism_x(
        mesh, "EastBridgeThreshold",
        x_foot, x_lip, cy - w_half, cy + w_half,
        0.00, 0.04,
        0.00, 0.004,
        deck_mat,
    )

    # Recessed structural concrete support piers underneath the open-air bridge (strictly below deck underside!)
    for px in (0.60, 4.20, 7.80, 11.20):
        add_box(mesh, "EastBridgePier", px - 0.22, px + 0.22, cy - w_half + 0.25, cy + w_half - 0.25, 0.10, Z_LOBBY_FLOOR - 0.28, precast)
    for px in (14.40, 17.20):
        z_bot_pier = 0.10 if px < 16.0 else 0.01
        z_top_pier = max(z_bot_pier + 0.04, deck_bot_z(px + 0.22) - 0.005)
        add_box(mesh, "EastBridgePier", px - 0.22, px + 0.22, cy - w_half + 0.25, cy + w_half - 0.25, z_bot_pier, z_top_pier, precast)

    # Sculptural Cream Concrete Low Parapet Cheek Walls with Rhythmic Pierced Light/Drainage Slots (ohe_01 & ohe_08!)
    for side_s in (-1, 1):
        py_in = cy + side_s * w_half
        py_out = cy + side_s * (w_half + 2 * pw_half)
        pya, pyb = sorted((py_in, py_out))

        # Level open-air upper parapet beam (X = -1.80 -> 11.60)
        add_box(mesh, "EastParapetBeamLevel", x_court1, x_bend, pya, pyb, Z_LOBBY_FLOOR + slot_h, Z_LOBBY_FLOOR + par_h_top, precast)
        # Sloped upper parapet beam (X = 11.60 -> 20.38)
        add_sloped_prism_x(
            mesh, "EastParapetBeamSlope",
            x_bend, x_foot, pya, pyb,
            Z_LOBBY_FLOOR + slot_h, Z_LOBBY_FLOOR + par_h_top,
            0.04 + slot_h, 0.04 + par_h_top,
            precast,
        )
        # Sculptural angled end prow nose at East foot (ohe_08 & ohe_09!)
        add_sloped_prism_x(
            mesh, "EastParapetEndProw",
            x_foot, x_foot + 0.26, pya, pyb,
            0.00, 0.04 + par_h_top,
            0.00, 0.62,
            precast,
        )
        # Warm architectural sconce accent inset on East ramp entry end prow
        add_box(mesh, "EastRampEndSconceHood", x_foot + 0.26, x_foot + 0.30, pya + 0.06, pyb - 0.06, 0.24, 0.44, frame_mat)
        add_box(mesh, "EastRampEndSconceGlow", x_foot + 0.29, x_foot + 0.32, pya + 0.08, pyb - 0.08, 0.27, 0.41, sconce_glow)

        # Rhythmic concrete support web blocks along entire 22.18 m open bridge (Pereira pierced slot rhythm!)
        n_webs = 12
        for k in range(n_webs + 1):
            wx = x_court1 + (x_foot - x_court1) * (k / n_webs)
            wx0 = max(x_court1, wx - 0.16)
            wx1 = min(x_foot, wx + 0.16)
            z0 = deck_z(wx0)
            z1 = deck_z(wx1)
            add_sloped_prism_x(
                mesh, "EastParapetWeb",
                wx0, wx1, pya, pyb,
                max(0.0, deck_bot_z(wx0)), z0 + slot_h,
                max(0.0, deck_bot_z(wx1)), z1 + slot_h,
                precast,
            )

        # Brushed-Aluminum Tubular ADA Handrails + L-Shaped Side Mounting Brackets (ohe_01 & ohe_08!)
        # Stops cleanly with an ADA loop at X = 1.60 so the West courtyard corner cheek wall stays clean & sit-friendly (ohe_01!)
        x_rail_w = 1.60
        ry_rail = cy + side_s * (w_half - 0.09)
        ry_wall = cy + side_s * w_half
        h_rail = 0.90
        r_pipe = 0.022
        pts_rail = [
            (x_rail_w + 0.08, ry_rail, Z_LOBBY_FLOOR + 0.38, r_pipe),
            (x_rail_w, ry_rail, Z_LOBBY_FLOOR + 0.46, r_pipe),
            (x_rail_w, ry_rail, Z_LOBBY_FLOOR + h_rail - 0.08, r_pipe),
            (x_rail_w + 0.08, ry_rail, Z_LOBBY_FLOOR + h_rail, r_pipe),
            (x_bend, ry_rail, Z_LOBBY_FLOOR + h_rail, r_pipe),
            (x_foot + 0.12, ry_rail, 0.04 + h_rail, r_pipe),
            (x_foot + 0.22, ry_rail, 0.04 + h_rail - 0.08, r_pipe),
            (x_foot + 0.22, ry_rail, 0.04 + 0.44, r_pipe),
            (x_foot + 0.12, ry_rail, 0.04 + 0.38, r_pipe),
            (x_bend, ry_rail, Z_LOBBY_FLOOR + 0.38, r_pipe),
            (x_rail_w + 0.08, ry_rail, Z_LOBBY_FLOOR + 0.38, r_pipe),
        ]
        tube(mesh, "EastADARail", pts_rail, rail_metal, sides=10)

        # 11 iconic silver L-shaped wall mounting brackets bolting rail into inner cream concrete parapet face
        for k in range(11):
            bx = x_rail_w + 0.55 + (x_foot - x_rail_w - 0.85) * (k / 10.0)
            bz_top = deck_z(bx) + h_rail
            bz_mount = deck_z(bx) + 0.56
            tube(
                mesh, "EastADABracket",
                [
                    (bx, ry_rail, bz_top - 0.01, 0.012),
                    (bx, ry_rail, bz_mount, 0.012),
                    (bx, ry_wall + side_s * 0.02, bz_mount, 0.012),
                ],
                rail_metal, sides=6,
            )

    # ------------------------------------------------------------------
    # 3. OPEN-SKY SUNKEN LANDSCAPED GARDEN TROUGHS & SOUTH INNER COURTYARD (ZERO DARK PIT!)
    # ------------------------------------------------------------------
    # Strictly >= 4 cm above Z = 0.00 -> ZERO Z-fighting with blk_equad ground!
    tx0, tx1 = x_court1 + 0.02, 20.15  # -1.78 -> 20.15 (21.93 m continuous sunken garden flanking the bridge!)

    # South sunken garden trough (between SE auditorium North face Y=-14.55 & Bridge South parapet Y=-11.40)
    sy0, sy1 = -14.45, -11.44
    add_box(mesh, "EastGardenCurbS", tx0, tx1, sy0, sy0 + 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbS", tx0, tx1, sy1 - 0.16, sy1, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbS", tx0, tx0 + 0.16, sy0 + 0.16, sy1 - 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbS", tx1 - 0.16, tx1, sy0 + 0.16, sy1 - 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenSoilS", tx0 + 0.16, tx1 - 0.16, sy0 + 0.16, sy1 - 0.16, 0.04, 0.16, soil_mat)
    # Crisp architectural planter divider curbs & 3 cylindrical precast concrete planter drums (ohe_08 & ohe_09!)
    for dx in (5.20, 12.80):
        add_box(mesh, "EastGardenDividerS", dx - 0.08, dx + 0.08, sy0 + 0.16, sy1 - 0.16, 0.16, 0.22, precast)
    for px_p in (3.20, 9.80, 16.40):
        add_cyl_planter(mesh, "EastGardenDrumS", px_p, -12.55, 0.46, 0.37, 0.16, 0.84, precast, soil_mat, sides=18)

    # North sunken garden trough (between Bridge North parapet Y=-7.40 & NE terracotta wall Y=-4.25 / Core Y=-3.80)
    ny0, ny1 = -7.36, -4.35
    add_box(mesh, "EastGardenCurbN", tx0, tx1, ny0, ny0 + 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbN", 7.86, tx1, ny1 - 0.16, ny1, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbN", tx0, tx0 + 0.16, ny0 + 0.16, ny1, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbN", tx1 - 0.16, tx1, ny0 + 0.16, ny1 - 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenSoilN_E", 7.86, tx1 - 0.16, ny0 + 0.16, ny1 - 0.16, 0.04, 0.16, soil_mat)
    # Recessed North-West garden alcove extending cleanly to the Central 5F Core glass curtain wall (Y = -3.86!)
    ny_core = CORE_Y0 - 0.06  # -3.86 m (3 cm strictly south of Core_VertFin at -3.83!)
    add_box(mesh, "EastGardenCurbNW", tx0, 7.86, ny_core - 0.16, ny_core, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbNW", tx0, tx0 + 0.16, ny1, ny_core - 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenCurbNW", 7.70, 7.86, ny1 - 0.16, ny_core - 0.16, 0.0, 0.22, precast)
    add_box(mesh, "EastGardenSoilN_W", tx0 + 0.16, 7.70, ny0 + 0.16, ny_core - 0.16, 0.04, 0.16, soil_mat)
    add_box(mesh, "EastGardenSoilN_Join", 7.70, 7.86, ny0 + 0.16, ny1 - 0.16, 0.04, 0.16, soil_mat)
    for dx in (4.80, 12.80):
        dy_top = ny_core - 0.16 if dx < 7.70 else ny1 - 0.16
        add_box(mesh, "EastGardenDividerN", dx - 0.08, dx + 0.08, ny0 + 0.16, dy_top, 0.16, 0.22, precast)
    for px_p in (2.80, 10.60):
        add_cyl_planter(mesh, "EastGardenDrumN", px_p, -6.10, 0.46, 0.37, 0.16, 0.84, precast, soil_mat, sides=18)

    # Under-bridge sunken dark pebble/mulch floor (strictly below deck bottom & disjoint from piers -> zero dark void!)
    add_box(mesh, "EastBridgeUnderFloor", tx0, 16.20, cy - w_half + 0.02, cy + w_half - 0.02, 0.04, 0.10, soil_mat)

    # South Inner Landscaped Garden Courtyard (OSM way/140790304: between SW 5F wing & SE 1F brick auditorium!)
    scx0, scx1 = -7.12, -2.42
    scy0, scy1 = -29.58, -14.56
    # Perimeter cream concrete retaining curbs
    add_box(mesh, "SouthInnerCurbW", scx0, scx0 + 0.18, scy0, scy1, 0.0, 0.22, precast)
    add_box(mesh, "SouthInnerCurbE", scx1 - 0.18, scx1, scy0, scy1, 0.0, 0.22, precast)
    add_box(mesh, "SouthInnerCurbS", scx0 + 0.18, scx1 - 0.18, scy0, scy0 + 0.18, 0.0, 0.22, precast)
    add_box(mesh, "SouthInnerCurbN", scx0 + 0.18, scx1 - 0.18, scy1 - 0.18, scy1, 0.0, 0.22, precast)
    # Clean central broom-finish concrete garden walk + flanking dark landscaped planting beds
    add_box(mesh, "SouthInnerWalk", -5.40, -4.14, scy0 + 0.18, scy1 - 0.18, 0.04, 0.14, deck_mat)
    add_box(mesh, "SouthInnerBedW", scx0 + 0.18, -5.40, scy0 + 0.18, scy1 - 0.18, 0.04, 0.16, soil_mat)
    add_box(mesh, "SouthInnerBedE", -4.14, scx1 - 0.18, scy0 + 0.18, scy1 - 0.18, 0.04, 0.16, soil_mat)


# ==============================================================================
# West McClintock Entry Canopy (`3650`) & Sculptural Step Bridge (ohe_03 & ohe_04!)
# ==============================================================================
def build_west_entry_bridge(mesh, slots: dict[str, int]):
    """Build the simplified authentic West McClintock `3650` canopy & sculptural concrete step bridge."""
    precast = slots["OlinPrecastCream"]
    frame_mat = slots["OlinWindowFrame"]
    rail_metal = slots["OlinGuardrailMetal"]
    clear_glass = slots["OlinClearGlass"]
    deck_mat = slots["OlinConcreteDeck"]
    sign_mat = slots["OlinSignMetal"]
    canopy_glow = slots["OlinCanopyGlow"]

    wx0, wx1 = W_CANOPY_X0, W_CANOPY_X1
    wy0, wy1 = W_CANOPY_Y0, W_CANOPY_Y1
    wcy = 9.06

    # Covered West entry canopy (X in [-8.94, -4.74], Y in [4.16, 13.96], Z = 3.96 -> 4.68 m)
    add_box(mesh, "WestCanopyRoof", wx0, wx1, wy0, wy1, Z_CANOPY_BOT, Z_CANOPY_TOP, precast)
    add_box(mesh, "WestCanopyDeck", wx0, wx1, wy0, wy1, 0.0, Z_LOBBY_FLOOR, deck_mat)
    for py0, py1 in ((wy0 + 0.18, wy0 + 0.56), (wy1 - 0.56, wy1 - 0.18)):
        add_box(mesh, "WestCanopyCol", wx0 + 0.14, wx0 + 0.52, py0, py1, Z_LOBBY_FLOOR, Z_CANOPY_BOT, precast)
    for gy in (6.40, 9.06, 11.70):
        add_box(mesh, "WestCanopyGlow", wx0 + 0.85, wx0 + 1.25, gy - 0.18, gy + 0.18, Z_CANOPY_BOT - 0.05, Z_CANOPY_BOT, canopy_glow)

    # Iconic "3650" bronze address lettering centered on West canopy fascia (ohe_03 & ohe_04!)
    add_3d_text(
        mesh, "WestCanopy3650", "3650", FONT_SANS_BOLD,
        size=0.30, extrude=0.035, bevel=0.004, slot=sign_mat,
        face_dir="-X", origin_xyz=(wx0 - 0.015, wcy, Z_CANOPY_BOT + 0.20),
        align_x="CENTER", letter_spacing=1.10, resolution_u=2,
    )

    # Recessed West glazed lobby wall + single-sheet outward (-X) OlinClearGlass
    x_wsf = wx0 + 1.85
    add_box(mesh, "WestSF_Frame", x_wsf - 0.05, x_wsf + 0.05, wy0 + 0.30, wy1 - 0.30, Z_CANOPY_BOT - 0.10, Z_CANOPY_BOT, frame_mat)
    for ky in (wy0 + 0.35, wcy - 1.35, wcy, wcy + 1.35, wy1 - 0.35):
        add_box(mesh, "WestSF_Mullion", x_wsf - 0.05, x_wsf + 0.05, ky - 0.04, ky + 0.04, Z_LOBBY_FLOOR, Z_CANOPY_BOT - 0.10, frame_mat)
    add_quad_uv(
        mesh, "WestLobbyClearGlass",
        (x_wsf + 0.07, wy1 - 0.35, Z_LOBBY_FLOOR + 0.08), (x_wsf + 0.07, wy0 + 0.35, Z_LOBBY_FLOOR + 0.08),
        (x_wsf + 0.07, wy0 + 0.35, Z_CANOPY_BOT - 0.10), (x_wsf + 0.07, wy1 - 0.35, Z_CANOPY_BOT - 0.10),
        [(0.0, 0.0), (wy1 - wy0 - 0.70, 0.0), (wy1 - wy0 - 0.70, Z_CANOPY_BOT - Z_LOBBY_FLOOR - 0.18), (0.0, Z_CANOPY_BOT - Z_LOBBY_FLOOR - 0.18)],
        clear_glass,
    )

    # Level concrete bridge from West canopy out to stairs (-19.80 -> -8.94) + 8 sculptural concrete steps (-22.30 -> -19.80)
    bw_h = 1.65
    add_box(mesh, "WestBridgeDeck", -19.80, wx0, wcy - bw_h, wcy + bw_h, Z_LOBBY_FLOOR - 0.28, Z_LOBBY_FLOOR, deck_mat)
    for px in (-18.0, -14.2, -10.8):
        add_box(mesh, "WestBridgePier", px - 0.22, px + 0.22, wcy - bw_h + 0.25, wcy + bw_h - 0.25, 0.0, Z_LOBBY_FLOOR - 0.28, precast)
    n_steps = 8
    step_run = 2.50 / n_steps
    step_rise = Z_LOBBY_FLOOR / n_steps
    for s in range(n_steps):
        xs0 = -19.80 - (s + 1) * step_run
        xs1 = -19.80 - s * step_run
        zs_top = Z_LOBBY_FLOOR - s * step_rise
        add_box(mesh, "WestBridgeSteps", xs0, xs1, wcy - bw_h, wcy + bw_h, 0.0, zs_top, deck_mat)

    # Sculptural cream concrete cheek parapets + brushed aluminum tubular handrails (ohe_03 & ohe_04!)
    for side_s in (-1, 1):
        pya, pyb = sorted((wcy + side_s * bw_h, wcy + side_s * (bw_h + 0.30)))
        add_box(mesh, "WestParapetLevel", -19.80, wx0, pya, pyb, Z_LOBBY_FLOOR - 0.16, Z_LOBBY_FLOOR + 0.74, precast)
        add_sloped_prism_x(
            mesh, "WestParapetSlope",
            -22.35, -19.80, pya, pyb,
            0.00, 0.68,
            Z_LOBBY_FLOOR - 0.16, Z_LOBBY_FLOOR + 0.74,
            precast,
        )
        ry = (pya + pyb) * 0.5
        tube(
            mesh, "WestStairRail",
            [(-22.25, ry, 0.96, 0.022), (-19.80, ry, Z_LOBBY_FLOOR + 1.02, 0.022), (wx0 - 0.04, ry, Z_LOBBY_FLOOR + 1.02, 0.022)],
            rail_metal, sides=8,
        )
        for rx, rz_bot, rz_top in ((-22.10, 0.65, 0.96), (-19.85, Z_LOBBY_FLOOR + 0.72, Z_LOBBY_FLOOR + 1.02), (-14.50, Z_LOBBY_FLOOR + 0.72, Z_LOBBY_FLOOR + 1.02), (-9.20, Z_LOBBY_FLOOR + 0.72, Z_LOBBY_FLOOR + 1.02)):
            tube(mesh, "WestStairRailPost", [(rx, ry, rz_bot, 0.016), (rx, ry, rz_top, 0.016)], rail_metal, sides=6)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_ne_5f_wing(mesh, slots)
    build_sw_5f_wing(mesh, slots)
    build_central_core_link(mesh, slots)
    build_1f_brick_wings(mesh, slots)
    build_east_entry_portal_and_ramp(mesh, slots)
    build_west_entry_bridge(mesh, slots)
