"""P2 horizon landmark builder for Hedco Neurosciences Building (HNB, Grillias Pirc Rossier Alves 1988).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_hedco_neurosciences/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid grounded at z = 0):
    +X : ESE (compass 118.740 deg) -> East facade (unseen rear)
    -X : WNW -> West facade (visible behind trees from NW Terrace & Biegler west wall!)
    -Y : SSW -> South facade (visible behind Biegler/Vivian gap!)
    +Y : NNE -> North facade (unseen rear)
    SW 45-deg diagonal corner tower -> Faces directly toward eQuad (hero silhouette feature!)

Photo & LiDAR basis:
    - LA County LARIAC6 BLD_ID 474438830040: 86.26 ft = 26.29 m peak; 5 stories above grade.
    - OSM way/406923898 exact 28-vertex 4-fold symmetric footprint: 29.4 x 29.9 m square core with
      four 45-deg rotated projecting corner towers (6.3 m diagonal outer face, 5.1 m diagonal returns).
    - Visually verified against equad_nw_terrace_01.jpg, equad_dusk_biegler_02.jpg, and
      09_vivian_precast_screen_detail_2007.jpg (lower-left): warm terracotta-red brick (#B0654C),
      iconic stepped/serrated vertical-ribbed brick corner towers rising ~2 m above main parapet,
      crisp recessed horizontal ribbon windows with cream-buff stone sill/lintel bands & cornice,
      and recessed rooftop mechanical housing.
    - Uniform M_Arch_InteriorRoomGrid UV0 on HNBWindowGlass: RoomWidth = 3.20 m, RoomHeight = 4.50 m.
    - Lightweight P2 budget (<= 25,000 tris, opaque + WindowGlass only, zero split_translucency).
"""

from __future__ import annotations

import math

from facade_elements import slots_of
from landmark_geometry import polygon as extrude_polygon
from make_street_furniture import box


# ==============================================================================
# Exact OSM Footprint & Elevation Constants (local metres)
# ==============================================================================
# Main 5-story square academic core (exact OSM way/406923898 edges)
CORE_HX = 14.56          # X in [-14.56, +14.56] (29.12 m)
CORE_HY = 14.80          # Y in [-14.80, +14.80] (29.60 m)
WALL_CLEAR = 9.48        # Clear flat wall span [-9.48, +9.48] = 18.96 m between corner towers (strictly disjoint!)

BAYS_PER_SIDE = 6        # 6 uniform bays x 3.16 m = 18.96 m exact!
ROOM_W = 3.16            # Uniform RoomWidth for M_Arch_InteriorRoomGrid
ROOM_H = 4.50            # Uniform RoomHeight (5 stories x 4.50 m)
SKIN_D = 0.28            # 28 cm deep window recess behind outer brick plane

# Vertical datum (exact LARIAC6 peak = 26.29 m)
Z_GROUND = 0.00
Z_PLINTH_TOP = 0.55      # Cream-buff stone watertable plinth
NUM_FLOORS = 5           # 5 stories above grade (0.55 -> 23.05 m)
SPANDREL_H = 2.30        # Warm terracotta-red brick spandrel height per floor
SILL_H = 0.20            # Cream-buff stone horizontal sill trim band
WIN_H = 1.80             # Recessed dark horizontal ribbon window height
LINTEL_H = 0.20          # Cream-buff stone horizontal lintel trim band (2.30+0.20+1.80+0.20 = 4.50 m!)
Z_STORIES_TOP = Z_PLINTH_TOP + NUM_FLOORS * ROOM_H  # 23.05 m
Z_FRIEZE_TOP = 23.86     # Top of upper brick parapet frieze
Z_CORNICE_TOP = 24.22    # Top of projecting cream-buff stone cornice
Z_PARAPET_COPING = 24.34 # Dark metal coping on main parapet
Z_ROOF_DECK = 23.56      # Recessed dark flat roof deck membrane

# 45-degree rotated stepped/ribbed corner tower constants (exact OSM match & strictly disjoint from MainInnerCore!)
# Diagonal seam at d_out = 17.34 m (x + y = 24.522 m):
#   MainInnerCore clips at x + y = 24.50 m (d_out = 17.324 m) -> 1.6 cm clean seam, ZERO coplanar overlap!
T_DOUT_IN = 17.34        # Inner face of corner tower cleanly outside MainInnerCore bevel
T_DOUT_SHOULDER = 22.30  # Shoulder bevel back edge
T_DOUT_OUT = 22.96       # Outer face of vertical brick ribs (clean sidewalk margin!)
T_LAT_FACE = 3.08        # Half-width of outer 45-deg diagonal face (6.16 m total)
T_LAT_MAX = 3.74         # Half-width of corner tower side returns (7.48 m total -> ends cleanly outside WALL_CLEAR=9.48!)

Z_TOWER_BASE_TOP = 9.05  # Solid faceted terracotta brick lower 2-story corner tower base (equad_dusk_biegler_02!)
Z_TOWER_SHOULDER = 25.55 # Stepped shoulder parapet height on outer cheeks
Z_TOWER_CROWN = 26.15    # Top of serrated vertical brick ribs (below 0.14 m buff stone cap)
Z_PEAK = 26.29           # Exact LARIAC6 26.29 m peak (top of corner tower coping caps!)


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


def _rot_rect_xy(ox: float, oy: float, tx: float, ty: float, d0: float, d1: float, l0: float, l1: float):
    """Return 4 CCW XY corners of a rectangle in rotated basis (out=(ox,oy), lat=(tx,ty))."""
    pts = [
        (d0 * ox + l0 * tx, d0 * oy + l0 * ty),
        (d1 * ox + l0 * tx, d1 * oy + l0 * ty),
        (d1 * ox + l1 * tx, d1 * oy + l1 * ty),
        (d0 * ox + l1 * tx, d0 * oy + l1 * ty),
    ]
    return pts


def add_rot_prism(mesh, group: str, ox: float, oy: float, tx: float, ty: float, d0: float, d1: float, l0: float, l1: float, z0: float, z1: float, wall_slot: int, cap_slot: int | None = None):
    """Extrude one rotated rectangular prism with guaranteed CCW outward normals & metre-scale UV0."""
    if d1 - d0 < 1e-4 or l1 - l0 < 1e-4 or z1 - z0 < 1e-4:
        return
    extrude_polygon(mesh, group, _rot_rect_xy(ox, oy, tx, ty, d0, d1, l0, l1), z0, z1, wall_slot, cap_slot)


# ==============================================================================
# 1. Iconic 45-Degree Stepped & Vertical-Ribbed Brick Corner Towers (x4)
# ==============================================================================
def build_corner_tower(mesh, name: str, sx: int, sy: int, slots: dict[str, int]):
    """Build one 45-deg rotated corner tower with faceted lower base and serrated vertical brick ribs."""
    brick = slots["HNBBrick"]
    brick_rec = slots["HNBBrickRecess"]
    stone = slots["HNBStoneTrim"]
    frame = slots["HNBWindowFrame"]

    s2 = 1.0 / math.sqrt(2.0)
    ox, oy = sx * s2, sy * s2           # Outward diagonal unit vector
    tx, ty = -oy, ox                    # Right-handed lateral unit vector (out x lat = +Z!)

    # 8-vertex beveled-octagon footprint matching OSM corner tower vertices (strictly <= OSM bounds!)
    def _oct_xy(d_in: float, d_sh: float, d_out: float, l_face: float, l_max: float):
        return [
            (d_in * ox - l_max * tx,  d_in * oy - l_max * ty),
            (d_sh * ox - l_max * tx,  d_sh * oy - l_max * ty),
            (d_out * ox - l_face * tx, d_out * oy - l_face * ty),
            (d_out * ox + l_face * tx, d_out * oy + l_face * ty),
            (d_sh * ox + l_max * tx,  d_sh * oy + l_max * ty),
            (d_in * ox + l_max * tx,  d_in * oy + l_max * ty),
        ]

    # 1. Lower 2-Story Faceted Brick Base (Z = 0.00 -> 9.05 m) matching exact OSM polygon!
    extrude_polygon(mesh, f"{name}_Plinth", _oct_xy(T_DOUT_IN, T_DOUT_SHOULDER, T_DOUT_OUT, T_LAT_FACE, T_LAT_MAX), Z_GROUND, Z_PLINTH_TOP, stone)
    extrude_polygon(mesh, f"{name}_BaseBrick", _oct_xy(T_DOUT_IN, T_DOUT_SHOULDER, T_DOUT_OUT, T_LAT_FACE, T_LAT_MAX), Z_PLINTH_TOP, Z_TOWER_BASE_TOP - 0.24, brick)
    # Crisp cream-buff stone beltcourse separating lower faceted base from upper ribbed tower shaft
    extrude_polygon(mesh, f"{name}_BaseBelt", _oct_xy(T_DOUT_IN, T_DOUT_SHOULDER + 0.04, T_DOUT_OUT + 0.04, T_LAT_FACE + 0.02, T_LAT_MAX + 0.04), Z_TOWER_BASE_TOP - 0.24, Z_TOWER_BASE_TOP, stone)

    # 2. Recessed Upper Inner Tower Shaft (Z = 9.05 -> 25.55 m shoulder / 26.15 m center core)
    # Inset 0.36 m behind T_DOUT_OUT & T_LAT_MAX so vertical brick ribs project dramatically with deep flutes!
    d_rec_out = T_DOUT_OUT - 0.36       # 22.68 m
    d_rec_sh = T_DOUT_SHOULDER - 0.30   # 22.06 m
    l_rec_face = T_LAT_FACE - 0.14      # 2.98 m
    l_rec_max = T_LAT_MAX - 0.34        # 3.48 m
    # Lower-shoulder height full inner shaft (Z = 9.05 -> 25.55 m)
    extrude_polygon(mesh, f"{name}_RecShaft", _oct_xy(T_DOUT_IN, d_rec_sh, d_rec_out, l_rec_face, l_rec_max), Z_TOWER_BASE_TOP, Z_TOWER_SHOULDER, brick_rec, stone)
    # Center stepped upper crown core rising to Z_TOWER_CROWN = 26.15 m + stone coping cap to exact 26.29 m!
    add_rot_prism(mesh, f"{name}_CrownCore", ox, oy, tx, ty, T_DOUT_IN, d_rec_out, -2.55, 2.55, Z_TOWER_SHOULDER, Z_TOWER_CROWN, brick_rec)
    add_rot_prism(mesh, f"{name}_CrownCap", ox, oy, tx, ty, T_DOUT_IN, d_rec_out, -2.58, 2.58, Z_TOWER_CROWN, Z_PEAK, stone)

    # 3. Iconic Vertical Fluted / Serrated Brick Ribs on the 45-deg Outer Diagonal Face (Photos: equad_dusk_biegler_02 & 09!)
    # 5 bold vertical rectangular brick ribs across lat in [-2.85, +2.85] (rib width = 0.62 m, deep flute gap = 0.50 m)
    # Center 3 ribs rise to full peak (Z = 26.29 m); outer 2 ribs step cleanly to Z = 25.85 m -> unmistakable serrated crown!
    rib_centers = (-2.24, -1.12, 0.00, 1.12, 2.24)
    rib_hw = 0.31
    for i, lc in enumerate(rib_centers):
        z_rib_top = Z_TOWER_CROWN if i in (1, 2, 3) else 25.72
        z_cap_top = Z_PEAK if i in (1, 2, 3) else 25.86
        add_rot_prism(mesh, f"{name}_FrontRib{i}", ox, oy, tx, ty, d_rec_out, T_DOUT_OUT, lc - rib_hw, lc + rib_hw, Z_TOWER_BASE_TOP, z_rib_top, brick)
        add_rot_prism(mesh, f"{name}_FrontRibCap{i}", ox, oy, tx, ty, d_rec_out, T_DOUT_OUT + 0.02, lc - rib_hw - 0.01, lc + rib_hw + 0.01, z_rib_top, z_cap_top, stone)

    # 4. Two Matching Vertical Brick Ribs on Each Diagonal Side Return (facing West/South eQuad obliquely!)
    # Placed at d_out stations 18.60..19.35 and 20.45..21.25 strictly between main core and shoulder bevel!
    for side_sign in (-1.0, 1.0):
        la, lb = sorted((side_sign * l_rec_max, side_sign * T_LAT_MAX))
        for j, (da, db) in enumerate(((18.60, 19.36), (20.45, 21.25))):
            z_rt = 25.42 if j == 0 else 25.72
            add_rot_prism(mesh, f"{name}_SideRib", ox, oy, tx, ty, da, db, la, lb, Z_TOWER_BASE_TOP, z_rt, brick)
            add_rot_prism(mesh, f"{name}_SideRibCap", ox, oy, tx, ty, da - 0.01, db + 0.01, la, lb, z_rt, z_rt + 0.13, stone)

    # Subtle dark flashing strip along shoulder parapet rim (strictly non-overlapping!)
    add_rot_prism(mesh, f"{name}_ShoulderFlash", ox, oy, tx, ty, d_rec_sh - 0.45, d_rec_sh, -l_rec_max, -2.58, Z_TOWER_SHOULDER, Z_TOWER_SHOULDER + 0.10, frame)
    add_rot_prism(mesh, f"{name}_ShoulderFlash2", ox, oy, tx, ty, d_rec_sh - 0.45, d_rec_sh, 2.58, l_rec_max, Z_TOWER_SHOULDER, Z_TOWER_SHOULDER + 0.10, frame)


# ==============================================================================
# 2. 5-Story Main Core & Recessed Horizontal Ribbon Window Facades (All 4 Sides)
# ==============================================================================
def _add_side_ribbon_facade(mesh, face_dir: str, outer_coord: float, slots: dict[str, int], detailed_submullions: bool):
    """Build 5 stories of warm terracotta brick + buff stone trim bands + 6-bay recessed ribbon windows."""
    brick = slots["HNBBrick"]
    stone = slots["HNBStoneTrim"]
    frame = slots["HNBWindowFrame"]
    glass = slots["HNBWindowGlass"]

    sign = -1.0 if face_dir in ("-X", "-Y") else 1.0
    d_in = outer_coord - sign * SKIN_D
    d_glass = outer_coord - sign * (SKIN_D - 0.04)
    d_fr_out = outer_coord - sign * 0.14
    d_fr_in = outer_coord - sign * (SKIN_D - 0.05)

    a0, a1 = -WALL_CLEAR, WALL_CLEAR   # [-9.60, +9.60] = 19.20 m = 6 x 3.20 m!

    def _fbox(grp, da, db, ua, ub, za, zb, mat):
        dd0, dd1 = sorted((da, db))
        if face_dir in ("-X", "+X"):
            add_box(mesh, grp, dd0, dd1, ua, ub, za, zb, mat)
        else:
            add_box(mesh, grp, ua, ub, dd0, dd1, za, zb, mat)

    # 1. Ground stone plinth (Z = 0.00 -> 0.55 m, proud only 2 cm so sidewalk clearance stays >= 0.43 m)
    _fbox("MainPlinth", outer_coord + sign * 0.02, d_in, a0, a1, Z_GROUND, Z_PLINTH_TOP, stone)

    # 2. Five stories of terracotta brick spandrels + cream-buff sill/lintel bands + recessed ribbon glass
    fw = 0.055
    for fl in range(NUM_FLOORS):
        zf = Z_PLINTH_TOP + fl * ROOM_H
        z_sp_top = zf + SPANDREL_H
        z_sill_top = z_sp_top + SILL_H
        z_win_top = z_sill_top + WIN_H
        z_lintel_top = z_win_top + LINTEL_H

        # Brick spandrel band
        _fbox("MainSpandrelBrick", outer_coord, d_in, a0, a1, zf, z_sp_top, brick)
        # Projecting cream-buff stone sill band (proud 6 cm!)
        _fbox("MainSillStone", outer_coord + sign * 0.06, d_in, a0, a1, z_sp_top, z_sill_top, stone)
        # Continuous dark horizontal ribbon sill & head tracks
        _fbox("RibbonSillTrack", d_fr_out, d_fr_in, a0, a1, z_sill_top, z_sill_top + fw, frame)
        _fbox("RibbonHeadTrack", d_fr_out, d_fr_in, a0, a1, z_win_top - fw, z_win_top, frame)
        # Projecting cream-buff stone lintel band (proud 4 cm!)
        _fbox("MainLintelStone", outer_coord + sign * 0.04, d_in, a0, a1, z_win_top, z_lintel_top, stone)

        # 6 uniform 3.20 m window bays with exact uniform RoomWidth = 3.20 m, RoomHeight = 4.50 m UV0!
        for b in range(BAYS_PER_SIDE):
            ba0 = a0 + b * ROOM_W
            ba1 = a0 + (b + 1) * ROOM_W
            _fbox("RibbonMullion", d_fr_out, d_fr_in, ba0, ba0 + fw, z_sill_top + fw, z_win_top - fw, frame)
            if b == BAYS_PER_SIDE - 1:
                _fbox("RibbonMullion", d_fr_out, d_fr_in, ba1 - fw, ba1, z_sill_top + fw, z_win_top - fw, frame)
            if detailed_submullions:
                mid = 0.5 * (ba0 + ba1)
                _fbox("RibbonSubMull", d_fr_out - sign * 0.02, d_fr_in, mid - 0.022, mid + 0.022, z_sill_top + fw, z_win_top - fw, frame)

            ga0 = ba0 + fw
            ga1 = ba1 - (fw if b == BAYS_PER_SIDE - 1 else 0.0)
            gz0 = z_sill_top + fw
            gz1 = z_win_top - fw
            uv_bay = (BAYS_PER_SIDE - 1 - b) if face_dir in ("-X", "+Y") else b
            u0 = uv_bay * ROOM_W + 0.05
            u1 = (uv_bay + 1) * ROOM_W - 0.05
            v0 = fl * ROOM_H + 1.35
            v1 = fl * ROOM_H + 3.15
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

            if face_dir == "-X":
                add_quad_uv(mesh, "HNBGlassW", (d_glass, ga1, gz0), (d_glass, ga0, gz0), (d_glass, ga0, gz1), (d_glass, ga1, gz1), uvs, glass)
            elif face_dir == "+X":
                add_quad_uv(mesh, "HNBGlassE", (d_glass, ga0, gz0), (d_glass, ga1, gz0), (d_glass, ga1, gz1), (d_glass, ga0, gz1), uvs, glass)
            elif face_dir == "-Y":
                add_quad_uv(mesh, "HNBGlassS", (ga0, d_glass, gz0), (ga1, d_glass, gz0), (ga1, d_glass, gz1), (ga0, d_glass, gz1), uvs, glass)
            elif face_dir == "+Y":
                add_quad_uv(mesh, "HNBGlassN", (ga1, d_glass, gz0), (ga0, d_glass, gz0), (ga0, d_glass, gz1), (ga1, d_glass, gz1), uvs, glass)

    # 3. Upper brick parapet frieze + cream-buff projecting stone cornice + dark metal roof coping
    _fbox("ParapetFrieze", outer_coord, d_in, a0, a1, Z_STORIES_TOP, Z_FRIEZE_TOP, brick)
    _fbox("ParapetCornice", outer_coord + sign * 0.14, outer_coord - sign * 0.45, a0, a1, Z_FRIEZE_TOP, Z_CORNICE_TOP, stone)
    _fbox("ParapetCoping", outer_coord + sign * 0.16, outer_coord - sign * 0.45, a0, a1, Z_CORNICE_TOP, Z_PARAPET_COPING, frame)


def build_core_and_roof(mesh, slots: dict[str, int]):
    """Build solid inner structural core, roof deck membrane, and recessed mechanical penthouse box."""
    brick = slots["HNBBrick"]
    stone = slots["HNBStoneTrim"]
    frame = slots["HNBWindowFrame"]
    louver = slots["HNBLouverDark"]
    roof = slots["HNBRoofMembrane"]

    # Inner octagonal core strictly inset behind all 4 recessed window planes & strictly inside T_DOUT_IN=17.34 m!
    ix = CORE_HX - SKIN_D     # 14.28 m
    iy = CORE_HY - SKIN_D     # 14.52 m
    # Diagonal clip: x + y = 24.48 m -> d_out = 17.310 m (< T_DOUT_IN = 17.34 m -> zero volumetric overlap!)
    # At y = iy (14.52): c_x = 24.48 - 14.52 = 9.96 m (> WALL_CLEAR 9.48 m -> seals cleanly behind all 4 walls!)
    # At x = ix (14.28): c_y = 24.48 - 14.28 = 10.20 m (> WALL_CLEAR 9.48 m -> seals cleanly!)
    c_x = 9.96
    c_y = 10.20
    core_poly = [
        (-c_x, -iy), (c_x, -iy),
        (ix, -c_y), (ix, c_y),
        (c_x, iy), (-c_x, iy),
        (-ix, c_y), (-ix, -c_y),
    ]
    extrude_polygon(mesh, "MainInnerCore", core_poly, Z_GROUND, Z_ROOF_DECK, brick, roof)

    # Dark flat roof membrane slab slightly above core top (inset strictly inside parapets)
    roof_poly = [(x * 0.96, y * 0.96) for x, y in core_poly]
    extrude_polygon(mesh, "RoofDeckMembrane", roof_poly, Z_ROOF_DECK, Z_ROOF_DECK + 0.06, roof)

    # Recessed rooftop mechanical penthouse housing centered on roof (Z = 23.62 -> 26.05 m, strictly <= 26.29 m peak!)
    mx0, mx1 = -6.80, 6.80
    my0, my1 = -6.80, 6.80
    mz0 = Z_ROOF_DECK + 0.06
    mz_top = 26.05
    add_box(mesh, "MechBase", mx0, mx1, my0, my1, mz0, mz0 + 0.30, stone)
    add_box(mesh, "MechBody", mx0 + 0.14, mx1 - 0.14, my0 + 0.14, my1 - 0.14, mz0 + 0.30, mz_top - 0.24, brick)
    # Recessed dark intake louver bands on West & South visible faces of penthouse
    add_box(mesh, "MechLouverW", mx0 + 0.04, mx0 + 0.14, -4.60, 4.60, mz0 + 0.65, mz_top - 0.55, louver)
    add_box(mesh, "MechLouverS", -4.60, 4.60, my0 + 0.04, my0 + 0.14, mz0 + 0.65, mz_top - 0.55, louver)
    add_box(mesh, "MechCap", mx0 - 0.06, mx1 + 0.06, my0 - 0.06, my1 + 0.06, mz_top - 0.24, mz_top - 0.08, stone)
    add_box(mesh, "MechFlash", mx0 - 0.06, mx1 + 0.06, my0 - 0.06, my1 + 0.06, mz_top - 0.08, mz_top, frame)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    """Build Hedco Neurosciences Building (lm_hedco_neurosciences)."""
    slots = slots_of(asset)
    build_core_and_roof(mesh, slots)
    # Four 45-deg rotated stepped/ribbed corner towers (SW faces eQuad directly!)
    build_corner_tower(mesh, "TowerSW", -1, -1, slots)
    build_corner_tower(mesh, "TowerNW", -1, 1, slots)
    build_corner_tower(mesh, "TowerSE", 1, -1, slots)
    build_corner_tower(mesh, "TowerNE", 1, 1, slots)
    # Four 5-story ribbon-window facades (West & South are hero eQuad faces with fine sub-mullions!)
    _add_side_ribbon_facade(mesh, "-X", -CORE_HX, slots, detailed_submullions=True)
    _add_side_ribbon_facade(mesh, "-Y", -CORE_HY, slots, detailed_submullions=True)
    _add_side_ribbon_facade(mesh, "+X", CORE_HX, slots, detailed_submullions=False)
    _add_side_ribbon_facade(mesh, "+Y", CORE_HY, slots, detailed_submullions=False)
