"""Photo-matched Hangzhou Theatre, SW Ticket Office, and Rear Hotel Tower (lm_hangzhou_theatre).

Fixes every structural misalignment from the legacy generator by anchoring the entire front
portico, seamless mitered L-shaped upturned silver canopy, 13 columns, central grand stairs
with white stone parapets, centered 杭州剧院 title & LED screen, single-sheet transparent
lobby foyer, and south/north 2-story commercial wings onto ONE unified orthogonal building frame.

Reference evidence:
- lm_theatre_front_2026.jpg / lm_theatre_reverse_2026.jpg / lm_theatre_above_2026.jpg
- lm_theatre_oblique_2022.png / lm_theatre_twilight_2026.png / lm_theatre_rear-tower_2022.png
- furniture_west_theatre_20191108.jpg
"""
import math
from mathutils import Vector
from wulin_mesh import tube, loft_faces
from wulin_facade import UP, solid, slab, belt, frame, mould, select_front, every_opening
from wulin_landmark_geometry import polygon, ring_shell
from make_theatre_atlas import tile_uv, tile_aspect


# Unified orthogonal frame for Hangzhou Theatre (aligned strictly to East portico axis, -1.15 deg).
O_FRONT = Vector((41.34, -0.35, 0.0))
U_NORTH = Vector((-0.02003, 0.99980, 0.0)).normalized()
N_EAST = Vector((U_NORTH.y, -U_NORTH.x, 0.0))

# Unified L-shaped canopy outer lips in (n, u) coordinates
CANOPY_N_EAST = 13.20
CANOPY_U_SOUTH = -35.20
CANOPY_U_NORTH = 34.80
CANOPY_N_WEST = -66.50
CANOPY_DEPTH = 13.00  # inward distance from lip to inner wall/root


def _pt(n_val, u_val, z_val=0.0):
    return O_FRONT + N_EAST * n_val + U_NORTH * u_val + UP * z_val


def _to_nu(x, y):
    v = Vector((x, y, 0.0)) - O_FRONT
    return v.dot(N_EAST), v.dot(U_NORTH)


def canopy_z(n_val, u_val):
    """Unified continuous (z_bot, z_top) for the seamless 45-deg mitered L-shaped silver canopy."""
    d_e = max(0.0, CANOPY_N_EAST - n_val)
    d_s = max(0.0, u_val - CANOPY_U_SOUTH)
    d_lip = min(d_e, d_s)
    curl = (max(0.0, 1.0 - d_lip / 11.4)) ** 1.85
    z_bot = 15.85 + 2.35 * curl
    z_top = 17.55 + 1.28 * curl
    return z_bot, z_top


def _glass_pane(mesh, group, a, u, n, x0, x1, z0, z1, d, slot):
    """Single-sheet vertical clear-glass quad (zero double-layer Lumen noise)."""
    if x1 - x0 < 0.01 or z1 - z0 < 0.01:
        return
    p0 = a + u * x0 + n * d
    p1 = a + u * x1 + n * d
    verts = [(p0.x, p0.y, z0), (p1.x, p1.y, z0), (p1.x, p1.y, z1), (p0.x, p0.y, z1)]
    L = x1 - x0
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(0.0, z0), (L, z0), (L, z1), (0.0, z1)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _sign_quad(mesh, group, a, u, n, x0, x1, z0, z1, d, tile_name, slot):
    """Outward-facing textured sign/graphic quad mapped to an exact 4K atlas tile."""
    if x1 - x0 < 0.02 or z1 - z0 < 0.02:
        return
    u0, v_bot, u1, v_top = tile_uv(tile_name)
    p0 = a + u * x0 + n * d
    p1 = a + u * x1 + n * d
    verts = [(p0.x, p0.y, z0), (p1.x, p1.y, z0), (p1.x, p1.y, z1), (p0.x, p0.y, z1)]
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(u0, v_bot), (u1, v_bot), (u1, v_top), (u0, v_top)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _sign_quad_fit(mesh, group, a, u, n, x_mid, z_mid, max_w, max_h, d, tile_name, slot):
    """Aspect-locked sign quad: strictly preserves native pixel aspect ratio (0% text stretch!)."""
    asp = tile_aspect(tile_name)
    w = min(max_w, max_h * asp)
    h = w / asp
    _sign_quad(mesh, group, a, u, n, x_mid - w * 0.5, x_mid + w * 0.5, z_mid - h * 0.5, z_mid + h * 0.5, d, tile_name, slot)


def _cylinder(mesh, group, center_xy, z0, z1, radius, slot, sides=18):
    cx, cy = center_xy.x, center_xy.y
    verts = []
    for z in (z0, z1):
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z))
    faces = loft_faces(sides, 2)
    mesh.add(group, verts, faces, slot, [False] + [True] * (len(faces) - 2) + [False])


def _build_mitered_strip(mesh, group, eval_nu, n_along, n_depth, soffit_mat, top_mat, lip_mat):
    """Build one closed curved canopy strip with crisp split-edge normals (zero black lip shading)."""
    bot_pts = []
    top_pts = []
    for i in range(n_along + 1):
        for j in range(n_depth + 1):
            nv, uv = eval_nu(i / n_along, j / n_depth)
            zb, zt = canopy_z(nv, uv)
            pb = _pt(nv, uv, zb)
            pt = _pt(nv, uv, zt)
            bot_pts.append((pb.x, pb.y, pb.z))
            top_pts.append((pt.x, pt.y, pt.z))
    stride = n_depth + 1
    bot_faces, top_faces = [], []
    for i in range(n_along):
        for j in range(n_depth):
            k = i * stride + j
            quad = (k, k + stride, k + stride + 1, k + 1)
            v0, v1, v2 = bot_pts[quad[0]], bot_pts[quad[1]], bot_pts[quad[2]]
            cz = (v1[0] - v0[0]) * (v2[1] - v1[1]) - (v1[1] - v0[1]) * (v2[0] - v1[0])
            if cz > 0:
                bot_faces.append(tuple(reversed(quad)))
                top_faces.append(quad)
            else:
                bot_faces.append(quad)
                top_faces.append(tuple(reversed(quad)))
    # Separate mesh.add calls so soffit, top roof deck, and vertical fascia lip NEVER average normals across 90-deg edges!
    mesh.add(group + 'Soffit', bot_pts, bot_faces, soffit_mat, [False] * len(bot_faces))
    mesh.add(group + 'Top', top_pts, top_faces, top_mat, [False] * len(top_faces))

    border = (
        [i * stride for i in range(n_along + 1)]
        + [n_along * stride + j for j in range(1, n_depth + 1)]
        + [i * stride + n_depth for i in reversed(range(n_along))]
        + list(reversed(range(1, n_depth)))
    )
    b0, b1 = bot_pts[border[0]], bot_pts[border[1]]
    b_mid = bot_pts[border[len(border) // 2]]
    cx = (b0[0] + b1[0] + b_mid[0]) / 3.0
    cy = (b0[1] + b1[1] + b_mid[1]) / 3.0
    lip_verts, lip_faces = [], []
    for a_i, b_i in zip(border, border[1:] + border[:1]):
        va, vb = bot_pts[a_i], bot_pts[b_i]
        ta, tb = top_pts[a_i], top_pts[b_i]
        base = len(lip_verts)
        ex, ey = vb[0] - va[0], vb[1] - va[1]
        nx, ny = ey, -ex
        if nx * (va[0] - cx) + ny * (va[1] - cy) >= 0:
            lip_verts.extend([va, vb, tb, ta])
        else:
            lip_verts.extend([vb, va, ta, tb])
        lip_faces.append((base, base + 1, base + 2, base + 3))
    mesh.add(group + 'Lip', lip_verts, lip_faces, lip_mat, [False] * len(lip_faces))


def build_unified_l_canopy(mesh, s, detailed=True):
    """Build ONE seamless 45-deg mitered L-shaped upturned silver canopy across East & South."""
    roof = s['TheatreRoofMetal']
    soffit = s['TheatreSoffit']
    top_deck = s['TheatreRetailFrame']  # pale silver-white roof deck matching lm_theatre_above_2026.jpg
    light = s['TheatreCanopyWashGlow']

    # 1. East Wing Trapezoid: at depth d in [0..CANOPY_DEPTH], u runs from (U_SOUTH + d) to U_NORTH
    def east_nu(ti, tj):
        d = CANOPY_DEPTH * tj
        nv = CANOPY_N_EAST - d
        u0 = CANOPY_U_SOUTH + d
        uv = u0 + (CANOPY_U_NORTH - u0) * ti
        return nv, uv

    # 2. South Wing Trapezoid: at depth d in [0..CANOPY_DEPTH], n runs from N_WEST to (N_EAST - d)
    def south_nu(ti, tj):
        d = CANOPY_DEPTH * tj
        uv = CANOPY_U_SOUTH + d
        n1 = CANOPY_N_EAST - d
        nv = CANOPY_N_WEST + (n1 - CANOPY_N_WEST) * ti
        return nv, uv

    _build_mitered_strip(mesh, 'EastMiterCanopy', east_nu, 28, 10, soffit, top_deck, roof)
    _build_mitered_strip(mesh, 'SouthMiterCanopy', south_nu, 28, 10, soffit, top_deck, roof)

    if not detailed:
        return

    # Crisp radial & transverse aluminum soffit panel seams meeting cleanly at the 45-deg SE miter!
    # Transverse seams (constant d_lip)
    for d in (1.75, 3.55, 5.40, 7.30, 9.25, 11.20):
        # East wing transverse seam
        u0 = CANOPY_U_SOUTH + d
        pts_e = []
        for k in range(24):
            uv = u0 + (CANOPY_U_NORTH - u0) * k / 23
            zb, _ = canopy_z(CANOPY_N_EAST - d, uv)
            p = _pt(CANOPY_N_EAST - d, uv, zb - 0.018)
            pts_e.append((p.x, p.y, p.z, 0.022))
        tube(mesh, 'EastCanopyTransSeam', pts_e, roof, sides=6)
        # South wing transverse seam (joins East seam at exact 45-deg miter point!)
        n1 = CANOPY_N_EAST - d
        pts_s = []
        for k in range(24):
            nv = CANOPY_N_WEST + (n1 - CANOPY_N_WEST) * k / 23
            zb, _ = canopy_z(nv, CANOPY_U_SOUTH + d)
            p = _pt(nv, CANOPY_U_SOUTH + d, zb - 0.018)
            pts_s.append((p.x, p.y, p.z, 0.022))
        tube(mesh, 'SouthCanopyTransSeam', pts_s, roof, sides=6)

    # Longitudinal seams along East wing (constant u, clipped cleanly at 45-deg miter!)
    u_val = CANOPY_U_SOUTH + 3.0
    while u_val < CANOPY_U_NORTH - 1.5:
        d_max = min(CANOPY_DEPTH, u_val - CANOPY_U_SOUTH)
        pts = []
        for k in range(10):
            d = d_max * k / 9
            zb, _ = canopy_z(CANOPY_N_EAST - d, u_val)
            p = _pt(CANOPY_N_EAST - d, u_val, zb - 0.018)
            pts.append((p.x, p.y, p.z, 0.022))
        tube(mesh, 'EastCanopyLongSeam', pts, roof, sides=6)
        u_val += 3.05

    # Longitudinal seams along South wing (constant n, clipped cleanly at 45-deg miter!)
    n_val = CANOPY_N_WEST + 3.0
    while n_val < CANOPY_N_EAST - 1.5:
        d_max = min(CANOPY_DEPTH, CANOPY_N_EAST - n_val)
        pts = []
        for k in range(10):
            d = d_max * k / 9
            zb, _ = canopy_z(n_val, CANOPY_U_SOUTH + d)
            p = _pt(n_val, CANOPY_U_SOUTH + d, zb - 0.018)
            pts.append((p.x, p.y, p.z, 0.022))
        tube(mesh, 'SouthCanopyLongSeam', pts, roof, sides=6)
        n_val += 3.05

    # Crisp 45-deg SE miter ridge seam
    miter_pts = []
    for k in range(12):
        d = CANOPY_DEPTH * k / 11
        zb, _ = canopy_z(CANOPY_N_EAST - d, CANOPY_U_SOUTH + d)
        p = _pt(CANOPY_N_EAST - d, CANOPY_U_SOUTH + d, zb - 0.02)
        miter_pts.append((p.x, p.y, p.z, 0.032))
    tube(mesh, 'CanopySEMiterSeam', miter_pts, roof, sides=6)

    # Warm architectural under-eave cove light strips along inner East portico & South arcade
    d_cov = 9.8
    zb_c, _ = canopy_z(CANOPY_N_EAST - d_cov, 0.0)
    for k in range(10):
        u0 = -24.0 + 48.0 * k / 10
        u1 = -24.0 + 48.0 * (k + 0.85) / 10
        mould(mesh, 'EastCanopyCoveLight', _pt(CANOPY_N_EAST - d_cov, u0, zb_c - 0.04),
              _pt(CANOPY_N_EAST - d_cov, u1, zb_c - 0.04), 0.08, 0.12, light, UP, 8)


def build_theatre_column(mesh, p, s, detailed=True):
    """Build one clean cylindrical portico column terminating flush into the unified L-canopy soffit."""
    col, granite = s['TheatreColumn'], s['TheatreGranite']
    ol = p['outline']
    cx = sum(q[0] for q in ol) / len(ol)
    cy = sum(q[1] for q in ol) / len(ol)
    r = max(0.38, min(0.48, sum(math.hypot(q[0] - cx, q[1] - cy) for q in ol) / len(ol)))
    nv, uv = _to_nu(cx, cy)
    z_top, _ = canopy_z(nv, uv)
    center = Vector((cx, cy, 0.0))
    _cylinder(mesh, 'TheatreColPlinth', center, 0.0, 0.34, r + 0.055, granite, 18)
    _cylinder(mesh, 'TheatreColShaft', center, 0.32, z_top + 0.08, r, col, 20)
    if detailed:
        z_ring = 2.60
        while z_ring < z_top - 0.8:
            _cylinder(mesh, 'TheatreColJoint', center, z_ring, z_ring + 0.035, r + 0.012, s['TheatreRoofMetal'], 18)
            z_ring += 2.65


def build_theatre_stairs(mesh, s):
    """Centered grand granite stairs with iconic sloped white stone side parapets (lm_theatre_front_2026.jpg)."""
    granite = s['TheatreGranite']
    frame_m = s['TheatreRetailFrame']
    u0, u1 = -10.25, 9.85
    # Landing runs n = 0.0..6.5 m at z = 2.10 m; 14 risers descend from n = 6.5 to n = 12.1 m
    n_steps = 14
    n_land = 6.50
    tread = 0.40
    riser = 2.10 / n_steps
    slab(mesh, 'RaisedEntranceLanding', O_FRONT, U_NORTH, N_EAST, u0, u1, 0.0, 2.10, -0.30, n_land, granite)
    for i in range(n_steps):
        n_a = n_land + i * tread
        n_b = n_a + tread + 0.01
        z_hi = 2.10 - i * riser
        slab(mesh, 'TheatreGraniteRiser', O_FRONT, U_NORTH, N_EAST, u0, u1, 0.0, z_hi, n_a, n_b, granite)

    # Iconic sloped white stone parapet walls flanking both sides of the grand stairs!
    for side_u in (u0 - 0.22, u1 + 0.22):
        pw = 0.44
        # Top horizontal return on landing
        slab(mesh, 'StairParapetTop', O_FRONT, U_NORTH, N_EAST, side_u - pw * 0.5, side_u + pw * 0.5,
             0.0, 3.15, 0.0, n_land, frame_m)
        # Sloped stepped parapet descending cleanly down the stairs
        for i in range(n_steps):
            n_a = n_land + i * tread
            n_b = n_a + tread + 0.02
            z_p = 3.15 - i * riser
            slab(mesh, 'StairParapetSlope', O_FRONT, U_NORTH, N_EAST, side_u - pw * 0.5, side_u + pw * 0.5,
                 0.0, z_p, n_a, n_b, frame_m)
        # Clean end post cap at stair foot
        n_end = n_land + n_steps * tread
        slab(mesh, 'StairParapetFoot', O_FRONT, U_NORTH, N_EAST, side_u - pw * 0.5 - 0.04, side_u + pw * 0.5 + 0.04,
             0.0, 1.15, n_end, n_end + 0.45, frame_m)


def _shop_interior_box(mesh, u0, u1, z0, z1, n_front, n_back, s, style='boutique'):
    """Clean, restrained, zero-text 3D shop interior box behind single-sheet clear glass."""
    warm = s['TheatreWarmInterior']
    dark = s['TheatreRetailWeave']
    frame_m = s['TheatreRetailFrame']
    band = s['TheatreRoofMetal']
    glow = s['TheatreCanopyWashGlow']
    w = u1 - u0
    mid = (u0 + u1) * 0.5
    n_mid = (n_front + n_back) * 0.5

    slab(mesh, 'ShopFloor', O_FRONT, U_NORTH, N_EAST, u0, u1, z0 + 0.01, z0 + 0.08, n_back, n_front, warm)
    slab(mesh, 'ShopBackWall', O_FRONT, U_NORTH, N_EAST, u0, u1, z0 + 0.08, z1, n_back - 0.08, n_back + 0.08, warm)
    for su in (u0, u1 - 0.14):
        slab(mesh, 'ShopSideWall', O_FRONT, U_NORTH, N_EAST, su, su + 0.14, z0 + 0.08, z1, n_back, n_front, warm)
    slab(mesh, 'ShopCeiling', O_FRONT, U_NORTH, N_EAST, u0, u1, z1 - 0.12, z1, n_back, n_front, band)
    slab(mesh, 'ShopCoveLight', O_FRONT, U_NORTH, N_EAST, u0 + 0.25, u1 - 0.25, z1 - 0.22, z1 - 0.12, n_back + 0.25, n_front - 0.30, glow)

    if style == 'boutique':
        # Minimalist display plinths & clean back shelving (zero text!)
        n_p = max(2, min(4, round(w / 2.6)))
        for k in range(n_p):
            pu = u0 + w * (k + 0.5) / n_p
            slab(mesh, 'BoutiquePlinth', O_FRONT, U_NORTH, N_EAST, pu - 0.48, pu + 0.48, z0 + 0.08, z0 + 0.82, n_mid - 0.36, n_mid + 0.36, frame_m)
        for sz in (z0 + 1.35, z0 + 2.05):
            slab(mesh, 'BoutiqueShelf', O_FRONT, U_NORTH, N_EAST, u0 + 0.6, u1 - 0.6, sz, sz + 0.05, n_back + 0.08, n_back + 0.42, dark)
    elif style == 'jewelry':
        # Sleek dark display vitrine pedestals for ZOCAI / Watch Gallery (zero text!)
        n_v = max(2, min(4, round(w / 2.4)))
        for k in range(n_v):
            vu = u0 + w * (k + 0.5) / n_v
            slab(mesh, 'JewelryVitrineBase', O_FRONT, U_NORTH, N_EAST, vu - 0.42, vu + 0.42, z0 + 0.08, z0 + 1.08, n_mid - 0.34, n_mid + 0.34, dark)
            slab(mesh, 'JewelryVitrineTop', O_FRONT, U_NORTH, N_EAST, vu - 0.42, vu + 0.42, z0 + 1.85, z0 + 1.94, n_mid - 0.34, n_mid + 0.34, frame_m)
    else:
        # Clean cafe/retail counter + unlettered dark board silhouette (zero text!)
        cw = min(w * 0.65, 5.2)
        slab(mesh, 'RetailCounter', O_FRONT, U_NORTH, N_EAST, mid - cw * 0.5, mid + cw * 0.5, z0 + 0.08, z0 + 0.98, n_mid - 0.32, n_mid + 0.30, dark)
        slab(mesh, 'RetailCounterTop', O_FRONT, U_NORTH, N_EAST, mid - cw * 0.5 - 0.04, mid + cw * 0.5 + 0.04, z0 + 0.98, z0 + 1.05, n_mid - 0.36, n_mid + 0.34, frame_m)
        slab(mesh, 'RetailMenuBoardBlank', O_FRONT, U_NORTH, N_EAST, mid - cw * 0.38, mid + cw * 0.38, z0 + 1.85, z0 + 2.65, n_back + 0.08, n_back + 0.15, dark)


def build_theatre_shop_wings(mesh, s):
    """Photo-matched South & North 2-story commercial wings strictly aligned to (O_FRONT, U_NORTH, N_EAST)."""
    frame_m = s['TheatreRetailFrame']
    dark = s['TheatreRetailWeave']
    clear = s['TheatreClearGlass']
    sign = s['TheatreSignGlow']
    roof = s['TheatreRoofMetal']
    wall = s['TheatreBackWall']
    granite = s['TheatreGranite']

    n_front = 6.20  # sits cleanly 2.1 m behind the 6 East portico columns (n = 8.3 m)!
    n_back = 0.05

    # === 1. SOUTH 2-STORY COMMERCIAL WING (u = -27.2 .. -10.45, behind columns 1-3!) ===
    su0, su1 = -27.20, -10.45
    slab(mesh, 'SouthWingRoof', O_FRONT, U_NORTH, N_EAST, su0 - 0.10, su1 + 0.10, 6.58, 6.95, n_back - 0.10, n_front + 0.25, frame_m)
    slab(mesh, 'SouthWingMidBand', O_FRONT, U_NORTH, N_EAST, su0, su1, 3.22, 3.60, n_back, n_front + 0.22, frame_m)
    for pu in (su0, su1 - 0.42):
        slab(mesh, 'SouthWingEndPier', O_FRONT, U_NORTH, N_EAST, pu, pu + 0.42, 0.0, 6.60, n_back, n_front + 0.22, frame_m)
    # South return wall sealing the south end cleanly
    slab(mesh, 'SouthWingReturnWall', O_FRONT, U_NORTH, N_EAST, su0, su0 + 0.42, 0.0, 6.60, n_back, n_front, frame_m)

    # South 2F (z = 3.60..6.58): Iconic black-and-white diagonal chevron weave + KFC red sign + dark center fascia
    slab(mesh, 'South2FBack', O_FRONT, U_NORTH, N_EAST, su0 + 0.42, su1 - 0.42, 3.60, 6.58, n_back, n_front + 0.05, dark)
    _sign_quad(mesh, 'SouthChevronLeft', O_FRONT, U_NORTH, N_EAST, su0 + 0.46, -21.20, 3.64, 6.52, n_front + 0.08, 'south_chevron_weave', sign)
    _sign_quad(mesh, 'SouthChevronRight', O_FRONT, U_NORTH, N_EAST, -15.40, su1 - 0.46, 3.64, 6.52, n_front + 0.08, 'south_chevron_weave', sign)
    # Center dark sign recess between the two chevron wings (lm_theatre_front_2026.jpg)
    frame(mesh, 'South2FCenterFrame', O_FRONT, U_NORTH, N_EAST, -21.20, -15.40, 3.68, 6.48, n_front + 0.16, frame_m, 0.12, 0.16, 8)
    # Red KFC badge centered cleanly between columns 1 & 2 on south-left chevron bay (1:1 aspect!)
    slab(mesh, 'KfcSignBox', O_FRONT, U_NORTH, N_EAST, -24.15, -21.25, 4.48, 5.64, n_front + 0.08, n_front + 0.24, dark)
    _sign_quad_fit(mesh, 'KfcSignFace', O_FRONT, U_NORTH, N_EAST, -22.70, 5.06, 2.80, 1.12, n_front + 0.25, 'kfc_sign', sign)

    # South 1F (z = 0.0..3.22): Two real bays (七彩云南 left, 名品旗舰馆 right) — strict 1:1 aspect!
    mid_s = (su0 + su1) * 0.5
    slab(mesh, 'South1FDivider', O_FRONT, U_NORTH, N_EAST, mid_s - 0.22, mid_s + 0.22, 0.0, 3.22, n_back, n_front + 0.18, frame_m)
    for b0, b1, stile, s_tile in ((su0 + 0.42, mid_s - 0.22, 'cafe', 'qicai_yunnan_sign'),
                                  (mid_s + 0.22, su1 - 0.42, 'boutique', 'mingpin_sign')):
        _shop_interior_box(mesh, b0, b1, 0.0, 2.55, n_front, n_back + 0.20, s, style=stile)
        slab(mesh, 'South1FFascia', O_FRONT, U_NORTH, N_EAST, b0, b1, 2.55, 3.22, n_front - 0.10, n_front + 0.18, frame_m)
        bm = (b0 + b1) * 0.5
        _sign_quad_fit(mesh, 'South1FSign', O_FRONT, U_NORTH, N_EAST, bm, 2.89, (b1 - b0) * 0.85, 0.62, n_front + 0.20, s_tile, sign)
        slab(mesh, 'South1FPlinth', O_FRONT, U_NORTH, N_EAST, b0, b1, 0.0, 0.22, n_front - 0.08, n_front + 0.08, granite)
        _glass_pane(mesh, 'South1FGlass', O_FRONT, U_NORTH, N_EAST, b0, b1, 0.22, 2.55, n_front, clear)
        for k in range(1, 3):
            mu = b0 + (b1 - b0) * k / 3.0
            mould(mesh, 'South1FMullion', _pt(n_front, mu, 0.20), _pt(n_front, mu, 2.56), 0.06, 0.10, roof, N_EAST, 6)

    # === 2. NORTH 2-STORY COMMERCIAL WING (u = +10.05 .. +27.60, behind columns 4-6!) ===
    nu0, nu1 = 10.05, 27.60
    slab(mesh, 'NorthWingRoof', O_FRONT, U_NORTH, N_EAST, nu0 - 0.10, nu1 + 0.10, 6.58, 6.95, n_back - 0.10, n_front + 0.25, frame_m)
    slab(mesh, 'NorthWingMidBand', O_FRONT, U_NORTH, N_EAST, nu0, nu1, 3.22, 3.60, n_back, n_front + 0.22, frame_m)
    for pu in (nu0, nu1 - 0.42):
        slab(mesh, 'NorthWingEndPier', O_FRONT, U_NORTH, N_EAST, pu, pu + 0.42, 0.0, 6.60, n_back, n_front + 0.22, frame_m)

    # North 2F (z = 3.60..6.58): 世界名表维修中心 fascia (strict 1:1 aspect!) + wide bright 2F glazed gallery
    slab(mesh, 'North2FFascia', O_FRONT, U_NORTH, N_EAST, nu0 + 0.42, nu1 - 0.42, 5.50, 6.58, n_front - 0.10, n_front + 0.20, frame_m)
    _sign_quad_fit(mesh, 'North2FWatchSign', O_FRONT, U_NORTH, N_EAST, nu0 + 4.80, 6.04, 6.80, 0.96, n_front + 0.22, 'watch_repair_sign', sign)
    _shop_interior_box(mesh, nu0 + 0.42, nu1 - 0.42, 3.60, 5.50, n_front, n_back + 0.20, s, style='jewelry')
    _glass_pane(mesh, 'North2FGlass', O_FRONT, U_NORTH, N_EAST, nu0 + 0.42, nu1 - 0.42, 3.60, 5.50, n_front, clear)
    for k in range(1, 6):
        mu = nu0 + 0.42 + (nu1 - nu0 - 0.84) * k / 6.0
        mould(mesh, 'North2FMullion', _pt(n_front, mu, 3.60), _pt(n_front, mu, 5.50), 0.06, 0.10, frame_m, N_EAST, 6)

    # North 1F (z = 0.0..3.22): Pale stone boutique (left) + ZOCAI 佐卡伊 dark-framed jewelry flagship (right)
    mid_n = (nu0 + nu1) * 0.5
    slab(mesh, 'North1FDivider', O_FRONT, U_NORTH, N_EAST, mid_n - 0.22, mid_n + 0.22, 0.0, 3.22, n_back, n_front + 0.18, frame_m)
    # Left bay: clean pale warm stone boutique
    lb0, lb1 = nu0 + 0.42, mid_n - 0.22
    _shop_interior_box(mesh, lb0, lb1, 0.0, 2.55, n_front, n_back + 0.20, s, style='boutique')
    slab(mesh, 'North1FLeftFascia', O_FRONT, U_NORTH, N_EAST, lb0, lb1, 2.55, 3.22, n_front - 0.10, n_front + 0.18, frame_m)
    slab(mesh, 'North1FLeftPlinth', O_FRONT, U_NORTH, N_EAST, lb0, lb1, 0.0, 0.22, n_front - 0.08, n_front + 0.08, frame_m)
    _glass_pane(mesh, 'North1FLeftGlass', O_FRONT, U_NORTH, N_EAST, lb0, lb1, 0.22, 2.55, n_front, clear)
    for k in range(1, 3):
        mu = lb0 + (lb1 - lb0) * k / 3.0
        mould(mesh, 'North1FLeftMullion', _pt(n_front, mu, 0.20), _pt(n_front, mu, 2.56), 0.06, 0.10, frame_m, N_EAST, 6)
    # Right bay: ZOCAI 佐卡伊 dark-framed jewelry flagship (strict 1:1 aspect!)
    rb0, rb1 = mid_n + 0.22, nu1 - 0.42
    _shop_interior_box(mesh, rb0, rb1, 0.0, 2.55, n_front, n_back + 0.20, s, style='jewelry')
    slab(mesh, 'North1FZocaiFascia', O_FRONT, U_NORTH, N_EAST, rb0, rb1, 2.55, 3.22, n_front - 0.10, n_front + 0.18, dark)
    zm = (rb0 + rb1) * 0.5
    _sign_quad_fit(mesh, 'ZocaiSignFace', O_FRONT, U_NORTH, N_EAST, zm, 2.89, (rb1 - rb0) * 0.84, 0.62, n_front + 0.20, 'zocai_sign', sign)
    slab(mesh, 'ZocaiPlinth', O_FRONT, U_NORTH, N_EAST, rb0, rb1, 0.0, 0.22, n_front - 0.08, n_front + 0.08, dark)
    _glass_pane(mesh, 'ZocaiGlass', O_FRONT, U_NORTH, N_EAST, rb0, rb1, 0.22, 2.55, n_front, clear)
    for k in range(1, 3):
        mu = rb0 + (rb1 - rb0) * k / 3.0
        mould(mesh, 'ZocaiMullion', _pt(n_front, mu, 0.20), _pt(n_front, mu, 2.56), 0.06, 0.10, dark, N_EAST, 6)

    # === 3. FAR NORTH END WING: REAL 必胜客 PIZZA HUT STOREFRONT + SLOPED DARK CANOPY ===
    # Photo evidence: furniture_west_theatre_20191108.jpg (bottom right) & lm_theatre_reverse_2026.jpg (bottom right)
    pu0, pu1 = 27.60, 33.80
    pm = (pu0 + pu1) * 0.5
    pn_front = 3.20
    pn_back = -2.40
    # Upper white stone architectural end-pier above the Pizza Hut roof canopy (z = 5.40..16.0 m)
    slab(mesh, 'NorthWhiteEndUpper', O_FRONT, U_NORTH, N_EAST, pu0, pu1, 5.40, 16.0, -3.50, 2.40, wall)
    # Flanking ground-floor white stone pilasters
    for px0, px1 in ((pu0, pu0 + 0.45), (pu1 - 0.45, pu1)):
        slab(mesh, 'PizzaHutPier', O_FRONT, U_NORTH, N_EAST, px0, px1, 0.0, 5.45, pn_back, pn_front + 0.22, wall)
    # Signature dark sloped/pitched canopy overhang (lm_theatre_reverse_2026.jpg right!)
    n_c0, n_c1 = 2.25, 4.95
    z_c_top, z_c_bot = 5.48, 3.92
    # Sloped canopy top roof quad + front vertical fascia band + soffit
    c_verts = [
        tuple(_pt(n_c0, pu0, z_c_top)), tuple(_pt(n_c0, pu1, z_c_top)),
        tuple(_pt(n_c1, pu1, z_c_bot + 0.34)), tuple(_pt(n_c1, pu0, z_c_bot + 0.34)),
        tuple(_pt(n_c1, pu1, z_c_bot)), tuple(_pt(n_c1, pu0, z_c_bot)),
        tuple(_pt(n_c0, pu1, z_c_bot)), tuple(_pt(n_c0, pu0, z_c_bot)),
    ]
    c_faces = [
        (0, 3, 2, 1),  # sloped dark canopy roof
        (3, 5, 4, 2),  # front vertical fascia lip
        (5, 7, 6, 4),  # underside soffit
        (0, 7, 5, 3),  # south triangular/trapezoid cheek
        (1, 2, 4, 6),  # north cheek
    ]
    mesh.add('PizzaHutSlopedCanopy', c_verts, c_faces, dark, [False] * len(c_faces))
    # Crisp aspect-locked 必胜客 Pizza Hut fascia sign (centered cleanly on dark header box right under canopy!)
    slab(mesh, 'PizzaHutSignBox', O_FRONT, U_NORTH, N_EAST, pu0 + 0.45, pu1 - 0.45, 3.05, 3.96, pn_front - 0.10, pn_front + 0.24, dark)
    _sign_quad_fit(mesh, 'PizzaHutSignFace', O_FRONT, U_NORTH, N_EAST, pm, 3.52, 4.80, 0.86, pn_front + 0.26, 'pizzahut_sign', sign)
    # Real 3D Pizza Hut cozy dining interior behind single-sheet clear glass (zero invented menu text!)
    in_u0, in_u1 = pu0 + 0.45, pu1 - 0.45
    _shop_interior_box(mesh, in_u0, in_u1, 0.0, 3.05, pn_front, pn_back, s, style='cafe')
    # Cozy warm pendant lights & window dining tables inside Pizza Hut
    for k in range(3):
        tu = in_u0 + (in_u1 - in_u0) * (k + 0.5) / 3.0
        slab(mesh, 'PizzaHutTable', O_FRONT, U_NORTH, N_EAST, tu - 0.42, tu + 0.42, 0.72, 0.78, pn_front - 1.45, pn_front - 0.65, frame_m)
        slab(mesh, 'PizzaHutTablePed', O_FRONT, U_NORTH, N_EAST, tu - 0.08, tu + 0.08, 0.08, 0.72, pn_front - 1.12, pn_front - 0.98, dark)
        pp = _pt(pn_front - 1.05, tu, 0.0)
        _cylinder(mesh, 'PizzaHutPendRod', pp, 2.25, 2.95, 0.02, dark, 6)
        _cylinder(mesh, 'PizzaHutPendShade', pp, 2.08, 2.26, 0.14, frame_m, 10)
    # Single-sheet clear glazing + centered double entrance glass doors with handles
    du0, du1 = pm - 1.05, pm + 1.05
    for gx0, gx1 in ((in_u0, du0), (du1, in_u1)):
        slab(mesh, 'PizzaHutPlinth', O_FRONT, U_NORTH, N_EAST, gx0, gx1, 0.0, 0.26, pn_front - 0.08, pn_front + 0.08, dark)
        _glass_pane(mesh, 'PizzaHutWinGlass', O_FRONT, U_NORTH, N_EAST, gx0, gx1, 0.26, 3.05, pn_front, clear)
    _glass_pane(mesh, 'PizzaHutDoorGlass', O_FRONT, U_NORTH, N_EAST, du0 + 0.04, du1 - 0.04, 0.14, 2.50, pn_front - 0.24, clear)
    slab(mesh, 'PizzaHutDoorHeader', O_FRONT, U_NORTH, N_EAST, du0, du1, 2.50, 2.64, pn_front - 0.28, pn_front + 0.04, dark)
    _glass_pane(mesh, 'PizzaHutDoorTransom', O_FRONT, U_NORTH, N_EAST, du0, du1, 2.64, 3.05, pn_front, clear)
    for sx in (du0, du1):
        mould(mesh, 'PizzaHutDoorStile', _pt(pn_front - 0.12, sx, 0.04), _pt(pn_front - 0.12, sx, 3.05), 0.07, 0.24, dark, N_EAST, 8)
    for hu in (pm - 0.12, pm + 0.12):
        mould(mesh, 'PizzaHutDoorHandle', _pt(pn_front - 0.18, hu, 0.90), _pt(pn_front - 0.18, hu, 1.75), 0.035, 0.055, frame_m, N_EAST, 6)
    # Keep TheatreShopfront slot cleanly used on quiet north return window
    slab(mesh, 'NorthReturnServiceGlass', O_FRONT, U_NORTH, N_EAST, pu1 - 0.06, pu1 + 0.02, 0.50, 3.00, -1.80, 1.80, s['TheatreShopfront'])


def build_theatre_auditorium_and_foyer(mesh, p, s, detailed=True):
    """Auditorium body (pale roof deck, ZERO blue glass roof!) + transparent East foyer + centered 杭州劇院 & LED screen."""
    glass = s['TheatreLobbyGlass']
    clear = s['TheatreClearGlass']
    roof = s['TheatreRoofMetal']
    frame_m = s['TheatreRetailFrame']
    dark = s['TheatreRetailWeave']
    warm = s['TheatreWarmInterior']
    sign = s['TheatreSignGlow']
    glow = s['TheatreCanopyWashGlow']
    wall = s['TheatreBackWall']
    granite = s['TheatreGranite']

    # 1. Recessed Auditorium Solid Core (recessed 5.4 m inward on East face to create real transparent foyer depth!)
    ol = p['outline']
    recessed_ol = []
    for x, y in ol:
        nv, uv = _to_nu(x, y)
        if nv > -5.2 and uv < 32.0:
            pt_r = _pt(-5.4, uv, 0.0)
            recessed_ol.append([pt_r.x, pt_r.y])
        else:
            recessed_ol.append([x, y])
    # Solid auditorium walls use TheatreLobbyGlass (south glazed arcade) + PALE GREY ROOF DECK (NO blue glass roof!)
    polygon(mesh, 'AuditoriumCore', recessed_ol, 0.0, 16.0, glass)
    # Clean pale-white roof deck covering the ENTIRE auditorium footprint (z = 16.0..17.55 m) matching lm_theatre_above_2026.jpg!
    polygon(mesh, 'AuditoriumPaleRoofDeck', ol, 15.88, 17.55, frame_m)
    # Clean south arcade glass wall & north solid wall enclosing the 5.4 m foyer sides
    slab(mesh, 'FoyerSouthReturnGlass', O_FRONT, U_NORTH, N_EAST, -22.55, -22.35, 0.0, 16.0, -5.5, 0.05, glass)
    slab(mesh, 'FoyerNorthReturnWall', O_FRONT, U_NORTH, N_EAST, 27.50, 27.80, 0.0, 16.0, -5.5, 0.05, wall)

    # 2. Clean Minimalist Multi-Level Theatre Foyer Interior (zero text, real architectural depth!)
    fu0, fu1 = -22.30, 27.45
    slab(mesh, 'FoyerFloor', O_FRONT, U_NORTH, N_EAST, fu0, fu1, 1.98, 2.10, -5.45, 0.02, warm)
    slab(mesh, 'FoyerBackWall', O_FRONT, U_NORTH, N_EAST, fu0, fu1, 2.08, 15.85, -5.48, -5.32, warm)
    # 2nd & 3rd floor mezzanine gallery decks visible through the transparent blue-green lobby glass
    for mz in (6.40, 10.20):
        slab(mesh, 'FoyerMezzSlab', O_FRONT, U_NORTH, N_EAST, fu0, fu1, mz, mz + 0.34, -5.35, -1.65, warm)
        slab(mesh, 'FoyerMezzFascia', O_FRONT, U_NORTH, N_EAST, fu0, fu1, mz - 0.04, mz + 0.36, -1.72, -1.58, frame_m)
        _glass_pane(mesh, 'FoyerMezzRail', O_FRONT, U_NORTH, N_EAST, fu0 + 0.2, fu1 - 0.2, mz + 0.36, mz + 1.45, -1.62, clear)
        slab(mesh, 'FoyerMezzCove', O_FRONT, U_NORTH, N_EAST, fu0 + 1.0, fu1 - 1.0, mz - 0.12, mz - 0.02, -4.60, -2.20, glow)
    slab(mesh, 'FoyerTopCeiling', O_FRONT, U_NORTH, N_EAST, fu0, fu1, 15.55, 15.88, -5.40, 0.0, dark)
    slab(mesh, 'FoyerTopCove', O_FRONT, U_NORTH, N_EAST, fu0 + 1.5, fu1 - 1.5, 15.42, 15.55, -4.20, -1.20, glow)

    # 3. Single-Sheet Transparent Blue-Green East Lobby Curtain Wall (z = 2.10..13.80 m, n = 0.0)
    _glass_pane(mesh, 'EastLobbyGlassMain', O_FRONT, U_NORTH, N_EAST, fu0, fu1, 2.10, 13.80, 0.0, clear)
    for tz in (5.45, 7.35, 10.45, 13.72):
        slab(mesh, 'EastLobbyTransom', O_FRONT, U_NORTH, N_EAST, fu0, fu1, tz - 0.07, tz + 0.07, -0.08, 0.16, roof)
    # Vertical mullions (1.92 m rhythm, symmetrically anchored at u = -0.20)
    m_u = -0.20
    while m_u <= fu1 - 0.3:
        mould(mesh, 'EastLobbyMullion', _pt(0.06, m_u, 2.10), _pt(0.06, m_u, 13.80), 0.075, 0.18, roof, N_EAST, 8)
        m_u += 1.92
    m_u = -0.20 - 1.92
    while m_u >= fu0 + 0.3:
        mould(mesh, 'EastLobbyMullion', _pt(0.06, m_u, 2.10), _pt(0.06, m_u, 13.80), 0.075, 0.18, roof, N_EAST, 8)
        m_u -= 1.92

    # 4 Bays of Centered Automatic Glass Entrance Doors at top of grand stairs (u = -7.8 .. +7.4)
    slab(mesh, 'LobbyDoorHeader', O_FRONT, U_NORTH, N_EAST, -8.2, 7.8, 5.20, 5.52, -0.10, 0.24, frame_m)
    for k in range(4):
        du0 = -7.8 + k * 3.8
        du1 = du0 + 3.8
        dm = (du0 + du1) * 0.5
        slab(mesh, 'LobbyDoorKick', O_FRONT, U_NORTH, N_EAST, du0 + 0.10, du1 - 0.10, 2.10, 2.26, -0.04, 0.06, frame_m)
        for hu in (dm - 0.14, dm + 0.14):
            mould(mesh, 'LobbyDoorHandle', _pt(0.10, hu, 3.00), _pt(0.10, hu, 4.05), 0.035, 0.06, frame_m, N_EAST, 6)

    # 4. Iconic Dark Charcoal Top Frieze + Centered Brushed-Silver 杭州剧院 Calligraphy Title (1:1 aspect!)
    slab(mesh, 'EastDarkCrownFrieze', O_FRONT, U_NORTH, N_EAST, -26.8, 27.6, 13.78, 16.02, -0.10, 0.26, dark)
    _sign_quad_fit(mesh, 'HangzhouTheatreTitle', O_FRONT, U_NORTH, N_EAST, -0.20, 14.90, 11.50, 2.12, 0.28, 'theatre_main_title', sign)

    # 5. DEAD-CENTERED 14.8 x 5.85 m LED Performance Screen (directly beneath 杭州劇院 and above grand stairs!)
    sc0, sc1 = -7.60, 7.20
    slab(mesh, 'TheatreScreenHousing', O_FRONT, U_NORTH, N_EAST, sc0 - 0.14, sc1 + 0.14, 7.36, 13.36, 0.08, 0.34, dark)
    _sign_quad(mesh, 'TheatreScreenFace', O_FRONT, U_NORTH, N_EAST, sc0, sc1, 7.46, 13.26, 0.36, 'theatre_led_screen', sign)
    # Keep TheatreScreenGlow slot cleanly used on slim subtle top/bottom LED ticker bar (wulin_mesh requires every slot used)
    slab(mesh, 'TheatreTickerBar', O_FRONT, U_NORTH, N_EAST, sc0 + 0.4, sc1 - 0.4, 7.18, 7.34, 0.18, 0.28, s['TheatreScreenGlow'])

    # 6. Photo-matched South & North 2-story commercial wings
    if detailed:
        build_theatre_shop_wings(mesh, s)


def build_ticket_office(mesh, p, s):
    """Photo-matched SW independent pale-stone ticket office (lm_theatre_oblique_2022.png bottom left)."""
    wall = s['TheatreBackWall']
    frame_m = s['TheatreRetailFrame']
    dark = s['TheatreRetailWeave']
    clear = s['TheatreClearGlass']
    sign = s['TheatreSignGlow']
    roof = s['TheatreRoofMetal']
    warm = s['TheatreWarmInterior']
    lo, hi = p['z_m']

    # Clean pale-white honed stone solid volume + dark roof pan + raised stone parapet (NO glass roof!)
    ol = p['outline']
    polygon(mesh, 'TicketOfficeStoneBody', ol, lo, hi - 0.25, wall)
    polygon(mesh, 'TicketOfficeRoofPan', ol, hi - 0.25, hi - 0.12, roof)
    belt(mesh, p, hi - 0.28, 0.36, 0.12, frame_m, 'TicketOfficeParapet')

    # East & South street-facing dark-framed ticket windows + crisp 杭州剧院 票务中心 sign
    for compass, has_sign in ((90, True), (180, False)):
        faces = select_front(p, compass)
        if not faces:
            continue
        a, u, n, L = max(faces, key=lambda e: e[3])
        w0, w1 = 0.85, L - 0.85
        if w1 - w0 < 2.0:
            continue
        slab(mesh, 'TicketWinRecess', a, u, n, w0, w1, 0.95, 2.75, -0.04, 0.06, warm)
        _glass_pane(mesh, 'TicketWinGlass', a, u, n, w0, w1, 0.95, 2.75, 0.08, clear)
        frame(mesh, 'TicketWinFrame', a, u, n, w0, w1, 0.95, 2.75, 0.12, dark, 0.09, 0.12, 8)
        n_m = max(2, round((w1 - w0) / 2.2))
        for k in range(1, n_m):
            mx = w0 + (w1 - w0) * k / n_m
            mould(mesh, 'TicketWinMullion', a + u * mx + n * 0.09 + UP * 0.95, a + u * mx + n * 0.09 + UP * 2.75, 0.06, 0.10, dark, n, 6)
        if has_sign:
            sw = min(L - 1.2, 4.4)
            sm = L * 0.5
            slab(mesh, 'TicketSignBacking', a, u, n, sm - sw * 0.5 - 0.08, sm + sw * 0.5 + 0.08, 2.86, 3.86, 0.0, 0.14, dark)
            _sign_quad_fit(mesh, 'TicketSignFace', a, u, n, sm, 3.36, sw, 0.92, 0.16, 'ticket_office_sign', sign)


def build_rear_hotel_tower(mesh, p, s, detailed=True):
    """Photo-matched concave-curved Ruihao Center Hotel behind Hangzhou Theatre (lm_theatre_oblique_2022.png)."""
    wall = s['TheatreBackWall']
    back_glass = s['TheatreBackGlass']
    roof = s['TheatreRoofMetal']
    sign = s['TheatreSignGlow']
    lo, hi = p['z_m']

    # Compute tower local bounds in (n, u) frame
    nus = [_to_nu(x, y) for x, y in p['outline']]
    n_min, n_max = min(q[0] for q in nus), max(q[0] for q in nus)
    u_min, u_max = min(q[1] for q in nus), max(q[1] for q in nus)
    u_mid = (u_min + u_max) * 0.5
    u_half = (u_max - u_min) * 0.5

    # Build smooth concave East facade polygon (sagitta = 2.4 m inward at u = u_mid!)
    sagitta = 2.40
    curve_pts = []
    n_seg = 12
    for k in range(n_seg + 1):
        t = k / n_seg
        uv = u_min + (u_max - u_min) * t
        s_fac = 1.0 - ((uv - u_mid) / max(u_half, 1.0)) ** 2
        nv = n_max - sagitta * s_fac
        pt_c = _pt(nv, uv, 0.0)
        curve_pts.append((pt_c.x, pt_c.y))
    nw = _pt(n_min, u_max, 0.0)
    sw = _pt(n_min, u_min, 0.0)
    concave_ol = curve_pts + [(nw.x, nw.y), (sw.x, sw.y)]

    # Main tower shaft with crisp flat-shaded vertical concave wall quads (zero roof-edge normal bleed!)
    w_verts, w_faces = [], []
    m = len(concave_ol)
    for i in range(m):
        j = (i + 1) % m
        x0, y0 = concave_ol[i]
        x1, y1 = concave_ol[j]
        base = len(w_verts)
        w_verts.extend([(x0, y0, lo), (x1, y1, lo), (x1, y1, hi), (x0, y0, hi)])
        w_faces.append((base, base + 1, base + 2, base + 3))
    mesh.add('RuihaoConcaveShaft', w_verts, w_faces, wall, [False] * len(w_faces))

    if not detailed:
        return

    # Subtle horizontal architectural aluminum cladding bands on the curved East face
    def east_pt(t_u, z_v, out_off=0.0):
        uv = u_min + (u_max - u_min) * t_u
        s_fac = 1.0 - ((uv - u_mid) / max(u_half, 1.0)) ** 2
        nv = n_max - sagitta * s_fac + out_off
        return _pt(nv, uv, z_v)

    # Recessed broad blue-grey curtain-wall atrium window (z = 44..62.5 m, t_u in [0.16..0.84], matching lm_theatre_oblique_2022.png!)
    for k in range(n_seg):
        t0, t1 = k / n_seg, (k + 1) / n_seg
        tc = (t0 + t1) * 0.5
        p0 = east_pt(t0, 0.0, 0.04)
        p1 = east_pt(t1, 0.0, 0.04)
        seg = p1 - p0
        L_s = seg.length
        if L_s < 0.1:
            continue
        su = seg / L_s
        sn = Vector((su.y, -su.x, 0.0))
        if 0.15 <= tc <= 0.85:
            # Central continuous blue-grey glass window bay (z = 44..62.5 m)
            slab(mesh, 'HotelMidGlassBay', p0, su, sn, 0.0, L_s, 44.0, 62.5, 0.0, 0.14, back_glass)
            # Lower guestroom horizontal ribbon windows (z = 26..42 m)
            for rz in (26.5, 30.2, 33.9, 37.6, 41.3):
                slab(mesh, 'HotelLowerRibbon', p0, su, sn, 0.0, L_s, rz, rz + 1.85, 0.0, 0.10, back_glass)
        else:
            # Side flank guestroom punched window strips
            for rz in range(26, 68, 4):
                slab(mesh, 'HotelFlankWin', p0, su, sn, 0.45, L_s - 0.45, float(rz), float(rz) + 1.75, 0.0, 0.10, back_glass)

    # Iconic 7 crisp dark recessed square punch windows across the upper crown (z = 65.5..69.6 m, lm_theatre_oblique_2022.png!)
    for j in range(7):
        t_c = 0.21 + 0.58 * j / 6.0
        t0, t1 = t_c - 0.032, t_c + 0.032
        p0 = east_pt(t0, 0.0, 0.06)
        p1 = east_pt(t1, 0.0, 0.06)
        seg = p1 - p0
        L_s = seg.length
        su = seg / L_s
        sn = Vector((su.y, -su.x, 0.0))
        slab(mesh, 'HotelCrownPunchWin', p0, su, sn, 0.0, L_s, 65.4, 69.5, 0.0, 0.14, back_glass)

    # Warm gold 瑞豪中心酒店 sign following the concave curve cleanly (1:1 aspect!)
    p0 = east_pt(0.50, 0.0, 0.28)
    p1 = east_pt(0.88, 0.0, 0.28)
    seg = p1 - p0
    L_s = seg.length
    su = seg / L_s
    sn = Vector((su.y, -su.x, 0.0))
    _sign_quad_fit(mesh, 'RuihaoHotelCrownSign', p0, su, sn, L_s * 0.5, 72.8, L_s, 4.0, 0.06, 'ruihao_hotel_sign', sign)


def build_rear_hotel_crown(mesh, p, s):
    """Graceful concave-winged silver-white crown with crisp split-edge normals (zero roof-edge smudge)."""
    wall, roof = s['TheatreBackWall'], s['TheatreRoofMetal']
    lo, hi = p['z_m']
    nus = [_to_nu(x, y) for x, y in p['outline']]
    n_min, n_max = min(q[0] for q in nus), max(q[0] for q in nus)
    u_min, u_max = min(q[1] for q in nus), max(q[1] for q in nus)
    u_mid = (u_min + u_max) * 0.5
    u_half = (u_max - u_min) * 0.5
    sagitta = 2.40

    pts_2d = []
    n_seg = 12
    for k in range(n_seg + 1):
        t = k / n_seg
        uv = u_min + (u_max - u_min) * t
        s_fac = 1.0 - ((uv - u_mid) / max(u_half, 1.0)) ** 2
        nv = n_max - sagitta * s_fac
        p2 = _pt(nv, uv, 0.0)
        pts_2d.append((p2.x, p2.y, uv))
    nw = _pt(n_min, u_max, 0.0)
    sw = _pt(n_min, u_min, 0.0)
    pts_2d.extend([(nw.x, nw.y, u_max), (sw.x, sw.y, u_min)])

    bottom = [(x, y, lo) for x, y, _ in pts_2d]
    top = [(x, y, 75.8 + 3.4 * (((uv - u_mid) / max(u_half, 1.0)) ** 2)) for x, y, uv in pts_2d]

    # Build flat-shaded side walls separately from roof cap so normals never smear across the 90-deg crown lip!
    w_verts, w_faces = [], []
    m = len(pts_2d)
    for i in range(m):
        j = (i + 1) % m
        base = len(w_verts)
        w_verts.extend([bottom[i], bottom[j], top[j], top[i]])
        w_faces.append((base, base + 1, base + 2, base + 3))
    mesh.add('RuihaoCrownWall', w_verts, w_faces, wall, [False] * len(w_faces))
    # Roof cap triangulated cleanly from west edge to concave east curve
    cap_verts = list(top)
    cap_faces = []
    # nw is index n_seg+1, sw is index n_seg+2
    i_nw, i_sw = n_seg + 1, n_seg + 2
    for k in range(n_seg):
        cap_faces.append((i_sw, k, k + 1))
    cap_faces.append((i_sw, n_seg, i_nw))
    mesh.add('RuihaoCrownCap', cap_verts, cap_faces, roof, [False] * len(cap_faces))
