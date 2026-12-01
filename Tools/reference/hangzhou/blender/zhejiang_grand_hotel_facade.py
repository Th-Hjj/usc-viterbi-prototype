"""Photo-matched Zhejiang Grand Hotel (lm_zhejiang_grand_hotel, 延安路 595 号) — Minimalist Atmospheric Edition (v3).

Philosophy: Clean, quiet-luxury architectural minimalism & warm ambient light/shadow —
ZERO cartoon 2D clipart walls, ZERO busy visual clutter!
All ground-floor variety comes from pure architectural proportion, material contrast (dark granite,
warm honed travertine, brushed bronze, matte charcoal steel, crystal-clear glass), sculptural 3D interior
elements (fluted timber/bronze screens, smooth arched gallery alcoves, monolithic stone counters,
backlit architectural light niches, floating shelves, delicate hanging globes & ring chandelier),
and rich, inviting 5-star grand hotel night glow.
"""
import math
from mathutils import Vector
from wulin_mesh import tube, loft_faces
from wulin_facade import UP, FacadeGrid, wall_edges, solid, slab, belt, frame, mould, select_front
from wulin_commercial_buildings import ribbed_edges
from wulin_landmark_geometry import phase, polygon
from make_zhejiang_grand_hotel_atlas import tile_uv, tile_aspect


def _detailed():
    return phase() != 'massing'


def _cylinder(mesh, group, center_xy, z0, z1, radius, slot, sides=14):
    cx, cy = center_xy.x, center_xy.y
    verts = []
    for z in (z0, z1):
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z))
    faces = loft_faces(sides, 2)
    mesh.add(group, verts, faces, slot, [False] + [True] * (len(faces) - 2) + [False])


def _glass_pane(mesh, group, a, u, n, x0, x1, z0, z1, d, slot):
    """Single-sheet vertical clear-glass quad (right-handed u, n -> outward normal n)."""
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
    """Outward-facing textured sign/artwork quad mapped to an exact 4K atlas tile."""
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
    """Place a sign quad locked 1:1 to its atlas pixel aspect ratio inside (max_w, max_h)."""
    aspect = tile_aspect(tile_name)
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    _sign_quad(
        mesh, group, a, u, n,
        x_mid - w * 0.5, x_mid + w * 0.5,
        z_mid - h * 0.5, z_mid + h * 0.5,
        d, tile_name, slot,
    )


def _smooth_arch_spandrel(mesh, group, a, u, n, x0, x1, z_spring, z_top, d0, d1, slot, segs=12):
    """Smooth extruded classical arch spandrel (left + right curved haunches) — ZERO blocky stair-steps!"""
    W = x1 - x0
    r = W * 0.5
    xm = (x0 + x1) * 0.5
    rise = min(r * 0.72, z_top - z_spring - 0.16)
    if W < 1.0 or rise < 0.25:
        return
    # Build left haunch & right haunch as clean extruded 2D polygons along n
    for side in (-1, 1):
        # Corner at top outer, down to spring, then along smooth elliptical arch curve up to crown, then back to top outer
        pts = [(xm + side * r, z_top), (xm + side * r, z_spring)]
        for k in range(segs + 1):
            ang = (math.pi * 0.5) * k / segs
            px = xm + side * r * math.cos(ang)
            pz = z_spring + rise * math.sin(ang)
            pts.append((px, pz))
        pts.append((xm, z_top))
        # Ensure CCW in (x, z) so front cap (+n) has outward normal
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
        if area < 0:
            pts.reverse()
        m = len(pts)
        verts = [tuple(a + u * x + n * d1 + UP * z) for x, z in pts] + [tuple(a + u * x + n * d0 + UP * z) for x, z in pts]
        # Fan triangulate from top outer corner or use polygon faces cleanly: front + back + perimeter rim
        faces = [tuple(range(m)), tuple(reversed(range(m, 2 * m)))]
        for i in range(m):
            j = (i + 1) % m
            faces.append((i, m + i, m + j, j))
        mesh.add(group + ('_L' if side < 0 else '_R'), verts, faces, slot)


def _projecting_blade_sign(mesh, group, a, u, n, x_pos, z0, z1, proj_d, tile_name, frame_slot, sign_slot):
    """Sleek double-sided vertical architectural blade sign."""
    w = proj_d - 0.14
    if w < 0.25 or z1 - z0 < 0.6:
        return
    slab(mesh, group + '_BrkTop', a, u, n, x_pos - 0.035, x_pos + 0.035, z1 - 0.16, z1 - 0.10, 0.0, 0.18, frame_slot)
    slab(mesh, group + '_BrkBot', a, u, n, x_pos - 0.035, x_pos + 0.035, z0 + 0.10, z0 + 0.16, 0.0, 0.18, frame_slot)
    slab(mesh, group + '_Box', a, u, n, x_pos - 0.055, x_pos + 0.055, z0, z1, 0.14, proj_d, frame_slot)
    u_blade = n
    n_plus = Vector((u_blade.y, -u_blade.x, 0.0))
    n_minus = Vector((-u_blade.y, u_blade.x, 0.0))
    origin_p = a + u * x_pos + n * 0.16
    _sign_quad(mesh, group + '_FaceA', origin_p, u_blade, n_plus, 0.02, w - 0.02, z0 + 0.04, z1 - 0.04, 0.062, tile_name, sign_slot)
    origin_m = a + u * x_pos + n * (proj_d - 0.02)
    _sign_quad(mesh, group + '_FaceB', origin_m, -u_blade, n_minus, 0.02, w - 0.02, z0 + 0.04, z1 - 0.04, 0.062, tile_name, sign_slot)


def _slim_canopy(mesh, group, a, u, n, x0, x1, z_bot, thick, proj, body_slot, trim_slot, glow_slot=None):
    """Clean, minimalist cantilevered architectural canopy with recessed warm underside grazing strip."""
    slab(mesh, group + '_Body', a, u, n, x0, x1, z_bot, z_bot + thick, -0.10, proj, body_slot)
    slab(mesh, group + '_Edge', a, u, n, x0 - 0.02, x1 + 0.02, z_bot - 0.02, z_bot + 0.04, proj - 0.08, proj + 0.03, trim_slot)
    if glow_slot is not None:
        slab(mesh, group + '_Glow', a, u, n, x0 + 0.28, x1 - 0.28, z_bot - 0.04, z_bot + 0.01, 0.16, min(proj - 0.22, 0.55), glow_slot)


def _hanging_globes(mesh, group, a, u, n, x0, x1, z_ceil, z_bulb, d_pos, count, cord_slot, shade_slot, glow_slot):
    """Delicate minimalist hanging warm pendant lamps seated cleanly into the ceiling slab."""
    for k in range(count):
        px = x0 + (x1 - x0) * (k + 0.5) / max(1, count)
        pp = a + u * px + n * d_pos
        _cylinder(mesh, group + '_Cord', pp, z_bulb + 0.12, z_ceil + 0.04, 0.014, cord_slot, 6)
        _cylinder(mesh, group + '_Cap', pp, z_bulb + 0.08, z_bulb + 0.16, 0.075, shade_slot, 10)
        _cylinder(mesh, group + '_Globe', pp, z_bulb - 0.06, z_bulb + 0.09, 0.095, glow_slot, 10)


def _minimalist_shop(mesh, group, a, u, n, x0, x1, z_top, depth, archetype, s, door_side='center'):
    """Build a clean, quiet-luxury, atmospheric minimalist storefront using PURE 3D architectural geometry,
    real materials, sculptural wall relief, and warm Lumen GI light & shadow — ZERO 2D clipart walls!"""
    W = x1 - x0
    if W < 2.2 or z_top < 3.0 or depth < 0.7:
        return
    clear = s['ZhejiangClearGlass']
    warm = s['ZhejiangWarmStone']
    stone = s['ZhejiangEntranceStone']
    frame_s = s['ZhejiangCanopyFrame']
    under = s['ZhejiangCanopyUnder']
    bronze = s['ZhejiangDoorBronze']
    fin = s['ZhejiangHotelFin']
    clad = s['ZhejiangEntryCladding']
    glow = s['ZhejiangInteriorGlow']
    sign_s = s['ZhejiangSignGlow']

    # Cohesive quiet-luxury material & proportion profiles:
    # (surround, trim, int_wall, int_floor, fascia_h, sill_h, sign_tile)
    profiles = {
        'wine':      (stone,   bronze, stone,   stone,   1.04, 0.82, 'zhechen_wine_sign'),
        'tea':       (warm,    bronze, warm,    stone,   0.92, 0.00, 'guming_tea_sign'),
        'cafe':      (frame_s, bronze, warm,    stone,   1.02, 0.64, 'hotel_cafe_sign'),
        'lawson':    (frame_s, fin,    warm,    clad,    1.12, 0.12, 'lawson_sign'),
        'silk':      (warm,    bronze, warm,    stone,   0.96, 0.24, 'silk_boutique_sign'),
        'bakery':    (stone,   bronze, warm,    stone,   1.00, 0.72, 'hotel_deli_sign'),
        'banquet':   (stone,   bronze, warm,    stone,   1.18, 0.00, 'west_lobby_sign'),
        'bookstore': (frame_s, bronze, warm,    stone,   0.96, 0.56, 'bookstore_sign'),
        'zara_a':    (frame_s, bronze, warm,    stone,   0.68, 0.14, 'zara_fascia_sign'),
        'zara_b':    (frame_s, bronze, warm,    stone,   0.68, 0.14, 'zara_fascia_sign'),
        'zara_open': (frame_s, bronze, warm,    stone,   0.68, 0.14, None),
    }
    surround, trim, int_wall, int_floor, fascia_h, sill_h, sign_tile = profiles[archetype]

    pil_w = 0.36 if archetype in ('silk', 'banquet', 'tea') else (0.20 if archetype == 'lawson' else 0.26)
    in0, in1 = x0 + pil_w, x1 - pil_w
    in_w = in1 - in0
    if in_w < 1.4:
        return
    mid = (in0 + in1) * 0.5
    z_f0 = z_top - fascia_h
    d_mid = depth * 0.50

    # 1. Clean grounded architectural portal surround & fascia
    f_proj = 0.22 if archetype in ('banquet', 'silk', 'tea') else 0.14
    slab(mesh, group + '_PierL', a, u, n, x0, in0, 0.0, z_top, -depth, f_proj, surround)
    slab(mesh, group + '_PierR', a, u, n, in1, x1, 0.0, z_top, -depth, f_proj, surround)
    slab(mesh, group + '_Fascia', a, u, n, x0, x1, z_f0, z_top, -depth, f_proj, surround)
    slab(mesh, group + '_FasciaTrim', a, u, n, x0, x1, z_f0 - 0.04, z_f0 + 0.02, -0.06, f_proj + 0.04, trim)
    # Soft warm architectural under-lintel grazing glow
    slab(mesh, group + '_LintelGlow', a, u, n, in0 + 0.22, in1 - 0.22, z_f0 - 0.07, z_f0 - 0.02, 0.02, f_proj, glow)

    # 2. Restrained, understated architectural sign (lots of negative space — never noisy!)
    if sign_tile:
        if archetype == 'lawson':
            _sign_quad(mesh, group + '_LawsonBand', a, u, n, x0 + 0.06, x1 - 0.06, z_f0 + 0.12, z_top - 0.12, f_proj + 0.025, 'lawson_sign', sign_s)
        elif archetype == 'wine':
            _projecting_blade_sign(mesh, group + '_WineBlade', a, u, n, x0 + 0.14, 2.75, 4.55, 0.78, 'zhechen_wine_sign', frame_s, sign_s)
        else:
            _sign_quad_fit(mesh, group + '_Sign', a, u, n, mid, z_f0 + fascia_h * 0.5, min(in_w * 0.62, 3.80), fascia_h * 0.72, f_proj + 0.025, sign_tile, sign_s)

    # 3. Clean architectural 3D recessed interior room (floor, walls, back wall, ceiling + hidden warm grazing coves)
    slab(mesh, group + '_Floor', a, u, n, in0, in1, 0.0, 0.14, -depth, 0.06, int_floor)
    slab(mesh, group + '_BackWall', a, u, n, in0, in1, 0.12, z_f0, -depth, -depth + 0.12, int_wall)
    slab(mesh, group + '_SideL', a, u, n, in0, in0 + 0.10, 0.12, z_f0, -depth, -0.06, int_wall)
    slab(mesh, group + '_SideR', a, u, n, in1 - 0.10, in1, 0.12, z_f0, -depth, -0.06, int_wall)
    slab(mesh, group + '_Ceiling', a, u, n, in0, in1, z_f0 - 0.10, z_f0 + 0.04, -depth, 0.06, warm)

    # Hidden recessed ceiling & rear wall-washing light troughs (pure architectural Lumen GI!)
    slab(mesh, group + '_BackWallWash', a, u, n, in0 + 0.20, in1 - 0.20, z_f0 - 0.16, z_f0 - 0.08, -depth + 0.12, -depth + 0.34, glow)
    slab(mesh, group + '_FrontCeilCove', a, u, n, in0 + 0.30, in1 - 0.30, z_f0 - 0.14, z_f0 - 0.09, -0.58, -0.34, glow)

    # 4. PURE 3D MINIMALIST ARCHITECTURAL INTERIORS & SILHOUETTE VARIETY (ZERO CLIPART!)
    if archetype == 'wine':
        # Dark granite & brushed-bronze fluted alcove salon: glowing vertical bronze ribs + stone monolith counter
        n_flutes = max(8, round(in_w / 0.36))
        for k in range(n_flutes):
            fx = in0 + 0.24 + (in_w - 0.48) * k / max(1, n_flutes - 1)
            slab(mesh, group + '_BronzeFlute', a, u, n, fx - 0.045, fx + 0.045, 0.20, z_f0 - 0.22, -depth + 0.12, -depth + 0.26, bronze)
        # Two glowing backlit horizontal niche shelves (pure warm light & bronze — no drawn bottles!)
        for sz in (1.35, 2.25):
            slab(mesh, group + '_Shelf', a, u, n, in0 + 0.35, in1 - 0.35, sz, sz + 0.055, -depth + 0.14, -depth + 0.46, frame_s)
            slab(mesh, group + '_ShelfGlow', a, u, n, in0 + 0.40, in1 - 0.40, sz - 0.03, sz, -depth + 0.14, -depth + 0.24, glow)
        slab(mesh, group + '_MonolithBar', a, u, n, in0 + 0.55, mid + 0.45, 0.14, 0.96, -d_mid - 0.28, -d_mid + 0.28, stone)
        slab(mesh, group + '_MonolithTop', a, u, n, in0 + 0.50, mid + 0.50, 0.96, 1.02, -d_mid - 0.32, -d_mid + 0.32, bronze)

    elif archetype == 'tea':
        # Kyoto/Hangzhou Zen Minimalist Tea Salon (Aesop / % Arabica vibe!):
        # Warm travertine facade + ultra-slim cantilevered bronze canopy + projecting quiet blade sign
        _slim_canopy(mesh, group + '_TeaCanopy', a, u, n, x0 + 0.12, x1 - 0.12, z_f0 - 0.10, 0.14, 0.85, frame_s, bronze, glow)
        _projecting_blade_sign(mesh, group + '_TeaBlade', a, u, n, x1 - 0.12, 2.85, 4.45, 0.72, 'tea_bar_vertical', frame_s, sign_s)
        # Pure 3D vertical warm-travertine architectural fin screen along the back wall bathed in grazing warm light!
        n_fin = max(10, round(in_w / 0.42))
        for k in range(n_fin):
            fx = in0 + 0.22 + (in_w - 0.44) * k / max(1, n_fin - 1)
            slab(mesh, group + '_ZenFin', a, u, n, fx - 0.06, fx + 0.06, 0.16, z_f0 - 0.16, -depth + 0.14, -depth + 0.36, warm)
        # Long monolithic pale-travertine tea bar + 3 delicate glowing pendant globes
        bw = min(in_w * 0.62, 3.80)
        slab(mesh, group + '_ZenBar', a, u, n, in0 + 0.35, in0 + 0.35 + bw, 0.14, 0.94, -d_mid - 0.34, -d_mid + 0.32, warm)
        slab(mesh, group + '_ZenBarTop', a, u, n, in0 + 0.32, in0 + 0.38 + bw, 0.94, 1.00, -d_mid - 0.38, -d_mid + 0.36, bronze)
        _hanging_globes(mesh, group + '_ZenGlobe', a, u, n, in0 + 0.55, in0 + 0.15 + bw, z_f0 - 0.10, 2.55, -d_mid, 3, frame_s, bronze, glow)

    elif archetype == 'cafe':
        # Quiet Luxury Hotel Bistro Café: slim cantilevered dark canopy, crisp slender steel mullions,
        # warm architectural recessed wall-wash niche with floating bronze shelves, monolithic espresso bar & 2 round tables!
        _slim_canopy(mesh, group + '_CafeCanopy', a, u, n, x0 + 0.10, x1 - 0.10, z_f0 - 0.12, 0.16, 0.98, frame_s, bronze, glow)
        # Recessed dark-stone architectural frame around warm sunlit plaster feature niche
        slab(mesh, group + '_NicheTop', a, u, n, in0 + 0.10, in1 - 0.10, z_f0 - 0.55, z_f0 - 0.10, -depth + 0.12, -depth + 0.32, frame_s)
        slab(mesh, group + '_NicheGlow', a, u, n, in0 + 0.35, in1 - 0.35, z_f0 - 0.60, z_f0 - 0.54, -depth + 0.14, -depth + 0.28, glow)
        # 2 crisp floating horizontal bronze/stone shelves (pure minimal architectural line — zero clipart!)
        for sz in (1.55, 2.30):
            slab(mesh, group + '_FloatShelf', a, u, n, in0 + 0.45, in1 - 0.45, sz, sz + 0.05, -depth + 0.12, -depth + 0.42, frame_s)
            slab(mesh, group + '_FloatGlow', a, u, n, in0 + 0.50, in1 - 0.50, sz - 0.03, sz, -depth + 0.12, -depth + 0.20, glow)
        # Monolithic espresso bar + 3 minimal glowing pendants (no blocky machine or primitive tables)
        bw = min(in_w * 0.62, 4.40)
        bx0 = in1 - 0.45 - bw if door_side == 'left' else in0 + 0.45
        bx1 = bx0 + bw
        slab(mesh, group + '_CafeBar', a, u, n, bx0, bx1, 0.14, 0.96, -depth + 0.68, -depth + 1.32, frame_s)
        slab(mesh, group + '_CafeBarTop', a, u, n, bx0 - 0.04, bx1 + 0.04, 0.96, 1.03, -depth + 0.64, -depth + 1.36, warm)
        _hanging_globes(mesh, group + '_CafeGlobe', a, u, n, bx0 + 0.35, bx1 - 0.35, z_f0 - 0.10, 2.52, -depth + 1.00, 3, frame_s, bronze, glow)

    elif archetype == 'lawson':
        # Clean, modern architectural 24H convenience store (inspired by sleek Tokyo/Hangzhou Lawson!):
        # Soft luminous frosted cool-white architectural light wall + crisp 3D silver/white geometric shelves (NO rainbow clipart!)
        _sign_quad(mesh, group + '_CoolLightWall', a, u, n, in0 + 0.12, in1 - 0.12, 0.16, z_f0 - 0.14, -depth + 0.14, 'cool_diffuser_wall', sign_s)
        # Clean 3D vertical aluminum chiller frames + horizontal shelves (pure sleek architectural depth!)
        n_ch = max(4, round(in_w / 1.45))
        for k in range(n_ch + 1):
            cx = in0 + 0.18 + (in_w - 0.36) * k / n_ch
            slab(mesh, group + '_ChillerMull', a, u, n, cx - 0.035, cx + 0.035, 0.16, z_f0 - 0.18, -depth + 0.14, -depth + 0.36, fin)
        for sz in (0.72, 1.28, 1.84, 2.40):
            slab(mesh, group + '_ChillerShelf', a, u, n, in0 + 0.20, in1 - 0.20, sz, sz + 0.04, -depth + 0.16, -depth + 0.38, fin)
        # Clean minimalist white display island & checkout counter
        if in_w >= 5.0:
            slab(mesh, group + '_IslandBase', a, u, n, in0 + 0.75, in0 + 3.65, 0.14, 1.22, -d_mid - 0.28, -d_mid + 0.28, warm)
            slab(mesh, group + '_IslandCap', a, u, n, in0 + 0.72, in0 + 3.68, 1.22, 1.27, -d_mid - 0.30, -d_mid + 0.30, fin)
        slab(mesh, group + '_Checkout', a, u, n, in1 - 2.35, in1 - 0.35, 0.14, 0.94, -depth + 0.62, -depth + 1.24, warm)
        slab(mesh, group + '_CheckoutTop', a, u, n, in1 - 2.38, in1 - 0.32, 0.94, 0.99, -depth + 0.60, -depth + 1.26, fin)

    elif archetype == 'silk':
        # Quiet-Luxury Limestone Gallery Pavilion: SMOOTH 12-segment classical arches + pure backlit travertine gallery wall
        # + two museum-grade monolithic limestone display plinths! (ZERO blocky stairs, ZERO cartoon scrolls!)
        for ax0, ax1 in ((in0 + 0.06, mid - 1.15), (mid + 1.15, in1 - 0.06)):
            if ax1 - ax0 > 1.2:
                _smooth_arch_spandrel(mesh, group + '_SmoothArch', a, u, n, ax0, ax1, z_f0 - 1.15, z_f0, -0.14, f_proj, warm, segs=12)
        # Warm architectural vertical stone pilasters inside gallery framing glowing recessed warm-plaster niches
        for px in (in0 + in_w * 0.24, in0 + in_w * 0.76):
            # Subtle framed dark-bronze vertical niche border on rear wall
            frame(mesh, group + '_GalleryNiche', a, u, n, px - 0.85, px + 0.85, 0.45, z_f0 - 0.35, -depth + 0.22, bronze, 0.045, 0.10, 6)
            slab(mesh, group + '_GallerySpot', a, u, n, px - 0.65, px + 0.65, z_f0 - 0.38, z_f0 - 0.32, -depth + 0.16, -depth + 0.26, glow)
            # Clean monolithic museum display plinth
            slab(mesh, group + '_MuseumPlinth', a, u, n, px - 0.55, px + 0.55, 0.14, 0.88, -d_mid - 0.28, -d_mid + 0.28, warm)
            slab(mesh, group + '_PlinthCap', a, u, n, px - 0.58, px + 0.58, 0.88, 0.93, -d_mid - 0.31, -d_mid + 0.31, bronze)

    elif archetype == 'bakery':
        # Minimalist Hotel Patisserie: slim cantilevered bronze canopy + warm fluted stone back wall + sleek glass pastry vitrine + 3 globes!
        _slim_canopy(mesh, group + '_DeliCanopy', a, u, n, x0 + 0.08, x1 - 0.08, z_f0 - 0.12, 0.14, 0.82, frame_s, bronze, glow)
        # Clean vertical architectural bronze-and-stone feature ribs on rear wall (warm, tactile, luxury!)
        n_rib = max(8, round(in_w / 0.55))
        for k in range(n_rib):
            rx = in0 + 0.28 + (in_w - 0.56) * k / max(1, n_rib - 1)
            slab(mesh, group + '_DeliRib', a, u, n, rx - 0.045, rx + 0.045, 0.20, z_f0 - 0.20, -depth + 0.14, -depth + 0.26, bronze)
        # Monolithic glass-and-stone pastry display vitrine with soft warm shelf glow
        cw0 = in0 + 2.55 if door_side == 'left' else in0 + 0.35
        cw1 = in1 - 0.35 if door_side == 'left' else in1 - 2.55
        if cw1 - cw0 > 1.8:
            slab(mesh, group + '_PastryBase', a, u, n, cw0, cw1, 0.14, 0.84, -1.18, -0.44, stone)
            slab(mesh, group + '_PastryGlow1', a, u, n, cw0 + 0.12, cw1 - 0.12, 0.86, 0.91, -1.10, -0.52, glow)
            slab(mesh, group + '_PastryGlow2', a, u, n, cw0 + 0.12, cw1 - 0.12, 1.18, 1.23, -1.04, -0.58, glow)
            slab(mesh, group + '_PastryCap', a, u, n, cw0, cw1, 1.46, 1.51, -1.16, -0.52, bronze)
            _hanging_globes(mesh, group + '_PastryGlobe', a, u, n, cw0 + 0.35, cw1 - 0.35, z_f0 - 0.10, 2.48, -0.82, 3, frame_s, bronze, glow)

    elif archetype == 'banquet':
        # Grand Hotel Secondary / Banquet Entrance: monumental dark-granite marquee canopy, 2 granite steps,
        # 2 travertine interior columns, subtle tonal champagne feature wall & sculpted 3D glowing brass ring chandelier!
        _slim_canopy(mesh, group + '_Marquee', a, u, n, x0 - 0.10, x1 + 0.10, z_f0 - 0.22, 0.28, 1.48, frame_s, bronze, glow)
        for k in range(2):
            slab(mesh, group + '_BanquetStep', a, u, n, in0, in1, 0.0, 0.14 * (2 - k), -0.10, 0.35 + k * 0.36, stone)
        _sign_quad(mesh, group + '_BanquetScreen', a, u, n, in0 + 0.18, in1 - 0.18, 0.20, z_f0 - 0.18, -depth + 0.14, 'hotel_lobby_screen', sign_s)
        for cx_c in (in0 + 1.15, in1 - 1.15):
            _cylinder(mesh, group + '_FoyerCol', a + u * cx_c - n * 1.10, 0.14, z_f0 - 0.08, 0.24, warm, 16)
        n_seg = 16
        r_ch = 1.05
        ch_c = a + u * mid - n * (d_mid - 0.15)
        pts_ch = [ch_c + u * (r_ch * math.cos(2 * math.pi * i / n_seg)) + n * (r_ch * math.sin(2 * math.pi * i / n_seg)) + UP * 2.95 for i in range(n_seg + 1)]
        tube(mesh, group + '_RingChandelier', [(*pt, 0.060) for pt in pts_ch], glow, sides=8)
        for i_s in (0, 4, 8, 12):
            _cylinder(mesh, group + '_ChWire', pts_ch[i_s], 3.00, z_f0 - 0.04, 0.014, bronze, 6)

    elif archetype == 'bookstore':
        # Quiet Architectural Book & Design Space: pure 3D geometric floor-to-ceiling shelving grid with warm indirect shelf glow
        # + monolithic reading table & delicate brass lamps! (ZERO rainbow clipart rectangles!)
        n_col = max(4, round(in_w / 1.15))
        for k in range(n_col + 1):
            bx = in0 + 0.16 + (in_w - 0.32) * k / n_col
            slab(mesh, group + '_GridV', a, u, n, bx - 0.04, bx + 0.04, 0.16, z_f0 - 0.16, -depth + 0.12, -depth + 0.44, stone)
        for sz in (0.85, 1.50, 2.15, 2.80, 3.45):
            if sz < z_f0 - 0.35:
                slab(mesh, group + '_GridH', a, u, n, in0 + 0.16, in1 - 0.16, sz, sz + 0.045, -depth + 0.12, -depth + 0.44, stone)
                slab(mesh, group + '_GridGlow', a, u, n, in0 + 0.22, in1 - 0.22, sz - 0.025, sz, -depth + 0.14, -depth + 0.22, glow)
        tw = min(in_w * 0.48, 3.00)
        slab(mesh, group + '_ReadTable', a, u, n, mid - tw * 0.5, mid + tw * 0.5, 0.14, 0.78, -d_mid - 0.38, -d_mid + 0.38, stone)
        slab(mesh, group + '_ReadTop', a, u, n, mid - tw * 0.5 - 0.04, mid + tw * 0.5 + 0.04, 0.78, 0.84, -d_mid - 0.42, -d_mid + 0.42, warm)
        _hanging_globes(mesh, group + '_ReadLamp', a, u, n, mid - tw * 0.38, mid + tw * 0.38, z_f0 - 0.10, 2.38, -d_mid, 2, frame_s, bronze, glow)

    elif archetype in ('zara_a', 'zara_b', 'zara_open'):
        # Ultra-Minimalist Architectural ZARA Flagship Showroom: pure limestone/travertine gallery
        # + recessed vertical warm light niches + clean monolithic display plinth (no blocky rack/garment placeholders)
        slab(mesh, group + '_ZaraPilL', a, u, n, in0 + 0.10, in0 + 0.48, 0.14, z_f0 - 0.10, -depth + 0.12, -depth + 0.32, warm)
        slab(mesh, group + '_ZaraPilR', a, u, n, in1 - 0.48, in1 - 0.10, 0.14, z_f0 - 0.10, -depth + 0.12, -depth + 0.32, warm)
        slab(mesh, group + '_ZaraVertGlowL', a, u, n, in0 + 0.48, in0 + 0.55, 0.24, z_f0 - 0.24, -depth + 0.14, -depth + 0.22, glow)
        slab(mesh, group + '_ZaraVertGlowR', a, u, n, in1 - 0.55, in1 - 0.48, 0.24, z_f0 - 0.24, -depth + 0.14, -depth + 0.22, glow)
        if depth >= 1.8 and in_w >= 2.4:
            tw = min(in_w * 0.48, 2.20)
            slab(mesh, group + '_ZaraPlinth', a, u, n, mid - tw * 0.5, mid + tw * 0.5, 0.14, 0.62, -d_mid - 0.34, -d_mid + 0.34, warm)
            slab(mesh, group + '_ZaraPlinthCap', a, u, n, mid - tw * 0.5 - 0.03, mid + tw * 0.5 + 0.03, 0.62, 0.67, -d_mid - 0.37, -d_mid + 0.37, bronze)

    # 5. CRYSTAL-CLEAR GLAZING, RESTRAINED ARCHITECTURAL MULLIONS & GROUNDED DOORS
    door_w = min(2.05, in_w * 0.40)
    if door_side == 'left':
        d0 = in0 + 0.28
    elif door_side == 'right':
        d0 = in1 - 0.28 - door_w
    elif door_side == 'none':
        d0 = None
    else:
        d0 = mid - door_w * 0.5

    if d0 is not None and in_w >= 2.8:
        d1 = d0 + door_w
        dm = (d0 + d1) * 0.5
        z_door = min(2.72, z_f0 - 0.35)
        for gx0, gx1 in ((in0, d0), (d1, in1)):
            gw = gx1 - gx0
            if gw < 0.22:
                continue
            if sill_h > 0.18:
                slab(mesh, group + '_KneeWall', a, u, n, gx0, gx1, 0.0, sill_h, -0.14, 0.10, surround)
                slab(mesh, group + '_KneeCap', a, u, n, gx0, gx1, sill_h - 0.03, sill_h + 0.03, -0.16, 0.13, trim)
            else:
                slab(mesh, group + '_Plinth', a, u, n, gx0, gx1, 0.0, 0.16, -0.12, 0.08, surround)
            _glass_pane(mesh, group + '_WinGlass', a, u, n, gx0 + 0.02, gx1 - 0.02, max(0.16, sill_h), z_f0 - 0.04, -0.06, clear)
            # Clean, restrained vertical mullions only where wide (>2.2 m)
            if archetype == 'cafe' and gw > 1.8:
                n_col = max(2, round(gw / 1.55))
                for c_i in range(1, n_col):
                    mx = gx0 + gw * c_i / n_col
                    slab(mesh, group + '_MullV', a, u, n, mx - 0.028, mx + 0.028, sill_h, z_f0, -0.10, 0.03, frame_s)
            elif archetype in ('wine', 'bookstore') and gw > 2.2:
                mx = (gx0 + gx1) * 0.5
                slab(mesh, group + '_MullV', a, u, n, mx - 0.03, mx + 0.03, sill_h, z_f0, -0.10, 0.03, trim)

        for mx in (d0, d1):
            slab(mesh, group + '_DoorJamb', a, u, n, mx - 0.045, mx + 0.045, 0.0, z_f0, -0.16, 0.04, trim)
        slab(mesh, group + '_DoorHead', a, u, n, d0, d1, z_door - 0.045, z_door + 0.045, -0.16, 0.04, trim)
        slab(mesh, group + '_DoorMeet', a, u, n, dm - 0.022, dm + 0.022, 0.14, z_door, -0.12, -0.04, trim)
        _glass_pane(mesh, group + '_DoorGlass', a, u, n, d0 + 0.04, d1 - 0.04, 0.14, z_f0 - 0.04, -0.10, clear)
    else:
        if sill_h > 0.18:
            slab(mesh, group + '_KneeWall', a, u, n, in0, in1, 0.0, sill_h, -0.14, 0.10, surround)
            slab(mesh, group + '_KneeCap', a, u, n, in0, in1, sill_h - 0.03, sill_h + 0.03, -0.16, 0.13, trim)
        else:
            slab(mesh, group + '_Plinth', a, u, n, in0, in1, 0.0, 0.16, -0.12, 0.08, surround)
        _glass_pane(mesh, group + '_WinGlass', a, u, n, in0 + 0.02, in1 - 0.02, max(0.16, sill_h), z_f0 - 0.04, -0.06, clear)
        if in_w > 3.2:
            mx = mid
            slab(mesh, group + '_VitrineMull', a, u, n, mx - 0.032, mx + 0.032, max(0.14, sill_h), z_f0, -0.10, 0.03, trim)


def _build_kfc_corner_portal(mesh, a, u, n, x0, x1, z_top, s):
    """Iconic NE corner KFC 肯德基 flagship portal (modern counter, backlit menu screens & timber slats — zero dead-end stairs!)."""
    mid = (x0 + x1) * 0.5
    depth = 2.72
    frame_s = s['ZhejiangCanopyFrame']
    stone = s['ZhejiangEntranceStone']
    warm = s['ZhejiangWarmStone']
    bronze = s['ZhejiangDoorBronze']
    clear = s['ZhejiangClearGlass']
    glow = s['ZhejiangInteriorGlow']
    portal_glow = s['ZhejiangPortalGlow']
    sign_s = s['ZhejiangSignGlow']
    cutout_s = s['ZhejiangLogoCutoutGlow']

    pil = 0.42
    in0, in1 = x0 + pil, x1 - pil
    in_w = in1 - in0
    slab(mesh, 'KFC_PierL', a, u, n, x0, in0, 0.0, z_top, -depth, 0.16, frame_s)
    slab(mesh, 'KFC_PierR', a, u, n, in1, x1, 0.0, z_top, -depth, 0.16, frame_s)
    slab(mesh, 'KFC_TopHeader', a, u, n, x0, x1, z_top - 0.36, z_top + 0.10, -depth, 0.22, frame_s)
    slab(mesh, 'KFC_CornerEyebrow', a, u, n, x0 - 0.25, x1 + 0.35, z_top + 0.02, z_top + 0.55, -0.10, 0.68, frame_s)

    bw = 0.14
    slab(mesh, 'KFC_OrangeFrameL', a, u, n, in0 - bw, in0 + 0.02, 0.12, z_top - 0.18, 0.12, 0.24, portal_glow)
    slab(mesh, 'KFC_OrangeFrameR', a, u, n, in1 - 0.02, in1 + bw, 0.12, z_top - 0.18, 0.12, 0.24, portal_glow)
    slab(mesh, 'KFC_OrangeFrameT', a, u, n, in0 - bw, in1 + bw, z_top - 0.32, z_top - 0.18, 0.12, 0.24, portal_glow)

    z_door_top = 2.55
    slab(mesh, 'KFC_SignBack', a, u, n, in0, in1, z_door_top, z_top - 0.30, -0.35, 0.12, frame_s)
    _sign_quad_fit(mesh, 'KFC_MainLightbox', a, u, n, mid, z_door_top + (z_top - 0.34 - z_door_top) * 0.64, in_w - 0.55, (z_top - 0.34 - z_door_top) * 0.62, 0.16, 'kfc_corner_lightbox', sign_s)
    _sign_quad_fit(mesh, 'KFC_CnCutout', a, u, n, mid, z_door_top + 0.36, in_w * 0.58, 0.56, 0.16, 'kfc_cn_cutout', cutout_s)

    for k in range(3):
        slab(mesh, 'KFC_Step', a, u, n, in0 - 0.15, in1 + 0.15, 0.0, 0.13 * (3 - k), -0.30, 0.30 + k * 0.34, stone)
    slab(mesh, 'KFC_Floor', a, u, n, in0, in1, 0.0, 0.38, -depth, 0.0, warm)
    slab(mesh, 'KFC_SideL', a, u, n, in0, in0 + 0.12, 0.36, z_door_top, -depth, -0.05, warm)
    slab(mesh, 'KFC_SideR', a, u, n, in1 - 0.12, in1, 0.36, z_door_top, -depth, -0.05, warm)
    slab(mesh, 'KFC_Ceiling', a, u, n, in0, in1, z_door_top - 0.06, z_door_top + 0.06, -depth, 0.08, warm)
    slab(mesh, 'KFC_BackWall', a, u, n, in0, in1, 0.36, z_door_top + 0.10, -depth, -depth + 0.14, warm)

    # Architectural warm vertical timber-bronze slats framing the back wall
    for k in range(10):
        rx = in0 + 0.22 + (in_w - 0.44) * k / 9.0
        slab(mesh, 'KFC_WallSlat', a, u, n, rx - 0.035, rx + 0.035, 0.38, z_door_top - 0.06, -depth + 0.14, -depth + 0.22, bronze)

    # Two refined architectural linear ceiling coves (avoids flat blinding fluorescent ceiling slab)
    for d_cove in (-0.85, -1.95):
        slab(mesh, 'KFC_CeilingBeam', a, u, n, in0 + 0.18, in1 - 0.18, z_door_top - 0.11, z_door_top - 0.06, d_cove - 0.18, d_cove + 0.18, frame_s)
        slab(mesh, 'KFC_CeilingLight', a, u, n, in0 + 0.28, in1 - 0.28, z_door_top - 0.125, z_door_top - 0.095, d_cove - 0.11, d_cove + 0.11, glow)

    # Modern flagship order & pickup counter (honest ground-floor F&B interior visible through clear glass)
    cw0, cw1 = in0 + 0.48, in1 - 0.48
    slab(mesh, 'KFC_CounterKick', a, u, n, cw0 + 0.06, cw1 - 0.06, 0.38, 0.48, -1.85, -1.30, frame_s)
    slab(mesh, 'KFC_CounterToeGlow', a, u, n, cw0 + 0.12, cw1 - 0.12, 0.41, 0.46, -1.31, -1.27, glow)
    slab(mesh, 'KFC_CounterBody', a, u, n, cw0, cw1, 0.48, 1.24, -1.92, -1.22, stone)
    slab(mesh, 'KFC_CounterTop', a, u, n, cw0 - 0.05, cw1 + 0.05, 1.24, 1.31, -1.98, -1.16, warm)
    # Subtle vertical brass flutes on counter front
    n_flutes = 9
    for k in range(n_flutes):
        fx = cw0 + 0.16 + (cw1 - cw0 - 0.32) * k / max(1, n_flutes - 1)
        slab(mesh, 'KFC_CounterFlute', a, u, n, fx - 0.022, fx + 0.022, 0.52, 1.22, -1.23, -1.19, bronze)

    # Recessed dark bezel menu-board bar on back wall with 3 clean warm backlit digital menu panels
    mb0, mb1 = in0 + 0.48, in1 - 0.48
    slab(mesh, 'KFC_MenuFrame', a, u, n, mb0, mb1, 1.74, 2.32, -depth + 0.18, -depth + 0.28, frame_s)
    mb_w = mb1 - mb0
    gap = 0.10
    pan_w = (mb_w - gap * 4.0) / 3.0
    for k in range(3):
        px0 = mb0 + gap + k * (pan_w + gap)
        px1 = px0 + pan_w
        slab(mesh, 'KFC_MenuScreen', a, u, n, px0, px1, 1.80, 2.26, -depth + 0.26, -depth + 0.30, glow)

    # Two sleek bronze pendant lamps suspended over the pickup counter (_cylinder takes center_xy, z0, z1, radius, slot, sides)
    for cx_p in (mid - 0.72, mid + 0.72):
        p_xy = a + u * cx_p - n * 1.56
        _cylinder(mesh, 'KFC_PendantCord', p_xy, 2.16, z_door_top - 0.06, 0.012, frame_s, 8)
        _cylinder(mesh, 'KFC_PendantShade', p_xy, 2.00, 2.18, 0.11, bronze, 14)
        _cylinder(mesh, 'KFC_PendantBulb', p_xy, 1.97, 2.02, 0.075, glow, 12)

    _glass_pane(mesh, 'KFC_DoorGlass', a, u, n, in0 + 0.06, in1 - 0.06, 0.38, z_door_top - 0.04, -0.26, clear)
    for mx in (in0 + 0.06, mid - 0.85, mid, mid + 0.85, in1 - 0.06):
        slab(mesh, 'KFC_DoorMullion', a, u, n, mx - 0.035, mx + 0.035, 0.38, z_door_top, -0.30, -0.20, frame_s)
    # Clean vertical bronze push handles mounted right on the central glass doors
    for hx in (mid - 0.12, mid + 0.12):
        slab(mesh, 'KFC_DoorHandle', a, u, n, hx - 0.018, hx + 0.018, 1.05, 1.62, -0.24, -0.17, bronze)


def _build_main_entrance_and_canopy(mesh, p, s):
    """Sculptural 9-panel folded-wave aluminum canopy, side trusses, white cutout sign, starry soffit,
    recessed marble vestibule, warm bronze doors & glowing champagne-stone hotel lobby."""
    fin = s['ZhejiangHotelFin']
    stone = s['ZhejiangEntranceStone']
    frame_s = s['ZhejiangCanopyFrame']
    under = s['ZhejiangCanopyUnder']
    bronze = s['ZhejiangDoorBronze']
    strip = s['ZhejiangTowerStripGlow']
    light = s['ZhejiangPortalGlow']
    clad = s['ZhejiangEntryCladding']
    clear = s['ZhejiangClearGlass']
    warm = s['ZhejiangWarmStone']
    glow = s['ZhejiangInteriorGlow']
    sign_s = s['ZhejiangSignGlow']
    cutout_s = s['ZhejiangLogoCutoutGlow']

    lo, hi = p['z_m']
    a, u, n, L = max(select_front(p, 90), key=lambda e: e[3])
    depth = 9.0
    back_d = -depth

    slab(mesh, 'ContinuousEntryHeader', a, u, n, -0.08, L + 0.08, lo, hi, -0.24, 0.08, frame_s)
    slab(mesh, 'EntryHeaderTopTrim', a, u, n, -0.10, L + 0.10, hi - 0.05, hi + 0.04, -0.26, 0.11, fin)
    slab(mesh, 'EntryHeaderBotTrim', a, u, n, -0.10, L + 0.10, lo - 0.03, lo + 0.04, -0.26, 0.11, fin)
    _sign_quad_fit(mesh, 'CanopyHotelCutoutSign', a, u, n, L * 0.50, (lo + hi) * 0.50, 3.60, 0.84, 0.135, 'canopy_hotel_cutout', cutout_s)

    slab(mesh, 'EntranceSoffit', a, u, n, 0.0, L, lo + 0.06, lo + 0.26, back_d, -0.14, under)
    for k in range(1, 5):
        dk = -depth * k / 5.0
        slab(mesh, 'SoffitTransverseRib', a, u, n, 0.08, L - 0.08, lo + 0.01, lo + 0.08, dk - 0.06, dk + 0.06, frame_s)
    for k in range(5):
        xk = L * (0.14 + 0.18 * k)
        slab(mesh, 'CanopyLinearLightBar', a, u, n, xk - 0.055, xk + 0.055, lo + 0.015, lo + 0.06, back_d + 0.65, -0.55, light)
    if _detailed():
        for j in range(13):
            dj = -0.55 - j * 0.60
            pts = [a + u * (L * k / 14.0) + n * dj + UP * (lo - 0.04 - 0.16 * math.sin(k * math.pi / 14.0)) for k in range(15)]
            tube(mesh, 'CatenaryCable', [(*v, 0.011) for v in pts], bronze, sides=6)
            for k, v in enumerate(pts):
                if (j + k) % 2 == 0 and 0 < k < 14:
                    tube(mesh, 'DoorCanopyFairyLight', [(*v, 0.024), (*(v - UP * 0.036), 0.024)], light, sides=6)

    slab(mesh, 'MetalWallBehindFoldedSheets', a, u, n, -0.18, L + 0.18, hi - 0.20, 22.64, back_d - 0.28, back_d - 0.06, clad)
    for z_m in (9.0, 12.2, 15.4, 18.6, 21.8):
        slab(mesh, 'BackdropJointH', a, u, n, -0.15, L + 0.15, z_m - 0.02, z_m + 0.02, back_d - 0.08, back_d - 0.03, frame_s)

    n_ribbons = 9
    rib_w = L / n_ribbons
    base_profile = [
        (0.00, hi - 0.02), (-1.45, hi + 0.56), (-3.15, hi + 1.58), (-4.85, hi + 3.05),
        (-6.25, hi + 4.95), (-7.35, hi + 7.25), (-8.12, hi + 9.85), (-8.58, hi + 12.60),
        (-8.78, hi + 14.80), (-8.86, 22.58),
    ]
    pleat_phase = [0.22, -0.12, 0.34, -0.06, 0.28, -0.15, 0.30, -0.08, 0.20]
    for j in range(n_ribbons):
        x_c = (j + 0.5) * rib_w
        half_w = rib_w * 0.455
        pleat = pleat_phase[j % len(pleat_phase)]
        verts = []
        ridge_pts = []
        for idx_p, (d_v, z_v) in enumerate(base_profile):
            env = math.sin(math.pi * idx_p / (len(base_profile) - 1))
            d_l = d_v + pleat * env * (1.0 if j % 2 == 0 else 0.45)
            d_r = d_v - pleat * env * (0.45 if j % 2 == 0 else 1.0)
            d_mid = max(d_l, d_r) + 0.16 * env
            for side, dd in ((-1.0, d_l), (1.0, d_r), (1.0, d_r - 0.16), (-1.0, d_l - 0.16)):
                verts.append(a + u * (x_c + side * half_w) + n * dd + UP * z_v)
            if 1 <= idx_p <= len(base_profile) - 2:
                ridge_pts.append(a + u * (x_c + (0.28 if j % 2 == 0 else -0.28) * half_w) + n * (d_mid + 0.03) + UP * z_v)
        mesh.add('FlaredSilverEntrySheet', verts, loft_faces(4, len(base_profile)), fin)
        if _detailed() and j in (1, 3, 5, 7) and len(ridge_pts) >= 2:
            tube(mesh, 'WaveRibbonLedAccent', [(*pt, 0.036) for pt in ridge_pts], strip, sides=6)

    for x in (0.12, L - 0.12):
        def joint(d_v, z_v):
            return a + u * x + n * d_v + UP * z_v
        mould(mesh, 'ExposedSideTrussBot', joint(0.0, lo + 0.22), joint(back_d, lo + 0.22), 0.18, 0.20, frame_s, u, 8)
        for j in range(3):
            d0 = -j * 3.0
            d1 = d0 - 3.0
            z0_t = hi + 0.08 + j * 1.38
            z1_t = hi + 0.08 + (j + 1) * 1.48
            mould(mesh, 'ExposedSideTrussChord', joint(d0, z0_t), joint(d1, z1_t), 0.18, 0.20, frame_s, u, 8)
            mould(mesh, 'ExposedSideTrussDiag', joint(d0, lo + 0.24), joint(d1, z1_t), 0.14, 0.16, frame_s, u, 8)
            mould(mesh, 'ExposedSideTrussPost', joint(d1, lo + 0.24), joint(d1, z1_t), 0.15, 0.16, frame_s, u, 8)

    lobby_d = 4.60
    for k in range(3):
        z_s = 0.15 * (3 - k)
        slab(mesh, 'PolishedEntryStep', a, u, n, -0.35, L + 0.35, 0.0, z_s, back_d + 0.02, back_d + 1.15 + k * 0.38, stone)
    for fx in (L * 0.18, L * 0.50, L * 0.82):
        slab(mesh, 'ForecourtFloorLight', a, u, n, fx - 0.85, fx + 0.85, 0.005, 0.028, back_d + 3.45, back_d + 3.57, glow)

    p_in0, p_in1 = 0.88, L - 0.88
    p_mid = (p_in0 + p_in1) * 0.5
    z_lintel = 4.42
    slab(mesh, 'PortalMarbleJambL', a, u, n, 0.0, p_in0, 0.44, 5.12, back_d - 0.80, back_d + 0.58, stone)
    slab(mesh, 'PortalMarbleJambR', a, u, n, p_in1, L, 0.44, 5.12, back_d - 0.80, back_d + 0.58, stone)
    slab(mesh, 'PortalMarbleLintel', a, u, n, 0.0, L, z_lintel, 5.12, back_d - 0.80, back_d + 0.62, stone)
    slab(mesh, 'VestibuleCheekL', a, u, n, p_in0, p_in0 + 0.10, 0.44, z_lintel, back_d - 0.72, back_d + 0.50, warm)
    slab(mesh, 'VestibuleCheekR', a, u, n, p_in1 - 0.10, p_in1, 0.44, z_lintel, back_d - 0.72, back_d + 0.50, warm)

    v_d = back_d + 0.14
    slab(mesh, 'BronzeVestibuleHeader', a, u, n, p_in0 + 0.08, p_in1 - 0.08, 3.82, z_lintel, v_d - 0.32, v_d + 0.08, bronze)
    slab(mesh, 'BronzeVestibuleSill', a, u, n, p_in0 + 0.08, p_in1 - 0.08, 0.44, 0.52, v_d - 0.30, v_d + 0.06, bronze)
    door_xs = [p_in0 + 0.10 + (p_in1 - p_in0 - 0.20) * j / 6.0 for j in range(7)]
    for idx_x, dx in enumerate(door_xs):
        w_stile = 0.14 if idx_x in (0, 2, 4, 6) else 0.065
        slab(mesh, 'WarmLobbyDoorFrame', a, u, n, dx - w_stile * 0.5, dx + w_stile * 0.5, 0.45, z_lintel, v_d - 0.24, v_d + 0.06, bronze)
    slab(mesh, 'GlazedDoorTransom', a, u, n, p_in0 + 0.10, p_in1 - 0.10, 3.08, 3.18, v_d - 0.18, v_d + 0.04, bronze)
    _glass_pane(mesh, 'LobbyVestibuleClearGlass', a, u, n, p_in0 + 0.10, p_in1 - 0.10, 0.50, 3.84, v_d - 0.06, clear)

    d_back = back_d - lobby_d
    slab(mesh, 'LobbyInteriorFloor', a, u, n, 0.0, L, 0.0, 0.45, d_back, back_d + 0.20, warm)
    slab(mesh, 'LobbyInteriorCeiling', a, u, n, 0.0, L, z_lintel - 0.10, z_lintel + 0.10, d_back, back_d + 0.15, warm)
    slab(mesh, 'LobbyInteriorBackWall', a, u, n, 0.0, L, 0.44, z_lintel, d_back, d_back + 0.16, warm)
    slab(mesh, 'LobbyInteriorWallL', a, u, n, 0.0, 0.18, 0.44, z_lintel, d_back, back_d, warm)
    slab(mesh, 'LobbyInteriorWallR', a, u, n, L - 0.18, L, 0.44, z_lintel, d_back, back_d, warm)
    for d_c in (back_d - 1.05, back_d - 2.55, back_d - 3.95):
        slab(mesh, 'LobbyCeilingCove', a, u, n, 0.45, L - 0.45, z_lintel - 0.16, z_lintel - 0.08, d_c - 0.22, d_c + 0.22, glow)
    _sign_quad(mesh, 'HotelLobbyScreen', a, u, n, 0.40, L - 0.40, 0.60, z_lintel - 0.24, d_back + 0.20, 'hotel_lobby_screen', sign_s)
    slab(mesh, 'LobbyConciergeBase', a, u, n, p_mid + 1.15, L - 0.75, 0.45, 1.48, d_back + 1.05, d_back + 1.85, stone)
    slab(mesh, 'LobbyConciergeTop', a, u, n, p_mid + 1.10, L - 0.70, 1.48, 1.56, d_back + 1.00, d_back + 1.90, warm)

    ax, ay = p['_anchor']
    cx, cy = -37.34 - ax, -261.78 - ay
    tube(mesh, 'RoundPolishedNorthPlinth', [(cx, cy, 0.0, 0.72), (cx, cy, 0.42, 0.68)], frame_s, sides=28)
    tube(mesh, 'RoundPolishedNorthPier', [(cx, cy, 0.40, 0.62), (cx, cy, 6.45, 0.60)], stone, sides=32)
    tube(mesh, 'RoundNorthPierCollar', [(cx, cy, 6.40, 0.68), (cx, cy, 6.72, 0.68)], fin, sides=28)
    tube(mesh, 'SilverPierSleeve', [(cx, cy, 6.68, 0.62), (cx, cy, 22.62, 0.62)], fin, sides=32)


def _build_luxury_hotel_side_facade(mesh, group, a, u, n, L, hi, s, has_vip_entrance=False, ground_length=None):
    """Sleek, minimalist, atmospheric 5-star hotel South/West podium colonnade with warm golden cornice wash & VIP entrance."""
    stone = s['ZhejiangEntranceStone']
    frame_s = s['ZhejiangCanopyFrame']
    under = s['ZhejiangCanopyUnder']
    bronze = s['ZhejiangDoorBronze']
    fin = s['ZhejiangHotelFin']
    lobby_g = s['ZhejiangLobbyGlass']
    shop_g = s['ZhejiangShopfront']
    clear = s['ZhejiangClearGlass']
    warm = s['ZhejiangWarmStone']
    glow = s['ZhejiangInteriorGlow']
    strip = s['ZhejiangTowerStripGlow']
    sign_s = s['ZhejiangSignGlow']

    z_split = 5.40
    base_L = ground_length if ground_length is not None else L
    slab(mesh, group + '_BasePlinth', a, u, n, 0.0, base_L, 0.0, 0.58, 0.0, 0.22, stone)
    slab(mesh, group + '_BaseTrim', a, u, n, 0.0, base_L, 0.58, 0.65, 0.0, 0.25, bronze)

    slab(mesh, group + '_MidCornice', a, u, n, 0.0, L, z_split - 0.14, z_split + 0.42, -0.02, 0.48, frame_s)
    slab(mesh, group + '_MidCorniceBronze', a, u, n, 0.0, L, z_split - 0.18, z_split - 0.12, 0.36, 0.50, bronze)
    slab(mesh, group + '_MidCorniceGlow', a, u, n, 0.40, L - 0.40, z_split - 0.18, z_split - 0.12, 0.14, 0.30, strip)

    slab(mesh, group + '_TopCornice', a, u, n, 0.0, L, hi - 0.52, hi + 0.06, -0.02, 0.54, frame_s)
    slab(mesh, group + '_TopCorniceGlow', a, u, n, 0.40, L - 0.40, hi - 0.56, hi - 0.50, 0.16, 0.34, strip)

    safe_start = 1.2
    safe_end = L - (10.5 if has_vip_entrance else 1.2)
    span = safe_end - safe_start
    n_bays = max(3, round(span / 7.8))
    bay_w = span / n_bays
    vip_idx = n_bays // 2 if has_vip_entrance else -1

    slab(mesh, group + '_EndPierL', a, u, n, 0.0, safe_start, 0.0, hi - 0.48, 0.0, 0.36, stone)
    if ground_length is None:
        slab(mesh, group + '_EndPierR', a, u, n, safe_end, L, 0.0, hi - 0.48, 0.0, 0.36, stone)
    else:
        slab(mesh, group + '_EndPierR', a, u, n, safe_end, base_L, 0.0, z_split, 0.0, 0.36, stone)
        slab(mesh, group + '_EndPierR', a, u, n, safe_end, L, z_split, hi - 0.48, 0.0, 0.36, stone)
    if has_vip_entrance:
        for fx in range(1, 5):
            px = safe_end + (L - safe_end) * fx / 5.0
            ground_px = safe_end + (base_L - safe_end) * fx / 5.0
            slab(mesh, group + '_EndFlute', a, u, n, ground_px - 0.06, ground_px + 0.06, 0.65, z_split, 0.34, 0.44, bronze)
            slab(mesh, group + '_EndFlute', a, u, n, px - 0.06, px + 0.06, z_split, hi - 0.54, 0.34, 0.44, bronze)

    for j in range(n_bays + 1):
        px = safe_start + j * bay_w
        slab(mesh, group + '_GrandPilaster', a, u, n, px - 0.42, px + 0.42, 0.0, hi - 0.48, 0.0, 0.42, frame_s)
        slab(mesh, group + '_PilasterBronze', a, u, n, px - 0.12, px + 0.12, 0.62, hi - 0.54, 0.40, 0.47, bronze)
        if j % 2 == 0:
            slab(mesh, group + '_PilasterGlow', a, u, n, px - 0.035, px + 0.035, z_split + 0.48, hi - 0.60, 0.46, 0.50, strip)

    for j in range(n_bays):
        bx0 = safe_start + j * bay_w + 0.42
        bx1 = safe_start + (j + 1) * bay_w - 0.42
        bw = bx1 - bx0
        bmid = (bx0 + bx1) * 0.5

        if j == vip_idx:
            slab(mesh, group + '_VipCanopy', a, u, n, bx0 - 0.45, bx1 + 0.45, 4.45, 5.05, -0.10, 2.25, frame_s)
            slab(mesh, group + '_VipCanopyBronze', a, u, n, bx0 - 0.48, bx1 + 0.48, 4.42, 4.52, 2.15, 2.30, bronze)
            slab(mesh, group + '_VipCanopyGlow', a, u, n, bx0 + 0.15, bx1 - 0.15, 4.40, 4.46, 0.35, 1.85, glow)
            for k in range(2):
                slab(mesh, group + '_VipStep', a, u, n, bx0, bx1, 0.0, 0.14 * (2 - k), 0.0, 0.45 + k * 0.38, stone)
            slab(mesh, group + '_VipBack', a, u, n, bx0, bx1, 0.28, 4.45, 0.02, 0.08, warm)
            slab(mesh, group + '_VipTopGlow', a, u, n, bx0 + 0.30, bx1 - 0.30, 4.10, 4.38, 0.08, 0.18, glow)
            _sign_quad(mesh, group + '_VipScreen', a, u, n, bx0 + 0.20, bx1 - 0.20, 0.50, 4.05, 0.10, 'hotel_lobby_screen', sign_s)
            _glass_pane(mesh, group + '_VipGlass', a, u, n, bx0 + 0.06, bx1 - 0.06, 0.28, 4.42, 0.26, clear)
            for mx in (bx0 + 0.08, bmid - 1.05, bmid, bmid + 1.05, bx1 - 0.08):
                slab(mesh, group + '_VipMull', a, u, n, mx - 0.045, mx + 0.045, 0.28, 4.45, 0.22, 0.32, bronze)
            _sign_quad_fit(mesh, group + '_VipSign', a, u, n, bmid, 4.76, 3.10, 0.56, 2.30, 'west_lobby_sign', sign_s)
        elif j % 3 == 0:
            slab(mesh, group + '_FeatureBack', a, u, n, bx0, bx1, 0.65, z_split - 0.16, 0.02, 0.10, under)
            n_lv = max(6, round(bw / 0.42))
            for k in range(n_lv):
                lx = bx0 + bw * (k + 0.5) / n_lv
                slab(mesh, group + '_VertFin', a, u, n, lx - 0.055, lx + 0.055, 0.65, z_split - 0.16, 0.10, 0.26, frame_s if k % 2 == 0 else bronze)
            slab(mesh, group + '_BasePlanter', a, u, n, bx0 + 0.15, bx1 - 0.15, 0.0, 0.68, 0.20, 0.58, stone)
            slab(mesh, group + '_BasePlanterCap', a, u, n, bx0 + 0.12, bx1 - 0.12, 0.68, 0.74, 0.18, 0.60, bronze)
        else:
            slab(mesh, group + '_LoungeGlass', a, u, n, bx0, bx1, 0.65, z_split - 0.16, 0.02, 0.09, shop_g)
            slab(mesh, group + '_LoungeHeaderGlow', a, u, n, bx0 + 0.25, bx1 - 0.25, z_split - 0.42, z_split - 0.26, 0.09, 0.13, glow)
            for f in (0.333, 0.667):
                mx = bx0 + bw * f
                slab(mesh, group + '_LoungeMull', a, u, n, mx - 0.04, mx + 0.04, 0.65, z_split - 0.16, 0.08, 0.18, bronze)
            slab(mesh, group + '_LoungeTransom', a, u, n, bx0, bx1, 3.45, 3.55, 0.08, 0.18, bronze)

        slab(mesh, group + '_UpperCurtain', a, u, n, bx0, bx1, z_split + 0.42, hi - 0.54, 0.02, 0.09, lobby_g)
        slab(mesh, group + '_UpperSpandrel', a, u, n, bx0, bx1, 9.05, 9.65, 0.08, 0.20, frame_s)
        slab(mesh, group + '_UpperSpandrelTrim', a, u, n, bx0, bx1, 9.00, 9.06, 0.14, 0.24, bronze)
        for f in (0.25, 0.50, 0.75):
            mx = bx0 + bw * f
            slab(mesh, group + '_UpperFin', a, u, n, mx - 0.04, mx + 0.04, z_split + 0.42, hi - 0.54, 0.08, 0.22, fin if f == 0.50 else frame_s)


def _build_street_podium(mesh, p, s):
    fin = s['ZhejiangHotelFin']
    stone = s['ZhejiangEntranceStone']
    frame_s = s['ZhejiangCanopyFrame']
    under = s['ZhejiangCanopyUnder']
    bronze = s['ZhejiangDoorBronze']
    clad = s['ZhejiangEntryCladding']
    lobby_g = s['ZhejiangLobbyGlass']
    clear = s['ZhejiangClearGlass']
    warm = s['ZhejiangWarmStone']
    glow = s['ZhejiangInteriorGlow']
    strip = s['ZhejiangTowerStripGlow']
    sign_s = s['ZhejiangSignGlow']

    lo, hi = p['z_m']
    z_split = 5.40

    upper_part = dict(p, z_m=[z_split, hi], slices=[dict(z=[z_split, hi], pieces=sl['pieces']) for sl in p['slices']])
    solid(mesh, upper_part, clad, (frame_s, frame_s))

    open_edge_indices = {1, 2, 4, 5, 6, 7}
    upper_edges = list(wall_edges(p['outline']))
    ground_outline = [p['ground_corner_xy'].get(str(i), xy) for i, xy in enumerate(p['outline'])]
    ground_xy = dict(zip(map(tuple, p['outline']), ground_outline))
    for piece in p['slices'][0]['pieces']:
        rings = piece['rings']
        flat = [v for r in rings for v in r]
        pts_bot = [(*ground_xy.get(tuple(xy), xy), 0.0) for xy in flat]
        cap_fs = [tuple(reversed(t)) for t in piece['triangles']]
        mesh.add('street_podium_floor', pts_bot, cap_fs, [stone] * len(cap_fs))

    edges = list(wall_edges(ground_outline))
    for idx, (a, u, n, L) in enumerate(edges):
        if idx not in open_edge_indices:
            b = a + u * L
            w_pts = [(a.x, a.y, 0.0), (b.x, b.y, 0.0), (b.x, b.y, z_split), (a.x, a.y, z_split)]
            fi = len(mesh.faces)
            mesh.uv_faces[fi] = [(0.0, 0.0), (L, 0.0), (L, z_split), (0.0, z_split)]
            mesh.add(f'street_podium_solid_e{idx}', w_pts, [(0, 1, 2, 3)], [stone if idx == 3 else frame_s])

    # Mid-level shop cornice ONLY on edges clear of the main entrance canopy (prevents clashing into canopy side truss!)
    for idx_c in (4, 5, 6, 7):
        ca, cu, cn, cL = edges[idx_c]
        slab(mesh, f'PodiumShopCornice_e{idx_c}', ca, cu, cn, 0.0, cL, 5.38, 5.82, -0.02, 0.24, frame_s)
    belt(mesh, p, hi - 0.36, 0.42, 0.28, frame_s, 'PodiumParapetCap')
    belt(mesh, p, hi + 0.02, 0.08, 0.30, fin, 'PodiumParapetFlashing')

    # Edge [1]: South flank of hotel forecourt (L = 24.99 m; main canopy starts at s = 15.96 m!)
    # Keep ALL storefronts strictly east of s = 15.20 m so NOTHING clashes with the canopy or its side truss!
    a, u, n, L = upper_edges[1]
    # Join the shortened east plinth to the original silk storefront. The garage
    # door, driving axis and its junction with the measured canopy remain fixed.
    tip = edges[1][0]
    axis = a + u * 6.50 - tip
    tip_L = axis.length
    axis.normalize()
    tip_n = Vector((axis.y, -axis.x, 0))
    mesh.add('street_podium_floor', [tip, a + u * 6.50, a + u * L], [(2, 1, 0)], stone)
    slab(mesh, 'PodiumShopCornice_e1', tip, axis, tip_n, 0.0, tip_L, 5.38, 5.82, -0.02, 0.24, frame_s)
    slab(mesh, 'PodiumShopCornice_e1', a, u, n, 6.50, 15.35, 5.38, 5.82, -0.02, 0.24, frame_s)
    slab(mesh, 'SECornerSolidGranite', tip, axis, tip_n, 0.0, tip_L, 0.0, z_split, -0.45, 0.08, stone)
    for rx in (1.4, 2.8, 4.2, 5.6):
        px = rx * tip_L / 6.50
        slab(mesh, 'SECornerGraniteReveal', tip, axis, tip_n, px - 0.04, px + 0.04, 0.15, z_split - 0.15, 0.06, 0.14, bronze)
    _minimalist_shop(mesh, 'ForecourtSilk', a, u, n, 6.50, 15.20, z_split, 1.25, 'silk', s, door_side='center')
    # Solid polished granite garage portal wall completely under the canopy (s = 15.20 .. L), flush to avoid side truss clash
    g0, g1 = 15.20, L
    gi0, gi1 = 17.50, 22.50
    z_gtop = 3.55
    slab(mesh, 'GarageWallL', a, u, n, g0, gi0, 0.0, z_split, -3.10, 0.06, stone)
    slab(mesh, 'GarageWallR', a, u, n, gi1, g1, 0.0, z_split, -3.10, 0.06, stone)
    slab(mesh, 'GarageHeader', a, u, n, g0, g1, z_gtop, z_split, -3.10, 0.06, stone)
    slab(mesh, 'GarageTunnelBack', a, u, n, gi0, gi1, 0.0, z_gtop, -3.10, -2.95, frame_s)
    slab(mesh, 'GarageTunnelSideL', a, u, n, gi0, gi0 + 0.12, 0.0, z_gtop, -3.05, 0.0, clad)
    slab(mesh, 'GarageTunnelSideR', a, u, n, gi1 - 0.12, gi1, 0.0, z_gtop, -3.05, 0.0, clad)
    slab(mesh, 'GarageTunnelCurbL', a, u, n, gi0 + 0.10, gi0 + 0.34, 0.0, 0.24, -3.05, 0.04, stone)
    slab(mesh, 'GarageTunnelCurbR', a, u, n, gi1 - 0.34, gi1 - 0.10, 0.0, 0.24, -3.05, 0.04, stone)
    slab(mesh, 'GarageTunnelFloor', a, u, n, gi0, gi1, 0.0, 0.08, -3.10, 0.04, frame_s)
    slab(mesh, 'GarageTunnelCeil', a, u, n, gi0, gi1, z_gtop - 0.10, z_gtop + 0.05, -3.10, 0.04, frame_s)
    for d_gl in (-0.95, -2.25):
        slab(mesh, 'GarageTunnelLight', a, u, n, gi0 + 0.45, gi1 - 0.45, z_gtop - 0.14, z_gtop - 0.08, d_gl - 0.14, d_gl + 0.14, glow)
    # Compact parking sign cleanly centered between garage lintel (3.55 m) and canopy fairy lights (4.90 m)
    _sign_quad_fit(mesh, 'GarageParkingSign', a, u, n, (gi0 + gi1) * 0.5, 4.08, 1.35, 0.48, 0.09, 'parking_sign', sign_s)

    # Edge [4]: North flank of forecourt — Minimalist ZARA Flagship
    a, u, n, L = edges[4]
    slab(mesh, 'ZaraForecourtReturnL', a, u, n, 0.0, 1.40, 0.0, z_split, -2.60, 0.12, stone)
    slab(mesh, 'ZaraForecourtReturnR', a, u, n, L - 0.90, L, 0.0, z_split, -2.60, 0.12, frame_s)
    z_span = (L - 0.90) - 1.40
    for j in range(4):
        bx0 = 1.40 + z_span * j / 4.0
        bx1 = 1.40 + z_span * (j + 1) / 4.0
        arch = 'zara_a' if j == 0 else ('zara_b' if j == 2 else 'zara_open')
        _minimalist_shop(mesh, f'ZaraForecourt_{j}', a, u, n, bx0, bx1, z_split, 2.60, arch, s, door_side='center' if j == 1 else 'none')

    # Edge [5]: East Yan'an Road ZARA flagship
    a, u, n, L = edges[5]
    slab(mesh, 'ZaraEastReturnL', a, u, n, 0.0, 0.38, 0.0, z_split, -2.60, 0.12, frame_s)
    slab(mesh, 'ZaraEastReturnR', a, u, n, L - 0.38, L, 0.0, z_split, -2.60, 0.12, frame_s)
    _minimalist_shop(mesh, 'ZaraEastFlagship', a, u, n, 0.38, L - 0.38, z_split, 2.60, 'zara_a', s, door_side='center')

    # Edge [6]: Iconic NE Corner — Clean Corner Pier + Minimalist ZARA + KFC Corner Portal
    a, u, n, L = edges[6]
    kfc_split = 4.05
    slab(mesh, 'ZaraCornerJoinPier', a, u, n, 0.0, 0.55, 0.0, z_split, -2.60, 0.14, frame_s)
    _minimalist_shop(mesh, 'ZaraCornerBay', a, u, n, 0.55, kfc_split, z_split, 1.95, 'zara_b', s, door_side='none')
    _build_kfc_corner_portal(mesh, a, u, n, kfc_split, L - 0.30, z_split, s)
    slab(mesh, 'NECornerClosurePier', a, u, n, L - 0.30, L, 0.0, z_split, -2.60, 0.16, frame_s)

    # Edge [7]: North Facade along Guoda Road — 8 QUIET-LUXURY MINIMALIST ARCHITECTURAL BAYS!
    # Keep corner return shallow (-0.45 m) and start first Guoda shop at x=2.25 m (depth 2.35 m) so ZERO geometry
    # intrudes into the acute-angle NE KFC corner portal behind Edge [6].
    a, u, n, L = edges[7]
    slab(mesh, 'GuodaCornerReturnL', a, u, n, 0.0, 2.25, 0.0, z_split, -0.45, 0.16, frame_s)
    _sign_quad_fit(mesh, 'ZhechenWineVertSign', a, u, n, 1.12, 3.15, 0.96, 2.15, 0.20, 'zhechen_wine_sign', sign_s)
    slab(mesh, 'GuodaCornerEyebrow', a, u, n, 0.0, 14.5, z_split + 0.02, z_split + 0.55, -0.10, 0.55, frame_s)
    slab(mesh, 'GuodaParapetGlow', a, u, n, 0.60, L - 0.60, hi - 0.42, hi - 0.36, 0.14, 0.28, strip)

    guoda_lineup = [
        (5.4,  'GuodaWineSalon',    'wine',      'center'),
        (6.6,  'GuodaTeaSalon',     'tea',       'right'),
        (8.8,  'GuodaHotelCafe',    'cafe',      'left'),
        (9.4,  'GuodaLawson',       'lawson',    'right'),
        (8.6,  'GuodaSilkGallery',  'silk',      'center'),
        (9.2,  'GuodaPatisserie',   'bakery',    'left'),
        (9.8,  'GuodaBanquetHall',  'banquet',   'center'),
        (8.6,  'GuodaBookDesign',   'bookstore', 'right'),
    ]
    cur_x = 2.25
    end_limit = L - 1.50
    for bw, gname, arch, d_side in guoda_lineup:
        if cur_x + bw > end_limit - 3.5:
            break
        shop_d = 2.35 if gname == 'GuodaWineSalon' else 2.55
        _minimalist_shop(mesh, gname, a, u, n, cur_x, cur_x + bw, z_split, shop_d, arch, s, door_side=d_side)
        cur_x += bw

    if cur_x < L:
        slab(mesh, 'GuodaWestEndWall', a, u, n, cur_x, L, 0.0, z_split, -0.45, 0.14, stone)
        rem_w = L - cur_x - 1.20
        if rem_w > 2.0:
            slab(mesh, 'GuodaWestBack', a, u, n, cur_x + 0.35, L - 0.85, 0.85, 4.65, 0.12, 0.16, under)
            n_fin = max(6, round(rem_w / 0.36))
            for k in range(n_fin):
                fx = cur_x + 0.45 + (rem_w - 0.20) * k / max(1, n_fin - 1)
                slab(mesh, 'GuodaWestFin', a, u, n, fx - 0.045, fx + 0.045, 0.85, 4.65, 0.16, 0.30, frame_s if k % 2 == 0 else bronze)
            slab(mesh, 'GuodaWestPlanter', a, u, n, cur_x + 0.30, L - 0.80, 0.0, 0.72, 0.14, 0.48, stone)

    # Luxury Hotel South & West Podium Facades
    _build_luxury_hotel_side_facade(mesh, 'SouthHotelFacade', *upper_edges[0], hi, s, has_vip_entrance=True, ground_length=edges[0][3])
    _build_luxury_hotel_side_facade(mesh, 'WestHotelFacade',  *edges[8], hi, s, has_vip_entrance=False)

    # Upper podium (2F-3F) on Forecourt, East & Guoda Rd
    if _detailed():
        for idx in (1, 4, 5, 6, 7):
            a, u, n, L = upper_edges[idx]
            if L < 3.5:
                continue
            if idx in (5, 6):
                slab(mesh, f'CornerDarkUpper_e{idx}', a, u, n, 0.0, L, 5.80, hi - 0.36, 0.01, 0.14, frame_s)
                slab(mesh, f'Corner2FRibbonGlass_e{idx}', a, u, n, 0.40, L - 0.40, 6.25, 8.25, 0.12, 0.18, lobby_g)
                frame(mesh, f'Corner2FRibbonFrm_e{idx}', a, u, n, 0.40, L - 0.40, 6.25, 8.25, 0.22, bronze, 0.07, 0.11, 8)
                slab(mesh, f'Corner3FRibbonGlass_e{idx}', a, u, n, 0.40, L - 0.40, 9.65, 11.75, 0.12, 0.18, lobby_g)
                frame(mesh, f'Corner3FRibbonFrm_e{idx}', a, u, n, 0.40, L - 0.40, 9.65, 11.75, 0.22, fin, 0.07, 0.11, 8)
                continue

            start_u = 0.0
            end_u = 15.20 if idx == 1 else L
            if idx == 7:
                slab(mesh, 'GuodaCornerDarkUpper', a, u, n, 0.0, 14.5, 5.80, hi - 0.36, 0.01, 0.14, frame_s)
                slab(mesh, 'Guoda2FGlowStripBack', a, u, n, 0.55, 13.8, 6.18, 8.18, 0.13, 0.17, warm)
                slab(mesh, 'Guoda2FGlowStripCove', a, u, n, 0.65, 13.7, 7.92, 8.12, 0.16, 0.21, glow)
                _glass_pane(mesh, 'Guoda2FGlowStripGlass', a, u, n, 0.55, 13.8, 6.18, 8.18, 0.23, clear)
                for mx in range(1, 6):
                    xm = 0.55 + 13.25 * mx / 6.0
                    slab(mesh, 'Guoda2FGlowMull', a, u, n, xm - 0.04, xm + 0.04, 6.18, 8.18, 0.18, 0.26, frame_s)
                frame(mesh, 'Guoda2FGlowFrm', a, u, n, 0.55, 13.8, 6.18, 8.18, 0.26, frame_s, 0.08, 0.12, 8)
                slab(mesh, 'Guoda3FCornerWin', a, u, n, 0.55, 13.8, 9.65, 11.75, 0.12, 0.18, lobby_g)
                frame(mesh, 'Guoda3FCornerFrm', a, u, n, 0.55, 13.8, 9.65, 11.75, 0.22, fin, 0.07, 0.11, 8)
                start_u = 14.5

            rem_L = end_u - start_u
            if rem_L < 3.5:
                continue
            bays = max(1, round(rem_L / 3.80))
            pitch = rem_L / bays
            for z_joint in (7.60, 9.45, 11.35):
                slab(mesh, f'PodiumCladJointH_e{idx}', a, u, n, start_u, end_u, z_joint - 0.03, z_joint + 0.03, 0.01, 0.055, frame_s)
            for j in range(bays):
                x0 = start_u + j * pitch
                x1 = start_u + (j + 1) * pitch
                slab(mesh, f'PodiumCladJointV_e{idx}', a, u, n, x0 - 0.03, x0 + 0.03, 5.82, hi - 0.36, 0.01, 0.055, frame_s)
                for wz0, wz1 in ((6.25, 8.35), (9.65, 11.75)):
                    slab(mesh, f'PodiumUpperWin_e{idx}', a, u, n, x0 + 0.28, x1 - 0.28, wz0, wz1, 0.015, 0.065, lobby_g)
                    frame(mesh, f'PodiumUpperFrm_e{idx}', a, u, n, x0 + 0.28, x1 - 0.28, wz0, wz1, 0.095, frame_s, 0.075, 0.11, 8)
                    xm = (x0 + x1) * 0.5
                    slab(mesh, f'PodiumUpperMidMull_e{idx}', a, u, n, xm - 0.03, xm + 0.03, wz0, wz1, 0.06, 0.10, frame_s)

    if _detailed():
        mech_ring = [(-34.0, -14.0), (-15.0, -14.0), (-15.0, 9.0), (-34.0, 9.0)]
        polygon(mesh, 'PodiumWestMechScreen', mech_ring, hi, hi + 1.85, frame_s)
        mech_cap = [(-33.6, -13.6), (-15.4, -13.6), (-15.4, 8.6), (-33.6, 8.6)]
        polygon(mesh, 'PodiumWestMechCap', mech_cap, hi + 1.85, hi + 2.02, under)


def _build_curved_crown_sign(mesh, p, s, z_roof):
    """Place the 5 glowing white cutout characters '浙 江 大 酒 店' on a completely level horizontal arc."""
    cutout_s = s['ZhejiangLogoCutoutGlow']
    pts = p['outline']
    chain_idx = [9, 10, 11, 12]
    segs = []
    cum = [0.0]
    for i0, i1 in zip(chain_idx, chain_idx[1:]):
        a = Vector((pts[i0][0], pts[i0][1], 0.0))
        b = Vector((pts[i1][0], pts[i1][1], 0.0))
        d = b - a
        L = d.length
        u = d / L
        n = Vector((u.y, -u.x, 0.0))
        segs.append((a, u, n, L, cum[-1]))
        cum.append(cum[-1] + L)
    total_L = cum[-1]

    char_size = 3.55
    z_mid = z_roof - 2.25
    for idx in range(5):
        s_mid = total_L * (0.10 + 0.20 * idx)
        for a, u, n, L, s0 in segs:
            if s0 <= s_mid <= s0 + L + 1e-4:
                local_t = s_mid - s0
                _sign_quad_fit(
                    mesh, f'TowerCrownChar_{idx}', a, u, n,
                    local_t, z_mid,
                    char_size, char_size,
                    0.52, f'crown_char_{idx}', cutout_s,
                )
                break


def build_zhejiang_grand_hotel(mesh, p, s):
    glass = s['ZhejiangHotelGlass']
    end = s['ZhejiangHotelEnd']
    fin = s['ZhejiangHotelFin']
    stone = s['ZhejiangEntranceStone']
    frame_s = s['ZhejiangCanopyFrame']
    under = s['ZhejiangCanopyUnder']
    strip = s['ZhejiangTowerStripGlow']
    lobby_g = s['ZhejiangLobbyGlass']

    pid = p['id']
    lo, hi = p['z_m']

    if pid == 'east_foyer_canopy':
        _build_main_entrance_and_canopy(mesh, p, s)
        return

    if pid == 'street_podium':
        _build_street_podium(mesh, p, s)
        return

    if pid == 'curved_lobby_glass':
        solid(mesh, p, lobby_g, (under, frame_s))
        ribbed_edges(mesh, p, frame_s, 2.15, 4.15, 0.11, 0.072)
        belt(mesh, p, lo, 0.34, 0.20, frame_s, 'LobbyBottomCollar')
        belt(mesh, p, hi - 0.36, 0.40, 0.24, fin, 'LobbyTopTransfer')
        belt(mesh, p, hi - 0.44, 0.10, 0.26, strip, 'LobbyTopHaloGlow')
        tube(mesh, 'NorthOverhangPlinth', [(26.4, -4.6, 0.0, 0.66), (26.4, -4.6, 0.42, 0.62)], frame_s, sides=24)
        tube(mesh, 'NorthOverhangPier', [(26.4, -4.6, 0.40, 0.56), (26.4, -4.6, 6.54, 0.56)], stone, sides=24)
        return

    if pid in ('curved_sector_guest_tower', 'narrow_crown'):
        # Clean, crisp, 100% LEVEL horizontal stepped skyscraper roof (replaces noisy warped survey top_edge_xyz!).
        # Matches real photos (lm_zj-hotel_above_2016.jpg & lm_zj-hotel_front-original_undated.jpg):
        #   - West rear wing (x < 5.482):  level flat roof at 84.0 m (+1.4 m inset parapet crown)
        #   - Mid transition (x < 7.702):  level flat roof at 87.6 m (+1.6 m inset parapet crown)
        #   - Main curved tower (x >= 7.702): completely level flat roof at 91.2 m (+2.2 m inset mechanical crown)
        Z_WEST, Z_MID, Z_MAIN = 84.0, 87.6, 91.2
        X_STEP_1, X_STEP_2 = 5.482, 7.702

        def tier_roof_z(cx_local):
            if cx_local < X_STEP_1:
                return Z_WEST
            if cx_local < X_STEP_2:
                return Z_MID
            return Z_MAIN

        def crown_add_z(cx_local):
            if cx_local < X_STEP_1:
                return 1.4
            if cx_local < X_STEP_2:
                return 1.6
            return 2.2

        mat = glass if pid == 'curved_sector_guest_tower' else end
        cap_mats = (frame_s, frame_s)
        # One grid for the whole tower wall. 3.39 m is two of the glass material's panes (MullionSpacingU 1.695)
        # and 3.58 its MullionSpacingV; nineteen floors bring all three roof tiers onto a floor line.
        grid = FacadeGrid(p['outline'], 3.39, lo, (Z_MAIN - lo) / 19, uv_floor=3.58) if pid == 'curved_sector_guest_tower' else None

        for row in p['slices']:
            for piece in row['pieces']:
                pts = piece['rings'][0]
                cx = sum(x for x, y in pts) / len(pts)
                z_tier = tier_roof_z(cx)
                if pid == 'narrow_crown':
                    z_bot = z_tier - 0.15
                    z_top = z_tier + crown_add_z(cx)
                else:
                    z_bot = lo
                    z_top = z_tier
                solid(mesh, dict(p, z_m=[z_bot, z_top], slices=[dict(z=[z_bot, z_top], pieces=[piece])]), mat, cap_mats, grid=grid)

        if pid == 'narrow_crown':
            # Clean horizontal metal coping rim capping each recessed crown tier
            for a, u, n, L in wall_edges(p['outline']):
                cuts = [0.0, L]
                if abs(u.x) > 0.001:
                    for x_cut in (X_STEP_1, X_STEP_2):
                        d_hit = (x_cut - a.x) / u.x
                        if 0.002 < d_hit < L - 0.002:
                            cuts.append(d_hit)
                cuts.sort()
                for s0, s1 in zip(cuts, cuts[1:]):
                    if s1 - s0 < 0.10:
                        continue
                    xm = (a + u * ((s0 + s1) * 0.5)).x
                    zt = tier_roof_z(xm) + crown_add_z(xm)
                    slab(mesh, 'CrownTopCoping', a, u, n, s0, s1, zt - 0.24, zt + 0.06, -0.10, 0.16, fin)
            return

        if pid == 'curved_sector_guest_tower':
            belt(mesh, p, lo - 0.46, 0.54, 0.28, fin, 'TowerBaseTransfer')
            belt(mesh, p, lo - 0.66, 0.22, 0.18, under, 'TowerTransferSoffit')

            edges_split = []
            for a, u, n, L in wall_edges(p['outline']):
                cuts = [0.0, L]
                if abs(u.x) > 0.001:
                    for x_cut in (X_STEP_1, X_STEP_2):
                        distance = (x_cut - a.x) / u.x
                        if 0.002 < distance < L - 0.002:
                            cuts.append(distance)
                cuts.sort()
                edges_split.extend((a + u * start, u, n, stop - start) for start, stop in zip(cuts, cuts[1:]))

            for a, u, n, L in edges_split:
                if L < 0.08:
                    continue
                mid_x = (a + u * (L * 0.5)).x
                z_top = tier_roof_z(mid_x)
                # Crisp horizontal parapet cap at exact flat tier roof height
                slab(mesh, 'TowerTopParapet', a, u, n, 0.0, L, z_top - 0.42, z_top + 0.08, -0.06, 0.26, fin)
                for z in grid.floors(z_top - 0.55):
                    slab(mesh, 'CurvedFloorBand', a, u, n, 0.0, L, z - 0.16, z + 0.11, 0.02, 0.17, fin)
                    if _detailed():
                        for dz in (-0.20, 0.14):
                            f0 = a + n * 0.18 + UP * (z + dz)
                            f1 = a + u * L + n * 0.18 + UP * (z + dz)
                            mould(mesh, 'PressurePlate', f0, f1, 0.055, 0.10, frame_s if dz < 0 else fin, n, 10)

            # A rib on every bay line (every other one in the massing pass)
            for at, n in grid.lines(every=1.0 if _detailed() else 2.0):
                pos = at + n * 0.16
                mould(mesh, 'EmphasizedVerticalRib', pos + UP * lo, pos + UP * tier_roof_z(at.x), 0.20, 0.34, fin, n, 12)

            # Warm LED strips across the curved east front. The survey found them about half a bay apart, so
            # they go on every half-bay line between the first and last surveyed one: on the nose of a rib where
            # there is one, and on a slimmer carrier fin in between, so that none of them hangs in the air.
            where = [grid.nearest(d['local_xy'][0] - p['_anchor'][0], d['local_xy'][1] - p['_anchor'][1], every=0.5) for d in p['light_strips']]
            for k, (at, n) in enumerate(grid.lines(every=0.5, start=min(where), stop=max(where))):
                if (min(where) + k * 0.5) % 1.0 > 0.25 and _detailed():
                    mould(mesh, 'LightStripCarrier', at + n * 0.155 + UP * lo, at + n * 0.155 + UP * tier_roof_z(at.x), 0.14, 0.31, fin, n, 10)
                for low_z, high_z in ((23.60, 84.80), (86.20, Z_MAIN - 0.55)):
                    mould(mesh, 'GuestroomWarmRib', at + n * 0.35 + UP * low_z, at + n * 0.35 + UP * high_z, 0.14, 0.08, strip, n, 10)

            _build_curved_crown_sign(mesh, p, s, Z_MAIN)
        return

    if pid == 'diagonal_end_spine':
        solid(mesh, p, end, (frame_s, frame_s))
        belt(mesh, p, 13.45, 0.42, 0.18, fin, 'SpinePodiumCollar')
        belt(mesh, p, 22.45, 0.38, 0.16, fin, 'SpineTowerCollar')
        if _detailed():
            for i in range(1, math.ceil((hi - lo) / 3.58)):
                z_b = lo + 3.58 * i
                if z_b + 0.15 < hi - 4.8:
                    belt(mesh, p, z_b, 0.11, 0.08, frame_s)
        belt(mesh, p, hi - 0.64, 0.42, 0.12, frame_s)
        # evenly around the whole circle; spacing them edge by edge used to leave one out
        for at, n in FacadeGrid(p['outline'], 0.58, hi - 4.5, 1.0, corner_deg=60.0).lines():
            mould(mesh, 'ExtrudedFacadeFin', at + n * 0.0475 + UP * (hi - 4.5), at + n * 0.0475 + UP * (hi - 0.44), 0.065, 0.095, strip, n, 12)
        if _detailed():
            cx = sum(pt[0] for pt in p['outline']) / len(p['outline'])
            cy = sum(pt[1] for pt in p['outline']) / len(p['outline'])
            for dx, h_ant in ((-0.48, 5.20), (0.48, 4.10)):
                tube(mesh, 'RoofAntenna', [
                    (cx + dx, cy, hi, 0.11),
                    (cx + dx, cy, hi + h_ant * 0.65, 0.06),
                    (cx + dx, cy, hi + h_ant, 0.025),
                ], fin, sides=10)
            for z_bar in (hi + 1.4, hi + 2.8):
                mould(mesh, 'RoofAntennaCrossbar', Vector((cx - 0.48, cy, z_bar)), Vector((cx + 0.48, cy, z_bar)), 0.04, 0.04, fin, Vector((0, 1, 0)), 6)
        return

    solid(mesh, p, fin)
