"""Photo-matched Ground Floor (real Guoda City Plaza flagship shops & entrances) + North Atrium.

Ground floor matches real Hangzhou Guoda City Plaza street photos & gmp drawings:
- lm_guoda_corner_2017.jpg: STARBUCKS RESERVE -> RED VALENTINO (champagne cladding + 3 arched
  brass vitrines) -> Y-3 (pitch black + bold red Y-3 + flanking backlit editorial lightboxes)
  -> White Flagship on NE curve
- underpass_guoda_walk-678s_202112.jpg: NE White Flagship with vertical 'G' fashion poster &
  luminous cyan corner vertical lightbox
- underpass_guoda_street-543s_202112.jpg & baida_guoda_2020.jpg: Grand North & East Main
  Entrances with real red-square 国大城市广场 / GDA PLAZA sign, cantilevered glass canopy,
  3D revolving doors & bright atrium lobby; real 1F tenants along Tiyuchang Rd & Yan'an Rd
  (HEYTEA 喜茶热麦 1F01, SEPHORA 丝芙兰, i.t THE GALLERY, NIO 蔚来空间, POP MART, LULULEMON,
  M Stand, MANNER COFFEE, 纷腾电影生活馆).
- Zero-noise UE 5.9 Lumen discipline: single-sheet clear glass quads, matte/satin claddings,
  no sub-4cm metallic trim slivers, and 4K RGBA sign/poster atlas with Alpha Emissive Mask.
"""
import math
from mathutils import Vector
from wulin_mesh import tube, loft_faces
from wulin_facade import UP, frame, mould, slab
from make_guoda_ground_atlas import tile_uv


def _glass_pane(mesh, group, a, u, n, x0, x1, z0, z1, d, slot):
    """Single-sheet vertical clear-glass quad (zero double-layer translucent overdraw)."""
    if x1 - x0 < 0.01 or z1 - z0 < 0.01:
        return
    p0 = a + u * x0 + n * d
    p1 = a + u * x1 + n * d
    verts = [(p0.x, p0.y, z0), (p1.x, p1.y, z0), (p1.x, p1.y, z1), (p0.x, p0.y, z1)]
    L = x1 - x0
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(0.0, z0), (L, z0), (L, z1), (0.0, z1)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _glass_deck(mesh, group, a, u, n, x0, x1, d0, d1, z, slot):
    """Single-sheet horizontal canopy glass quad."""
    if x1 - x0 < 0.01 or d1 - d0 < 0.01:
        return
    p0 = a + u * x0 + n * d0
    p1 = a + u * x1 + n * d0
    p2 = a + u * x1 + n * d1
    p3 = a + u * x0 + n * d1
    verts = [(p0.x, p0.y, z), (p1.x, p1.y, z), (p2.x, p2.y, z), (p3.x, p3.y, z)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _sign_quad(mesh, group, a, u, n, x0, x1, z0, z1, d, tile_name, slot):
    """Outward-facing textured sign/poster quad mapped to an exact 4K atlas tile."""
    if x1 - x0 < 0.02 or z1 - z0 < 0.02:
        return
    u0, v_bot, u1, v_top = tile_uv(tile_name)
    p0 = a + u * x0 + n * d
    p1 = a + u * x1 + n * d
    verts = [(p0.x, p0.y, z0), (p1.x, p1.y, z0), (p1.x, p1.y, z1), (p0.x, p0.y, z1)]
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(u0, v_bot), (u1, v_bot), (u1, v_top), (u0, v_top)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def _cylinder(mesh, group, center_xy, z0, z1, radius, slot, sides=16):
    cx, cy = center_xy.x, center_xy.y
    verts = []
    for z in (z0, z1):
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            verts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang), z))
    faces = loft_faces(sides, 2)
    mesh.add(group, verts, faces, slot, [False] + [True] * (len(faces) - 2) + [False])


def _colonnade_column(mesh, pos_xy, s, radius=0.36):
    band, stone = s['band'], s['stone']
    _cylinder(mesh, 'ColonnadeColPlinth', pos_xy, 0.0, 0.38, radius + 0.05, stone, 16)
    _cylinder(mesh, 'ColonnadeColShaft', pos_xy, 0.36, 5.66, radius, band, 16)
    _cylinder(mesh, 'ColonnadeColCapital', pos_xy, 5.64, 5.86, radius + 0.05, band, 16)


def _revolving_door(mesh, a, u, n, x_mid, d_plane, radius, s):
    """3D cylindrical single-sheet glass revolving door with 4 inner wings, hub & dark top drum."""
    band, fin, clear = s['band'], s['fin'], s['clear']
    center = a + u * x_mid - n * d_plane
    _cylinder(mesh, 'RevolvingDrumTop', center, 2.84, 3.16, radius + 0.04, band, 24)
    _cylinder(mesh, 'RevolvingHub', center, 0.02, 2.86, 0.11, fin, 12)
    u_vec = Vector((u.x, u.y, 0.0))
    n_vec = Vector((n.x, n.y, 0.0))
    for side in (-1, 1):
        base_ang = 0.0 if side > 0 else math.pi
        steps = 6
        span = math.radians(108.0)
        for k in range(steps):
            a0 = base_ang - span * 0.5 + span * k / steps
            a1 = base_ang - span * 0.5 + span * (k + 1) / steps
            p0 = center + (u_vec * math.cos(a0) + n_vec * math.sin(a0)) * radius
            p1 = center + (u_vec * math.cos(a1) + n_vec * math.sin(a1)) * radius
            seg = p1 - p0
            L = seg.length
            if L < 0.02:
                continue
            su = seg / L
            sn = Vector((su.y, -su.x, 0.0))
            if sn.dot(p0 + p1 - center * 2.0) < 0:
                sn = -sn
            slab(mesh, 'RevolvingDrumKick', p0, su, sn, 0.0, L, 0.02, 0.22, -0.04, 0.04, band)
            _glass_pane(mesh, 'RevolvingDrumGlass', p0, su, sn, 0.0, L, 0.22, 2.84, 0.0, clear)
            if k in (0, steps - 1):
                end_p = p0 if k == 0 else p1
                mould(mesh, 'RevolvingDrumPost', end_p + UP * 0.02, end_p + UP * 2.85, 0.075, 0.075, band, sn, 8)
    for k in range(4):
        ang = math.radians(32.0 + 90.0 * k)
        wu = u_vec * math.cos(ang) + n_vec * math.sin(ang)
        wn = Vector((wu.y, -wu.x, 0.0))
        w_len = radius - 0.14
        _glass_pane(mesh, 'RevolvingWingGlass', center, wu, wn, 0.10, w_len, 0.18, 2.78, 0.0, clear)
        slab(mesh, 'RevolvingWingKick', center, wu, wn, 0.10, w_len, 0.04, 0.18, -0.025, 0.025, fin)
        slab(mesh, 'RevolvingWingBar', center, wu, wn, 0.22, w_len - 0.10, 1.02, 1.07, -0.035, 0.035, fin)
        edge_p = center + wu * w_len
        mould(mesh, 'RevolvingWingStile', edge_p + UP * 0.04, edge_p + UP * 2.80, 0.04, 0.04, fin, wn, 6)


def _entrance_portal(mesh, a, u, n, x0, x1, d_col, d_core, s, grand=True, canopy_out=1.30):
    """Grand or secondary Guoda entrance with real 国大城市广场 GDA PLAZA sign, canopy, revolving door & bright lobby."""
    band, fin, clear, stone, warm, champ, glow, sign, wood = (
        s['band'], s['fin'], s['clear'], s['stone'], s['warm'], s['champ'], s['glow'], s['sign'], s['wood']
    )
    W = x1 - x0
    mid = (x0 + x1) * 0.5
    pier_w = 0.85 if grand else 0.62
    in0, in1 = x0 + pier_w, x1 - pier_w
    in_w = in1 - in0
    d_back = d_core - 0.12

    # Flanking dark granite architectural portal piers
    for px0, px1 in ((x0, in0), (in1, x1)):
        slab(mesh, 'EntrancePortalPier', a, u, n, px0, px1, 0.0, 5.85, -d_col - 0.25, -d_col + 0.30, stone)

    # Bright interior mall atrium lobby box
    slab(mesh, 'LobbyFloor', a, u, n, in0, in1, 0.01, 0.06, -d_back, -d_col + 0.45, warm)
    slab(mesh, 'LobbyEntryMat', a, u, n, mid - min(3.4, in_w * 0.42), mid + min(3.4, in_w * 0.42), 0.04, 0.07, -d_col - 0.65, -d_col + 0.65, stone)
    slab(mesh, 'LobbyBackWall', a, u, n, in0, in1, 0.06, 5.82, -d_back - 0.08, -d_back + 0.08, warm)
    for sx0, sx1 in ((in0 - 0.08, in0 + 0.08), (in1 - 0.08, in1 + 0.08)):
        slab(mesh, 'LobbySideWall', a, u, n, sx0, sx1, 0.06, 5.82, -d_back, -d_col, warm)
    slab(mesh, 'LobbyCeilingCove', a, u, n, in0 + 0.35, in1 - 0.35, 5.56, 5.74, -d_back + 0.20, -d_col - 0.20, glow)

    # Clean, restrained gmp architectural lobby backdrop (zero invented text boards!)
    # Subtle warm travertine/stone feature wall with slender vertical architectural ribs & soft top indirect light wash
    fw = min(in_w * 0.64, 6.2)
    slab(mesh, 'LobbyArchBackPanel', a, u, n, mid - fw * 0.5, mid + fw * 0.5, 0.08, 5.45, -d_back + 0.06, -d_back + 0.14, warm)
    n_rib = max(5, min(11, round(fw / 0.55)))
    for k in range(n_rib):
        rx = mid - fw * 0.46 + fw * 0.92 * k / max(1, n_rib - 1)
        slab(mesh, 'LobbyArchRib', a, u, n, rx - 0.04, rx + 0.04, 0.12, 5.38, -d_back + 0.14, -d_back + 0.21, champ)
    slab(mesh, 'LobbyTopWashStrip', a, u, n, mid - fw * 0.48, mid + fw * 0.48, 5.36, 5.50, -d_back + 0.12, -d_back + 0.24, glow)

    # Clean minimalist interior lobby columns & understated reception counter (grand entrances only)
    if grand and in_w >= 6.8:
        for cx in (in0 + 1.45, in1 - 1.45):
            col_p = a + u * cx - n * ((d_col + d_back) * 0.50)
            _cylinder(mesh, 'LobbyInteriorCol', col_p, 0.06, 5.78, 0.28, stone, 14)
        dx0 = in1 - 3.0
        slab(mesh, 'LobbyDeskBase', a, u, n, dx0, dx0 + 2.0, 0.06, 0.96, -d_back + 0.65, -d_back + 1.20, stone)
        slab(mesh, 'LobbyDeskTop', a, u, n, dx0 - 0.05, dx0 + 2.05, 0.96, 1.03, -d_back + 0.62, -d_back + 1.24, warm)

    # Single-sheet entrance transom glass (z = 2.95..5.78 m)
    _glass_pane(mesh, 'EntranceTransomGlass', a, u, n, in0, in1, 2.95, 5.78, -d_col, clear)
    slab(mesh, 'EntranceDoorHeader', a, u, n, in0, in1, 2.86, 3.04, -d_col - 0.12, -d_col + 0.14, band)
    n_mull = max(3, round(in_w / 1.85))
    for k in range(1, n_mull):
        mx = in0 + in_w * k / n_mull
        mp = a + u * mx - n * d_col
        mould(mesh, 'EntranceTransomMullion', mp + UP * 2.98, mp + UP * 5.80, 0.075, 0.16, band, n, 8)

    # Central 3D Revolving Door + flanking automatic glass doors
    if grand and in_w >= 7.6:
        r_rev = 1.55 if in_w >= 10.5 else 1.35
        _revolving_door(mesh, a, u, n, mid, d_col, r_rev, s)
        for d0, d1 in ((in0, mid - r_rev - 0.05), (mid + r_rev + 0.05, in1)):
            if d1 - d0 < 1.2:
                continue
            _glass_pane(mesh, 'AutoDoorGlass', a, u, n, d0 + 0.04, d1 - 0.04, 0.16, 2.86, -d_col, clear)
            slab(mesh, 'AutoDoorKick', a, u, n, d0 + 0.04, d1 - 0.04, 0.04, 0.18, -d_col - 0.03, -d_col + 0.03, fin)
            dm = (d0 + d1) * 0.5
            for hx in (dm - 0.12, dm + 0.12):
                hp = a + u * hx - n * (d_col - 0.06)
                mould(mesh, 'DoorPullHandle', hp + UP * 0.85, hp + UP * 1.95, 0.035, 0.06, fin, n, 6)
            mp = a + u * dm - n * d_col
            mould(mesh, 'DoorLeafSeam', mp + UP * 0.04, mp + UP * 2.86, 0.04, 0.05, band, n, 6)
    else:
        door_w = min(3.4, in_w * 0.58)
        d0, d1 = mid - door_w * 0.5, mid + door_w * 0.5
        _glass_pane(mesh, 'AutoDoorGlass', a, u, n, in0 + 0.04, in1 - 0.04, 0.16, 2.86, -d_col, clear)
        slab(mesh, 'AutoDoorKick', a, u, n, in0 + 0.04, in1 - 0.04, 0.04, 0.18, -d_col - 0.03, -d_col + 0.03, fin)
        for sx in (d0, mid, d1):
            sp = a + u * sx - n * d_col
            mould(mesh, 'DoorFrameStile', sp + UP * 0.04, sp + UP * 2.88, 0.06, 0.09, band, n, 8)
        for hx in (mid - 0.14, mid + 0.14):
            hp = a + u * hx - n * (d_col - 0.06)
            mould(mesh, 'DoorPullHandle', hp + UP * 0.88, hp + UP * 1.92, 0.035, 0.06, fin, n, 6)

    # Sleek Cantilevered Steel & Single-Sheet Glass Entrance Canopy
    if canopy_out > -d_col + 0.5:
        c0, c1 = x0 + 0.15, x1 - 0.15
        z_can = 4.28
        slab(mesh, 'CanopyFasciaFront', a, u, n, c0, c1, z_can, z_can + 0.28, canopy_out - 0.18, canopy_out, band)
        for sx0, sx1 in ((c0, c0 + 0.18), (c1 - 0.18, c1)):
            slab(mesh, 'CanopySideBeam', a, u, n, sx0, sx1, z_can, z_can + 0.28, -d_col, canopy_out, band)
        _glass_deck(mesh, 'CanopyGlassDeck', a, u, n, c0 + 0.16, c1 - 0.16, -d_col, canopy_out - 0.16, z_can + 0.20, clear)
        n_ribs = max(3, round((c1 - c0) / 1.9))
        for k in range(1, n_ribs):
            rx = c0 + (c1 - c0) * k / n_ribs
            slab(mesh, 'CanopyCrossRib', a, u, n, rx - 0.06, rx + 0.06, z_can + 0.04, z_can + 0.18, -d_col, canopy_out - 0.16, band)
        n_dl = max(3, round((c1 - c0) / 1.85))
        for k in range(n_dl):
            lx = c0 + (c1 - c0) * (k + 0.5) / n_dl
            slab(mesh, 'CanopyDownlight', a, u, n, lx - 0.15, lx + 0.15, z_can - 0.015, z_can + 0.03, canopy_out - 0.90, canopy_out - 0.60, glow)
        if canopy_out > 0.3:
            for tx in (c0 + 0.95, c1 - 0.95):
                p_tip = a + u * tx + n * (canopy_out - 0.35) + UP * (z_can + 0.26)
                p_top = a + u * tx + n * (-0.15) + UP * 5.82
                tube(mesh, 'CanopyTieRod', [(p_tip.x, p_tip.y, p_tip.z, 0.04), (p_top.x, p_top.y, p_top.z, 0.04)], fin, sides=8)

    # Only verified North & East Grand Main Entrances carry the 国大城市广场 / GDA PLAZA crown sign;
    # secondary entrances stay clean and understated without duplicated overhanging signage boxes.
    if grand:
        sign_h = 1.12
        sign_w = min(W - 1.2, sign_h * 4.0)
        sign_h = sign_w * 0.25
        sx0, sx1 = mid - sign_w * 0.5, mid + sign_w * 0.5
        z_s0 = 4.64
        z_s1 = min(5.78, z_s0 + sign_h)
        d_sign = max(0.18, canopy_out - 0.32) if canopy_out > 0.4 else -d_col + 0.26
        slab(mesh, 'EntranceSignBox', a, u, n, sx0 - 0.10, sx1 + 0.10, z_s0 - 0.06, z_s1 + 0.06, d_sign - 0.14, d_sign, band)
        _sign_quad(mesh, 'EntranceSignFace', a, u, n, sx0, sx1, z_s0, z_s1, d_sign + 0.01, 'gda_main_sign', sign)
        if 'red_glow' in s:
            slab(mesh, 'EntranceSignRedSideL', a, u, n, sx0 - 0.115, sx0 - 0.095, z_s0 + 0.14, z_s1 - 0.14, d_sign - 0.11, d_sign - 0.03, s['red_glow'])
            slab(mesh, 'EntranceSignRedSideR', a, u, n, sx1 + 0.095, sx1 + 0.115, z_s0 + 0.14, z_s1 - 0.14, d_sign - 0.11, d_sign - 0.03, s['red_glow'])


def _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=4.22, has_door=True,
                        door_side='right', plinth_mat=None, frame_mat=None, arched=False):
    """Single-sheet clear storefront glazing with clean doors, mullions, or RED VALENTINO brass arches."""
    band, fin, clear, stone = s['band'], s['fin'], s['clear'], s['stone']
    pmat = plinth_mat if plinth_mat is not None else stone
    fmat = frame_mat if frame_mat is not None else band
    in_w = in1 - in0

    if arched:
        # RED VALENTINO signature 3 tall arched brass-framed vitrine bays (crop_corner_ground.jpg!)
        n_arch = max(2, min(4, round(in_w / 3.4)))
        bay_w = in_w / n_arch
        for k in range(n_arch):
            bx0 = in0 + k * bay_w
            bx1 = bx0 + bay_w
            if k > 0:
                slab(mesh, 'ArchPier', a, u, n, bx0 - 0.24, bx0 + 0.24, 0.0, z_top + 0.12, -d_front - 0.12, -d_front + 0.18, fmat)
            gx0 = bx0 + (0.24 if k > 0 else 0.08)
            gx1 = bx1 - (0.24 if k < n_arch - 1 else 0.08)
            gw = gx1 - gx0
            if gw < 0.8:
                continue
            is_door = has_door and k == n_arch // 2
            if not is_door:
                slab(mesh, 'ArchPlinth', a, u, n, gx0, gx1, 0.0, 0.30, -d_front - 0.08, -d_front + 0.08, pmat)
                _glass_pane(mesh, 'ArchWindowGlass', a, u, n, gx0, gx1, 0.30, z_top, -d_front, clear)
            else:
                _glass_pane(mesh, 'ArchDoorGlass', a, u, n, gx0, gx1, 0.14, z_top, -d_front - 0.18, clear)
                slab(mesh, 'ArchDoorKick', a, u, n, gx0, gx1, 0.02, 0.14, -d_front - 0.21, -d_front - 0.15, fmat)
                gm = (gx0 + gx1) * 0.5
                for hx in (gm - 0.12, gm + 0.12):
                    hp = a + u * hx - n * (d_front + 0.12)
                    mould(mesh, 'ArchDoorHandle', hp + UP * 0.90, hp + UP * 1.85, 0.035, 0.055, fmat, n, 6)
            # Slender brass vertical divide + semicircular arch head frame (6 segments)
            r_arch = gw * 0.5
            z_spring = max(2.65, z_top - r_arch * 0.72)
            # Spandrel fill above arch curve + brass arch rim
            steps = 6
            for j in range(steps):
                t0 = math.pi * j / steps
                t1 = math.pi * (j + 1) / steps
                ax0 = (gx0 + gx1) * 0.5 - r_arch * math.cos(t0)
                az0 = z_spring + (z_top - z_spring) * math.sin(t0)
                ax1 = (gx0 + gx1) * 0.5 - r_arch * math.cos(t1)
                az1 = z_spring + (z_top - z_spring) * math.sin(t1)
                p_a = a + u * ax0 - n * (d_front - 0.06) + UP * az0
                p_b = a + u * ax1 - n * (d_front - 0.06) + UP * az1
                mould(mesh, 'ArchBrassRim', p_a, p_b, 0.08, 0.14, fmat, n, 6)
            # Center slender brass mullion inside tall showcase
            mp = a + u * ((gx0 + gx1) * 0.5) - n * (d_front - 0.02)
            mould(mesh, 'ArchCenterMullion', mp + UP * (0.14 if is_door else 0.30), mp + UP * z_top, 0.045, 0.08, fmat, n, 6)
        return

    door_here = has_door and in_w >= 4.2
    door_w = 2.05
    if door_side == 'center':
        dx0, dx1 = (in0 + in1) * 0.5 - door_w * 0.5, (in0 + in1) * 0.5 + door_w * 0.5
    elif door_side == 'left':
        dx0, dx1 = in0 + 0.30, in0 + 0.30 + door_w
    else:
        dx0, dx1 = in1 - door_w - 0.30, in1 - 0.30

    if door_here:
        for gx0, gx1 in ((in0, dx0), (dx1, in1)):
            if gx1 - gx0 < 0.25:
                continue
            slab(mesh, 'ShopPlinth', a, u, n, gx0, gx1, 0.0, 0.26, -d_front - 0.08, -d_front + 0.08, pmat)
            _glass_pane(mesh, 'ShopDisplayGlass', a, u, n, gx0, gx1, 0.26, z_top, -d_front, clear)
            n_sub = max(1, round((gx1 - gx0) / 3.4))
            for k in range(1, n_sub):
                mx = gx0 + (gx1 - gx0) * k / n_sub
                mp = a + u * mx - n * d_front
                mould(mesh, 'ShopMullion', mp + UP * 0.24, mp + UP * z_top, 0.06, 0.10, fmat, n, 8)
        d_dr = d_front + 0.30
        slab(mesh, 'ShopDoorSideL', a, u, n, dx0 - 0.06, dx0 + 0.03, 0.0, 2.86, -d_dr, -d_front, fmat)
        slab(mesh, 'ShopDoorSideR', a, u, n, dx1 - 0.03, dx1 + 0.06, 0.0, 2.86, -d_dr, -d_front, fmat)
        slab(mesh, 'ShopDoorSoffit', a, u, n, dx0, dx1, 2.82, 2.96, -d_dr, -d_front + 0.05, fmat)
        _glass_pane(mesh, 'ShopDoorGlass', a, u, n, dx0 + 0.04, dx1 - 0.04, 0.14, 2.82, -d_dr, clear)
        slab(mesh, 'ShopDoorKick', a, u, n, dx0 + 0.04, dx1 - 0.04, 0.03, 0.15, -d_dr - 0.03, -d_dr + 0.03, fin)
        dm = (dx0 + dx1) * 0.5
        for hx in (dm - 0.11, dm + 0.11):
            hp = a + u * hx - n * (d_dr - 0.05)
            mould(mesh, 'ShopDoorHandle', hp + UP * 0.88, hp + UP * 1.80, 0.035, 0.055, fin, n, 6)
        _glass_pane(mesh, 'ShopDoorTransom', a, u, n, dx0, dx1, 2.96, z_top, -d_front, clear)
    else:
        slab(mesh, 'ShopPlinth', a, u, n, in0, in1, 0.0, 0.26, -d_front - 0.08, -d_front + 0.08, pmat)
        _glass_pane(mesh, 'ShopDisplayGlass', a, u, n, in0, in1, 0.26, z_top, -d_front, clear)
        n_sub = max(1, round(in_w / 3.2))
        for k in range(1, n_sub):
            mx = in0 + in_w * k / n_sub
            mp = a + u * mx - n * d_front
            mould(mesh, 'ShopMullion', mp + UP * 0.24, mp + UP * z_top, 0.06, 0.10, fmat, n, 8)
    slab(mesh, 'ShopHeadRail', a, u, n, in0, in1, z_top - 0.04, z_top + 0.08, -d_front - 0.08, -d_front + 0.10, fmat)


def _brand_storefront(mesh, a, u, n, x0, x1, d_front, d_core, s, brand):
    """Photo-matched real Hangzhou Guoda City Plaza flagship storefront."""
    band, fin, clear, stone, warm, champ, glow, white, wood, sign = (
        s['band'], s['fin'], s['clear'], s['stone'], s['warm'], s['champ'], s['glow'], s['white'], s['wood'], s['sign']
    )
    W = x1 - x0
    if W < 2.4:
        return
    pil_w = 0.42 if W >= 6.0 else 0.26
    in0, in1 = x0 + pil_w, x1 - pil_w
    in_w = in1 - in0
    if in_w < 1.5:
        return
    mid = (in0 + in1) * 0.5
    d_back = max(d_front + 1.4, d_core - 0.12)
    d_mid = (d_front + d_back) * 0.50

    # Brand-specific architectural surround cladding
    surround_map = {
        'red_valentino': champ,
        'y3_center': stone,
        'y3_wing_l': stone,
        'y3_wing_r': stone,
        'ne_white_a': white,
        'ne_white_b': white,
        'starbucks': stone,
        'heytea': white,
        'sephora': stone,
        'it_gallery': stone,
        'nio_house': white,
        'popmart': white,
        'lululemon': white,
        'mstand': stone,
        'gda_cinema': band,
        'manner': white,
    }
    fascia_mat = surround_map.get(brand, stone)

    # 1. Flanking architectural portal piers & full-height fascia
    z_f0, z_f1 = 4.24, 5.85
    for px0, px1 in ((x0, in0), (in1, x1)):
        slab(mesh, 'BrandPortalPier', a, u, n, px0, px1, 0.0, 5.85, -d_front - 0.18, -d_front + 0.24, fascia_mat)
    slab(mesh, 'BrandFasciaPanel', a, u, n, x0, x1, z_f0, z_f1, -d_front - 0.12, -d_front + 0.22, fascia_mat)

    # SEPHORA iconic bold black-and-white vertical striped portal piers!
    if brand == 'sephora':
        for px0, px1 in ((x0 + 0.03, in0 - 0.03), (in1 + 0.03, x1 - 0.03)):
            _sign_quad(mesh, 'SephoraStripePier', a, u, n, px0, px1, 0.05, 5.75, -d_front + 0.25, 'sephora_stripes', sign)

    # 2. Brand-Specific Real Sign Board mounted on Fascia (aspect 4:1 matching 1024x256 tile)
    sign_tile_map = {
        'red_valentino': 'red_valentino_sign',
        'y3_center': 'y3_sign',
        'starbucks': 'starbucks_sign',
        'heytea': 'heytea_sign',
        'sephora': 'sephora_sign',
        'it_gallery': 'it_sign',
        'nio_house': 'nio_sign',
        'popmart': 'popmart_sign',
        'lululemon': 'lululemon_sign',
        'mstand': 'mstand_sign',
        'gda_cinema': 'gda_cinema_sign',
        'manner': 'manner_sign',
    }
    if brand in sign_tile_map:
        sh = 1.18 if brand in ('red_valentino', 'y3_center', 'sephora', 'it_gallery', 'nio_house', 'starbucks') else 1.05
        sw = min(in_w * 0.86, sh * 4.0)
        sh = sw * 0.25
        sz0 = z_f0 + (z_f1 - z_f0 - sh) * 0.5
        d_sf = -d_front + 0.23
        if brand == 'starbucks':
            # Projecting dark awning carrying STARBUCKS RESERVE sign (crop_corner_ground.jpg!)
            slab(mesh, 'StarbucksAwning', a, u, n, in0 - 0.15, in1 + 0.15, 3.96, 4.24, -d_front, -d_front + 1.05, band)
            d_sf = -d_front + 0.26
        _sign_quad(mesh, 'BrandFasciaSign', a, u, n, mid - sw * 0.5, mid + sw * 0.5, sz0, sz0 + sh, d_sf,
                   sign_tile_map[brand], sign)

    # 3. Special NE Curve Full-Height Backlit Editorial Showcase Wings (exact crop_corner_ground.jpg & crop_ne_2021_closeup.jpg!)
    if brand in ('y3_wing_l', 'y3_wing_r'):
        slab(mesh, 'Y3LightboxBack', a, u, n, in0, in1, 0.0, z_f0, -d_front - 0.15, -d_front + 0.10, stone)
        # Aspect ratio of poster_y3_* is 512x1024 (1:2), fill centered showcase window cleanly
        ph = 3.56
        pw = min(in_w - 0.36, ph * 0.65)
        _sign_quad(mesh, 'Y3EditorialPoster', a, u, n, mid - pw * 0.5, mid + pw * 0.5, 0.36, 0.36 + ph, -d_front + 0.12,
                   'poster_y3_left' if brand == 'y3_wing_l' else 'poster_y3_right', sign)
        frame(mesh, 'Y3LightboxFrame', a, u, n, mid - pw * 0.5, mid + pw * 0.5, 0.36, 0.36 + ph, -d_front + 0.14, band, 0.08, 0.08, 8)
        return

    if brand == 'ne_white_b':
        # Exact crop_ne_2021_closeup.jpg: Crisp white limestone corner wall with glowing cyan corner strip + vertical 'G' editorial poster!
        slab(mesh, 'NEWhiteCornerWall', a, u, n, in0, in1, 0.0, z_f0, -d_front - 0.15, -d_front + 0.14, white)
        # Left third: luminous cyan vertical lightbox; right two-thirds: vertical 'G' fashion poster
        split = in0 + in_w * 0.36
        _sign_quad(mesh, 'NECyanLightbox', a, u, n, in0 + 0.12, split - 0.14, 0.32, 3.88, -d_front + 0.16, 'poster_ne_cyan', sign)
        _sign_quad(mesh, 'NEWhiteGPoster', a, u, n, split + 0.14, in1 - 0.14, 0.32, 3.88, -d_front + 0.16, 'poster_ne_g_white', sign)
        return

    # 4. Real 3D Interior Box (floor, back wall, side partitions, bright warm ceiling cove)
    floor_m = warm if brand not in ('y3_center', 'mstand') else stone
    back_m = white if brand in ('nio_house', 'heytea', 'lululemon', 'popmart', 'ne_white_a') else warm
    slab(mesh, 'ShopFloor', a, u, n, in0, in1, 0.02, 0.08, -d_back, -d_front + 0.02, floor_m)
    slab(mesh, 'ShopBackWall', a, u, n, in0, in1, 0.08, z_f0, -d_back - 0.08, -d_back + 0.08, back_m)
    for sx0, sx1 in ((x0, x0 + 0.16), (x1 - 0.16, x1)):
        slab(mesh, 'ShopSidePartition', a, u, n, sx0, sx1, 0.06, z_f0, -d_back, -d_front, back_m)
    slab(mesh, 'ShopCeilingCove', a, u, n, in0 + 0.22, in1 - 0.22, z_f0 - 0.22, z_f0 - 0.06, -d_back + 0.18, -d_front - 0.18, glow)
    slab(mesh, 'ShopCeilingSlab', a, u, n, in0, in1, z_f0 - 0.06, z_f0 + 0.06, -d_back, -d_front, band)

    # 5. Bespoke 3D Interior Furnishings & Artwork per Real Brand
    if brand == 'red_valentino':
        # Luxury cream/brass boutique with brass garment rails, stylized dresses & marble display pedestals
        n_bay = max(2, min(4, round(in_w / 3.4)))
        for k in range(n_bay):
            bx = in0 + in_w * (k + 0.5) / n_bay
            # Warm lit back alcove + brass garment rail with 3 hanging coats
            slab(mesh, 'ValentinoAlcove', a, u, n, bx - 0.85, bx + 0.85, 0.40, 3.40, -d_back + 0.08, -d_back + 0.14, glow)
            frame(mesh, 'ValentinoAlcoveFrame', a, u, n, bx - 0.85, bx + 0.85, 0.40, 3.40, -d_back + 0.16, champ, 0.07, 0.08, 8)
            slab(mesh, 'ValentinoRackBar', a, u, n, bx - 0.78, bx + 0.78, 1.72, 1.77, -d_mid - 0.08, -d_mid + 0.08, champ)
            for hx in (bx - 0.48, bx, bx + 0.48):
                slab(mesh, 'ValentinoGarment', a, u, n, hx - 0.14, hx + 0.14, 0.72, 1.70, -d_mid - 0.07, -d_mid + 0.07, stone if k % 2 == 0 else white)
            slab(mesh, 'ValentinoPedestal', a, u, n, bx - 0.55, bx + 0.55, 0.08, 0.52, -d_mid + 0.20, -d_mid + 0.75, white)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, plinth_mat=champ, frame_mat=champ, arched=True)
        return

    elif brand == 'y3_center':
        # Avant-garde stark dark gallery with illuminated white back wall + black fashion plinths
        slab(mesh, 'Y3BackGlow', a, u, n, in0 + 0.4, in1 - 0.4, 0.30, 3.60, -d_back + 0.08, -d_back + 0.14, glow)
        for kx in (mid - 1.15, mid + 1.15):
            if in0 + 0.4 < kx < in1 - 0.4:
                slab(mesh, 'Y3Plinth', a, u, n, kx - 0.40, kx + 0.40, 0.08, 0.58, -d_mid - 0.35, -d_mid + 0.35, stone)
                slab(mesh, 'Y3Mannequin', a, u, n, kx - 0.14, kx + 0.14, 0.58, 1.88, -d_mid - 0.12, -d_mid + 0.12, band)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='center', plinth_mat=stone, frame_mat=band)
        return

    elif brand == 'starbucks':
        # Warm walnut timber slats + minimalist dark shelf bar + warm indirect light + espresso counter + brass pendants
        n_slat = max(8, min(20, round(in_w / 0.48)))
        for k in range(n_slat):
            sx = in0 + 0.30 + (in_w - 0.60) * k / max(1, n_slat - 1)
            slab(mesh, 'StarbucksTimberSlat', a, u, n, sx - 0.06, sx + 0.06, 0.08, z_f0 - 0.10, -d_back + 0.08, -d_back + 0.18, wood)
        cw = min(in_w * 0.72, 6.2)
        for sz in (1.95, 2.65):
            slab(mesh, 'StarbucksBackShelf', a, u, n, mid - cw * 0.44, mid + cw * 0.44, sz, sz + 0.06, -d_back + 0.16, -d_back + 0.46, stone)
        slab(mesh, 'StarbucksShelfGlow', a, u, n, mid - cw * 0.42, mid + cw * 0.42, 2.71, 2.86, -d_back + 0.16, -d_back + 0.22, glow)
        slab(mesh, 'StarbucksBarBase', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.08, 0.98, -d_mid - 0.35, -d_mid + 0.30, wood)
        slab(mesh, 'StarbucksBarTop', a, u, n, mid - cw * 0.5 - 0.06, mid + cw * 0.5 + 0.06, 0.98, 1.06, -d_mid - 0.40, -d_mid + 0.36, stone)
        for ex in (mid - cw * 0.22, mid + cw * 0.18):
            slab(mesh, 'EspressoMachine', a, u, n, ex - 0.35, ex + 0.35, 1.06, 1.56, -d_mid - 0.20, -d_mid + 0.18, fin)
        n_pend = max(3, min(5, round(cw / 1.35)))
        for k in range(n_pend):
            px = mid - cw * 0.42 + cw * 0.84 * (k + 0.5) / n_pend
            pp = a + u * px - n * d_mid
            _cylinder(mesh, 'CafePendRod', pp, 2.72, z_f0 - 0.10, 0.02, band, 6)
            _cylinder(mesh, 'CafePendShade', pp, 2.52, 2.74, 0.14, champ, 10)
            _cylinder(mesh, 'CafePendBulb', pp, 2.45, 2.53, 0.10, glow, 8)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='left', plinth_mat=stone, frame_mat=band)
        return

    elif brand == 'heytea':
        # Minimalist white stone + light warm oak counter + clean timber shelving & soft indirect wall light (no wordy menu)
        cw = min(in_w * 0.68, 5.8)
        slab(mesh, 'HeyteaBarBase', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.08, 0.96, -d_mid - 0.35, -d_mid + 0.25, white)
        slab(mesh, 'HeyteaBarTop', a, u, n, mid - cw * 0.5 - 0.05, mid + cw * 0.5 + 0.05, 0.96, 1.04, -d_mid - 0.38, -d_mid + 0.30, wood)
        for sz in (1.75, 2.45):
            slab(mesh, 'HeyteaShelf', a, u, n, mid - cw * 0.42, mid + cw * 0.42, sz, sz + 0.06, -d_back + 0.08, -d_back + 0.38, wood)
        slab(mesh, 'HeyteaWallWash', a, u, n, mid - cw * 0.40, mid + cw * 0.40, 2.52, 2.68, -d_back + 0.08, -d_back + 0.14, glow)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='right', plinth_mat=white, frame_mat=stone)
        return

    elif brand == 'sephora':
        # Bright luxury cosmetics gallery: luminous white beauty wall + tiered island gondolas
        slab(mesh, 'SephoraGlowWall', a, u, n, in0 + 0.45, in1 - 0.45, 0.85, 3.55, -d_back + 0.08, -d_back + 0.14, glow)
        for gz in (1.35, 2.05, 2.75):
            slab(mesh, 'SephoraWallShelf', a, u, n, in0 + 0.55, in1 - 0.55, gz, gz + 0.06, -d_back + 0.14, -d_back + 0.42, band)
        n_isl = max(2, min(4, round(in_w / 2.8)))
        for k in range(n_isl):
            ix = in0 + in_w * (k + 0.5) / n_isl
            slab(mesh, 'SephoraGondolaBase', a, u, n, ix - 0.65, ix + 0.65, 0.08, 1.05, -d_mid - 0.36, -d_mid + 0.36, band)
            slab(mesh, 'SephoraGondolaTop', a, u, n, ix - 0.58, ix + 0.58, 1.05, 1.38, -d_mid - 0.28, -d_mid + 0.28, glow)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='center', plinth_mat=stone, frame_mat=band)
        return

    elif brand == 'nio_house':
        # Sleek NIO EV showroom: backlit BLUE SKY COMING wall + low-poly modern EV coupe on circular glowing plinth!
        pw = min(in_w * 0.44, 3.4)
        _sign_quad(mesh, 'NioFeatureWall', a, u, n, mid - pw * 0.5, mid + pw * 0.5, 0.70, 0.70 + pw, -d_back + 0.14, 'poster_nio', sign)
        car_c = a + u * mid - n * d_mid
        turn_r = min(1.10, (d_back - d_front) * 0.43)
        _cylinder(mesh, 'NioTurntableBase', car_c, 0.08, 0.22, turn_r, white, 24)
        _cylinder(mesh, 'NioTurntableRim', car_c, 0.16, 0.20, turn_r + 0.03, glow, 24)
        # Stylized sleek EV coupe silhouette cleanly behind storefront glazing
        car_w = min(4.0, in_w * 0.50)
        slab(mesh, 'NioCarBody', a, u, n, mid - car_w * 0.5, mid + car_w * 0.5, 0.44, 1.02, -d_mid - 0.66, -d_mid + 0.66, white)
        slab(mesh, 'NioCarCabin', a, u, n, mid - car_w * 0.24, mid + car_w * 0.28, 1.02, 1.48, -d_mid - 0.54, -d_mid + 0.54, band)
        for wx in (mid - car_w * 0.32, mid + car_w * 0.32):
            for wd in (-0.64, 0.64):
                slab(mesh, 'NioCarWheel', a, u, n, wx - 0.30, wx + 0.30, 0.22, 0.72, -d_mid + wd - 0.10, -d_mid + wd + 0.10, band)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='right', plinth_mat=white, frame_mat=fin)
        return

    elif brand == 'popmart':
        # Playful bright art-toy showcase: colorful POP MART poster + multi-tier display vitrines
        pw = min(in_w * 0.42, 3.2)
        _sign_quad(mesh, 'PopmartWallArt', a, u, n, mid - pw * 0.5, mid + pw * 0.5, 0.75, 0.75 + pw, -d_back + 0.14, 'poster_popmart', sign)
        n_v = max(2, min(4, round(in_w / 2.6)))
        for k in range(n_v):
            vx = in0 + in_w * (k + 0.5) / n_v
            slab(mesh, 'PopVitrineBase', a, u, n, vx - 0.45, vx + 0.45, 0.08, 0.95, -d_mid - 0.36, -d_mid + 0.36, white)
            slab(mesh, 'PopVitrineTop', a, u, n, vx - 0.45, vx + 0.45, 1.85, 1.96, -d_mid - 0.36, -d_mid + 0.36, glow)
            for sz in (1.22, 1.54):
                slab(mesh, 'PopShelf', a, u, n, vx - 0.40, vx + 0.40, sz, sz + 0.05, -d_mid - 0.30, -d_mid + 0.30, champ)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='left', plinth_mat=white, frame_mat=stone)
        return

    elif brand == 'it_gallery':
        # Industrial chic gallery + vertical illuminated sidewalk totem (crop_north_2021_ground.jpg right!)
        slab(mesh, 'ItBackGlow', a, u, n, in0 + 0.50, in1 - 0.50, 0.65, 3.45, -d_back + 0.08, -d_back + 0.14, glow)
        n_r = max(2, min(4, round(in_w / 3.0)))
        for k in range(n_r):
            rx = in0 + in_w * (k + 0.5) / n_r
            slab(mesh, 'ItRackTop', a, u, n, rx - 0.85, rx + 0.85, 1.82, 1.88, -d_mid - 0.08, -d_mid + 0.08, band)
            for lx in (rx - 0.82, rx + 0.82):
                slab(mesh, 'ItRackLeg', a, u, n, lx - 0.04, lx + 0.04, 0.08, 1.82, -d_mid - 0.08, -d_mid + 0.08, band)
            for gx in (rx - 0.45, rx, rx + 0.45):
                slab(mesh, 'ItGarment', a, u, n, gx - 0.14, gx + 0.14, 0.78, 1.80, -d_mid - 0.06, -d_mid + 0.06, stone if k % 2 == 0 else champ)
        # Signature illuminated vertical street totem right outside the entrance
        slab(mesh, 'ItStreetTotemBase', a, u, n, in1 - 0.85, in1 - 0.35, 0.0, 3.25, -0.35, -0.15, band)
        slab(mesh, 'ItStreetTotemGlow', a, u, n, in1 - 0.78, in1 - 0.42, 0.45, 3.05, -0.15, -0.10, glow)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='left', plinth_mat=stone, frame_mat=band)
        return

    elif brand in ('lululemon', 'ne_white_a'):
        # Crisp bright warm-white & oak lifestyle flagship (crop_corner_ground.jpg right)
        n_sl = max(6, min(16, round(in_w / 0.55)))
        for k in range(n_sl):
            sx = in0 + 0.35 + (in_w - 0.70) * k / max(1, n_sl - 1)
            slab(mesh, 'LifestyleWoodSlat', a, u, n, sx - 0.05, sx + 0.05, 0.08, z_f0 - 0.15, -d_back + 0.08, -d_back + 0.16, wood)
        tw = min(in_w * 0.58, 4.4)
        slab(mesh, 'LifestyleTable', a, u, n, mid - tw * 0.5, mid + tw * 0.5, 0.78, 0.88, -d_mid - 0.42, -d_mid + 0.42, wood)
        for lx in (mid - tw * 0.40, mid + tw * 0.40):
            slab(mesh, 'LifestyleTableLeg', a, u, n, lx - 0.08, lx + 0.08, 0.08, 0.78, -d_mid - 0.32, -d_mid + 0.32, white)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=(brand == 'lululemon'), door_side='right', plinth_mat=white, frame_mat=stone)
        return

    elif brand in ('mstand', 'manner'):
        # Minimalist boutique coffee bar (concrete/oak counter + hanging pendant lights)
        cw = min(in_w * 0.66, 5.0)
        bar_m = stone if brand == 'mstand' else wood
        slab(mesh, 'BoutiqueBarBase', a, u, n, mid - cw * 0.5, mid + cw * 0.5, 0.08, 0.96, -d_mid - 0.32, -d_mid + 0.28, bar_m)
        slab(mesh, 'BoutiqueBarTop', a, u, n, mid - cw * 0.5 - 0.05, mid + cw * 0.5 + 0.05, 0.96, 1.04, -d_mid - 0.36, -d_mid + 0.32, white)
        slab(mesh, 'BoutiqueMenuGlow', a, u, n, mid - cw * 0.34, mid + cw * 0.34, 2.20, 2.95, -d_back + 0.10, -d_back + 0.16, glow)
        for k in range(3):
            px = mid - cw * 0.34 + cw * 0.68 * k / 2.0
            pp = a + u * px - n * d_mid
            _cylinder(mesh, 'BoutiquePendRod', pp, 2.70, z_f0 - 0.10, 0.02, band, 6)
            _cylinder(mesh, 'BoutiquePendBulb', pp, 2.50, 2.70, 0.10, glow, 8)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='right', plinth_mat=stone, frame_mat=band)
        return

    else:
        # gda_cinema / quiet courtyard gallery showcase
        n_p = max(2, min(4, round(in_w / 3.0)))
        for k in range(n_p):
            px = in0 + in_w * (k + 0.5) / n_p
            slab(mesh, 'CinemaPosterGlow', a, u, n, px - 0.62, px + 0.62, 0.95, 3.05, -d_back + 0.08, -d_back + 0.14, glow)
            frame(mesh, 'CinemaPosterFrame', a, u, n, px - 0.62, px + 0.62, 0.95, 3.05, -d_back + 0.16, champ, 0.08, 0.08, 8)
        _storefront_glazing(mesh, a, u, n, in0, in1, d_front, s, z_top=z_f0, has_door=True, door_side='left', plinth_mat=stone, frame_mat=band)


def _rear_service_edge(mesh, a, u, n, L, s, use_shop_slot=False):
    """Clean architectural honed-stone service frontage with louvers, service door & crisp wayfinding plaque."""
    band, stone, champ, sign, shop = s['band'], s['stone'], s['champ'], s['sign'], s['shop']
    bays = max(1, round(L / 6.4))
    for k in range(bays):
        x0 = L * k / bays + 0.35
        x1 = L * (k + 1) / bays - 0.35
        slab(mesh, 'ServicePier', a, u, n, L * k / bays - 0.25, L * k / bays + 0.25, 0.0, 5.85, -0.05, 0.18, stone)
        if x1 - x0 < 2.0:
            continue
        if k == bays // 2:
            dm = (x0 + x1) * 0.5
            slab(mesh, 'ServiceDoorPanel', a, u, n, dm - 1.05, dm + 1.05, 0.02, 2.62, -0.02, 0.08, band)
            frame(mesh, 'ServiceDoorFrame', a, u, n, dm - 1.08, dm + 1.08, 0.02, 2.65, 0.10, champ, 0.08, 0.08, 6)
            slab(mesh, 'ServiceDoorCanopy', a, u, n, dm - 1.35, dm + 1.35, 2.72, 2.86, 0.0, 0.65, band)
        else:
            back_m = shop if (use_shop_slot and k == 0) else band
            slab(mesh, 'ServiceLouverBack', a, u, n, x0 + 0.3, x1 - 0.3, 1.35, 4.45, -0.02, 0.05, back_m)
            frame(mesh, 'ServiceLouverFrame', a, u, n, x0 + 0.3, x1 - 0.3, 1.35, 4.45, 0.09, stone, 0.09, 0.12, 6)
            for j in range(10):
                lz = 1.55 + j * 0.28
                slab(mesh, 'ServiceLouverBlade', a, u, n, x0 + 0.38, x1 - 0.38, lz, lz + 0.06, 0.05, 0.13, band)


def build_guoda_ground(mesh, p, s, detailed=True):
    """Build photo-matched ground-floor colonnade, real Guoda entrances & brand flagship storefronts."""
    outer = [Vector((x, y, 0.0)) for x, y in p['outline']]
    if sum(a.x * b.y - b.x * a.y for a, b in zip(outer, outer[1:] + outer[:1])) < 0:
        outer = outer[::-1]
    npts = len(outer)
    glow = s['glow']
    col_placed = []

    def add_col(pt_xy):
        for prev in col_placed:
            if (pt_xy - prev).length < 2.2:
                return
        _colonnade_column(mesh, pt_xy, s)
        col_placed.append(pt_xy)

    for i in range(npts):
        a = outer[i]
        b = outer[(i + 1) % npts]
        seg = b - a
        L = seg.length
        if L < 0.8:
            continue
        u = seg / L
        n = Vector((u.y, -u.x, 0.0))

        # 1. South & hidden inner rear service walls
        if i in (14, 15, 16):
            if detailed:
                _rear_service_edge(mesh, a, u, n, L, s, use_shop_slot=(i == 14))
            continue

        # 2. Primary street vs NE curve vs Courtyard depth calibration
        # Bringing storefront plane slightly forward (1.65 m on straight streets, 0.85 m on NE flagship curve)
        # gives deep 2.6-3.4 m 3D shop interiors + bright street readability matching real photos!
        is_ne_curve = i in (19, 20, 21, 22, 23, 24)
        is_primary = i in (17, 18, 25, 26)
        if is_ne_curve:
            d_front = 0.90
            d_core = 4.25
        elif is_primary:
            d_front = 1.65
            d_core = 4.25
        else:
            d_front = 1.45
            d_core = 3.20

        # Grounded circular colonnade columns aligned STRICTLY to shop/entrance divider piers
        # (so zero columns ever block a revolving door, doorway, or brand sign!)
        edge_col_xs = {
            17: [0.2, 11.3, L - 0.2],
            18: [0.2, 10.7, 24.5, 37.7],
            25: [14.1, 26.9, 41.9, 56.3, L - 0.2],
            26: [0.2, L - 0.4],
            0:  [0.2, 10.7, 21.1, L - 0.2],
            1:  [0.3, 14.65, 26.1, 36.3, 48.9, L - 0.4],
            13: [0.3, 11.65, L - 0.3],
        }
        if i in edge_col_xs:
            for cx in edge_col_xs[i]:
                add_col(a + u * cx - n * 0.46)
            if is_primary and detailed:
                n_dl = max(2, round(L / 4.2))
                for k in range(n_dl):
                    lx = L * (k + 0.5) / n_dl
                    slab(mesh, 'ColonnadeDownlight', a, u, n, lx - 0.16, lx + 0.16, 5.835, 5.865, -0.92, -0.60, glow)
        elif not is_ne_curve and L >= 4.0:
            n_col = max(1, round(L / 9.2))
            for k in range(n_col + 1):
                add_col(a + u * (L * k / n_col) - n * 0.46)

        if not detailed:
            continue

        # Clean architectural step-return wall where NE curved flagship (d=0.90) meets North HEYTEA (d=1.65)
        if i == 25:
            slab(mesh, 'NEWhiteStepReturn', a, u, n, -0.15, 0.32, 0.0, 5.85, -1.75, -0.82, s['white'])

        # 3. Exact Photo-Matched Real Guoda City Plaza Brand & Entrance Layout!
        if i == 17:
            # East-South Yan'an Rd (22.80 m): SE Secondary Entrance -> LULULEMON
            _entrance_portal(mesh, a, u, n, 0.6, 11.2, d_front, d_core, s, grand=False, canopy_out=0.85)
            _brand_storefront(mesh, a, u, n, 11.4, L - 0.3, d_front, d_core, s, 'lululemon')

        elif i == 18:
            # Main East Yan'an Rd (48.57 m): M Stand -> EAST MAIN ENTRANCE -> STARBUCKS RESERVE -> RED VALENTINO
            _brand_storefront(mesh, a, u, n, 0.3, 10.6, d_front, d_core, s, 'mstand')
            _entrance_portal(mesh, a, u, n, 10.8, 24.4, d_front, d_core, s, grand=True, canopy_out=1.35)
            _brand_storefront(mesh, a, u, n, 24.6, 37.6, d_front, d_core, s, 'starbucks')
            _brand_storefront(mesh, a, u, n, 37.8, L - 0.1, 1.05, d_core, s, 'red_valentino')

        elif i == 19:
            # East-to-NE transition (4.72 m): RED VALENTINO return bay (crop_corner_ground.jpg)
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, 0.95, d_core, s, 'red_valentino')

        elif i == 20:
            # NE Curve segment 1 (5.73 m): Y-3 Left Backlit Editorial Lightbox
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'y3_wing_l')

        elif i == 21:
            # NE Curve center (5.36 m): Y-3 Flagship Entry + Bold Red Y-3 Sign
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'y3_center')

        elif i == 22:
            # NE Curve segment 3 (5.30 m): Y-3 Right Backlit Editorial Lightbox
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'y3_wing_r')

        elif i == 23:
            # NE Curve segment 4 (5.63 m): Crisp White Flagship Glass Bay (crop_corner_ground.jpg right)
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'ne_white_a')

        elif i == 24:
            # NE Curve segment 5 (6.24 m): Crisp White Flagship with Cyan Lightbox + 'G' Poster (crop_ne_2021_closeup.jpg!)
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'ne_white_b')

        elif i == 25:
            # Main North Tiyuchang Rd (70.92 m, East -> West):
            # HEYTEA 喜茶热麦 (1F01) -> SEPHORA -> NORTH MAIN ENTRANCE -> i.t THE GALLERY -> NIO 蔚来空间
            _brand_storefront(mesh, a, u, n, 0.3, 14.0, d_front, d_core, s, 'heytea')
            _brand_storefront(mesh, a, u, n, 14.2, 26.8, d_front, d_core, s, 'sephora')
            _entrance_portal(mesh, a, u, n, 27.0, 41.8, d_front, d_core, s, grand=True, canopy_out=1.35)
            _brand_storefront(mesh, a, u, n, 42.0, 56.2, d_front, d_core, s, 'it_gallery')
            _brand_storefront(mesh, a, u, n, 56.4, L - 0.3, d_front, d_core, s, 'nio_house')

        elif i == 26:
            # NW Tiyuchang Rd extension (16.76 m): POP MART Flagship
            _brand_storefront(mesh, a, u, n, 0.3, L - 0.5, d_front, d_core, s, 'popmart')

        elif i == 0:
            # West Street Edge (32.46 m): MANNER COFFEE -> West Secondary Entrance -> 纷腾电影生活馆
            _brand_storefront(mesh, a, u, n, 0.4, 10.6, d_front, d_core, s, 'manner')
            _entrance_portal(mesh, a, u, n, 10.8, 21.0, d_front, d_core, s, grand=False, canopy_out=0.65)
            _brand_storefront(mesh, a, u, n, 21.2, L - 0.4, d_front, d_core, s, 'gda_cinema')

        elif i == 1:
            # Inner SW Courtyard North Wall (61.22 m): Real courtyard lifestyle shops + courtyard entrance
            _brand_storefront(mesh, a, u, n, 0.5, 14.5, d_front, d_core, s, 'gda_cinema')
            _brand_storefront(mesh, a, u, n, 14.8, 26.0, d_front, d_core, s, 'manner')
            _entrance_portal(mesh, a, u, n, 26.2, 36.2, d_front, d_core, s, grand=False, canopy_out=0.45)
            _brand_storefront(mesh, a, u, n, 36.4, 48.8, d_front, d_core, s, 'mstand')
            _brand_storefront(mesh, a, u, n, 49.0, L - 0.6, d_front, d_core, s, 'heytea')

        elif i == 13:
            # Inner SW Courtyard East Wall (23.46 m): Quiet lifestyle & cafe frontage
            _brand_storefront(mesh, a, u, n, 0.5, 11.5, d_front, d_core, s, 'lululemon')
            _brand_storefront(mesh, a, u, n, 11.8, L - 0.5, d_front, d_core, s, 'manner')

        elif L >= 2.3:
            # Curved SW Courtyard Facets: clean illuminated glass vitrines
            _brand_storefront(mesh, a, u, n, 0.05, L - 0.05, d_front, d_core, s, 'ne_white_a')


def build_guoda_north_atrium(mesh, p, s, detailed=True):
    """Photo-accurate North Atrium recessed sky-terrace loggia (baida_guoda_2020.jpg / lm_guoda_reverse_2017.jpg)."""
    band, fin, clear, deep, stone = s['band'], s['fin'], s['clear'], s['deep'], s['stone']
    lo, hi = p['z_m']
    pts = [Vector((x, y, 0.0)) for x, y in p['outline']]
    if sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]

    saved_portals = getattr(mesh, 'portals', None)
    if saved_portals is not None:
        mesh.portals = []

    try:
        best_i, best_len = 0, -1.0
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            L = (b - a).length
            u_cand = (b - a) / L
            n_cand = Vector((u_cand.y, -u_cand.x, 0.0))
            if n_cand.y > 0.7 and L > best_len:
                best_i, best_len = i, L
        a = pts[best_i]
        b = pts[(best_i + 1) % len(pts)]
        L = (b - a).length
        u = (b - a) / L
        n = Vector((u.y, -u.x, 0.0))

        depths = [-(pt - a).dot(n) for pt in pts]
        D = max(3.6, min(4.8, max(depths)))
        d_glass = D - 0.35

        def _glass_wall_quad(group, p_start, p_end, z0, z1):
            w = (p_end - p_start).length
            if w < 0.02 or z1 - z0 < 0.02:
                return
            verts = [(p_start.x, p_start.y, z0), (p_end.x, p_end.y, z0), (p_end.x, p_end.y, z1), (p_start.x, p_start.y, z1)]
            fi = len(mesh.faces)
            mesh.uv_faces[fi] = [(0.0, z0), (w, z0), (w, z1), (0.0, z1)]
            mesh.add(group, verts, [(0, 1, 2, 3)], deep)

        _glass_wall_quad('AtriumBackGlass', a - n * d_glass, b - n * d_glass, lo + 0.20, hi - 0.25)
        slab(mesh, 'AtriumBackCore', a, u, n, -0.10, L + 0.10, lo, hi, -D - 0.35, -d_glass - 0.08, band)
        _glass_wall_quad('AtriumCheekGlassL', a + n * 0.05, a - n * d_glass, lo + 0.20, hi - 0.25)
        _glass_wall_quad('AtriumCheekGlassR', b - n * d_glass, b + n * 0.05, lo + 0.20, hi - 0.25)
        slab(mesh, 'AtriumCheekBackL', a, u, n, -0.35, -0.06, lo, hi, -D - 0.20, 0.12, band)
        slab(mesh, 'AtriumCheekBackR', a, u, n, L + 0.06, L + 0.35, lo, hi, -D - 0.20, 0.12, band)

        slab(mesh, 'AtriumTerraceDeck', a, u, n, -0.15, L + 0.15, lo - 0.05, lo + 0.24, -D - 0.15, 0.15, stone)
        slab(mesh, 'AtriumRecessSoffit', a, u, n, -0.15, L + 0.15, hi - 0.32, hi + 0.08, -D - 0.15, 0.15, band)

        if detailed:
            # Back curtain wall mullions aligned cleanly to 2.78 m module (matching GuodaDeepGlass MullionSpacingU=2.78)
            n_mull = max(6, round(L / 2.78))
            for k in range(n_mull + 1):
                mx = L * k / n_mull
                mp = a + u * mx - n * (d_glass - 0.06)
                mould(mesh, 'AtriumBackMullion', mp + UP * (lo + 0.22), mp + UP * (hi - 0.28), 0.075, 0.12, band, n, 8)
            z_tr = lo + 4.40
            while z_tr < hi - 1.2:
                slab(mesh, 'AtriumBackTransom', a, u, n, 0.0, L, z_tr - 0.05, z_tr + 0.05, -d_glass - 0.02, -d_glass + 0.09, band)
                slab(mesh, 'AtriumCheekTransomL', a, u, n, -0.02, 0.07, z_tr - 0.05, z_tr + 0.05, -d_glass, 0.04, band)
                slab(mesh, 'AtriumCheekTransomR', a, u, n, L - 0.07, L + 0.02, z_tr - 0.05, z_tr + 0.05, -d_glass, 0.04, band)
                z_tr += 4.40
            for d_ch in (d_glass * 0.35, d_glass * 0.70):
                for side_x, side_n in ((0.03, u), (L - 0.03, -u)):
                    cp = a + u * side_x - n * d_ch
                    mould(mesh, 'AtriumCheekMullion', cp + UP * (lo + 0.22), cp + UP * (hi - 0.28), 0.07, 0.10, band, side_n, 8)
            slab(mesh, 'AtriumTerraceRailBase', a, u, n, 0.06, L - 0.06, lo + 0.24, lo + 0.36, -0.22, -0.08, band)
            _glass_pane(mesh, 'AtriumTerraceRailGlass', a, u, n, 0.06, L - 0.06, lo + 0.36, lo + 1.44, -0.15, clear)
            slab(mesh, 'AtriumTerraceHandrail', a, u, n, 0.06, L - 0.06, lo + 1.43, lo + 1.49, -0.19, -0.11, fin)
            n_rp = max(6, round(L / 2.2))
            for k in range(n_rp + 1):
                rp = a + u * (0.08 + (L - 0.16) * k / n_rp) - n * 0.15
                mould(mesh, 'AtriumTerraceRailPost', rp + UP * (lo + 0.34), rp + UP * (lo + 1.46), 0.045, 0.06, fin, n, 6)
    finally:
        if saved_portals is not None:
            mesh.portals = saved_portals
