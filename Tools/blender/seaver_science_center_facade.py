"""P2 South Horizon landmark builder for Frank R. Seaver Science Center (SSC).

Invoked automatically by Tools/blender/make_building.py via `build_asset(mesh, asset)` when
building `Art/Source/landmarks/lm_seaver_science_center/asset.json`.

Coordinate frame (local metres, right-handed, origin at OSM centroid (-61.544, -56.063) grounded at z = 0):
    +X : ESE along Bloom Walk (compass 117.965 deg) -> East brick towers & 1F shared glass lobby toward SSL
    -X : WNW (compass 297.965 deg) -> West brick towers & cantilevered waffle-slab end toward RTH
    +Y : NNE (compass 27.965 deg)  -> North eQuad-facing HERO facade (visible above HEDCO/PCE!)
    -Y : SSW (compass 207.965 deg) -> South facade (unseen from eQuad; simplified clean geometry)
    +Z : Up (0.000 m ground -> 29.85 m main roof parapet -> 31.50 m brick corner towers -> 33.72 m penthouse)

Architectural basis:
    - William L. Pereira & Associates (1969-1970), 7 levels + recessed vertical-louvered rooftop penthouse
    - OSM way/406923894@v4 footprint (60.22 m x 23.11 m, 1149.70 m2) + LA County LARIAC6 2020 LiDAR (33.72 m)
    - Verified against pce_hed_10_flickr_equad.jpg, rth_03_viterbi_ly3j3896.jpg, rth_14_acmartin_05.jpg, DPR-523
    - Unified M_Arch_InteriorRoomGrid UV0 on SSCWindowGlass across all 7 stories:
        RoomWidth = 3.84 m, RoomHeight = 4.15 m
"""

from __future__ import annotations

from facade_elements import slots_of
from make_street_furniture import box


# ==============================================================================
# Exact OSM Footprint & Vertical Datum Constants (local metres, hdg = 117.965 deg)
# ==============================================================================
# 4 Red-Terracotta Brick Corner Towers (exact OSM bounds)
NW_X0, NW_X1, NW_Y0, NW_Y1 = -25.37, -19.31, 6.99, 10.76
NE_X0, NE_X1, NE_Y0, NE_Y1 = 15.13, 21.25, 6.98, 10.57
SW_X0, SW_X1, SW_Y0, SW_Y1 = -25.51, -19.33, -10.54, -6.87
SE_X0, SE_X1, SE_Y0, SE_Y1 = 15.24, 21.44, -10.59, -7.00

# North & South Long Cantilevered Waffle-Slab Spans (exact OSM v28-v29 & v10-v11)
N_X0, N_X1 = -17.46, 13.31
Y_N_EAVE = 11.67
Y_N_GLASS = 9.95
Y_N_CORE = 9.62
Y_N_NOTCH = 8.58

S_X0, S_X1 = -17.39, 13.39
Y_S_EAVE = -11.44
Y_S_GLASS = -9.75
Y_S_CORE = -9.42
Y_S_NOTCH = -8.55

# West Short Cantilevered End (exact OSM v19-v20)
W_Y0, W_Y1 = -5.22, 5.54
X_W_EAVE = -27.61
X_W_GLASS = -25.85
X_W_CORE = -25.50
X_W_NOTCH = -23.80

# East Upper Cantilevered End (2F-7F over 1F shared lobby, aligned to exact OSM v03 & v36!) & 1F Shared Glass Lobby
E_Y0, E_Y1 = -5.45, 3.88
X_E_EAVE = 23.45
X_E_GLASS = 21.70
X_E_CORE = 21.38
X_E_NOTCH = 19.30

LOBBY_X0 = 19.30
LOBBY_X_STEP = 31.33
LOBBY_X1 = 32.38     # 6-22 cm inside slanted OSM party line v37-v00 -> 0.0000 m2 overlap with SSL!
LOBBY_Y0_MAIN = -5.46
LOBBY_Y0_TIP = -5.16
LOBBY_Y1 = 3.88

# Unified Vertical Datum (7 equal stories -> exact M_Arch_InteriorRoomGrid alignment!)
Z_GROUND = 0.00
N_FLOORS = 7
FLOOR_H = 4.15
ROOM_W = 3.84        # 30.77 m / 8 bays = 3.846 m (3 waffle coffers @ 1.28 m per bay!)
ROOM_H = FLOOR_H     # 4.15 m

EAVE_DROP = 0.22     # Coffer rib bottom below floor datum (0.32 m deep crisp waffle coffers!)
EAVE_PLATE = 0.10    # Solid upper slab bottom above floor datum
EAVE_TOP = 0.44      # Top of slab above floor datum (0.66 m bold Pereira precast fascia)

Z_ROOF_LINE = N_FLOORS * FLOOR_H           # 29.05 m
Z_ROOF_EAVE_TOP = Z_ROOF_LINE + EAVE_TOP   # 29.49 m
Z_ROOF_DECK = 29.35
Z_PARAPET_TOP = 29.85
Z_TOWER_NECK = 31.10
Z_TOWER_CAP_BOT = 31.18
Z_TOWER_TOP = 31.50
Z_PENTHOUSE_TOP = 33.72                    # Exact LARIAC6 2020 LiDAR peak height!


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
    """Place a box along a cardinal facade with s along the wall and d increasing outward."""
    c0, c1 = (d_inner, d_outer) if d_inner <= d_outer else (d_outer, d_inner)
    if face_dir in ("+Y", "-Y"):
        add_box(mesh, group, s0, s1, c0, c1, z0, z1, slot)
    else:
        add_box(mesh, group, c0, c1, s0, s1, z0, z1, slot)


# ==============================================================================
# Reusable Pereira Architectural Modules (Waffle-Slab Eave + Ribbon Window Band)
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
    """Build one William Pereira projecting precast concrete waffle-slab sunshade eave.

    Strictly non-coplanar layered anatomy:
      - Upper solid plate: z in [z_datum + EAVE_PLATE, z_datum + EAVE_TOP]
      - Underside coffer grid (strictly below z_datum + EAVE_PLATE):
          outer fascia rim, inner wall rim, (n_coffers + 1) transverse ribs,
          and n_coffers disjoint longitudinal mid-rib segments stepped +2 cm up from rib bottom.
    """
    z_bot = z_datum - EAVE_DROP
    z_mid = z_datum + EAVE_PLATE
    z_top = z_datum + EAVE_TOP

    if not with_coffers:
        # Clean simplified solid projecting eave for unseen South elevation
        put_oriented_box(mesh, group + "_Solid", face_dir, s0, s1, d_inner, d_outer, z_bot, z_top, conc_slot)
        return

    # 1. Continuous upper structural slab plate (z_mid -> z_top)
    put_oriented_box(mesh, group + "_Plate", face_dir, s0, s1, d_inner, d_outer, z_mid, z_top, conc_slot)

    sign = 1.0 if d_outer >= d_inner else -1.0
    rim_out = 0.24
    rim_in = 0.24
    d_out_in = d_outer - sign * rim_out
    d_in_out = d_inner + sign * rim_in

    # 2. Outer flat fascia drop beam & inner wall drop rim (z_bot -> z_mid)
    put_oriented_box(mesh, group + "_OuterRim", face_dir, s0, s1, d_out_in, d_outer, z_bot, z_mid, conc_slot)
    put_oriented_box(mesh, group + "_InnerRim", face_dir, s0, s1, d_inner, d_in_out, z_bot, z_mid, conc_slot)

    # 3. Rhythmic transverse waffle ribs (strictly between d_in_out and d_out_in -> ZERO overlap!)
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

    # 4. Mid-depth longitudinal waffle rib segments (disjoint in s AND +2 cm stepped from z_bot!)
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
    """Build one story of recessed dark-frame ribbon glazing + spandrel/plinth + structural mullions.

    Depth planes measured outward from d_core toward d_glass (zero coplanar overlaps):
      spandrel / plinth : d_core -> d_glass + 0.14*sign (solid sill band below glazing)
      structural piers  : d_glass + 0.04*sign -> d_glass + 0.24*sign (every structural bay)
      dark frame jambs  : d_glass + 0.04*sign -> d_glass + 0.14*sign
      intermediate mulls: d_glass + 0.04*sign -> d_glass + 0.12*sign (2 cm behind pier front!)
      awning transom    : d_glass + 0.05*sign -> d_glass + 0.11*sign (1 cm clear front & back!)
      glass quad (UV0)  : d_glass (4 cm behind frame back -> zero overlap!)
    """
    conc = slots["SSCPrecastConcrete"]
    spandrel = slots["SSCSpandrelDark"]
    frame = slots["SSCDarkFrame"]
    glass = slots["SSCWindowGlass"]
    sign = 1.0 if face_dir in ("+Y", "+X") else -1.0

    z_slab_top = Z_GROUND if is_ground_floor else (z_floor + EAVE_TOP)
    z_head = z_next - EAVE_DROP
    z_sill = (Z_GROUND + 0.44) if is_ground_floor else (z_slab_top + 0.60)
    sill_slot = conc if is_ground_floor else spandrel

    # 1. Continuous ground concrete plinth (1F) or dark recessed window spandrel band (2F-7F)
    put_oriented_box(
        mesh, group + "_SillBand", face_dir,
        s0, s1, d_core, d_glass + sign * 0.14,
        z_slab_top, z_sill, sill_slot,
    )

    # 2. Dark aluminum head & sill rails (strictly between z_sill and z_head)
    fw = 0.065
    d_f0 = d_glass + sign * 0.04
    d_f1 = d_glass + sign * 0.14
    put_oriented_box(mesh, group + "_SillRail", face_dir, s0, s1, d_f0, d_f1, z_sill, z_sill + fw, frame)
    put_oriented_box(mesh, group + "_HeadRail", face_dir, s0, s1, d_f0, d_f1, z_head - fw, z_head, frame)

    # 3. Structural bay mullions & intermediate pane mullions (3 panes per bay matching waffle-rib grid!)
    #    Dark bronze anodized aluminum across all vertical mullions so horizontal ribbon bands read continuously!
    span = s1 - s0
    bay_w = span / n_bays
    pier_half = 0.09
    end_w = 0.16
    z_win0 = z_sill + fw
    z_win1 = z_head - fw
    z_transom = z_win0 + (z_win1 - z_win0) * (0.68 if is_ground_floor else 0.40)

    # Pier X bounds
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

    # Per-bay intermediate vertical mullions, awning transom bar, and RoomGrid glass quad
    for b in range(n_bays):
        ba = pier_edges[b][1]
        bb = pier_edges[b + 1][0]
        if bb - ba < 0.30:
            continue

        if detailed:
            # 2 slim vertical dark mullions -> 3 panes per bay aligned with the 3 waffle ribs above!
            for sub in (1, 2):
                sm = ba + (bb - ba) * (sub / 3.0)
                put_oriented_box(
                    mesh, group + "_Mullion", face_dir,
                    sm - 0.025, sm + 0.025,
                    d_glass + sign * 0.04, d_glass + sign * 0.12,
                    z_win0, z_win1, frame,
                )
            # Crisp horizontal awning-window transom bar (stepped 1 cm front & back from mullions -> ZERO overlap!)
            put_oriented_box(
                mesh, group + "_Transom", face_dir,
                ba, bb,
                d_glass + sign * 0.05, d_glass + sign * 0.11,
                z_transom - 0.028, z_transom + 0.028, frame,
            )
        else:
            # Simplified single center mullion + transom for unseen South face
            sm = (ba + bb) * 0.5
            put_oriented_box(
                mesh, group + "_MullionS", face_dir,
                sm - 0.025, sm + 0.025,
                d_glass + sign * 0.04, d_glass + sign * 0.11,
                z_win0, z_win1, frame,
            )

        # Single outward-facing glass quad with exact uniform RoomWidth x RoomHeight UV0!
        u0 = (bay_offset + b) * ROOM_W + 0.14
        u1 = (bay_offset + b + 1) * ROOM_W - 0.14
        add_glass_quad(
            mesh, group + "_Glass", face_dir,
            d_glass, ba - 0.01, bb + 0.01,
            z_win0 - 0.01, z_win1 + 0.01,
            u0, u1, glass,
        )


# ==============================================================================
# 1. Core Volumes, 4 Red-Brick Corner Towers & Roof Decks
# ==============================================================================
def build_cores_and_brick_towers(mesh, slots: dict[str, int]):
    brick = slots["SSCRedBrick"]
    conc = slots["SSCPrecastConcrete"]
    roof = slots["SSCRoofMembrane"]

    # Strictly disjoint interior core blocks (stop at Z_ROOF_DECK - 0.12 so roof membrane never coplanar!)
    z_core_top = Z_ROOF_DECK - 0.12
    # A. Central core spanning between brick towers & North/South notches (recessed 0.22 m behind notch line!)
    add_box(mesh, "Core_Center", NW_X1, NE_X0, Y_S_NOTCH + 0.22, Y_N_NOTCH - 0.22, Z_GROUND, z_core_top, brick)
    # B. North & South bay core extensions behind recessed window glazing
    add_box(mesh, "Core_North", N_X0, N_X1, Y_N_NOTCH - 0.22, Y_N_CORE, Z_GROUND, z_core_top, brick)
    add_box(mesh, "Core_South", S_X0, S_X1, Y_S_CORE, Y_S_NOTCH + 0.22, Z_GROUND, z_core_top, brick)
    # C. West bay core extension behind West glazing (X: -25.50 -> -19.31, Y: -5.22 -> +5.54)
    add_box(mesh, "Core_West", X_W_CORE, NW_X1, W_Y0, W_Y1, Z_GROUND, z_core_top, brick)
    # D. West corner connector necks behind West reveal notches (matching OSM v16-v18 & v20-v22)
    add_box(mesh, "Core_NWNeck", X_W_NOTCH, NW_X1, W_Y1, NW_Y0, Z_GROUND, z_core_top, brick)
    add_box(mesh, "Core_SWNeck", -23.86, SW_X1, SW_Y1, W_Y0, Z_GROUND, z_core_top, brick)
    # E. East inner core (X: +15.13 -> +19.30, Y: -7.00 -> +6.98) — strictly inside OSM!
    add_box(mesh, "Core_EastIn", NE_X0, X_E_NOTCH, SE_Y1, NE_Y0, Z_GROUND, z_core_top, brick)
    # F. East upper bay backing (2F-7F only, starts cleanly ABOVE 1F shared lobby roof at 4.57 m!)
    z_lobby_top = FLOOR_H + EAVE_TOP
    add_box(mesh, "Core_EastUpper", X_E_NOTCH, X_E_CORE, E_Y0, E_Y1, z_lobby_top, z_core_top, brick)

    # G. 4 Bold Windowless Red-Terracotta Brick Corner Towers (Z = 0.00 -> 31.50 m)
    towers = [
        ("Tower_NW", NW_X0, NW_X1, NW_Y0, NW_Y1),
        ("Tower_NE", NE_X0, NE_X1, NE_Y0, NE_Y1),
        ("Tower_SW", SW_X0, SW_X1, SW_Y0, SW_Y1),
        ("Tower_SE", SE_X0, SE_X1, SE_Y0, SE_Y1),
    ]
    for name, x0, x1, y0, y1 in towers:
        # Solid red-terracotta brick shaft (0.00 -> 31.18 m)
        add_box(mesh, name + "_Brick", x0, x1, y0, y1, Z_GROUND, Z_TOWER_NECK, brick)
        # Subtle 4 cm recessed shadow collar below coping (31.18 -> 31.26 m, zero coplanar vertical edge!)
        add_box(mesh, name + "_Reveal", x0 + 0.04, x1 - 0.04, y0 + 0.04, y1 - 0.04, Z_TOWER_NECK, Z_TOWER_CAP_BOT, conc)
        # Crisp cream-white precast concrete roof coping parapet cap (31.26 -> 31.50 m)
        add_box(mesh, name + "_Coping", x0, x1, y0, y1, Z_TOWER_CAP_BOT, Z_TOWER_TOP, conc)

    # H. Disjoint Flat TPO Roof Membrane Deck (Z = 29.23 -> 29.35 m)
    add_box(mesh, "Roof_Center", NW_X1, NE_X0, Y_S_NOTCH + 0.22, Y_N_NOTCH - 0.22, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_North", N_X0, N_X1, Y_N_NOTCH - 0.22, Y_N_CORE, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_South", S_X0, S_X1, Y_S_CORE, Y_S_NOTCH + 0.22, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_West", X_W_CORE, NW_X1, W_Y0, W_Y1, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_NWNeck", X_W_NOTCH, NW_X1, W_Y1, NW_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_SWNeck", -23.86, SW_X1, SW_Y1, W_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_EastIn", NE_X0, X_E_NOTCH, SE_Y1, NE_Y0, z_core_top, Z_ROOF_DECK, roof)
    add_box(mesh, "Roof_EastUp", X_E_NOTCH, X_E_CORE, E_Y0, E_Y1, z_core_top, Z_ROOF_DECK, roof)


# ==============================================================================
# 2. 7 Stories of Waffle-Slab Eaves, Recessed Ribbon Glazing & Corner Reveal Slots
# ==============================================================================
def build_seven_story_facades(mesh, slots: dict[str, int]):
    conc = slots["SSCPrecastConcrete"]
    frame = slots["SSCDarkFrame"]
    spandrel = slots["SSCSpandrelDark"]

    # A. NORTH HERO FACADE (+Y, 8 bays x 7 stories, 24 waffle coffers per eave!)
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"North_F{fl + 1}", "+Y",
            N_X0, N_X1, Y_N_CORE, Y_N_GLASS, z0, z1,
            n_bays=8, bay_offset=0, slots=slots,
            is_ground_floor=(fl == 0), detailed=True,
        )
        add_waffle_slab_eave(
            mesh, f"NorthEave_F{fl + 1}", "+Y",
            N_X0, N_X1, Y_N_CORE, Y_N_EAVE, z1,
            n_coffers=24, conc_slot=conc, with_coffers=True,
        )
    # North main roof perimeter parapet above top waffle slab (29.47 -> 29.85 m)
    add_box(mesh, "North_Parapet", N_X0, N_X1, Y_N_CORE, Y_N_EAVE - 0.14, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # B. WEST SHORT FACADE (-X, 3 bays x 7 stories, 9 waffle coffers per eave!)
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"West_F{fl + 1}", "-X",
            W_Y0, W_Y1, X_W_CORE, X_W_GLASS, z0, z1,
            n_bays=3, bay_offset=8, slots=slots,
            is_ground_floor=(fl == 0), detailed=True,
        )
        add_waffle_slab_eave(
            mesh, f"WestEave_F{fl + 1}", "-X",
            W_Y0, W_Y1, X_W_CORE, X_W_EAVE, z1,
            n_coffers=9, conc_slot=conc, with_coffers=True,
        )
    add_box(mesh, "West_Parapet", X_W_EAVE + 0.14, X_W_CORE, W_Y0, W_Y1, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # C. EAST UPPER FACADE (+X, 2F-7F above 1F shared glass lobby, 3 bays x 6 stories, 9 waffle coffers!)
    for fl in range(1, N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"East_F{fl + 1}", "+X",
            E_Y0, E_Y1, X_E_CORE, X_E_GLASS, z0, z1,
            n_bays=3, bay_offset=11, slots=slots,
            is_ground_floor=False, detailed=True,
        )
        add_waffle_slab_eave(
            mesh, f"EastEave_F{fl + 1}", "+X",
            E_Y0, E_Y1, X_E_CORE, X_E_EAVE, z1,
            n_coffers=9, conc_slot=conc, with_coffers=True,
        )
    add_box(mesh, "East_Parapet", X_E_CORE, X_E_EAVE - 0.14, E_Y0, E_Y1, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # D. SOUTH FACADE (-Y, unseen from eQuad -> clean simplified eaves & mullions!)
    for fl in range(N_FLOORS):
        z0 = fl * FLOOR_H
        z1 = (fl + 1) * FLOOR_H
        add_ribbon_window_story(
            mesh, f"South_F{fl + 1}", "-Y",
            S_X0, S_X1, Y_S_CORE, Y_S_GLASS, z0, z1,
            n_bays=8, bay_offset=14, slots=slots,
            is_ground_floor=(fl == 0), detailed=False,
        )
        add_waffle_slab_eave(
            mesh, f"SouthEave_F{fl + 1}", "-Y",
            S_X0, S_X1, Y_S_CORE, Y_S_EAVE, z1,
            n_coffers=8, conc_slot=conc, with_coffers=False,
        )
    add_box(mesh, "South_Parapet", S_X0, S_X1, Y_S_EAVE + 0.14, Y_S_CORE, Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc)

    # E. 4 Recessed Vertical Shadow Reveal Slots between Brick Corner Towers & Waffle-Slab Bays
    #    (exact OSM notches v25-v27, v29-v31 on North; v11-v13, v08-v10 on South — recessed flush inside OSM!)
    notches = [
        ("Notch_NW", "+Y", NW_X1, N_X0, Y_N_NOTCH - 0.22, 22),
        ("Notch_NE", "+Y", N_X1, NE_X0, Y_N_NOTCH - 0.22, 23),
        ("Notch_SW", "-Y", SW_X1, S_X0, Y_S_NOTCH + 0.22, 24),
        ("Notch_SE", "-Y", S_X1, SE_X0, Y_S_NOTCH + 0.22, 25),
    ]
    glass = slots["SSCWindowGlass"]
    for name, fdir, x0, x1, y_wall, b_idx in notches:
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
            put_oriented_box(mesh, name + "_JambL", fdir, x0 + 0.02, x0 + 0.10, y_wall, y_wall + sign * 0.18, z_b, z_t, frame)
            put_oriented_box(mesh, name + "_JambR", fdir, x1 - 0.10, x1 - 0.02, y_wall, y_wall + sign * 0.18, z_b, z_t, frame)
            add_glass_quad(
                mesh, name + "_Glass", fdir,
                y_wall + sign * 0.05,
                x0 + 0.09, x1 - 0.09, z_b + 0.02, z_t - 0.02,
                b_idx * ROOM_W + 0.80, b_idx * ROOM_W + 2.60, glass,
            )
        put_oriented_box(
            mesh, name + "_Parapet", fdir,
            x0 + 0.02, x1 - 0.02, y_wall, y_wall + sign * 0.22,
            Z_ROOF_EAVE_TOP, Z_PARAPET_TOP, conc,
        )

    # F. Side return parapet closures on West/East roof recesses so roof deck is fully framed
    add_box(mesh, "RoofRim_NW", X_W_NOTCH, NW_X1, W_Y1, NW_Y0, Z_ROOF_DECK, Z_PARAPET_TOP, conc)
    add_box(mesh, "RoofRim_SW", -23.86, SW_X1, SW_Y1, W_Y0, Z_ROOF_DECK, Z_PARAPET_TOP, conc)
    add_box(mesh, "RoofRim_NE", NE_X0, X_E_NOTCH, E_Y1, NE_Y0, Z_ROOF_DECK, Z_PARAPET_TOP, conc)
    add_box(mesh, "RoofRim_SE", SE_X0, X_E_NOTCH, SE_Y1, E_Y0, Z_ROOF_DECK, Z_PARAPET_TOP, conc)


# ==============================================================================
# 3. East 1-Story Shared Enclosed Glass Lobby Bridge (connects SSC to SSL!)
# ==============================================================================
def build_east_shared_lobby(mesh, slots: dict[str, int]):
    conc = slots["SSCPrecastConcrete"]
    frame = slots["SSCDarkFrame"]
    glass = slots["SSCWindowGlass"]
    roof = slots["SSCRoofMembrane"]
    brick = slots["SSCRedBrick"]

    z_eave_bot = FLOOR_H - EAVE_DROP     # 3.99 m
    z_eave_top = FLOOR_H + EAVE_TOP      # 4.57 m
    z_roof_top = FLOOR_H + 0.30          # 4.45 m
    z_plinth = 0.38

    # Inner recessed core inside the 1F glass lobby (starts strictly ABOVE z_plinth -> zero overlap!)
    add_box(mesh, "Lobby_Core", LOBBY_X0, LOBBY_X1 - 0.45, LOBBY_Y0_TIP + 0.55, LOBBY_Y1 - 0.55, z_plinth, z_eave_bot, brick)

    # Concrete base plinth (stepped cleanly at v01-v02 so 100% inside OSM footprint!)
    add_box(mesh, "Lobby_PlinthMain", LOBBY_X0, LOBBY_X_STEP, LOBBY_Y0_MAIN + 0.30, LOBBY_Y1 - 0.30, Z_GROUND, z_plinth, conc)
    add_box(mesh, "Lobby_PlinthTip", LOBBY_X_STEP, LOBBY_X1, LOBBY_Y0_TIP + 0.20, LOBBY_Y1 - 0.30, Z_GROUND, z_plinth, conc)

    # Projecting cream-white concrete roof eave canopy slab (matches SSC 1F waffle datum!)
    add_box(mesh, "Lobby_RoofEaveMain", LOBBY_X0, LOBBY_X_STEP, LOBBY_Y0_MAIN, LOBBY_Y1, z_eave_bot, z_eave_top, conc)
    add_box(mesh, "Lobby_RoofEaveTip", LOBBY_X_STEP, LOBBY_X1, LOBBY_Y0_TIP, LOBBY_Y1, z_eave_bot, z_eave_top, conc)
    # Recessed roof membrane panel strictly EAST of East_F2..F7 overhangs (X >= X_E_EAVE + 0.05 -> zero overlap!)
    add_box(mesh, "Lobby_RoofCap", X_E_EAVE + 0.05, LOBBY_X1 - 0.35, LOBBY_Y0_TIP + 0.35, LOBBY_Y1 - 0.35, z_eave_top, z_eave_top + 0.06, roof)

    # North (+Y) & South (-Y) floor-to-ceiling dark-frame shared lobby curtain walls (3 bays each)
    for lbl, fdir, y_glass, b_off in (
        ("Lobby_North", "+Y", LOBBY_Y1 - 0.42, 26),
        ("Lobby_South", "-Y", LOBBY_Y0_TIP + 0.42, 29),
    ):
        sign = 1.0 if fdir == "+Y" else -1.0
        lx0, lx1 = LOBBY_X0 + 0.10, LOBBY_X1 - 0.48  # Stops cleanly before Lobby_EastEnd (31.93..32.23) -> 0 coplanar!
        n_bays = 3
        bw = (lx1 - lx0) / n_bays
        # Top & bottom horizontal frames
        put_oriented_box(mesh, lbl + "_Head", fdir, lx0, lx1, y_glass + sign * 0.04, y_glass + sign * 0.14, z_eave_bot - 0.07, z_eave_bot, frame)
        put_oriented_box(mesh, lbl + "_Sill", fdir, lx0, lx1, y_glass + sign * 0.04, y_glass + sign * 0.14, z_plinth, z_plinth + 0.07, frame)
        for k in range(n_bays + 1):
            xm = lx0 + k * bw
            hw = 0.06 if (k == 0 or k == n_bays) else 0.045
            put_oriented_box(
                mesh, lbl + "_Post", fdir,
                xm - hw, xm + hw, y_glass + sign * 0.04, y_glass + sign * 0.16,
                z_plinth + 0.07, z_eave_bot - 0.07, frame,
            )
        # Mid-height entry door transom bar
        z_tr = 2.65
        put_oriented_box(
            mesh, lbl + "_Transom", fdir,
            lx0 + 0.06, lx1 - 0.06, y_glass + sign * 0.05, y_glass + sign * 0.12,
            z_tr - 0.03, z_tr + 0.03, frame,
        )
        for k in range(n_bays):
            bx0 = lx0 + k * bw + 0.05
            bx1 = lx0 + (k + 1) * bw - 0.05
            add_glass_quad(
                mesh, lbl + "_Glass", fdir,
                y_glass, bx0, bx1, z_plinth + 0.06, z_eave_bot - 0.06,
                (b_off + k) * ROOM_W + 0.15, (b_off + k + 1) * ROOM_W - 0.15, glass,
            )

    # Clean East closure end wall facing SSL's shared junction (recessed slightly inside LOBBY_X1)
    add_box(mesh, "Lobby_EastEnd", LOBBY_X1 - 0.45, LOBBY_X1 - 0.15, LOBBY_Y0_TIP + 0.35, LOBBY_Y1 - 0.35, z_plinth, z_eave_bot, frame)


# ==============================================================================
# 4. Prominent Recessed Rooftop Louvered Mechanical Penthouse (to 33.72 m!)
# ==============================================================================
def build_rooftop_penthouse(mesh, slots: dict[str, int]):
    """Build SSC's signature skyline rooftop louvered mechanical penthouse (pce_hed_10_flickr_equad.jpg)."""
    conc = slots["SSCPrecastConcrete"]
    dark = slots["SSCSpandrelDark"]
    louver = slots["SSCPenthouseLouver"]
    roof = slots["SSCRoofMembrane"]

    px0, px1 = -16.60, 12.50     # 29.10 m wide (centered on 7-story tower!)
    py0, py1 = -6.10, 6.30       # 12.40 m deep (recessed ~5.3 m behind North roof eave!)
    z0 = Z_ROOF_DECK             # 29.35 m
    z_sill = 29.85               # Base concrete plinth curb
    z_head = 33.24               # Bottom of concrete top header beam
    z_top = Z_PENTHOUSE_TOP      # 33.72 m exact LARIAC6 peak!

    # 1. Inner opaque mechanical enclosure box (inset 0.42 m behind louver face -> crisp dark depth!)
    add_box(mesh, "Pent_Core", px0 + 0.42, px1 - 0.42, py0 + 0.42, py1 - 0.42, z0, z_top - 0.24, dark)
    add_box(mesh, "Pent_Roof", px0 + 0.42, px1 - 0.42, py0 + 0.42, py1 - 0.42, z_top - 0.24, z_top - 0.12, roof)

    # 2. Solid cream-white concrete base curb (29.35 -> 29.85) & continuous top coping beam (33.24 -> 33.72)
    #    Disjoint N, S, W, E strips around the perimeter!
    t = 0.42
    for lbl, zb, zt in (("Pent_Base", z0, z_sill), ("Pent_Top", z_head, z_top)):
        add_box(mesh, lbl + "N", px0, px1, py1 - t, py1, zb, zt, conc)
        add_box(mesh, lbl + "S", px0, px1, py0, py0 + t, zb, zt, conc)
        add_box(mesh, lbl + "W", px0, px0 + t, py0 + t, py1 - t, zb, zt, conc)
        add_box(mesh, lbl + "E", px1 - t, px1, py0 + t, py1 - t, zb, zt, conc)

    # 3. Solid corner concrete wing walls & intermediate structural piers (matches pce_hed_10!)
    #    North & South: solid end panels (3.4 m wide) + 2 intermediate piers dividing louver screen into 3 bays!
    w_end = 3.40
    # North & South solid end piers
    for side, y0, y1 in (("N", py1 - t, py1), ("S", py0, py0 + t)):
        add_box(mesh, f"Pent_EndW_{side}", px0, px0 + w_end, y0, y1, z_sill, z_head, conc)
        add_box(mesh, f"Pent_EndE_{side}", px1 - w_end, px1, y0, y1, z_sill, z_head, conc)
    # West & East solid corner returns (2.2 m wide at each corner)
    c_end = 2.20
    for side, x0, x1 in (("W", px0, px0 + t), ("E", px1 - t, px1)):
        add_box(mesh, f"Pent_EndS_{side}", x0, x1, py0 + t, py0 + c_end, z_sill, z_head, conc)
        add_box(mesh, f"Pent_EndN_{side}", x0, x1, py1 - c_end, py1 - t, z_sill, z_head, conc)

    # 2 intermediate concrete piers on North & South faces
    lx0, lx1 = px0 + w_end, px1 - w_end   # 22.30 m total louver span -> 3 bays of ~7.43 m!
    bay_span = (lx1 - lx0) / 3.0
    pier_w = 0.60
    north_bays: list[tuple[float, float]] = []
    cur = lx0
    for b in range(3):
        bx1 = (lx0 + (b + 1) * bay_span - pier_w * 0.5) if b < 2 else lx1
        north_bays.append((cur, bx1))
        if b < 2:
            px_p0 = bx1
            px_p1 = bx1 + pier_w
            add_box(mesh, "Pent_PierN", px_p0, px_p1, py1 - t, py1, z_sill, z_head, conc)
            add_box(mesh, "Pent_PierS", px_p0, px_p1, py0, py0 + t, z_sill, z_head, conc)
            cur = px_p1

    # 4. Crisp Vertical Metallic Louver Screen Blades on North (+Y HERO!), West (-X), and East (+X)
    #    (Horizontal structural tie rail behind blades + vertical blades spaced ~0.46 m -> zero sub-pixel shimmer!)
    for ba, bb in north_bays:
        # Mid-height horizontal dark tie bar behind louver blades
        add_box(mesh, "Pent_TieN", ba, bb, py1 - 0.34, py1 - 0.24, 31.48, 31.60, dark)
        n_blades = max(6, round((bb - ba) / 0.46))
        pitch = (bb - ba) / n_blades
        for k in range(n_blades):
            xc = ba + (k + 0.5) * pitch
            add_box(mesh, "Pent_LouverN", xc - 0.035, xc + 0.035, py1 - 0.24, py1 - 0.06, z_sill, z_head, louver)

    # West & East louver bays
    ly0, ly1 = py0 + c_end, py1 - c_end
    n_we = max(6, round((ly1 - ly0) / 0.48))
    pitch_we = (ly1 - ly0) / n_we
    for side, x_in, x_out in (("W", px0 + 0.24, px0 + 0.06), ("E", px1 - 0.24, px1 - 0.06)):
        xa, xb = min(x_in, x_out), max(x_in, x_out)
        for k in range(n_we):
            yc = ly0 + (k + 0.5) * pitch_we
            add_box(mesh, f"Pent_Louver{side}", xa, xb, yc - 0.035, yc + 0.035, z_sill, z_head, louver)

    # Clean simple South mechanical louver panel (unseen from eQuad -> 1 dark louver face per bay)
    for ba, bb in north_bays:
        add_box(mesh, "Pent_LouverS", ba, bb, py0 + 0.14, py0 + 0.24, z_sill, z_head, louver)


# ==============================================================================
# Entry Point invoked by Tools/blender/make_building.py
# ==============================================================================
def build_asset(mesh, asset):
    slots = slots_of(asset)
    build_cores_and_brick_towers(mesh, slots)
    build_seven_story_facades(mesh, slots)
    build_east_shared_lobby(mesh, slots)
    build_rooftop_penthouse(mesh, slots)
