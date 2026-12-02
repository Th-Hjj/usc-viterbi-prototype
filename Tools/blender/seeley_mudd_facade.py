"""P2 horizon landmark builder for Seeley G. Mudd Building (SGM, 51.1 m NNW Skyline Tower).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_seeley_mudd/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid grounded at z = 0):
    +X : ESE along Downey Way (compass 118.072 deg) -> East skyline facade (visible from fountain!)
    -X : WNW toward McClintock Ave -> West facade
    -Y : SSW toward Downey Way & eQuad Fountain -> South HERO skyline facade & brick auditorium podium
    +Y : NNE toward Childs Way -> North low lab wing & tower back face

Photo & LiDAR basis:
    - LA County LARIAC6 BLD_ID 474085830308: 51.10 m peak; OSM way/406923936 exact 44-vertex footprint.
    - Verified by projective sightline match against equad_fountain_01.jpg,
      ohe_12_viterbi_2022_east_fountain.jpg, and ohe_13_flickr_simarch_dusk_east.jpg:
      * South Wing (Y in [-43.93, -23.72], 50.2 x 20.2 m): 2-story warm red-brick auditorium podium (9.20 m)
      * Central-West 10-Story Tower (X in [-18.23, +11.42], Y in [-20.70, +6.28], 29.65 x 26.98 m): 51.10 m
        with 4 bold terracotta-brick corner stair/shear towers, alternating cream concrete spandrel bands
        and continuous recessed dark ribbon windows, 5.0 m tall white mechanical crown, and rooftop screen.
      * North & East Low Wings (Y in [+6.28, +41.20]): 11.20 m low lab annex honoring exact OSM footprint
        while preserving the real blue-sky gap east of the tower from eQuad fountain views.
    - Uniform M_Arch_InteriorRoomGrid UV0 on SGMWindowGlass: RoomWidth = 2.656 m, RoomHeight = 4.05 m.
    - Lightweight P2 budget (<= 25,000 tris, opaque + WindowGlass only, zero split_translucency).
"""

from __future__ import annotations

from facade_elements import slots_of
from make_street_furniture import box


# ==============================================================================
# Exact OSM Footprint & Elevation Constants (local metres)
# ==============================================================================
# Central 10-story high-rise tower (strictly inside OSM polygon; verified against ohe_12 & equad_fountain_01)
TX0, TX1 = -18.22, 11.40       # 29.62 m E-W width (OSM v33=-18.229, v16=11.407)
TY0, TY1 = -20.70, 6.28        # 26.98 m N-S depth (OSM v16=-20.704, v40=6.275)
CORNER_W = 4.18                # 4.18 m square warm terracotta-brick corner stair/shear towers
# Clear ribbon-window spans between brick corner towers:
#   S / N span: 29.62 - 2 * 4.18 = 21.26 m -> 8 uniform bays x 2.6575 m (~2.656 m)
#   E / W span: 26.98 - 2 * 4.18 = 18.62 m -> 7 uniform bays x 2.6600 m (~2.656 m)
S_BAYS = 8
E_BAYS = 7
ROOM_W = 2.656                 # Uniform RoomWidth for M_Arch_InteriorRoomGrid
ROOM_H = 4.05                  # Uniform RoomHeight (exact story-to-story pitch)

BAND_INSET = 0.26              # Cream horizontal concrete bands set 26 cm behind corner brick tower faces
GLASS_RECESS = 0.28            # Ribbon window glass recessed 28 cm behind concrete spandrel nose

# Vertical datum (exact peak = 51.10 m)
Z_GROUND = 0.00
Z_POD_BRICK = 8.62             # Top of 2-story south brick auditorium podium walls
Z_POD_CAP = 9.20               # Top of podium cream concrete parapet fascia
Z_POD_COPING = 9.32            # Dark coping flashing on podium roof
Z_NORTH_BRICK = 10.60          # Top of north low lab wing walls
Z_NORTH_CAP = 11.20            # Top of north low lab wing parapet

Z_TOWER_START = 9.20           # Base of 9 typical office stories above podium level
NUM_STORIES = 9                # 9 visible horizontal concrete-spandrel + ribbon-window stories (9.20 -> 45.65 m)
SPANDREL_H = 2.25              # Bold 2.25 m cream concrete horizontal spandrel band (55.6% of floor)
WINDOW_H = ROOM_H - SPANDREL_H  # 1.80 m crisp recessed dark ribbon window (44.4% of floor)
Z_CROWN_BOT = Z_TOWER_START + NUM_STORIES * ROOM_H  # 45.65 m
Z_CROWN_TOP = 50.65            # 5.00 m tall iconic white concrete mechanical attic crown (ohe_13!)
Z_TOWER_COPING = 50.78         # Dark flashing cap on corner brick towers & crown
Z_ROOF_DECK = 49.80            # Recessed main tower roof deck membrane
Z_PEAK = 51.10                 # Exact LARIAC6 51.10 m top of recessed mechanical penthouse screen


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


def _add_podium_block(
    mesh,
    group: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_brick: float,
    z_cap: float,
    slots: dict[str, int],
    with_roof: bool = True,
):
    """Build one clean low brick podium massing block with cream parapet fascia & recessed roof."""
    brick = slots["SGMBrick"]
    conc = slots["SGMConcreteWhite"]
    frame = slots["SGMWindowFrame"]
    roof = slots["SGMRoofMembrane"]

    add_box(mesh, f"{group}_Brick", x0, x1, y0, y1, Z_GROUND, z_brick, brick)
    add_box(mesh, f"{group}_Fascia", x0, x1, y0, y1, z_brick, z_cap, conc)
    if with_roof and (x1 - x0) > 1.2 and (y1 - y0) > 1.2:
        add_box(mesh, f"{group}_Coping", x0, x1, y0, y1, z_cap, z_cap + 0.10, frame)
        add_box(mesh, f"{group}_Roof", x0 + 0.45, x1 - 0.45, y0 + 0.45, y1 - 0.45, z_cap + 0.10, z_cap + 0.14, roof)


# ==============================================================================
# 1. Exact 44-Vertex OSM Low Podium Wings (South Auditorium + East/West + North)
# ==============================================================================
def build_osm_podium_wings(mesh, slots: dict[str, int]):
    """Build exact non-overlapping orthogonal podium wings matching all 44 OSM vertices (< 0.15 m deviation)."""
    conc = slots["SGMConcreteWhite"]
    brick = slots["SGMBrick"]
    brick_dk = slots["SGMBrickDark"]
    frame = slots["SGMWindowFrame"]
    glass = slots["SGMWindowGlass"]

    # --- A. South 2-Story Red-Brick Auditorium Wing (SGM 123/124, Y in [-43.93, -23.72]) ---
    # Decomposed into 3 strictly disjoint boxes preserving the centered south entry notch (v25..28)!
    _add_podium_block(mesh, "SouthAudW", -25.35, -3.64, -43.92, -23.74, Z_POD_BRICK, Z_POD_CAP, slots)
    _add_podium_block(mesh, "SouthAudMid", -3.64, 5.20, -41.60, -23.74, Z_POD_BRICK, Z_POD_CAP, slots)
    _add_podium_block(mesh, "SouthAudE", 5.20, 24.84, -43.92, -23.74, Z_POD_BRICK, Z_POD_CAP, slots)

    # South recessed entry glazing & dark overhang canopy inside the center notch (X in [-3.64, 5.20], Y = -41.60)
    # Recessed 10 cm behind SouthAudMid face; glass sits proudly at -41.64 strictly inside the notch (no sidewalk hit!)
    ey = -41.62
    add_box(mesh, "SouthEntryCanopy", -3.60, 5.16, -43.20, ey, 4.45, 4.78, conc)
    add_box(mesh, "SouthEntryFrameTop", -3.50, 5.06, ey - 0.12, ey, 4.25, 4.35, frame)
    add_box(mesh, "SouthEntryFrameBot", -3.50, 5.06, ey - 0.12, ey, 0.25, 0.35, frame)
    for k in range(5):
        mx = -3.50 + k * (8.56 / 4.0)
        add_box(mesh, "SouthEntryMullion", mx - 0.04, mx + 0.04, ey - 0.12, ey, 0.35, 4.25, frame)
    add_quad_uv(
        mesh, "SouthEntryGlass",
        (-3.46, ey - 0.06, 0.35), (5.02, ey - 0.06, 0.35),
        (5.02, ey - 0.06, 4.25), (-3.46, ey - 0.06, 4.25),
        [(0.0, 0.35), (3 * ROOM_W, 0.35), (3 * ROOM_W, 4.00), (0.0, 4.00)],
        glass,
    )

    # Subtle architectural articulation on the eQuad-visible South & East auditorium faces (ohe_12 & equad_fountain_01):
    # 1) SW brick lobby glazed feature window on SouthAudW west bay (visible right of Olin in ohe_12!)
    wy_s = -43.92
    add_box(mesh, "AudSWGlazeBot", -24.00, -16.80, wy_s - 0.14, wy_s, 1.40, 1.50, frame)
    add_box(mesh, "AudSWGlazeTop", -24.00, -16.80, wy_s - 0.14, wy_s, 7.10, 7.20, frame)
    for k in range(4):
        mx = -24.00 + k * (7.20 / 3.0)
        add_box(mesh, "AudSWGlazeMull", mx - 0.05, mx + 0.05, wy_s - 0.14, wy_s, 1.50, 7.10, frame)
    for k in range(3):
        xa = -24.00 + k * (7.20 / 3.0) + 0.05
        xb = -24.00 + (k + 1) * (7.20 / 3.0) - 0.05
        add_box(mesh, "AudSWGlazeTrans", xa, xb, wy_s - 0.13, wy_s - 0.07, 4.20, 4.32, frame)
    add_quad_uv(
        mesh, "AudSWGlass",
        (-23.95, wy_s - 0.06, 1.50), (-16.85, wy_s - 0.06, 1.50),
        (-16.85, wy_s - 0.06, 7.10), (-23.95, wy_s - 0.06, 7.10),
        [(0.0, 0.25), (3 * ROOM_W, 0.25), (3 * ROOM_W, 3.85), (0.0, 3.85)],
        glass,
    )
    # 2) Crisp dark brick vertical shadow pilasters along SouthAudW & SouthAudE (matching ohe_12 brick relief)
    for px in (-14.2, -9.2):
        add_box(mesh, "AudBrickPilaster", px - 0.32, px + 0.32, wy_s - 0.10, wy_s, 0.05, Z_POD_BRICK, brick_dk)
    # 3) Exterior stair shadow recess + 2F horizontal concrete lintel accent on SouthAudE (visible right side of ohe_12!)
    add_box(mesh, "AudSEBand", 5.20, 24.84, wy_s - 0.08, wy_s, 4.45, 4.72, conc)
    for px in (9.0, 14.5, 20.0):
        add_box(mesh, "AudBrickPilasterLo", px - 0.32, px + 0.32, wy_s - 0.10, wy_s, 0.05, 4.45, brick_dk)
        add_box(mesh, "AudBrickPilasterHi", px - 0.32, px + 0.32, wy_s - 0.10, wy_s, 4.72, Z_POD_BRICK, brick_dk)
    add_box(mesh, "AudEastStairShadow", 24.84, 24.94, -39.50, -28.00, 0.80, 6.20, brick_dk)

    # --- B. South-to-Tower Connector Neck (Y in [-23.74, -20.70]) ---
    # Honors ALL OSM vertices v31..33 (-13.79) and v17..22 (exact notch at X in [4.23, 5.63], Y in [-23.15, -21.77]!)
    _add_podium_block(mesh, "NeckMain", -13.78, 4.23, -23.74, -20.70, Z_POD_BRICK, Z_POD_CAP, slots)
    _add_podium_block(mesh, "NeckSouthTip", 4.23, 5.63, -23.74, -23.15, Z_POD_BRICK, Z_POD_CAP, slots, with_roof=False)
    _add_podium_block(mesh, "NeckEastStep", 4.23, 6.89, -21.77, -20.70, Z_POD_BRICK, Z_POD_CAP, slots, with_roof=False)

    # --- C. West Projecting Podium Atrium Wing (v34..40: X in [-23.65, -18.22], Y in [-14.63, +1.78]) ---
    _add_podium_block(mesh, "WestPodiumMain", -23.64, TX0, -14.63, -0.57, Z_POD_BRICK, Z_POD_CAP, slots)
    _add_podium_block(mesh, "WestPodiumN", -19.16, TX0, -0.57, 1.78, Z_POD_BRICK, Z_POD_CAP, slots, with_roof=False)

    # --- D. East Projecting Podium Wing (v10..15: X in [11.40, 28.50], Y in [-2.28, +8.50]) ---
    _add_podium_block(mesh, "EastPodiumMain", TX1, 26.56, -2.28, 8.50, Z_POD_BRICK, Z_POD_CAP, slots)
    _add_podium_block(mesh, "EastPodiumBay", 26.56, 28.50, 0.13, 8.50, Z_POD_BRICK, Z_POD_CAP, slots, with_roof=False)
    # 2F square-ish windows visible on the East/South face of the low brick wing in equad_fountain_01!
    for idx, wx in enumerate((14.2, 18.8, 23.0)):
        add_box(mesh, "EastPodWinBot", wx - 0.90, wx + 0.90, -2.40, -2.28, 5.10, 5.22, conc)
        add_box(mesh, "EastPodWinTop", wx - 0.90, wx + 0.90, -2.40, -2.28, 6.98, 7.10, conc)
        add_box(mesh, "EastPodWinL", wx - 0.90, wx - 0.78, -2.40, -2.28, 5.22, 6.98, conc)
        add_box(mesh, "EastPodWinR", wx + 0.78, wx + 0.90, -2.40, -2.28, 5.22, 6.98, conc)
        u0 = idx * ROOM_W + 0.25
        u1 = (idx + 1) * ROOM_W - 0.25
        add_quad_uv(
            mesh, "EastPodWinGlass",
            (wx - 0.78, -2.33, 5.22), (wx + 0.78, -2.33, 5.22),
            (wx + 0.78, -2.33, 6.98), (wx - 0.78, -2.33, 6.98),
            [(u0, 0.50), (u1, 0.50), (u1, 3.30), (u0, 3.30)],
            glass,
        )

    # --- E. North Low Academic Lab Wing (Y in [+6.28, +41.20], Z = 11.20 m) ---
    # Honors ALL OSM vertices v0..10 and v41..43 (including symmetric E & W center notches Y in [22.04, 28.10])!
    # 1. Strip Y in [6.28, 8.95] north of tower (X in [-13.94, +11.40]; EastPodiumMain already covers [11.40, 28.50] up to 8.50)
    _add_podium_block(mesh, "NorthNeck", -13.94, TX1, TY1, 8.95, Z_NORTH_BRICK, Z_NORTH_CAP, slots)
    _add_podium_block(mesh, "NorthNeckE", TX1, 25.84, 8.50, 8.95, Z_NORTH_BRICK, Z_NORTH_CAP, slots, with_roof=False)
    # 2. South-North block Y in [8.95, 22.04]: X in [-24.20, +25.84]
    _add_podium_block(mesh, "NorthWingS", -24.18, 25.84, 8.95, 22.04, Z_NORTH_BRICK, Z_NORTH_CAP, slots)
    # 3. Notched mid-band Y in [22.04, 28.10]: X in [-22.72, +23.76] (exact OSM v0..3 & v6..9!)
    _add_podium_block(mesh, "NorthWingMid", -22.72, 23.76, 22.04, 28.10, Z_NORTH_BRICK, Z_NORTH_CAP, slots)
    # 4. North end block Y in [28.10, 41.20]: X in [-24.10, +25.96] (exact OSM v3..6!)
    _add_podium_block(mesh, "NorthWingN", -24.10, 25.96, 28.10, 41.20, Z_NORTH_BRICK, Z_NORTH_CAP, slots)


# ==============================================================================
# 2. Hero 10-Story Skyline Tower (51.10 m)
# ==============================================================================
def _add_corner_brick_tower(mesh, label: str, x0: float, x1: float, y0: float, y1: float, slots: dict[str, int]):
    """Build one of the 4 bold warm terracotta-brick vertical corner stair/shear towers (Z = 0 -> 50.78 m)."""
    brick = slots["SGMBrick"]
    brick_dk = slots["SGMBrickDark"]
    conc = slots["SGMConcreteWhite"]
    frame = slots["SGMWindowFrame"]

    # Horizontal expansion joints every 2 floors above podium (visible in equad_fountain_01 & ohe_12!)
    # Split vertically into clean non-overlapping drum segments + recessed 8 cm horizontal shadow reveals!
    z_breaks = [Z_GROUND]
    for fl in range(0, NUM_STORIES + 1, 2):
        z_breaks.append(Z_TOWER_START + fl * ROOM_H)
    z_breaks.append(Z_CROWN_TOP - 0.25)

    for i in range(len(z_breaks) - 1):
        za = z_breaks[i]
        zb = z_breaks[i + 1]
        if i > 0:
            # 8 cm horizontal dark expansion reveal recessed 5 cm on all sides
            add_box(mesh, f"{label}_Seam", x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, za, za + 0.08, brick_dk)
            za += 0.08
        add_box(mesh, f"{label}_Shaft", x0, x1, y0, y1, za, zb, brick)

    # Crisp buff concrete top coping collar & dark roof flashing cap
    add_box(mesh, f"{label}_Cap", x0 - 0.04, x1 + 0.04, y0 - 0.04, y1 + 0.04, Z_CROWN_TOP - 0.25, Z_CROWN_TOP, conc)
    add_box(mesh, f"{label}_Flashing", x0 - 0.05, x1 + 0.05, y0 - 0.05, y1 + 0.05, Z_CROWN_TOP, Z_TOWER_COPING, frame)


def _add_tower_ribbon_facade(
    mesh,
    face_dir: str,
    outer_face: float,
    a0: float,
    a1: float,
    num_bays: int,
    slots: dict[str, int],
    detailed_submullions: bool = True,
):
    """Build 9 stories of cream concrete horizontal spandrels + recessed dark ribbon windows + 5.0 m crown."""
    conc = slots["SGMConcreteWhite"]
    frame = slots["SGMWindowFrame"]
    louver = slots["SGMLouverDark"]
    glass = slots["SGMWindowGlass"]

    sign = -1.0 if face_dir in ("-X", "-Y") else 1.0
    # Outer nose of cream concrete spandrel bands sits BAND_INSET (0.26 m) behind the brick corner towers!
    d_nose = outer_face - sign * BAND_INSET
    d_glass = d_nose - sign * GLASS_RECESS
    d_back = d_glass - sign * 0.14  # meets TowerCore cleanly with zero gap & zero overlap!
    # Vertical dark reveal shadow slot (14 cm wide) separating concrete bands from brick corner towers (ohe_12!)
    gap = 0.14
    s0, s1 = a0 + gap, a1 - gap
    span = s1 - s0
    bay_w = span / num_bays

    def _fbox(grp, da, db, ua, ub, za, zb, mat):
        dd0, dd1 = sorted((da, db))
        if face_dir in ("-X", "+X"):
            add_box(mesh, grp, dd0, dd1, ua, ub, za, zb, mat)
        else:
            add_box(mesh, grp, ua, ub, dd0, dd1, za, zb, mat)

    # 1. Lower base concrete transition wall (Z = 0.00 -> Z_TOWER_START = 9.20 m, flush with OSM outer face!)
    _fbox("TowerBaseWall", outer_face, d_back, a0, a1, Z_GROUND, Z_TOWER_START, conc)

    # 2. Vertical dark shadow reveal jambs against both flanking brick corner towers (stop at Z_CROWN_TOP - 0.25 below corner cap!)
    _fbox("CornerShadowSlotL", d_glass, d_back, a0, s0, Z_TOWER_START, Z_CROWN_TOP - 0.25, louver)
    _fbox("CornerShadowSlotR", d_glass, d_back, s1, a1, Z_TOWER_START, Z_CROWN_TOP - 0.25, louver)

    # 3. 9 typical stories of thick horizontal cream concrete spandrel + continuous recessed dark ribbon window
    d_mull_out = d_nose - sign * (GLASS_RECESS - 0.10)
    d_mull_in = d_glass + sign * 0.01
    fw = 0.055

    for fl in range(NUM_STORIES):
        zf = Z_TOWER_START + fl * ROOM_H
        z_win0 = zf + SPANDREL_H       # top of spandrel / bottom of ribbon window
        z_win1 = zf + ROOM_H           # top of ribbon window / bottom of next spandrel

        # Subtle 8 cm underside shadow drip notch under spandrel band + main 2.17 m concrete spandrel band
        _fbox("SpandrelLip", d_nose - sign * 0.06, d_back, s0, s1, zf, zf + 0.08, conc)
        _fbox("SpandrelBand", d_nose, d_back, s0, s1, zf + 0.08, z_win0, conc)

        # Continuous dark horizontal sill & head frame tracks strictly inside the window band
        _fbox("RibbonSillTrack", d_mull_out, d_mull_in, s0, s1, z_win0, z_win0 + fw, frame)
        _fbox("RibbonHeadTrack", d_mull_out, d_mull_in, s0, s1, z_win1 - fw, z_win1, frame)

        # Vertical mullions & clean outward-normal SGMWindowGlass quads (exact RoomWidth = 2.656 m, RoomHeight = 4.05 m!)
        for b in range(num_bays):
            ba0 = s0 + b * bay_w
            ba1 = s0 + (b + 1) * bay_w
            # Left mullion of bay (plus rightmost mullion on final bay)
            _fbox("RibbonMullion", d_mull_out, d_mull_in, ba0, ba0 + fw, z_win0 + fw, z_win1 - fw, frame)
            if b == num_bays - 1:
                _fbox("RibbonMullion", d_mull_out, d_mull_in, ba1 - fw, ba1, z_win0 + fw, z_win1 - fw, frame)
            # Mid-bay slender vertical mullion on hero S & E faces (matches fine ribbon rhythm in ohe_12!)
            if detailed_submullions:
                mid = 0.5 * (ba0 + ba1)
                _fbox("RibbonSubMull", d_mull_out - sign * 0.02, d_mull_in, mid - 0.022, mid + 0.022, z_win0 + fw, z_win1 - fw, frame)

            # Single clean outward-normal glass quad per bay (exact uniform UV0 room cell!)
            ga0 = ba0 + fw
            ga1 = ba1 - (fw if b == num_bays - 1 else 0.0)
            gz0 = z_win0 + fw
            gz1 = z_win1 - fw
            uv_bay = (num_bays - 1 - b) if face_dir in ("-X", "+Y") else b
            u0 = uv_bay * ROOM_W + 0.05
            u1 = (uv_bay + 1) * ROOM_W - 0.05
            v0 = fl * ROOM_H + 1.12
            v1 = fl * ROOM_H + 2.92
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

            if face_dir == "-Y":
                add_quad_uv(mesh, "SGMGlassS", (ga0, d_glass, gz0), (ga1, d_glass, gz0), (ga1, d_glass, gz1), (ga0, d_glass, gz1), uvs, glass)
            elif face_dir == "+Y":
                add_quad_uv(mesh, "SGMGlassN", (ga1, d_glass, gz0), (ga0, d_glass, gz0), (ga0, d_glass, gz1), (ga1, d_glass, gz1), uvs, glass)
            elif face_dir == "+X":
                add_quad_uv(mesh, "SGMGlassE", (d_glass, ga0, gz0), (d_glass, ga1, gz0), (d_glass, ga1, gz1), (d_glass, ga0, gz1), uvs, glass)
            elif face_dir == "-X":
                add_quad_uv(mesh, "SGMGlassW", (d_glass, ga1, gz0), (d_glass, ga0, gz0), (d_glass, ga0, gz1), (d_glass, ga1, gz1), uvs, glass)

    # 4. Iconic 5.00 m tall cream concrete mechanical crown (Z = 45.65 -> 50.65 m, ohe_13!)
    _fbox("CrownLip", d_nose - sign * 0.06, d_back, s0, s1, Z_CROWN_BOT, Z_CROWN_BOT + 0.08, conc)
    _fbox("CrownBody", d_nose, d_back, s0, s1, Z_CROWN_BOT + 0.08, Z_CROWN_TOP - 0.28, conc)
    _fbox("CrownCap", d_nose + sign * 0.08, d_back, s0, s1, Z_CROWN_TOP - 0.28, Z_CROWN_TOP, conc)
    _fbox("CrownFlashing", d_nose + sign * 0.10, d_back, s0, s1, Z_CROWN_TOP, Z_TOWER_COPING, frame)


def build_skyline_tower(mesh, slots: dict[str, int]):
    """Build the 51.10 m 10-story SGM main tower + 4 brick corner towers + recessed mechanical penthouse."""
    conc = slots["SGMConcreteWhite"]
    louver = slots["SGMLouverDark"]
    frame = slots["SGMWindowFrame"]
    roof = slots["SGMRoofMembrane"]

    # 1. Four bold terracotta-brick corner stair/shear towers (SW, SE, NW, NE)
    _add_corner_brick_tower(mesh, "CornerSW", TX0, TX0 + CORNER_W, TY0, TY0 + CORNER_W, slots)
    _add_corner_brick_tower(mesh, "CornerSE", TX1 - CORNER_W, TX1, TY0, TY0 + CORNER_W, slots)
    _add_corner_brick_tower(mesh, "CornerNW", TX0, TX0 + CORNER_W, TY1 - CORNER_W, TY1, slots)
    _add_corner_brick_tower(mesh, "CornerNE", TX1 - CORNER_W, TX1, TY1 - CORNER_W, TY1, slots)

    # 2. Solid inner structural core (strictly inset behind all 4 recessed window planes -> zero daylight leaks!)
    inset_core = BAND_INSET + GLASS_RECESS + 0.14  # 0.68 m
    cx0, cx1 = TX0 + inset_core, TX1 - inset_core
    cy0, cy1 = TY0 + inset_core, TY1 - inset_core
    # Decompose core cleanly so it never overlaps the 4 corner brick towers (cross-shaped solid core!)
    # Center square strictly between corner towers:
    add_box(mesh, "TowerCoreCenter", TX0 + CORNER_W, TX1 - CORNER_W, TY0 + CORNER_W, TY1 - CORNER_W, Z_GROUND, Z_ROOF_DECK, conc)
    # 4 core arms behind the 4 ribbon-window facades (stop strictly at corner tower inner edges!)
    add_box(mesh, "TowerCoreS", TX0 + CORNER_W, TX1 - CORNER_W, cy0, TY0 + CORNER_W, Z_GROUND, Z_ROOF_DECK, conc)
    add_box(mesh, "TowerCoreN", TX0 + CORNER_W, TX1 - CORNER_W, TY1 - CORNER_W, cy1, Z_GROUND, Z_ROOF_DECK, conc)
    add_box(mesh, "TowerCoreW", cx0, TX0 + CORNER_W, TY0 + CORNER_W, TY1 - CORNER_W, Z_GROUND, Z_ROOF_DECK, conc)
    add_box(mesh, "TowerCoreE", TX1 - CORNER_W, cx1, TY0 + CORNER_W, TY1 - CORNER_W, Z_GROUND, Z_ROOF_DECK, conc)

    # 3. Four ribbon-window facades between the 4 corner brick towers
    # South (-Y) & East (+X) are HERO eQuad skyline facades (full fine sub-mullions); W & N are clean simplified
    _add_tower_ribbon_facade(mesh, "-Y", TY0, TX0 + CORNER_W, TX1 - CORNER_W, S_BAYS, slots, detailed_submullions=True)
    _add_tower_ribbon_facade(mesh, "+X", TX1, TY0 + CORNER_W, TY1 - CORNER_W, E_BAYS, slots, detailed_submullions=True)
    _add_tower_ribbon_facade(mesh, "-X", TX0, TY0 + CORNER_W, TY1 - CORNER_W, E_BAYS, slots, detailed_submullions=False)
    _add_tower_ribbon_facade(mesh, "+Y", TY1, TX0 + CORNER_W, TX1 - CORNER_W, S_BAYS, slots, detailed_submullions=False)

    # 4. Recessed tower roof deck membrane (Z = 49.80 -> 49.86 m) + rooftop mechanical penthouse screen (to 51.10 m!)
    add_box(mesh, "TowerRoofDeck", TX0 + CORNER_W, TX1 - CORNER_W, TY0 + CORNER_W, TY1 - CORNER_W, Z_ROOF_DECK, Z_ROOF_DECK + 0.06, roof)
    # Recessed rooftop mechanical enclosure screen (inset 5.2 m from tower edges -> peak = 51.10 m)
    px0, px1 = TX0 + 5.2, TX1 - 5.2
    py0, py1 = TY0 + 5.2, TY1 - 5.2
    add_box(mesh, "RoofMechBase", px0, px1, py0, py1, Z_ROOF_DECK + 0.06, Z_ROOF_DECK + 0.28, conc)
    add_box(mesh, "RoofMechCore", px0 + 0.16, px1 - 0.16, py0 + 0.16, py1 - 0.16, Z_ROOF_DECK + 0.28, Z_PEAK - 0.18, louver)
    add_box(mesh, "RoofMechCap", px0 - 0.06, px1 + 0.06, py0 - 0.06, py1 + 0.06, Z_PEAK - 0.18, Z_PEAK - 0.06, conc)
    add_box(mesh, "RoofMechFlash", px0 - 0.06, px1 + 0.06, py0 - 0.06, py1 + 0.06, Z_PEAK - 0.06, Z_PEAK, frame)


# ==============================================================================
# Entry Point Called by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    """Build Seeley G. Mudd Building (lm_seeley_mudd)."""
    slots = slots_of(asset)
    build_osm_podium_wings(mesh, slots)
    build_skyline_tower(mesh, slots)
