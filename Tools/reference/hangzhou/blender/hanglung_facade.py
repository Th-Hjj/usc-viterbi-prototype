"""Photo-matched Hangzhou Westlake 66 North (Hang Lung Plaza North, lm_hanglung_north).

Architectural upgrade pass aligned to KPF & on-site completion photography:
- Sculptural KPF chamfered-rounded Urban Cell units (8-point rounded-chamfer satin aluminum
  outer sleeves, smooth 45-deg kiln-glazed ceramic reveals, deep dark-louver shadowboxes)
  with regional color harmony (NW deep oxblood -> North warm burnt-orange -> East ochre/amber)
  and crisp thin roof copings (no bloated white forehead bands).
- Right-handed outward-normal North Main Entrance (ad-13_2026.jpg / ad-05_2026.jpg):
  zero Z-fighting, 5 granite forecourt steps with chamfered returns, 6 glossy caramel-amber
  stepped west-jamb piers, east-jamb 3-row ceramic arm wrapping cleanly into the portal above
  clear glass, warm brushed-copper coffered micro-grid soffit (no harsh fluorescent white bars),
  freestanding white backlit 恒隆广场 WESTLAKE 66 letters standing over a slim silver canopy bar
  (no black box), single-sheet clear curtain wall, and wordless double-height stone lobby.
- True 3.0m recessed transparent double-height NW DESCENTE flagship corner behind single-sheet
  clear glass + bold floating 66 恒隆广场 WESTLAKE 66 emblem proud of the 6-row red curve.
- True 2.4m recessed smooth deep wine-burgundy B1OCK showcase on NE wing with restrained
  eye-level white B1OCK SELECT STORE marks and warm-copper underside wash on the protruding
  3-row terracotta arm.
- West (Xiaodazhi Ln) & East (Jingqingli) streetscapes alternating recessed clear-glass
  boutiques, light granite planters with greenery, refined brushed-silver louvers, and signature
  KPF warm-amber overhang washes (keeping Jingqingli clearance strictly compliant).
- T1 (90m) & T2 (150m) office towers with shared global arc-length s, 9.15m double-storey
  silver frames, 4.575m dark joints, cantilevered terrace canopies, and clear glass rails.
"""
import math
from mathutils import Vector
from wulin_facade import UP, wall_edges, slab, belt, mould
from wulin_landmark_geometry import phase, polygon
from make_hanglung_atlas import tile_uv, tile_aspect


def _detailed():
    return phase() != 'massing'


def _box(mesh, group, x0, x1, y0, y1, z0, z1, slot):
    """Axis-aligned solid box with strictly CCW outward normals (u=-X, out=+Y)."""
    if x1 - x0 < 0.003 or y1 - y0 < 0.003 or z1 - z0 < 0.001:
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


def _chamfer_rect(x0, z0, x1, z1, r):
    """8-point chamfered-rounded rectangle in CCW order for sculptural KPF aluminum sleeves."""
    r = max(0.005, min(r, (x1 - x0) * 0.38, (z1 - z0) * 0.38))
    return [
        (x0 + r, z0), (x1 - r, z0),
        (x1, z0 + r), (x1, z1 - r),
        (x1 - r, z1), (x0 + r, z1),
        (x0, z1 - r), (x0, z0 + r),
    ]


def _ceramic_cell(mesh, origin, u, n, width, h, fraction, metal, tile, back_slot, d_front=0.45, d_back=0.075):
    """Sculptural KPF Urban Cell: chamfered-rounded satin aluminum sleeve + deep glazed ceramic reveal."""
    hw = width * 0.5
    outer = _chamfer_rect(-hw, 0.0, hw, h, 0.088)
    inset = _chamfer_rect(-hw + 0.036, 0.044, hw - 0.036, h - 0.044, 0.074)

    avail = max(0.20, width - 0.17)
    w = max(0.16, min(avail, width * fraction))
    x0 = -hw + 0.090
    if x0 + w > hw - 0.080:
        x0 = hw - 0.080 - w
    x1 = x0 + w

    rim_outer = _chamfer_rect(x0 - 0.032, 0.088, x1 + 0.032, h - 0.088, 0.056)
    rim_inner = _chamfer_rect(x0, 0.128, x1, h - 0.128, 0.044)
    back = _chamfer_rect(x0 + 0.022, 0.168, x1 - 0.020, h - 0.168, 0.032)

    rings = (
        (outer, d_front - 0.024),
        (inset, d_front),
        (rim_outer, d_front - 0.008),
        (rim_inner, d_front - 0.056),
        (back, d_back),
    )
    vertices = [origin + u * x + UP * z + n * d for corners, d in rings for x, z in corners]
    faces = []
    mats = []
    ring_mats = (metal, metal, tile, tile)
    for r_idx, r_mat in enumerate(ring_mats):
        k = r_idx * 8
        for i in range(8):
            ni = (i + 1) % 8
            faces.append((k + i, k + ni, k + ni + 8, k + i + 8))
            mats.append(r_mat)
    # 3 clean convex quads capping the deep 8-gon dark louver shadowbox (outward +n)
    b = 32
    faces.extend([(b + 0, b + 1, b + 2, b + 7), (b + 2, b + 3, b + 6, b + 7), (b + 3, b + 4, b + 5, b + 6)])
    mats.extend([back_slot, back_slot, back_slot])
    mesh.add('GlazedTerracottaReveal', vertices, faces, mats)


def _frontage_cells(outline, pitch, row):
    """Space 0.90m cells continuously along curved chains, restarting at sharp corners."""
    edges = list(wall_edges(outline))
    joint = next((i for i, e in enumerate(edges) if e[1].dot(edges[i - 1][1]) < 0.78), 0)
    edges = edges[joint:] + edges[:joint]
    chains = []
    for edge in edges:
        if not chains or edge[1].dot(chains[-1][-1][1]) < 0.78:
            chains.append([])
        chains[-1].append(edge)
    for chain in chains:
        length = sum(e[3] for e in chain)
        if length < 0.17:
            continue
        count = max(1, round(length / pitch))
        width = length / count

        def sample(distance):
            for a, u, n, L in chain:
                if distance <= L:
                    return a + u * distance
                distance -= L
            return a + u * L

        for j in range(count + row % 2):
            start = max(0.0, (j - 0.5 * (row % 2)) * width)
            end = min(length, (j + 1 - 0.5 * (row % 2)) * width)
            if end - start < 0.18:
                continue
            a, b = sample(start), sample(end)
            u = (b - a).normalized()
            yield (a + b) * 0.5, u, Vector((u.y, -u.x, 0.0)), (b - a).length


def _ceramic_slot_for_world(wx, wy, row, tile_red, tile_ochre, tile_amber):
    """Calm regional KPF color wave (NW deep oxblood -> North bridge transition -> East warm ochre/amber)."""
    # Northwest curve & north-west wing: pure deep oxblood crimson (matches street_2026.jpg)
    if wx < 156.5 and wy > -168.0:
        return tile_red
    # North entrance bridge (156.5..173.5): gentle smooth gradient from oxblood to burnt orange
    if wx < 173.5 and wy > -152.0:
        t = (wx - 156.5) / 17.0
        wave = 0.5 + 0.5 * math.sin(wx * 0.28 + row * 0.45)
        if t < 0.40:
            return tile_red if wave < 0.78 else tile_ochre
        if t < 0.75:
            return tile_ochre if wave < 0.70 else tile_red
        return tile_ochre if wave < 0.82 else tile_amber
    # Northeast wing & protruding 3-row arm: refined terracotta burnt-orange with subtle warm amber shimmer
    if wx >= 173.5 and wy > -166.0:
        wave = math.sin(wx * 0.22 + wy * 0.18 + row * 0.55)
        return tile_amber if wave > 0.62 else tile_ochre
    # West & East streets going south: smooth north-warm-red to mid-ochre to south-amber gradient
    if wy > -186.0:
        return tile_ochre
    return tile_amber if math.sin(wy * 0.12 + row * 0.4) > 0.15 else tile_ochre


def _tower_ring_s(outline, anchor_xy):
    """Build CCW loop and per-vertex cumulative arc length anchored at shared corner."""
    pts = [Vector((x, y, 0.0)) for x, y in outline]
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts = pts[::-1]
    ax, ay = anchor_xy
    best_i = min(range(len(pts)), key=lambda i: (pts[i].x - ax) ** 2 + (pts[i].y - ay) ** 2)
    pts = pts[best_i:] + pts[:best_i]
    s = [0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        s.append(s[-1] + (b - a).length)
    return pts, s


def _tower_solid(mesh, part, glass, under, roof, anchor_xy, z_uv_ref, elevation=None):
    """Solid extrusion for T1/T2 with UV0 aligned to global arc-length s and storey height."""
    pts_2d, s_vals = _tower_ring_s(part['outline'], anchor_xy)
    n = len(pts_2d)
    for band in part['slices']:
        z0, z1 = band['z']
        piece = band['pieces'][0]
        orig_ring = piece['rings'][0]
        v_top_bot = [(x, y, elevation(x, y, z) if elevation else z) for z in (z0, z1) for x, y in orig_ring]
        no = len(orig_ring)
        fs = [tuple(reversed(t)) for t in piece['triangles']] + [tuple(no + j for j in t) for t in piece['triangles']]
        mats = [under] * len(piece['triangles']) + [roof] * len(piece['triangles'])
        mesh.add(part['id'] + '_caps', v_top_bot, fs, mats)

        side_pts = [(p.x, p.y, elevation(p.x, p.y, z) if elevation else z) for z in (z0, z1) for p in pts_2d]
        side_fs = []
        for i in range(n):
            j = (i + 1) % n
            fi = len(mesh.faces) + len(side_fs)
            v0_z = side_pts[i][2] - z_uv_ref
            v1_z = side_pts[j + n][2] - z_uv_ref
            mesh.uv_faces[fi] = [
                (s_vals[i], 1.0 - v0_z),
                (s_vals[i + 1], 1.0 - v0_z),
                (s_vals[i + 1], 1.0 - v1_z),
                (s_vals[i], 1.0 - v1_z),
            ]
            side_fs.append((i, j, j + n, i + n))
        mesh.add(part['id'] + '_walls', side_pts, side_fs, [glass] * len(side_fs))


def _tower_ribs(mesh, outline, anchor_xy, slot, spacing, z0, z1, width=0.18, depth=0.30, segs=8):
    """Place 3D vertical ribs at exact multiples of spacing along global arc-length s."""
    pts, s_vals = _tower_ring_s(outline, anchor_xy)
    n = len(pts)
    for i in range(n):
        a = pts[i]
        b = pts[(i + 1) % n]
        L = (b - a).length
        if L < 0.02:
            continue
        u = (b - a) / L
        out = Vector((u.y, -u.x, 0.0))
        s_start = s_vals[i]
        s_end = s_vals[i + 1]
        k = math.ceil((s_start + 0.02) / spacing)
        while k * spacing < s_end - 0.02:
            t = k * spacing - s_start
            at = a + u * t + out * (depth * 0.5)
            mould(mesh, 'ExtrudedFacadeFin', at + UP * z0, at + UP * z1, width, depth, slot, out, segs)
            k += 1


def _podium_solid(mesh, part, shop, under, roof, is_nw_fn, is_ne_fn, ax, ay):
    """Build podium solid slices while opening z=0..12.02m on NW flagship & z=0..5.84m on NE B1OCK
    so real 3D recessed interiors sit behind crystal-clear single-sheet storefront glass."""
    for s_idx, band in enumerate(part['slices']):
        z0, z1 = band['z']
        for piece in band['pieces']:
            rings = piece['rings']
            flat = [v for r in rings for v in r]
            n = len(flat)
            pts = [(x, y, z) for z in (z0, z1) for x, y in flat]
            cap_fs = [tuple(reversed(t)) for t in piece['triangles']] + [tuple(n + j for j in t) for t in piece['triangles']]
            cap_mats = [under] * len(piece['triangles']) + [roof] * len(piece['triangles'])
            mesh.add(part['id'] + f'_caps_{s_idx}', pts, cap_fs, cap_mats)

            # Build per-edge walls cleanly (opening ground storefront zones for true 3D interior depth)
            for ring in rings:
                # Ensure CCW for outward normals
                loop = [Vector((x, y, 0.0)) for x, y in ring]
                area = sum(a.x * b.y - b.x * a.y for a, b in zip(loop, loop[1:] + loop[:1]))
                if area < 0:
                    loop = loop[::-1]
                dist = 0.0
                for i, a in enumerate(loop):
                    b = loop[(i + 1) % len(loop)]
                    L = (b - a).length
                    if L < 0.01:
                        continue
                    u = (b - a) / L
                    out = Vector((u.y, -u.x, 0.0))
                    mid = (a + b) * 0.5
                    wx, wy = mid.x + ax, mid.y + ay

                    # Determine wall Z range (skipping open recessed glass zones on slice 0)
                    wall_z0, wall_z1 = z0, z1
                    skip = False
                    if s_idx == 0:
                        if is_nw_fn(mid, out):
                            wall_z0 = 12.64
                        elif is_ne_fn(mid, out):
                            wall_z0 = 5.84
                        elif abs(mid.x - 2.514) < 0.15 and 36.2 < mid.y < 56.3 and out.x < -0.8:
                            # Skip raw slice0 east jamb wall — replaced cleanly by non-coplanar East Jamb + ceramic turn-in
                            skip = True
                        elif abs(mid.y - 36.309) < 0.15 and -17.3 < mid.x < 2.6 and out.y > 0.8:
                            # Lobby back wall handled by LobbyBackStoneWall
                            skip = True

                    if not skip and wall_z1 - wall_z0 > 0.02:
                        w_pts = [
                            (a.x, a.y, wall_z0), (b.x, b.y, wall_z0),
                            (b.x, b.y, wall_z1), (a.x, a.y, wall_z1),
                        ]
                        fi = len(mesh.faces)
                        mesh.uv_faces[fi] = [(dist, wall_z0), (dist + L, wall_z0), (dist + L, wall_z1), (dist, wall_z1)]
                        mesh.add(part['id'] + f'_wall_{s_idx}', w_pts, [(0, 1, 2, 3)], [shop])
                    dist += L


def _build_north_entry_and_lobby(mesh, ax, ay, s):
    """Photo-matched north main entrance (ad-13_2026.jpg / ad-05_2026.jpg) with 100% CCW outward normals."""
    metal = s['HanglungAluminumFrame']
    frame_s = s['HanglungPodiumFrame']
    amber = s['HanglungCeramicAmber']
    ochre = s['HanglungCeramicOchre']
    back_slot = s['HanglungCellBack']
    under = s['HanglungSoffit']
    roof = s['HanglungRoofPaving']
    clear = s['HanglungRailingGlass']
    stone = s['HanglungInteriorStone']
    glow_int = s['HanglungInteriorGlow']
    cutout_slot = s['HanglungLogoCutoutGlow']
    sign_slot = s['HanglungSignGlow']

    x_w = 156.100 - ax   # -17.186
    x_e = 175.800 - ax   # +2.514
    w_span = x_e - x_w   # 19.700 m
    y_back = 36.309
    y_cw = 43.809
    y_step_top = 47.60
    uw = Vector((-1.0, 0.0, 0.0))
    north = Vector((0.0, 1.0, 0.0))
    west = Vector((-1.0, 0.0, 0.0))
    south = Vector((0.0, -1.0, 0.0))

    # 1. 5 light-granite forecourt steps (z=0..0.75m) — zero coplanar overlap with landing
    for step_i in range(4):
        z_hi = 0.15 * (step_i + 1)
        y_back_s = y_step_top + (3 - step_i) * 0.56
        y_front_s = y_back_s + 0.58
        # Chamfered side flair matches curved granite steps in ad-13_2026.jpg
        pad_x = 0.25 * (4 - step_i)
        _box(mesh, 'NorthEntryGraniteStep', x_w - pad_x, x_e + pad_x, y_back_s, y_front_s, 0.0, z_hi, roof)
        _box(mesh, 'NorthEntryStepShadow', x_w - pad_x, x_e + pad_x, y_front_s - 0.05, y_front_s + 0.01, z_hi - 0.045, z_hi - 0.004, frame_s)
    # Main entrance landing + interior lobby granite floor (z=0..0.75m)
    _box(mesh, 'NorthEntryLanding', x_w - 0.10, x_e + 0.10, y_back, y_step_top + 0.02, 0.0, 0.75, roof)

    # 2. West jamb: 6 stepped full-height high-gloss caramel-amber glazed ceramic piers (ad-13_2026.jpg)
    # Grounded cleanly to z=0.0 and tucked into west podium corner so zero sliver remains
    for k in range(6):
        px0 = x_w - 0.36 + k * 0.17
        px1 = px0 + 0.94
        py_front = 58.60 - k * 2.48
        py_back = py_front - 2.26
        _box(mesh, 'NorthEntryAmberPier', px0, px1, py_back, py_front, 0.0, 12.68, amber)
        # Subtle recessed shadow reveal between staggered piers
        _box(mesh, 'NorthEntryPierJoint', px0, px1 + 0.03, py_back - 0.05, py_back + 0.01, 0.0, 12.68, frame_s)

    # 3. East jamb (ad-13_2026.jpg / ad-05_2026.jpg): zero Z-fighting!
    # Rear section (y=43.809..49.80): clean dark architectural frame/stone portal cheek
    _box(mesh, 'NorthEntryEastJambRear', x_e - 0.18, x_e + 0.12, y_cw, 49.90, 0.0, 12.68, frame_s)
    # Front section (y=49.80..56.18):
    # - Upper z=6.24..11.68: 3-row chamfered ceramic cells wrapping seamlessly into the entrance cheek (facing -X)
    _box(mesh, 'EastJambCeramicBacking', x_e - 0.04, x_e + 0.16, 49.80, 56.18, 5.84, 12.68, frame_s)
    _box(mesh, 'EastJambMidShadowGlass', x_e - 0.14, x_e - 0.02, 49.85, 56.18, 11.72, 12.66, s['HanglungTowerGlass'])
    _box(mesh, 'EastJambLowerCanopy', x_e - 0.56, x_e + 0.12, 49.80, 56.25, 5.84, 6.24, under)
    _box(mesh, 'EastJambLowerTopTrim', x_e - 0.56, x_e + 0.12, 49.80, 56.25, 11.66, 11.84, metal)
    jamb_orig = Vector((x_e, 56.18, 0.0))  # u = -Y (south), out = (-1, 0, 0) (west into entrance!)
    jamb_len = 6.30
    jamb_count = 7
    cell_w = jamb_len / jamb_count
    for row in range(3):
        cz = 6.24 + 1.80 * row
        for j in range(jamb_count):
            c_mid = jamb_orig + south * ((j + 0.5) * cell_w) + UP * cz
            _ceramic_cell(
                mesh, c_mid, south, west, cell_w - 0.018, 1.78, 0.52,
                metal, ochre if (j + row) % 3 != 0 else amber, back_slot,
                d_front=0.52, d_back=0.10,
            )
    # - Lower z=0.0..5.84: watertight B1OCK clear-glass return bays with deep wine-burgundy interior behind
    _sign_quad(mesh, 'EastJambB1ockBackdrop', jamb_orig, south, west, 0.05, jamb_len - 0.05, 0.02, 5.82, -1.60, 'b1ock_backdrop', sign_slot)
    _box(mesh, 'EastJambB1ockCornerCore', x_e + 1.55, x_e + 1.85, 49.70, 56.15, 0.0, 5.86, frame_s)
    _box(mesh, 'EastJambB1ockSouthSeal', x_e - 0.14, x_e + 1.85, 49.70, 49.90, 0.0, 5.86, frame_s)
    _box(mesh, 'EastJambB1ockCornerPost', x_e - 0.22, x_e + 0.06, 56.08, 56.28, 0.0, 5.86, frame_s)
    _box(mesh, 'EastJambB1ockFloor', x_e - 0.14, x_e + 1.85, 49.80, 56.18, 0.0, 0.12, frame_s)
    _box(mesh, 'EastJambB1ockCeiling', x_e - 0.14, x_e + 1.85, 49.80, 56.18, 5.74, 5.86, under)
    for j in range(3):
        bx0 = j * jamb_len / 3.0
        bx1 = (j + 1) * jamb_len / 3.0
        _glass_pane(mesh, 'EastJambReturnGlass', jamb_orig, south, west, bx0 + 0.045, bx1 - 0.045, 0.08, 5.82, 0.14, clear)
        _box(mesh, 'EastJambReturnMullion', x_e - 0.22, x_e - 0.04, 56.18 - bx0 - 0.045, 56.18 - bx0 + 0.045, 0.0, 5.84, frame_s)

    # 4. Warm brushed-copper coffered micro-grid soffit ceiling (ad-13_2026.jpg — NO harsh fluorescent white bars!)
    _box(mesh, 'NorthEntrySoffit', x_w - 0.20, x_e + 0.10, y_cw, 56.15, 12.66, 12.96, under)
    # Subtle architectural copper coffer grid ribs (3.5cm relief, matte dark bronze joints)
    for j in range(10):
        yb = y_cw + 0.65 + j * 1.24
        _box(mesh, 'EntranceSoffitSeamY', x_w + 0.80, x_e - 0.18, yb, yb + 0.055, 12.625, 12.665, frame_s)
    for ix in range(12):
        xb = x_w + 1.20 + ix * 1.56
        if xb < x_e - 0.30:
            _box(mesh, 'EntranceSoffitSeamX', xb, xb + 0.055, y_cw + 0.20, 55.80, 12.625, 12.665, frame_s)
    # Restrained concealed warm grazing wash ONLY along the curtain-wall edge & amber pier edge
    _box(mesh, 'EntranceRearCoveWash', x_w + 1.15, x_e - 0.30, y_cw + 0.14, y_cw + 0.36, 12.62, 12.66, glow_int)
    _box(mesh, 'EntranceWestCoveWash', x_w + 0.88, x_w + 1.08, y_cw + 0.40, 55.40, 12.62, 12.66, glow_int)
    # Note: the curved silver entrance header fascia is built along the true podium outline in _build_podium()
    # so it follows the angled bridge continuously with zero stepped notch.

    # 5. Ultra-clean glazed entrance curtain wall (single-sheet clear glass at y_cw=43.809, z=0.75..12.66m)
    orig_cw_out = Vector((x_e, y_cw, 0.0))  # u = -X (west), out = +Y (north) -> strictly outward!
    x_left_in = x_w + 1.12   # clear of stepped west amber piers
    x_right_in = x_e - 0.20  # clear of east jamb
    cw_w = x_right_in - x_left_in
    bays = 9
    bay_w = cw_w / bays
    for j in range(bays + 1):
        mx = x_right_in - j * bay_w
        _box(mesh, 'NorthEntryCurtainMullion', mx - 0.04, mx + 0.04, y_cw - 0.08, y_cw + 0.08, 0.75, 12.66, frame_s)
    for j in range(bays):
        u0 = (x_e - x_right_in) + j * bay_w + 0.04
        u1 = (x_e - x_right_in) + (j + 1) * bay_w - 0.04
        _glass_pane(mesh, 'NorthEntryDoorGlass', orig_cw_out, uw, north, u0, u1, 0.84, 3.85, 0.0, clear)
        _glass_pane(mesh, 'NorthEntryUpperGlass', orig_cw_out, uw, north, u0, u1, 4.18, 12.66, 0.0, clear)
        if 1 <= j <= 7:
            mid_x = x_right_in - (j + 0.5) * bay_w
            _box(mesh, 'NorthEntryDoorCenterStile', mid_x - 0.025, mid_x + 0.025, y_cw - 0.04, y_cw + 0.04, 0.75, 3.85, frame_s)
            _box(mesh, 'NorthEntryDoorKick', x_right_in - (j + 1) * bay_w + 0.04, x_right_in - j * bay_w - 0.04, y_cw - 0.04, y_cw + 0.04, 0.75, 0.88, frame_s)
    # Crisp fine horizontal transoms
    for tz in (6.80, 9.75):
        _box(mesh, 'NorthEntryUpperTransom', x_left_in, x_right_in, y_cw - 0.06, y_cw + 0.06, tz - 0.04, tz + 0.04, frame_s)

    # Slim silver entrance canopy bar (z=3.85..4.18) + freestanding backlit white 恒隆广场 WESTLAKE 66 letters (NO black box!)
    _box(mesh, 'NorthEntryCanopyBar', x_left_in + 0.30, x_right_in - 0.30, y_cw - 0.12, y_cw + 0.92, 3.85, 4.18, metal)
    _box(mesh, 'NorthEntryCanopyCove', x_left_in + 0.55, x_right_in - 0.55, y_cw + 0.12, y_cw + 0.55, 3.81, 3.85, glow_int)
    u_mid = (x_e - 0.5 * (x_left_in + x_right_in))
    _sign_quad_fit(
        mesh, 'NorthEntrySignCutout', orig_cw_out, uw, north,
        u_mid, 4.54, 6.80, 0.85, 0.88, 'entry_main_bar', cutout_slot,
    )

    # 6. Recessed double-height wordless stone lobby (y=36.309..43.809, z=0.75..12.66m, all CCW outward!)
    _box(mesh, 'LobbyBackStoneWall', x_w, x_e, y_back, y_back + 0.36, 0.75, 12.66, stone)
    for j in range(11):
        fx = x_w + 1.35 + j * 1.62
        _box(mesh, 'LobbyBackFlute', fx, fx + 0.22, y_back + 0.36, y_back + 0.58, 0.75, 12.40, stone)
    _box(mesh, 'LobbyWestLining', x_w + 0.04, x_w + 0.34, y_back + 0.10, y_cw, 0.75, 12.66, stone)
    _box(mesh, 'LobbyEastLining', x_e - 0.34, x_e - 0.04, y_back + 0.10, y_cw, 0.75, 12.66, stone)
    # 2F minimalist mezzanine slab + warm concealed cove
    _box(mesh, 'LobbyMezzanineSlab', x_w + 0.34, x_e - 0.34, y_back + 0.36, y_back + 3.90, 5.85, 6.24, stone)
    _box(mesh, 'LobbyMezzanineCove', x_w + 0.55, x_e - 0.55, y_back + 0.45, y_back + 3.82, 5.77, 5.85, glow_int)
    # 2 minimalist interior stone piers
    for px in (x_w + 5.70, x_e - 5.30):
        _box(mesh, 'LobbyInteriorPier', px - 0.36, px + 0.36, y_back + 3.30, y_back + 4.02, 0.75, 12.66, stone)
    # Lobby ceiling + warm dual-mode recessed coves
    _box(mesh, 'LobbyCeiling', x_w + 0.20, x_e - 0.20, y_back + 0.10, y_cw, 12.46, 12.68, stone)
    for cy in (y_back + 1.50, y_back + 4.60):
        _box(mesh, 'LobbyCeilingGlow', x_w + 1.20, x_e - 1.20, cy, cy + 0.48, 12.39, 12.46, glow_int)
    _box(mesh, 'LobbyBackCoveGlow', x_w + 1.10, x_e - 1.10, y_back + 0.42, y_back + 0.68, 0.75, 0.90, glow_int)


def _build_recessed_boutique(mesh, a, u, n, L, z0, z1, depth, slots, sign_tile=None, art_tile=None, has_2f=False):
    """Recessed 1F/2F boutique behind single-sheet clear glass with wordless matte stone room."""
    clear, frame_s, stone, glow_int, sign_slot = slots
    slab(mesh, 'BoutiqueBackWall', a, u, n, 0.02, L - 0.02, z0, z1, -depth, -depth + 0.18, stone)
    slab(mesh, 'BoutiqueFloor', a, u, n, 0.02, L - 0.02, z0, z0 + 0.10, -depth, 0.12, stone)
    slab(mesh, 'BoutiqueCeiling', a, u, n, 0.02, L - 0.02, z1 - 0.14, z1, -depth, 0.12, stone)
    slab(mesh, 'BoutiqueSideL', a, u, n, 0.02, 0.16, z0, z1, -depth, 0.12, stone)
    slab(mesh, 'BoutiqueSideR', a, u, n, L - 0.16, L - 0.02, z0, z1, -depth, 0.12, stone)
    slab(mesh, 'BoutiqueCeilingGlow', a, u, n, 0.35, L - 0.35, z1 - 0.20, z1 - 0.14, -depth * 0.75, -depth * 0.38, glow_int)

    if art_tile and L > 3.2:
        _sign_quad_fit(
            mesh, 'BoutiqueArtWall', a, u, n, L * 0.5, z0 + min(2.6, (z1 - z0) * 0.48),
            min(L * 0.52, 3.0), min(z1 - z0 - 1.2, 3.4), -depth + 0.22, art_tile, sign_slot,
        )
    elif L > 4.0:
        num_p = min(3, max(1, int(L / 4.2)))
        for k in range(num_p):
            px = L * (k + 0.5) / num_p
            slab(mesh, 'BoutiqueDisplayPlinth', a, u, n, px - 0.55, px + 0.55, z0 + 0.10, z0 + 0.90,
                 -depth * 0.62, -depth * 0.30, stone)

    bays = max(1, round(L / 2.25))
    for j in range(bays + 1):
        mx = L * j / bays
        slab(mesh, 'BoutiqueMullion', a, u, n, mx - 0.042, mx + 0.042, z0, z1, 0.04, 0.20, frame_s)
    for j in range(bays):
        x0 = L * j / bays + 0.042
        x1 = L * (j + 1) / bays - 0.042
        _glass_pane(mesh, 'BoutiqueClearGlass', a, u, n, x0, x1, z0 + 0.06, z1 - 0.06, 0.13, clear)


def _build_louver_bay(mesh, a, u, n, L, z0, z1, metal, stone, frame_s, pitch=0.34):
    """Brushed silver vertical architectural louver screen over dark matte backing (Lumen-safe >= 5cm)."""
    slab(mesh, 'LouverBackingWall', a, u, n, 0.0, L, z0, z1, -0.05, 0.05, frame_s)
    slab(mesh, 'LouverTopCap', a, u, n, 0.0, L, z1 - 0.14, z1, 0.0, 0.22, metal)
    slab(mesh, 'LouverBotCap', a, u, n, 0.0, L, z0, z0 + 0.14, 0.0, 0.22, metal)
    count = max(2, int(L / pitch))
    for j in range(count):
        lx = L * (j + 0.5) / count
        slab(mesh, 'VerticalSilverLouver', a, u, n, lx - 0.026, lx + 0.026, z0 + 0.13, z1 - 0.13, 0.05, 0.18, metal)


def _build_podium(mesh, p, s):
    metal = s['HanglungAluminumFrame']
    tile_red = s['HanglungCeramicRed']
    tile_ochre = s['HanglungCeramicOchre']
    tile_amber = s['HanglungCeramicAmber']
    back_slot = s['HanglungCellBack']
    frame_s = s['HanglungPodiumFrame']
    shop = s['HanglungShopfront']
    under = s['HanglungSoffit']
    clear = s['HanglungRailingGlass']
    roof = s['HanglungRoofPaving']
    foliage = s['HanglungRoofFoliage']
    stone = s['HanglungInteriorStone']
    glow_int = s['HanglungInteriorGlow']
    sign_slot = s['HanglungSignGlow']
    cutout_slot = s['HanglungLogoCutoutGlow']
    tower_glass = s['HanglungTowerGlass']

    lo, hi = p['z_m']
    ax, ay = p['_anchor']

    def is_nw_flagship(pt, n):
        wx, wy = pt.x + ax, pt.y + ay
        return wx < 154.9 and wy > -148.2 and (n.y > -0.15 or n.x < -0.4)

    def is_ne_protruding_wing(pt, n):
        wx, wy = pt.x + ax, pt.y + ay
        return 175.3 <= wx <= 200.8 and wy > -145.0 and n.y > 0.72

    # Podium solid with true recessed ground-floor openings on NW DESCENTE & NE B1OCK
    _podium_solid(mesh, p, shop, under, roof, is_nw_flagship, is_ne_protruding_wing, ax, ay)

    # 1. North main entrance & recessed lobby (all CCW outward, zero Z-fighting)
    _build_north_entry_and_lobby(mesh, ax, ay, s)

    # 2. NW Flagship (DESCENTE): TRUE 3.0m deep transparent 12m double-height showcase behind clear glass!
    nw_edges = []
    for a, u, n, L in wall_edges(p['outline']):
        mid = a + u * (L * 0.5)
        if not is_nw_flagship(mid, n):
            continue
        nw_edges.append((a, u, n, L))
        depth = 3.0
        # Real recessed bright architectural interior room (warm stone walls, 2F slab, columns, concealed coves)
        slab(mesh, 'NWInteriorBackWall', a, u, n, -0.25, L + 0.25, 0.05, 12.64, -depth, -depth + 0.22, stone)
        slab(mesh, 'NWInteriorFloor', a, u, n, -0.20, L + 0.20, 0.0, 0.12, -depth, 0.18, roof)
        slab(mesh, 'NWInterior2FSlab', a, u, n, -0.20, L + 0.20, 6.10, 6.44, -depth, -0.22, stone)
        slab(mesh, 'NWInteriorCeiling', a, u, n, -0.20, L + 0.20, 12.48, 12.66, -depth, 0.18, stone)
        slab(mesh, 'NWShopCoveGlow1F', a, u, n, 0.10, L - 0.10, 5.98, 6.08, -depth * 0.72, -0.40, glow_int)
        slab(mesh, 'NWShopCoveGlow2F', a, u, n, 0.10, L - 0.10, 12.36, 12.47, -depth * 0.72, -0.35, glow_int)
        if L > 4.5:
            slab(mesh, 'NWInteriorColumn', a, u, n, L * 0.5 - 0.30, L * 0.5 + 0.30, 0.12, 12.50, -1.75, -1.15, stone)
        # Crystal-clear single-sheet double-height curtain wall + crisp fine mullions
        bays = max(1, round(L / 2.25))
        for j in range(bays):
            x0 = L * j / bays + 0.042
            x1 = L * (j + 1) / bays - 0.042
            _glass_pane(mesh, 'DisplayCurtainGlass', a, u, n, x0, x1, 0.10, 12.64, 0.18, clear)
            slab(mesh, 'TwoFloorCurtainMullion', a, u, n, L * j / bays - 0.042, L * j / bays + 0.042, 0.08, 12.66, 0.10, 0.24, frame_s)
        slab(mesh, 'StoreyTransom', a, u, n, 0.0, L, 6.18, 6.34, 0.10, 0.25, frame_s)
        # Sleek satin-silver rolled shop fascia matching NorthBridgeHeaderFascia (z=12.64..13.56m, zero step!)
        slab(mesh, 'SilverRolledShopFascia', a, u, n, 0.0, L, 12.64, 13.56, -0.14, 0.46, metal)
        slab(mesh, 'UpperScreenBacking', a, u, n, 0.0, L, 19.145, 24.72, -0.08, 0.02, frame_s)
        slab(mesh, 'UpperScreenRoofReturn', a, u, n, 0.0, L, 24.58, 24.72, -2.80, 0.12, roof)

    # Clean brushed-silver corner miter trim at Vertex 23 (-18.538, 60.755) sealing NW wrap <-> North Bridge bend
    _box(mesh, 'NWBridgeCornerMiter', -18.72, -18.28, 60.58, 61.16, 12.64, 19.16, metal)

    # Mount crisp white DESCENTE cutout sign inside NW 2F clear glass (matched to street_2026.jpg)
    for a, u, n, L in nw_edges:
        mid = a + u * (L * 0.5)
        wx = mid.x + ax
        if 141.0 < wx < 153.5 and L > 5.0 and n.y > 0.7:
            _sign_quad_fit(
                mesh, 'DescenteFlagshipSign', a, u, n,
                L * 0.52, 7.15, min(L * 0.68, 4.10), 0.78, -0.18, 'descente_sign', cutout_slot,
            )
            break

    # Mount BOLD sculptural 66 恒隆广场 WESTLAKE 66 floating proud of the 6-row NW red ceramic curve
    for a, u, n, L in nw_edges:
        mid = a + u * (L * 0.5)
        wx = mid.x + ax
        if 135.0 < wx < 147.0 and L > 8.0 and n.y > 0.8:
            # Subtle brushed-dark mounting rails anchoring the floating 66 emblem onto the cells
            for rz in (18.95, 20.05):
                slab(mesh, 'NW66MountRail', a, u, n, L * 0.16, L * 0.68, rz - 0.04, rz + 0.04, 0.43, 0.56, frame_s)
            _sign_quad_fit(
                mesh, 'NWCorner66Sign', a, u, n,
                L * 0.42, 19.50, 7.50, 2.48, 0.62, 'nw_corner_66_sign', cutout_slot,
            )
            break

    # 6 continuous rows of sculptural chamfered deep-red cells at EXACT 1.83m pitch (13.56..24.54m)
    # so rows 0, 1, 2 align to 0.000m with West Street and North Bridge!
    for row in range(6):
        z = 13.56 + 1.83 * row
        for pos, u, n, width in _frontage_cells(p['outline'], 0.90 if _detailed() else 1.80, row):
            if is_nw_flagship(pos, n):
                _ceramic_cell(mesh, pos + UP * z, u, n, width - 0.018, 1.81, 0.52, metal, tile_red, back_slot)
    for pos, u, n, width in _frontage_cells(p['outline'], 0.90 if _detailed() else 1.80, 0):
        if is_nw_flagship(pos, n):
            slab(mesh, 'NWTopCoping', pos - u * (width * 0.52), u, n, 0.0, width * 1.04, 24.54, 24.72, -0.06, 0.46, metal)

    # 3. NE Wing: TRUE 2.4m deep smooth wine-burgundy B1OCK showcase + lower protruding 3-row arm + warm soffit wash
    b1ock_sign_placed = 0
    for a, u, n, L in wall_edges(p['outline']):
        mid = a + u * (L * 0.5)
        if not is_ne_protruding_wing(mid, n):
            continue
        wx = mid.x + ax
        depth = 2.40
        # Smooth joint-free deep wine-burgundy recessed interior wall (matches ad-13 & ad-04!)
        _sign_quad(mesh, 'B1ockInteriorBackdrop', a, u, n, -0.15, L + 0.15, 0.05, 5.82, -depth, 'b1ock_backdrop', sign_slot)
        slab(mesh, 'B1ockFloor', a, u, n, -0.10, L + 0.10, 0.0, 0.10, -depth, 0.16, frame_s)
        slab(mesh, 'B1ockCeiling', a, u, n, -0.10, L + 0.10, 5.72, 5.86, -depth, 0.16, under)
        slab(mesh, 'B1ockCoveGlow', a, u, n, 0.15, L - 0.15, 5.62, 5.72, -depth * 0.72, -0.45, glow_int)
        # Crystal-clear single-sheet storefront glass + fine dark mullions
        bays = max(1, round(L / 2.25))
        for j in range(bays):
            x0 = L * j / bays + 0.040
            x1 = L * (j + 1) / bays - 0.040
            _glass_pane(mesh, 'B1ockClearGlass', a, u, n, x0, x1, 0.08, 5.82, 0.18, clear)
            slab(mesh, 'B1ockMullion', a, u, n, L * j / bays - 0.040, L * j / bays + 0.040, 0.05, 5.85, 0.10, 0.24, frame_s)
        # Restrained eye-level white B1OCK SELECT STORE mark (z=2.95m, just like ad-13_2026.jpg)
        if 176.5 < wx < 196.0 and L > 4.0 and b1ock_sign_placed < 2:
            bay_w = L / bays
            target_bay = max(0, bays // 2)
            bay_mid = L * (target_bay + 0.5) / bays
            _sign_quad_fit(
                mesh, 'B1ockSign', a, u, n,
                bay_mid, 2.95, min(bay_w - 0.36, 1.55), 0.36, 0.08, 'b1ock_sign', cutout_slot,
            )
            b1ock_sign_placed += 1
        # Protruding 3-row terracotta arm copper soffit + signature warm underside wash (aligned to exact 1.83m grid!)
        slab(mesh, 'LowerArmSoffit', a, u, n, 0.0, L, 5.86, 6.24, -0.05, 1.06, under)
        slab(mesh, 'LowerArmWarmWash', a, u, n, 0.10, L - 0.10, 5.82, 5.86, 0.28, 0.48, glow_int)
        slab(mesh, 'LowerArmTopCoping', a, u, n, 0.0, L, 11.73, 11.88, 0.0, 1.06, metal)
        slab(mesh, 'MidShadowWindowGlass', a, u, n, 0.0, L, 11.88, 13.42, 0.02, 0.12, tower_glass)
        slab(mesh, 'UpperArmSoffit', a, u, n, 0.0, L, 13.42, 13.56, -0.05, 0.46, metal)

    # Clean brushed-silver end-cap sealing the east end of the NE protruding arm at Vertex 30 (27.50, 62.45)
    _box(mesh, 'LowerArmEastEndCap', 27.36, 27.58, 62.35, 63.48, 5.86, 11.88, metal)

    # Lower 3-row protruding sculptural terracotta arm along NE wing (exact 1.83m grid: z=6.24..11.73m)
    for row in range(3):
        z = 6.24 + 1.83 * row
        for pos, u, n, width in _frontage_cells(p['outline'], 0.90 if _detailed() else 1.80, row):
            if is_ne_protruding_wing(pos, n):
                t_slot = _ceramic_slot_for_world(pos.x + ax, pos.y + ay, row, tile_red, tile_ochre, tile_amber)
                _ceramic_cell(
                    mesh, pos + UP * z, u, n, width - 0.018, 1.81, 0.56,
                    metal, t_slot, back_slot, d_front=1.06, d_back=0.68,
                )

    # 4. Upper sculptural terracotta bands across all remaining podium walls (exact 1.83m grid from top=19.05m)
    stations = [(Vector(r['start_xy']), Vector(r['end_xy']), r) for r in p['wall_runs']]

    def run_row_count(run, t):
        c0, c1 = run['row_count']
        if c0 == c1:
            return c0
        if abs(c1 - c0) >= 3:
            return c0 if t < 0.35 else round((c0 + c1) * 0.5) if t < 0.70 else c1
        return c0 if t < 0.5 else c1

    def cell_z_floor(wx, wy):
        if wy > -148.0 and 154.8 < wx < 200.8:
            return 13.54
        if wx >= 200.8 and wy > -150.0:
            # Uniform 5-row bottom datum around NE curved corner (zero hanging orphan cells!)
            return 9.88
        return 6.20

    for row in range(8):
        for pos, u, n, width in _frontage_cells(p['outline'], 0.90 if _detailed() else 1.80, row):
            if is_nw_flagship(pos, n):
                continue
            wx, wy = pos.x + ax, pos.y + ay
            world = Vector((wx, wy))
            nearest = None
            for first, last, run in stations:
                axis = last - first
                t = max(0.0, min(1.0, axis.dot(world - first) / axis.length_squared))
                dist = (world - (first + axis * t)).length
                if nearest is None or dist < nearest[0]:
                    nearest = (dist, run, t)
            dist, run, t = nearest
            if dist > 4.20:
                continue
            count = run_row_count(run, t)
            if row >= count:
                continue
            top = hi - 0.10 - (3.66 if run.get('transition') == 'lower top edge' else 0.0)
            z = top - (row + 1) * 1.83
            if z < cell_z_floor(wx, wy):
                continue
            aperture = (0.72, 0.70, 0.62, 0.48, 0.38, 0.28, 0.20)[int((1.0 + math.sin(t * 5.2 + row * 0.14)) * 2.8)]
            t_slot = _ceramic_slot_for_world(wx, wy, row, tile_red, tile_ochre, tile_amber)
            _ceramic_cell(mesh, pos + UP * z, u, n, width - 0.018, 1.81, aperture, metal, t_slot, back_slot)

    # Crisp thin brushed-silver top & bottom coping (forms seamless curved header fascia across North Entrance!)
    for pos, u, n, width in _frontage_cells(p['outline'], 0.90 if _detailed() else 1.80, 0):
        if is_nw_flagship(pos, n):
            continue
        wx, wy = pos.x + ax, pos.y + ay
        world = Vector((wx, wy))
        nearest = None
        for first, last, run in stations:
            axis = last - first
            t = max(0.0, min(1.0, axis.dot(world - first) / axis.length_squared))
            dist = (world - (first + axis * t)).length
            if nearest is None or dist < nearest[0]:
                nearest = (dist, run, t)
        dist, run, t = nearest
        if dist > 4.20:
            continue
        count = run_row_count(run, t)
        top = hi - 0.10 - (3.66 if run.get('transition') == 'lower top edge' else 0.0)
        z_floor = cell_z_floor(wx, wy)
        valid_rows = [r for r in range(count) if top - (r + 1) * 1.83 >= z_floor]
        if not valid_rows:
            continue
        z_bot = top - (max(valid_rows) + 1) * 1.83
        # Above north entrance bridge (154.8..176.2), drop the bottom fascia to meet the entrance soffit.
        # It stops 2 cm below the soffit's underside (12.66): the fascia reaches 0.35 m behind the facade, and with
        # both undersides at 12.66 an 0.8 m strip of the two fought for the same depth and flickered black.
        if wy > -148.0 and 154.8 < wx < 176.2:
            slab(mesh, 'NorthBridgeHeaderFascia', pos - u * (width * 0.52), u, n, 0.0, width * 1.04, 12.64, z_bot + 0.01, -0.35, 0.46, metal)
        else:
            slab(mesh, 'CeramicBottomCoping', pos - u * (width * 0.52), u, n, 0.0, width * 1.04, z_bot - 0.15, z_bot + 0.01, -0.06, 0.45, metal)
        slab(mesh, 'CeramicTopCoping', pos - u * (width * 0.52), u, n, 0.0, width * 1.04, top - 0.01, top + 0.11, -0.06, 0.45, metal)

    # 5. West (Xiaodazhi Ln), East (Jingqingli), South (Yesutang Ln) refined streetscapes
    # Break up long grey fences: alternate warm glazed showcases, refined silver louvers, light granite planters & warm overhang washes!
    art_tiles = ('editorial_warm_1', 'editorial_cool_2', 'editorial_terracotta_3')
    west_idx = 0
    for a, u, n, L in wall_edges(p['slices'][0]['pieces'][0]['rings'][0]):
        mid = a + u * (L * 0.5)
        wx, wy = mid.x + ax, mid.y + ay
        if L < 2.2:
            continue
        if wy > -159.5 and 155.5 < wx < 176.2:
            continue
        if is_nw_flagship(mid, n) or is_ne_protruding_wing(mid, n):
            continue

        if n.x < -0.55:
            # West street (Xiaodazhi Ln, lm_hanglung_06_2026.webp): light granite planters, glass bays, silver louvers, warm copper overhang
            n_segs = max(1, round(L / 13.0))
            for seg_i in range(n_segs):
                sx0 = L * seg_i / n_segs
                sx1 = L * (seg_i + 1) / n_segs
                sL = sx1 - sx0
                sa = a + u * sx0
                swy = (sa + u * (sL * 0.5)).y + ay
                if -192.0 < swy < -178.0 and sL > 6.0:
                    # West secondary entrance (06_2026.webp)
                    slab(mesh, 'WestSubEntryCanopy', sa, u, n, 0.0, sL, 4.68, 4.98, 0.0, 1.32, metal)
                    slab(mesh, 'WestSubEntrySoffit', sa, u, n, 0.1, sL - 0.1, 4.62, 4.68, 0.05, 1.28, under)
                    slab(mesh, 'WestSubEntryCove', sa, u, n, 0.3, sL - 0.3, 4.58, 4.62, 0.22, 0.42, glow_int)
                    _sign_quad_fit(mesh, 'WestSubEntrySign', sa, u, n, sL * 0.5, 5.26, min(sL * 0.68, 4.8), 0.56, 1.30, 'west_sub_entry', cutout_slot)
                    _build_recessed_boutique(
                        mesh, sa, u, n, sL, 0.05, 4.62, 0.25,
                        (clear, frame_s, stone, glow_int, sign_slot),
                        art_tile='editorial_warm_1',
                    )
                elif west_idx % 3 == 1:
                    _build_louver_bay(mesh, sa, u, n, sL, 0.92, 5.84, metal, stone, frame_s, pitch=0.34)
                    slab(mesh, 'WestGranitePlanterWall', sa, u, n, 0.0, sL, 0.0, 0.92, 0.0, 0.88, roof)
                    slab(mesh, 'WestPlanterGreen', sa, u, n, 0.05, sL - 0.05, 0.90, 1.12, 0.14, 0.78, foliage)
                else:
                    slab(mesh, 'WestBoutiqueBacking', sa, u, n, 0.0, sL, 0.05, 5.84, 0.01, 0.06, stone)
                    slab(mesh, 'WestBoutiqueCove', sa, u, n, 0.1, sL - 0.1, 5.60, 5.80, 0.06, 0.18, glow_int)
                    bays = max(1, round(sL / 2.30))
                    for j in range(bays):
                        _glass_pane(mesh, 'WestBoutiqueGlass', sa, u, n, sL * j / bays + 0.042, sL * (j + 1) / bays - 0.042, 0.92, 5.82, 0.20, clear)
                        slab(mesh, 'WestBoutiqueMullion', sa, u, n, sL * j / bays - 0.042, sL * j / bays + 0.042, 0.92, 5.84, 0.12, 0.25, frame_s)
                    _sign_quad_fit(mesh, 'WestBoutiqueArt', sa, u, n, sL * 0.5, 3.32, min(sL * 0.42, 2.50), 3.10, 0.08, art_tiles[west_idx % 3], sign_slot)
                    slab(mesh, 'WestGranitePlanterWall', sa, u, n, 0.0, sL, 0.0, 0.92, 0.0, 0.82, roof)
                    slab(mesh, 'WestPlanterGreen', sa, u, n, 0.05, sL - 0.05, 0.90, 1.12, 0.14, 0.72, foliage)
                # Warm copper overhang soffit + subtle amber wash strip (lm_hanglung_06_2026.webp signature!)
                slab(mesh, 'WestGroundCanopy', sa, u, n, 0.0, sL, 5.84, 6.00, 0.0, 0.55, under)
                slab(mesh, 'WestCanopyWarmWash', sa, u, n, 0.10, sL - 0.10, 5.80, 5.84, 0.22, 0.36, glow_int)
                west_idx += 1
        elif n.x > 0.55 or n.y < -0.55:
            # East (Jingqingli, strict <=0.30m projection for sidewalk clearance!) & South (Yesutang Ln)
            # Alternate warm glazed storefronts (2/3) & refined silver louvers (1/3) — no monolithic grey fence!
            n_segs = max(1, round(L / 10.5))
            for seg_i in range(n_segs):
                sx0 = L * seg_i / n_segs
                sx1 = L * (seg_i + 1) / n_segs
                sL = sx1 - sx0
                sa = a + u * sx0
                if seg_i % 3 == 1:
                    _build_louver_bay(mesh, sa, u, n, sL, 0.88, 5.82, metal, stone, frame_s, pitch=0.36)
                else:
                    slab(mesh, 'EastSouthGlassBacking', sa, u, n, 0.0, sL, 0.88, 5.82, 0.01, 0.06, stone)
                    slab(mesh, 'EastSouthCoveGlow', sa, u, n, 0.1, sL - 0.1, 5.58, 5.78, 0.06, 0.16, glow_int)
                    bays = max(1, round(sL / 2.35))
                    for j in range(bays):
                        _glass_pane(mesh, 'EastSouthClearGlass', sa, u, n, sL * j / bays + 0.042, sL * (j + 1) / bays - 0.042, 0.88, 5.82, 0.18, clear)
                        slab(mesh, 'EastSouthMullion', sa, u, n, sL * j / bays - 0.042, sL * j / bays + 0.042, 0.88, 5.82, 0.10, 0.23, frame_s)
                    if sL > 4.5:
                        _sign_quad_fit(mesh, 'EastSouthArtWall', sa, u, n, sL * 0.5, 3.25, min(sL * 0.40, 2.40), 2.90, 0.08, art_tiles[seg_i % 3], sign_slot)
                slab(mesh, 'EastSouthGranitePlinth', sa, u, n, 0.0, sL, 0.0, 0.88, 0.0, 0.26, roof)
                slab(mesh, 'EastSouthHeaderTrim', sa, u, n, 0.0, sL, 5.82, 5.98, 0.0, 0.30, under)
                slab(mesh, 'EastSouthWarmWash', sa, u, n, 0.10, sL - 0.10, 5.78, 5.82, 0.14, 0.24, glow_int)

    # 6. Podium roof perimeter terrace soffit, cap & surveyed 19.15m clear glass promenade rails
    for a, u, n, L in wall_edges(p['outline']):
        slab(mesh, 'TerraceReturn', a, u, n, 0.0, L, hi - 0.74, hi - 0.51, -1.5, 0.26, metal)
    belt(mesh, p, hi - 0.15, 0.14, 0.44, frame_s, 'TerraceCap')
    for run in p.get('surveyed_rails', []):
        for (x, y), (xx, yy) in zip(run, run[1:]):
            a = Vector((x - ax, y - ay, 0.0))
            v = Vector((xx - x, yy - y, 0.0))
            L = v.length
            if L < 0.05:
                continue
            u = v / L
            n = Vector((u.y, -u.x, 0.0))
            bays = max(1, round(L / 1.49))
            for j in range(bays):
                x0 = j * L / bays
                x1 = (j + 1) * L / bays
                _glass_pane(mesh, 'TerraceClearRail', a, u, n, x0 + 0.03, x1 - 0.03, hi + 0.08, hi + 1.04, 0.0, clear)
                slab(mesh, 'TerraceRailPost', a, u, n, x0 - 0.025, x0 + 0.028, hi + 0.02, hi + 1.055, -0.045, 0.025, frame_s)
            slab(mesh, 'ContinuousHandrail', a, u, n, 0.0, L, hi + 1.03, hi + 1.085, -0.048, 0.028, frame_s)
            slab(mesh, 'PromenadeEdgeWash', a, u, n, 0.0, L, hi + 0.01, hi + 0.06, -0.18, 0.02, s['HanglungTerraceGlow'])


def _build_terrace_part(mesh, p, s):
    """Upper podium terrace wings (north_terrace_low & east_lower_terrace, z=19.15..25.35m)."""
    glass = s['HanglungTowerGlass']
    metal = s['HanglungAluminumFrame']
    frame_s = s['HanglungPodiumFrame']
    under = s['HanglungSoffit']
    roof = s['HanglungRoofPaving']
    foliage = s['HanglungRoofFoliage']
    clear = s['HanglungRailingGlass']
    light = s['HanglungTerraceGlow']
    wash = s['HanglungTerraceWash']

    lo, hi = p['z_m']
    ax, ay = p['_anchor']
    anchor_xy = (10.214, 46.309) if p['id'] == 'east_lower_terrace' else (-14.786, 56.009)
    _tower_solid(mesh, p, glass, under, roof, anchor_xy, lo)
    _tower_ribs(mesh, p['outline'], anchor_xy, metal, 1.64 if _detailed() else 3.28, lo, hi, width=0.14, depth=0.22, segs=8)
    belt(mesh, p, 0.5 * (lo + hi), 0.14, 0.16, frame_s, 'TerraceMidTransom')

    for a, u, n, L in wall_edges(p['outline']):
        slab(mesh, 'TerraceReturn', a, u, n, 0.0, L, hi - 0.74, hi - 0.51, -1.5, 0.26, metal)
        slab(mesh, 'RecessedTerraceLight', a, u, n, 0.12 * L, 0.88 * L, hi - 0.515, hi - 0.46, 0.26, 0.31, light)
        if p['id'] == 'east_lower_terrace':
            slab(mesh, 'EastTerraceCanopyRim', a, u, n, 0.0, L, hi - 0.28, hi + 0.02, -0.05, 0.92, metal)
            slab(mesh, 'EastTerraceCanopyWash', a, u, n, 0.0, L, hi - 0.31, hi - 0.28, 0.10, 0.82, wash)
    belt(mesh, p, hi - 0.15, 0.14, 0.44, frame_s, 'TerraceCap')

    for run in p.get('surveyed_rails', []):
        for (x, y), (xx, yy) in zip(run, run[1:]):
            a = Vector((x - ax, y - ay, 0.0))
            v = Vector((xx - x, yy - y, 0.0))
            L = v.length
            if L < 0.05:
                continue
            u = v / L
            n = Vector((u.y, -u.x, 0.0))
            bays = max(1, round(L / 1.49))
            for j in range(bays):
                x0 = j * L / bays
                x1 = (j + 1) * L / bays
                _glass_pane(mesh, 'TerraceClearRail', a, u, n, x0 + 0.03, x1 - 0.03, hi + 0.08, hi + 1.04, 0.0, clear)
                slab(mesh, 'TerraceRailPost', a, u, n, x0 - 0.025, x0 + 0.028, hi + 0.02, hi + 1.055, -0.045, 0.025, frame_s)
            slab(mesh, 'ContinuousHandrail', a, u, n, 0.0, L, hi + 1.03, hi + 1.085, -0.048, 0.028, frame_s)

    for bed in p.get('roof_beds', []):
        polygon(mesh, 'UpperTerraceLawn', [(x - ax, y - ay) for x, y in bed], hi + 0.014, hi + 0.15, foliage)


def _build_tower_part(mesh, p, s):
    """T1 (90m) and T2 (150m) office tower tiers with shared global arc-length s."""
    glass = s['HanglungTowerGlass']
    metal = s['HanglungAluminumFrame']
    frame_s = s['HanglungPodiumFrame']
    under = s['HanglungSoffit']
    roof = s['HanglungRoofPaving']
    wash = s['HanglungTerraceWash']

    pid = p['id']
    lo, hi = p['z_m']
    is_t2 = pid.startswith('T2_')
    crown = pid in ('T2_west_tier_4', 'T1_east_tier_3')
    anchor_xy = (6.334, -8.631) if is_t2 else (17.594, 3.749)
    z_uv_ref = (150.0 - 1.30 * 9.15) if is_t2 else (90.0 - 1.30 * 9.15)
    while z_uv_ref > 25.35 + 4.575:
        z_uv_ref -= 9.15

    elev = (lambda x, y, z: z - 1.12 if crown and z == hi else z)
    _tower_solid(mesh, p, glass, under, roof, anchor_xy, z_uv_ref, elevation=elev)

    if pid in ('T2_west_tier_1', 'T1_east_tier_1'):
        collar_slices = [dict(z=[19.05, lo], pieces=sl['pieces']) for sl in p['slices']]
        collar_part = dict(p, id=pid + '_base_collar', z_m=[19.05, lo], slices=collar_slices)
        _tower_solid(mesh, collar_part, glass, under, roof, anchor_xy, z_uv_ref)
        _tower_ribs(mesh, collar_part['outline'], anchor_xy, metal, 1.64 if _detailed() else 4.9, 19.15, lo, width=0.20, depth=0.30, segs=8)
        belt(mesh, collar_part, 19.15, 0.38, 0.28, metal, 'TowerPodiumBaseCap')
        belt(mesh, collar_part, lo - 0.22, 0.46, 0.32, metal, 'TowerTransferBelt')
        if pid == 'T1_east_tier_1':
            for a, u, n, L in wall_edges(p['outline']):
                slab(mesh, 'T1TransferCanopyRim', a, u, n, 0.0, L, lo - 0.26, lo + 0.02, 0.0, 0.85, metal)
                slab(mesh, 'T1TransferCanopyWash', a, u, n, 0.0, L, lo - 0.29, lo - 0.26, 0.12, 0.78, wash)

    _tower_ribs(mesh, p['outline'], anchor_xy, metal, 1.64 if _detailed() else 4.9, lo, hi, width=0.18, depth=0.30, segs=8)

    z = hi - 1.30 * 9.15
    while z > lo + 0.55:
        belt(mesh, p, z, 0.50, 0.32, metal, 'DoubleStoreySilverFrame')
        if _detailed() and z - 4.575 > lo:
            belt(mesh, p, z - 4.575, 0.11, 0.12, frame_s, 'IntermediateFloorJoint')
        z -= 9.15
    belt(mesh, p, hi - 0.58, 0.46, 0.34, metal, 'TowerFloorFrame')

    for a, u, n, L in wall_edges(p['outline']):
        if pid.startswith('T1_') and not crown:
            continue
        span = 0.82 if n.y < 0.22 or n.x < -0.42 else 0.23
        slab(mesh, 'TerraceCove', a, u, n, 0.0, L, hi + 0.007, hi + 0.045, -span, 0.10, wash)
        if n.y < 0.22 or n.x < -0.42:
            slab(mesh, 'OuterTerraceWash', a, u, n, 0.0, L, hi - 0.91, hi - 0.52, 0.26, 0.285, wash)
        if crown:
            slab(mesh, 'RoofParapetInside', a, u, n, 0.0, L, hi - 1.12, hi - 0.02, -0.27, -0.095, metal)

    if crown:
        outline = [Vector(xy) for xy in p['outline']]

        def inside(x, y):
            return sum(1 for a, b in zip(outline, outline[1:] + outline[:1])
                       if (a.y > y) != (b.y > y) and x < a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y)) % 2 == 1

        lo_x, hi_x = min(v.x for v in outline), max(v.x for v in outline)
        lo_y, hi_y = min(v.y for v in outline), max(v.y for v in outline)
        for x in range(math.ceil(lo_x + 3), math.floor(hi_x - 2), 5):
            for y in range(math.ceil(lo_y + 4), math.floor(hi_y - 3), 7):
                if not all(inside(x + dx, y + dy) for dx in (-2.3, 2.3) for dy in (-2.8, 2.8)):
                    continue
                a = Vector((x, y, 0.0))
                u = Vector((1.0, 0.0, 0.0))
                n = Vector((0.0, -1.0, 0.0))
                slab(mesh, 'RooftopPlant', a, u, n, -1.31, 1.31, hi - 1.12, hi - 0.38, -2.03, 2.03, frame_s)
                for j in range(8):
                    slab(mesh, 'PlantLouvre', a, u, n, -1.20, 1.20, hi - 0.377, hi - 0.342, -1.80 + j * 0.47, -1.63 + j * 0.47, metal)


def build_hanglung(mesh, p, s):
    pid = p['id']
    if pid == 'continuous_shopping_podium':
        _build_podium(mesh, p, s)
    elif pid.startswith(('T1_', 'T2_')):
        _build_tower_part(mesh, p, s)
    else:
        _build_terrace_part(mesh, p, s)
