"""P2 horizon landmark builder for Robert Glenn Rapp Engineering Research Building (RRB, 1957-1958).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_rapp_hall/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid grounded at z = 0):
    +X : ESE toward Stabler Hall (compass 117.775 deg) -> East unseen party/service wall
    -X : WNW toward Watt Way & Vivian Hall open ground breezeway -> West HERO facade
    +Y : NNE toward Alumni Plaza / Hall Building (compass 27.775 deg) -> North return facade
    -Y : SSW toward Loker / Stauffer Lecture Hall (compass 207.775 deg) -> South return facade

Design basis:
    - Exact 2-story height = 10.00 m (rejecting merged LARIAC value; verified via Vivian Hall breezeway photos
      01_vivian_west_equad_axial_day_2016.jpg, 03_vivian_west_equad_twilight_2014.jpg, equad_lawn_vivian_01.jpg).
    - Exact 15-vertex OSM way/442277358 footprint (sidewalk clearance >= 0.43 m, zero overlap with Stabler Hall).
    - Uniform M_Arch_InteriorRoomGrid UV0 on RappWindowGlass: RoomWidth = 3.60 m, RoomHeight = 4.60 m.
    - Lightweight P2 budget (<= 25,000 tris, opaque + WindowGlass only, zero split_translucency).
    - Strictly non-overlapping boxes: stone sills/lintels occupy dedicated vertical masonry courses;
      cornice/coping/stringcourse rings terminate cleanly at orthogonal joints with zero coplanar faces.
"""

from __future__ import annotations

from facade_elements import slots_of
from make_street_furniture import box


# ==============================================================================
# Exact OSM Footprint & Elevation Constants (local metres)
# ==============================================================================
X_WEST = -22.14          # West hero facade outer brick plane (OSM v12=-22.214, v13=-22.145)
X_EAST_MAIN = 22.08      # Main east wall (OSM v4=22.105, v5=22.065)
X_EAST_NE = 22.40        # NE party-wall strip abutting Stabler Hall (OSM v0=22.413, v14=22.439)
X_EAST_BAY = 24.02       # East projecting service bay (OSM v2=24.047, v3=24.037)

Y_NORTH = 16.66          # North facade outer brick plane (OSM v13=16.665, v14=16.738)
Y_SOUTH_MAIN = -16.25    # Recessed south facade segments (OSM v6=-16.195, v9=-16.322, v10=-16.337)
Y_SOUTH_SW = -17.60      # SW projecting corner bay (OSM v11=-17.613, v12=-17.621)
Y_SOUTH_MID = -17.74     # South-center projecting bay (OSM v7=-17.762, v8=-17.775)

SKIN_D = 0.28            # 28 cm deep brick reveal around every recessed window
SILL_H = 0.11            # Dedicated stone sill course height below window opening
LINTEL_H = 0.12          # Dedicated stone lintel course height above window opening

# Vertical datum (strictly 10.00 m total height, 2 stories)
Z_GROUND = 0.00
Z_PLINTH_TOP = 0.46      # Light concrete watertable plinth
Z_F1_SILL = 1.16         # 1F paired window sill
Z_F1_HEAD = 3.86         # 1F paired window head (2.70 m tall opening)
Z_BAND_BOT = 4.64        # Mid-floor buff concrete stringcourse bottom
Z_BAND_TOP = 5.14        # Mid-floor buff concrete stringcourse top (0.50 m tall)
Z_F2_SILL = 5.76         # 2F paired window sill (exact +4.60 m above 1F sill)
Z_F2_HEAD = 8.46         # 2F paired window head (exact +4.60 m above 1F head)
Z_CORNICE_BOT = 9.20     # Roof buff cornice bottom
Z_CORNICE_TOP = 9.86     # Roof buff cornice top (0.66 m stepped concrete cornice)
Z_PEAK = 10.00           # Top of dark bronze roof coping flashing (exact 10.00 m)
Z_ROOF_DECK = 9.48       # Recessed dark flat roof membrane

# Uniform Room Grid for M_Arch_InteriorRoomGrid
ROOM_W = 3.60            # 3.60 m bay pitch (each paired-window bay = 1 coherent office room)
ROOM_H = 4.60            # 4.60 m story-to-story pitch

# West hero facade: 9 bays x 3.60 m = 32.40 m centered in [-17.60, +16.66] (34.26 m)
WEST_BAYS = 9
Y_WEST_BAY0 = -16.67     # Leaves 0.93 m solid brick corner piers at both S & N ends

# North & South western return zones (visible obliquely from Watt Way & breezeway)
NS_RETURN_BAYS = 6       # 6 bays x 3.60 m = 21.60 m along X in [-21.20, +0.40]
X_NS_BAY0 = -21.20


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


# ==============================================================================
# Paired Mid-Century Window Unit (Dedicated Sill/Lintel Courses + Dark Frame)
# ==============================================================================
def _add_window_pane(
    mesh,
    face_dir: str,
    outer_coord: float,
    a0: float,
    a1: float,
    z0: float,
    z1: float,
    u0: float,
    u1: float,
    v0: float,
    v1: float,
    slots: dict[str, int],
):
    """Build one recessed dark-frame window pane with outward-normal RappWindowGlass quad."""
    frame_mat = slots["RappWindowFrame"]
    glass_mat = slots["RappWindowGlass"]

    fw = 0.055          # 5.5 cm perimeter dark anodized aluminum frame
    sign = -1.0 if face_dir in ("-X", "-Y") else 1.0
    d_fr_out = outer_coord - sign * 0.12
    d_fr_in = outer_coord - sign * 0.21
    d_glass = outer_coord - sign * 0.22
    df0, df1 = sorted((d_fr_out, d_fr_in))

    z_transom = z0 + (z1 - z0) * 0.68
    z_hopper = z0 + (z1 - z0) * 0.24
    bt = 0.042

    def _fbox(u_a, u_b, za, zb):
        if face_dir in ("-X", "+X"):
            add_box(mesh, "WinFrame", df0, df1, u_a, u_b, za, zb, frame_mat)
        else:
            add_box(mesh, "WinFrame", u_a, u_b, df0, df1, za, zb, frame_mat)

    # 4 perimeter rails + 2 horizontal muntins (strictly non-overlapping!)
    _fbox(a0, a1, z0, z0 + fw)
    _fbox(a0, a1, z1 - fw, z1)
    _fbox(a0, a0 + fw, z0 + fw, z1 - fw)
    _fbox(a1 - fw, a1, z0 + fw, z1 - fw)
    _fbox(a0 + fw, a1 - fw, z_transom - bt * 0.5, z_transom + bt * 0.5)
    _fbox(a0 + fw, a1 - fw, z_hopper - bt * 0.5, z_hopper + bt * 0.5)

    # Single clean outward-normal glass quad strictly inside the perimeter frame
    ga0, ga1 = a0 + fw, a1 - fw
    gz0, gz1 = z0 + fw, z1 - fw
    uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if face_dir == "-X":
        add_quad_uv(mesh, "RappGlassW", (d_glass, ga1, gz0), (d_glass, ga0, gz0), (d_glass, ga0, gz1), (d_glass, ga1, gz1), uvs, glass_mat)
    elif face_dir == "+X":
        add_quad_uv(mesh, "RappGlassE", (d_glass, ga0, gz0), (d_glass, ga1, gz0), (d_glass, ga1, gz1), (d_glass, ga0, gz1), uvs, glass_mat)
    elif face_dir == "-Y":
        add_quad_uv(mesh, "RappGlassS", (ga0, d_glass, gz0), (ga1, d_glass, gz0), (ga1, d_glass, gz1), (ga0, d_glass, gz1), uvs, glass_mat)
    elif face_dir == "+Y":
        add_quad_uv(mesh, "RappGlassN", (ga1, d_glass, gz0), (ga0, d_glass, gz0), (ga0, d_glass, gz1), (ga1, d_glass, gz1), uvs, glass_mat)


def _add_paired_bay_wall(
    mesh,
    face_dir: str,
    outer_coord: float,
    b0: float,
    b1: float,
    z_floor_bot: float,
    z_sill: float,
    z_head: float,
    z_floor_top: float,
    bay_uv_idx: int,
    floor_idx: int,
    slots: dict[str, int],
):
    """Build one 3.60 m wide brick bay with paired recessed windows + dedicated sill/lintel stone courses."""
    brick = slots["RappBrick"]
    trim = slots["RappBuffTrim"]
    sign = -1.0 if face_dir in ("-X", "-Y") else 1.0
    x_in = outer_coord - sign * SKIN_D
    d0, d1 = sorted((outer_coord, x_in))
    ds0, ds1 = sorted((outer_coord + sign * 0.05, x_in))
    dl0, dl1 = sorted((outer_coord + sign * 0.02, x_in))

    def _box_dir(grp, da, db, a, b, za, zb, mat):
        if face_dir in ("-X", "+X"):
            add_box(mesh, grp, da, db, a, b, za, zb, mat)
        else:
            add_box(mesh, grp, a, b, da, db, za, zb, mat)

    # Paired window span inside 3.60 m bay:
    # [0.00..0.68] pier | [0.68..1.66] win A | [1.66..1.94] center pier | [1.94..2.92] win B | [2.92..3.60] pier
    pA0 = b0 + 0.68
    pA1 = pA0 + 0.98
    pB0 = pA1 + 0.28
    pB1 = pB0 + 0.98
    # Unified sill & lintel spanning across the paired window group (+5 cm cheek bearing each side)
    s0 = pA0 - 0.05
    s1 = pB1 + 0.05

    # 1. Lower brick spandrel strictly below sill course
    _box_dir("BrickSkin", d0, d1, b0, b1, z_floor_bot, z_sill - SILL_H, brick)
    # 2. Sill course band [z_sill - SILL_H, z_sill]: flanking brick + continuous projecting buff sill stone
    _box_dir("BrickSkin", d0, d1, b0, s0, z_sill - SILL_H, z_sill, brick)
    _box_dir("WinSill", ds0, ds1, s0, s1, z_sill - SILL_H, z_sill, trim)
    _box_dir("BrickSkin", d0, d1, s1, b1, z_sill - SILL_H, z_sill, brick)
    # 3. Window zone [z_sill, z_head]: 3 vertical brick piers strictly between openings
    _box_dir("BrickSkin", d0, d1, b0, pA0, z_sill, z_head, brick)
    _box_dir("BrickSkin", d0, d1, pA1, pB0, z_sill, z_head, brick)
    _box_dir("BrickSkin", d0, d1, pB1, b1, z_sill, z_head, brick)
    # 4. Lintel course band [z_head, z_head + LINTEL_H]: flanking brick + continuous buff lintel bar
    _box_dir("BrickSkin", d0, d1, b0, s0, z_head, z_head + LINTEL_H, brick)
    _box_dir("WinLintel", dl0, dl1, s0, s1, z_head, z_head + LINTEL_H, trim)
    _box_dir("BrickSkin", d0, d1, s1, b1, z_head, z_head + LINTEL_H, brick)
    # 5. Upper brick spandrel strictly above lintel course
    _box_dir("BrickSkin", d0, d1, b0, b1, z_head + LINTEL_H, z_floor_top, brick)

    # Exact uniform RoomWidth=3.60 m, RoomHeight=4.60 m UV0 so paired windows light up as one room!
    u_base = bay_uv_idx * ROOM_W
    v_base = floor_idx * ROOM_H
    v0 = v_base + 0.72
    v1 = v_base + 3.42
    if face_dir in ("-X", "+Y"):
        uB0, uB1 = u_base + 0.68, u_base + 1.66
        uA0, uA1 = u_base + 1.94, u_base + 2.92
    else:
        uA0, uA1 = u_base + 0.68, u_base + 1.66
        uB0, uB1 = u_base + 1.94, u_base + 2.92

    _add_window_pane(mesh, face_dir, outer_coord, pA0, pA1, z_sill, z_head, uA0, uA1, v0, v1, slots)
    _add_window_pane(mesh, face_dir, outer_coord, pB0, pB1, z_sill, z_head, uB0, uB1, v0, v1, slots)


# ==============================================================================
# 1. Core Structural Volume & Exact OSM Rear/Side Notches
# ==============================================================================
def build_core_and_notches(mesh, slots: dict[str, int]):
    """Build solid inner masonry core + unseen east/south OSM notches + recessed roof deck."""
    brick = slots["RappBrick"]
    plinth = slots["RappPlinthConcrete"]
    trim = slots["RappBuffTrim"]
    coping = slots["RappRoofCoping"]
    roof_mat = slots["RappRoofMembrane"]

    x_w_in = X_WEST + SKIN_D              # -21.86
    y_n_in = Y_NORTH - SKIN_D             # +16.38
    y_s_in = Y_SOUTH_MAIN + SKIN_D        # -15.97
    x_ns_end = X_NS_BAY0 + NS_RETURN_BAYS * ROOM_W  # +0.40

    # Solid inner brick core behind all recessed window zones (Z = 0.00 -> 9.48 m)
    add_box(mesh, "CoreMain", x_w_in, X_EAST_MAIN, y_s_in, y_n_in, Z_GROUND, Z_ROOF_DECK, brick)

    # Unseen East half of North skin (X in [0.40, 22.08], Y in [16.38, 16.66])
    add_box(mesh, "NorthEastPlinth", x_ns_end, X_EAST_MAIN, y_n_in, Y_NORTH + 0.02, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "NorthEastWall1F", x_ns_end, X_EAST_MAIN, y_n_in, Y_NORTH, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "NorthEastWall2F", x_ns_end, X_EAST_MAIN, y_n_in, Y_NORTH, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    # Unseen East half of South skin (X in [0.40, 22.08], Y in [-16.25, -15.97])
    add_box(mesh, "SouthEastPlinth", x_ns_end, X_EAST_MAIN, Y_SOUTH_MAIN - 0.02, y_s_in, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "SouthEastWall1F", x_ns_end, X_EAST_MAIN, Y_SOUTH_MAIN, y_s_in, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "SouthEastWall2F", x_ns_end, X_EAST_MAIN, Y_SOUTH_MAIN, y_s_in, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    # Exact OSM NE strip abutting Stabler Hall (X in [22.08, 22.40], Y in [4.87, 16.66]) -> 0.00 m overlap!
    add_box(mesh, "EastNEStrip", X_EAST_MAIN, X_EAST_NE, 4.87, Y_NORTH, Z_GROUND, Z_CORNICE_BOT, brick)
    add_box(mesh, "EastNECornice", X_EAST_MAIN, X_EAST_NE, 4.87, Y_NORTH, Z_CORNICE_BOT, Z_CORNICE_TOP, trim)
    add_box(mesh, "EastNECoping", X_EAST_MAIN, X_EAST_NE, 4.87, Y_NORTH, Z_CORNICE_TOP, Z_PEAK, coping)

    # Exact OSM East projecting service bay (v1..v4: X in [22.08, 24.02], Y in [2.13, 4.87])
    add_box(mesh, "EastServiceBay", X_EAST_MAIN, X_EAST_BAY, 2.13, 4.87, Z_GROUND, Z_CORNICE_BOT, brick)
    add_box(mesh, "EastServiceCornice", X_EAST_MAIN, X_EAST_BAY, 2.13, 4.87, Z_CORNICE_BOT, Z_CORNICE_TOP, trim)
    add_box(mesh, "EastServiceCoping", X_EAST_MAIN, X_EAST_BAY, 2.13, 4.87, Z_CORNICE_TOP, Z_PEAK, coping)

    # Exact OSM South-West projecting corner bay (v10..v12: X in [-21.86, -17.32], Y in [-17.60, -15.97])
    add_box(mesh, "SouthWestPlinth", x_w_in, -17.32, Y_SOUTH_SW - 0.02, y_s_in, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "SouthWestBay1F", x_w_in, -17.32, Y_SOUTH_SW, y_s_in, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "SouthWestBay2F", x_w_in, -17.32, Y_SOUTH_SW, y_s_in, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    # Exact OSM South-Center projecting bay (v6..v9: X in [-5.20, +5.49], Y in [-17.74, -16.25])
    add_box(mesh, "SouthMidPlinth", -5.20, 5.49, Y_SOUTH_MID - 0.02, Y_SOUTH_MAIN - 0.02, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "SouthMidBay1F", -5.20, 5.49, Y_SOUTH_MID, Y_SOUTH_MAIN, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "SouthMidBay2F", -5.20, 5.49, Y_SOUTH_MID, Y_SOUTH_MAIN, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    # Recessed dark flat roof deck membrane (Z = 9.48 -> 9.54 m, strictly inside parapet ring)
    add_box(mesh, "RoofMembrane", X_WEST + 0.50, X_EAST_MAIN - 0.50, Y_SOUTH_MAIN + 0.50, Y_NORTH - 0.50, Z_ROOF_DECK, Z_ROOF_DECK + 0.06, roof_mat)

    # Subtle recessed rooftop HVAC boxes centered well back from skyline edges (strictly <= 9.94 m)
    add_box(mesh, "RoofHVAC1", -6.0, 2.0, 2.0, 8.0, Z_ROOF_DECK + 0.06, 9.92, roof_mat)
    add_box(mesh, "RoofHVAC2", 6.0, 14.0, -7.0, -1.0, Z_ROOF_DECK + 0.06, 9.94, roof_mat)


# ==============================================================================
# 2. West Hero Facade (Directly Visible Through Vivian Hall Open Breezeway)
# ==============================================================================
def build_west_hero_facade(mesh, slots: dict[str, int]):
    """Build 2-story red-brick west facade with 9 paired window bays, buff cornice/bands & entry canopy."""
    brick = slots["RappBrick"]
    trim = slots["RappBuffTrim"]
    plinth = slots["RappPlinthConcrete"]
    frame_mat = slots["RappWindowFrame"]
    coping = slots["RappRoofCoping"]
    glass_mat = slots["RappWindowGlass"]

    x_in = X_WEST + SKIN_D  # -21.86

    # Ground concrete plinth along full West facade (proud 2 cm -> sidewalk clearance stays >= 0.43 m)
    add_box(mesh, "WestPlinth", X_WEST - 0.02, x_in, Y_SOUTH_SW - 0.02, Y_NORTH + 0.02, Z_GROUND, Z_PLINTH_TOP, plinth)

    # End brick corner piers outside the 9-bay grid (Y in [-17.60, -16.67] and [+15.73, +16.66])
    y_bay_end = Y_WEST_BAY0 + WEST_BAYS * ROOM_W  # +15.73
    for y0, y1 in ((Y_SOUTH_SW, Y_WEST_BAY0), (y_bay_end, Y_NORTH)):
        add_box(mesh, "WestCornerPier1F", X_WEST, x_in, y0, y1, Z_PLINTH_TOP, Z_BAND_BOT, brick)
        add_box(mesh, "WestCornerPier2F", X_WEST, x_in, y0, y1, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    # 9 structural bays (Bay 4 = West Entry Bay with cantilevered canopy; others = paired tall windows)
    for b in range(WEST_BAYS):
        by0 = Y_WEST_BAY0 + b * ROOM_W
        by1 = by0 + ROOM_W
        uv_bay = WEST_BAYS - 1 - b

        # 2F: ALL 9 bays get paired tall recessed windows
        _add_paired_bay_wall(
            mesh, "-X", X_WEST, by0, by1,
            Z_BAND_TOP, Z_F2_SILL, Z_F2_HEAD, Z_CORNICE_BOT,
            uv_bay, 1, slots,
        )

        # 1F: Bay 4 = West Entry Portal + Cantilevered Canopy; other 8 bays = paired tall windows
        if b == 4:
            ey0 = by0 + 0.56
            ey1 = by1 - 0.56
            ez_top = 3.34
            add_box(mesh, "EntryPierS", X_WEST, x_in, by0, ey0, Z_PLINTH_TOP, Z_BAND_BOT, brick)
            add_box(mesh, "EntryPierN", X_WEST, x_in, ey1, by1, Z_PLINTH_TOP, Z_BAND_BOT, brick)
            add_box(mesh, "EntryHeadBrick", X_WEST, x_in, ey0, ey1, ez_top, Z_BAND_BOT, brick)
            # Entry jamb fill below plinth level on flanking piers only (entry opening drops to 0.14 m)
            add_box(mesh, "EntryStep", X_WEST, x_in, ey0, ey1, Z_PLINTH_TOP, 0.56, plinth)
            xf0, xf1 = X_WEST + 0.12, X_WEST + 0.22
            fw = 0.06
            ez_bot = 0.56
            add_box(mesh, "EntryFrame", xf0, xf1, ey0, ey1, ez_bot, ez_bot + fw, frame_mat)
            add_box(mesh, "EntryFrame", xf0, xf1, ey0, ey1, ez_top - fw, ez_top, frame_mat)
            add_box(mesh, "EntryFrame", xf0, xf1, ey0, ey0 + fw, ez_bot + fw, ez_top - fw, frame_mat)
            add_box(mesh, "EntryFrame", xf0, xf1, ey1 - fw, ey1, ez_bot + fw, ez_top - fw, frame_mat)
            ymid = 0.5 * (ey0 + ey1)
            add_box(mesh, "EntryFrame", xf0, xf1, ymid - 0.04, ymid + 0.04, ez_bot + fw, ez_top - fw, frame_mat)
            add_box(mesh, "EntryFrame", xf0, xf1, ey0 + fw, ymid - 0.04, 2.36, 2.43, frame_mat)
            add_box(mesh, "EntryFrame", xf0, xf1, ymid + 0.04, ey1 - fw, 2.36, 2.43, frame_mat)
            u_base = uv_bay * ROOM_W
            add_quad_uv(
                mesh, "RappEntryGlassW",
                (X_WEST + 0.23, ey1 - fw, ez_bot + fw),
                (X_WEST + 0.23, ey0 + fw, ez_bot + fw),
                (X_WEST + 0.23, ey0 + fw, ez_top - fw),
                (X_WEST + 0.23, ey1 - fw, ez_top - fw),
                [(u_base + 0.62, 0.62), (u_base + 2.98, 0.62), (u_base + 2.98, 3.28), (u_base + 0.62, 3.28)],
                glass_mat,
            )
            # Cantilevered mid-century West Entry Canopy (Z = 3.35 -> 3.68 m, strictly above --ground-slice!)
            cy0, cy1 = by0 - 0.24, by1 + 0.24
            cx_tip = X_WEST - 1.35
            add_box(mesh, "WestCanopySoffit", cx_tip + 0.06, X_WEST, cy0 + 0.06, cy1 - 0.06, 3.35, 3.43, plinth)
            add_box(mesh, "WestCanopySlab", cx_tip, X_WEST, cy0, cy1, 3.43, 3.60, trim)
            add_box(mesh, "WestCanopyFascia", cx_tip - 0.02, X_WEST, cy0 - 0.02, cy1 + 0.02, 3.60, 3.68, coping)
        else:
            _add_paired_bay_wall(
                mesh, "-X", X_WEST, by0, by1,
                Z_PLINTH_TOP, Z_F1_SILL, Z_F1_HEAD, Z_BAND_BOT,
                uv_bay, 0, slots,
            )

    # Crisp horizontal mid-floor buff concrete stringcourse band along West facade (stepped, non-overlapping)
    add_box(mesh, "WestStringBot", X_WEST - 0.08, x_in, Y_SOUTH_SW - 0.08, Y_NORTH + 0.08, Z_BAND_BOT, Z_BAND_BOT + 0.08, trim)
    add_box(mesh, "WestStringMid", X_WEST - 0.12, x_in, Y_SOUTH_SW - 0.12, Y_NORTH + 0.12, Z_BAND_BOT + 0.08, Z_BAND_TOP - 0.08, trim)
    add_box(mesh, "WestStringTop", X_WEST - 0.08, x_in, Y_SOUTH_SW - 0.08, Y_NORTH + 0.08, Z_BAND_TOP - 0.08, Z_BAND_TOP, trim)

    # West Cornice + Parapet Backing (Z = 9.20 -> 9.86 m) + Dark Coping (Z = 9.86 -> 10.00 m)
    # Lower cornice spans X in [-22.26, -21.86] (Z = 9.20..9.48, meets CoreMain cleanly at X=-21.86!)
    add_box(mesh, "WestCorniceLo", X_WEST - 0.12, x_in, Y_SOUTH_SW - 0.12, Y_NORTH + 0.12, Z_CORNICE_BOT, Z_ROOF_DECK, trim)
    # Upper cornice & parapet wall spans X in [-22.32, -21.64] (Z = 9.48..9.86, sits cleanly above CoreMain!)
    add_box(mesh, "WestCorniceHi", X_WEST - 0.18, X_WEST + 0.50, Y_SOUTH_SW - 0.18, Y_NORTH + 0.18, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "WestCoping", X_WEST - 0.20, X_WEST + 0.50, Y_SOUTH_SW - 0.20, Y_NORTH + 0.20, Z_CORNICE_TOP, Z_PEAK, coping)


# ==============================================================================
# 3. North, South & East Return Facades (Zero-Overlap Trim & Parapet Rings)
# ==============================================================================
def build_north_south_returns(mesh, slots: dict[str, int]):
    """Build matching brick, horizontal bands, paired windows, and non-overlapping cornice/coping rings."""
    brick = slots["RappBrick"]
    trim = slots["RappBuffTrim"]
    plinth = slots["RappPlinthConcrete"]
    coping = slots["RappRoofCoping"]

    x_w_in = X_WEST + SKIN_D                       # -21.86
    x_par_w = X_WEST + 0.50                        # -21.64 (inner edge of West parapet/coping)
    x_par_e = X_EAST_MAIN - 0.50                   # +21.58 (inner edge of East parapet/coping)
    x_ns_end = X_NS_BAY0 + NS_RETURN_BAYS * ROOM_W  # +0.40

    # --- North Facade (+Y = 16.66) ---
    y_n_in = Y_NORTH - SKIN_D
    add_box(mesh, "NorthWestPlinth", x_w_in, x_ns_end, y_n_in, Y_NORTH + 0.02, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "NorthCornerPier1F", x_w_in, X_NS_BAY0, y_n_in, Y_NORTH, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "NorthCornerPier2F", x_w_in, X_NS_BAY0, y_n_in, Y_NORTH, Z_BAND_TOP, Z_CORNICE_BOT, brick)
    for b in range(NS_RETURN_BAYS):
        bx0 = X_NS_BAY0 + b * ROOM_W
        bx1 = bx0 + ROOM_W
        uv_bay = NS_RETURN_BAYS - 1 - b
        _add_paired_bay_wall(mesh, "+Y", Y_NORTH, bx0, bx1, Z_PLINTH_TOP, Z_F1_SILL, Z_F1_HEAD, Z_BAND_BOT, uv_bay, 0, slots)
        _add_paired_bay_wall(mesh, "+Y", Y_NORTH, bx0, bx1, Z_BAND_TOP, Z_F2_SILL, Z_F2_HEAD, Z_CORNICE_BOT, uv_bay, 1, slots)

    # North stringcourse, cornice & coping (meets West & East cleanly with zero overlap!)
    add_box(mesh, "NorthString", x_w_in, X_EAST_MAIN, y_n_in, Y_NORTH + 0.10, Z_BAND_BOT, Z_BAND_TOP, trim)
    add_box(mesh, "NorthCorniceLo", x_w_in, X_EAST_MAIN, y_n_in, Y_NORTH + 0.12, Z_CORNICE_BOT, Z_ROOF_DECK, trim)
    add_box(mesh, "NorthCorniceHi", x_par_w, X_EAST_MAIN, Y_NORTH - 0.50, Y_NORTH + 0.16, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "NorthCoping", x_par_w, X_EAST_MAIN, Y_NORTH - 0.50, Y_NORTH + 0.18, Z_CORNICE_TOP, Z_PEAK, coping)

    # --- South Facade (-Y = -16.25 main recessed line) ---
    y_s_in = Y_SOUTH_MAIN + SKIN_D
    x_s_bay0 = -16.66
    x_s_bay_end = x_s_bay0 + 3 * ROOM_W  # -5.86
    add_box(mesh, "SouthWestRecessPlinth", -17.32, x_ns_end, Y_SOUTH_MAIN - 0.02, y_s_in, Z_GROUND, Z_PLINTH_TOP, plinth)
    add_box(mesh, "SouthFillerL1", -17.32, x_s_bay0, Y_SOUTH_MAIN, y_s_in, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "SouthFillerL2", -17.32, x_s_bay0, Y_SOUTH_MAIN, y_s_in, Z_BAND_TOP, Z_CORNICE_BOT, brick)
    add_box(mesh, "SouthFillerR1", x_s_bay_end, x_ns_end, Y_SOUTH_MAIN, y_s_in, Z_PLINTH_TOP, Z_BAND_BOT, brick)
    add_box(mesh, "SouthFillerR2", x_s_bay_end, x_ns_end, Y_SOUTH_MAIN, y_s_in, Z_BAND_TOP, Z_CORNICE_BOT, brick)

    for b in range(3):
        bx0 = x_s_bay0 + b * ROOM_W
        bx1 = bx0 + ROOM_W
        _add_paired_bay_wall(mesh, "-Y", Y_SOUTH_MAIN, bx0, bx1, Z_PLINTH_TOP, Z_F1_SILL, Z_F1_HEAD, Z_BAND_BOT, b, 0, slots)
        _add_paired_bay_wall(mesh, "-Y", Y_SOUTH_MAIN, bx0, bx1, Z_BAND_TOP, Z_F2_SILL, Z_F2_HEAD, Z_CORNICE_BOT, b, 1, slots)

    # South stringcourse (3 cleanly disjoint segments matching SW bay, main wall, and Mid bay)
    add_box(mesh, "SouthSWString", x_w_in, -17.32, Y_SOUTH_SW - 0.10, y_s_in, Z_BAND_BOT, Z_BAND_TOP, trim)
    add_box(mesh, "SouthMainString", -17.32, X_EAST_MAIN, Y_SOUTH_MAIN - 0.10, y_s_in, Z_BAND_BOT, Z_BAND_TOP, trim)
    add_box(mesh, "SouthMidString", -5.20, 5.49, Y_SOUTH_MID - 0.10, Y_SOUTH_MAIN - 0.10, Z_BAND_BOT, Z_BAND_TOP, trim)

    # South cornice & parapet ring (strictly disjoint along X and Y -> zero coplanar overlaps!)
    # 1. SW bay cap (X in [-21.86, -17.32], Y in [-17.60, -15.97])
    add_box(mesh, "SouthSWCorniceLo", x_w_in, -17.32, Y_SOUTH_SW - 0.12, y_s_in, Z_CORNICE_BOT, Z_ROOF_DECK, trim)
    add_box(mesh, "SouthSWCorniceHi", x_par_w, -17.32, Y_SOUTH_SW - 0.16, Y_SOUTH_MAIN + 0.50, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "SouthSWCoping", x_par_w, -17.32, Y_SOUTH_SW - 0.18, Y_SOUTH_MAIN + 0.50, Z_CORNICE_TOP, Z_PEAK, coping)
    # 2. Main South wall cornice & parapet (X in [-17.32, +22.08])
    add_box(mesh, "SouthMainCorniceLo", -17.32, X_EAST_MAIN, Y_SOUTH_MAIN - 0.12, y_s_in, Z_CORNICE_BOT, Z_ROOF_DECK, trim)
    add_box(mesh, "SouthMainCorniceHi", -17.32, X_EAST_MAIN, Y_SOUTH_MAIN - 0.16, Y_SOUTH_MAIN + 0.50, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "SouthMainCoping", -17.32, X_EAST_MAIN, Y_SOUTH_MAIN - 0.18, Y_SOUTH_MAIN + 0.50, Z_CORNICE_TOP, Z_PEAK, coping)
    # 3. South-Center projecting bay cap (X in [-5.20, +5.49], strictly south of Main South cornice!)
    add_box(mesh, "SouthMidCorniceLo", -5.20, 5.49, Y_SOUTH_MID - 0.12, Y_SOUTH_MAIN - 0.12, Z_CORNICE_BOT, Z_ROOF_DECK, trim)
    add_box(mesh, "SouthMidCorniceHi", -5.20, 5.49, Y_SOUTH_MID - 0.16, Y_SOUTH_MAIN - 0.16, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "SouthMidCoping", -5.20, 5.49, Y_SOUTH_MID - 0.18, Y_SOUTH_MAIN - 0.18, Z_CORNICE_TOP, Z_PEAK, coping)

    # East main parapet & coping (strictly between North & South parapets: Y in [Y_SOUTH_MAIN + 0.50, Y_NORTH - 0.50])
    add_box(mesh, "EastMainParapet", x_par_e, X_EAST_MAIN, Y_SOUTH_MAIN + 0.50, Y_NORTH - 0.50, Z_ROOF_DECK, Z_CORNICE_TOP, trim)
    add_box(mesh, "EastMainCoping", x_par_e, X_EAST_MAIN, Y_SOUTH_MAIN + 0.50, Y_NORTH - 0.50, Z_CORNICE_TOP, Z_PEAK, coping)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    """Build Robert Glenn Rapp Engineering Research Building (lm_rapp_hall)."""
    slots = slots_of(asset)
    build_core_and_notches(mesh, slots)
    build_west_hero_facade(mesh, slots)
    build_north_south_returns(mesh, slots)
