"""Photo-matched Hangzhou Center (lm_hangzhou_center) — Complete Architectural & Ground-Floor Rework.

Engineered for first-person street-level inspection (0-8m), dramatic look-up cantilever views (8-50m),
and skyline/cross-street views (0-130m) in both daylight and converged rain_night:

1. Crystal-Clear Unobstructed Glass & Zero Slice-Cap Intrusion:
   - Eliminates the legacy horizontal slice caps (z=3.35m / z=8.50m) that previously sliced through the
     West Main Lobby Glass Box and 1F storefronts, and removes the solid walls that previously blocked
     the protruding L3 Dining Box and L3 North Dining Ribbon.
   - All storefront, lobby, dining, hotel, and balustrade glass uses single-sheet clear glazing
     (CenterFritGlass, Roughness=0.045) with zero double-box Lumen noise.

2. Street-Level Flagship Storefronts (Guoda & Hangzhou Theatre Quality, Verified Real Tenants):
   - West Main Glass Atrium (z=0..11.2m, 7.6m total transparent depth): 4 limestone columns, recessed 2F
     glass-balustrade mezzanine with warm cove, twin diagonal escalators visible through glass, fluted
     travertine feature wall, coffered warm-lit ceiling, automatic sliding glass doors & HC cutout.
   - NW North Wing 1F: MITHRIDATE (obsidian & brass luxury salon with arched alcoves, garment rails,
     marble table) + % ARABICA (Kyoto minimalist white-stone & oak espresso bar with glowing ceiling).
   - NW South Wing 1F: FUJIFILM X-SPACE (verified L104 gallery with exhibition lightboxes & camera bar)
     + M Stand MARKET (architectural concrete/steel coffee concept with pendants & backlit shelves),
     safely stopped 2.35m short of the acute SW corner so ZERO geometry clips into the Metro A arcade.
   - NW 2F Blue Band: Seamless royal-sapphire architectural curtain wall (plaza_blue_banner + matching
     plaza_blue_clean, zero cartoon stripes) aligned to 1F/L2/L3 mullions.
   - SE Corner Vivienne Westwood double-height gilded salon + East Zhongshan N Rd & North Huancheng N Rd
     real Hangzhou Center boutiques (ENG CONCEPT STATION, PARCOIN, AZABUYA 麻布屋, 裕莲茶楼 YULIAN TEA).

3. Luxury Recessed Metro A Arcade Fit-Out (Eliminates Unfinished Prototype Look):
   - Replaces bare grey grid walls & raw tile ceiling on retail_ground edges [6, 7, 8] with honed warm
     limestone, bronze pilasters, champagne flutes, 6 recessed illuminated gallery & retail vitrines,
     and a full-span coffered champagne aluminum baffle ceiling with 3 linear warm light troughs +
     15 recessed downlights, seamlessly framing the photo-matched 武林广场站 A 口 portal.

4. Unified Facade Grid Alignment & Radiant Night Mall Lighting:
   - Unified 2.90m/0.725m podium grid & 2.89m tower/south-office grid (0.000m mullion-to-shader lock).
   - Unobstructed L3 protruding Dining Box & SW corner return window with warm wood/amber restaurant
     interiors, pendant lamps, booths & glowing ceilings; warmly uplit diamond-folded cantilever soffit;
     4000K backlit upper crystal veil box; 18 vibrant 3000K vertical light slots on East/South podium.
"""
import math
from mathutils import Vector
from wulin_mesh import tube, loft_faces
from wulin_facade import UP, wall_edges, solid, slab, belt, frame, mould
from wulin_landmark_geometry import phase, polygon, ellipsoid
from make_hangzhou_center_atlas import tile_uv, tile_aspect


def _detailed():
    return phase() != 'massing'


def _cylinder(mesh, group, center_xy, z0, z1, radius, slot, sides=16):
    cx, cy = center_xy.x, center_xy.y
    verts = []
    for z in (z0, z1):
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z))
    faces = loft_faces(sides, 2)
    mesh.add(group, verts, faces, slot, [False] + [True] * (len(faces) - 2) + [False])


def _box(mesh, group, x0, x1, y0, y1, z0, z1, slot):
    """Axis-aligned solid box with strictly CCW outward normals (u=-X, out=+Y)."""
    if x1 - x0 < 0.004 or y1 - y0 < 0.004 or z1 - z0 < 0.002:
        return
    slab(
        mesh, group,
        Vector((x1, y0, 0.0)), Vector((-1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)),
        0.0, x1 - x0, z0, z1, 0.0, y1 - y0, slot,
    )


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


def _horiz_glass_pane(mesh, group, a, u, n, x0, x1, d0, d1, z, slot):
    """Single-sheet horizontal clear-glass quad facing upward (+Z)."""
    if x1 - x0 < 0.01 or d1 - d0 < 0.01:
        return
    p0 = a + u * x0 + n * d0
    p1 = a + u * x1 + n * d0
    p2 = a + u * x1 + n * d1
    p3 = a + u * x0 + n * d1
    verts = [(p0.x, p0.y, z), (p1.x, p1.y, z), (p2.x, p2.y, z), (p3.x, p3.y, z)]
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(0.0, 0.0), (x1 - x0, 0.0), (x1 - x0, d1 - d0), (0.0, d1 - d0)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _sign_quad(mesh, group, a, u, n, x0, x1, z0, z1, d, tile_name, slot):
    """Outward-facing textured sign/backdrop quad mapped to an exact 4K atlas tile."""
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


def _edge_zone(a, b, ax, ay):
    """Classify a retail_ground edge into its architectural frontage zone."""
    d = b - a
    L = d.length
    if L < 0.05:
        return 'other'
    u = d / L
    n = Vector((u.y, -u.x, 0.0))
    mid = (a + b) * 0.5
    wx, wy = mid.x + ax, mid.y + ay

    # Metro A recessed arcade walls ([6] North, [7] East back, [8] South)
    if (wx < 176.5 and 171.0 <= wy <= 185.5) and (abs(n.y) > 0.9 or (n.x < -0.9 and wx > 174.0)):
        return 'metro_recess'
    # West Plaza Main Entrance Glass Box (014 center: (-45.46,48.61)->(-44.13,39.52))
    if n.x < -0.85 and 167.0 < wx < 172.0 and 203.0 < wy < 214.5 and L > 6.0:
        return 'west_lobby_box'
    # West Plaza North Wing (014 left wing: (-44.73,68.41)->(-42.94,53.48) + chamfer)
    if n.x < -0.80 and 167.0 < wx < 173.0 and 214.5 <= wy <= 234.0 and L > 4.0:
        return 'west_plaza_north'
    # West Plaza South Wing (014 right wing: (-43.15,38.35)->(-52.93,19.82))
    if n.x < -0.75 and 160.0 < wx < 172.0 and 184.5 <= wy <= 203.2 and L > 8.0:
        return 'west_plaza_south'
    # South side of west wing (edge [10]: (-53.20,5.04)->(-12.64,9.10), visible from SW!)
    if n.y < -0.90 and 159.0 < wx < 203.0 and 168.0 < wy < 176.0 and L > 30.0:
        return 'west_wing_south'
    # North Facade along Huancheng N Rd
    if n.y > 0.90 and wy > 233.0 and L > 40.0:
        return 'north_street'
    # NE Four Seasons Hotel East Facade (y=176..238, x~265)
    if n.x > 0.90 and 258.0 < wx < 274.0 and 175.0 < wy < 239.0 and L > 30.0:
        return 'hotel_east'
    # SE East Facade along Zhongshan N Rd (y=97..176, x~281)
    if n.x > 0.90 and wx > 274.0 and 95.0 < wy < 177.0 and L > 40.0:
        return 'east_zhongshan'
    # SE Corner South Return (Vivienne Westwood south bay: (59.35,-69.30)->(73.66,-67.86))
    if n.y < -0.90 and 272.5 < wx < 288.5 and 94.0 < wy < 98.5 and L > 10.0:
        return 'se_vw_south'
    # South Main Office & Commercial Entrance Facade ((2.59,-72.87)->(59.05,-67.23))
    if n.y < -0.90 and 215.0 < wx < 274.0 and 91.0 < wy < 99.0 and L > 25.0:
        return 'south_office'
    # SW Service-019 Alley Facades
    if n.x < -0.85 and 197.0 < wx < 217.0 and 92.0 < wy < 164.0 and L > 15.0:
        return 'sw_alley'
    return 'other'


def _ground_solid_opened(mesh, part, lower, stone, ax, ay):
    """Build retail_ground solid walls while cleanly skipping ALL opened glass/arcade zones
    and omitting slice0/slice1 horizontal caps that previously sliced across lobbies & shops."""
    open_zones = {
        'west_lobby_box', 'west_plaza_north', 'west_plaza_south',
        'metro_recess', 'se_vw_south', 'east_zhongshan', 'hotel_east',
        'north_street', 'west_wing_south', 'south_office',
    }
    for s_idx, band in enumerate(part['slices']):
        z0, z1 = band['z']
        for piece in band['pieces']:
            rings = piece['rings']
            flat = [v for r in rings for v in r]
            # Emit ONLY bottom floor cap at z=0.0 on slice 0 (no z=3.35 or z=8.50 slicing slabs!)
            if s_idx == 0:
                pts_bot = [(x, y, z0) for x, y in flat]
                cap_fs = [tuple(reversed(t)) for t in piece['triangles']]
                mesh.add(part['id'] + '_floor_cap', pts_bot, cap_fs, [stone] * len(cap_fs))

            for ring in rings:
                loop = [Vector((x, y, 0.0)) for x, y in ring]
                area = sum(p.x * q.y - q.x * p.y for p, q in zip(loop, loop[1:] + loop[:1]))
                if area < 0:
                    loop = loop[::-1]
                dist = 0.0
                for i, a in enumerate(loop):
                    b = loop[(i + 1) % len(loop)]
                    L = (b - a).length
                    if L < 0.01:
                        continue
                    zone = _edge_zone(a, b, ax, ay)
                    if zone not in open_zones:
                        w_pts = [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z1), (a.x, a.y, z1)]
                        fi = len(mesh.faces)
                        mesh.uv_faces[fi] = [(dist, z0), (dist + L, z0), (dist + L, z1), (dist, z1)]
                        mesh.add(part['id'] + f'_wall_{s_idx}', w_pts, [(0, 1, 2, 3)], [lower])
                    dist += L


def _flagship_storefront(mesh, group, a, u, n, x0, x1, z_top, depth, brand, s,
                         fascia_h=0.92, door_side='center', double_height=False):
    """Build a bespoke, photo-matched Hangzhou Center 1F flagship storefront (Guoda/Theatre standard):
    distinct portal surround, aspect-locked illuminated brand sign, real glass doors with handles,
    single-sheet crystal-clear glazing, and rich 3D brand-specific interior architecture."""
    W = x1 - x0
    if W < 2.4 or z_top < 2.8:
        return
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']
    sign = s['CenterSignGlow']

    pil_w = 0.34 if W >= 6.5 else 0.22
    in0, in1 = x0 + pil_w, x1 - pil_w
    in_w = in1 - in0
    if in_w < 1.6:
        return
    mid = (in0 + in1) * 0.5
    z_f0 = z_top - fascia_h
    z_glass_top = z_f0
    d_back = depth
    d_mid = depth * 0.50

    # Brand-specific architectural surround & sign tile mapping
    surround_map = {
        'mithridate': (steel, fin, 'mithridate_sign'),
        'arabica':    (warm,  fin, 'arabica_sign'),
        'xspace':     (steel, fin, 'xspace_sign'),
        'mstand':     (stone, steel, 'mstand_sign'),
        'eng':        (steel, fin, 'eng_sign'),
        'parcoin':    (warm,  steel, 'parcoin_sign'),
        'azabuya':    (warm,  fin, 'azabuya_sign'),
        'yulian':     (steel, fin, 'yulian_sign'),
    }
    portal_mat, accent_mat, sign_tile = surround_map.get(brand, (steel, fin, None))

    # 1. Grounded architectural portal piers + fascia band (z_f0..z_top)
    for px0, px1 in ((x0, in0), (in1, x1)):
        slab(mesh, group + 'Pier', a, u, n, px0, px1, 0.0, z_top, -0.22, 0.22, portal_mat)
    slab(mesh, group + 'Fascia', a, u, n, x0, x1, z_f0, z_top, -0.18, 0.22, portal_mat)
    # Crisp slender architectural trim cap under fascia + soft grazing light strip
    slab(mesh, group + 'FasciaTrim', a, u, n, x0, x1, z_f0 - 0.05, z_f0 + 0.02, -0.06, 0.25, accent_mat)
    slab(mesh, group + 'UnderFasciaGlow', a, u, n, in0 + 0.20, in1 - 0.20, z_f0 - 0.07, z_f0 - 0.02, 0.08, 0.20, glow)

    # 2. Aspect-locked 1:1 illuminated brand sign centered on fascia
    if sign_tile:
        _sign_quad_fit(
            mesh, group + 'Sign', a, u, n,
            mid, (z_f0 + z_top) * 0.5,
            min(in_w * 0.86, 5.20), fascia_h * 0.84,
            0.24, sign_tile, sign,
        )

    # 3. True 3D recessed bright interior shell (floor, back wall, side cheeks, ceiling + luminous coves)
    floor_mat = warm if brand not in ('mstand', 'xspace', 'eng') else stone
    slab(mesh, group + 'Floor', a, u, n, in0 - 0.05, in1 + 0.05, 0.0, 0.12, -d_back - 0.10, 0.14, floor_mat)
    slab(mesh, group + 'BackWall', a, u, n, in0 - 0.05, in1 + 0.05, 0.12, z_glass_top + 0.12, -d_back - 0.16, -d_back, warm)
    slab(mesh, group + 'SideL', a, u, n, in0 - 0.12, in0 + 0.06, 0.12, z_glass_top + 0.10, -d_back, 0.08, warm)
    slab(mesh, group + 'SideR', a, u, n, in1 - 0.06, in1 + 0.12, 0.12, z_glass_top + 0.10, -d_back, 0.08, warm)
    slab(mesh, group + 'Ceiling', a, u, n, in0 - 0.05, in1 + 0.05, z_glass_top - 0.12, z_glass_top + 0.12, -d_back - 0.10, 0.08, warm)

    # Bright warm recessed ceiling light coves (2 longitudinal strips + wall-washing slot along back wall!)
    slab(mesh, group + 'CeilGlowFront', a, u, n, in0 + 0.28, in1 - 0.28, z_glass_top - 0.17, z_glass_top - 0.10, -d_back * 0.36, -d_back * 0.16, glow)
    slab(mesh, group + 'CeilGlowBack', a, u, n, in0 + 0.28, in1 - 0.28, z_glass_top - 0.17, z_glass_top - 0.10, -d_back + 0.10, -d_back + 0.36, glow)

    # Double-height mezzanine deck & cove if double_height (East/North 8.3m boutiques)
    z_int_top = z_glass_top - 0.14
    if double_height and z_glass_top >= 6.0:
        z_mez = 3.85
        slab(mesh, group + 'MezzSlab', a, u, n, in0 + 0.05, in1 - 0.05, z_mez, z_mez + 0.28, -d_back, -d_back * 0.38, warm)
        slab(mesh, group + 'MezzCove', a, u, n, in0 + 0.25, in1 - 0.25, z_mez - 0.08, z_mez, -d_back * 0.85, -d_back * 0.44, glow)
        _glass_pane(mesh, group + 'MezzRail', a, u, n, in0 + 0.10, in1 - 0.10, z_mez + 0.28, z_mez + 1.25, -d_back * 0.40, clear)
        slab(mesh, group + 'MezzHandrail', a, u, n, in0 + 0.08, in1 - 0.08, z_mez + 1.23, z_mez + 1.30, -d_back * 0.44, -d_back * 0.36, fin)
        z_int_top = z_mez - 0.08

    # 4. Bespoke 3D Brand Interior Furnishings (ZERO plain white blocks!)
    if brand == 'mithridate':
        # Luxury fashion salon: soft warm travertine backdrop + brass display niches + garment rails + marble display table
        _sign_quad(mesh, group + 'WarmWall', a, u, n, in0 + 0.14, in1 - 0.14, 0.14, z_int_top - 0.06, -d_back + 0.03, 'boutique_gallery_warm', sign)
        n_bay = max(2, min(4, round(in_w / 2.6)))
        for k in range(n_bay):
            bx = in0 + in_w * (k + 0.5) / n_bay
            # Brass hanging garment frame + sculpted tailored coats
            slab(mesh, group + 'RackTop', a, u, n, bx - 0.72, bx + 0.72, 1.88, 1.94, -d_mid - 0.06, -d_mid + 0.06, fin)
            for lx in (bx - 0.68, bx + 0.68):
                slab(mesh, group + 'RackLeg', a, u, n, lx - 0.035, lx + 0.035, 0.12, 1.90, -d_mid - 0.06, -d_mid + 0.06, fin)
            for gx in (bx - 0.40, bx, bx + 0.40):
                slab(mesh, group + 'Garment', a, u, n, gx - 0.12, gx + 0.12, 0.78, 1.86, -d_mid - 0.06, -d_mid + 0.06, steel if k % 2 == 0 else warm)
        # Central sculptural champagne-marble display table
        tw = min(in_w * 0.42, 2.60)
        slab(mesh, group + 'SalonTableTop', a, u, n, mid - tw * 0.5, mid + tw * 0.5, 0.78, 0.90, -d_mid + 0.22, -d_mid + 0.88, warm)
        for lx in (mid - tw * 0.34, mid + tw * 0.34):
            slab(mesh, group + 'SalonTableLeg', a, u, n, lx - 0.12, lx + 0.12, 0.12, 0.78, -d_mid + 0.32, -d_mid + 0.78, fin)

    elif brand == 'arabica':
        # Iconic minimalist bright white % Arabica coffee bar + luminous full-ceiling glow + backlit bag wall + Slayer espresso machine
        slab(mesh, group + 'ArabicaFullGlow', a, u, n, in0 + 0.24, in1 - 0.24, z_int_top - 0.06, z_int_top + 0.01, -d_back + 0.20, -0.25, glow)
        # Tiered minimalist coffee-bag wall shelves along back wall
        for sz in (1.15, 1.75, 2.35):
            slab(mesh, group + 'ArabicaShelf', a, u, n, in0 + 0.40, in1 - 0.40, sz, sz + 0.06, -d_back + 0.04, -d_back + 0.38, fin)
        slab(mesh, group + 'ArabicaBackGlow', a, u, n, in0 + 0.45, in1 - 0.45, 2.45, 2.62, -d_back + 0.04, -d_back + 0.12, glow)
        # Sleek monolithic white stone espresso bar + chrome espresso machine
        cw = min(in_w * 0.68, 4.80)
        slab(mesh, group + 'ArabicaBar', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.12, 0.98, -d_mid - 0.34, -d_mid + 0.34, warm)
        slab(mesh, group + 'ArabicaBarTop', a, u, n, mid - cw * 0.5 - 0.04, mid + cw * 0.5 + 0.04, 0.98, 1.06, -d_mid - 0.38, -d_mid + 0.38, fin)
        for ex in (mid - cw * 0.20, mid + cw * 0.18):
            slab(mesh, group + 'EspressoMach', a, u, n, ex - 0.32, ex + 0.32, 1.06, 1.54, -d_mid - 0.18, -d_mid + 0.18, fin)
        # Minimalist warm bench along window
        slab(mesh, group + 'ArabicaBench', a, u, n, in0 + 0.45, in0 + min(2.40, in_w * 0.35), 0.12, 0.48, -0.78, -0.30, fin)

    elif brand == 'xspace':
        # FUJIFILM X-SPACE photography gallery & camera showroom (verified L104!)
        # 2 framed glowing exhibition photography lightboxes along back wall + unobstructed walk-in central aisle!
        n_art = 2 if in_w >= 5.0 else 1
        for k in range(n_art):
            ax_c = in0 + in_w * (k + 0.5) / n_art
            art_t = 'arcade_gallery_a' if k % 2 == 0 else 'arcade_gallery_b'
            slab(mesh, group + 'ArtFrame', a, u, n, ax_c - 0.92, ax_c + 0.92, 0.72, min(z_int_top - 0.28, 2.75), -d_back + 0.02, -d_back + 0.10, steel)
            _sign_quad_fit(mesh, group + 'ArtPrint', a, u, n, ax_c, 1.74, 1.62, 1.94, -d_back + 0.12, art_t, sign)
        # Flanking left & right sleek camera display counters (leaving central doorway aisle 100% open!)
        if in_w >= 5.2:
            side_w = min(2.35, (in_w - 2.60) * 0.48)
            for cx0, cx1 in ((in0 + 0.25, in0 + 0.25 + side_w), (in1 - 0.25 - side_w, in1 - 0.25)):
                slab(mesh, group + 'CameraBarBase', a, u, n, cx0, cx1, 0.12, 0.92, -d_mid - 0.34, -d_mid + 0.30, steel)
                slab(mesh, group + 'CameraBarTop', a, u, n, cx0, cx1, 0.92, 1.00, -d_mid - 0.36, -d_mid + 0.32, fin)
                slab(mesh, group + 'CameraVitrineGlow', a, u, n, cx0 + 0.12, cx1 - 0.12, 1.00, 1.08, -d_mid - 0.20, -d_mid + 0.18, glow)
        else:
            cw = min(in_w * 0.55, 2.40)
            slab(mesh, group + 'CameraBarBase', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.12, 0.92, -d_back + 0.55, -d_back + 1.15, steel)
            slab(mesh, group + 'CameraVitrineGlow', a, u, n, mid - cw * 0.42, mid + cw * 0.42, 0.92, 1.02, -d_back + 0.65, -d_back + 1.05, glow)

    elif brand in ('mstand', 'yulian', 'azabuya'):
        # Coffee / Tea / Gelato flagship: warm wall shelving + sculpted bar counter + glowing suspended pendant lamps!
        _sign_quad(mesh, group + 'CafeBackArt', a, u, n, in0 + 0.14, in1 - 0.14, 0.14, z_int_top - 0.06, -d_back + 0.03, 'boutique_gallery_warm', sign)
        cw = min(in_w * 0.68, 5.40)
        bar_m = stone if brand == 'mstand' else (steel if brand == 'yulian' else warm)
        slab(mesh, group + 'CafeBarBase', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.12, 0.96, -d_mid - 0.36, -d_mid + 0.30, bar_m)
        slab(mesh, group + 'CafeBarTop', a, u, n, mid - cw * 0.5 - 0.05, mid + cw * 0.5 + 0.05, 0.96, 1.05, -d_mid - 0.40, -d_mid + 0.36, fin)
        for sz in (1.55, 2.25):
            slab(mesh, group + 'CafeWallShelf', a, u, n, mid - cw * 0.44, mid + cw * 0.44, sz, sz + 0.06, -d_back + 0.06, -d_back + 0.40, steel)
        slab(mesh, group + 'CafeShelfWash', a, u, n, mid - cw * 0.42, mid + cw * 0.42, 2.32, 2.46, -d_back + 0.06, -d_back + 0.14, glow)
        # Hanging warm pendant lamps (super readable from rider eye level day & night!)
        n_pend = max(3, min(5, round(cw / 1.25)))
        for k in range(n_pend):
            px = mid - cw * 0.42 + cw * 0.84 * (k + 0.5) / n_pend
            pp = a + u * px - n * d_mid
            _cylinder(mesh, group + 'PendRod', pp, 2.38, z_int_top, 0.024, steel, 6)
            _cylinder(mesh, group + 'PendShade', pp, 2.18, 2.40, 0.14, fin, 10)
            _cylinder(mesh, group + 'PendBulb', pp, 2.08, 2.19, 0.11, glow, 8)

    else:
        # ENG / PARCOIN designer concept flagship: architectural backlit frame + garment racks + display tables
        _sign_quad(mesh, group + 'ConceptBack', a, u, n, in0 + 0.14, in1 - 0.14, 0.14, z_int_top - 0.06, -d_back + 0.03, 'boutique_gallery_warm', sign)
        n_r = max(2, min(4, round(in_w / 2.8)))
        for k in range(n_r):
            rx = in0 + in_w * (k + 0.5) / n_r
            slab(mesh, group + 'ConceptRackBar', a, u, n, rx - 0.70, rx + 0.70, 1.84, 1.90, -d_mid - 0.06, -d_mid + 0.06, steel)
            for lx in (rx - 0.66, rx + 0.66):
                slab(mesh, group + 'ConceptRackLeg', a, u, n, lx - 0.035, lx + 0.035, 0.12, 1.86, -d_mid - 0.06, -d_mid + 0.06, steel)
            for gx in (rx - 0.38, rx, rx + 0.38):
                slab(mesh, group + 'ConceptGarment', a, u, n, gx - 0.12, gx + 0.12, 0.76, 1.82, -d_mid - 0.06, -d_mid + 0.06, stone if k % 2 == 0 else fin)

    # 5. Crystal-clear single-sheet storefront glass + real recessed glass double door with handles!
    has_door = in_w >= 3.8
    door_w = 2.00
    if door_side == 'left':
        dx0, dx1 = in0 + 0.25, in0 + 0.25 + door_w
    elif door_side == 'right':
        dx0, dx1 = in1 - 0.25 - door_w, in1 - 0.25
    else:
        dx0, dx1 = mid - door_w * 0.5, mid + door_w * 0.5

    if has_door:
        for gx0, gx1 in ((in0, dx0), (dx1, in1)):
            if gx1 - gx0 < 0.20:
                continue
            slab(mesh, group + 'Sill', a, u, n, gx0, gx1, 0.0, 0.24, -0.08, 0.12, portal_mat)
            _glass_pane(mesh, group + 'WinGlass', a, u, n, gx0 + 0.02, gx1 - 0.02, 0.24, z_glass_top - 0.04, 0.04, clear)
            n_m = max(1, round((gx1 - gx0) / 2.90))
            for j in range(1, n_m):
                mx = gx0 + (gx1 - gx0) * j / n_m
                slab(mesh, group + 'Mullion', a, u, n, mx - 0.042, mx + 0.042, 0.22, z_glass_top, -0.05, 0.10, steel)
        # Recessed glass double entry door (d = -0.24m) + transom glass + sleek pull handles
        slab(mesh, group + 'DoorJambL', a, u, n, dx0 - 0.05, dx0 + 0.04, 0.0, z_glass_top, -0.28, 0.10, steel)
        slab(mesh, group + 'DoorJambR', a, u, n, dx1 - 0.04, dx1 + 0.05, 0.0, z_glass_top, -0.28, 0.10, steel)
        z_dr = min(2.68, z_glass_top - 0.22)
        slab(mesh, group + 'DoorHead', a, u, n, dx0, dx1, z_dr, z_dr + 0.12, -0.30, 0.08, steel)
        slab(mesh, group + 'DoorKick', a, u, n, dx0 + 0.04, dx1 - 0.04, 0.04, 0.18, -0.28, -0.20, accent_mat)
        _glass_pane(mesh, group + 'DoorGlass', a, u, n, dx0 + 0.04, dx1 - 0.04, 0.18, z_dr, -0.24, clear)
        _glass_pane(mesh, group + 'DoorTransom', a, u, n, dx0 + 0.04, dx1 - 0.04, z_dr + 0.12, z_glass_top - 0.04, 0.04, clear)
        dm = (dx0 + dx1) * 0.5
        slab(mesh, group + 'DoorCenterSeam', a, u, n, dm - 0.025, dm + 0.025, 0.12, z_dr, -0.26, -0.22, steel)
        for hx in (dm - 0.14, dm + 0.14):
            hp = a + u * hx - n * 0.18
            mould(mesh, group + 'DoorHandle', hp + UP * 0.92, hp + UP * 1.76, 0.036, 0.056, fin, n, 6)
    else:
        slab(mesh, group + 'Sill', a, u, n, in0, in1, 0.0, 0.24, -0.08, 0.12, portal_mat)
        _glass_pane(mesh, group + 'WinGlass', a, u, n, in0 + 0.02, in1 - 0.02, 0.24, z_glass_top - 0.04, 0.04, clear)
        n_m = max(1, round(in_w / 2.90))
        for j in range(1, n_m):
            mx = in0 + in_w * j / n_m
            slab(mesh, group + 'Mullion', a, u, n, mx - 0.042, mx + 0.042, 0.22, z_glass_top, -0.05, 0.10, steel)


def _extrude_xz(mesh, group, a, u, n, profile_xz, d0, d1, slot):
    """Extrude a convex 2D (x, z) polygon along n from d0 to d1 with strictly outward CCW normals."""
    m = len(profile_xz)
    if m < 3 or d1 - d0 < 0.002:
        return
    area = sum(
        profile_xz[i][0] * profile_xz[(i + 1) % m][1] - profile_xz[(i + 1) % m][0] * profile_xz[i][1]
        for i in range(m)
    )
    pts_xz = list(profile_xz) if area >= 0 else list(reversed(profile_xz))
    verts = []
    for d in (d1, d0):
        for x, z in pts_xz:
            p = a + u * x + n * d
            verts.append((p.x, p.y, z))
    # Front cap at d1 (+n), back cap at d0 (-n), and m outward side quads
    faces = [tuple(range(m)), tuple(reversed(range(m, 2 * m)))]
    for i in range(m):
        j = (i + 1) % m
        faces.append((i, m + i, m + j, j))
    mesh.add(group, verts, faces, slot)


def _handrail_extrude(mesh, group, a, u, n, path_xz, d_center, half_w, half_t, slot, sides=12):
    """Twist-free elliptical extrusion along a 2D (x, z) path in the (u, UP) plane at lateral offset d_center.
    Because lateral normal n is constant everywhere, 180-deg vertical newel U-turns NEVER pinch or twist."""
    pts_2d = []
    for px, pz in path_xz:
        if not pts_2d or math.hypot(px - pts_2d[-1][0], pz - pts_2d[-1][1]) > 1e-4:
            pts_2d.append((px, pz))
    k = len(pts_2d)
    if k < 2:
        return
    verts = []
    for i, (px, pz) in enumerate(pts_2d):
        if i == 0:
            tx, tz = pts_2d[1][0] - px, pts_2d[1][1] - pz
        elif i == k - 1:
            tx, tz = px - pts_2d[k - 2][0], pz - pts_2d[k - 2][1]
        else:
            d0x, d0z = px - pts_2d[i - 1][0], pz - pts_2d[i - 1][1]
            l0 = math.hypot(d0x, d0z) or 1.0
            d1x, d1z = pts_2d[i + 1][0] - px, pts_2d[i + 1][1] - pz
            l1 = math.hypot(d1x, d1z) or 1.0
            tx, tz = d0x / l0 + d1x / l1, d0z / l0 + d1z / l1
        tl = math.hypot(tx, tz) or 1.0
        tx, tz = tx / tl, tz / tl
        # In-plane normal perpendicular to tangent: (-tz, tx) in (u, UP); lateral axis is constant n.
        # Check handedness: t x b_in = (tx*u + tz*UP) x (-tz*u + tx*UP) = (tx^2 + tz^2)*(u x UP) = +n!
        # So (b_in, n, t) is strictly right-handed -> CCW ring around +t!
        b_in = -tz * u + tx * UP
        center = a + u * px + n * d_center + UP * pz
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            c, sn = math.cos(ang), math.sin(ang)
            # Slightly flattened architectural rubber handrail profile (wider along n, sleeker along b_in)
            off = b_in * (math.copysign(abs(c) ** 0.78, c) * half_t) + n * (math.copysign(abs(sn) ** 0.78, sn) * half_w)
            p = center + off
            verts.append((p.x, p.y, p.z))
    faces = loft_faces(sides, k)
    mesh.add(group, verts, faces, slot, [False] + [True] * (len(faces) - 2) + [False])


def _build_luxury_escalator(mesh, a, u, n, ed, x0, x1, x2, x3, z_floor, z_top, z_mezz_bot, s):
    """Build an ultra-sleek, game-aesthetic dark-steel & full-length warm-glow escalator:
    preserves the iconic slender inclined dark beam + crisp continuous underside warm-gold light strip
    and minimal dark balustrade, while docking cleanly and flush into the 2F mezzanine deck."""
    steel = s['CenterHotelSteel']
    clear = s['CenterFritGlass']
    glow = s['CenterInteriorGlow']

    dz = z_top - z_floor
    dx = x2 - x1
    slope = dz / dx
    h_beam = 0.24        # slender, architectural inclined beam (lightweight & clean, never bulky!)
    h_glow = 0.085       # crisp continuous warm-gold light strip visible from both frontal & low eye-level!
    half_w = 0.46        # sleek 0.92m twin parallel silhouette
    rail_hw = 0.43

    def z_top_line(x):
        if x <= x1:
            return z_floor + 0.04
        if x >= x2:
            return z_top + 0.02
        return z_floor + 0.04 + (x - x1) * slope

    # 1. Slender dark-steel inclined body + clean flush top plate (zero bottom pad, zero coplanar soffit Z-fighting!)
    beam_prof = [
        (x1, z_floor),
        (x2, z_mezz_bot + 0.05),
        (x2, z_top + 0.02),
        (x1, z_floor + h_beam),
    ]
    _extrude_xz(mesh, 'AtriumEscalatorBeam', a, u, n, beam_prof, ed - half_w, ed + half_w, steel)
    # Thin flush top comb-plate sitting cleanly above 2F slab top (never coplanar with mezzanine soffit z_mezz_bot!)
    slab(mesh, 'AtriumEscalatorTopLanding', a, u, n, x2 - 0.02, x3, z_top + 0.008, z_top + 0.026, ed - half_w, ed + half_w, steel)

    # 2. Iconic continuous warm-gold light strip running full length along the underside (stops cleanly before apron soffit)
    glow_prof = [
        (x1 + 0.04, z_floor),
        (x2 - 0.09, z_mezz_bot - h_glow + 0.04),
        (x2 - 0.09, z_mezz_bot + 0.045),
        (x1 + 0.04, z_floor + h_glow),
    ]
    _extrude_xz(mesh, 'AtriumEscalatorGlow', a, u, n, glow_prof, ed - (half_w - 0.015), ed + (half_w - 0.015), glow)

    # 3. Minimalist slender dark-steel balustrade + single-sheet clear glass (no bright chrome glare!)
    h_rail = 0.96
    for sign_s in (-1.0, 1.0):
        d_r = ed + sign_s * rail_hw
        # Clear glass side panel along incline + clean horizontal top landing
        for xa, xb in ((x1, x2), (x2, x3 - 0.06)):
            p_bl = a + u * xa + n * d_r + UP * (z_top_line(xa) + 0.01)
            p_br = a + u * xb + n * d_r + UP * (z_top_line(xb) + 0.01)
            p_tr = a + u * xb + n * d_r + UP * (z_top_line(xb) + h_rail - 0.03)
            p_tl = a + u * xa + n * d_r + UP * (z_top_line(xa) + h_rail - 0.03)
            gv = [tuple(p_bl), tuple(p_br), tuple(p_tr), tuple(p_tl)] if sign_s > 0 else [tuple(p_br), tuple(p_bl), tuple(p_tl), tuple(p_tr)]
            mesh.add('AtriumEscalatorGlass', gv, [(0, 1, 2, 3)], clear)

        # Slender dark-steel top handrail (inclined + clean horizontal landing return docking into 2F)
        inc_rail_prof = [
            (x1, z_floor + 0.04 + h_rail - 0.045),
            (x2, z_top + 0.02 + h_rail - 0.045),
            (x2, z_top + 0.02 + h_rail + 0.015),
            (x1, z_floor + 0.04 + h_rail + 0.015),
        ]
        _extrude_xz(mesh, 'AtriumEscalatorRail', a, u, n, inc_rail_prof, d_r - 0.026, d_r + 0.026, steel)
        top_rail_prof = [
            (x2,        z_top + 0.02 + h_rail - 0.045),
            (x3 - 0.04, z_top + 0.02 + h_rail - 0.045),
            (x3 - 0.04, z_top + 0.02 + h_rail + 0.015),
            (x2,        z_top + 0.02 + h_rail + 0.015),
        ]
        _extrude_xz(mesh, 'AtriumEscalatorRail', a, u, n, top_rail_prof, d_r - 0.026, d_r + 0.026, steel)

        # Clean slender vertical posts (bot start, mid, top knee, top landing end)
        for px in (x1 + 0.02, x1 + dx * 0.25, x1 + dx * 0.50, x1 + dx * 0.75, x2, x3 - 0.06):
            zb = z_top_line(px)
            slab(mesh, 'AtriumEscalatorPost', a, u, n, px - 0.018, px + 0.018, zb, zb + h_rail, d_r - 0.018, d_r + 0.018, steel)


def _build_west_lobby_box(mesh, a, u, n, L, s):
    """Unobstructed double-height transparent glass main mall atrium (z=0..11.20m, 8.2m total depth!).
    Zero slicing slabs; 4 limestone columns, 2F glass-balustrade mezzanine seamlessly docked to sleek
    twin dark-steel + warm-glow escalators (flush landing at 2F slab, clean rail opening, zero wall clip),
    fluted travertine feature wall, coffered warm ceiling & framed double glass doors."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']
    cutout = s['CenterLogoCutoutGlow']

    proj = 2.40
    depth = 5.80
    h_box = 11.20
    h_door = 3.30
    z_floor = 0.12

    # 1. Ground marble floor + dark entrance mat inlay + tall bright recessed atrium enclosure
    slab(mesh, 'WestLobbyFloor', a, u, n, -0.15, L + 0.15, 0.0, z_floor, -depth - 0.15, proj + 0.20, warm)
    slab(mesh, 'WestLobbyMat', a, u, n, L * 0.22, L * 0.78, 0.11, 0.145, proj - 1.25, proj + 0.35, stone)
    slab(mesh, 'WestLobbyBackWall', a, u, n, -0.15, L + 0.15, z_floor, h_box, -depth - 0.18, -depth, warm)
    slab(mesh, 'WestLobbySideL', a, u, n, -0.22, 0.08, z_floor, h_box, -depth, 0.05, warm)
    slab(mesh, 'WestLobbySideR', a, u, n, L - 0.08, L + 0.22, z_floor, h_box, -depth, 0.05, warm)

    # Fluted champagne-and-travertine architectural feature wall at rear of atrium + vertical grazing light
    slab(mesh, 'WestLobbyFeatureBack', a, u, n, L * 0.10, L * 0.90, z_floor, h_box - 0.35, -depth, -depth + 0.14, warm)
    n_fl = 15
    for k in range(n_fl):
        fx = L * (0.12 + 0.76 * k / (n_fl - 1))
        slab(mesh, 'WestLobbyBackRib', a, u, n, fx - 0.055, fx + 0.055, 0.14, h_box - 0.45, -depth + 0.12, -depth + 0.28, fin)
    slab(mesh, 'WestLobbyBackTopGlow', a, u, n, L * 0.12, L * 0.88, h_box - 0.56, h_box - 0.38, -depth + 0.10, -depth + 0.42, glow)
    slab(mesh, 'WestLobbyBackBotGlow', a, u, n, L * 0.14, L * 0.86, 0.14, 0.26, -depth + 0.12, -depth + 0.36, glow)

    # 2. 4 Sculpted Cylindrical Limestone Atrium Columns (cleanly flanking the twin escalators!)
    for cx in (1.15, L - 1.15):
        for cd in (-1.05, -4.45):
            col_p = a + u * cx + n * cd
            _cylinder(mesh, 'WestLobbyColPlinth', col_p, z_floor, 0.42, 0.36, stone, 16)
            _cylinder(mesh, 'WestLobbyColShaft', col_p, 0.40, h_box - 0.32, 0.31, warm, 16)

    # 3. 2F Mezzanine Gallery Balcony (z=5.55..5.93m, matching original iconic framing!)
    # Main gallery spans d=-5.80..-3.98m; flush landing apron extends forward to d=-1.68m on x=7.10..L-0.06
    # so BOTH twin sleek escalators dock 100% flush with z=5.93m and open cleanly onto the 2F walkway!
    z_m = 5.55
    z_mezz_top = 5.93
    d_mezz_edge = -3.98
    esca_x0, esca_x1, esca_x2, esca_x3 = 1.25, 1.85, 7.12, 7.90

    # Main 2F mezzanine deck + champagne fascia + warm under-balcony cove
    slab(mesh, 'WestLobbyMezzDeck', a, u, n, 0.06, L - 0.06, z_m, z_mezz_top, -depth, d_mezz_edge, warm)
    slab(mesh, 'WestLobbyMezzFascia', a, u, n, 0.06, esca_x2 - 0.06, z_m - 0.04, z_mezz_top + 0.02, d_mezz_edge - 0.06, d_mezz_edge + 0.06, fin)
    slab(mesh, 'WestLobbyMezzCove', a, u, n, 0.30, L - 0.30, z_m - 0.10, z_m - 0.02, -5.00, d_mezz_edge - 0.15, glow)

    # Flush 2F arrival landing deck (same exact z=5.55..5.93m slab thickness!) receiving both escalators
    slab(mesh, 'WestLobbyMezzLandingApron', a, u, n, esca_x2 - 0.06, L - 0.06, z_m, z_mezz_top, d_mezz_edge, -1.68, warm)
    slab(mesh, 'WestLobbyMezzLandingFascia', a, u, n, esca_x2 - 0.06, L - 0.06, z_m - 0.04, z_mezz_top + 0.02, -1.74, -1.64, fin)

    # 2F Mezzanine glass balustrade: cleanly stops at x = esca_x2 - 0.08 with a crisp vertical end post
    # (zero clipping with the escalators!), plus matching safety rail from top newel to right wall!
    x_rail_end = esca_x2 - 0.08
    _glass_pane(mesh, 'WestLobbyMezzGlassRail', a, u, n, 0.12, x_rail_end, z_mezz_top + 0.02, z_mezz_top + 1.08, d_mezz_edge + 0.01, clear)
    slab(mesh, 'WestLobbyMezzHandrail', a, u, n, 0.08, x_rail_end + 0.03, z_mezz_top + 1.06, z_mezz_top + 1.13, d_mezz_edge - 0.04, d_mezz_edge + 0.06, fin)
    slab(mesh, 'WestLobbyMezzRailEndPost', a, u, n, x_rail_end - 0.03, x_rail_end + 0.04, z_mezz_top, z_mezz_top + 1.12, d_mezz_edge - 0.04, d_mezz_edge + 0.06, fin)

    x_apron_rail0 = esca_x3 + 0.10
    _glass_pane(mesh, 'WestLobbyMezzApronGlass', a, u, n, x_apron_rail0, L - 0.10, z_mezz_top + 0.02, z_mezz_top + 1.08, -1.70, clear)
    slab(mesh, 'WestLobbyMezzApronHandrail', a, u, n, x_apron_rail0 - 0.02, L - 0.08, z_mezz_top + 1.06, z_mezz_top + 1.13, -1.75, -1.65, fin)
    slab(mesh, 'WestLobbyMezzApronPost', a, u, n, x_apron_rail0 - 0.03, x_apron_rail0 + 0.03, z_mezz_top, z_mezz_top + 1.12, -1.75, -1.65, fin)

    # 4. Twin Parallel Sleek Dark-Steel & Warm-Glow Escalators docking 100% flush with 2F mezzanine!
    for ed in (-2.25, -3.40):
        _build_luxury_escalator(mesh, a, u, n, ed, esca_x0, esca_x1, esca_x2, esca_x3, z_floor, z_mezz_top, z_m, s)

    # Sculpted travertine concierge / mall directory desk on 1F right-front atrium floor (cleanly clear of escalator)
    slab(mesh, 'AtriumConciergeDesk', a, u, n, L * 0.68, L * 0.87, z_floor, 1.06, -1.35, -0.55, warm)
    slab(mesh, 'AtriumConciergeTop', a, u, n, L * 0.67, L * 0.88, 1.06, 1.14, -1.40, -0.50, fin)
    slab(mesh, 'AtriumConciergeGlow', a, u, n, L * 0.69, L * 0.86, 0.14, 0.22, -0.55, -0.48, glow)

    # 5. Coffered Warm-Lit Atrium Ceiling (z=10.85..11.20m) — 4 parallel warm linear light troughs!
    slab(mesh, 'WestLobbyRoof', a, u, n, -0.18, L + 0.18, h_box - 0.26, h_box + 0.08, -depth - 0.10, proj + 0.16, fin)
    slab(mesh, 'WestLobbyRoofCap', a, u, n, -0.22, L + 0.22, h_box + 0.06, h_box + 0.24, -depth - 0.10, proj + 0.22, steel)
    for k in range(4):
        cd = -depth + 0.85 + k * ((depth + proj - 1.45) / 3.0)
        slab(mesh, 'WestLobbyCeilTrough', a, u, n, 0.45, L - 0.45, h_box - 0.34, h_box - 0.25, cd - 0.14, cd + 0.14, glow)
    # Recessed warm ceiling downlights directly inside the front glass vestibule bay
    for k in range(4):
        dx = L * (k + 0.5) / 4.0
        slab(mesh, 'WestLobbyDownlight', a, u, n, dx - 0.18, dx + 0.18, h_box - 0.33, h_box - 0.25, proj - 0.85, proj - 0.45, glow)

    # 6. Outer Champagne Portal Frame + Crystal-Clear Curtain Wall (4 symmetric bays aligned to 12 upper flutes!)
    for x_post in (0.0, L):
        slab(mesh, 'WestLobbyCornerPost', a, u, n, x_post - 0.12, x_post + 0.12, 0.0, h_box + 0.12, proj - 0.16, proj + 0.14, fin)
        slab(mesh, 'WestLobbyWallPost', a, u, n, x_post - 0.10, x_post + 0.10, 0.0, h_box + 0.12, -0.08, 0.14, fin)
    # Slender horizontal transoms at door header (3.30m) & 2F datum (7.25m)
    slab(mesh, 'WestLobbyDoorHeader', a, u, n, 0.0, L, h_door - 0.08, h_door + 0.10, proj - 0.16, proj + 0.10, steel)
    slab(mesh, 'WestLobbyDoorCove', a, u, n, 0.55, L - 0.55, h_door - 0.12, h_door - 0.06, proj - 0.36, proj - 0.08, glow)
    slab(mesh, 'WestLobbyMidTransom', a, u, n, 0.0, L, 7.20, 7.34, proj - 0.08, proj + 0.07, fin)
    for sx in (0.0, L):
        for tz in (h_door, 7.27):
            slab(mesh, 'WestLobbySideTransom', a, u, n, sx - 0.06, sx + 0.06, tz - 0.06, tz + 0.06, 0.0, proj, fin)

    # Front crystal-clear single-sheet glass + 4 symmetric slender mullions + framed double glass doors with standoffs!
    _glass_pane(mesh, 'WestLobbyFrontGlass', a, u, n, 0.10, L - 0.10, 0.14, h_box - 0.26, proj, clear)
    for j in range(1, 4):
        mx = L * j / 4.0
        slab(mesh, 'WestLobbyFrontMullion', a, u, n, mx - 0.045, mx + 0.045, 0.14, h_box - 0.26, proj - 0.07, proj + 0.06, steel)
    # Properly framed double glass doors in bays 2 & 3 (kickplates, top door rails, center meeting stiles & attached pull handles)
    slab(mesh, 'WestLobbyDoorKick', a, u, n, L * 0.25 + 0.045, L * 0.75 - 0.045, 0.12, 0.26, proj - 0.03, proj + 0.04, fin)
    slab(mesh, 'WestLobbyDoorTopRail', a, u, n, L * 0.25 + 0.045, L * 0.75 - 0.045, h_door - 0.18, h_door - 0.08, proj - 0.03, proj + 0.04, fin)
    for door_mid in (L * 0.375, L * 0.625):
        # Crisp vertical center meeting stile so each bay clearly reads as a framed pair of glass entry doors
        slab(mesh, 'WestLobbyDoorCenterStile', a, u, n, door_mid - 0.022, door_mid + 0.022, 0.14, h_door - 0.08, proj - 0.026, proj + 0.026, steel)
        for dx_h in (-0.11, 0.11):
            hx = door_mid + dx_h
            hp = a + u * hx + n * (proj + 0.075)
            # Sleek brushed-champagne vertical pull bar + 2 solid horizontal mounting standoffs anchored into glass face
            mould(mesh, 'WestLobbyDoorHandle', hp + UP * 0.96, hp + UP * 1.72, 0.030, 0.040, fin, n, 8)
            for sz in (1.04, 1.64):
                sp0 = a + u * hx + n * (proj - 0.01) + UP * sz
                sp1 = a + u * hx + n * (proj + 0.075) + UP * sz
                tube(mesh, 'WestLobbyDoorHandleStandoff', [(sp0.x, sp0.y, sp0.z, 0.016), (sp1.x, sp1.y, sp1.z, 0.016)], fin, sides=8)

    # Left & Right protruding side glass panes (single-sheet, strictly outward normals)
    _glass_pane(mesh, 'WestLobbySideGlassL', a + n * proj, -n, -u, 0.08, proj - 0.08, 0.14, h_box - 0.26, 0.0, clear)
    _glass_pane(mesh, 'WestLobbySideGlassR', a + u * L, n, u, 0.08, proj - 0.08, 0.14, h_box - 0.26, 0.0, clear)

    # Signature freestanding backlit HC 杭州中心 stacked identity centered in upper clear glass
    _sign_quad_fit(mesh, 'WestLobbyLogoCutout', a, u, n, L * 0.50, 9.00, 3.65, 2.25, proj + 0.11, 'hc_lobby_vertical', cutout)


def _build_west_plaza_wing(mesh, a, u, n, L, is_north, s):
    """Build NW Plaza North (left) or South (right) commercial wing:
    - 1F (z=0..4.05m): Bespoke verified real Hangzhou Center flagship storefronts (MITHRIDATE, % ARABICA,
      FUJIFILM X-SPACE, M Stand MARKET) — ZERO generic white blocks, ZERO corner clipping!
    - 2F (z=4.05..8.50m): Seamless deep sapphire architectural blue curtain wall (ZERO ugly vertical stripes!)
      with crisp slender mullions strictly aligned to 1F & L2 flute module."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    stone = s['CenterEntryStone']
    sign_slot = s['CenterSignGlow']
    glow_int = s['CenterInteriorGlow']

    z_split = 4.05
    # 1. Ground-floor 1F flagship storefronts (z=0..4.05m)
    if is_north:
        if L >= 10.0:
            # Main North Wing (edge [1], L=15.03m): MITHRIDATE (0..8.1m) + % ARABICA (8.1..15.0m)
            split_x = L * 0.54
            _flagship_storefront(mesh, 'NWMithridate', a, u, n, 0.05, split_x - 0.05, z_split, 3.20, 'mithridate', s, fascia_h=0.92, door_side='center')
            _flagship_storefront(mesh, 'NWArabica', a, u, n, split_x + 0.05, L - 0.05, z_split, 3.00, 'arabica', s, fascia_h=0.92, door_side='right')
        else:
            # North Chamfer (edge [2], L=5.48m): Distinct PARCOIN designer flagship (ZERO duplicate % ARABICA!)
            _flagship_storefront(mesh, 'NWParcoinChamfer', a, u, n, 0.05, L - 0.05, z_split, 2.40, 'parcoin', s, fascia_h=0.92, door_side='left')
    else:
        # South Wing (edge [5], L=20.96m):
        # CRITICAL: Stop recessed cavities at x_safe = L - 2.35m (18.61m) so depth=2.80m stays +0.78m INSIDE
        # the acute 62-deg corner at (-52.93, 19.82) -> 100% eliminates the red-circled clipping bug!
        x_safe = L - 2.35
        split_x = x_safe * 0.50
        _flagship_storefront(mesh, 'NWXSpace', a, u, n, 0.08, split_x - 0.06, z_split, 2.80, 'xspace', s, fascia_h=0.92, door_side='center')
        _flagship_storefront(mesh, 'NWMStand', a, u, n, split_x + 0.06, x_safe, z_split, 2.80, 'mstand', s, fascia_h=0.92, door_side='left')
        # Sleek solid champagne & dark-granite SW corner pier sealing [x_safe..L] cleanly into the arcade!
        slab(mesh, 'SWCornerPierBase', a, u, n, x_safe, L + 0.08, 0.0, 0.40, -0.35, 0.22, stone)
        slab(mesh, 'SWCornerPierBody', a, u, n, x_safe, L + 0.08, 0.40, z_split, -0.35, 0.20, fin)
        for k in range(3):
            fx = x_safe + 0.45 + k * 0.65
            if fx < L - 0.15:
                slab(mesh, 'SWCornerPierFlute', a, u, n, fx - 0.06, fx + 0.06, 0.42, z_split - 0.04, 0.18, 0.26, steel)

    # 2. Upper 2F Seamless Royal-Sapphire Architectural Blue Curtain Wall (z=4.05..8.50m)
    slab(mesh, 'WestPlazaBannerBack', a, u, n, 0.0, L, z_split, 8.50, -0.22, 0.02, steel)
    banner_tile = 'plaza_blue_banner_l' if is_north else 'plaza_blue_banner_r'
    band_z0, band_z1 = z_split + 0.08, 8.40
    band_h = band_z1 - band_z0
    if L >= 8.0:
        banner_w = min(L - 0.20, band_h * tile_aspect(banner_tile))
        bx0 = (L - banner_w) * 0.5
        bx1 = bx0 + banner_w
        if bx0 > 0.06:
            _sign_quad(mesh, 'WestPlazaBlueFlankL', a, u, n, 0.04, bx0 + 0.02, band_z0, band_z1, 0.06, 'plaza_blue_clean', sign_slot)
        if L - bx1 > 0.06:
            _sign_quad(mesh, 'WestPlazaBlueFlankR', a, u, n, bx1 - 0.02, L - 0.04, band_z0, band_z1, 0.06, 'plaza_blue_clean', sign_slot)
        _sign_quad(mesh, 'WestPlazaBlueBanner', a, u, n, bx0, bx1, band_z0, band_z1, 0.07, banner_tile, sign_slot)
    else:
        _sign_quad(mesh, 'WestPlazaBlueChamfer', a, u, n, 0.04, L - 0.04, band_z0, band_z1, 0.07, 'plaza_blue_clean', sign_slot)

    # Crisp thin champagne-silver frame lines & aligned vertical glazing joints (exact 1:4 subdivision of L2 flutes!)
    slab(mesh, 'WestPlazaMidTrim', a, u, n, 0.0, L, z_split - 0.04, z_split + 0.10, -0.02, 0.22, fin)
    slab(mesh, 'WestPlazaTopTrim', a, u, n, 0.0, L, 8.38, 8.54, -0.02, 0.22, fin)
    n_mull = max(2, round(L / 2.90))
    for j in range(n_mull + 1):
        fx = L * j / n_mull
        slab(mesh, 'WestPlazaBandJoint', a, u, n, fx - 0.036, fx + 0.036, band_z0, band_z1, 0.06, 0.15, fin)
    slab(mesh, 'WestPlazaTopCove', a, u, n, 0.25, L - 0.25, 8.30, 8.38, 0.08, 0.20, glow_int)


def _build_metro_arcade(mesh, arcade_edges, s):
    """Luxury commercial architectural fit-out of the recessed Metro A Arcade (retail_ground edges [6,7,8]):
    Temporarily suspends mesh.portals so slab() does NOT carve away the arcade's own perimeter walls or
    illuminated coffered ceiling (all walls sit on the outer arcade boundary, 100% clear of str_metro_a
    and all 3 POI markers!)."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']
    sign = s['CenterSignGlow']

    z_mid = 4.35
    z_ceil = 8.15

    previous_portals = mesh.portals
    try:
        mesh.portals = []

        # 1. Full-span Bright Warm-Lit Coffered Champagne Ceiling over entire arcade (day AND night!)
        # Arcade local XY: x in [-54.4 .. -38.30], y in [7.12 .. 19.88]
        cx0, cx1 = -54.50, -38.28
        cy0, cy1 = 7.10, 19.90
        # Bright honed warm travertine ceiling backing slab sealing the arcade overhead cleanly up to z=8.56m
        _box(mesh, 'ArcadeCeilingBack', cx0, cx1, cy0, cy1, 8.32, 8.56, warm)
        # Clean slender champagne perimeter fascia along the west mouth (NO giant dark apron!)
        _box(mesh, 'ArcadeMouthFascia', cx0, cx0 + 0.34, cy0, cy1, 8.20, 8.56, fin)
        _box(mesh, 'ArcadeMouthCove', cx0 + 0.34, cx0 + 0.62, cy0 + 0.35, cy1 - 0.35, 8.14, 8.22, glow)
        # Sculpted champagne-aluminum linear architectural ceiling baffles (20 crisp slats)
        n_baf = 20
        for k in range(n_baf):
            by = cy0 + 0.40 + (cy1 - cy0 - 0.80) * k / (n_baf - 1)
            _box(mesh, 'ArcadeCeilBaffle', cx0 + 0.55, cx1 - 0.25, by - 0.032, by + 0.032, 8.18, 8.33, fin)
        # 3 WIDE continuous recessed 3000K architectural linear light troughs proud of baffles (bright day & night!)
        for ly in (9.40, 13.50, 17.60):
            _box(mesh, 'ArcadeCeilLightTrough', cx0 + 0.90, cx1 - 0.70, ly - 0.22, ly + 0.22, 8.12, 8.20, glow)
        # Transverse champagne/bronze ceiling beams dividing the arcade into 4 rhythmic architectural bays
        for k in range(5):
            bx = cx0 + 0.60 + (cx1 - cx0 - 0.90) * k / 4.0
            _box(mesh, 'ArcadeCeilCrossBeam', bx - 0.11, bx + 0.11, cy0 + 0.08, cy1 - 0.08, 8.15, 8.34, steel)
        # 12 warm luminous architectural ceiling coffer panels across the arcade bays
        for ix in range(4):
            dx = cx0 + 2.40 + ix * 3.65
            for iy in (11.45, 15.55):
                _box(mesh, 'ArcadeCeilDownlight', dx - 0.34, dx + 0.34, iy - 0.34, iy + 0.34, 8.12, 8.19, glow)

        # 2. Solid Watertight Refined Architectural Walls on North [6], East Back [7], and South [8]
        for a, u, n, L in arcade_edges:
            is_east_back = n.x < -0.90
            is_north_wall = n.y < -0.90
            # Solid watertight limestone backing spanning full height 0..8.55m so ZERO sky can ever leak through!
            slab(mesh, 'ArcadeWallSolidSeal', a, u, n, -0.15, L + 0.15, 0.0, 8.56, -0.32, 0.02, warm)
            # Grounded dark-granite skirting & warm honed-limestone wall cladding
            slab(mesh, 'ArcadeWallSkirt', a, u, n, 0.0, L, 0.0, 0.34, -0.04, 0.09, stone)
            slab(mesh, 'ArcadeWallLower', a, u, n, 0.0, L, 0.34, z_mid, -0.04, 0.05, warm)
            slab(mesh, 'ArcadeWallMidBand', a, u, n, 0.0, L, z_mid - 0.06, z_mid + 0.16, -0.02, 0.18, fin)
            slab(mesh, 'ArcadeWallMidCove', a, u, n, 0.35, L - 0.35, z_mid - 0.14, z_mid - 0.06, 0.06, 0.16, glow)
            # Upper architectural champagne fluted aluminum wall (z_mid..z_ceil) + top warm grazing cove
            slab(mesh, 'ArcadeWallUpperBack', a, u, n, 0.0, L, z_mid + 0.16, z_ceil + 0.25, -0.04, 0.07, fin)
            slab(mesh, 'ArcadeWallTopCove', a, u, n, 0.35, L - 0.35, z_ceil - 0.14, z_ceil - 0.04, 0.08, 0.20, glow)
            if _detailed():
                nf = max(6, round(L / 0.72))
                for k in range(nf + 1):
                    fx = L * k / nf
                    slab(mesh, 'ArcadeWallUpperFlute', a, u, n, fx - 0.055, fx + 0.055, z_mid + 0.18, z_ceil - 0.06, 0.06, 0.18, fin)

            if is_east_back:
                for j in range(5):
                    px = L * j / 4.0
                    slab(mesh, 'ArcadeBackPilaster', a, u, n, px - 0.10, px + 0.10, 0.0, z_ceil, 0.02, 0.16, steel)
                slab(mesh, 'ArcadeBackFeatureFrame', a, u, n, 0.55, 2.85, 0.65, 3.85, 0.04, 0.15, steel)
                _sign_quad_fit(mesh, 'ArcadeBackFeatureArt', a, u, n, 1.70, 2.25, 2.05, 2.85, 0.17, 'arcade_gallery_b', sign)
                continue

            # North wall [6] & South wall [8]: 3 rhythmic satin-bronze framed illuminated gallery & display vitrines!
            x_start = 2.50 if is_north_wall else 1.50
            x_end = L - 1.15 if is_north_wall else L - 2.20
            span = x_end - x_start
            n_vit = 3
            bay_w = span / n_vit
            for j in range(n_vit + 1):
                px = x_start + j * bay_w
                slab(mesh, 'ArcadeWallPilaster', a, u, n, px - 0.12, px + 0.12, 0.0, z_mid + 0.06, 0.02, 0.17, steel)

            for j in range(n_vit):
                vx0 = x_start + j * bay_w + 0.34
                vx1 = x_start + (j + 1) * bay_w - 0.34
                vmid = (vx0 + vx1) * 0.5
                vw = vx1 - vx0
                if vw < 1.6:
                    continue
                slab(mesh, 'ArcadeVitFrameL', a, u, n, vx0 - 0.09, vx0 + 0.04, 0.38, 3.82, 0.04, 0.20, steel)
                slab(mesh, 'ArcadeVitFrameR', a, u, n, vx1 - 0.04, vx1 + 0.09, 0.38, 3.82, 0.04, 0.20, steel)
                slab(mesh, 'ArcadeVitFrameBot', a, u, n, vx0 - 0.09, vx1 + 0.09, 0.32, 0.44, 0.04, 0.22, steel)
                slab(mesh, 'ArcadeVitFrameTop', a, u, n, vx0 - 0.09, vx1 + 0.09, 3.76, 3.92, 0.04, 0.24, steel)
                slab(mesh, 'ArcadeVitGlow', a, u, n, vx0 + 0.06, vx1 - 0.06, 3.66, 3.76, 0.08, 0.18, glow)
                art_tile = 'arcade_gallery_a' if (j + (0 if is_north_wall else 1)) % 2 == 0 else 'arcade_gallery_b'
                if j == 1:
                    _sign_quad(mesh, 'ArcadeVitBack', a, u, n, vx0 + 0.04, vx1 - 0.04, 0.44, 3.68, 0.08, 'boutique_gallery_warm', sign)
                    slab(mesh, 'ArcadeVitPed', a, u, n, vmid - 0.72, vmid + 0.72, 0.44, 1.18, 0.08, 0.16, fin)
                else:
                    slab(mesh, 'ArcadeVitDarkBack', a, u, n, vx0 + 0.04, vx1 - 0.04, 0.44, 3.68, 0.05, 0.08, steel)
                    _sign_quad_fit(mesh, 'ArcadeVitPoster', a, u, n, vmid, 2.06, vw - 0.24, 3.08, 0.10, art_tile, sign)
                _glass_pane(mesh, 'ArcadeVitGlass', a, u, n, vx0 + 0.04, vx1 - 0.04, 0.44, 3.76, 0.19, clear)

        # 3. Clean Architectural Granite Paving Border & Quiet-Edge Benches (100% clear of all 3 POIs!)
        _box(mesh, 'ArcadeFloorBorderN', -53.20, -42.80, 19.35, 19.82, 0.0, 0.025, stone)
        _box(mesh, 'ArcadeFloorBorderS', -53.20, -42.80, 7.17, 7.64, 0.0, 0.025, stone)
        for by0, by1 in ((18.75, 19.32), (7.68, 8.25)):
            _box(mesh, 'ArcadeBenchBase', -50.25, -47.65, by0 + 0.06, by1 - 0.06, 0.0, 0.36, steel)
            _box(mesh, 'ArcadeBenchTop', -50.40, -47.50, by0, by1, 0.36, 0.45, stone)
            _box(mesh, 'ArcadeBenchGlow', -50.15, -47.75, by0 + 0.08, by1 - 0.08, 0.06, 0.12, glow)
    finally:
        mesh.portals = previous_portals


def _build_four_seasons_hotel_arrival(mesh, a, u, n, L, ax, ay, canopy_cfg, s):
    """Build NE Four Seasons Hotel 9m coffered warm-lit canopy, recessed 4.8m glass lobby,
    dark granite FOUR SEASONS wall, and black cascading water feature (twilight_2024 & gp-05)."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    stone = s['CenterEntryStone']
    warm_stone = s['CenterWarmStone']
    glow_int = s['CenterInteriorGlow']
    cutout = s['CenterLogoCutoutGlow']

    start_w, end_w = canopy_cfg['wall_xy']
    ca = Vector((start_w[0] - ax, start_w[1] - ay, 0.0))
    cb = Vector((end_w[0] - ax, end_w[1] - ay, 0.0))
    c_len = (cb - ca).length
    cn = Vector((*canopy_cfg['outward_xy'], 0.0)).normalized()
    cu_wanted = Vector((-cn.y, cn.x, 0.0))
    if (cb - ca).dot(cu_wanted) < 0:
        ca, cb = cb, ca
    cu = (cb - ca) / c_len
    cn = Vector((cu.y, -cu.x, 0.0))

    d_proj = canopy_cfg['projection_m']
    z_sof = canopy_cfg['soffit_m']
    bays = canopy_cfg['bays']

    # 1. Flanking glazed/warm-stone hotel wings outside canopy zone
    t0 = max(0.0, min(L, (ca - a).dot(u)))
    t1 = max(0.0, min(L, (cb - a).dot(u)))
    lo_t, hi_t = min(t0, t1), max(t0, t1)
    for f0, f1, nm in ((0.15, lo_t - 0.15, 'HotelFlankS'), (hi_t + 0.15, L - 0.15, 'HotelFlankN')):
        if f1 - f0 > 2.5:
            _flagship_storefront(mesh, nm, a, u, n, f0, f1, 8.30, 2.80, 'yulian' if nm == 'HotelFlankS' else 'azabuya', s, fascia_h=0.95, double_height=True)

    # 2. Recessed 4.8m Double-Height Four Seasons Lobby behind single-sheet clear glass
    depth = 4.80
    h_lob = z_sof + 0.70
    stone_w = 5.80
    glass_x0 = 0.20
    glass_x1 = c_len - stone_w - 0.15
    slab(mesh, 'HotelEntryGraniteWall', ca, cu, cn, glass_x1, c_len + 0.10, 0.0, h_lob, -0.60, 0.24, stone)
    if _detailed():
        for rz in range(4, int(z_sof * 5)):
            zz = rz * 0.20
            if zz > z_sof - 0.15:
                break
            slab(mesh, 'HotelGraniteFlute', ca, cu, cn, glass_x1 + 0.18, c_len - 0.25, zz, zz + 0.06, 0.22, 0.29, steel)
    _sign_quad_fit(mesh, 'HotelEntryGoldLogo', ca, cu, cn, glass_x1 + stone_w * 0.48, 2.15, 2.85, 0.62, 0.32, 'four_seasons_wall', cutout)
    slab(mesh, 'HotelGraniteTopWash', ca, cu, cn, glass_x1 + 0.12, c_len - 0.18, z_sof - 0.18, z_sof - 0.08, 0.26, 0.42, glow_int)

    slab(mesh, 'HotelLobbyFloor', ca, cu, cn, glass_x0, glass_x1, 0.0, 0.14, -depth - 0.15, 0.15, warm_stone)
    slab(mesh, 'HotelLobbyCeiling', ca, cu, cn, glass_x0, glass_x1, h_lob - 0.22, h_lob + 0.10, -depth - 0.15, 0.12, warm_stone)
    slab(mesh, 'HotelLobbyBackWall', ca, cu, cn, glass_x0, glass_x1, 0.14, h_lob, -depth - 0.20, -depth, warm_stone)
    slab(mesh, 'HotelLobbyCheekL', ca, cu, cn, glass_x0 - 0.18, glass_x0 + 0.08, 0.14, h_lob, -depth, 0.12, warm_stone)
    slab(mesh, 'HotelLobbyCheekR', ca, cu, cn, glass_x1 - 0.08, glass_x1 + 0.16, 0.14, h_lob, -depth, 0.12, warm_stone)
    mid_g = (glass_x0 + glass_x1) * 0.50
    slab(mesh, 'HotelLobbyGoldenFeature', ca, cu, cn, mid_g - 3.60, mid_g + 3.60, 0.14, h_lob - 0.25, -depth + 0.06, -depth + 0.42, glow_int)
    if _detailed():
        for side_s in (-1.0, 1.0):
            for k in range(8):
                fx = mid_g + side_s * (3.95 + k * 0.95)
                if glass_x0 + 0.4 < fx < glass_x1 - 0.4:
                    slab(mesh, 'HotelLobbyWallRib', ca, cu, cn, fx - 0.06, fx + 0.06, 0.14, h_lob - 0.25, -depth + 0.04, -depth + 0.24, fin)
    for c_d in (-depth * 0.72, -depth * 0.36):
        slab(mesh, 'HotelLobbyCeilCove', ca, cu, cn, glass_x0 + 0.8, glass_x1 - 0.8, h_lob - 0.28, h_lob - 0.20, c_d, c_d + 0.18, glow_int)

    _glass_pane(mesh, 'HotelLobbyCurtainGlass', ca, cu, cn, glass_x0 + 0.06, glass_x1 - 0.06, 0.14, z_sof - 0.06, 0.04, clear)
    n_mull = max(4, round((glass_x1 - glass_x0) / 2.90))
    for j in range(n_mull + 1):
        mx = glass_x0 + (glass_x1 - glass_x0) * j / n_mull
        slab(mesh, 'HotelLobbyMullion', ca, cu, cn, mx - 0.048, mx + 0.048, 0.14, z_sof, -0.06, 0.14, steel)
    door_w, door_h = 5.40, 3.20
    slab(mesh, 'HotelDoorHeader', ca, cu, cn, mid_g - door_w * 0.5, mid_g + door_w * 0.5, door_h - 0.18, door_h + 0.08, -0.35, 0.22, steel)
    for sx in (-door_w * 0.5, -1.55, 1.55, door_w * 0.5):
        slab(mesh, 'HotelDoorJamb', ca, cu, cn, mid_g + sx - 0.06, mid_g + sx + 0.06, 0.14, door_h, -0.22, 0.20, steel)

    # 3. 9.0m Deep Dark Steel Coffered Canopy with 10 Warm-Lit Louver Bays
    z_top = z_sof + 0.68
    slab(mesh, 'HotelCanopyFrontFascia', ca, cu, cn, -0.22, c_len + 0.22, z_sof, z_top, d_proj - 0.42, d_proj + 0.12, steel)
    slab(mesh, 'HotelCanopyTopLip', ca, cu, cn, -0.30, c_len + 0.30, z_top - 0.14, z_top + 0.06, d_proj - 0.10, d_proj + 0.26, steel)
    slab(mesh, 'HotelCanopyRearHeader', ca, cu, cn, -0.22, c_len + 0.22, z_sof, z_top, -0.05, 1.45, steel)
    for sx in (-0.22, c_len - 0.18):
        slab(mesh, 'HotelCanopyEndBeam', ca, cu, cn, sx, sx + 0.40, z_sof, z_top, -0.05, d_proj + 0.12, steel)
    slab(mesh, 'HotelCanopyInnerSoffit', ca, cu, cn, 0.15, c_len - 0.15, z_sof + 0.02, z_sof + 0.22, 0.0, 2.25, steel)

    bay_w = c_len / bays
    for i in range(bays + 1):
        bx = i * bay_w
        slab(mesh, 'HotelCanopyBeam', ca, cu, cn, bx - 0.20, bx + 0.20, z_sof, z_top, 0.0, d_proj, steel)
        if i < bays:
            x_in0, x_in1 = bx + 0.26, (i + 1) * bay_w - 0.26
            d_in0, d_in1 = 2.35, d_proj - 0.52
            _horiz_glass_pane(mesh, 'HotelCanopySkylight', ca, cu, cn, x_in0, x_in1, d_in0, d_in1, z_top - 0.08, clear)
            cove_z0, cove_z1 = z_sof + 0.16, z_sof + 0.26
            slab(mesh, 'HotelCofferGlowL', ca, cu, cn, x_in0, x_in0 + 0.11, cove_z0, cove_z1, d_in0, d_in1, glow_int)
            slab(mesh, 'HotelCofferGlowR', ca, cu, cn, x_in1 - 0.11, x_in1, cove_z0, cove_z1, d_in0, d_in1, glow_int)
            slab(mesh, 'HotelCofferGlowF', ca, cu, cn, x_in0, x_in1, cove_z0, cove_z1, d_in1 - 0.11, d_in1, glow_int)
            slab(mesh, 'HotelCofferGlowB', ca, cu, cn, x_in0, x_in1, cove_z0, cove_z1, d_in0, d_in0 + 0.11, glow_int)
            if _detailed():
                for lj in range(10):
                    ld = d_in0 + (d_in1 - d_in0) * (lj + 0.5) / 10.0
                    slab(mesh, 'HotelCofferLouver', ca, cu, cn, x_in0 + 0.08, x_in1 - 0.08, z_sof + 0.34, z_sof + 0.40, ld - 0.035, ld + 0.035, fin)
            slab(mesh, 'HotelInnerDownlight', ca, cu, cn, bx + 0.80, (i + 1) * bay_w - 0.80, z_sof - 0.01, z_sof + 0.03, 1.05, 1.22, glow_int)

    # 4. Foreground Black Granite Cascading Water-Wall Feature
    wf_x0, wf_x1 = glass_x0 + 3.5, glass_x1 - 3.5
    if wf_x1 - wf_x0 > 6.0:
        slab(mesh, 'HotelWaterFeatureWall', ca, cu, cn, wf_x0, wf_x1, 0.0, 1.08, 6.40, 7.25, stone)
        slab(mesh, 'HotelWaterBasin', ca, cu, cn, wf_x0 - 0.35, wf_x1 + 0.35, 0.0, 0.18, 6.10, 7.55, stone)
        slab(mesh, 'HotelWaterBaseGlow', ca, cu, cn, wf_x0 - 0.25, wf_x1 + 0.25, 0.16, 0.24, 7.25, 7.45, glow_int)


def _build_south_office_lobby(mesh, part, s):
    """Photo-matched South Office & Commercial Main Lobby (030 / 025 / 031) with single-sheet clear glass."""
    data = part['surveyed_office_doors']
    ax, ay = part['_anchor']
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    stone = s['CenterEntryStone']
    clear = s['CenterFritGlass']
    glow_int = s['CenterInteriorGlow']

    u = Vector((1.0, 0.1, 0.0)).normalized()
    n = Vector((u.y, -u.x, 0.0))

    def local(xy):
        return Vector((xy[0] - ax, xy[1] - ay, 0.0))

    previous = mesh.portals
    try:
        mesh.portals = []
        for xy, width in zip(data['columns_xy'], data['column_widths_m']):
            pt = local(xy)
            slab(mesh, 'OfficeEntranceStonePier', pt, u, n, -width * 0.5, width * 0.5, 0.0, 8.45, -1.05, 0.10, stone)

        first_left = local(data['openings_xy'][0][0])
        last_right = local(data['openings_xy'][-1][1])
        total_span = (last_right - first_left).length
        depth_lob = 4.50
        z_lob = 8.45
        slab(mesh, 'RecessedLobbyFloor', first_left, u, n, -0.20, total_span + 0.20, 0.0, 0.04, -depth_lob, 0.06, stone)
        slab(mesh, 'RecessedLobbyCeiling', first_left, u, n, -0.20, total_span + 0.20, z_lob - 0.16, z_lob + 0.08, -depth_lob, 0.08, stone)
        for j in range(8):
            x0 = total_span * j / 8.0 + 0.02
            x1 = total_span * (j + 1) / 8.0 - 0.02
            slab(mesh, 'OfficeLobbyWarmPanel', first_left, u, n, x0, x1, 0.04, z_lob - 0.16, -depth_lob, -depth_lob + 0.08, stone)
        desk_x0, desk_x1 = total_span * 0.58, total_span * 0.84
        slab(mesh, 'OfficeLobbyWarmPanel', first_left, u, n, desk_x0, desk_x1, 0.04, 1.08, -depth_lob + 1.15, -depth_lob + 1.85, stone)
        for k in range(5):
            cx = total_span * (k + 0.5) / 5.0
            slab(mesh, 'OfficeLobbyCeilCove', first_left, u, n, cx - 0.08, cx + 0.08, z_lob - 0.22, z_lob - 0.15, -depth_lob + 0.45, -0.35, glow_int)

        z_lintel = data['lintel_m']
        _glass_pane(mesh, 'OfficeUpperLobbyGlass', first_left, u, n, 0.0, total_span, z_lintel + 0.05, z_lob - 0.14, 0.04, clear)
        n_um = max(6, round(total_span / 2.20))
        for j in range(n_um + 1):
            mx = total_span * j / n_um
            slab(mesh, 'OfficeUpperMullion', first_left, u, n, mx - 0.042, mx + 0.042, z_lintel, z_lob, -0.05, 0.10, steel)

        for left, right in data['openings_xy']:
            a = local(left)
            L = (local(right) - a).length
            z = z_lintel
            r = data['drum_diameter_m'] * 0.5
            slab(mesh, 'RevolvingDoorLintel', a, u, n, 0.0, L, z - 0.18, z + 0.07, -0.34, 0.08, steel)
            _glass_pane(mesh, 'DoorSidelightGlassL', a, u, n, 0.06, L * 0.5 - r - 0.04, 0.06, z - 0.18, -0.22, clear)
            _glass_pane(mesh, 'DoorSidelightGlassR', a, u, n, L * 0.5 + r + 0.04, L - 0.06, 0.06, z - 0.18, -0.22, clear)

            hub = a + u * (L * 0.5) - n * 0.39
            tube(mesh, 'RevolvingSpindle', [(*(hub + UP * 0.04), 0.056), (*(hub + UP * (z - 0.24)), 0.056)], steel, sides=14)
            for side in (-1, 1):
                x = L * 0.5 + side * r
                slab(mesh, 'DoorSidelightJamb', a, u, n, x - 0.045, x + 0.045, 0.04, z - 0.18, -0.28, -0.18, steel)
                for j in range(10):
                    t0 = math.radians(-52.0 + 104.0 * j / 10.0)
                    t1 = math.radians(-52.0 + 104.0 * (j + 1) / 10.0)
                    q0 = hub + u * (side * r * math.cos(t0)) + n * (r * math.sin(t0))
                    q1 = hub + u * (side * r * math.cos(t1)) + n * (r * math.sin(t1))
                    for h in (0.09, z - 0.23):
                        mould(mesh, 'CurvedDoorTrack', q0 + UP * h, q1 + UP * h, 0.066, 0.063, steel, n, 8)
                    seg_v = q1 - q0
                    seg_l = seg_v.length
                    if seg_l > 0.01:
                        su = seg_v / seg_l
                        sn = Vector((su.y, -su.x, 0.0))
                        _glass_pane(mesh, 'DrumCurvedGlass', q0, su, sn, 0.0, seg_l, 0.10, z - 0.24, 0.0, clear)
                    if j in (0, 5, 9):
                        mould(mesh, 'DrumGlassEdge', q0 + UP * 0.08, q0 + UP * (z - 0.22), 0.046, 0.046, steel, n, 8)
            for j in range(3):
                t = math.radians(21.0 + 120.0 * j)
                v = u * math.cos(t) + n * math.sin(t)
                side_n = Vector((v.y, -v.x, 0.0))
                _glass_pane(mesh, 'TintedGlassTurningWing', hub, v, side_n, 0.10, r - 0.09, 0.10, z - 0.26, 0.0, clear)
                slab(mesh, 'TurningWingStile', hub, v, side_n, r - 0.10, r - 0.055, 0.07, z - 0.23, -0.028, 0.028, fin)
    finally:
        mesh.portals = previous


def _build_south_office_canopy(mesh, canopy_cfg, ax, ay, s):
    """Build surveyed 4.3m upturned silver & louver south office entrance canopy with recessed warm slots (030/025)."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    glow_int = s['CenterInteriorGlow']

    start, end = canopy_cfg['wall_xy']
    a = Vector((start[0] - ax, start[1] - ay, 0.0))
    b = Vector((end[0] - ax, end[1] - ay, 0.0))
    L = (b - a).length
    u = (b - a) / L
    n = Vector((*canopy_cfg['outward_xy'], 0.0)).normalized()
    d = canopy_cfg['projection_m']
    z = canopy_cfg['soffit_m']
    bays = canopy_cfg['bays']

    first_vertex = len(mesh.vertices)
    for i in range(bays):
        cover = d * 0.58
        x0 = L * i / bays + 0.05
        x1 = L * (i + 1) / bays - 0.05
        slab(mesh, 'OfficeCanopyInnerSoffit', a, u, n, x0, x1, z + 0.12, z + 0.26, 0.0, cover, fin)
        mid_x = (x0 + x1) * 0.5
        slab(mesh, 'OfficeCanopyLightSlot', a, u, n, mid_x - 0.06, mid_x + 0.06, z + 0.09, z + 0.14, 0.35, cover - 0.20, glow_int)
        for j in range(7):
            depth = cover + (d - cover) * (j + 0.5) / 7.0
            slab(mesh, 'OfficeCanopyLouver', a, u, n, x0, x1, z + 0.11, z + 0.21, depth - 0.042, depth + 0.042, steel)
    for i in range(bays + 1):
        p0 = a + u * (i * L / bays) + UP * z
        mould(mesh, 'OfficeCanopyOutrigger', p0, p0 + n * d, 0.16, 0.22, steel, UP, 10)
    mould(mesh, 'OfficeCanopyOuterFascia', a + n * d + UP * z, b + n * d + UP * z, 0.24, 0.20, fin, n, 10)

    rise = canopy_cfg.get('front_rise_m', 0.0)
    if rise:
        for j in range(first_vertex, len(mesh.vertices)):
            v = Vector(mesh.vertices[j])
            depth = max(0.0, min(d, (v - a).dot(n)))
            mesh.vertices[j] = (v.x, v.y, v.z + rise * depth / d)


def _build_vivienne_salon(mesh, group, a, u, n, x0, x1, z_top, depth, s):
    """Double-height Vivienne Westwood Zhejiang Flagship gilded salon behind crystal-clear glass."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']
    sign = s['CenterSignGlow']
    cutout = s['CenterLogoCutoutGlow']

    L = x1 - x0
    mid = (x0 + x1) * 0.5
    slab(mesh, group + 'Floor', a, u, n, x0, x1, 0.0, 0.14, -depth - 0.12, 0.12, warm)
    slab(mesh, group + 'Ceiling', a, u, n, x0, x1, z_top - 0.16, z_top + 0.06, -depth - 0.12, 0.12, warm)
    slab(mesh, group + 'BackSeal', a, u, n, x0, x1, 0.12, z_top, -depth - 0.20, -depth, warm)
    slab(mesh, group + 'SideL', a, u, n, x0, x0 + 0.16, 0.12, z_top, -depth, 0.10, warm)
    slab(mesh, group + 'SideR', a, u, n, x1 - 0.16, x1, 0.12, z_top, -depth, 0.10, warm)

    # Rich gilded heritage boiserie wall on both 1F and 2F
    _sign_quad(mesh, group + 'Wall1F', a, u, n, x0 + 0.16, x1 - 0.16, 0.14, 4.10, -depth + 0.03, 'vw_salon_wall', sign)
    _sign_quad(mesh, group + 'Wall2F', a, u, n, x0 + 0.16, x1 - 0.16, 4.40, z_top - 0.18, -depth + 0.03, 'vw_salon_wall', sign)
    # 2F mezzanine slab + glass rail + warm underside glow
    slab(mesh, group + 'MezzSlab', a, u, n, x0 + 0.14, x1 - 0.14, 4.10, 4.42, -depth, -depth * 0.35, warm)
    slab(mesh, group + 'MezzCove', a, u, n, x0 + 0.30, x1 - 0.30, 4.02, 4.10, -depth * 0.85, -depth * 0.42, glow)
    _glass_pane(mesh, group + 'MezzRail', a, u, n, x0 + 0.16, x1 - 0.16, 4.42, 5.45, -depth * 0.37, clear)
    slab(mesh, group + 'MezzHandrail', a, u, n, x0 + 0.16, x1 - 0.16, 5.43, 5.50, -depth * 0.40, -depth * 0.34, fin)
    # 1F & 2F warm glowing ceiling troughs
    slab(mesh, group + 'TopCove1', a, u, n, x0 + 0.35, x1 - 0.35, z_top - 0.24, z_top - 0.16, -depth * 0.72, -depth * 0.30, glow)
    # 1F couture display racks & gilded display tables
    n_bay = max(2, min(4, round(L / 3.2)))
    for k in range(n_bay):
        bx = x0 + L * (k + 0.5) / n_bay
        slab(mesh, group + 'Table', a, u, n, bx - 0.65, bx + 0.65, 0.14, 0.84, -depth * 0.62, -depth * 0.26, fin)
        slab(mesh, group + 'Rack', a, u, n, bx - 0.60, bx + 0.60, 1.88, 1.94, -depth * 0.82, -depth * 0.74, fin)

    # Crystal-clear double-height storefront glass + aligned 2.90m slender mullions
    _glass_pane(mesh, group + 'Glass', a, u, n, x0 + 0.06, x1 - 0.06, 0.16, z_top - 0.08, 0.04, clear)
    slab(mesh, group + 'Sill', a, u, n, x0, x1, 0.0, 0.22, -0.06, 0.14, steel)
    slab(mesh, group + 'MidTransom', a, u, n, x0, x1, 4.18, 4.34, -0.05, 0.14, fin)
    bays = max(3, round(L / 2.85))
    for j in range(bays + 1):
        mx = x0 + L * j / bays
        slab(mesh, group + 'Mullion', a, u, n, mx - 0.045, mx + 0.045, 0.12, z_top, -0.06, 0.14, steel)

    # Signature gold Saturn Orb + Vivienne Westwood cutouts at L1 & L2
    _sign_quad_fit(mesh, group + 'LogoL1', a, u, n, mid, 3.85, min(L * 0.48, 5.40), 1.15, 0.22, 'vivienne_sign', cutout)
    _sign_quad_fit(mesh, group + 'LogoL2', a, u, n, mid, 6.75, min(L * 0.52, 5.80), 1.24, 0.22, 'vivienne_sign', cutout)


def _build_se_vivienne_and_east_street(mesh, a, u, n, L, is_south_return, s):
    """Build SE Corner Vivienne Westwood double-height flagship + East Zhongshan N Rd flagship boutiques."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    warm = s['CenterWarmStone']
    clear = s['CenterFritGlass']
    glow = s['CenterInteriorGlow']
    cutout = s['CenterLogoCutoutGlow']

    if is_south_return:
        _build_vivienne_salon(mesh, 'VWSouth', a, u, n, 0.08, L - 0.08, 8.35, 3.20, s)
        slab(mesh, 'VWTopFasciaS', a, u, n, 0.0, L, 8.32, 8.56, -0.04, 0.24, fin)
        return

    # [0..16.5m]: Vivienne Westwood east return
    vw_end = 16.50
    _build_vivienne_salon(mesh, 'VWEast', a, u, n, 0.08, vw_end - 0.12, 8.35, 3.20, s)

    # [16.5..29.5m]: Grand Double-Height Transparent East Commercial Entry Atrium (reverse-night focal portal!)
    ent_end = 29.50
    slab(mesh, 'EastEntryPierL', a, u, n, vw_end - 0.12, vw_end + 0.50, 0.0, 8.50, -0.22, 0.28, warm)
    slab(mesh, 'EastEntryPierR', a, u, n, ent_end - 0.50, ent_end + 0.15, 0.0, 8.50, -0.22, 0.28, warm)
    ex0, ex1 = vw_end + 0.50, ent_end - 0.50
    edepth = 4.40
    slab(mesh, 'EastEntryFloor', a, u, n, ex0, ex1, 0.0, 0.12, -edepth, 0.15, warm)
    slab(mesh, 'EastEntryBack', a, u, n, ex0, ex1, 0.12, 8.35, -edepth - 0.16, -edepth, warm)
    slab(mesh, 'EastEntrySideL', a, u, n, ex0, ex0 + 0.16, 0.12, 8.35, -edepth, 0.10, warm)
    slab(mesh, 'EastEntrySideR', a, u, n, ex1 - 0.16, ex1, 0.12, 8.35, -edepth, 0.10, warm)
    slab(mesh, 'EastEntryCeil', a, u, n, ex0, ex1, 8.15, 8.38, -edepth, 0.15, warm)
    slab(mesh, 'EastEntryCeilGlow1', a, u, n, ex0 + 0.40, ex1 - 0.40, 8.06, 8.15, -edepth * 0.72, -edepth * 0.48, glow)
    slab(mesh, 'EastEntryCeilGlow2', a, u, n, ex0 + 0.40, ex1 - 0.40, 8.06, 8.15, -1.30, -0.50, glow)
    for cx in (ex0 + 2.20, ex1 - 2.20):
        _cylinder(mesh, 'EastEntryCol', a + u * cx - n * 2.10, 0.12, 8.18, 0.30, warm, 14)
    _glass_pane(mesh, 'EastEntryGlass', a, u, n, ex0 + 0.06, ex1 - 0.06, 0.12, 8.18, 0.06, clear)
    for j in range(1, 4):
        mx = ex0 + (ex1 - ex0) * j / 4.0
        slab(mesh, 'EastEntryMullion', a, u, n, mx - 0.045, mx + 0.045, 0.12, 8.18, -0.05, 0.12, steel)
    slab(mesh, 'EastEntryDoorHead', a, u, n, ex0, ex1, 3.20, 3.36, -0.06, 0.14, fin)
    _sign_quad_fit(mesh, 'EastEntryHCLogo', a, u, n, (ex0 + ex1) * 0.5, 6.20, 3.80, 1.90, 0.16, 'hc_lobby_vertical', cutout)

    # [29.5..L]: Curated real Hangzhou Center flagship boutiques along Zhongshan N Rd
    east_brands = ('eng', 'yulian', 'mithridate', 'azabuya')
    cur = ent_end + 0.15
    idx = 0
    while cur < L - 3.5:
        nxt = min(L - 0.15, cur + 12.60)
        b_name = east_brands[idx % len(east_brands)]
        _flagship_storefront(
            mesh, f'EastFlagship_{idx}', a, u, n, cur, nxt - 0.25, 8.32, 2.80,
            b_name, s, fascia_h=1.05, door_side='center', double_height=True,
        )
        slab(mesh, f'EastPier_{idx}', a, u, n, nxt - 0.25, nxt + 0.12, 0.0, 8.50, -0.15, 0.26, warm)
        cur = nxt + 0.12
        idx += 1
    slab(mesh, 'EastGroundCornice', a, u, n, 0.0, L, 8.34, 8.56, -0.04, 0.24, fin)


def _build_north_street_ground(mesh, a, u, n, L, s):
    """Build Huancheng N Rd 1F flagship retail streetscape (L=81.11m, running East -> West)."""
    fin = s['CenterChampagneFin']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']

    north_brands = ('parcoin', 'eng', 'arabica', 'azabuya', 'yulian', 'mithridate')
    cur = 0.20
    idx = 0
    while cur < L - 3.5:
        bay_l = 13.40 if idx < 5 else (L - cur - 0.20)
        nxt = min(L - 0.20, cur + bay_l)
        b_name = north_brands[idx % len(north_brands)]
        _flagship_storefront(
            mesh, f'NorthFlagship_{idx}', a, u, n, cur, nxt - 0.30, 8.32, 2.80,
            b_name, s, fascia_h=1.05, door_side='center', double_height=True,
        )
        slab(mesh, f'NorthPier_{idx}', a, u, n, nxt - 0.30, nxt + 0.12, 0.0, 8.50, -0.15, 0.26, warm)
        cur = nxt + 0.12
        idx += 1
    slab(mesh, 'NorthGroundCornice', a, u, n, 0.0, L, 8.32, 8.56, -0.04, 0.24, fin)
    slab(mesh, 'NorthGroundCove', a, u, n, 0.40, L - 0.40, 8.20, 8.32, 0.06, 0.20, glow)


def _build_west_wing_south_ground(mesh, a, u, n, L, s):
    """Build edge [10] (south side of west wing, visible on right side of SW hero view) with clean
    architectural limestone piers, crystal-clear boutique bays & champagne louvers."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']

    slab(mesh, 'WestWingSPlinth', a, u, n, 0.0, L, 0.0, 0.45, -0.10, 0.22, stone)
    slab(mesh, 'WestWingSCornice', a, u, n, 0.0, L, 8.28, 8.54, -0.04, 0.24, fin)
    slab(mesh, 'WestWingSCove', a, u, n, 0.40, L - 0.40, 8.16, 8.28, 0.06, 0.18, glow)
    # 5 curated bays (distinct Hangzhou Center brands — ZERO M Stand duplication around SW corner!)
    n_bays = 5
    bw = L / n_bays
    brands = ('yulian', 'azabuya', 'eng')
    b_i = 0
    for j in range(n_bays):
        bx0 = j * bw + 0.24
        bx1 = (j + 1) * bw - 0.24
        slab(mesh, 'WestWingSPier', a, u, n, j * bw - 0.24, j * bw + 0.24, 0.0, 8.32, -0.15, 0.24, warm)
        if j in (0, 2, 4):
            _flagship_storefront(
                mesh, f'WestWingSShop_{j}', a, u, n, bx0, bx1, 8.28, 1.85,
                brands[b_i % len(brands)], s, fascia_h=0.95, door_side='center', double_height=True,
            )
            b_i += 1
        else:
            slab(mesh, 'WestWingSLouverBack', a, u, n, bx0, bx1, 0.45, 8.28, -0.12, 0.08, steel)
            if _detailed():
                for k in range(12):
                    lx = bx0 + (bx1 - bx0) * (k + 0.5) / 12.0
                    slab(mesh, 'WestWingSLouverFin', a, u, n, lx - 0.045, lx + 0.045, 0.52, 8.20, 0.08, 0.22, fin)


def _build_sw_alley_ground(mesh, a, u, n, L, s):
    """Curated SW service-019 side facade (alternating clear showcases, louvers & warm soffit wash)."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    clear = s['CenterFritGlass']
    glow = s['CenterInteriorGlow']
    sign = s['CenterSignGlow']

    slab(mesh, 'SWAlleyPlinth', a, u, n, 0.0, L, 0.0, 0.55, 0.0, 0.24, stone)
    slab(mesh, 'SWAlleyCornice', a, u, n, 0.0, L, 8.26, 8.54, -0.02, 0.24, fin)
    slab(mesh, 'SWAlleyWashCove', a, u, n, 0.40, L - 0.40, 8.16, 8.26, 0.04, 0.16, glow)
    bays = max(2, round(L / 6.2))
    bw = L / bays
    for j in range(bays):
        x0 = j * bw + 0.25
        x1 = (j + 1) * bw - 0.25
        slab(mesh, 'SWAlleyPier', a, u, n, j * bw - 0.18, j * bw + 0.18, 0.0, 8.35, -0.02, 0.22, warm)
        if j % 2 == 0:
            slab(mesh, 'SWAlleyWinBack', a, u, n, x0, x1, 0.55, 4.25, -0.80, -0.68, warm)
            _sign_quad(mesh, 'SWAlleyWinArt', a, u, n, x0 + 0.10, x1 - 0.10, 0.65, 4.15, -0.66, 'boutique_gallery_warm', sign)
            slab(mesh, 'SWAlleyWinGlow', a, u, n, x0 + 0.15, x1 - 0.15, 4.05, 4.20, -0.55, -0.15, glow)
            _glass_pane(mesh, 'SWAlleyWinGlass', a, u, n, x0 + 0.04, x1 - 0.04, 0.55, 4.25, 0.06, clear)
            slab(mesh, 'SWAlleyMidBand', a, u, n, x0, x1, 4.25, 4.55, 0.0, 0.20, fin)
        else:
            slab(mesh, 'SWAlleyLouverFrame', a, u, n, x0, x1, 0.55, 4.55, 0.0, 0.16, steel)
            if _detailed():
                for k in range(12):
                    lx = x0 + (x1 - x0) * (k + 0.5) / 12.0
                    slab(mesh, 'SWAlleyLouverFin', a, u, n, lx - 0.038, lx + 0.038, 0.65, 4.45, 0.08, 0.20, fin)


def _make_fold_fns(pid, ax, ay):
    """Shared surveyed tilted soffit elevation functions so glazed_lower_shopping meets upper boxes cleanly."""
    def prior_underside(y):
        t = max(0.0, min(1.0, (y + ay - 175.715) / 53.138))
        return 18.7 + 6.60 * t

    def underside(y):
        world_y = y + ay
        t = max(0.0, min(1.0, (world_y - 175.715) / 53.138))
        weight = 0.0 if pid == 'east_upper_retail' else max(0.0, min(1.0, (world_y - 163.5) / 12.215))
        return prior_underside(y) * (1.0 - weight) + (27.2 + 8.1 * t) * weight

    def fold(x, y, z):
        if abs(z - 15.2) > 0.005:
            return z
        d = x + ax - 145.854 + 0.0894 * (y + ay - 175.715)
        return underside(y) - 1.10 * max(0.0, 1.0 - abs(d - 9.5) / 9.5)

    return prior_underside, underside, fold


def _build_dining_interior(mesh, group, a, u, n, x0, x1, bz0, bz1, bdepth, bproj, s, with_sides=False):
    """Build a crystal-clear, warmly illuminated 3F upscaled dining pavilion (NO blocking wall inside!)
    with travertine/walnut interior, glowing ceiling coves, brass pendant lamps & window dining tables."""
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    clear = s['CenterFritGlass']
    stone = s['CenterEntryStone']
    warm = s['CenterWarmStone']
    glow = s['CenterInteriorGlow']
    sign = s['CenterSignGlow']

    L_box = x1 - x0
    if L_box < 2.0:
        return
    # Solid floor & roof slabs framing the dining pavilion
    slab(mesh, group + 'Floor', a, u, n, x0 - 0.06, x1 + 0.06, bz0 - 0.28, bz0 + 0.06, -bdepth - 0.12, bproj + 0.14, fin)
    slab(mesh, group + 'Roof', a, u, n, x0 - 0.06, x1 + 0.06, bz1 - 0.06, bz1 + 0.28, -bdepth - 0.12, bproj + 0.14, fin)
    # Recessed bright warm-stone back wall & end cheeks
    slab(mesh, group + 'BackWall', a, u, n, x0, x1, bz0, bz1, -bdepth - 0.16, -bdepth, warm)
    _sign_quad(mesh, group + 'BackArt', a, u, n, x0 + 0.18, x1 - 0.18, bz0 + 0.10, bz1 - 0.12, -bdepth + 0.03, 'boutique_gallery_warm', sign)
    slab(mesh, group + 'CheekL', a, u, n, x0 - 0.14, x0 + 0.08, bz0, bz1, -bdepth, 0.04, warm)
    slab(mesh, group + 'CheekR', a, u, n, x1 - 0.08, x1 + 0.14, bz0, bz1, -bdepth, 0.04, warm)

    # Rich warm 3000K interior ceiling lighting (2 continuous coves + soft exterior lip accents!)
    slab(mesh, group + 'IntCoveRear', a, u, n, x0 + 0.25, x1 - 0.25, bz1 - 0.14, bz1 - 0.06, -bdepth * 0.72, -bdepth * 0.36, glow)
    slab(mesh, group + 'IntCoveFront', a, u, n, x0 + 0.25, x1 - 0.25, bz1 - 0.14, bz1 - 0.06, bproj * 0.15, bproj * 0.65, glow)
    slab(mesh, group + 'ExtLipGlowTop', a, u, n, x0 + 0.20, x1 - 0.20, bz1 - 0.10, bz1 - 0.02, bproj - 0.10, bproj + 0.10, glow)
    slab(mesh, group + 'ExtLipGlowBot', a, u, n, x0 + 0.20, x1 - 0.20, bz0 - 0.32, bz0 - 0.25, bproj - 0.18, bproj + 0.08, glow)

    # 3D Window Dining Tables + Glowing Brass Pendant Globes (clearly readable from street at night!)
    n_tbl = max(2, round(L_box / 2.90))
    d_tbl = bproj - 1.15 if bproj > 1.2 else -bdepth * 0.45
    for k in range(n_tbl):
        tx = x0 + L_box * (k + 0.5) / n_tbl
        # Dining table & pedestal
        slab(mesh, group + 'TableTop', a, u, n, tx - 0.68, tx + 0.68, bz0 + 0.78, bz0 + 0.86, d_tbl - 0.45, d_tbl + 0.45, warm)
        slab(mesh, group + 'TablePed', a, u, n, tx - 0.12, tx + 0.12, bz0 + 0.06, bz0 + 0.78, d_tbl - 0.14, d_tbl + 0.14, stone)
        # Sculpted banquette booth dividers
        if k > 0:
            dx = x0 + L_box * k / n_tbl
            slab(mesh, group + 'BoothBack', a, u, n, dx - 0.12, dx + 0.12, bz0 + 0.06, bz0 + 1.28, d_tbl - 0.65, d_tbl + 0.40, stone)
        # Hanging brass & glowing warm globe pendant lamp above every dining table!
        pp = a + u * tx + n * d_tbl
        _cylinder(mesh, group + 'PendRod', pp, bz0 + 2.55, bz1 - 0.06, 0.026, steel, 6)
        _cylinder(mesh, group + 'PendShade', pp, bz0 + 2.34, bz0 + 2.56, 0.18, fin, 10)
        _cylinder(mesh, group + 'PendBulb', pp, bz0 + 2.20, bz0 + 2.36, 0.14, glow, 8)

    # Crystal-clear single-sheet front glass + aligned 2.90m mullions
    _glass_pane(mesh, group + 'FrontGlass', a, u, n, x0 + 0.06, x1 - 0.06, bz0 + 0.05, bz1 - 0.06, bproj, clear)
    for k in range(n_tbl + 1):
        mx = x0 + L_box * k / n_tbl
        slab(mesh, group + 'Mullion', a, u, n, mx - 0.048, mx + 0.048, bz0, bz1, bproj - 0.08, bproj + 0.08, steel)
    if with_sides and bproj > 0.25:
        _glass_pane(mesh, group + 'SideL', a + u * x0 + n * bproj, -n, -u, 0.06, bproj - 0.06, bz0 + 0.05, bz1 - 0.06, 0.0, clear)
        _glass_pane(mesh, group + 'SideR', a + u * x1, n, u, 0.06, bproj - 0.06, bz0 + 0.05, bz1 - 0.06, 0.0, clear)
        # Architectural champagne corner framing posts closing the protruding dining pavilion cleanly
        for cx in (x0, x1):
            slab(mesh, group + 'CornerPost', a, u, n, cx - 0.08, cx + 0.08, bz0 - 0.26, bz1 + 0.26, bproj - 0.10, bproj + 0.12, fin)
            slab(mesh, group + 'SideMidMull', a, u, n, cx - 0.05, cx + 0.05, bz0, bz1, bproj * 0.48 - 0.05, bproj * 0.48 + 0.05, steel)


def _lower_shopping_solid_opened(mesh, p, lower, stone, fold_fn, ax, ay):
    """Build glazed_lower_shopping solid core while SKIPPING:
    1) Bottom cap at z=8.50 (so it never slices through the 11.2m West Main Lobby Glass Box; the
       Metro A Arcade ceiling seals the arcade overhang cleanly).
    2) Raw opaque outer walls on all NW/SW articulated zones (so DiningBox, DiningRibbonN,
       WestLobbyBox upper glass, and SW corner dining return are 100% unobstructed & transparent!)."""
    for band in p['slices']:
        z0, z1 = band['z']
        for piece in band['pieces']:
            rings = piece['rings']
            flat = [v for r in rings for v in r]
            # Top roof cap only (meets upper cantilever/east podium cleanly)
            pts_top = [(x, y, fold_fn(x, y, z1)) for x, y in flat]
            mesh.add(p['id'] + '_top_cap', pts_top, list(piece['triangles']), [stone] * len(piece['triangles']))

            for ring in rings:
                loop = [Vector((x, y, 0.0)) for x, y in ring]
                area = sum(q1.x * q2.y - q2.x * q1.y for q1, q2 in zip(loop, loop[1:] + loop[:1]))
                if area < 0:
                    loop = loop[::-1]
                dist = 0.0
                for i, a in enumerate(loop):
                    b = loop[(i + 1) % len(loop)]
                    L = (b - a).length
                    if L < 0.01:
                        continue
                    u = (b - a) / L
                    n = Vector((u.y, -u.x, 0.0))
                    mid = (a + b) * 0.5
                    wx, wy = mid.x + ax, mid.y + ay

                    # Skip raw solid faces where we build unobstructed glass/fluted NW & SW facades
                    is_nw_or_sw_open = (
                        (n.x < -0.70 and wx < 174.0 and 168.0 < wy < 235.0)
                        or (n.y < -0.90 and 159.0 < wx < 203.0 and 168.0 < wy < 176.0 and L > 30.0)
                    )
                    if not is_nw_or_sw_open:
                        za0, zb0 = fold_fn(a.x, a.y, z0), fold_fn(b.x, b.y, z0)
                        za1, zb1 = fold_fn(a.x, a.y, z1), fold_fn(b.x, b.y, z1)
                        w_pts = [(a.x, a.y, za0), (b.x, b.y, zb0), (b.x, b.y, zb1), (a.x, a.y, za1)]
                        fi = len(mesh.faces)
                        mesh.uv_faces[fi] = [(dist, za0), (dist + L, zb0), (dist + L, zb1), (dist, za1)]
                        mesh.add(p['id'] + '_wall', w_pts, [(0, 1, 2, 3)], [lower])
                    dist += L


def _build_lower_shopping_detail(mesh, p, s, fold_fn):
    """Refined L2-L3 podium (z=8.5..fold(15.2)): unified flute/mullion grid, unobstructed crystal-clear
    dining boxes & SW arcade overhang, north LED media screen, and 2.89m-aligned south office glass."""
    ax, ay = p['_anchor']
    lo, hi = p['z_m']
    glass = s['CenterTowerGlass']
    mull = s['CenterTowerMullion']
    fin = s['CenterChampagneFin']
    steel = s['CenterHotelSteel']
    media = s['CenterMediaGlow']
    glow_int = s['CenterInteriorGlow']

    def _fluted_panel(group, a, u, n, x0, x1, z_bot, z_top_fn, flute_pitch=0.92):
        if x1 - x0 < 0.20:
            return
        # Exact trapezoidal/sloped back champagne cladding sheet following fold_fn (ZERO triangular gap or z-fighting!)
        nf = max(2, round((x1 - x0) / flute_pitch))
        for k in range(nf):
            sx0 = x0 + (x1 - x0) * k / nf
            sx1 = x0 + (x1 - x0) * (k + 1) / nf
            zt0 = z_top_fn(a + u * sx0)
            zt1 = z_top_fn(a + u * sx1)
            if max(zt0, zt1) <= z_bot + 0.05:
                continue
            p0 = a + u * sx0 + n * 0.08
            p1 = a + u * sx1 + n * 0.08
            verts = [(p0.x, p0.y, z_bot), (p1.x, p1.y, z_bot), (p1.x, p1.y, max(z_bot + 0.05, zt1)), (p0.x, p0.y, max(z_bot + 0.05, zt0))]
            fi = len(mesh.faces)
            mesh.uv_faces[fi] = [(sx0, z_bot), (sx1, z_bot), (sx1, max(z_bot + 0.05, zt1)), (sx0, max(z_bot + 0.05, zt0))]
            mesh.add(group + 'Back', verts, [(0, 1, 2, 3)], fin)
        if _detailed():
            for k in range(nf + 1):
                fx = x0 + (x1 - x0) * k / nf
                ft = z_top_fn(a + u * fx)
                if ft > z_bot + 0.15:
                    slab(mesh, group + 'Flute', a, u, n, fx - 0.095, fx + 0.095, z_bot + 0.02, ft - 0.03, 0.14, 0.36, fin)

    for a, u, n, L in wall_edges(p['outline']):
        if L < 1.2:
            continue
        mid = a + u * (L * 0.5)
        wx, wy = mid.x + ax, mid.y + ay
        top_at = lambda pt: fold_fn(pt.x, pt.y, hi)
        edge_top_min = min(top_at(a), top_at(a + u * L))

        # 1. West Plaza North Wing + Chamfer (edges [0, 1]): champagne flutes (8.5..12.2m) + unobstructed 3F Dining Ribbon (12.2..16.2m)
        if n.x < -0.80 and 167.0 < wx < 173.0 and 214.5 <= wy <= 234.0 and L > 4.0:
            _fluted_panel('LowerNorth', a, u, n, 0.0, L, lo, lambda _: 12.20, flute_pitch=0.92)
            _build_dining_interior(mesh, 'DiningRibbonN', a, u, n, 0.06, L - 0.06, 12.25, 16.05, bdepth=2.85, bproj=0.22, s=s, with_sides=False)
            # Upper champagne flutes above dining ribbon reaching cleanly to cantilever soffit
            _fluted_panel('UpperNorth', a, u, n, 0.0, L, 16.25, top_at, flute_pitch=0.92)
            continue

        # 2. Directly Above West Main Lobby Glass Box (edge [2], L=9.19m) & adjacent 1.52m return (edge [3]):
        # OPEN from z=8.5..11.20m so the protruding glass atrium has ZERO wall blocking its upper glass!
        if n.x < -0.70 and 167.0 < wx < 172.0 and 202.5 < wy < 214.5:
            z_start = 11.20 if L > 6.0 else lo
            flute_p = (L / 12.0) if L > 6.0 else 0.725
            _fluted_panel('AboveWestLobby', a, u, n, 0.0, L, z_start, top_at, flute_pitch=flute_p)
            continue

        # 3. West Plaza South Wing (edge [4], L=25.04m): UNOBSTRUCTED Protruding Crystal-Clear 3F Dining Pavilion!
        if n.x < -0.75 and 158.0 < wx < 172.0 and 180.0 <= wy <= 203.2 and L > 12.0:
            bx0, bx1 = 0.75, L - 0.65
            bz0, bz1 = 10.20, 15.10
            # Champagne flutes ONLY below (lo..bz0), above (bz1..soffit), and left/right narrow margins!
            # ZERO wall inside [bx0..bx1, bz0..bz1] -> 100% transparent dining interior!
            _fluted_panel('SouthL2Bot', a, u, n, 0.0, L, lo, lambda _: bz0 - 0.22, flute_pitch=0.92)
            _fluted_panel('SouthL2Top', a, u, n, 0.0, L, bz1 + 0.24, top_at, flute_pitch=0.92)
            _fluted_panel('SouthL2SideL', a, u, n, 0.0, bx0, bz0 - 0.22, lambda _: bz1 + 0.24, flute_pitch=0.92)
            _fluted_panel('SouthL2SideR', a, u, n, bx1, L, bz0 - 0.22, lambda _: bz1 + 0.24, flute_pitch=0.92)
            _build_dining_interior(mesh, 'DiningBoxS', a, u, n, bx0, bx1, bz0, bz1, bdepth=3.00, bproj=2.45, s=s, with_sides=True)
            continue

        # 4. SW Overhang Directly Above Metro A Arcade (edge [5], L=11.28m, prominent in User Shot 1!):
        # Replaces the raw dead brownish-grey grid with matching champagne flutes + warm transparent 3F dining gallery!
        if n.x < -0.90 and 158.0 < wx < 163.0 and 169.0 < wy < 182.0 and L > 6.0:
            bz0, bz1 = 10.20, 15.10
            _fluted_panel('SWOverhangBot', a, u, n, 0.0, L, lo, lambda _: bz0 - 0.22, flute_pitch=0.92)
            _fluted_panel('SWOverhangTop', a, u, n, 0.0, L, bz1 + 0.24, top_at, flute_pitch=0.92)
            _build_dining_interior(mesh, 'SWOverhangGallery', a, u, n, 0.15, L - 0.15, bz0, bz1, bdepth=2.60, bproj=0.18, s=s, with_sides=False)
            continue

        # 5. South Face of West Wing (edge [6], L=40.75m, visible on right side of SW hero view!):
        if n.y < -0.90 and 159.0 < wx < 203.0 and 168.0 < wy < 176.0 and L > 30.0:
            bz0, bz1 = 10.20, 15.10
            _fluted_panel('WestWingSL2Bot', a, u, n, 0.0, L, lo, lambda _: bz0 - 0.22, flute_pitch=0.92)
            _fluted_panel('WestWingSL2Top', a, u, n, 0.0, L, bz1 + 0.24, top_at, flute_pitch=0.92)
            _build_dining_interior(mesh, 'WestWingSGallery', a, u, n, 0.30, L - 0.30, bz0, bz1, bdepth=2.40, bproj=0.14, s=s, with_sides=False)
            continue

        # 6. North Facade along Huancheng N Rd: 1:1 cyan-blue architectural LED media screen + aligned 2.90m mullions
        if n.y > 0.90 and wy > 233.0 and L > 40.0:
            scr_h = 6.20
            scr_w = scr_h * tile_aspect('north_media_screen')
            sx_mid = L * 0.74
            sx0, sx1 = sx_mid - scr_w * 0.5, sx_mid + scr_w * 0.5
            slab(mesh, 'NorthMediaHousing', a, u, n, sx0 - 0.45, sx1 + 0.45, lo + 0.50, lo + 0.50 + scr_h + 0.40, 0.0, 0.36, steel)
            _sign_quad(mesh, 'NorthMediaDisplay', a, u, n, sx0, sx1, lo + 0.70, lo + 0.70 + scr_h, 0.38, 'north_media_screen', media)
            slab(mesh, 'NorthL2Transfer', a, u, n, 0.0, L, lo - 0.08, lo + 0.24, -0.02, 0.22, fin)
            if _detailed():
                mx = 0.0
                while mx <= L + 0.05:
                    xm = min(L, mx)
                    if not (sx0 - 0.50 < xm < sx1 + 0.50):
                        mt = top_at(a + u * xm)
                        slab(mesh, 'NorthL2Mullion', a, u, n, xm - 0.055, xm + 0.055, lo + 0.22, mt, 0.02, 0.18, mull)
                    mx += 2.90
            continue

        # 7. South Office Facade (030): 2.89m-aligned mullions matching CenterTowerGlass shader to 0.000m!
        if n.y < -0.70 and L > 6.0:
            slab(mesh, 'SouthOfficeCurtainBack', a, u, n, 0.0, L, lo + 0.85, edge_top_min, 0.01, 0.055, glass)
            slab(mesh, 'SouthTransferFascia', a, u, n, 0.0, L, lo - 0.12, lo + 0.88, -0.02, 0.22, steel)
            if _detailed():
                mx = 0.0
                while mx <= L + 0.05:
                    xm = min(L, mx)
                    mt = top_at(a + u * xm)
                    slab(mesh, 'SouthL2Mullion', a, u, n, xm - 0.055, xm + 0.055, lo + 0.88, mt, 0.04, 0.18, mull)
                    mx += 2.89
            continue

        # 8. All other L2 edges (East Zhongshan, SW alley): aligned to exact 2.90m matching CenterLowerRetailGlass!
        slab(mesh, 'LowerShoppingTransfer', a, u, n, 0.0, L, lo - 0.08, lo + 0.24, -0.02, 0.22, steel)
        if _detailed() and L > 3.5:
            mx = 0.0
            while mx <= L + 0.05:
                xm = min(L, mx)
                mt = top_at(a + u * xm)
                slab(mesh, 'LowerL2Mullion', a, u, n, xm - 0.055, xm + 0.055, lo + 0.22, mt, 0.02, 0.18, mull)
                mx += 2.90


def _build_upper_cantilever_and_east(mesh, p, s):
    """Build signature cantilevered upper retail box (014/street-night) & east upper podium (corner_2024/reverse-night)."""
    ax, ay = p['_anchor']
    pid = p['id']
    lo, hi = p['z_m']
    fin = s['CenterChampagneFin']
    soffit = s['CenterFoldedSoffit']
    steel = s['CenterHotelSteel']
    stone = s['CenterEntryStone']
    veil = s['CenterVeilGlass']
    shade = s['CenterVeilShadowGlass']
    sign_slot = s['CenterSignGlow']
    cutout = s['CenterLogoCutoutGlow']
    glow_int = s['CenterInteriorGlow']

    prior_underside, underside, fold = _make_fold_fns(pid, ax, ay)

    def veil_height(y, old):
        w = underside(y)
        old_base = prior_underside(y)
        return w + (hi - w) * (old - old_base) / (35.5 - old_base)

    solid(mesh, p, veil, (soffit, stone), fold)

    if pid == 'cantilevered_upper_retail':
        # 1. Architectural sculpted diamond/chevron panel relief + recessed warm wash coves on folded soffit
        if _detailed():
            soffit_tris = []
            for band in p['slices']:
                z0, _ = band['z']
                for piece in band['pieces']:
                    flat = [v for r in piece['rings'] for v in r]
                    pts3 = [(x, y, fold(x, y, z0)) for x, y in flat]
                    for t0, t1, t2 in piece['triangles']:
                        soffit_tris.append((pts3[t0], pts3[t1], pts3[t2]))

            def soffit_z(px, py):
                for (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) in soffit_tris:
                    denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                    if abs(denom) < 1e-9:
                        continue
                    wa = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / denom
                    wb = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / denom
                    wc = 1.0 - wa - wb
                    if wa >= -1e-4 and wb >= -1e-4 and wc >= -1e-4:
                        return wa * z0 + wb * z1 + wc * z2
                return None

            xs = [q[0] for q in p['outline']]
            ys = [q[1] for q in p['outline']]
            cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
            span = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.78
            for deg in (38.0, -38.0):
                ang = math.radians(deg)
                du = Vector((math.cos(ang), math.sin(ang), 0.0))
                dv = Vector((-du.y, du.x, 0.0))
                for k in range(-20, 21):
                    off = k * 3.60
                    seg = []
                    steps = 56
                    for s_i in range(steps + 1):
                        t = -span + 2.0 * span * s_i / steps
                        px = cx + du.x * t + dv.x * off
                        py = cy + du.y * t + dv.y * off
                        zz = soffit_z(px, py)
                        if zz is not None:
                            seg.append(Vector((px, py, zz - 0.055)))
                        else:
                            if len(seg) >= 2:
                                for p0, p1 in zip(seg, seg[1:]):
                                    mould(mesh, 'FoldedSoffitPanelSeam', p0, p1, 0.11, 0.09, steel, -UP, 6)
                            seg = []
                    if len(seg) >= 2:
                        for p0, p1 in zip(seg, seg[1:]):
                            mould(mesh, 'FoldedSoffitPanelSeam', p0, p1, 0.11, 0.09, steel, -UP, 6)

        # 2. Sculpted 12-pair champagne vertical folded blades + backlit 4000K veil + warm soffit wash + HC logo
        for a, u, n, L in wall_edges(p['outline']):
            pairs = max(1, round(L / 4.45))
            count = pairs * 2
            module = L / pairs
            for j in range(count):
                if n.x < -0.9 and (j == 6 or j >= round(count * 0.68)):
                    continue
                start = a + n * 0.045 + u * (L * j / count)
                end = start + u * (L / count)
                verts = [tuple(at + UP * veil_height(at.y, z)) for at, z in ((start, 28.2), (end, 28.2), (end, 33.7), (start, 33.7))]
                mesh.add('RecessedVeilSpandrel', verts, [(0, 1, 2, 3)], shade)
            for j in range(count):
                x = (j // 2 + (0.36 if j % 2 == 0 else 0.938)) * module
                at = a + u * x + n * 0.16
                base = underside(at.y)
                points = []
                direction = 1 if j % 2 == 0 else -1
                for z, width, depth, drift in (
                    (base, 0.81, 0.37, 0.0),
                    (veil_height(at.y, 28.2), 0.74, 0.46, -0.05),
                    (veil_height(at.y, 31.9), 0.42, 0.59, 0.46),
                    (hi, 0.95, 0.37, 0.0),
                ):
                    c = at + u * (direction * drift) + UP * z
                    points.extend([
                        tuple(c - u * (width * 0.5)),
                        tuple(c + n * depth - u * (direction * width * 0.18)),
                        tuple(c + u * (width * 0.5) + n * 0.085),
                        tuple(c + u * (width * 0.5) - n * 0.025),
                    ])
                mesh.add('FoldedChampagneBlade', points, loft_faces(4, 4), fin)
            start = a + n * 0.17
            end = start + u * L
            mould(mesh, 'FoldedSoffitReturn', start + UP * underside(start.y), end + UP * underside(end.y), 0.24, 0.42, soffit, n, 10)
            slab(mesh, 'CantileverTopCoping', a, u, n, 0.0, L, hi - 0.32, hi + 0.12, -0.10, 0.44, fin)
            # Warm recessed soffit wash coves grazing the giant underside (matching street-night!)
            if n.x < -0.9 or (n.y < -0.9 and L > 50.0):
                for inset_d in (1.35, 7.20):
                    p_s = a - n * inset_d + UP * (fold((a - n * inset_d).x, (a - n * inset_d).y, 15.2) - 0.12)
                    p_e = a + u * L - n * inset_d + UP * (fold((a + u * L - n * inset_d).x, (a + u * L - n * inset_d).y, 15.2) - 0.12)
                    mould(mesh, 'CantileverSoffitWash', p_s, p_e, 0.18, 0.09, glow_int, -UP, 6)

            if n.x < -0.90 and L > 45.0:
                _sign_quad_fit(mesh, 'CantileverWestHCLogo', a, u, n, L * 0.86, hi - 5.20, 10.80, 4.10, 0.72, 'hc_cantilever_logo', cutout)
            if n.y > 0.90 and L > 90.0:
                _sign_quad_fit(mesh, 'CantileverNorthHCLogo', a, u, n, L * 0.10, hi - 4.80, 9.50, 3.60, 0.72, 'hc_cantilever_logo', cutout)
        return

    # ------------------------------------------------------------------
    # east_upper_retail (z=15.2..41.0m): Matched to corner_2024.jpg & reverse-night_undated.jpg
    # ------------------------------------------------------------------
    for a, u, n, L in wall_edges(p['outline']):
        if L < 5.0:
            continue
        slab(mesh, 'EastPodiumCoping', a, u, n, 0.0, L, hi - 0.32, hi + 0.10, -0.10, 0.44, fin)
        is_east = n.x > 0.90 and L > 65.0
        is_south = n.y < -0.90 and L > 60.0
        pitch = 3.65
        count = max(2, round(L / pitch))
        bw = L / count
        for j in range(count):
            x_mid = (j + 0.5) * bw
            at = a + u * x_mid + n * 0.16
            base_z = underside(at.y)
            slab(mesh, 'EastPodiumChampRib', a, u, n, j * bw + 0.16, (j + 1) * bw - 0.16, base_z, hi - 0.25, 0.04, 0.42, fin)
            # Prominent 3000K warm vertical lighting slots nestled flush in every rib groove (reverse-night!)
            if (is_east or is_south) and _detailed():
                slot_x = (j + 1) * bw
                if 0.5 < slot_x < L - 0.5:
                    if is_east:
                        sz0 = base_z + 0.35
                        sz1 = (hi - 0.45) if slot_x < 28.0 else (base_z + (hi - base_z) * 0.66)
                    else:
                        sz0 = base_z + 0.35
                        sz1 = hi - 0.45
                    slab(mesh, 'EastPodiumWarmLightSlot', a, u, n, slot_x - 0.12, slot_x + 0.12, sz0, sz1, 0.24, 0.44, glow_int)

        if is_east:
            bx0, bx1 = 1.20, 14.80
            bz0, bz1 = 15.80, 36.20
            slab(mesh, 'SEArtBoxVolume', a, u, n, bx0, bx1, bz0, bz1, 0.10, 1.85, steel)
            if _detailed():
                for k in range(12):
                    rx = bx0 + 0.35 + (bx1 - bx0 - 0.70) * k / 11.0
                    slab(mesh, 'SEArtBoxRib', a, u, n, rx - 0.09, rx + 0.09, bz0 + 0.15, bz1 - 0.15, 1.82, 2.02, fin)
            slab(mesh, 'SEArtPosterFrame', a, u, n, bx0 + 2.40, bx1 - 2.40, bz0 + 3.20, bz1 - 2.60, 1.95, 2.18, steel)
            _sign_quad_fit(
                mesh, 'SEArtPosterPanel', a, u, n,
                (bx0 + bx1) * 0.5, (bz0 + bz1) * 0.5 + 0.30,
                8.40, 13.80, 2.22, 'art_poster_vertical', sign_slot,
            )
            _sign_quad_fit(mesh, 'SEUpperHCLogo', a, u, n, 22.50, hi - 3.90, 9.60, 3.50, 0.68, 'hc_cantilever_logo', cutout)
            _sign_quad_fit(mesh, 'EastWideArtBanner', a, u, n, L * 0.68, hi - 4.20, 16.50, 5.50, 0.62, 'art_poster_wide', sign_slot)

        if is_south:
            _sign_quad_fit(mesh, 'SouthUpperHCLogo', a, u, n, L - 11.50, hi - 3.90, 9.60, 3.50, 0.68, 'hc_cantilever_logo', cutout)


def _tower_ring_s(outline):
    """Build CCW loop and per-vertex cumulative arc length anchored at corner 0 for seamless shaft-to-crown alignment."""
    pts = [Vector((x, y, 0.0)) for x, y in outline]
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts = pts[::-1]
    s_vals = [0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        s_vals.append(s_vals[-1] + (b - a).length)
    return pts, s_vals


def _build_tower_and_crown(mesh, p, s):
    """Build North (Four Seasons) & South (Office) 130m towers and crowns with shared global arc-length s,
    mid-tower refuge louver belt, vertical crown night ticks, and backlit crown cutouts."""
    pid = p['id']
    lo, hi = p['z_m']
    glass = s['CenterTowerGlass']
    mull = s['CenterTowerMullion']
    fin = s['CenterChampagneFin']
    steel = s['CenterHotelSteel']
    cutout = s['CenterLogoCutoutGlow']
    glow_int = s['CenterInteriorGlow']

    is_crown = pid.endswith('crown')
    is_north = pid.startswith('north')
    primary = mull if is_crown else glass
    solid(mesh, p, primary, (steel, steel) if is_crown else primary)

    pts, s_vals = _tower_ring_s(p['outline'])
    n_pts = len(pts)

    if not is_crown:
        spacing = 2.89 if _detailed() else 5.78
        for i in range(n_pts):
            a = pts[i]
            b = pts[(i + 1) % n_pts]
            L = (b - a).length
            if L < 1.0:
                continue
            u = (b - a) / L
            out = Vector((u.y, -u.x, 0.0))
            s0, s1 = s_vals[i], s_vals[i + 1]
            k = math.ceil((s0 + 0.02) / spacing)
            while k * spacing < s1 - 0.02:
                t = k * spacing - s0
                at = a + u * t + out * 0.11
                mould(mesh, 'TowerExtrudedFin', at + UP * lo, at + UP * hi, 0.12, 0.22, mull, out, 8)
                k += 1
            for cx in (0.08, L - 0.08):
                at = a + u * cx + out * 0.12
                mould(mesh, 'TowerCornerFin', at + UP * lo, at + UP * hi, 0.18, 0.26, steel, out, 8)

            if _detailed():
                slab(mesh, 'TowerRefugeBand', a, u, out, 0.0, L, 80.60, 84.40, -0.02, 0.08, steel)
                n_slits = max(4, round(L / 2.89))
                for sj in range(n_slits):
                    sx = (sj + 0.5) * L / n_slits
                    slab(mesh, 'TowerRefugeLouver', a, u, out, sx - 0.22, sx + 0.22, 81.10, 83.90, 0.06, 0.18, mull)

                z = lo + 4.05
                while z < hi - 0.5:
                    is_accent = abs(((z - lo) % 16.2)) < 0.25
                    slab(mesh, 'TowerFloorCap', a, u, out, 0.0, L, z - 0.06, z + (0.14 if is_accent else 0.06), 0.0, 0.14 if is_accent else 0.09, fin if is_accent else mull)
                    z += 4.05

            if is_north:
                if out.y > 0.80 or out.x < -0.80:
                    _sign_quad_fit(mesh, 'NorthTowerFSLogo', a, u, out, L * 0.50, hi - 3.10, 18.50, 3.80, 0.34, 'four_seasons_crown', cutout)
            else:
                if out.x < -0.80:
                    _sign_quad_fit(mesh, 'SouthTowerHCLogoW', a, u, out, L * 0.24, hi - 3.20, 10.50, 3.60, 0.34, 'hc_cantilever_logo', cutout)
                elif out.x > 0.80:
                    _sign_quad_fit(mesh, 'SouthTowerHCLogoE', a, u, out, L * 0.76, hi - 3.20, 10.50, 3.60, 0.34, 'hc_cantilever_logo', cutout)
    else:
        spacing = 1.445 if _detailed() else 2.89
        for i in range(n_pts):
            a = pts[i]
            b = pts[(i + 1) % n_pts]
            L = (b - a).length
            if L < 1.0:
                continue
            u = (b - a) / L
            out = Vector((u.y, -u.x, 0.0))
            slab(mesh, 'CrownBaseRail', a, u, out, 0.0, L, lo, lo + 0.28, -0.04, 0.24, steel)
            slab(mesh, 'CrownTopCoping', a, u, out, 0.0, L, hi - 0.36, hi + 0.08, -0.06, 0.28, fin)
            s0, s1 = s_vals[i], s_vals[i + 1]
            k = math.ceil((s0 + 0.02) / spacing)
            idx = 0
            while k * spacing < s1 - 0.02:
                t = k * spacing - s0
                at = a + u * t + out * 0.11
                mould(mesh, 'CrownVerticalFin', at + UP * (lo + 0.22), at + UP * (hi - 0.30), 0.09, 0.18, steel, out, 6)
                if _detailed() and idx % 2 == 0 and 2.5 < t < L - 2.5:
                    slab(mesh, 'CrownNightTick', a, u, out, t - 0.06, t + 0.06, lo + 0.80, hi - 0.70, 0.18, 0.25, glow_int)
                k += 1
                idx += 1


def build_hangzhou_center(mesh, p, s):
    """Master entry point for lm_hangzhou_center (called per part from wulin_tower_facades.py)."""
    pid = p['id']
    lo, hi = p['z_m']
    ax, ay = p['_anchor']

    lower = s['CenterLowerRetailGlass']
    stone = s['CenterEntryStone']
    frit = s['CenterFritGlass']
    steel = s['CenterHotelSteel']
    fin = s['CenterChampagneFin']
    foliage = s['CenterRoofFoliage']

    # 1. Roof gardens & surveyed ground office stone planter
    if pid.startswith('garden_'):
        surface = frit if p.get('surface_type') == 'water' else foliage
        solid(mesh, p, stone, (stone, surface))
        for x, y, r, h in p.get('shrubs', []):
            ellipsoid(mesh, 'ClippedEntryShrub', (x - ax, y - ay, hi + h * 0.43), (r, r * 0.93, h * 0.54), foliage, segments=15, rings=8)
        for x, y, r, h in p.get('plants', []):
            px, py = x - ax, y - ay
            tube(mesh, 'RoofGardenStem', [(px, py, hi, 0.095), (px + 0.05, py, hi + 0.57 * h, 0.055)], stone, sides=7)
            ellipsoid(mesh, 'RoofGardenCrown', (px + 0.05, py, hi + h * 0.67), (r, r * 0.94, h * 0.37), foliage, segments=9, rings=5)
        return

    # 2. Ground Retail, Flagships, Main Atrium, Recessed Arcade, Hotel Arrival & South Office Lobby (z=0..8.5m)
    if pid == 'retail_ground':
        _ground_solid_opened(mesh, p, lower, stone, ax, ay)

        canopies = p.get('entrance_canopies', [])
        hotel_canopy = next((c for c in canopies if c.get('glazed')), None)
        office_canopy = next((c for c in canopies if not c.get('glazed')), None)
        arcade_edges = []

        for a, u, n, L in wall_edges(p['outline']):
            b = a + u * L
            zone = _edge_zone(a, b, ax, ay)
            if zone == 'metro_recess':
                arcade_edges.append((a, u, n, L))
                continue
            elif zone == 'west_lobby_box':
                _build_west_lobby_box(mesh, a, u, n, L, s)
            elif zone == 'west_plaza_north':
                _build_west_plaza_wing(mesh, a, u, n, L, True, s)
            elif zone == 'west_plaza_south':
                _build_west_plaza_wing(mesh, a, u, n, L, False, s)
            elif zone == 'west_wing_south':
                _build_west_wing_south_ground(mesh, a, u, n, L, s)
            elif zone == 'north_street':
                _build_north_street_ground(mesh, a, u, n, L, s)
            elif zone == 'hotel_east' and hotel_canopy is not None:
                _build_four_seasons_hotel_arrival(mesh, a, u, n, L, ax, ay, hotel_canopy, s)
            elif zone == 'se_vw_south':
                _build_se_vivienne_and_east_street(mesh, a, u, n, L, True, s)
            elif zone == 'east_zhongshan':
                _build_se_vivienne_and_east_street(mesh, a, u, n, L, False, s)
            elif zone == 'sw_alley':
                _build_sw_alley_ground(mesh, a, u, n, L, s)
            elif zone == 'south_office':
                # Complete watertight full-span South Office Lobby & curtain wall backing (ZERO sky leaks, ZERO double glass!)
                prev_p = mesh.portals
                try:
                    mesh.portals = []
                    warm = s['CenterWarmStone']
                    glow_int = s['CenterInteriorGlow']
                    # Continuous warm limestone back wall (d=-4.55m), floor, ceiling & warm grazing coves
                    slab(mesh, 'SouthOfficeBackSeal', a, u, n, -0.20, L + 0.20, 0.0, hi + 0.10, -4.70, -4.48, warm)
                    slab(mesh, 'SouthOfficeFloorSeal', a, u, n, -0.20, L + 0.20, 0.0, 0.08, -4.55, 0.10, stone)
                    slab(mesh, 'SouthOfficeCeilSeal', a, u, n, -0.20, L + 0.20, hi - 0.20, hi + 0.12, -4.55, 0.12, warm)
                    slab(mesh, 'SouthOfficeCeilGlow', a, u, n, 1.0, L - 1.0, hi - 0.28, hi - 0.19, -3.20, -1.80, glow_int)
                    slab(mesh, 'SouthOfficeTopBand', a, u, n, 0.0, L, hi - 0.26, hi + 0.08, -0.04, 0.22, steel)
                    # Compute revolving-door span along u so we only place flanking clear glass outside it!
                    s_open_a, s_open_b = L, 0.0
                    if p.get('surveyed_office_doors'):
                        ops = p['surveyed_office_doors']['openings_xy']
                        p_lo = Vector((ops[0][0][0] - ax, ops[0][0][1] - ay, 0.0))
                        p_hi = Vector((ops[-1][1][0] - ax, ops[-1][1][1] - ay, 0.0))
                        t_a, t_b = (p_lo - a).dot(u), (p_hi - a).dot(u)
                        s_open_a, s_open_b = max(0.0, min(t_a, t_b) - 0.40), min(L, max(t_a, t_b) + 0.40)
                    for gx0, gx1 in ((0.06, s_open_a), (s_open_b, L - 0.06)):
                        if gx1 - gx0 > 0.40:
                            _glass_pane(mesh, 'SouthOfficeFlankGlass', a, u, n, gx0, gx1, 0.28, hi - 0.24, 0.04, frit)
                            slab(mesh, 'RaisedEntryPlinth', a, u, n, gx0, gx1, 0.0, 0.28, -0.06, 0.18, stone)
                    if _detailed():
                        mx = 0.0
                        while mx <= L + 0.05:
                            xm = min(L, mx)
                            if not (s_open_a - 0.2 < xm < s_open_b + 0.2):
                                slab(mesh, 'TallPortalMullion', a, u, n, xm - 0.065, xm + 0.065, 0.28, hi, -0.04, 0.18, steel)
                            mx += 2.89
                finally:
                    mesh.portals = prev_p
            else:
                mid_pt = a + u * (L * 0.5)
                wx_m, wy_m = mid_pt.x + ax, mid_pt.y + ay
                if wx_m < 176.0 and 168.0 < wy_m < 236.0:
                    # Clad short West/SW transition piers (atrium flank & arcade mouth cheek) in warm limestone + flutes!
                    prev_p = mesh.portals
                    try:
                        mesh.portals = []
                        slab(mesh, 'WestStubPlinth', a, u, n, -0.06, L + 0.06, 0.0, 0.42, -0.18, 0.22, stone)
                        slab(mesh, 'WestStubBody', a, u, n, -0.06, L + 0.06, 0.42, hi + 0.04, -0.18, 0.18, s['CenterWarmStone'])
                        slab(mesh, 'WestStubCornice', a, u, n, -0.06, L + 0.06, hi - 0.16, hi + 0.06, -0.04, 0.24, fin)
                        nf_s = max(2, round(L / 0.55))
                        for k in range(nf_s):
                            fx = L * (k + 0.5) / nf_s
                            slab(mesh, 'WestStubFlute', a, u, n, fx - 0.05, fx + 0.05, 0.46, hi - 0.18, 0.16, 0.25, fin)
                    finally:
                        mesh.portals = prev_p
                elif L >= 2.0:
                    slab(mesh, 'RaisedEntryPlinth', a, u, n, 0.06, L - 0.06, 0.0, 0.30, 0.0, 0.18, stone)
                    if _detailed():
                        bays = max(1, round(L / 2.90))
                        for j in range(bays + 1):
                            x = j * L / bays
                            slab(mesh, 'TallPortalMullion', a, u, n, x - 0.06, x + 0.06, 0.30, hi, 0.04, 0.18, steel)
                        slab(mesh, 'RetailMidTransom', a, u, n, 0.04, L - 0.04, 4.18, 4.34, 0.04, 0.18, fin)

        # Full luxury architectural fit-out of the recessed Metro A Arcade
        if arcade_edges:
            _build_metro_arcade(mesh, arcade_edges, s)

        if p.get('surveyed_office_doors'):
            _build_south_office_lobby(mesh, p, s)

        if office_canopy is not None:
            _build_south_office_canopy(mesh, office_canopy, ax, ay, s)

        if 'office_secondary' in p:
            study = p['office_secondary']
            start, end = study['glass_front_xy']
            va = Vector((start[0] - ax, start[1] - ay, 0.0))
            vb = Vector((end[0] - ax, end[1] - ay, 0.0))
            vu = (vb - va).normalized()
            vn = Vector((vu.y, -vu.x, 0.0))
            vL = (vb - va).length
            vh = study['canopy_top_m']
            # Crystal-clear secondary office vestibule + brushed silver canopy + 3 granite benches
            slab(mesh, 'SecVestFloor', va, vu, vn, 0.0, vL, 0.0, 0.08, -study['return_m'], 0.08, stone)
            slab(mesh, 'SecVestBack', va, vu, vn, 0.0, vL, 0.08, vh - 0.24, -study['return_m'] - 0.12, -study['return_m'], s['CenterWarmStone'])
            slab(mesh, 'SecVestCeil', va, vu, vn, 0.0, vL, vh - 0.34, vh - 0.22, -study['return_m'], 0.08, s['CenterWarmStone'])
            slab(mesh, 'SecVestGlow', va, vu, vn, 0.35, vL - 0.35, vh - 0.39, vh - 0.33, -study['return_m'] * 0.7, -0.35, s['CenterInteriorGlow'])
            _glass_pane(mesh, 'SecVestGlass', va, vu, vn, 0.06, vL - 0.06, 0.08, vh - 0.26, 0.04, frit)
            for j in range(6):
                mx = vL * j / 5.0
                slab(mesh, 'SecVestMullion', va, vu, vn, mx - 0.04, mx + 0.04, 0.04, vh - 0.24, -0.05, 0.10, steel)
            slab(mesh, 'BrushedCanopyFascia', va, vu, vn, -0.08, vL + 0.08, vh - 0.26, vh, -0.14, study['canopy_projection_m'], fin)
            angle = math.radians(study['seat_axis_deg_from_east'])
            su = Vector((math.cos(angle), math.sin(angle), 0.0))
            sn = Vector((su.y, -su.x, 0.0))
            for x, y, l, w, h in study['seats_xy_lwh']:
                origin = Vector((x - ax, y - ay, 0.0))
                slab(mesh, 'OfficeGraniteBench', origin, su, sn, -l * 0.5, l * 0.5, 0.0, h - 0.02, -w * 0.5, w * 0.5, stone)
                slab(mesh, 'HonedBenchTop', origin, su, sn, -l * 0.5 + 0.008, l * 0.5 - 0.008, h - 0.02, h, -w * 0.5 + 0.008, w * 0.5 - 0.008, stone)
        return

    # 3. L2-L3 Glazed Lower Shopping & Unobstructed Protruding Dining Pavilions (z=8.5..fold(15.2))
    if pid == 'glazed_lower_shopping':
        _, _, fold_fn = _make_fold_fns(pid, ax, ay)
        _lower_shopping_solid_opened(mesh, p, lower, stone, fold_fn, ax, ay)
        _build_lower_shopping_detail(mesh, p, s, fold_fn)
        return

    # 4. Cantilevered Upper Retail Box & East Upper Podium (z=15.2..49.0m / 41.0m)
    if pid in ('cantilevered_upper_retail', 'east_upper_retail'):
        _build_upper_cantilever_and_east(mesh, p, s)
        return

    # 5. Roof Garden Setback Pavilion (z=49.0..51.2m)
    if pid == 'setback_roof_garden_building':
        solid(mesh, p, stone, (stone, stone))
        belt(mesh, p, hi - 0.22, 0.24, 0.16, fin, 'RoofPavilionCap')
        if _detailed():
            for a, u, n, L in wall_edges(p['outline']):
                if L < 2.0:
                    continue
                _glass_pane(mesh, 'RoofPavilionGlass', a, u, n, 0.20, L - 0.20, lo + 0.10, hi - 0.24, 0.06, frit)
        return

    # 6. Twin 130m Towers & Crowns
    if pid in ('north_tower', 'south_tower', 'north_crown', 'south_crown'):
        _build_tower_and_crown(mesh, p, s)
        return

    solid(mesh, p, stone)
