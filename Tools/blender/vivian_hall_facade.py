"""High-precision landmark builder for Robert E. Vivian Hall of Engineering (VHE, William Pereira 1966).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_vivian_hall/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid grounded at z = 0):
    +X : ESE toward Watt Way (compass 117.924 deg) -> East 20x7 Precast Facade & Watt Way Entry
    -X : WNW toward Epstein Family Engineering Plaza (eQuad) -> West HERO 20x7 Facade & Breezeway
    +Y : NNE toward Biegler Hall / Downey Way (compass 27.924 deg) -> North Brick Core & Podium Wing
    -Y : SSW toward Neely / Loker Hall (compass 207.924 deg) -> South Brick Core & Podium Wing + SW Annex

Photo, Blueprint & LiDAR basis:
    - LA County LARIAC6 (2020) BLD_ID 474287829794: peak 124.31 ft = 37.89 m (top of flue white caps)
    - USC CE 04-01 Appendix A1 (1966 William L. Pereira drawings Fig. A1.1.3-A1.1.7):
      25'-0" (7.62 m) open ground breezeway, 7 upper stories x 12'-6" (3.81 m) to 112'-6" (34.29 m),
      twin end brick towers to 122'-0" (37.19 m), 20 bays x 5'-0" (1.528 m actual OSM fit)
    - OSM way/406923953 footprint + 9 visually verified photos in E:/USCViterbiData/refs/equad/buildings/vivian_hall/
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy
from mathutils import Vector

from facade_elements import slots_of
from make_street_furniture import box, loft_faces, pillar, tube


# ==============================================================================
# Dimension Constants (local metres, aligned to OSM way/406923953 & CE 04-01)
# ==============================================================================
# Central 20-bay precast brise-soleil tower bounds
X_TOWER_W = -8.42          # Outer nose of West (eQuad) 20x7 precast screen
X_TOWER_E = 8.90           # Outer nose of East (Watt Way) 20x7 precast screen
X_TOWER_C = 0.24           # Exact E-W symmetry axis of tower & breezeway
SCREEN_DEPTH = 1.08        # Deep Pereira precast brise-soleil projection (m)
X_CORE_WALL_W = X_TOWER_W + SCREEN_DEPTH   # -7.34 m (solid structural core behind West windows)
X_CORE_WALL_E = X_TOWER_E - SCREEN_DEPTH   # +7.82 m (solid structural core behind East windows)

Y_SCREEN_S = -12.23        # South end of 20-bay precast screen
Y_SCREEN_N = 18.33         # North end of 20-bay precast screen
Y_TOWER_C = 3.05           # Exact N-S symmetry axis of tower & breezeway
NUM_BAYS = 20
BAY_W = (Y_SCREEN_N - Y_SCREEN_S) / NUM_BAYS  # 1.5280 m (5'-0.15" Pereira module)

# Vertical datum (exact CE 04-01 + LARIAC6 37.89 m)
Z_GROUND = 0.00
Z_DECK = 0.60              # Elevated breezeway deck (4 broad steps x 0.15 m)
Z_SOFFIT = 7.02            # Bottom of coffered breezeway transfer beams
Z_CEIL_COFFER = 7.12       # Recessed coffer ceiling plane inside breezeway
Z_FLOOR_2 = 7.62           # 25'-0" top of breezeway transfer beam / base of 20x7 screen
NUM_FLOORS = 7             # 2F..8F (7 visible rows of white precast brise-soleil)
FLOOR_H = 3.81             # 12'-6" exact story-to-story height
Z_SCREEN_TOP = Z_FLOOR_2 + NUM_FLOORS * FLOOR_H  # 34.29 m (112'-6")
Z_SKYBEAM_BOT = 36.15      # Open sky slot Z = 34.29 -> 36.15 m (1.86 m clear!)
Z_SKYBEAM_TOP = 36.68
Z_TOWER_BRICK_TOP = 36.93  # Top of twin brick shafts below crisp 0.26 m white coping cap (Photos 04 & 08)
Z_TOWER_CAP_TOP = 37.19    # 122'-0" exact top of twin brick tower coping
Z_FLUE_SHAFT_TOP = 37.38   # Top of cylindrical orange terracotta flues
Z_PEAK = 37.89             # 124.31 ft exact LARIAC6 peak (top of white flue caps)

# Twin split North & South red-brick stair/service cores (inset 0.66 m from screen nose, per OSM & Photos 08-09)
X_BRICK_W = -7.76
X_BRICK_E = 8.24
X_BLADE_W_IN = -2.06       # West brick blade: [-7.76, -2.06] (5.70 m wide)
X_BLADE_E_IN = 2.54        # East brick blade: [+2.54, +8.24] (5.70 m wide); center slot = 4.60 m wide

Y_CORE_N0 = 18.35          # 2 cm seismic reveal north of precast screen (+18.33)
Y_CORE_N1 = 24.73          # 6.38 m deep North twin brick tower
Y_CORE_S1 = -12.25         # 2 cm seismic reveal south of precast screen (-12.23)
Y_CORE_S0 = -18.63         # 6.38 m deep South twin brick tower

# 1-Story flanking red-brick laboratory podium wings (exact OSM way/406923953 bounds -> < 10 cm deviation!)
X_NPOD_W, X_NPOD_E = -14.74, 15.65
Y_NPOD_S, Y_NPOD_N = 20.95, 40.48
X_SPOD_W, X_SPOD_E = -15.04, 15.26
Y_SPOD_S, Y_SPOD_N = -33.86, -14.85
# South-West 1-story brick service annex honoring exact OSM SW wall notch lv[15..18] (-13.54 at y in [-35.52, -33.86])
X_ANNEX_W, X_ANNEX_E = -14.58, 8.34
X_ANNEX_NOTCH_W = -13.54
Y_ANNEX_S, Y_ANNEX_NOTCH_Y, Y_ANNEX_N = -40.88, -35.52, -33.88
Z_PODIUM_BRICK_TOP = 6.18
Z_PODIUM_FASCIA_TOP = 7.62
Z_ANNEX_BRICK_TOP = 5.38
Z_ANNEX_FASCIA_TOP = 6.20

FONT_SANS_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")
FONT_SANS_REG = Path(r"C:\Windows\Fonts\arial.ttf")


# ==============================================================================
# Clean Geometry Helpers (Guaranteed Outward Normals, Zero Coplanar Faces)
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


def add_pipe_railing(
    mesh,
    group: str,
    p0: Vector,
    p1: Vector,
    slot: int,
    height: float = 0.94,
    bars: tuple[float, ...] = (0.46, 0.92),
    radius: float = 0.020,
    post_spacing: float = 1.25,
    include_ends: tuple[bool, bool] = (True, True),
):
    """Build sleek architectural bronze tubular handrails (supports sloped stair flights)."""
    span_xy = math.hypot(p1.x - p0.x, p1.y - p0.y)
    if span_xy < 0.05:
        return
    for bz in bars:
        off = Vector((0.0, 0.0, bz))
        r = radius * (1.18 if bz == bars[-1] else 0.85)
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
    letter_spacing: float = 1.04,
    resolution_u: int = 2,
):
    """Create crisp beveled 3D architectural typography with verified right-handed outward normals.

    Transforms guarantee upright left-to-right reading from outside the facade:
        face_dir == "-X" (West eQuad):     (fx, fy, fz) -> (ox - fz, oy - fx, oz + fy)
        face_dir == "+X" (East Watt Way):  (fx, fy, fz) -> (ox + fz, oy + fx, oz + fy)
        face_dir == "-Y" (South face):     (fx, fy, fz) -> (ox + fx, oy - fz, oz + fy)
        face_dir == "+Y" (North face):     (fx, fy, fz) -> (ox - fx, oy + fz, oz + fy)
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


def add_chamfered_column(
    mesh,
    group: str,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    hx: float,
    hy: float,
    chamfer: float,
    slot: int,
):
    """Build one crisp 8-sided chamfered rectangular Pereira pilotis column (flat faces on +/-X, +/-Y)."""
    c = min(chamfer, hx * 0.45, hy * 0.45)
    # Strictly CCW loop in XY viewed from +Z
    ring2d = [
        (cx - hx + c, cy - hy),
        (cx + hx - c, cy - hy),
        (cx + hx,     cy - hy + c),
        (cx + hx,     cy + hy - c),
        (cx + hx - c, cy + hy),
        (cx - hx + c, cy + hy),
        (cx - hx,     cy + hy - c),
        (cx - hx,     cy - hy + c),
    ]
    pts = [(x, y, z0) for x, y in ring2d] + [(x, y, z1) for x, y in ring2d]
    faces = loft_faces(len(ring2d), 2)
    mesh.add(group, pts, faces, slot, False)


def add_curved_haunch_fin(
    mesh,
    group: str,
    extrude_axis: str,
    d0: float,
    d1: float,
    center_u: float,
    z_lo: float,
    z_hi: float,
    half_w: float,
    flare_r: float,
    flare_neg: bool,
    flare_pos: bool,
    slot: int,
    segs: int = 6,
):
    """Build one signature William Pereira sculpted precast vertical fin with quarter-circle top cove haunches.

    Constructed as a clean extruded 2D profile along `extrude_axis` ('X' for West/East facades, 'Y' for N/S wells).
    Guaranteed outward normals via signed-area enforcement; smooth shading ONLY on curved haunch inner arcs.
    """
    z_arc_bot = z_hi - flare_r
    # Build 2D profile in (u, z) order: CCW (positive signed area) starting bottom-left
    prof: list[tuple[float, float]] = []
    curved_edge_flags: list[bool] = []  # whether edge i -> i+1 is part of a smooth curved cove

    # Bottom flat edge: (center_u - half_w, z_lo) -> (center_u + half_w, z_lo)
    prof.append((center_u - half_w, z_lo))
    curved_edge_flags.append(False)
    prof.append((center_u + half_w, z_lo))

    # Right (+u) edge going up
    if flare_pos:
        # Straight shaft up to z_arc_bot
        curved_edge_flags.append(False)
        prof.append((center_u + half_w, z_arc_bot))
        # Quarter-circle cove curving outward from (+half_w, z_arc_bot) to (+half_w + flare_r, z_hi)
        # Circle center at (center_u + half_w + flare_r, z_arc_bot); angle from pi -> pi/2
        cu = center_u + half_w + flare_r
        cz = z_arc_bot
        for k in range(1, segs + 1):
            ang = math.pi - (math.pi * 0.5) * (k / segs)
            curved_edge_flags.append(True)
            prof.append((cu + flare_r * math.cos(ang), cz + flare_r * math.sin(ang)))
    else:
        curved_edge_flags.append(False)
        prof.append((center_u + half_w, z_hi))

    # Top flat edge going right -> left
    curved_edge_flags.append(False)
    if flare_neg:
        prof.append((center_u - half_w - flare_r, z_hi))
        # Quarter-circle cove curving back inward from (-half_w - flare_r, z_hi) to (-half_w, z_arc_bot)
        # Circle center at (center_u - half_w - flare_r, z_arc_bot); angle from pi/2 -> 0
        cu = center_u - half_w - flare_r
        cz = z_arc_bot
        for k in range(1, segs + 1):
            ang = (math.pi * 0.5) * (1.0 - k / segs)
            curved_edge_flags.append(True)
            prof.append((cu + flare_r * math.cos(ang), cz + flare_r * math.sin(ang)))
        # Straight shaft back down to bottom-left (closing edge)
        curved_edge_flags.append(False)
    else:
        prof.append((center_u - half_w, z_hi))
        curved_edge_flags.append(False)

    n = len(prof)
    assert len(curved_edge_flags) == n

    if extrude_axis == "X":
        # Viewed from +X looking toward -X: (+Y, +Z) is right-handed CCW -> keep prof order!
        pts = [(d0, u, z) for u, z in prof] + [(d1, u, z) for u, z in prof]
        side_smooth = curved_edge_flags
    elif extrude_axis == "Y":
        # Viewed from +Y looking toward -Y: (-X, +Z) is CCW, so reverse (x, z) prof to preserve outward normals!
        prof_rev = list(reversed(prof))
        # Edge i in reversed list connects prof[n-1-i] -> prof[n-2-i], which was original edge (n-2-i) % n
        side_smooth = [curved_edge_flags[(n - 2 - i) % n] for i in range(n)]
        pts = [(u, d0, z) for u, z in prof_rev] + [(u, d1, z) for u, z in prof_rev]
    else:
        raise ValueError(f"Unsupported extrude_axis: {extrude_axis}")

    faces = loft_faces(n, 2)
    smooth_flags = [False] + side_smooth + [False]
    mesh.add(group, pts, faces, slot, smooth_flags)


def add_round_planter(mesh, group: str, cx: float, cy: float, z0: float, radius: float, height: float, shell_slot: int, soil_slot: int, sides: int = 20):
    """Build one sculpted tapered round white concrete planter with recessed soil (Photo 05)."""
    r_bot = radius * 0.78
    r_top = radius
    rim_t = 0.08
    rings = [
        (z0, r_bot),
        (z0 + height * 0.20, r_bot * 1.06),
        (z0 + height, r_top),
        (z0 + height, r_top - rim_t),
        (z0 + height - 0.14, r_top - rim_t - 0.02),
    ]
    pillar(mesh, group, rings, shell_slot, cx=cx, cy=cy, sides=sides)
    pillar(mesh, group + "_Soil", [(z0 + height - 0.14, r_top - rim_t - 0.03), (z0 + height - 0.07, r_top - rim_t - 0.02)], soil_slot, cx=cx, cy=cy, sides=sides)


# ==============================================================================
# 1. Central 20 x 7 Sculpted Precast Brise-Soleil Tower (Z = 7.62 -> 34.29 m)
# ==============================================================================
def _add_precast_window_bay_ew(
    mesh,
    face_dir: str,
    x_nose: float,
    y0: float,
    y1: float,
    z_lo: float,
    z_hi: float,
    bay_idx: int,
    floor_idx: int,
    slots: dict[str, int],
):
    """Build one deep-recessed 3-tier Pereira window inside a 20x7 precast bay (Photos 05, 08, 09).

    Strict non-coplanar depths inward from x_nose:
      - Precast brise-soleil screen : 0.00 -> 1.08 m
      - Opaque dark header & sill   : 0.92 -> 1.06 m (cleanly recessed deep inside the concrete box!)
      - Window frame & mullions     : 0.91 -> 0.99 m
      - Grid-aligned WindowGlass    : 1.01 m (2 cm behind mullions, 7 cm proud of solid core wall at 1.08 m!)
    """
    sign = -1.0 if face_dir == "-X" else 1.0  # outward unit X sign
    spandrel_mat = slots["VivianSpandrelDark"]
    frame_mat = slots["VivianWindowFrame"]
    glass_mat = slots["VivianWindowGlass"]

    # 3-tier vertical split matching Photos 05, 08, 09:
    #   bottom kick/louver panel : z_lo .. z_lo + 0.56
    #   middle vision glass      : z_lo + 0.56 .. z_hi - 1.12 (height 1.91 m)
    #   top dark solid spandrel  : z_hi - 1.12 .. z_hi (height 1.12 m)
    z_sill_top = z_lo + 0.56
    z_head_bot = z_hi - 1.12

    xa_sp, xb_sp = sorted((x_nose - sign * 0.92, x_nose - sign * 1.06))
    add_box(mesh, "TowerBaySillPanel", xa_sp, xb_sp, y0, y1, z_lo, z_sill_top, spandrel_mat)
    add_box(mesh, "TowerBayHeadPanel", xa_sp, xb_sp, y0, y1, z_head_bot, z_hi, spandrel_mat)

    # Recessed dark aluminum perimeter window frame + horizontal bar + center vertical mullion (Photo 09)
    xa_fr, xb_fr = sorted((x_nose - sign * 0.91, x_nose - sign * 0.99))
    xa_mn, xb_mn = sorted((x_nose - sign * 0.93, x_nose - sign * 0.99))
    fw = 0.055
    add_box(mesh, "TowerWindowFrame", xa_fr, xb_fr, y0, y1, z_sill_top, z_sill_top + fw, frame_mat)
    add_box(mesh, "TowerWindowFrame", xa_fr, xb_fr, y0, y1, z_head_bot - fw, z_head_bot, frame_mat)
    add_box(mesh, "TowerWindowFrame", xa_fr, xb_fr, y0, y0 + fw, z_sill_top + fw, z_head_bot - fw, frame_mat)
    add_box(mesh, "TowerWindowFrame", xa_fr, xb_fr, y1 - fw, y1, z_sill_top + fw, z_head_bot - fw, frame_mat)
    # Center vertical mullion + lower operable hopper transom bar (distinctive in Photo 09!)
    ym = (y0 + y1) * 0.5
    z_hopper = z_sill_top + 0.42
    add_box(mesh, "TowerWindowMullion", xa_mn, xb_mn, ym - 0.022, ym + 0.022, z_sill_top + fw, z_head_bot - fw, frame_mat)
    add_box(mesh, "TowerWindowTransom", xa_mn, xb_mn, y0 + fw, ym - 0.022, z_hopper - 0.020, z_hopper + 0.020, frame_mat)
    add_box(mesh, "TowerWindowTransom", xa_mn, xb_mn, ym + 0.022, y1 - fw, z_hopper - 0.020, z_hopper + 0.020, frame_mat)

    # Explicit grid-aligned UV quad for UE M_Arch_InteriorRoomGrid (RoomWidth = BAY_W = 1.528 m, RoomHeight = FLOOR_H = 3.810 m)
    xg = x_nose - sign * 1.01
    u0 = bay_idx * BAY_W + 0.14
    u1 = (bay_idx + 1) * BAY_W - 0.14
    v0 = floor_idx * FLOOR_H + 0.67
    v1 = floor_idx * FLOOR_H + 2.58
    if face_dir == "-X":
        # Looking East from West: left is +Y (y1), right is -Y (y0); cross((0,-dy,0),(0,0,+dz)) = (-X) outward!
        add_quad_uv(
            mesh, "TowerWindowGlassW",
            (xg, y1, z_sill_top), (xg, y0, z_sill_top),
            (xg, y0, z_head_bot), (xg, y1, z_head_bot),
            [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
            glass_mat,
        )
    else:
        # Looking West from East: left is -Y (y0), right is +Y (y1); cross((0,+dy,0),(0,0,+dz)) = (+X) outward!
        add_quad_uv(
            mesh, "TowerWindowGlassE",
            (xg, y0, z_sill_top), (xg, y1, z_sill_top),
            (xg, y1, z_head_bot), (xg, y0, z_head_bot),
            [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
            glass_mat,
        )


def build_upper_tower_and_screen(mesh, slots: dict[str, int]):
    """Build the 7-story (2F-8F) structural tower core + West & East 20x7 sculpted precast sun-screens."""
    precast = slots["VivianPrecastWhite"]
    roof_mat = slots["VivianRoofMembrane"]

    # 1. Solid inner structural core (Z = 7.62 -> 34.25 m, strictly inset behind both window planes & brick cores!)
    add_box(mesh, "TowerInnerCore", X_CORE_WALL_W, X_CORE_WALL_E, Y_SCREEN_S + 0.02, Y_SCREEN_N - 0.02, Z_FLOOR_2, Z_SCREEN_TOP - 0.04, precast)
    # Recessed dark gravel/TPO roof deck membrane inside tower top perimeter (Z = 34.23 -> 34.29 m)
    add_box(mesh, "TowerRoofMembrane", X_CORE_WALL_W + 0.15, X_CORE_WALL_E - 0.15, Y_SCREEN_S + 0.25, Y_SCREEN_N - 0.25, Z_SCREEN_TOP - 0.06, Z_SCREEN_TOP - 0.01, roof_mat)

    # 2. West (-X) and East (+X) 20 x 7 Sculpted Precast Concrete Brise-Soleil
    shelf_half = 0.11   # 0.22 m thick horizontal slab shelves
    fin_half = 0.09     # 0.18 m thick vertical fin shafts
    flare_r = 0.36      # Signature quarter-circle top cove haunch radius (Photos 08 & 09!)
    fin_depth = 0.88    # Sculpted precast fins occupy front 0.88 m -> cleanly 2 cm ahead of recessed spandrel/frames (0.90..1.01 m)!

    for side in ("west", "east"):
        is_west = (side == "west")
        face_dir = "-X" if is_west else "+X"
        sign = -1.0 if is_west else 1.0
        x_nose = X_TOWER_W if is_west else X_TOWER_E
        x_back = X_CORE_WALL_W if is_west else X_CORE_WALL_E
        xd0, xd1 = sorted((x_nose, x_back))
        xf0, xf1 = sorted((x_nose, x_nose - sign * fin_depth))

        # 8 horizontal spandrel shelves (bottom Z=7.62..7.82, intermediate z_f-0.11..z_f+0.11, top 34.07..34.29)
        for fl in range(NUM_FLOORS + 1):
            zf = Z_FLOOR_2 + fl * FLOOR_H
            zs0 = Z_FLOOR_2 if fl == 0 else zf - shelf_half
            zs1 = Z_SCREEN_TOP if fl == NUM_FLOORS else zf + shelf_half
            if fl == 0:
                zs1 = Z_FLOOR_2 + 0.20
            elif fl == NUM_FLOORS:
                zs0 = Z_SCREEN_TOP - 0.22
            add_box(mesh, f"ScreenShelf_{side}", xd0, xd1, Y_SCREEN_S, Y_SCREEN_N, zs0, zs1, precast)

        # 7 floors of 21 sculpted curved-haunch vertical fins + 20 recessed 3-tier window bays
        for fl in range(NUM_FLOORS):
            z_lo = (Z_FLOOR_2 + 0.20) if fl == 0 else (Z_FLOOR_2 + fl * FLOOR_H + shelf_half)
            z_hi = (Z_SCREEN_TOP - 0.22) if fl == NUM_FLOORS - 1 else (Z_FLOOR_2 + (fl + 1) * FLOOR_H - shelf_half)

            # 21 vertical fins (stations 0..20), strictly in front 0.88 m -> zero intersection with window headers!
            for i in range(NUM_BAYS + 1):
                yc = Y_SCREEN_S + i * BAY_W
                if i == 0:
                    add_curved_haunch_fin(
                        mesh, f"ScreenFins_{side}", "X", xf0, xf1,
                        yc + fin_half, z_lo, z_hi, fin_half, flare_r,
                        flare_neg=False, flare_pos=True, slot=precast, segs=6,
                    )
                    # Back filler behind outer end fin so zero daylight crack at Y_SCREEN_S
                    add_box(mesh, f"ScreenEndBack_{side}", *sorted((x_nose - sign * fin_depth, x_back)), yc, yc + 2 * fin_half, z_lo, z_hi, precast)
                elif i == NUM_BAYS:
                    add_curved_haunch_fin(
                        mesh, f"ScreenFins_{side}", "X", xf0, xf1,
                        yc - fin_half, z_lo, z_hi, fin_half, flare_r,
                        flare_neg=True, flare_pos=False, slot=precast, segs=6,
                    )
                    add_box(mesh, f"ScreenEndBack_{side}", *sorted((x_nose - sign * fin_depth, x_back)), yc - 2 * fin_half, yc, z_lo, z_hi, precast)
                else:
                    add_curved_haunch_fin(
                        mesh, f"ScreenFins_{side}", "X", xf0, xf1,
                        yc, z_lo, z_hi, fin_half, flare_r,
                        flare_neg=True, flare_pos=True, slot=precast, segs=6,
                    )
                    # Thin mullion backing pier strictly between adjacent bay spandrels (0.88 -> 1.08 m)
                    add_box(mesh, f"ScreenFinBack_{side}", *sorted((x_nose - sign * fin_depth, x_back)), yc - fin_half, yc + fin_half, z_lo, z_hi, precast)

            # 20 recessed window bays strictly between fins
            for b in range(NUM_BAYS):
                by0 = Y_SCREEN_S + b * BAY_W + (2 * fin_half if b == 0 else fin_half)
                by1 = Y_SCREEN_S + (b + 1) * BAY_W - (2 * fin_half if b == NUM_BAYS - 1 else fin_half)
                # Map bay index left-to-right from exterior view for clean interior room sequence
                uv_bay = (NUM_BAYS - 1 - b) if is_west else b
                _add_precast_window_bay_ew(mesh, face_dir, x_nose, by0, by1, z_lo, z_hi, uv_bay, fl, slots)


# ==============================================================================
# 2. Rooftop Sky-Beam / Pergola & Recessed Mechanical Penthouse (34.29 -> 36.68 m)
# ==============================================================================
def build_rooftop_pergola(mesh, slots: dict[str, int]):
    """Build iconic open-air white precast sky-beams, 4 support posts, cross-ties & angled penthouse louvers (Photos 01-05)."""
    precast = slots["VivianPrecastWhite"]
    spandrel = slots["VivianSpandrelDark"]
    roof_mat = slots["VivianRoofMembrane"]

    # West and East full-span open white precast sky-beams bridging North & South brick towers
    for x0, x1 in ((X_TOWER_W + 0.14, X_TOWER_W + 0.80), (X_TOWER_E - 0.80, X_TOWER_E - 0.14)):
        add_box(mesh, "RoofSkyBeam", x0, x1, Y_SCREEN_S, Y_SCREEN_N, Z_SKYBEAM_BOT, Z_SKYBEAM_TOP, precast)

    # 4 slim short vertical white posts along each edge (aligned at bays 4, 8, 12, 16 -> 5 open sky slots, Photos 01 & 05!)
    post_bays = (4, 8, 12, 16)
    for b_idx in post_bays:
        yp = Y_SCREEN_S + b_idx * BAY_W
        # West post & East post
        add_box(mesh, "RoofSkyPost", X_TOWER_W + 0.22, X_TOWER_W + 0.72, yp - 0.22, yp + 0.22, Z_SCREEN_TOP, Z_SKYBEAM_BOT, precast)
        add_box(mesh, "RoofSkyPost", X_TOWER_E - 0.72, X_TOWER_E - 0.22, yp - 0.22, yp + 0.22, Z_SCREEN_TOP, Z_SKYBEAM_BOT, precast)
        # Transverse pergola cross-beam linking West & East sky-beams (stops cleanly between inner edges -> zero overlap!)
        add_box(mesh, "RoofCrossBeam", X_TOWER_W + 0.80, X_TOWER_E - 0.80, yp - 0.22, yp + 0.22, Z_SKYBEAM_BOT + 0.04, Z_SKYBEAM_TOP - 0.04, precast)

    # Recessed mechanical penthouse housing set back inside roof center (Photos 01, 02, 04, 05)
    px0, px1 = -4.20, 4.68
    py0, py1 = -9.60, 15.70
    pz_top = 36.42
    add_box(mesh, "RoofPenthouseBody", px0, px1, py0, py1, Z_SCREEN_TOP, pz_top - 0.08, precast)
    add_box(mesh, "RoofPenthouseCap", px0 - 0.06, px1 + 0.06, py0 - 0.06, py1 + 0.06, pz_top - 0.08, pz_top, precast)
    add_box(mesh, "RoofPenthouseDeck", px0 + 0.16, px1 - 0.16, py0 + 0.16, py1 - 0.16, pz_top - 0.10, pz_top - 0.03, roof_mat)
    # Recessed dark mechanical intake louver bays on West & East faces of penthouse
    add_box(mesh, "RoofPenthouseLouverW", px0 - 0.04, px0 + 0.02, py0 + 2.40, py1 - 2.40, Z_SCREEN_TOP + 0.45, pz_top - 0.40, spandrel)
    add_box(mesh, "RoofPenthouseLouverE", px1 - 0.02, px1 + 0.04, py0 + 2.40, py1 - 2.40, Z_SCREEN_TOP + 0.45, pz_top - 0.40, spandrel)

    # Distinctive diagonal slanted white concrete mechanical-screen fins visible through sky-slot (Photos 01, 02, 04)
    for b_idx in (6, 10, 14):
        yf = Y_SCREEN_S + b_idx * BAY_W
        for sx in (-1, 1):
            x_in = px0 if sx < 0 else px1
            x_out = (X_TOWER_W + 0.80) if sx < 0 else (X_TOWER_E - 0.80)
            xa_b, xb_b = sorted((x_in, x_in + sx * 0.26))
            xa_t, xb_t = sorted((x_out - sx * 0.26, x_out))
            # Viewed from +Y looking toward -Y: (-X, +Z) is CCW -> guaranteed outward normals!
            loop = [(xb_b, Z_SCREEN_TOP), (xa_b, Z_SCREEN_TOP), (xa_t, Z_SKYBEAM_BOT), (xb_t, Z_SKYBEAM_BOT)]
            v_pts = [(x, yf - 0.12, z) for x, z in loop] + [(x, yf + 0.12, z) for x, z in loop]
            mesh.add("RoofDiagonalFin", v_pts, loft_faces(4, 2), precast, False)


# ==============================================================================
# 3. Twin Split Red-Brick Service Towers + 2-Col Curved Wells + 4 Exhaust Flues
# ==============================================================================
def _add_end_window_well_ns(mesh, end: str, y_outer_face: float, slots: dict[str, int]):
    """Build the recessed 2-column x 7-story curved white precast window well between twin brick towers (Photos 06 & 08)."""
    is_north = (end == "north")
    sign = 1.0 if is_north else -1.0  # outward unit Y sign
    precast = slots["VivianPrecastWhite"]
    spandrel = slots["VivianSpandrelDark"]
    frame_mat = slots["VivianWindowFrame"]
    glass_mat = slots["VivianWindowGlass"]

    # Well sits recessed 0.85 m behind the brick end face (Photo 08!)
    y_nose = y_outer_face - sign * 0.85
    y_back = y_nose - sign * 0.92
    yd0, yd1 = sorted((y_nose, y_back))
    yf0, yf1 = sorted((y_nose, y_nose - sign * 0.72))  # Curved fins strictly ahead of recessed headers (0.74..0.85 m)

    # 2 bays x BAY_W = 3.056 m centered on X_TOWER_C (+0.24)
    x_well0 = X_TOWER_C - BAY_W         # -1.288
    x_well1 = X_TOWER_C + BAY_W         # +1.768
    fin_half = 0.09
    shelf_half = 0.11
    flare_r = 0.34

    # Solid inner backing wall behind the 2-column window well (Z = 7.62 -> 34.25 m, spans full core depth -> zero gap!)
    y_core_inner = Y_CORE_N0 if is_north else Y_CORE_S1
    yb_core0, yb_core1 = sorted((y_back, y_core_inner))
    add_box(mesh, f"EndWellCore_{end}", X_BLADE_W_IN, X_BLADE_E_IN, yb_core0, yb_core1, Z_FLOOR_2, Z_SCREEN_TOP - 0.04, precast)

    # Smooth white precast cheek returns flanking the 2-bay screen to meet West & East brick blades cleanly
    add_box(mesh, f"EndWellCheekW_{end}", X_BLADE_W_IN, x_well0, yd0, yd1, Z_FLOOR_2, Z_SCREEN_TOP, precast)
    add_box(mesh, f"EndWellCheekE_{end}", x_well1, X_BLADE_E_IN, yd0, yd1, Z_FLOOR_2, Z_SCREEN_TOP, precast)

    # 8 horizontal precast shelves
    for fl in range(NUM_FLOORS + 1):
        zf = Z_FLOOR_2 + fl * FLOOR_H
        zs0 = Z_FLOOR_2 if fl == 0 else zf - shelf_half
        zs1 = Z_SCREEN_TOP if fl == NUM_FLOORS else zf + shelf_half
        if fl == 0:
            zs1 = Z_FLOOR_2 + 0.20
        elif fl == NUM_FLOORS:
            zs0 = Z_SCREEN_TOP - 0.22
        add_box(mesh, f"EndWellShelf_{end}", x_well0, x_well1, yd0, yd1, zs0, zs1, precast)

    # 7 floors x (3 sculpted curved-haunch fins + 2 deep recessed 3-tier window bays)
    y_fin_bk0, y_fin_bk1 = sorted((y_nose - sign * 0.72, y_back))
    for fl in range(NUM_FLOORS):
        z_lo = (Z_FLOOR_2 + 0.20) if fl == 0 else (Z_FLOOR_2 + fl * FLOOR_H + shelf_half)
        z_hi = (Z_SCREEN_TOP - 0.22) if fl == NUM_FLOORS - 1 else (Z_FLOOR_2 + (fl + 1) * FLOOR_H - shelf_half)

        # 3 vertical fins (left edge x_well0, center X_TOWER_C, right edge x_well1)
        add_curved_haunch_fin(
            mesh, f"EndWellFins_{end}", "Y", yf0, yf1,
            x_well0 + fin_half, z_lo, z_hi, fin_half, flare_r,
            flare_neg=False, flare_pos=True, slot=precast, segs=6,
        )
        add_box(mesh, f"EndWellFinBack_{end}", x_well0, x_well0 + 2 * fin_half, y_fin_bk0, y_fin_bk1, z_lo, z_hi, precast)
        add_curved_haunch_fin(
            mesh, f"EndWellFins_{end}", "Y", yf0, yf1,
            X_TOWER_C, z_lo, z_hi, fin_half, flare_r,
            flare_neg=True, flare_pos=True, slot=precast, segs=6,
        )
        add_box(mesh, f"EndWellFinBack_{end}", X_TOWER_C - fin_half, X_TOWER_C + fin_half, y_fin_bk0, y_fin_bk1, z_lo, z_hi, precast)
        add_curved_haunch_fin(
            mesh, f"EndWellFins_{end}", "Y", yf0, yf1,
            x_well1 - fin_half, z_lo, z_hi, fin_half, flare_r,
            flare_neg=True, flare_pos=False, slot=precast, segs=6,
        )
        add_box(mesh, f"EndWellFinBack_{end}", x_well1 - 2 * fin_half, x_well1, y_fin_bk0, y_fin_bk1, z_lo, z_hi, precast)

        z_sill_top = z_lo + 0.56
        z_head_bot = z_hi - 1.12
        ya_sp, yb_sp = sorted((y_nose - sign * 0.76, y_nose - sign * 0.90))
        ya_fr, yb_fr = sorted((y_nose - sign * 0.75, y_nose - sign * 0.83))
        yg = y_nose - sign * 0.85

        for b in (0, 1):
            bx0 = (x_well0 + 2 * fin_half) if b == 0 else (X_TOWER_C + fin_half)
            bx1 = (X_TOWER_C - fin_half) if b == 0 else (x_well1 - 2 * fin_half)
            add_box(mesh, f"EndWellSill_{end}", bx0, bx1, ya_sp, yb_sp, z_lo, z_sill_top, spandrel)
            add_box(mesh, f"EndWellHead_{end}", bx0, bx1, ya_sp, yb_sp, z_head_bot, z_hi, spandrel)
            fw = 0.055
            add_box(mesh, f"EndWellFrame_{end}", bx0, bx1, ya_fr, yb_fr, z_sill_top, z_sill_top + fw, frame_mat)
            add_box(mesh, f"EndWellFrame_{end}", bx0, bx1, ya_fr, yb_fr, z_head_bot - fw, z_head_bot, frame_mat)
            add_box(mesh, f"EndWellFrame_{end}", bx0, bx0 + fw, ya_fr, yb_fr, z_sill_top + fw, z_head_bot - fw, frame_mat)
            add_box(mesh, f"EndWellFrame_{end}", bx1 - fw, bx1, ya_fr, yb_fr, z_sill_top + fw, z_head_bot - fw, frame_mat)

            uv_b = (1 - b) if is_north else b
            u0 = uv_b * BAY_W + 0.14
            u1 = (uv_b + 1) * BAY_W - 0.14
            v0 = fl * FLOOR_H + 0.67
            v1 = fl * FLOOR_H + 2.58
            if is_north:
                add_quad_uv(
                    mesh, "EndWellGlassN",
                    (bx1, yg, z_sill_top), (bx0, yg, z_sill_top),
                    (bx0, yg, z_head_bot), (bx1, yg, z_head_bot),
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                    glass_mat,
                )
            else:
                add_quad_uv(
                    mesh, "EndWellGlassS",
                    (bx0, yg, z_sill_top), (bx1, yg, z_sill_top),
                    (bx1, yg, z_head_bot), (bx0, yg, z_head_bot),
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                    glass_mat,
                )

    # Crisp dark bronze rooftop guardrail atop the 34.29 m window-well notch (clearly visible in Photo 08!)
    yr = y_nose - sign * 0.12
    add_pipe_railing(
        mesh, f"EndWellRail_{end}",
        Vector((X_BLADE_W_IN + 0.10, yr, Z_SCREEN_TOP)),
        Vector((X_BLADE_E_IN - 0.10, yr, Z_SCREEN_TOP)),
        frame_mat, height=1.06, bars=(0.52, 1.04), radius=0.022, post_spacing=1.50,
    )


def build_twin_brick_towers_and_flues(mesh, slots: dict[str, int]):
    """Build North & South split twin red-brick stair/service cores (37.19 m) + 4 cylindrical exhaust flues (37.89 m)."""
    brick = slots["VivianTowerBrick"]
    precast = slots["VivianPrecastWhite"]
    roof_mat = slots["VivianRoofMembrane"]
    flue_mat = slots["VivianFlueTerracotta"]
    cap_mat = slots["VivianFlueCapWhite"]

    for end, y0, y1, y_outer in (
        ("north", Y_CORE_N0, Y_CORE_N1, Y_CORE_N1),
        ("south", Y_CORE_S0, Y_CORE_S1, Y_CORE_S0),
    ):
        # Upper West & East brick tower blades rising cleanly from podium roof Z = 7.62 -> 37.02 m
        for bname, bx0, bx1 in (("West", X_BRICK_W, X_BLADE_W_IN), ("East", X_BLADE_E_IN, X_BRICK_E)):
            add_box(mesh, f"BrickTower_{end}_{bname}", bx0, bx1, y0, y1, Z_FLOOR_2, Z_TOWER_BRICK_TOP, brick)
            # Crisp white precast coping band at top of each brick tower (Z = 37.02 -> 37.19 m, Photos 04-08!)
            add_box(mesh, f"BrickTowerCap_{end}_{bname}", bx0 - 0.04, bx1 + 0.04, y0 - 0.04, y1 + 0.04, Z_TOWER_BRICK_TOP, Z_TOWER_CAP_TOP, precast)
            # Recessed dark roof membrane inside brick tower parapet
            add_box(mesh, f"BrickTowerRoof_{end}_{bname}", bx0 + 0.22, bx1 - 0.22, y0 + 0.22, y1 - 0.22, Z_TOWER_CAP_TOP - 0.06, Z_TOWER_CAP_TOP - 0.01, roof_mat)

        # Recessed 2-column x 7-story curved precast window well in the U-slot between West & East brick blades
        _add_end_window_well_ns(mesh, end, y_outer, slots)

        # Two iconic full-height cylindrical terracotta-orange exhaust flues hugging inner blade corners (Photos 06 & 08!)
        # Centered 8 cm inside outer brick face so the 0.50 m cylinder projects boldly 42 cm proud of the brick end face!
        y_flue = (y_outer - 0.08) if end == "north" else (y_outer + 0.08)
        for fx in (X_BLADE_W_IN - 0.12, X_BLADE_E_IN + 0.12):
            # Build segmented shaft with crisp horizontal joint grooves every floor height (3.81 m, Photo 08!)
            r_main = 0.50
            r_groove = 0.468
            rings = [(Z_FLOOR_2, r_main)]
            for fl in range(1, NUM_FLOORS + 1):
                zj = Z_FLOOR_2 + fl * FLOOR_H
                rings.extend([
                    (zj - 0.035, r_main),
                    (zj - 0.015, r_groove),
                    (zj + 0.015, r_groove),
                    (zj + 0.035, r_main),
                ])
            rings.extend([
                (Z_FLUE_SHAFT_TOP - 0.06, r_main),
                (Z_FLUE_SHAFT_TOP, r_main * 0.94),
            ])
            pillar(mesh, f"ExhaustFlue_{end}", rings, flue_mat, cx=fx, cy=y_flue, sides=28)

            # Iconic matte white cylindrical exhaust cap rising to EXACT LARIAC6 peak 37.89 m!
            cap_rings = [
                (Z_FLUE_SHAFT_TOP, 0.365),
                (Z_PEAK - 0.04, 0.365),
                (Z_PEAK, 0.340),
            ]
            pillar(mesh, f"ExhaustFlueCap_{end}", cap_rings, cap_mat, cx=fx, cy=y_flue, sides=24)


# ==============================================================================
# 4. Ground-Level Open Breezeway (Z = 0 -> 7.62 m), 3x3 Pilotis, Soffit & Lobbies
# ==============================================================================
def _build_breezeway_lobby_vestibule(mesh, end: str, slots: dict[str, int]):
    """Build recessed transparent double-door glass vestibule + visible 3D warm interior lobby on North/South breezeway wall.

    Uses strictly ONE single-sheet outward-facing quad for `VivianClearGlass` (NO double-sided glass box!).
    """
    is_north = (end == "north")
    sign = -1.0 if is_north else 1.0  # outward into breezeway: North wall faces -Y, South wall faces +Y!
    y_wall = Y_CORE_N0 if is_north else Y_CORE_S1
    brick = slots["VivianTowerBrick"]
    precast = slots["VivianPrecastWhite"]
    frame_mat = slots["VivianWindowFrame"]
    sign_metal = slots["VivianSignMetal"]
    clear_glass = slots["VivianClearGlass"]
    lobby_wall = slots["VivianLobbyWall"]
    lobby_glow = slots["VivianLobbyGlow"]
    floor_mat = slots["VivianBreezewayFloor"]

    # Vestibule opening centered on X_TOWER_C (+0.24): width 4.08 m ([-1.80, +2.28]), height Z = 0.60 -> 3.68 m
    ox0, ox1 = X_TOWER_C - 2.04, X_TOWER_C + 2.04
    z_bot = Z_DECK
    z_door_top = Z_DECK + 2.34        # 2.94 m
    z_open_top = Z_DECK + 3.08        # 3.68 m

    # Recessed glass plane 0.55 m inside the breezeway brick wall, visible 3D warm lobby cavity 3.35 m deeper behind it
    y_storefront = y_wall - sign * 0.55
    y_lobby_back = y_wall - sign * 3.90

    # 1. Ground-floor masonry walls surrounding the vestibule cavity (strictly matching OSM ground-level notch!)
    # OSM ground recesses: North outer X in [-5.74, +6.50] for Y in [18.92, 20.95], full [-7.76, +8.24] for Y in [18.35, 18.92]
    # South outer X in [-5.88, +8.10] for Y in [-14.85, -12.82], full [-7.76, +8.24] for Y in [-12.82, -12.25]
    x_gw = -5.74 if is_north else -5.88
    x_ge = 6.50 if is_north else 8.10
    y_podium_face = Y_NPOD_S if is_north else Y_SPOD_N
    y_notch_step = 18.92 if is_north else -12.82

    # Flanking brick piers outside the recessed alcove (Z = 0 -> 7.62 m)
    y_f0, y_f1 = sorted((y_wall, y_notch_step))
    add_box(mesh, f"CoreGroundPierW_{end}", X_BRICK_W, ox0, y_f0, y_f1, 0.0, Z_FLOOR_2, brick)
    add_box(mesh, f"CoreGroundPierE_{end}", ox1, X_BRICK_E, y_f0, y_f1, 0.0, Z_FLOOR_2, brick)
    # Recessed ground core cheeks back to podium wall (strictly within OSM footprint, 16 cm clear of lobby opening -> ZERO coplanar Z-fighting!)
    y_b0, y_b1 = sorted((y_notch_step, y_podium_face))
    add_box(mesh, f"CoreGroundBackW_{end}", x_gw, ox0 - 0.16, y_b0, y_b1, 0.0, Z_FLOOR_2, brick)
    add_box(mesh, f"CoreGroundBackE_{end}", ox1 + 0.16, x_ge, y_b0, y_b1, 0.0, Z_FLOOR_2, brick)
    # Upper brick lintel wall directly above vestibule opening (Z = z_open_top -> Z_FLOOR_2)
    y_all0, y_all1 = sorted((y_wall, y_podium_face))
    add_box(mesh, f"CoreGroundLintel_{end}", ox0, ox1, y_all0, y_all1, z_open_top, Z_FLOOR_2, brick)
    # Solid brick core behind the vestibule interior back wall up to Y_CORE_N1 / Y_CORE_S0 (leaves lobby cavity hollow, 6 cm clear behind LobbyBackWall!)
    y_core_end = Y_CORE_N1 if is_north else Y_CORE_S0
    y_rear_start = y_lobby_back - sign * 0.06
    y_rear0, y_rear1 = sorted((y_rear_start, y_core_end))
    add_box(mesh, f"CoreGroundRear_{end}", X_BRICK_W, X_BRICK_E, y_rear0, y_rear1, 0.0, Z_FLOOR_2, brick)
    # Flanking solid core inside podium depth beside the lobby cavity (16 cm clear of opening -> 6 cm air gap behind LobbySideW/E!)
    y_mid0, y_mid1 = sorted((y_podium_face, y_rear_start))
    add_box(mesh, f"CoreGroundFlankW_{end}", X_BRICK_W, ox0 - 0.16, y_mid0, y_mid1, 0.0, Z_FLOOR_2, brick)
    add_box(mesh, f"CoreGroundFlankE_{end}", ox1 + 0.16, X_BRICK_E, y_mid0, y_mid1, 0.0, Z_FLOOR_2, brick)
    # Crisp white concrete soffit undersides where upper brick towers overhang the ground notch!
    add_box(mesh, f"CoreNotchSoffitW_{end}", X_BRICK_W, x_gw, y_b0, y_b1, Z_FLOOR_2 - 0.18, Z_FLOOR_2, precast)
    add_box(mesh, f"CoreNotchSoffitE_{end}", x_ge, X_BRICK_E, y_b0, y_b1, Z_FLOOR_2 - 0.18, Z_FLOOR_2, precast)

    # 2. Crisp concrete entry porch threshold & recessed soffit above vestibule doors (extends cleanly to y_notch_step!)
    ya_p, yb_p = sorted((y_wall, y_notch_step))
    add_box(mesh, f"VestibuleThreshold_{end}", ox0, ox1, ya_p, yb_p, 0.0, z_bot, floor_mat)
    add_box(mesh, f"VestibulePorchSoffit_{end}", ox0, ox1, ya_p, yb_p, z_open_top - 0.08, z_open_top, precast)

    # 3. Dark anodized aluminum storefront framing: double center doors + flanking full-height sidelights + 4-pane transom
    ya_f, yb_f = sorted((y_storefront - sign * 0.04, y_storefront + sign * 0.06))
    ya_m, yb_m = sorted((y_storefront - sign * 0.03, y_storefront + sign * 0.05))
    # Perimeter frame + horizontal transom bar
    add_box(mesh, f"VestibuleFrame_{end}", ox0, ox0 + 0.08, ya_f, yb_f, z_bot, z_open_top - 0.08, frame_mat)
    add_box(mesh, f"VestibuleFrame_{end}", ox1 - 0.08, ox1, ya_f, yb_f, z_bot, z_open_top - 0.08, frame_mat)
    add_box(mesh, f"VestibuleFrame_{end}", ox0 + 0.08, ox1 - 0.08, ya_f, yb_f, z_open_top - 0.16, z_open_top - 0.08, frame_mat)
    add_box(mesh, f"VestibuleTransom_{end}", ox0 + 0.08, ox1 - 0.08, ya_f, yb_f, z_door_top - 0.04, z_door_top + 0.06, frame_mat)

    # Center pair of double doors (X_TOWER_C - 1.00 .. X_TOWER_C + 1.00) + flanking sidelight mullions
    dx0, dx1 = X_TOWER_C - 1.00, X_TOWER_C + 1.00
    for xm in (dx0, dx1):
        add_box(mesh, f"VestibuleMullion_{end}", xm - 0.04, xm + 0.04, ya_f, yb_f, z_bot, z_open_top - 0.16, frame_mat)
    # Center astragal between double doors (stops cleanly below transom bar)
    add_box(mesh, f"VestibuleAstragal_{end}", X_TOWER_C - 0.03, X_TOWER_C + 0.03, ya_m, yb_m, z_bot, z_door_top - 0.04, frame_mat)
    # Door bottom kick rails + horizontal push bars + vertical architectural pull handles
    for sx in (-1, 1):
        lx0 = (dx0 + 0.04) if sx < 0 else (X_TOWER_C + 0.03)
        lx1 = (X_TOWER_C - 0.03) if sx < 0 else (dx1 - 0.04)
        add_box(mesh, f"VestibuleDoorKick_{end}", lx0, lx1, ya_m, yb_m, z_bot, z_bot + 0.24, frame_mat)
        add_box(mesh, f"VestibuleDoorTop_{end}", lx0, lx1, ya_m, yb_m, z_door_top - 0.14, z_door_top - 0.04, frame_mat)
        add_box(mesh, f"VestibuleDoorPush_{end}", lx0 + 0.05, lx1 - 0.05, ya_m, yb_m, z_bot + 1.02, z_bot + 1.08, sign_metal)
        hx = X_TOWER_C + sx * 0.12
        hy = y_storefront + sign * 0.09
        tube(mesh, f"VestibuleHandle_{end}", [(hx, hy, z_bot + 0.90, 0.014), (hx, hy, z_bot + 1.32, 0.014)], sign_metal, sides=8)
    # Sidelight base curbs
    add_box(mesh, f"VestibuleSideKick_{end}", ox0 + 0.08, dx0 - 0.04, ya_m, yb_m, z_bot, z_bot + 0.18, frame_mat)
    add_box(mesh, f"VestibuleSideKick_{end}", dx1 + 0.04, ox1 - 0.08, ya_m, yb_m, z_bot, z_bot + 0.18, frame_mat)

    # 4. SINGLE-SHEET OUTWARD-FACING TRANSLUCENT GLASS (`VivianClearGlass` -> M_Arch_GlassClean!)
    # Placed 5 cm behind the mullions -> ZERO overlap!
    yg = y_storefront - sign * 0.06
    gx0, gx1 = ox0 + 0.08, ox1 - 0.08
    gz0, gz1 = z_bot + 0.18, z_open_top - 0.16
    gw, gh = gx1 - gx0, gz1 - gz0
    if is_north:
        # Faces -Y (outward into breezeway): (gx0,yg,gz0)->(gx1,yg,gz0)->(gx1,yg,gz1)->(gx0,yg,gz1) has normal -Y!
        add_quad_uv(
            mesh, "VestibuleClearGlassN",
            (gx0, yg, gz0), (gx1, yg, gz0), (gx1, yg, gz1), (gx0, yg, gz1),
            [(0.0, 0.0), (gw, 0.0), (gw, gh), (0.0, gh)],
            clear_glass,
        )
    else:
        # Faces +Y (outward into breezeway): (gx1,yg,gz0)->(gx0,yg,gz0)->(gx0,yg,gz1)->(gx1,yg,gz1) has normal +Y!
        add_quad_uv(
            mesh, "VestibuleClearGlassS",
            (gx1, yg, gz0), (gx0, yg, gz0), (gx0, yg, gz1), (gx1, yg, gz1),
            [(0.0, 0.0), (gw, 0.0), (gw, gh), (0.0, gh)],
            clear_glass,
        )

    # 5. REAL 3D VISIBLE WARM LOBBY INTERIOR (clean structure, warm troffer lights & directory board; ZERO coplanar brick/plaster faces!)
    yi0, yi1 = sorted((y_notch_step - sign * 0.005, y_lobby_back))
    add_box(mesh, f"LobbyFloor_{end}", ox0 - 0.10, ox1 + 0.10, yi0, yi1, 0.0, z_bot, floor_mat)
    add_box(mesh, f"LobbyCeiling_{end}", ox0 - 0.10, ox1 + 0.10, yi0, yi1, z_open_top - 0.12, z_open_top - 0.06, lobby_wall)
    add_box(mesh, f"LobbySideW_{end}", ox0 - 0.10, ox0 + 0.04, yi0, yi1, z_bot, z_open_top - 0.12, lobby_wall)
    add_box(mesh, f"LobbySideE_{end}", ox1 - 0.04, ox1 + 0.10, yi0, yi1, z_bot, z_open_top - 0.12, lobby_wall)
    ybk0, ybk1 = sorted((y_lobby_back, y_lobby_back + sign * 0.12))
    add_box(mesh, f"LobbyBackWall_{end}", ox0 + 0.04, ox1 - 0.04, ybk0, ybk1, z_bot, z_open_top - 0.12, lobby_wall)
    # Framed dark bronze USC Viterbi building directory board on lobby back wall (visual depth cue!)
    ybd0, ybd1 = sorted((y_lobby_back + sign * 0.13, y_lobby_back + sign * 0.19))
    add_box(mesh, f"LobbyDirBoard_{end}", X_TOWER_C - 0.95, X_TOWER_C + 0.95, ybd0, ybd1, z_bot + 1.25, z_bot + 2.35, frame_mat)
    # Two crisp recessed warm linear ceiling light troffers (`VivianLobbyGlow`, cleanly below LobbyCeiling -> zero overlap!)
    for d_off in (1.05, 2.35):
        yt = y_storefront - sign * d_off
        add_box(mesh, f"LobbyTroffer_{end}", X_TOWER_C - 1.10, X_TOWER_C + 1.10, yt - 0.24, yt + 0.24, z_open_top - 0.16, z_open_top - 0.12, lobby_glow)


def build_breezeway(mesh, slots: dict[str, int]):
    """Build the iconic 7.62 m open ground breezeway: 3x3 chamfered pilotis, coffered lit soffit, steps, signage & lobbies."""
    precast = slots["VivianPrecastWhite"]
    floor_mat = slots["VivianBreezewayFloor"]
    brick_inlay = slots["VivianPodiumBrick"]
    frame_mat = slots["VivianWindowFrame"]
    sign_metal = slots["VivianSignMetal"]
    breeze_glow = slots["VivianBreezewayGlow"]
    soil = slots["VivianPlanterSoil"]

    # 1. Elevated Breezeway Deck (Z = 0.00 -> 0.60 m) with strictly disjoint concrete & brick runner bands (zero overlap!)
    # Extends cleanly to brick core walls Y_CORE_S1 (-12.25) and Y_CORE_N0 (+18.35) -> zero daylight crack!
    y_bands = [
        (Y_CORE_S1, -6.20, floor_mat),
        (-6.20, -3.00, brick_inlay),
        (-3.00,  1.45, floor_mat),
        (1.45,   4.65, brick_inlay),
        (4.65,   9.10, floor_mat),
        (9.10,  12.30, brick_inlay),
        (12.30, Y_CORE_N0, floor_mat),
    ]
    for yb0, yb1, mat_slot in y_bands:
        add_box(mesh, "BreezewayDeck", X_TOWER_W, X_TOWER_E, yb0, yb1, Z_GROUND, Z_DECK, mat_slot)

    # 2. Broad West (eQuad) & East (Watt Way) 4-Step Approach Stairs + Handrails + Round White Planters (Photos 04 & 05!)
    step_count = 4
    step_run = 0.35
    step_rise = Z_DECK / step_count  # 0.15 m per step
    y_st0, y_st1 = Y_SCREEN_S + 0.15, Y_SCREEN_N - 0.15
    # Column Y stations align cleanly on bays 5, 10, 15 -> 4 equal 5-bay spans!
    col_ys = (
        Y_SCREEN_S + 5 * BAY_W,   # -4.59 m
        Y_SCREEN_S + 10 * BAY_W,  # +3.05 m (center)
        Y_SCREEN_S + 15 * BAY_W,  # +10.69 m
    )
    col_xs = (-7.70, X_TOWER_C, 8.18)

    for side, x_edge, sign in (("West", X_TOWER_W, -1.0), ("East", X_TOWER_E, 1.0)):
        for s in range(step_count - 1):
            zs_top = Z_DECK - (s + 1) * step_rise  # 0.45, 0.30, 0.15 m
            x_in = x_edge + sign * (s * step_run)
            x_out = x_edge + sign * ((s + 1) * step_run)
            xa, xb = sorted((x_in, x_out))
            add_box(mesh, f"BreezewaySteps_{side}", xa, xb, y_st0, y_st1, Z_GROUND, zs_top, floor_mat)
        # Subtle dark bronze stair handrails aligned cleanly along approach spans (Photo 05)
        x_rail_top = x_edge - sign * 0.06
        x_rail_bot = x_edge + sign * ((step_count - 1) * step_run - 0.06)
        for ry in (Y_SCREEN_S + 0.85, col_ys[0] + 0.95, col_ys[2] - 0.95, Y_SCREEN_N - 0.85):
            add_pipe_railing(
                mesh, f"BreezewayRails_{side}",
                Vector((x_rail_top, ry, Z_DECK)),
                Vector((x_rail_bot, ry, 0.08)),
                frame_mat, height=0.90, bars=(0.45, 0.88), radius=0.018, post_spacing=0.95,
            )
        # Sculpted round white concrete planters cleanly positioned on concrete bands beside columns (Photo 05!)
        xp = x_edge - sign * 0.64
        for py in (Y_SCREEN_S + 3.20, col_ys[0] + 2.35, col_ys[2] - 2.35, Y_SCREEN_N - 3.20):
            add_round_planter(mesh, f"BreezewayPlanter_{side}", xp, py, Z_DECK, radius=0.56, height=0.62, shell_slot=precast, soil_slot=soil, sides=20)

    # 3. 3 x 3 = 9 Iconic Tall Slender Chamfered White Concrete Pilotis Columns (Z = 0.60 -> 7.02 m, Photos 01-07!)
    for cx in col_xs:
        for cy in col_ys:
            # Grounded subtle base plinth collar (0.60 -> 0.80 m)
            add_chamfered_column(mesh, "PilotisBase", cx, cy, Z_DECK, Z_DECK + 0.20, 0.48, 0.48, 0.15, precast)
            # Slender 8-sided chamfered column shaft (0.80 -> 6.86 m)
            add_chamfered_column(mesh, "PilotisShaft", cx, cy, Z_DECK + 0.20, Z_SOFFIT - 0.16, 0.43, 0.43, 0.14, precast)
            # Crisp reveal necking capital collar meeting coffer beam (6.86 -> 7.02 m)
            add_chamfered_column(mesh, "PilotisCap", cx, cy, Z_SOFFIT - 0.16, Z_SOFFIT, 0.47, 0.47, 0.15, precast)

    # 4. Crisp White Transfer Fascia & Coffered Breezeway Ceiling Soffit (Z = 7.02 -> 7.62 m, strictly zero overlap!)
    # Upper structural ceiling deck slab (Z = 7.12 -> 7.62 m, meets brick core walls at Y_CORE_S1..Y_CORE_N0 -> zero crack!)
    add_box(mesh, "BreezewayTransferSlab", X_TOWER_W, X_TOWER_E, Y_CORE_S1, Y_CORE_N0, Z_CEIL_COFFER, Z_FLOOR_2, precast)
    # Coffered ceiling perimeter & interior beams dropping cleanly from Z = 7.12 down to Z = 7.02 m:
    # Continuous N-S longitudinal ribs along West edge, Middle column line, and East edge
    ns_rib_xs = (
        (X_TOWER_W, X_TOWER_W + 0.96),
        (X_TOWER_C - 0.46, X_TOWER_C + 0.46),
        (X_TOWER_E - 0.96, X_TOWER_E),
    )
    for rx0, rx1 in ns_rib_xs:
        add_box(mesh, "BreezewayCofferNS", rx0, rx1, Y_CORE_S1, Y_CORE_N0, Z_SOFFIT, Z_CEIL_COFFER, precast)
    # Transverse E-W cross ribs strictly BETWEEN the N-S ribs -> ZERO intersection overlap!
    ew_rib_ys = [
        (Y_CORE_S1, Y_SCREEN_S + 0.48),
        (col_ys[0] - 0.44, col_ys[0] + 0.44),
        (col_ys[1] - 0.44, col_ys[1] + 0.44),
        (col_ys[2] - 0.44, col_ys[2] + 0.44),
        (Y_SCREEN_N - 0.48, Y_CORE_N0),
    ]
    for ry0, ry1 in ew_rib_ys:
        add_box(mesh, "BreezewayCofferEW", ns_rib_xs[0][1], ns_rib_xs[1][0], ry0, ry1, Z_SOFFIT, Z_CEIL_COFFER, precast)
        add_box(mesh, "BreezewayCofferEW", ns_rib_xs[1][1], ns_rib_xs[2][0], ry0, ry1, Z_SOFFIT, Z_CEIL_COFFER, precast)

    # 5. Recessed Circular Warm Breezeway Ceiling Downlight Grid (Photo 03 Twilight Hero + Photo 05!)
    # 2 deep coffer bays E-W x 4 bays N-S = 8 big coffers, each containing a neat 2x2 or 3x1 downlight rhythm -> 32 fixtures!
    # Wait: 4 rows E-W (2 per E-W coffer) x 8 columns N-S (2 per N-S span) = 32 crisp circular recessed downlights!
    light_xs = (-5.45, -2.05, 2.53, 5.93)
    span_ys = (Y_SCREEN_S, col_ys[0], col_ys[1], col_ys[2], Y_SCREEN_N)
    light_ys = []
    for k in range(4):
        ya, yb = span_ys[k], span_ys[k + 1]
        light_ys.append(ya + (yb - ya) * 0.30)
        light_ys.append(ya + (yb - ya) * 0.70)
    for lx in light_xs:
        for ly in light_ys:
            # Dark trim ring collar dropping 2.5 cm below Z_CEIL_COFFER (7.12 -> 7.095 m)
            pillar(mesh, "BreezewayDownlightRim", [(Z_CEIL_COFFER - 0.025, 0.21), (Z_CEIL_COFFER, 0.21)], frame_mat, cx=lx, cy=ly, sides=16)
            # Glowing warm diffuser disc at Z = 7.092..7.105 (cleanly below ceiling, zero Z-fighting!)
            pillar(mesh, "BreezewayDownlightGlow", [(Z_CEIL_COFFER - 0.030, 0.165), (Z_CEIL_COFFER - 0.015, 0.165)], breeze_glow, cx=lx, cy=ly, sides=16)

    # 6. Real 3D Beveled Architectural Typography on West & East Breezeway Transfer Fascia Beams
    # West eQuad-facing entry beam (X = X_TOWER_W = -8.42, proud by 2.5 cm at X = -8.445)
    add_3d_text(
        mesh, "WestFasciaSign", "VIVIAN HALL OF ENGINEERING", FONT_SANS_BOLD,
        size=0.35, extrude=0.036, bevel=0.0035, slot=sign_metal,
        face_dir="-X", origin_xyz=(X_TOWER_W - 0.025, Y_TOWER_C, 7.17),
        align_x="CENTER", letter_spacing=1.10, resolution_u=2,
    )
    # East Watt Way-facing entry beam (Photo 05 verified: "3651" left + "USC Viterbi School of Engineering" center!)
    add_3d_text(
        mesh, "EastFasciaNum", "3651", FONT_SANS_BOLD,
        size=0.22, extrude=0.026, bevel=0.0025, slot=sign_metal,
        face_dir="+X", origin_xyz=(X_TOWER_E + 0.025, Y_TOWER_C - 6.80, 7.22),
        align_x="CENTER", letter_spacing=1.08, resolution_u=2,
    )
    add_3d_text(
        mesh, "EastFasciaSign", "USC Viterbi School of Engineering", FONT_SANS_BOLD,
        size=0.28, extrude=0.030, bevel=0.003, slot=sign_metal,
        face_dir="+X", origin_xyz=(X_TOWER_E + 0.025, Y_TOWER_C + 0.40, 7.20),
        align_x="CENTER", letter_spacing=1.04, resolution_u=2,
    )

    # 7. North & South Breezeway Transparent Glass Lobby Vestibule Entries
    _build_breezeway_lobby_vestibule(mesh, "north", slots)
    _build_breezeway_lobby_vestibule(mesh, "south", slots)


# ==============================================================================
# 5. Ground-Level North & South 1-Story Brick Podium Wings + SW Annex (Z = 0 -> 7.62 m)
# ==============================================================================
def _add_podium_entry_canopy_and_sconces(mesh, group: str, face_dir: str, wall_coord: float, center_u: float, slots: dict[str, int]):
    """Add crisp recessed paired double lab doors with astragal, vision lites, precast canopy & warm sconces."""
    precast = slots["VivianPrecastWhite"]
    frame_mat = slots["VivianWindowFrame"]
    spandrel = slots["VivianSpandrelDark"]
    sign_metal = slots["VivianSignMetal"]
    glass_mat = slots["VivianWindowGlass"]
    sconce_glow = slots["VivianWallSconceGlow"]

    z_d0, z_d1 = 0.00, 2.55
    if face_dir == "-Y":
        # Facing South (-Y) into West breezeway forecourt (North podium south face)
        add_box(mesh, group + "_Door", center_u - 1.04, center_u + 1.04, wall_coord - 0.04, wall_coord + 0.02, z_d0, z_d1, spandrel)
        add_box(mesh, group + "_Frame", center_u - 1.12, center_u - 1.04, wall_coord - 0.09, wall_coord + 0.01, z_d0, z_d1 + 0.08, frame_mat)
        add_box(mesh, group + "_Frame", center_u + 1.04, center_u + 1.12, wall_coord - 0.09, wall_coord + 0.01, z_d0, z_d1 + 0.08, frame_mat)
        add_box(mesh, group + "_Frame", center_u - 1.04, center_u + 1.04, wall_coord - 0.09, wall_coord + 0.01, z_d1, z_d1 + 0.08, frame_mat)
        # Center astragal seam + dark kick plate + vision-lite frames & push handles
        add_box(mesh, group + "_Astragal", center_u - 0.025, center_u + 0.025, wall_coord - 0.07, wall_coord - 0.04, z_d0, z_d1, frame_mat)
        for sx in (-1, 1):
            vx0, vx1 = sorted((center_u + sx * 0.22, center_u + sx * 0.56))
            add_box(mesh, group + "_LiteFrame", vx0 - 0.03, vx1 + 0.03, wall_coord - 0.07, wall_coord - 0.04, 1.32, 2.18, frame_mat)
            add_quad_uv(
                mesh, group + "_LiteGlass",
                (vx0, wall_coord - 0.075, 1.35), (vx1, wall_coord - 0.075, 1.35),
                (vx1, wall_coord - 0.075, 2.15), (vx0, wall_coord - 0.075, 2.15),
                [(0.14, 0.67), (0.48, 0.67), (0.48, 1.47), (0.14, 1.47)], glass_mat,
            )
            hx = center_u + sx * 0.14
            tube(mesh, group + "_Handle", [(hx, wall_coord - 0.10, 0.92, 0.014), (hx, wall_coord - 0.10, 1.24, 0.014)], sign_metal, sides=8)
        add_box(mesh, group + "_Canopy", center_u - 1.45, center_u + 1.45, wall_coord - 0.72, wall_coord + 0.02, z_d1 + 0.14, z_d1 + 0.34, precast)
        for sx in (center_u - 1.75, center_u + 1.75):
            add_box(mesh, group + "_SconceHood", sx - 0.14, sx + 0.14, wall_coord - 0.14, wall_coord + 0.01, 2.25, 2.58, frame_mat)
            add_box(mesh, group + "_SconceGlow", sx - 0.10, sx + 0.10, wall_coord - 0.16, wall_coord - 0.11, 2.29, 2.54, sconce_glow)
    elif face_dir == "+Y":
        # Facing North (+Y) into West breezeway forecourt (South podium north face)
        add_box(mesh, group + "_Door", center_u - 1.04, center_u + 1.04, wall_coord - 0.02, wall_coord + 0.04, z_d0, z_d1, spandrel)
        add_box(mesh, group + "_Frame", center_u - 1.12, center_u - 1.04, wall_coord - 0.01, wall_coord + 0.09, z_d0, z_d1 + 0.08, frame_mat)
        add_box(mesh, group + "_Frame", center_u + 1.04, center_u + 1.12, wall_coord - 0.01, wall_coord + 0.09, z_d0, z_d1 + 0.08, frame_mat)
        add_box(mesh, group + "_Frame", center_u - 1.04, center_u + 1.04, wall_coord - 0.01, wall_coord + 0.09, z_d1, z_d1 + 0.08, frame_mat)
        add_box(mesh, group + "_Astragal", center_u - 0.025, center_u + 0.025, wall_coord + 0.04, wall_coord + 0.07, z_d0, z_d1, frame_mat)
        for sx in (-1, 1):
            vx0, vx1 = sorted((center_u + sx * 0.22, center_u + sx * 0.56))
            add_box(mesh, group + "_LiteFrame", vx0 - 0.03, vx1 + 0.03, wall_coord + 0.04, wall_coord + 0.07, 1.32, 2.18, frame_mat)
            add_quad_uv(
                mesh, group + "_LiteGlass",
                (vx1, wall_coord + 0.075, 1.35), (vx0, wall_coord + 0.075, 1.35),
                (vx0, wall_coord + 0.075, 2.15), (vx1, wall_coord + 0.075, 2.15),
                [(0.14, 0.67), (0.48, 0.67), (0.48, 1.47), (0.14, 1.47)], glass_mat,
            )
            hx = center_u + sx * 0.14
            tube(mesh, group + "_Handle", [(hx, wall_coord + 0.10, 0.92, 0.014), (hx, wall_coord + 0.10, 1.24, 0.014)], sign_metal, sides=8)
        add_box(mesh, group + "_Canopy", center_u - 1.45, center_u + 1.45, wall_coord - 0.02, wall_coord + 0.72, z_d1 + 0.14, z_d1 + 0.34, precast)
        for sx in (center_u - 1.75, center_u + 1.75):
            add_box(mesh, group + "_SconceHood", sx - 0.14, sx + 0.14, wall_coord - 0.01, wall_coord + 0.14, 2.25, 2.58, frame_mat)
            add_box(mesh, group + "_SconceGlow", sx - 0.10, sx + 0.10, wall_coord + 0.11, wall_coord + 0.16, 2.29, 2.54, sconce_glow)


def build_podium_wings(mesh, slots: dict[str, int]):
    """Build North & South 1-story red-brick lab podium wings (with recessed parapet roofs & white fascia) + SW annex."""
    brick = slots["VivianPodiumBrick"]
    precast = slots["VivianPrecastWhite"]
    floor_mat = slots["VivianBreezewayFloor"]
    roof_mat = slots["VivianRoofMembrane"]
    spandrel = slots["VivianSpandrelDark"]
    frame_mat = slots["VivianWindowFrame"]
    sconce_glow = slots["VivianWallSconceGlow"]

    # Helper: build one podium wing cleanly split around the twin brick tower footprint with true recessed roof parapet!
    def _build_main_wing(tag: str, x0: float, x1: float, y0: float, y1: float, core_y0: float, core_y1: float):
        x_cut_w = X_BRICK_W
        x_cut_e = X_BRICK_E
        blocks = [
            ("W", x0, x_cut_w, y0, y1),
            ("E", x_cut_e, x1, y0, y1),
        ]
        if y1 > core_y1 + 0.05:
            blocks.append(("Outer", x_cut_w, x_cut_e, core_y1 + 0.02, y1))
        if y0 < core_y0 - 0.05:
            blocks.append(("Outer", x_cut_w, x_cut_e, y0, core_y0 - 0.02))

        z_deck = Z_PODIUM_FASCIA_TOP - 0.34  # 7.28 m recessed dark roof deck inside 0.34 m white parapet!
        pw = 0.42
        for sub, bx0, bx1, by0, by1 in blocks:
            add_box(mesh, f"{tag}Plinth_{sub}", bx0, bx1, by0, by1, 0.0, 0.28, floor_mat)
            add_box(mesh, f"{tag}Brick_{sub}", bx0, bx1, by0, by1, 0.28, Z_PODIUM_BRICK_TOP, brick)
            ox0 = bx0 - (0.08 if abs(bx0 - x0) < 0.01 else 0.0)
            ox1 = bx1 + (0.08 if abs(bx1 - x1) < 0.01 else 0.0)
            oy0 = by0 - (0.08 if abs(by0 - y0) < 0.01 else 0.0)
            oy1 = by1 + (0.08 if abs(by1 - y1) < 0.01 else 0.0)
            # Lower solid fascia band up to recessed roof deck (6.18 -> 7.28 m)
            add_box(mesh, f"{tag}Fascia_{sub}", ox0, ox1, oy0, oy1, Z_PODIUM_BRICK_TOP, z_deck, precast)
            # Recessed dark TPO roof membrane sitting cleanly on z_deck (7.28 -> 7.31 m)
            ix0 = ox0 + (pw if abs(bx0 - x0) < 0.01 else 0.0)
            ix1 = ox1 - (pw if abs(bx1 - x1) < 0.01 else 0.0)
            iy0 = oy0 + (pw if abs(by0 - y0) < 0.01 else 0.0)
            iy1 = oy1 - (pw if abs(by1 - y1) < 0.01 else 0.0)
            add_box(mesh, f"{tag}Roof_{sub}", ix0, ix1, iy0, iy1, z_deck, z_deck + 0.03, roof_mat)
            # Perimeter white concrete parapet walls rising from z_deck (7.28) to Z_PODIUM_FASCIA_TOP (7.62 m), strictly disjoint!
            if abs(bx0 - x0) < 0.01:
                add_box(mesh, f"{tag}ParapetW_{sub}", ox0, ox0 + pw, oy0, oy1, z_deck, Z_PODIUM_FASCIA_TOP, precast)
            if abs(bx1 - x1) < 0.01:
                add_box(mesh, f"{tag}ParapetE_{sub}", ox1 - pw, ox1, oy0, oy1, z_deck, Z_PODIUM_FASCIA_TOP, precast)
            if abs(by0 - y0) < 0.01:
                add_box(mesh, f"{tag}ParapetS_{sub}", ix0, ix1, oy0, oy0 + pw, z_deck, Z_PODIUM_FASCIA_TOP, precast)
            if abs(by1 - y1) < 0.01:
                add_box(mesh, f"{tag}ParapetN_{sub}", ix0, ix1, oy1 - pw, oy1, z_deck, Z_PODIUM_FASCIA_TOP, precast)

    # 1. North Podium Wing (Machine Shop, Y in [20.95, 40.48])
    _build_main_wing("NorthPodium", X_NPOD_W, X_NPOD_E, Y_NPOD_S, Y_NPOD_N, Y_CORE_N0, Y_CORE_N1)
    _add_podium_entry_canopy_and_sconces(mesh, "NorthPodiumCourtEntry", "-Y", Y_NPOD_S, -10.80, slots)
    for sy in (24.50, 30.80, 36.80):
        add_box(mesh, "NorthPodiumSconceW", X_NPOD_W - 0.14, X_NPOD_W + 0.01, sy - 0.14, sy + 0.14, 2.30, 2.62, frame_mat)
        add_box(mesh, "NorthPodiumSconceGlowW", X_NPOD_W - 0.16, X_NPOD_W - 0.11, sy - 0.10, sy + 0.10, 2.34, 2.58, sconce_glow)

    # 2. South Podium Wing (Materials Testing Lab, Y in [-33.86, -14.85])
    _build_main_wing("SouthPodium", X_SPOD_W, X_SPOD_E, Y_SPOD_S, Y_SPOD_N, Y_CORE_S0, Y_CORE_S1)
    _add_podium_entry_canopy_and_sconces(mesh, "SouthPodiumCourtEntry", "+Y", Y_SPOD_N, -10.80, slots)
    for sy in (-18.50, -24.80, -30.60):
        add_box(mesh, "SouthPodiumSconceW", X_SPOD_W - 0.14, X_SPOD_W + 0.01, sy - 0.14, sy + 0.14, 2.30, 2.62, frame_mat)
        add_box(mesh, "SouthPodiumSconceGlowW", X_SPOD_W - 0.16, X_SPOD_W - 0.11, sy - 0.10, sy + 0.10, 2.34, 2.58, sconce_glow)

    # Recessed white precast rooftop mechanical clerestory atop South Podium (clearly visible on left in Photo 06!)
    z_sp_deck = Z_PODIUM_FASCIA_TOP - 0.31
    add_box(mesh, "SouthPodiumClerestory", -10.80, 10.60, -31.50, -21.20, z_sp_deck, 9.36, precast)
    add_box(mesh, "SouthPodiumClerestoryCap", -10.86, 10.66, -31.56, -21.14, 9.36, 9.46, precast)
    add_box(mesh, "SouthPodiumClerestoryLouver", -10.84, -10.78, -29.00, -23.70, 8.10, 9.10, spandrel)

    # 3. South-West Lower 1-Story Brick Service Annex honoring exact OSM SW wall notch lv[15..18]!
    # Main southern wing (Y in [-40.88, -35.52], full width X in [-14.58, +8.34]) + notched neck (Y in [-35.52, -33.88], X in [-13.54, +8.34])
    z_ax_deck = Z_ANNEX_FASCIA_TOP - 0.28  # 5.92 m recessed roof deck inside 0.28 m parapet
    pw_ax = 0.36
    # Southern wide section
    add_box(mesh, "SWAnnexPlinthMain", X_ANNEX_W, X_ANNEX_E, Y_ANNEX_S, Y_ANNEX_NOTCH_Y, 0.0, 0.28, floor_mat)
    add_box(mesh, "SWAnnexBrickMain", X_ANNEX_W, X_ANNEX_E, Y_ANNEX_S, Y_ANNEX_NOTCH_Y, 0.28, Z_ANNEX_BRICK_TOP, brick)
    add_box(mesh, "SWAnnexFasciaMain", X_ANNEX_W - 0.06, X_ANNEX_E + 0.06, Y_ANNEX_S - 0.06, Y_ANNEX_NOTCH_Y, Z_ANNEX_BRICK_TOP, z_ax_deck, precast)
    add_box(mesh, "SWAnnexRoofMain", X_ANNEX_W - 0.06 + pw_ax, X_ANNEX_E + 0.06 - pw_ax, Y_ANNEX_S - 0.06 + pw_ax, Y_ANNEX_NOTCH_Y, z_ax_deck, z_ax_deck + 0.03, roof_mat)
    add_box(mesh, "SWAnnexParapetW", X_ANNEX_W - 0.06, X_ANNEX_W - 0.06 + pw_ax, Y_ANNEX_S - 0.06, Y_ANNEX_NOTCH_Y, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)
    add_box(mesh, "SWAnnexParapetE", X_ANNEX_E + 0.06 - pw_ax, X_ANNEX_E + 0.06, Y_ANNEX_S - 0.06, Y_ANNEX_NOTCH_Y, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)
    add_box(mesh, "SWAnnexParapetS", X_ANNEX_W - 0.06 + pw_ax, X_ANNEX_E + 0.06 - pw_ax, Y_ANNEX_S - 0.06, Y_ANNEX_S - 0.06 + pw_ax, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)
    add_box(mesh, "SWAnnexParapetNotch", X_ANNEX_W - 0.06 + pw_ax, X_ANNEX_NOTCH_W - 0.06, Y_ANNEX_NOTCH_Y - pw_ax, Y_ANNEX_NOTCH_Y, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)
    # Notched connecting neck (Y in [-35.52, -33.88], inset X_ANNEX_NOTCH_W = -13.54 to match OSM lv[16..17]!)
    add_box(mesh, "SWAnnexPlinthNeck", X_ANNEX_NOTCH_W, X_ANNEX_E, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, 0.0, 0.28, floor_mat)
    add_box(mesh, "SWAnnexBrickNeck", X_ANNEX_NOTCH_W, X_ANNEX_E, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, 0.28, Z_ANNEX_BRICK_TOP, brick)
    add_box(mesh, "SWAnnexFasciaNeck", X_ANNEX_NOTCH_W - 0.06, X_ANNEX_E + 0.06, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, Z_ANNEX_BRICK_TOP, z_ax_deck, precast)
    add_box(mesh, "SWAnnexRoofNeck", X_ANNEX_NOTCH_W - 0.06 + pw_ax, X_ANNEX_E + 0.06 - pw_ax, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, z_ax_deck, z_ax_deck + 0.03, roof_mat)
    add_box(mesh, "SWAnnexNeckParapetW", X_ANNEX_NOTCH_W - 0.06, X_ANNEX_NOTCH_W - 0.06 + pw_ax, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)
    add_box(mesh, "SWAnnexNeckParapetE", X_ANNEX_E + 0.06 - pw_ax, X_ANNEX_E + 0.06, Y_ANNEX_NOTCH_Y, Y_ANNEX_N, z_ax_deck, Z_ANNEX_FASCIA_TOP, precast)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_upper_tower_and_screen(mesh, slots)
    build_rooftop_pergola(mesh, slots)
    build_twin_brick_towers_and_flues(mesh, slots)
    build_breezeway(mesh, slots)
    build_podium_wings(mesh, slots)
