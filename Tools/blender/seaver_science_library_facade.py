"""P2 South Horizon landmark builder for Seaver Science Library (SSL).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_seaver_science_library/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid (-14.235, -79.925) grounded at z = 0):
    +X : ESE along Bloom Walk (compass 117.967 deg) -> East cruciform wing toward Watt Way
    -X : WNW (compass 297.967 deg) -> West wing abutting SSC 1F shared glass lobby
    +Y : NNE (compass 27.967 deg)  -> North cruciform HERO facade (visible between Neely PCE & Vivian Hall!)
    -Y : SSW (compass 207.967 deg) -> South cruciform wing (unseen from eQuad; simplified clean geometry)
    +Z : Up (0.000 m ground -> 13.05 m main roof parapet -> 13.15 m brick corner piers -> 15.00 m roof mech box)

Architectural basis:
    - William L. Pereira & Associates (1969-1970), 3-story cruciform sister building to SSC
    - OSM way/442277361@v5 footprint (40.86 m x 36.06 m, 1194.31 m2)
    - Verified 3-story height 15.00 m (DPR-523 pp. 54, 170 + 2022 photo pce_hed_05_viterbi_2022_pce_east_tower.jpg)
    - Unified M_Arch_InteriorRoomGrid UV0 on SSLWindowGlass across all 3 stories:
        RoomWidth = 3.40 m, RoomHeight = 4.10 m
"""

from __future__ import annotations

from facade_elements import slots_of
from make_street_furniture import box


# ==============================================================================
# Exact OSM Cruciform Footprint & Vertical Datum Constants (hdg = 117.967 deg)
# ==============================================================================
# 4 Robust Warm Red-Terracotta Brick Corner Blocks (exact OSM stepped corners)
NW_X0, NW_X1, NW_Y0, NW_Y1 = -18.46, -9.07, 4.32, 12.90
NE_X0, NE_X1, NE_Y0, NE_Y1 = 8.02, 17.65, 8.02, 12.78
SE_X0, SE_X1, SE_Y0, SE_Y1 = 8.05, 17.57, -15.12, -10.41
SW_X0, SW_X1, SW_Y0, SW_Y1 = -18.46, -8.90, -15.00, -10.12

# North Projecting Cruciform Wing (+Y HERO, exact OSM v09-v10-v11-v12)
N_EAVE_X0, N_EAVE_X1 = -7.37, 6.35
N_Y_EAVE = 19.77
N_Y_GLASS = 18.12
N_Y_CORE = 17.80
N_GLASS_X0, N_GLASS_X1 = -6.02, 5.00   # 1.35 m side wrap overhangs on E & W returns of North wing!
N_CORE_X0, N_CORE_X1 = -5.72, 4.70
N_RET_Y0 = 13.95                        # Where North wing returns step back to corner notch collar

# East Projecting Cruciform Wing (+X HERO SE-visible, exact OSM v18-v19-v20-v21)
E_Y0, E_Y1 = -10.41, 8.02
E_X_EAVE = 20.33
E_X_GLASS = 18.68
E_X_CORE = 18.36

# South Projecting Cruciform Wing (-Y unseen, exact OSM v25-v26-v27-v28)
S_X0, S_X1 = -8.35, 7.53
S_Y_EAVE = -16.28
S_Y_GLASS = -14.68
S_Y_CORE = -14.36

# West Projecting Cruciform Wing (-X meets SSC 1F shared lobby, exact OSM v33-v34-v00)
# Inset X_EAVE to -20.32 (strictly 4-20 cm inside slanted OSM party line v34->v00 -> 0.0000 m2 overlap with SSC!)
W_Y0, W_Y1 = -10.12, 2.80
W_X_EAVE = -20.32
W_X_GLASS = -18.70
W_X_CORE = -18.40

# Central Main Body Envelope connecting all 4 wings & brick corner blocks
CORE_X0, CORE_X1 = -18.40, 17.57
CORE_Y0, CORE_Y1 = -13.76, 11.46

# Unified Vertical Datum (3 equal stories -> exact M_Arch_InteriorRoomGrid alignment!)
Z_GROUND = 0.00
N_FLOORS = 3
FLOOR_H = 4.10
ROOM_W = 3.40
ROOM_H = FLOOR_H     # 4.10 m

EAVE_DROP = 0.22     # Coffer rib bottom below floor datum (0.32 m deep crisp waffle coffers!)
EAVE_PLATE = 0.10    # Solid upper slab bottom above floor datum
EAVE_TOP = 0.44      # Top of slab above floor datum (0.66 m bold Pereira precast fascia)

Z_ROOF_LINE = N_FLOORS * FLOOR_H           # 12.30 m
Z_ROOF_EAVE_TOP = Z_ROOF_LINE + EAVE_TOP   # 12.74 m
Z_ROOF_DECK = 12.60
Z_PARAPET_TOP = 13.05
Z_BRICK_NECK = 12.76
Z_BRICK_CAP_BOT = 12.84
Z_BRICK_TOP = 13.15
Z_MECH_TOP = 15.00                         # Exact verified 3-story + rooftop mechanical peak!


# ==============================================================================
# Clean Non-Coplanar Geometry Primitives (World-Meter UV0 + RoomGrid Glass UV0)
# ==============================================================================
def add_box(mesh, group: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, slot: int):
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return
    box(mesh, group, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), (x1 - x0, y1 - y0, z1 - z0), slot)


def add_quad_uv(mesh, group: str, p0, p1, p2, p3, uvs, slot: int, smooth: bool = False):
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
    """Add one single-sheet right-handed outward glass quad with uniform RoomGrid UV0 (v = z)."""
    uvs = [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]
    if face_dir == "+Y":
        add_quad_uv(
            mesh, group,
            (span_b, coord_const, z0), (span_a, coord_const, z0),
            (span_a, coord_const, z1), (span_b, coord_const, z1),
            uvs, slot,
        )
    elif face_dir == "-Y":
        add_quad_uv(
            mesh, group,
            (span_a, coord_const, z0), (span_b, coord_const, z0),
            (span_b, coord_const, z1), (span_a, coord_const, z1),
            uvs, slot,
        )
    elif face_dir == "+X":
        add_quad_uv(
            mesh, group,
            (coord_const, span_a, z0), (coord_const, span_b, z0),
            (coord_const, span_b, z1), (coord_const, span_a, z1),
            uvs, slot,
        )
    elif face_dir == "-X":
        add_quad_uv(
            mesh, group,
            (coord_const, span_b, z0), (coord_const, span_a, z0),
            (coord_const, span_a, z1), (coord_const, span_b, z1),
            uvs, slot,
        )
    else:
        raise ValueError(f"Unsupported face_dir: {face_dir}")


def put_oriented_box(
    mesh,
    group: str,
    face_dir: str,
    s0: float,
    s1: float,
    d_inner: float,
    d_outer: float,
    z0: float,
    z1: float,
    slot: int,
):
    c0, c1 = (d_inner, d_outer) if d_inner <= d_outer else (d_outer, d_inner)
    if face_dir in ("+Y", "-Y"):
        add_box(mesh, group, s0, s1, c0, c1, z0, z1, slot)
    else:
        add_box(mesh, group, c0, c1, s0, s1, z0, z1, slot)


# ==============================================================================
# Reusable Pereira Sister Modules (Waffle-Slab Eaves + Continuous Ribbon Windows)
# ==============================================================================
def add_waffle_slab_eave(
    mesh,
    group: str,
    face_dir: str,
    s0: float,
    s1: float,
    d_inner: float,
    d_outer: float,
    z_datum: float,
    n_coffers: int,
    conc_slot: int,
    with_coffers: bool = True,
):
    """Build one projecting cream-white concrete waffle-slab eave matching SSC's exact section."""
    z_bot = z_datum - EAVE_DROP
    z_mid = z_datum + EAVE_PLATE
    z_top = z_datum + EAVE_TOP

    if not with_coffers:
        put_oriented_box(mesh, group + "_Solid", face_dir, s0, s1, d_inner, d_outer, z_bot, z_top, conc_slot)
        return

    # 1. Upper continuous solid slab plate
    put_oriented_box(mesh, group + "_Plate", face_dir, s0, s1, d_inner, d_outer, z_mid, z_top, conc_slot)

    sign = 1.0 if d_outer >= d_inner else -1.0
    rim_out = 0.24
    rim_in = 0.24
    d_out_in = d_outer - sign * rim_out
    d_in_out = d_inner + sign * rim_in

    # 2. Outer flat fascia drop beam & inner wall drop rim
    put_oriented_box(mesh, group + "_OuterRim", face_dir, s0, s1, d_out_in, d_outer, z_bot, z_mid, conc_slot)
    put_oriented_box(mesh, group + "_InnerRim", face_dir, s0, s1, d_inner, d_in_out, z_bot, z_mid, conc_slot)

    # 3. Rhythmic transverse waffle ribs
    span = s1 - s0
    step = span / n_coffers
    rib_half = 0.105
    end_cheek = 0.22
    rib_intervals: list[tuple[float, float]] = []
    for k in range(n_coffers + 1):
        if k == 0:
            ra, rb = s0, s0 + end_cheek
        elif k == n_coffers:
            ra, rb = s1 - end_cheek, s1
        else:
            sc = s0 + k * step
            ra, rb = sc - rib_half, sc + rib_half
        rib_intervals.append((ra, rb))
        put_oriented_box(mesh, group + "_TransRib", face_dir, ra, rb, d_in_out, d_out_in, z_bot, z_mid, conc_slot)

    # 4. Mid-depth longitudinal waffle rib segments (disjoint in s AND +2 cm stepped up from z_bot!)
    d_mid = (d_in_out + d_out_in) * 0.5
    long_half = 0.085
    for k in range(n_coffers):
        sa = rib_intervals[k][1]
        sb = rib_intervals[k + 1][0]
        if sb - sa > 0.05:
            put_oriented_box(
                mesh, group + "_LongRib", face_dir,
                sa, sb, d_mid - long_half, d_mid + long_half,
                z_bot + 0.02, z_mid, conc_slot,
            )


def add_ribbon_window_story(
    mesh,
    group: str,
    face_dir: str,
    s0: float,
    s1: float,
    d_core: float,
    d_glass: float,
    z_floor: float,
    z_next: float,
    n_bays: int,
    bay_offset: int,
    slots: dict[str, int],
    is_ground_floor: bool = False,
    detailed: bool = True,
):
    """Build one story of recessed dark-frame reading-room ribbon glazing + spandrel + mullions."""
    conc = slots["SSLPrecastConcrete"]
    spandrel = slots["SSLSpandrelDark"]
    frame = slots["SSLDarkFrame"]
    glass = slots["SSLWindowGlass"]
    sign = 1.0 if face_dir in ("+Y", "+X") else -1.0

    z_slab_top = Z_GROUND if is_ground_floor else (z_floor + EAVE_TOP)
    z_head = z_next - EAVE_DROP
    z_sill = (Z_GROUND + 0.44) if is_ground_floor else (z_slab_top + 0.54)
    sill_slot = conc if is_ground_floor else spandrel

    # 1. Base concrete plinth (1F) or dark spandrel sill band (2F-3F)
    put_oriented_box(
        mesh, group + "_SillBand", face_dir,
        s0, s1, d_core, d_glass + sign * 0.14,
        z_slab_top, z_sill, sill_slot,
    )

    # 2. Dark aluminum head & sill rails
    fw = 0.065
    d_f0 = d_glass + sign * 0.04
    d_f1 = d_glass + sign * 0.14
    put_oriented_box(mesh, group + "_SillRail", face_dir, s0, s1, d_f0, d_f1, z_sill, z_sill + fw, frame)
    put_oriented_box(mesh, group + "_HeadRail", face_dir, s0, s1, d_f0, d_f1, z_head - fw, z_head, frame)

    # 3. Structural bay mullions & window pane mullions (3 panes per bay on HERO faces, matching pce_hed_05!)
    #    Dark bronze anodized aluminum mullions so continuous dark reading-room ribbon glass stands out boldly!
    span = s1 - s0
    bay_w = span / n_bays
    pier_half = 0.085
    end_w = 0.16
    z_win0 = z_sill + fw
    z_win1 = z_head - fw
    z_transom = z_win0 + (z_win1 - z_win0) * (0.68 if is_ground_floor else 0.38)

    pier_edges: list[tuple[float, float]] = []
    for b in range(n_bays + 1):
        if b == 0:
            pa, pb = s0, s0 + end_w
        elif b == n_bays:
            pa, pb = s1 - end_w, s1
        else:
            sc = s0 + b * bay_w
            pa, pb = sc - pier_half, sc + pier_half
        pier_edges.append((pa, pb))
        put_oriented_box(
            mesh, group + "_BayPier", face_dir,
            pa, pb, d_glass + sign * 0.04, d_glass + sign * 0.18,
            z_win0, z_win1, frame,
        )

    for b in range(n_bays):
        ba = pier_edges[b][1]
        bb = pier_edges[b + 1][0]
        if bb - ba < 0.30:
            continue

        if detailed:
            for sub in (1, 2):
                sm = ba + (bb - ba) * (sub / 3.0)
                put_oriented_box(
                    mesh, group + "_Mullion", face_dir,
                    sm - 0.025, sm + 0.025,
                    d_glass + sign * 0.04, d_glass + sign * 0.12,
                    z_win0, z_win1, frame,
                )
            put_oriented_box(
                mesh, group + "_Transom", face_dir,
                ba, bb,
                d_glass + sign * 0.05, d_glass + sign * 0.11,
                z_transom - 0.028, z_transom + 0.028, frame,
            )
        else:
            sm = (ba + bb) * 0.5
            put_oriented_box(
                mesh, group + "_MullionS", face_dir,
                sm - 0.025, sm + 0.025,
                d_glass + sign * 0.04, d_glass + sign * 0.11,
                z_win0, z_win1, frame,
            )

        u0 = (bay_offset + b) * ROOM_W + 0.14
        u1 = (bay_offset + b + 1) * ROOM_W - 0.14
        add_glass_quad(
            mesh, group + "_Glass", face_dir,
            d_glass, ba - 0.01, bb + 0.01,
            z_win0 - 0.01, z_win1 + 0.01,
            u0, u1, glass,
        )


# ==============================================================================
# 1. Cruciform Core Volumes, 4 Red-Brick Corner Blocks & Main Roof Deck
# ==============================================================================
def build_cores_and_brick_corners(mesh, slots: dict[str, int]):
    brick = slots["SSLRedBrick"]
    conc = slots["SSLPrecastConcrete"]
    roof = slots["SSLRoofMembrane"]

    z_core_top = Z_ROOF_DECK - 0.12  # 12.48 m (strictly below 12.48 -> 12.60 roof deck -> ZERO overlap!)

    # A. Disjoint interior structural cores strictly inside the OSM stepped cruciform outline!
    #    1a) Lower-mid band below W_Y1 (+2.80) spanning between West & East wings (Y in [-10.12, +2.80])
    add_box(mesh, "Core_MidBand", CORE_X0, CORE_X1, SW_Y1, W_Y1, Z_GROUND, z_core_top, brick)
    #    1b) NW step band respecting exact OSM indent v01-v02 (X >= -17.22, Y in [+2.80, +4.32])!
    add_box(mesh, "Core_NWIndentBand", -17.22, CORE_X1, W_Y1, NW_Y0, Z_GROUND, z_core_top, brick)
    #    2) Upper-mid band between NW brick block & East wing (Y in [+4.32, +8.02], X in [-9.07, +17.57])
    add_box(mesh, "Core_UpperMid", NW_X1, CORE_X1, NW_Y0, NE_Y0, Z_GROUND, z_core_top, brick)
    #    3) North inner core between NW & NE brick blocks (inset 0.22 m behind notch line Y = 11.46!)
    add_box(mesh, "Core_NorthIn", NW_X1, NE_X0, NE_Y0, CORE_Y1 - 0.22, Z_GROUND, z_core_top, brick)
    #    4) North collar stepping to North wing (Y in [11.24, 13.95], X in [-7.37, +6.35])
    add_box(mesh, "Core_NorthCollar", N_EAVE_X0, N_EAVE_X1, CORE_Y1 - 0.22, N_RET_Y0, Z_GROUND, z_core_top, brick)
    #    4b) Exact OSM stepped corner collar piers at v07-v08-v09 (NW) & v12-v13-v14 (NE) -> < 20 cm OSM fit!
    add_box(mesh, "Core_NorthStepW", -8.25, N_EAVE_X0, CORE_Y1 - 0.22, 13.92, Z_GROUND, z_core_top, brick)
    add_box(mesh, "Core_NorthStepE", N_EAVE_X1, 7.39, CORE_Y1 - 0.22, 14.06, Z_GROUND, z_core_top, brick)
    #    5) North projecting wing core (Y in [+13.95, +17.80], X in [-5.72, +4.70])
    add_box(mesh, "Core_NorthWing", N_CORE_X0, N_CORE_X1, N_RET_Y0, N_Y_CORE, Z_GROUND, z_core_top, brick)
    #    6) East projecting wing core (X in [+17.57, +18.36], Y in [-10.41, +8.02])
    add_box(mesh, "Core_EastWing", CORE_X1, E_X_CORE, E_Y0, E_Y1, Z_GROUND, z_core_top, brick)
    #    7) South inner core between SW & SE brick blocks (inset 0.22 m behind notch line Y = -13.76!)
    add_box(mesh, "Core_SouthIn", SW_X1, SE_X0, CORE_Y0 + 0.22, SW_Y1, Z_GROUND, z_core_top, brick)
    #    8) South projecting wing core (Y in [-14.36, -13.54], X in [-8.35, +7.53])
    add_box(mesh, "Core_SouthWing", S_X0, S_X1, S_Y_CORE, CORE_Y0 + 0.22, Z_GROUND, z_core_top, brick)
    #    9) Small SE strip between E_Y0 (-10.41) and SW_Y1 (-10.12) inside X in [8.05, 17.57]
    add_box(mesh, "Core_SEFill", SE_X0, CORE_X1, E_Y0, SW_Y1, Z_GROUND, z_core_top, brick)

    # B. 4 Robust Warm Red-Terracotta Brick Corner Blocks (Z = 0.00 -> 13.15 m, matching pce_hed_05!)
    #    Note: NW/SW/SE/NE brick blocks abut Core_* with OPPOSITE normals -> ZERO coplanar faces!
    brick_blocks = [
        ("CornerBrick_NW", NW_X0, NW_X1, NW_Y0, NW_Y1),
        ("CornerBrick_NE", NE_X0, NE_X1, NE_Y0, NE_Y1),
        ("CornerBrick_SE", SE_X0, SE_X1, SE_Y0, SE_Y1),
        ("CornerBrick_SW", SW_X0, SW_X1, SW_Y0, SW_Y1),
    ]
    for name, x0, x1, y0, y1 in brick_blocks:
        # Solid warm red-terracotta brick wall mass (0.00 -> 12.84 m)
        add_box(mesh, name + "_Brick", x0, x1, y0, y1, Z_GROUND, Z_BRICK_NECK, brick)
        # Subtle 4 cm recessed shadow reveal collar below coping (12.84 -> 12.92 m)
        add_box(mesh, name + "_Reveal", x0 + 0.04, x1 - 0.04, y0 + 0.04, y1 - 0.04, Z_BRICK_NECK, Z_BRICK_CAP_BOT, conc)
        # Crisp cream-white precast concrete parapet coping (12.92 -> 13.15 m)
        add_box(mesh, name + "_Coping", x0, x1, y0, y1, Z_BRICK_CAP_BOT, Z_BRICK_TOP, conc)

    # C. Disjoint Flat TPO Roof Membrane Deck (12.48 -> 12.60 m, strictly atop Core_*)
    add_box(mesh, "Roof_MidBand", CORE_X0, CORE_X1, SW_Y1, W_Y1, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NWIndentBand", -17.22, CORE_X1, W_Y1, NW_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_UpperMid", NW_X1, CORE_X1, NW_Y0, NE_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NorthIn", NW_X1, NE_X0, NE_Y0, CORE_Y1 - 0.22, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NorthCollar", N_EAVE_X0, N_EAVE_X1, CORE_Y1 - 0.22, N_RET_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NorthStepW", -8.25, N_EAVE_X0, CORE_Y1 - 0.22, 13.92, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NorthStepE", N_EAVE_X1, 7.39, CORE_Y1 - 0.22, 14.06, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NorthWing", N_CORE_X0, N_CORE_X1, N_RET_Y0, N_Y_CORE, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_EastWing", CORE_X1, E_X_CORE, E_Y0, E_Y1, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_SouthIn", SW_X1, SE_X0, CORE_Y0 + 0.22, SW_Y1, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_SouthWing", S_X0, S_X1, S_Y_CORE, CORE_Y0 + 0.22, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_SEFill", SE_X0, CORE_X1, E_Y0, SW_Y1, z_core_top, Z_ROOF_DECK, roof)


# ==============================================================================
# 2. 3 Stories of Projecting Waffle-Slab Eaves & Continuous Ribbon Glazing
# ==============================================================================
def build_three_story_wings(mesh, slots: dict[str, int]):
    conc = slots["SSLPrecastConcrete"]
    frame = slots["SSLDarkFrame"]
    spandrel = slots["SSLSpandrelDark"]
    glass = slots["SSLWindowGlass"]

    # --------------------------------------------------------------------------
    # A. NORTH CRUCIFORM WING (+Y HERO FACADE & E/W SIDE RETURNS — verified in pce_hed_05!)
    # --------------------------------------------------------------------------
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        is_gf = (fl == 0)

        # North front glazing (X in [-5.72, +4.70] -> 3 wide reading-room bays, glass at Y = +18.12!)
        add_ribbon_window_story(
            mesh, f"NorthFront_F{fl + 1}", "+Y",
            N_CORE_X0, N_CORE_X1, N_Y_CORE, N_Y_GLASS, z0, z1,
            n_bays=3, bay_offset=0, slots=slots,
            is_ground_floor=is_gf, detailed=True,
        )
        # East side return glazing of North wing (Y in [13.95, 17.80], glass at X = +5.00 -> 1 wide bay!)
        add_ribbon_window_story(
            mesh, f"NorthRetE_F{fl + 1}", "+X",
            N_RET_Y0, N_Y_CORE, N_CORE_X1, N_GLASS_X1, z0, z1,
            n_bays=1, bay_offset=3, slots=slots,
            is_ground_floor=is_gf, detailed=True,
        )
        # West side return glazing of North wing (Y in [13.95, 17.80], glass at X = -6.02 -> 1 wide bay!)
        add_ribbon_window_story(
            mesh, f"NorthRetW_F{fl + 1}", "-X",
            N_RET_Y0, N_Y_CORE, N_CORE_X0, N_GLASS_X0, z0, z1,
            n_bays=1, bay_offset=4, slots=slots,
            is_ground_floor=is_gf, detailed=True,
        )
        # Recessed dark bronze structural corner closure mullions at NE & NW glass corners of North wing!
        z_bot_col = Z_GROUND if is_gf else (z0 + EAVE_TOP)
        z_top_col = z1 - EAVE_DROP
        add_box(mesh, f"NorthCorPierE_F{fl + 1}", N_CORE_X1, N_GLASS_X1 + 0.14, N_Y_CORE, N_Y_GLASS + 0.14, z_bot_col, z_top_col, frame)
        add_box(mesh, f"NorthCorPierW_F{fl + 1}", N_GLASS_X0 - 0.14, N_CORE_X0, N_Y_CORE, N_Y_GLASS + 0.14, z_bot_col, z_top_col, frame)

        # Continuous projecting waffle-slab eaves wrapping North face + E/W returns (disjoint at Y = N_Y_CORE!)
        add_waffle_slab_eave(
            mesh, f"NorthEave_F{fl + 1}", "+Y",
            N_EAVE_X0, N_EAVE_X1, N_Y_CORE, N_Y_EAVE, z1,
            n_coffers=12, conc_slot=conc, with_coffers=True,
        )
        add_waffle_slab_eave(
            mesh, f"NorthRetEEave_F{fl + 1}", "+X",
            N_RET_Y0, N_Y_CORE, N_CORE_X1, N_EAVE_X1, z1,
            n_coffers=4, conc_slot=conc, with_coffers=True,
        )
        add_waffle_slab_eave(
            mesh, f"NorthRetWEave_F{fl + 1}", "-X",
            N_RET_Y0, N_Y_CORE, N_CORE_X0, N_EAVE_X0, z1,
            n_coffers=4, conc_slot=conc, with_coffers=True,
        )

    # Crisp low cream-white roof parapet wrapping North wing (12.72 -> 13.05 m, strictly atop roof eaves!)
    add_box(mesh, "North_ParapetN", N_EAVE_X0, N_EAVE_X1, N_Y_CORE, N_Y_EAVE - 0.14, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)
    add_box(mesh, "North_ParapetE", N_CORE_X1, N_EAVE_X1 - 0.14, N_RET_Y0, N_Y_CORE, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)
    add_box(mesh, "North_ParapetW", N_EAVE_X0 + 0.14, N_CORE_X0, N_RET_Y0, N_Y_CORE, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # --------------------------------------------------------------------------
    # B. EAST CRUCIFORM WING (+X HERO SE-VISIBLE — 5 bays x 3 stories, 15 waffle coffers!)
    # --------------------------------------------------------------------------
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"East_F{fl + 1}", "+X",
            E_Y0, E_Y1, E_X_CORE, E_X_GLASS, z0, z1,
            n_bays=5, bay_offset=5, slots=slots,
            is_ground_floor=(fl == 0), detailed=True,
        )
        add_waffle_slab_eave(
            mesh, f"EastEave_F{fl + 1}", "+X",
            E_Y0, E_Y1, E_X_CORE, E_X_EAVE, z1,
            n_coffers=15, conc_slot=conc, with_coffers=True,
        )
    add_box(mesh, "East_Parapet", E_X_CORE, E_X_EAVE - 0.14, E_Y0, E_Y1, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # --------------------------------------------------------------------------
    # C. SOUTH CRUCIFORM WING (-Y UNSEEN FROM EQUAD — clean simplified eaves & mullions!)
    # --------------------------------------------------------------------------
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"South_F{fl + 1}", "-Y",
            S_X0, S_X1, S_Y_CORE, S_Y_GLASS, z0, z1,
            n_bays=5, bay_offset=10, slots=slots,
            is_ground_floor=(fl == 0), detailed=False,
        )
        add_waffle_slab_eave(
            mesh, f"SouthEave_F{fl + 1}", "-Y",
            S_X0, S_X1, S_Y_CORE, S_Y_EAVE, z1,
            n_coffers=5, conc_slot=conc, with_coffers=False,
        )
    add_box(mesh, "South_Parapet", S_X0, S_X1, S_Y_EAVE + 0.14, S_Y_CORE, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # --------------------------------------------------------------------------
    # D. WEST CRUCIFORM WING (-X MEETS SSC 1F SHARED LOBBY — 4 bays x 3 stories!)
    # --------------------------------------------------------------------------
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"West_F{fl + 1}", "-X",
            W_Y0, W_Y1, W_X_CORE, W_X_GLASS, z0, z1,
            n_bays=4, bay_offset=15, slots=slots,
            is_ground_floor=(fl == 0), detailed=(fl > 0),
        )
        add_waffle_slab_eave(
            mesh, f"WestEave_F{fl + 1}", "-X",
            W_Y0, W_Y1, W_X_CORE, W_X_EAVE, z1,
            n_coffers=12, conc_slot=conc, with_coffers=(fl > 0),
        )
    add_box(mesh, "West_Parapet", W_X_EAVE + 0.14, W_X_CORE, W_Y0, W_Y1, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # --------------------------------------------------------------------------
    # E. Recessed Vertical Shadow Reveal Notches between Brick Corner Blocks & Cruciform Wings
    #    (exact OSM indentations v05-v09, v12-v16 on North; v23-v25, v28-v30 on South — flush inside OSM!)
    # --------------------------------------------------------------------------
    notches = [
        ("Notch_NW", "+Y", NW_X1, -8.25, CORE_Y1 - 0.22, 19),
        ("Notch_NE", "+Y", 7.39, NE_X0, CORE_Y1 - 0.22, 20),
        ("Notch_SW", "-Y", SW_X1, S_X0, CORE_Y0 + 0.22, 21),
        ("Notch_SE", "-Y", S_X1, SE_X0, CORE_Y0 + 0.22, 22),
    ]
    for name, fdir, x0, x1, y_wall, b_idx in notches:
        if x1 - x0 < 0.35:
            continue
        sign = 1.0 if fdir == "+Y" else -1.0
        for fl in range(N_FLOORS):
            zf0 = fl * FLOOR_H
            zf1 = (fl + 1) * FLOOR_H
            z_b = Z_GROUND if fl == 0 else (zf0 + EAVE_TOP)
            z_t = zf1 - EAVE_DROP
            put_oriented_box(
                mesh, name + "_Band", fdir,
                x0 + 0.02, x1 - 0.02, y_wall, y_wall + sign * 0.22,
                z_t, zf1 + EAVE_TOP, spandrel,
            )
            put_oriented_box(mesh, name + "_JambL", fdir, x0 + 0.02, x0 + 0.09, y_wall, y_wall + sign * 0.18, z_b, z_t, frame)
            put_oriented_box(mesh, name + "_JambR", fdir, x1 - 0.09, x1 - 0.02, y_wall, y_wall + sign * 0.18, z_b, z_t, frame)
            add_glass_quad(
                mesh, name + "_Glass", fdir,
                y_wall + sign * 0.05,
                x0 + 0.08, x1 - 0.08, z_b + 0.02, z_t - 0.02,
                b_idx * ROOM_W + 0.70, b_idx * ROOM_W + 2.50, glass,
            )
        put_oriented_box(
            mesh, name + "_Parapet", fdir,
            x0 + 0.02, x1 - 0.02, y_wall, y_wall + sign * 0.22,
            Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc,
        )

    # Crisp roof parapet caps on North collar step piers & NW indent step
    add_box(mesh, "RoofCollar_ParapetW", -8.25, N_EAVE_X0, CORE_Y1 - 0.22, 13.92, Z_ROOF_DECK, Z_PARAPET_TOP, conc)
    add_box(mesh, "RoofCollar_ParapetE", N_EAVE_X1, 7.39, CORE_Y1 - 0.22, 14.06, Z_ROOF_DECK, Z_PARAPET_TOP, conc)
    add_box(mesh, "RoofRim_NWStep", -17.22, -16.88, W_Y1, NW_Y0, Z_ROOF_DECK, Z_PARAPET_TOP, conc)


# ==============================================================================
# 3. Low Recessed Rooftop Mechanical Screen Box (12.60 -> 15.00 m!)
# ==============================================================================
def build_rooftop_mechanical_box(mesh, slots: dict[str, int]):
    """Low setback Pereira precast concrete + vertical louver rooftop mechanical screen (to 15.00 m)."""
    conc = slots["SSLPrecastConcrete"]
    dark = slots["SSLSpandrelDark"]
    louver = slots["SSLPenthouseLouver"]
    roof = slots["SSLRoofMembrane"]

    mx0, mx1 = -6.80, 6.20
    my0, my1 = -7.20, 7.20
    z0 = Z_ROOF_DECK        # 12.60 m
    z_sill = 12.96
    z_head = 14.66
    z_top = Z_MECH_TOP      # 15.00 m exact verified 3-story peak!
    t = 0.36

    # Inner recessed mechanical enclosure & flat roof cap
    add_box(mesh, "Mech_Core", mx0 + t, mx1 - t, my0 + t, my1 - t, z0, z_top - 0.20, dark)
    add_box(mesh, "Mech_Roof", mx0 + t, mx1 - t, my0 + t, my1 - t, z_top - 0.20, z_top - 0.10, roof)

    # Disjoint perimeter concrete base curb & top header coping
    for lbl, zb, zt in (("Mech_Base", z0, z_sill), ("Mech_Top", z_head, z_top)):
        add_box(mesh, lbl + "N", mx0, mx1, my1 - t, my1, zb, zt, conc)
        add_box(mesh, lbl + "S", mx0, mx1, my0, my0 + t, zb, zt, conc)
        add_box(mesh, lbl + "W", mx0, mx0 + t, my0 + t, my1 - t, zb, zt, conc)
        add_box(mesh, lbl + "E", mx1 - t, mx1, my0 + t, my1 - t, zb, zt, conc)

    # Solid corner concrete piers framing the louver bays
    c = 1.85
    for side, y0, y1 in (("N", my1 - t, my1), ("S", my0, my0 + t)):
        add_box(mesh, f"Mech_CornerW_{side}", mx0, mx0 + c, y0, y1, z_sill, z_head, conc)
        add_box(mesh, f"Mech_CornerE_{side}", mx1 - c, mx1, y0, y1, z_sill, z_head, conc)
    for side, x0, x1 in (("W", mx0, mx0 + t), ("E", mx1 - t, mx1)):
        add_box(mesh, f"Mech_CornerS_{side}", x0, x1, my0 + t, my0 + c, z_sill, z_head, conc)
        add_box(mesh, f"Mech_CornerN_{side}", x0, x1, my1 - c, my1 - t, z_sill, z_head, conc)

    # Rhythmic vertical metallic louver blades on visible North (+Y) & East (+X) faces
    lx0, lx1 = mx0 + c, mx1 - c
    n_n = max(8, round((lx1 - lx0) / 0.48))
    pitch_n = (lx1 - lx0) / n_n
    for k in range(n_n):
        xc = lx0 + (k + 0.5) * pitch_n
        add_box(mesh, "Mech_LouverN", xc - 0.032, xc + 0.032, my1 - 0.22, my1 - 0.06, z_sill, z_head, louver)

    ly0, ly1 = my0 + c, my1 - c
    n_e = max(8, round((ly1 - ly0) / 0.48))
    pitch_e = (ly1 - ly0) / n_e
    for k in range(n_e):
        yc = ly0 + (k + 0.5) * pitch_e
        add_box(mesh, "Mech_LouverE", mx1 - 0.22, mx1 - 0.06, yc - 0.032, yc + 0.032, z_sill, z_head, louver)

    # Clean solid louver panels on unseen South & West sides
    add_box(mesh, "Mech_LouverS", lx0, lx1, my0 + 0.12, my0 + 0.22, z_sill, z_head, louver)
    add_box(mesh, "Mech_LouverW", mx0 + 0.12, mx0 + 0.22, ly0, ly1, z_sill, z_head, louver)


# ==============================================================================
# Entry Point invoked by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_cores_and_brick_corners(mesh, slots)
    build_three_story_wings(mesh, slots)
    build_rooftop_mechanical_box(mesh, slots)
