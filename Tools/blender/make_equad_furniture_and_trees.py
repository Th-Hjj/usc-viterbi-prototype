"""Build Phase 5B USC eQuad Street Furniture Props & Southern California Trees.

Usage (from repository root, offline Blender 5.3):
    blender --background --python Tools/blender/make_equad_furniture_and_trees.py -- --all
    blender --background --python Tools/blender/make_equad_furniture_and_trees.py -- --asset prop_usc_umbrella_set
    blender --background --python Tools/blender/make_equad_furniture_and_trees.py -- --render-sheets <out_dir>

Generates manifests under Art/Source/street/<asset_id>/asset.json and clean
world-metre Blender scenes under Art/Source/street/<asset_id>/<asset_id>.blend
ready for Tools/blender/export_asset.py and UE 5.9 Interchange import.
"""

import argparse
import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector, noise

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[2]
TAU = math.tau


# ---------------------------------------------------------------------------
# Material & Mesh Builder Core
# ---------------------------------------------------------------------------
def make_material(slot):
    name = slot["name"]
    rgba = tuple(slot["rgba"])
    roughness = float(slot.get("roughness", 0.65))
    metallic = float(slot.get("metallic", 0.0))

    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba
    if not mat.use_nodes:
        mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    # Subtle warm self-illumination preview for *Glow luminaire glass in Cycles
    if name.endswith("Glow"):
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
            bsdf.inputs["Emission Strength"].default_value = 1.65
    return mat


class MeshBuilder:
    """Accumulates clean closed 3D solids in local metres (+X front, +Z up)."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.slots = []
        self.smooth = []
        self.groups = {}

    def add(self, group, coords, faces, slot=0, smooth=False):
        start = len(self.verts)
        self.verts.extend(Vector(c) for c in coords)
        self.groups.setdefault(group, []).extend(range(start, len(self.verts)))
        for idx, f in enumerate(faces):
            self.faces.append(tuple(start + v for v in f))
            self.slots.append(slot[idx] if isinstance(slot, list) else slot)
            self.smooth.append(smooth[idx] if isinstance(smooth, list) else smooth)

    def add_transformed(self, group, coords, faces, slot=0, smooth=False, xform=None):
        if xform is not None:
            coords = [xform @ Vector(c) for c in coords]
        self.add(group, coords, faces, slot, smooth)

    def to_object(self, name, collection, materials):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        mesh.update()
        for mat in materials:
            mesh.materials.append(mat)
        for poly, s_idx, sm in zip(mesh.polygons, self.slots, self.smooth):
            poly.material_index = s_idx
            poly.use_smooth = sm

        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        for label, indices in self.groups.items():
            obj.vertex_groups.new(name=label).add(indices, 1.0, "REPLACE")
        return obj


def loft_faces(ring_len, num_rings, cap_bottom=True, cap_top=True):
    faces = []
    if cap_bottom:
        faces.append(tuple(reversed(range(ring_len))))
    for r in range(num_rings - 1):
        a = r * ring_len
        for j in range(ring_len):
            k = (j + 1) % ring_len
            faces.append((a + j, a + k, a + k + ring_len, a + j + ring_len))
    if cap_top:
        base = (num_rings - 1) * ring_len
        faces.append(tuple(range(base, base + ring_len)))
    return faces


def rounded_rect_2d(w, d, radius, segs=3):
    r = min(radius, w * 0.48, d * 0.48)
    pts = []
    corners = (
        (w / 2 - r, d / 2 - r, 0.0),
        (-w / 2 + r, d / 2 - r, 90.0),
        (-w / 2 + r, -d / 2 + r, 180.0),
        (w / 2 - r, -d / 2 + r, 270.0),
    )
    for cx, cy, start_deg in corners:
        for j in range(segs + 1):
            ang = math.radians(start_deg + 90.0 * j / segs)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    # Remove duplicate adjacent points if r ~ 0
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-6:
        clean.pop()
    return clean


def add_box(mb, group, center, size, slot=0, rot_euler=None):
    cx, cy, cz = center
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    local = [
        Vector((sx * hx, sy * hy, sz * hz))
        for sz in (-1, 1)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        coords = [Vector((cx, cy, cz)) + (rmat @ p) for p in local]
    else:
        coords = [Vector((cx, cy, cz)) + p for p in local]
    mb.add(group, coords, loft_faces(4, 2), slot, False)


def add_chamfer_box(mb, group, center, size, slot=0, edge=0.008, corner=0.012, corner_segs=2, rot_euler=None):
    w, d, h = size
    edge = min(edge, min(w, d, h) * 0.22)
    corner = min(corner, w * 0.35, d * 0.35)
    rings = []
    for inset, z_off in ((edge, -h * 0.5), (0.0, -h * 0.5 + edge), (0.0, h * 0.5 - edge), (edge, h * 0.5)):
        loop = rounded_rect_2d(w - 2 * inset, d - 2 * inset, max(0.001, corner - inset), corner_segs)
        rings.append([(u, v, z_off) for u, v in loop])
    n = len(rings[0])
    pts = [Vector(p) for r in rings for p in r]
    if rot_euler is not None:
        rmat = Euler(rot_euler, "XYZ").to_matrix()
        pts = [Vector(center) + (rmat @ p) for p in pts]
    else:
        pts = [Vector(center) + p for p in pts]
    faces = loft_faces(n, len(rings))
    sm = [False] + [True] * (len(faces) - 2) + [False]
    mb.add(group, pts, faces, slot, sm)


def add_revolved_loop(mb, group, profile_rz, slot=0, sides=36, cx=0.0, cy=0.0, smooth=True):
    """Build a watertight hollow toroidal solid by revolving a closed 2D (r, z) polygon around (cx, cy)."""
    n_p = len(profile_rz)
    verts = []
    for k in range(sides):
        ang = TAU * k / sides
        ca, sa = math.cos(ang), math.sin(ang)
        for r, z in profile_rz:
            verts.append((cx + r * ca, cy + r * sa, z))
    faces = []
    for k in range(sides):
        kn = (k + 1) % sides
        b0 = k * n_p
        b1 = kn * n_p
        for j in range(n_p):
            jn = (j + 1) % n_p
            faces.append((b0 + j, b1 + j, b1 + jn, b0 + jn))
    mb.add(group, verts, faces, slot, smooth)


def add_curved_band(mb, group, r_in, r_out, z0, z1, ang_start, ang_end, segs, slot=0, cx=0.0, cy=0.0, smooth=True):
    """Build a watertight curved arc placard/band between radii r_in..r_out and angles ang_start..ang_end."""
    # Cross-section loop in (r, z): 4 corners -> loft along segs + 1 angular stations
    verts = []
    for i in range(segs + 1):
        ang = ang_start + (ang_end - ang_start) * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        for r, z in ((r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1)):
            verts.append((cx + r * ca, cy + r * sa, z))
    faces = loft_faces(4, segs + 1, cap_bottom=True, cap_top=True)
    sm = [False] + [smooth] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, slot, sm)


def add_xz_cast_bar(mb, group, stations_xz_hd, y_center, half_y, slot=0, bevel_frac=0.28, smooth=True):
    """Sweep a beveled sculptural cast-iron bar along [(x, z, half_depth), ...] in an XZ plane at y_center."""
    n_st = len(stations_xz_hd)
    pts = [Vector((s[0], y_center, s[1])) for s in stations_xz_hd]
    # 8-vertex chamfered rectangle in (normal_in_xz, y) coordinates (normalized to [-1..1])
    b = bevel_frac
    cross = [
        (1.0, -(1.0 - b)),
        (1.0, (1.0 - b)),
        (1.0 - b, 1.0),
        (-(1.0 - b), 1.0),
        (-1.0, (1.0 - b)),
        (-1.0, -(1.0 - b)),
        (-(1.0 - b), -1.0),
        (1.0 - b, -1.0),
    ]
    verts = []
    for i, st in enumerate(stations_xz_hd):
        p = pts[i]
        hd = st[2]
        hy = st[3] if len(st) > 3 else half_y
        if i == 0:
            t_vec = pts[1] - pts[0]
        elif i == n_st - 1:
            t_vec = pts[-1] - pts[-2]
        else:
            t_vec = pts[i + 1] - pts[i - 1]
        if t_vec.length < 1e-6:
            t_vec = Vector((1.0, 0.0, 0.0))
        else:
            t_vec.normalize()
        # Normal strictly in XZ plane perpendicular to tangent
        n_xz = Vector((-t_vec.z, 0.0, t_vec.x))
        if n_xz.length < 1e-6:
            n_xz = Vector((0.0, 0.0, 1.0))
        else:
            n_xz.normalize()
        y_ax = Vector((0.0, 1.0, 0.0))
        for un, uy in cross:
            verts.append(p + n_xz * (un * hd) + y_ax * (uy * hy))
    faces = loft_faces(8, n_st, cap_bottom=True, cap_top=True)
    sm = [False] + [smooth] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, slot, sm)


def add_lathe(
    mb,
    group,
    stations,
    slot=0,
    sides=24,
    cx=0.0,
    cy=0.0,
    smooth=True,
    phase=0.0,
    flute_count=0,
    flute_amp=0.0,
    flute_z_range=None,
    slot_per_span=None,
):
    """Build closed revolved solid from stations [(z, r), ...]."""
    verts = []
    for z, r in stations:
        flute_weight = 1.0
        if flute_count > 0 and flute_z_range is not None:
            z0, z1, fade = flute_z_range
            if z <= z0 or z >= z1:
                flute_weight = 0.0
            else:
                flute_weight = min(1.0, (z - z0) / max(1e-4, fade), (z1 - z) / max(1e-4, fade))
        for j in range(sides):
            ang = phase + TAU * j / sides
            rad = r
            if flute_count > 0 and flute_amp > 0.0 and flute_weight > 0.0:
                # Concave scalloped flutes between crisp fillets
                wave = math.cos(flute_count * ang)
                rad = max(0.002, r - flute_amp * flute_weight * (0.5 - 0.5 * wave))
            verts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang), z))
    faces = loft_faces(sides, len(stations))
    if slot_per_span is not None:
        mats = [slot_per_span[0]]
        for span_slot in slot_per_span:
            mats.extend([span_slot] * sides)
        mats.append(slot_per_span[-1])
    else:
        mats = slot
    sm = [False] + [smooth] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, mats, sm)


def add_tube(
    mb,
    group,
    stations,
    slot=0,
    sides=10,
    smooth=True,
    bark_amp=0.0,
    bark_seed=0.0,
    ring_amp=0.0,
    root_flutes=0,
    root_z_max=0.9,
):
    """Parallel-transport closed tube along [(x, y, z, r), ...]."""
    centers = [Vector(s[:3]) for s in stations]
    n_st = len(stations)
    prev_u = Vector((1.0, 0.0, 0.0))
    verts = []
    for i, st in enumerate(stations):
        c = centers[i]
        r_base = st[3]
        t_vec = centers[min(n_st - 1, i + 1)] - centers[max(0, i - 1)]
        if t_vec.length < 1e-6:
            t_vec = Vector((0.0, 0.0, 1.0))
        else:
            t_vec.normalize()
        u = prev_u - t_vec * prev_u.dot(t_vec)
        if u.length < 0.25:
            u = t_vec.orthogonal()
        u.normalize()
        v = t_vec.cross(u).normalized()
        prev_u = u

        ring_mod = 0.0
        if ring_amp > 0.0 and 0 < i < n_st - 1:
            ring_mod = ring_amp * (1.0 if i % 2 == 0 else -0.65)

        for j in range(sides):
            ang = TAU * j / sides
            rad = r_base + ring_mod
            if root_flutes > 0 and c.z < root_z_max:
                rf = max(0.0, 1.0 - c.z / root_z_max) ** 1.7
                rad *= 1.0 + 0.26 * rf * (0.5 + 0.5 * math.cos(root_flutes * ang + bark_seed))
            if bark_amp > 0.0 and i > 0:
                rad *= 1.0 + bark_amp * (
                    0.55 * math.sin(3.0 * ang + 0.45 * i + bark_seed)
                    + 0.45 * math.cos(5.0 * ang - 0.8 * i + bark_seed * 1.7)
                )
            p = c + rad * (math.cos(ang) * u + math.sin(ang) * v)
            if i == 0 and abs(centers[0].z) < 1e-5:
                p.z = 0.0
            verts.append(p)

    faces = loft_faces(sides, n_st)
    sm = [False] + [smooth] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, slot, sm)


def add_thick_grid(mb, group, grid, thickness, slot=0, smooth=True):
    """Build a watertight double-sided solid sheet from an R x C grid of 3D points.

    grid[r][c] is a Vector or 3-tuple. Offset +/- thickness/2 along smooth surface normal.
    """
    rows = len(grid)
    cols = len(grid[0])
    pts = [[Vector(grid[r][c]) for c in range(cols)] for r in range(rows)]

    # Compute smooth vertex normals
    norms = [[Vector((0.0, 0.0, 1.0)) for _ in range(cols)] for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            du = pts[r][min(cols - 1, c + 1)] - pts[r][max(0, c - 1)]
            dv = pts[min(rows - 1, r + 1)][c] - pts[max(0, r - 1)][c]
            n = du.cross(dv)
            if n.length < 1e-8:
                n = Vector((0.0, 0.0, 1.0))
            else:
                n.normalize()
            norms[r][c] = n

    half = thickness * 0.5
    top_v = [pts[r][c] + norms[r][c] * half for r in range(rows) for c in range(cols)]
    bot_v = [pts[r][c] - norms[r][c] * half for r in range(rows) for c in range(cols)]
    n_tot = rows * cols
    all_v = top_v + bot_v

    def idx(r, c):
        return r * cols + c

    faces = []
    sm = []
    # Top surface (CCW wrt +normal: (r,c) -> (r,c+1) -> (r+1,c+1) -> (r+1,c))
    for r in range(rows - 1):
        for c in range(cols - 1):
            a, b, d, e = idx(r, c), idx(r, c + 1), idx(r + 1, c + 1), idx(r + 1, c)
            faces.append((a, b, d, e))
            sm.append(smooth)
            # Bottom surface (reversed winding)
            faces.append((n_tot + a, n_tot + e, n_tot + d, n_tot + b))
            sm.append(smooth)

    # Perimeter walls (outward normals)
    # r = 0 edge: c goes 0..cols-1 (top a->b, bot b->a -> outward is -dv)
    for c in range(cols - 1):
        a, b = idx(0, c), idx(0, c + 1)
        faces.append((a, n_tot + a, n_tot + b, b))
        sm.append(False)
    # r = rows - 1 edge
    for c in range(cols - 1):
        a, b = idx(rows - 1, c), idx(rows - 1, c + 1)
        faces.append((b, n_tot + b, n_tot + a, a))
        sm.append(False)
    # c = 0 edge
    for r in range(rows - 1):
        a, b = idx(r, 0), idx(r + 1, 0)
        faces.append((b, n_tot + b, n_tot + a, a))
        sm.append(False)
    # c = cols - 1 edge
    for r in range(rows - 1):
        a, b = idx(r, cols - 1), idx(r + 1, cols - 1)
        faces.append((a, n_tot + a, n_tot + b, b))
        sm.append(False)

    mb.add(group, all_v, faces, slot, sm)


def add_botanical_blade(
    mb,
    group,
    root,
    fwd_dir,
    length,
    width,
    arch_height,
    tip_drop,
    slot,
    segs=4,
    thickness=0.008,
    v_fold=0.007,
    up_hint=Vector((0.0, 0.0, 1.0)),
):
    """Watertight 4-sided diamond/V-fold arching botanical leaf or strap blade."""
    fwd = Vector(fwd_dir).normalized()
    side = up_hint.cross(fwd)
    if side.length < 1e-4:
        side = Vector((1.0, 0.0, 0.0)).cross(fwd)
    side.normalize()
    up = fwd.cross(side).normalized()

    root_v = Vector(root)
    verts = []
    # Width profile along t in [0..1]
    for i in range(segs + 1):
        t = i / segs
        w_scale = math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.72 if i < segs else 0.04
        if i == 0:
            w_scale = 0.35
        hw = width * 0.5 * w_scale
        th = thickness * (0.45 + 0.55 * w_scale)
        vf = v_fold * w_scale

        # Parabolic arch + natural tip droop
        along = length * (t - 0.06 * (t ** 3))
        elev = arch_height * math.sin(math.pi * min(1.0, t * 0.85)) - tip_drop * (t ** 2.3)
        c = root_v + fwd * along + up * elev

        # 4-vertex closed diamond/V cross-section around c (CCW looking along +fwd)
        verts.append(c - side * hw + up * vf)          # left edge
        verts.append(c - up * (th * 0.6))              # bottom keel
        verts.append(c + side * hw + up * vf)          # right edge
        verts.append(c + up * (th * 0.7))              # top midrib

    faces = loft_faces(4, segs + 1)
    sm = [False] + [True] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, slot, sm)


def add_pine_bough_fan(mb, group, center, main_dir, span, slot_dark, slot_sun, rng, n_sprays=8):
    """Build a lush horizontal-layered feathery Mediterranean pine needle-spray bough cluster.

    Uses n_sprays wide, flattened-diamond 3D pine needle branchlet sprays fanning outward and
    gently upward around the branch tip (14 tris/spray -> ~112 tris/cluster). Zero polyhedral
    rocks or blobs: every silhouette edge breaks into crisp feathery pine needle tufts with
    natural self-shadowing and sky gaps, 100% watertight for two_sided=False UE shaders.
    """
    c = Vector(center)
    axis = Vector(main_dir)
    if axis.length < 1e-5:
        axis = Vector((1.0, 0.0, 0.2))
    axis.normalize()
    horiz = Vector((axis.x, axis.y, 0.0))
    if horiz.length < 1e-4:
        horiz = Vector((1.0, 0.0, 0.0))
    else:
        horiz.normalize()
    side = Vector((-horiz.y, horiz.x, 0.0))
    up = Vector((0.0, 0.0, 1.0))

    for k in range(n_sprays):
        # Spread horizontally across 360 deg biased slightly outward along branch direction
        az = TAU * (k + rng.uniform(-0.28, 0.28)) / n_sprays
        # Two vertical sub-layers: lower horizontal spreading sprays + upper upturned sunlit tufts
        is_top = (k % 3 == 0)
        elev = rng.uniform(0.28, 0.68) if is_top else rng.uniform(-0.14, 0.24)
        d = (
            horiz * (math.cos(az) * math.cos(elev) + 0.18)
            + side * (math.sin(az) * math.cos(elev))
            + up * math.sin(elev)
        ).normalized()
        s_side = up.cross(d)
        if s_side.length < 1e-4:
            s_side = Vector((1.0, 0.0, 0.0))
        s_side.normalize()
        s_up = d.cross(s_side).normalized()

        # Subtle root scatter so cluster fills naturally without tight starry-pinwheel gaps
        r_jit = (
            horiz * rng.uniform(-0.24, 0.24) * span
            + side * rng.uniform(-0.24, 0.24) * span
            + up * (rng.uniform(0.06, 0.24) if is_top else rng.uniform(-0.14, 0.08)) * span
        )
        root = c + r_jit

        sp_len = span * rng.uniform(0.68, 1.12)
        hw = span * rng.uniform(0.18, 0.30)   # wide feathery pine-needle tuft breadth!
        ht = span * rng.uniform(0.075, 0.13)  # realistic flat-pillowy pine-spray thickness
        curl = sp_len * rng.uniform(0.14, 0.30)

        # 3 stations: tucked base -> broad feathery mid-crown -> upturned tapered needle-shoot tip
        p0 = root
        p1 = root + d * (sp_len * 0.54) + s_up * (curl * 0.30)
        p2 = root + d * sp_len + s_up * curl

        # 3-vertex flattened-triangular feathery needle-spray cross-section (14 tris/spray)
        # Wide horizontal wings + raised center needle crest!
        verts = []
        for pos, w_sc, t_sc in ((p0, 0.38, 0.42), (p1, 1.0, 1.0), (p2, 0.18, 0.22)):
            w = hw * w_sc
            t = ht * t_sc
            verts.append(pos - s_side * w - s_up * (t * 0.35))
            verts.append(pos + s_side * w - s_up * (t * 0.35))
            verts.append(pos + s_up * (t * 0.95))
        faces = loft_faces(3, 3)
        slot = slot_sun if is_top else slot_dark
        mb.add(group, verts, faces, slot, False)


def add_pine_rosette(mb, group, center, main_dir, scale, slot, rng, n_sprigs=5):
    """Build a feathery 3D Mediterranean pine needle-spray rosette (n_sprigs closed plumes).

    Each sprig is a closed 3-sided tapered curved plume (14 tris/sprig -> ~70 tris/rosette).
    Breaks up bough edges with fine radiating needle shoots.
    """
    c = Vector(center)
    axis = Vector(main_dir)
    if axis.length < 1e-5:
        axis = Vector((1.0, 0.0, 0.2))
    axis.normalize()
    side = Vector((0.0, 0.0, 1.0)).cross(axis)
    if side.length < 1e-4:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = axis.cross(side).normalized()

    for k in range(n_sprigs):
        az = TAU * (k + rng.uniform(-0.24, 0.24)) / n_sprigs
        pitch = rng.uniform(0.05, 0.62)
        d = (
            axis * (math.cos(az) * math.cos(pitch))
            + side * (math.sin(az) * math.cos(pitch))
            + up * (math.sin(pitch) * 0.85 + 0.14)
        ).normalized()
        s_side = Vector((0.0, 0.0, 1.0)).cross(d)
        if s_side.length < 1e-4:
            s_side = Vector((1.0, 0.0, 0.0))
        s_side.normalize()
        s_up = d.cross(s_side).normalized()

        sprig_len = scale * rng.uniform(0.75, 1.25)
        rad_mid = scale * rng.uniform(0.16, 0.24)
        curl_up = sprig_len * rng.uniform(0.14, 0.30)

        p0 = c + d * (scale * 0.04)
        p1 = c + d * (sprig_len * 0.54) + s_up * (curl_up * 0.35)
        p2 = c + d * sprig_len + s_up * curl_up

        verts = []
        for pos, rad in ((p0, rad_mid * 0.45), (p1, rad_mid), (p2, rad_mid * 0.15)):
            for j in range(3):
                ang = TAU * j / 3.0 + k * 0.5
                verts.append(pos + rad * (math.cos(ang) * s_side + math.sin(ang) * s_up * 0.72))
        faces = loft_faces(3, 3)
        mb.add(group, verts, faces, slot, False)


# ---------------------------------------------------------------------------
# UV0 World-Metre Projection, Outward Normal Check & Quality Audit
# ---------------------------------------------------------------------------
def apply_world_metre_uv(obj):
    """Author clean world-metre UV0 (1.0 UV unit = 1.0 m) on all polygons."""
    mesh = obj.data
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_data = uv_layer.data
    verts = mesh.vertices
    for poly in mesh.polygons:
        n = poly.normal
        if abs(n.z) > 0.707:
            for li in poly.loop_indices:
                v = verts[mesh.loops[li].vertex_index].co
                uv_data[li].uv = (v.x, v.y)
        else:
            tangent = Vector((-n.y, n.x, 0.0))
            if tangent.length < 1e-6:
                tangent = Vector((1.0, 0.0, 0.0))
            else:
                tangent.normalize()
            for li in poly.loop_indices:
                v = verts[mesh.loops[li].vertex_index].co
                uv_data[li].uv = (tangent.dot(v), v.z)


def finalize_and_audit(obj, expected_slots, tri_range):
    """Recalculate outward normals, ground to Z_min=0.000, apply UV0, verify geometry invariants."""
    mesh = obj.data

    # 1. Recalculate consistent outward normals cleanly via bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # 2. Snap Z_min cleanly to exact 0.000000 m if within tiny tolerance (or lift/ground)
    min_z = min(v.co.z for v in bm.verts)
    if abs(min_z) > 1e-6:
        for v in bm.verts:
            v.co.z -= min_z
    else:
        for v in bm.verts:
            if abs(v.co.z) < 1e-6:
                v.co.z = 0.0

    # 3. Check for duplicate/overlapping coplanar faces (same sorted vertex tuple or identical centroid+normal)
    seen_vsets = set()
    dup_faces = []
    for f in bm.faces:
        key = tuple(sorted(v.index for v in f.verts))
        if key in seen_vsets:
            dup_faces.append(f)
        else:
            seen_vsets.add(key)
    if dup_faces:
        bmesh.ops.delete(bm, geom=dup_faces, context="FACES_ONLY")

    # Also verify zero coplanar overlapping faces (centroid quantized to 1 mm + quantized normal)
    seen_planes = set()
    coplanar_count = 0
    for f in bm.faces:
        if f.calc_area() < 1e-9:
            continue
        c = f.calc_center_median()
        n = f.normal
        # Check same plane & same centroid within 1 mm
        pkey = (
            round(c.x * 1000),
            round(c.y * 1000),
            round(c.z * 1000),
            round(abs(n.x) * 20),
            round(abs(n.y) * 20),
            round(abs(n.z) * 20),
        )
        if pkey in seen_planes:
            coplanar_count += 1
        seen_planes.add(pkey)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    if mesh.validate(verbose=True):
        raise ValueError(f"{obj.name}: mesh.validate() reported geometry errors!")

    if coplanar_count > 0:
        raise ValueError(f"{obj.name}: detected {coplanar_count} overlapping coplanar faces!")

    # 4. World-metre UV0
    apply_world_metre_uv(obj)
    mesh.update()
    mesh.calc_loop_triangles()

    tri_count = len(mesh.loop_triangles)
    vert_count = len(mesh.vertices)
    used_slots = {p.material_index for p in mesh.polygons}
    if used_slots != set(range(expected_slots)):
        raise ValueError(f"{obj.name}: used slots {sorted(used_slots)} != expected 0..{expected_slots - 1}")

    lo, hi = tri_range
    if not (lo <= tri_count <= hi):
        raise ValueError(f"{obj.name}: triangle count {tri_count} outside target range [{lo}, {hi}]!")

    z_min = min(v.co.z for v in mesh.vertices)
    if abs(z_min) > 1e-5:
        raise ValueError(f"{obj.name}: Z_min = {z_min:.6f} != 0.000")

    per_slot = [0] * expected_slots
    for tri in mesh.loop_triangles:
        per_slot[tri.material_index] += 1

    dims = [round(float(d), 4) for d in obj.dimensions]
    return {
        "vertices": vert_count,
        "triangles": tri_count,
        "per_slot": per_slot,
        "dimensions_m": dims,
        "z_min": round(float(z_min), 6),
        "coplanar_overlaps": coplanar_count,
    }


# ---------------------------------------------------------------------------
# 1. prop_usc_umbrella_set
# ---------------------------------------------------------------------------
def build_usc_umbrella_set(mb):
    # Slots: 0 UmbrellaCardinalFabric, 1 FurnitureDarkMetal, 2 TableWarmWood (travertine stone top), 3 ChairWovenDark
    S_FAB, S_MET, S_TOP, S_WOV = 0, 1, 2, 3

    # A. Flat square dark steel base plate (0.56 x 0.56 m, 1.5 cm thick at Z=0) + square central pedestal (8 x 8 cm)
    # Verified directly from Google Photo 1 (media_1796194862127) & step_19_shot_1.png
    add_chamfer_box(mb, "UmbrellaBase", (0.0, 0.0, 0.0075), (0.56, 0.56, 0.015), S_MET, edge=0.003, corner=0.010, corner_segs=2)
    add_chamfer_box(mb, "UmbrellaBase", (0.0, 0.0, 0.024), (0.135, 0.135, 0.022), S_MET, edge=0.004, corner=0.008, corner_segs=2)
    # Single dark-charcoal square central pedestal column (8 x 8 cm)
    add_chamfer_box(mb, "TablePedestal", (0.0, 0.0, 0.360), (0.080, 0.080, 0.658), S_MET, edge=0.005, corner=0.008, corner_segs=2)
    # Under-table square mounting spider plate + slim dark recessed perimeter edge trim
    add_chamfer_box(mb, "TableSpider", (0.0, 0.0, 0.688), (0.36, 0.36, 0.016), S_MET, edge=0.003, corner=0.010, corner_segs=2)
    add_chamfer_box(mb, "TableFrame", (0.0, 0.0, 0.693), (0.86, 0.86, 0.018), S_MET, edge=0.003, corner=0.022, corner_segs=2)

    # B. Square 0.92 x 0.92 m smooth light warm travertine/sandstone-beige tabletop (4 cm thick, Z_top = 0.740 m)
    add_chamfer_box(
        mb,
        "TableStoneTop",
        (0.0, 0.0, 0.720),
        (0.92, 0.92, 0.040),
        S_TOP,
        edge=0.0065,
        corner=0.026,
        corner_segs=3,
    )
    # Crisp dark metal umbrella grommet collar flush on stone tabletop center
    add_lathe(mb, "TableGrommet", [(0.736, 0.044), (0.742, 0.044), (0.746, 0.035)], S_MET, sides=18)

    # C. Center umbrella dark aluminum pole (Ø 4.4 cm) + crank + hubs + finial
    add_lathe(mb, "UmbrellaPole", [(0.032, 0.022), (2.585, 0.022)], S_MET, sides=14)
    # Side crank box at Z=1.18 m
    add_chamfer_box(mb, "UmbrellaCrank", (0.036, 0.0, 1.18), (0.044, 0.036, 0.088), S_MET, edge=0.004, corner=0.006)
    add_tube(mb, "UmbrellaCrank", [(0.052, 0.016, 1.18, 0.0055), (0.052, 0.082, 1.18, 0.0055), (0.052, 0.088, 1.115, 0.0065)], S_MET, sides=6)
    # Sliding runner hub at Z=1.75 m & upper crown hub at Z=2.50 m
    add_lathe(mb, "UmbrellaHubs", [(1.71, 0.035), (1.74, 0.044), (1.79, 0.044), (1.82, 0.034)], S_MET, sides=16)
    add_lathe(mb, "UmbrellaHubs", [(2.46, 0.035), (2.49, 0.046), (2.54, 0.046), (2.57, 0.036)], S_MET, sides=16)
    # Sleek dark ball finial cap sitting snugly on tailored wind-vent crown (Z=2.578..2.658 m)
    add_lathe(
        mb,
        "UmbrellaFinial",
        [(2.578, 0.034), (2.596, 0.040), (2.610, 0.024), (2.626, 0.030), (2.644, 0.022), (2.658, 0.006)],
        S_MET,
        sides=14,
    )

    # D. Crisp 8-Rib Octagonal USC Cardinal Red Market Umbrella (Ø 2.75 m, eave Z=2.09 m, apex Z=2.535 m + vented wind cap)
    canopy_r = 1.375
    eave_z = 2.095
    apex_z = 2.535
    n_gores = 8
    ang_off = math.pi / 8.0  # flat octagonal edges aligned cleanly with square table

    def rib_point(ang, t):
        r = t * canopy_r
        z = apex_z - (apex_z - eave_z) * (t ** 1.13)
        return Vector((r * math.cos(ang), r * math.sin(ang), z))

    for k in range(n_gores):
        a0 = ang_off + k * (TAU / n_gores)
        a1 = ang_off + (k + 1) * (TAU / n_gores)

        # Radial dark aluminum rib underneath fabric
        rib_st = []
        for t in (0.04, 0.35, 0.68, 0.992):
            p = rib_point(a0, t) - Vector((0, 0, 0.017))
            rib_st.append((p.x, p.y, p.z, 0.010 if t < 0.8 else 0.008))
        add_tube(mb, "UmbrellaRibs", rib_st, S_MET, sides=6)

        # Diagonal spreader strut arm from runner hub (Z=1.76) to mid-rib (t=0.47)
        p_mid = rib_point(a0, 0.47) - Vector((0, 0, 0.020))
        p_hub = Vector((0.036 * math.cos(a0), 0.036 * math.sin(a0), 1.76))
        add_tube(mb, "UmbrellaStruts", [(*p_hub, 0.0075), (*p_mid, 0.0075)], S_MET, sides=6)

        # Main canopy gore panel (vent opening t=0.22 to outer eave t=1.0) with natural Sunbrella catenary tension
        t_vals = (0.22, 0.48, 0.74, 1.0)
        u_vals = (0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0)
        grid = []
        for t in t_vals:
            pL = rib_point(a0, t)
            pR = rib_point(a1, t)
            row = []
            for u in u_vals:
                p = pL.lerp(pR, u)
                sag = 0.024 * math.sin(math.pi * u) * (0.25 + 0.75 * t)
                p.z -= sag
                row.append(p)
            grid.append(row)
        add_thick_grid(mb, "UmbrellaCanopy", grid, thickness=0.007, slot=S_FAB, smooth=True)

        # Crisp tailored eave hem lip (2.0 cm drop)
        eave_top = grid[-1]
        eave_bot = [p - Vector((0, 0, 0.020)) for p in eave_top]
        add_thick_grid(mb, "UmbrellaCanopy", [eave_top, eave_bot], thickness=0.007, slot=S_FAB, smooth=False)

        # Tailored low-profile vented wind cap hugging closely over main canopy (t=0.025..0.36, +3.8 cm lift)
        v_grid = []
        for t in (0.025, 0.19, 0.360):
            r_v = t * canopy_r
            z_v = (apex_z + 0.038) - (apex_z - eave_z) * (t ** 1.09) * 0.96
            pL = Vector((r_v * math.cos(a0), r_v * math.sin(a0), z_v))
            pR = Vector((r_v * math.cos(a1), r_v * math.sin(a1), z_v))
            row = []
            for u in (0.0, 0.5, 1.0):
                p = pL.lerp(pR, u)
                p.z -= 0.007 * math.sin(math.pi * u) * t
                row.append(p)
            v_grid.append(row)
        add_thick_grid(mb, "UmbrellaVentCap", v_grid, thickness=0.007, slot=S_FAB, smooth=True)

    # E. 4 Sleek Dark Espresso-Black Woven Stacking Cafe Armchairs (NO thick pillows!)
    # Matches Google Photo 1 (media_1796194862127) & step_19_shot_1.png
    def add_woven_chair(cx, cy, yaw_deg):
        xf = Matrix.Translation(Vector((cx, cy, 0.0))) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")

        def xpt(p):
            return xf @ Vector(p)

        # 4 slim slightly tapered tubular/square dark legs (stacking outward splay)
        leg_defs = [
            # Front-left & front-right tapered legs rising smoothly to curved armrest post (Z=0.635 m)
            [(0.232, 0.258, 0.000, 0.0095), (0.215, 0.244, 0.240, 0.0110), (0.205, 0.236, 0.435, 0.0120), (0.194, 0.242, 0.630, 0.0115)],
            [(0.232, -0.258, 0.000, 0.0095), (0.215, -0.244, 0.240, 0.0110), (0.205, -0.236, 0.435, 0.0120), (0.194, -0.242, 0.630, 0.0115)],
            # Rear-left & rear-right tapered legs sweeping gracefully into contoured backrest uprights (Z=0.822 m)
            [(-0.248, 0.248, 0.000, 0.0095), (-0.222, 0.236, 0.240, 0.0110), (-0.205, 0.228, 0.435, 0.0120), (-0.254, 0.236, 0.822, 0.0110)],
            [(-0.248, -0.248, 0.000, 0.0095), (-0.222, -0.236, 0.240, 0.0110), (-0.205, -0.228, 0.435, 0.0120), (-0.254, -0.236, 0.822, 0.0110)],
        ]
        for pts in leg_defs:
            st = [(*xpt(p[:3]), p[3]) for p in pts]
            add_tube(mb, "ChairFrames", st, S_MET, sides=6)

        # Sleek curved wrap armrests (open window beneath armrest -> authentic lightweight stacking cafe silhouette!)
        for sy in (-1, 1):
            arm_st = [
                (*xpt((-0.232, sy * 0.234, 0.668)), 0.0145),
                (*xpt((-0.110, sy * 0.246, 0.652)), 0.0145),
                (*xpt((0.065, sy * 0.248, 0.638)), 0.0145),
                (*xpt((0.194, sy * 0.242, 0.630)), 0.0130),
            ]
            add_tube(mb, "ChairWoven", arm_st, S_WOV, sides=8)
            # Slim under-seat side frame rails
            add_tube(
                mb,
                "ChairFrames",
                [(*xpt((-0.205, sy * 0.228, 0.415)), 0.0095), (*xpt((0.205, sy * 0.236, 0.415)), 0.0095)],
                S_MET,
                sides=6,
            )

        # Sleek woven front & side seat apron skirt (4.2 cm tall wraparound wicker trim, zero bulky pillows!)
        apron_front = [
            [xpt((0.214, -0.234 + 0.468 * u, 0.448)) for u in (0.0, 0.33, 0.67, 1.0)],
            [xpt((0.218, -0.234 + 0.468 * u, 0.402)) for u in (0.0, 0.33, 0.67, 1.0)],
        ]
        add_thick_grid(mb, "ChairWoven", apron_front, thickness=0.016, slot=S_WOV, smooth=False)
        for sy in (-1, 1):
            side_apron = [
                [xpt((-0.204 + 0.416 * u, sy * 0.234, 0.446)) for u in (0.0, 0.5, 1.0)],
                [xpt((-0.204 + 0.416 * u, sy * 0.236, 0.404)) for u in (0.0, 0.5, 1.0)],
            ]
            add_thick_grid(mb, "ChairWoven", side_apron, thickness=0.015, slot=S_WOV, smooth=False)

        # Under-seat cross brace
        for lx in (-0.198, 0.198):
            add_tube(
                mb,
                "ChairFrames",
                [(*xpt((lx, -0.226, 0.412)), 0.009), (*xpt((lx, 0.226, 0.412)), 0.009)],
                S_MET,
                sides=6,
            )

        # Sleek contoured dark woven-rattan seat pan (4 x 4 thin ergonomic shell, Z ~ 0.450 m)
        seat_grid = []
        for ix in range(4):
            tx = ix / 3.0
            x = -0.202 + tx * 0.416
            z_base = 0.452 - 0.015 * math.sin(math.pi * tx) - (0.018 if ix == 3 else 0.0)
            row = []
            for iy in range(4):
                ty = iy / 3.0
                y = -0.226 + ty * 0.452
                scoop = 0.009 * math.sin(math.pi * ty)
                row.append(xpt((x, y, z_base - scoop)))
            seat_grid.append(row)
        add_thick_grid(mb, "ChairWoven", seat_grid, thickness=0.020, slot=S_WOV, smooth=True)

        # Contoured open-weave wraparound backrest (5 height x 5 width solid curved woven shell + crisp upper edge rail)
        back_grid = []
        for iz in range(5):
            tz = iz / 4.0
            z = 0.468 + tz * 0.354
            recline_x = -0.204 - tz * 0.064
            half_w = 0.224 + tz * 0.016
            row = []
            for iy in range(5):
                ty = iy / 4.0
                u = (ty - 0.5) * 2.0  # -1..+1
                y = u * half_w
                x_curve = recline_x + 0.044 * (u * u)
                row.append(xpt((x_curve, y, z)))
            back_grid.append(row)
        add_thick_grid(mb, "ChairWoven", back_grid, thickness=0.018, slot=S_WOV, smooth=True)
        # Curved top backrest woven lip rail for sleek photo-accurate crown silhouette
        top_rail_st = [(*p, 0.012) for p in back_grid[-1]]
        add_tube(mb, "ChairWoven", top_rail_st, S_WOV, sides=6)

    # 4 cafe armchairs pushed neatly around all 4 sides of the 0.92 x 0.92 m square table with +/-5 deg natural jitter
    chair_specs = [
        (0.68, -0.022, 180.0 + 4.8),
        (-0.67, 0.028, 0.0 - 4.1),
        (0.024, 0.67, -90.0 + 5.0),
        (-0.026, -0.69, 90.0 - 4.4),
    ]
    for cx, cy, yaw in chair_specs:
        add_woven_chair(cx, cy, yaw)


# ---------------------------------------------------------------------------
# 2. prop_usc_acorn_lamp (& shared core for banner variant)
# ---------------------------------------------------------------------------
def build_usc_acorn_lamp_core(mb):
    # Slots: 0 LampCastIron, 1 LampBronzeTrim, 2 GlobeGlow
    S_IRON, S_BRZ, S_GLOW = 0, 1, 2

    # A. Octagonal stepped base plinth (0.00..0.68 m)
    oct_profile = [
        (0.000, 0.178),
        (0.048, 0.178),
        (0.065, 0.162),
        (0.115, 0.140),
        (0.145, 0.132),
        (0.515, 0.104),
        (0.545, 0.118),
        (0.585, 0.114),
        (0.625, 0.095),
        (0.665, 0.084),
    ]
    add_lathe(mb, "LampBasePlinth", oct_profile, S_IRON, sides=8, smooth=False, phase=math.pi / 8.0)

    # 8 subtle raised panel plaques on octagonal pedestal sides
    for k in range(8):
        ang = k * (TAU / 8.0)
        r_mid = 0.107
        px = r_mid * math.cos(ang)
        py = r_mid * math.sin(ang)
        add_chamfer_box(
            mb,
            "LampBasePanels",
            (px, py, 0.33),
            (0.012, 0.064, 0.29),
            S_IRON,
            edge=0.003,
            corner=0.004,
            corner_segs=1,
            rot_euler=(0.0, -0.072, ang),
        )

    # Molded transition torus collar (0.64..0.72 m)
    add_lathe(
        mb,
        "LampBaseCollar",
        [(0.645, 0.088), (0.665, 0.096), (0.685, 0.088), (0.705, 0.080)],
        S_BRZ,
        sides=24,
    )

    # B. Tapered 12-flute cast-iron shaft (0.68..3.15 m)
    shaft_rings = [
        (0.68, 0.078),
        (0.75, 0.077),
        (1.15, 0.072),
        (1.65, 0.066),
        (2.15, 0.061),
        (2.65, 0.056),
        (3.08, 0.052),
        (3.15, 0.052),
    ]
    add_lathe(
        mb,
        "LampFlutedShaft",
        shaft_rings,
        S_IRON,
        sides=36,
        flute_count=12,
        flute_amp=0.0048,
        flute_z_range=(0.72, 3.10, 0.05),
    )

    # C. Flared decorative neck collar & fitter basket (3.15..3.35 m)
    add_lathe(
        mb,
        "LampCapital",
        [
            (3.145, 0.056),
            (3.165, 0.066),
            (3.185, 0.056),
            (3.225, 0.066),
            (3.265, 0.086),
            (3.300, 0.104),
            (3.325, 0.112),
            (3.350, 0.102),
        ],
        S_IRON,
        sides=24,
        slot_per_span=[S_BRZ, S_BRZ, S_IRON, S_IRON, S_IRON, S_BRZ, S_BRZ],
    )
    # 4 decorative fitter scroll brackets hugging lower acorn shoulder
    for k in range(4):
        ang = k * (TAU / 4.0)
        st = []
        for r_b, z_b in ((0.068, 3.21), (0.105, 3.27), (0.128, 3.33), (0.116, 3.38)):
            st.append((r_b * math.cos(ang), r_b * math.sin(ang), z_b, 0.009))
        add_tube(mb, "LampFitterScrolls", st, S_BRZ, sides=6)

    # D. Frosted ribbed milk-white acorn glass luminaire (3.32..3.80 m, slot GlobeGlow!)
    acorn_rings = [
        (3.325, 0.088),
        (3.360, 0.112),
        (3.415, 0.138),
        (3.485, 0.160),
        (3.555, 0.171),
        (3.595, 0.176),
        (3.615, 0.180),  # crisp equatorial molded acorn band
        (3.635, 0.171),
        (3.685, 0.145),
        (3.735, 0.106),
        (3.775, 0.062),
        (3.802, 0.030),
    ]
    add_lathe(
        mb,
        "LampAcornGlobe",
        acorn_rings,
        S_GLOW,
        sides=32,
        flute_count=16,
        flute_amp=0.0024,
        flute_z_range=(3.35, 3.77, 0.04),
    )

    # E. Acorn crown finial cap (3.80..3.88 m)
    add_lathe(
        mb,
        "LampFinial",
        [(3.798, 0.042), (3.812, 0.046), (3.828, 0.028), (3.848, 0.022), (3.868, 0.013), (3.882, 0.004)],
        S_IRON,
        sides=16,
    )


def build_usc_acorn_lamp(mb):
    build_usc_acorn_lamp_core(mb)


# ---------------------------------------------------------------------------
# 3. prop_usc_acorn_lamp_banner
# ---------------------------------------------------------------------------
def build_usc_acorn_lamp_banner(mb):
    # Slots: 0 LampCastIron, 1 LampBronzeTrim, 2 GlobeGlow, 3 BannerCardinalCanvas, 4 BannerGoldTrim, 5 BannerWhiteTrim
    S_IRON, S_BRZ, S_GLOW, S_RED, S_GOLD, S_WHITE = 0, 1, 2, 3, 4, 5
    build_usc_acorn_lamp_core(mb)

    # Dual cantilevered black horizontal banner arms extending along +Y (so banner faces +X / -X)
    arm_z_bot, arm_z_top = 2.15, 3.10
    arm_y0, arm_y1 = 0.048, 0.545
    for az in (arm_z_bot, arm_z_top):
        # Cast split clamp band hugging fluted pole
        r_pole = 0.061 if az < 2.5 else 0.053
        add_lathe(mb, "BannerClamps", [(az - 0.024, r_pole + 0.011), (az + 0.024, r_pole + 0.011)], S_IRON, sides=16)
        add_box(mb, "BannerClamps", (0.0, r_pole + 0.022, az), (0.032, 0.036, 0.044), S_IRON)
        # Cantilever steel rod arm + decorative end finial ball
        add_tube(mb, "BannerArms", [(0.0, arm_y0, az, 0.011), (0.0, arm_y1, az, 0.011)], S_IRON, sides=10)
        add_tube(
            mb,
            "BannerArms",
            [(0.0, arm_y1 - 0.005, az, 0.016), (0.0, arm_y1 + 0.012, az, 0.022), (0.0, arm_y1 + 0.026, az, 0.011)],
            S_BRZ,
            sides=10,
        )

    # Banner fabric (0.42 m wide along Y: 0.095..0.515, 0.95 m tall: Z = 2.15..3.10)
    y_min, y_max = 0.095, 0.515
    # Top & bottom stitched rod-pocket sleeves around arms
    for az in (arm_z_bot, arm_z_top):
        add_tube(mb, "BannerSleeves", [(0.0, y_min, az, 0.0165), (0.0, y_max, az, 0.0165)], S_RED, sides=10)

    def banner_x(y, z):
        # Gentle natural outdoor breeze billow (zero at top/bottom rods, max ~1.3 cm in middle)
        tz = (z - arm_z_bot) / (arm_z_top - arm_z_bot)
        ty = (y - y_min) / (y_max - y_min)
        return 0.013 * math.sin(math.pi * tz) * (0.35 + 0.65 * math.sin(math.pi * ty * 0.85))

    rows, cols = 9, 6
    grid = []
    for ir in range(rows):
        z = arm_z_bot + 0.014 + (arm_z_top - arm_z_bot - 0.028) * ir / (rows - 1)
        row = []
        for ic in range(cols):
            y = y_min + (y_max - y_min) * ic / (cols - 1)
            row.append(Vector((banner_x(y, z), y, z)))
        grid.append(row)
    add_thick_grid(mb, "BannerCanvas", grid, thickness=0.010, slot=S_RED, smooth=True)

    # Helper to add double-sided proud relief graphic stripes cleanly conforming to banner billow
    def add_banner_stripe(group, y0, y1, z0, z1, slot, ny=3, nz=4):
        for side_sign in (-1.0, 1.0):
            s_grid = []
            for ir in range(nz):
                z = z0 + (z1 - z0) * ir / (nz - 1)
                row = []
                for ic in range(ny):
                    y = y0 + (y1 - y0) * ic / (ny - 1)
                    x = banner_x(y, z) + side_sign * 0.0072
                    row.append(Vector((x, y, z)))
                s_grid.append(row)
            add_thick_grid(mb, group, s_grid, thickness=0.0028, slot=slot, smooth=False)

    # Crisp USC Gold header & footer horizontal stripes (matching equad_hedco_graduates_01.jpg)
    add_banner_stripe("BannerGoldHeader", y_min + 0.012, y_max - 0.012, arm_z_top - 0.062, arm_z_top - 0.032, S_GOLD, ny=4, nz=2)
    add_banner_stripe("BannerGoldFooter", y_min + 0.012, y_max - 0.012, arm_z_bot + 0.032, arm_z_bot + 0.056, S_GOLD, ny=4, nz=2)
    # Bold vertical USC Gold monogram accent bar (right/outer upper field as in equad_hedco_graduates_01.jpg)
    add_banner_stripe("BannerGoldMark", y_max - 0.135, y_max - 0.048, arm_z_top - 0.340, arm_z_top - 0.088, S_GOLD, ny=2, nz=5)
    # Crisp White accent bars ("Viterbi" & "School of Engineering" clean vertical graphic stripes)
    add_banner_stripe("BannerWhiteMark", y_max - 0.120, y_max - 0.056, arm_z_bot + 0.095, arm_z_top - 0.365, S_WHITE, ny=2, nz=6)
    add_banner_stripe("BannerWhiteSub", y_min + 0.145, y_min + 0.175, arm_z_bot + 0.105, arm_z_top - 0.125, S_WHITE, ny=2, nz=6)


# ---------------------------------------------------------------------------
# 4. prop_usc_bollard_lamp
# ---------------------------------------------------------------------------
def build_usc_bollard_lamp(mb):
    # Slots: 0 BollardPoleMetal, 1 PlazaGlow
    S_MET, S_GLOW = 0, 1

    # Stepped square base plate (Z = 0.000..0.038) + 4 hex anchor bolt caps & washers
    add_chamfer_box(mb, "BollardLampBase", (0, 0, 0.019), (0.26, 0.26, 0.038), S_MET, edge=0.005, corner=0.012, corner_segs=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_lathe(
                mb,
                "AnchorBolts",
                [(0.034, 0.017), (0.040, 0.017), (0.040, 0.012), (0.052, 0.012)],
                S_MET,
                sides=6,
                cx=sx * 0.102,
                cy=sy * 0.102,
                smooth=False,
            )
    # Tapered square base shroud collar (Z = 0.032..0.184, cleanly embedded 6 mm into base)
    add_chamfer_box(mb, "BollardLampBase", (0, 0, 0.108), (0.186, 0.186, 0.152), S_MET, edge=0.007, corner=0.012, corner_segs=3)
    add_chamfer_box(mb, "BollardLampBase", (0, 0, 0.182), (0.168, 0.168, 0.028), S_MET, edge=0.005, corner=0.010, corner_segs=3)

    # Crisp 14 x 14 cm dark square architectural mast (Z = 0.172..2.568 m)
    add_chamfer_box(mb, "BollardLampMast", (0, 0, 1.37), (0.140, 0.140, 2.396), S_MET, edge=0.006, corner=0.010, corner_segs=3)
    # Recessed vertical architectural reveal ribs on all 4 mast faces
    for ang in (0.0, math.pi * 0.5, math.pi, 1.5 * math.pi):
        rx = 0.071 * math.cos(ang)
        ry = 0.071 * math.sin(ang)
        add_chamfer_box(
            mb,
            "MastReveals",
            (rx, ry, 1.38),
            (0.006, 0.042, 2.18),
            S_MET,
            edge=0.0015,
            corner=0.003,
            corner_segs=1,
            rot_euler=(0.0, 0.0, ang),
        )
    # Flush access hand-hole cover plate near base (+X face)
    add_chamfer_box(mb, "AccessPlate", (0.074, 0.0, 0.52), (0.008, 0.072, 0.172), S_MET, edge=0.002, corner=0.006, corner_segs=2)

    # Stepped lower lantern collar transition moldings (Z = 2.51..2.602 m)
    add_chamfer_box(mb, "MastCollars", (0, 0, 2.525), (0.168, 0.168, 0.030), S_MET, edge=0.005, corner=0.010, corner_segs=3)
    add_chamfer_box(mb, "MastCollars", (0, 0, 2.576), (0.192, 0.192, 0.044), S_MET, edge=0.006, corner=0.012, corner_segs=3)

    # 4-sided frosted glass lantern head (Z = 2.592..2.988 m, slot PlazaGlow!)
    add_chamfer_box(mb, "LanternGlowCore", (0, 0, 2.790), (0.134, 0.134, 0.396), S_GLOW, edge=0.005, corner=0.012, corner_segs=3)
    # Subtle frosted vertical glass lens ribs on all 4 luminous sides for architectural sparkle
    for ang in (0.0, math.pi * 0.5, math.pi, 1.5 * math.pi):
        tx, ty = -math.sin(ang), math.cos(ang)
        for off in (-0.036, 0.0, 0.036):
            gx = 0.067 * math.cos(ang) + off * tx
            gy = 0.067 * math.sin(ang) + off * ty
            add_chamfer_box(
                mb,
                "LanternGlowRibs",
                (gx, gy, 2.790),
                (0.006, 0.014, 0.368),
                S_GLOW,
                edge=0.0015,
                corner=0.003,
                corner_segs=1,
                rot_euler=(0.0, 0.0, ang),
            )

    # 4 slim architectural black corner mullions + 3 crisp horizontal glare-guard louvers
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_chamfer_box(
                mb,
                "LanternMullions",
                (sx * 0.075, sy * 0.075, 2.790),
                (0.022, 0.022, 0.396),
                S_MET,
                edge=0.003,
                corner=0.004,
                corner_segs=2,
            )
    for lz in (2.695, 2.790, 2.885):
        for s in (-1, 1):
            add_chamfer_box(mb, "LanternLouvers", (s * 0.076, 0.0, lz), (0.014, 0.166, 0.012), S_MET, edge=0.002, corner=0.003, corner_segs=1)
            add_chamfer_box(mb, "LanternLouvers", (0.0, s * 0.076, lz), (0.138, 0.014, 0.012), S_MET, edge=0.002, corner=0.003, corner_segs=1)

    # Overhanging crisp square architectural top cap (Z = 2.976..3.050 m)
    add_chamfer_box(mb, "LanternCap", (0, 0, 3.002), (0.226, 0.226, 0.052), S_MET, edge=0.007, corner=0.012, corner_segs=3)
    add_chamfer_box(mb, "LanternCap", (0, 0, 3.038), (0.168, 0.168, 0.024), S_MET, edge=0.005, corner=0.010, corner_segs=3)


# ---------------------------------------------------------------------------
# 5. prop_usc_bowl_planter
# ---------------------------------------------------------------------------
def build_usc_bowl_planter(mb):
    # Slots: 0 PlanterConcreteStone, 1 PlanterSoil, 2 PlanterFoliage, 3 PlanterGreenLeaf, 4 PlanterBlossomLeaf
    S_CONC, S_SOIL, S_GRASS, S_LEAF, S_BLOS = 0, 1, 2, 3, 4

    # A. Wide, shallow tapered saucer cream-white concrete bowl (Ø 1.38 m top rim, Ø 0.62 m foot, H = 0.48 m, 6.5 cm lip)
    # Verified directly from Google Photos 2 & 4 (media_1796194883839 / media_1796194926996) & step_19_shot_2.png far left
    bowl_rings = [
        (0.000, 0.304),
        (0.016, 0.310),  # Ø 0.62 m curved foot base
        (0.042, 0.358),
        (0.088, 0.432),
        (0.148, 0.506),
        (0.218, 0.572),
        (0.295, 0.626),
        (0.372, 0.666),
        (0.435, 0.688),
        (0.460, 0.690),  # Ø 1.38 m outer rim
        (0.474, 0.680),  # smooth rounded 6.5 cm thick lip outer shoulder
        (0.480, 0.658),  # top rim crest (exact H = 0.48 m)
        (0.474, 0.634),  # smooth rounded lip inner shoulder
        (0.456, 0.625),  # inner lip (0.690 - 0.625 = 6.5 cm wall thickness!)
        (0.340, 0.578),  # inner basin wall down below soil
    ]
    add_lathe(mb, "PlanterBowl", bowl_rings, S_CONC, sides=36, smooth=True)

    # B. Sculpted mounded dark organic soil bed (PlanterSoil, Z = 0.36..0.432 m, recessed cleanly inside rim)
    soil_rings = [
        (0.345, 0.575),
        (0.398, 0.594),
        (0.415, 0.455),
        (0.428, 0.255),
        (0.434, 0.065),
    ]
    add_lathe(mb, "PlanterSoil", soil_rings, S_SOIL, sides=24, smooth=True)

    rng = random.Random(20261202)

    # C. Architectural multi-stemmed woody shrub trunk & branches (matches real USC hibiscus/pittosporum bowls!)
    stem_specs = [
        # Main central gnarled woody stem & forks
        [(0.02, -0.02, 0.40, 0.032), (0.04, 0.01, 0.56, 0.025), (0.09, 0.07, 0.76, 0.018), (0.16, 0.14, 0.96, 0.010)],
        [(0.04, 0.01, 0.54, 0.022), (-0.06, 0.08, 0.74, 0.016), (-0.17, 0.18, 0.95, 0.009)],
        [(0.03, -0.01, 0.50, 0.020), (0.08, -0.14, 0.72, 0.014), (0.18, -0.22, 0.90, 0.009)],
        # Secondary side woody stems arching outward
        [(-0.07, -0.05, 0.40, 0.026), (-0.15, -0.11, 0.60, 0.018), (-0.25, -0.16, 0.82, 0.010)],
        [(0.10, 0.04, 0.40, 0.022), (0.21, 0.06, 0.62, 0.015), (0.30, 0.02, 0.79, 0.009)],
        [(-0.02, 0.10, 0.41, 0.021), (-0.04, 0.22, 0.65, 0.014), (-0.08, 0.30, 0.86, 0.008)],
    ]
    for pts in stem_specs:
        add_tube(mb, "ShrubWoodyStems", pts, S_SOIL, sides=6, smooth=True, bark_amp=0.04, bark_seed=rng.uniform(0.0, 5.0))

    # D. Dense architectural broadleaf woody shrub foliage clusters (PlanterGreenLeaf + sunlit young PlanterFoliage tips)
    crown_hubs = [
        (0.02, 0.02, 1.02, 0.28, 16),
        (0.18, 0.16, 0.96, 0.25, 14),
        (-0.19, 0.19, 0.95, 0.25, 14),
        (0.20, -0.24, 0.89, 0.24, 13),
        (-0.26, -0.17, 0.84, 0.24, 13),
        (0.32, 0.02, 0.82, 0.23, 12),
        (-0.08, 0.31, 0.88, 0.23, 12),
        (-0.32, 0.04, 0.82, 0.22, 11),
        (0.04, -0.32, 0.82, 0.22, 11),
        (0.00, -0.14, 0.72, 0.22, 10),
        (-0.13, 0.02, 0.75, 0.22, 10),
        (0.13, 0.05, 0.76, 0.22, 10),
    ]
    for hx, hy, hz, rad, count in crown_hubs:
        for k in range(count):
            ang = TAU * (k + rng.uniform(-0.28, 0.28)) / count
            elev = rng.uniform(-0.10, 0.85)
            fwd = Vector((math.cos(ang) * math.cos(elev), math.sin(ang) * math.cos(elev), math.sin(elev)))
            r_j = rng.uniform(0.02, rad * 0.45)
            root = Vector((hx + r_j * math.cos(ang), hy + r_j * math.sin(ang), hz + rng.uniform(-0.07, 0.08)))
            # Upper sunlit outer shoots take lighter olive-green PlanterFoliage, inner/lower canopy takes deep PlanterGreenLeaf
            slot = S_GRASS if (elev > 0.42 and k % 3 == 0) else S_LEAF
            add_botanical_blade(
                mb,
                "ShrubBroadLeaves",
                root,
                fwd,
                length=rng.uniform(0.14, 0.22),
                width=rng.uniform(0.068, 0.105),
                arch_height=0.032,
                tip_drop=0.048,
                slot=slot,
                segs=3,
                thickness=0.007,
                v_fold=0.006,
            )

    # E. Low radiating ornamental grass / flax blades framing the shrub base inside the wide cream saucer rim
    grass_clumps = [(0.24, -0.14, 14, 0.92), (-0.25, 0.12, 14, 0.90), (-0.06, -0.26, 12, 0.86), (0.08, 0.26, 12, 0.88)]
    for cx, cy, count, sc in grass_clumps:
        for k in range(count):
            ang = TAU * (k + rng.uniform(-0.30, 0.30)) / count
            r_off = rng.uniform(0.01, 0.085)
            root = Vector((cx + r_off * math.cos(ang), cy + r_off * math.sin(ang), 0.405))
            pitch = rng.uniform(0.32, 1.05)
            fwd = Vector((math.cos(ang) * math.cos(pitch), math.sin(ang) * math.cos(pitch), math.sin(pitch)))
            bl_len = sc * rng.uniform(0.32, 0.52)
            bl_w = rng.uniform(0.028, 0.044)
            add_botanical_blade(
                mb,
                "OrnamentalGrass",
                root,
                fwd,
                bl_len,
                bl_w,
                bl_len * rng.uniform(0.16, 0.28),
                bl_len * rng.uniform(0.24, 0.40),
                S_GRASS,
                segs=3,
                thickness=0.007,
                v_fold=0.007,
            )

    # F. Subtle 6 cupped golden-yellow hibiscus blossoms nestled organically around the shrub exterior
    blossom_specs = [
        (0.28, 0.18, 0.96, (0.65, 0.45, 0.60), 0.115),
        (0.36, -0.04, 0.84, (0.85, -0.10, 0.50), 0.108),
        (-0.26, 0.24, 0.95, (-0.60, 0.55, 0.58), 0.112),
        (-0.32, -0.18, 0.86, (-0.75, -0.40, 0.52), 0.105),
        (0.14, -0.32, 0.88, (0.35, -0.78, 0.52), 0.110),
        (-0.06, 0.34, 0.92, (-0.15, 0.82, 0.55), 0.108),
    ]
    for bx, by, bz, nrm, diam in blossom_specs:
        c = Vector((bx, by, bz))
        axis = Vector(nrm).normalized()
        s1 = Vector((0, 0, 1)).cross(axis)
        if s1.length < 1e-4:
            s1 = Vector((1, 0, 0))
        s1.normalize()
        s2 = axis.cross(s1).normalized()
        pet_len = diam * 0.56
        pet_w = diam * 0.46
        for p_idx in range(5):
            pa = TAU * p_idx / 5.0 + rng.uniform(-0.08, 0.08)
            p_dir = (math.cos(pa) * s1 + math.sin(pa) * s2 + axis * 0.42).normalized()
            add_botanical_blade(
                mb,
                "HibiscusBlossoms",
                c + p_dir * 0.008,
                p_dir,
                length=pet_len,
                width=pet_w,
                arch_height=pet_len * 0.25,
                tip_drop=pet_len * 0.12,
                slot=S_BLOS,
                segs=3,
                thickness=0.006,
                v_fold=-0.008,
                up_hint=axis,
            )
        add_tube(mb, "HibiscusBlossoms", [(*c, 0.007), (*(c + axis * (diam * 0.40)), 0.0045)], S_BLOS, sides=5)


# ---------------------------------------------------------------------------
# 6. prop_usc_slat_bench
# ---------------------------------------------------------------------------
def build_usc_slat_bench(mb):
    # Slots: 0 BenchDarkMetal, 1 BenchSlatSteel
    S_FRAME, S_SLAT = 0, 1

    length = 1.85
    depth = 0.52
    seat_h = 0.45

    # Twin curved-shoulder rectangular-tube steel end leg frames (y = +/-0.76 m)
    for sy in (-1, 1):
        ly = sy * 0.76
        # Bolted floor mounting foot pads flush at Z = 0.000
        for sx in (-1, 1):
            add_chamfer_box(mb, "BenchFeet", (sx * 0.215, ly, 0.007), (0.086, 0.086, 0.014), S_FRAME, edge=0.002, corner=0.006, corner_segs=1)

        # Curved inverted-U leg frame swept cleanly via stations
        leg_stations = [
            (-0.215, ly, 0.012, 0.023),
            (-0.215, ly, 0.345, 0.023),
            (-0.198, ly, 0.392, 0.023),
            (-0.155, ly, 0.415, 0.023),
            (0.0, ly, 0.420, 0.023),
            (0.155, ly, 0.415, 0.023),
            (0.198, ly, 0.392, 0.023),
            (0.215, ly, 0.345, 0.023),
            (0.215, ly, 0.012, 0.023),
        ]
        add_tube(mb, "BenchLegFrames", leg_stations, S_FRAME, sides=8, smooth=False)
        # Sleek lower cross-stretcher bar tying front & back legs
        add_chamfer_box(mb, "BenchLegFrames", (0.0, ly, 0.135), (0.395, 0.032, 0.030), S_FRAME, edge=0.003, corner=0.004, corner_segs=1)

    # Center contoured under-seat support rib & twin longitudinal spine bars
    add_chamfer_box(mb, "BenchCenterSupport", (0.0, 0.0, 0.402), (0.445, 0.042, 0.040), S_FRAME, edge=0.004, corner=0.006, corner_segs=1)
    for sx in (-1, 1):
        add_chamfer_box(mb, "BenchSpineRails", (sx * 0.145, 0.0, 0.394), (0.034, 1.50, 0.036), S_FRAME, edge=0.003, corner=0.004, corner_segs=1)

    # 6 contoured horizontal powder-coated black steel seat slats (1.85 m along Y)
    n_slats = 6
    slat_w = 0.068
    gap = (depth - n_slats * slat_w) / (n_slats - 1)
    for i in range(n_slats):
        x = -depth * 0.5 + slat_w * 0.5 + i * (slat_w + gap)
        # Subtle ergonomic contour: outer slats sit 5 mm lower and gently rolled outward
        u = (i / (n_slats - 1) - 0.5) * 2.0  # -1..+1
        z_drop = 0.006 * (u * u)
        pitch = 0.095 * u  # roll slightly around Y
        add_chamfer_box(
            mb,
            "BenchSlats",
            (x, 0.0, seat_h - 0.011 - z_drop),
            (slat_w, length, 0.022),
            S_SLAT,
            edge=0.0035,
            corner=0.006,
            corner_segs=2,
            rot_euler=(0.0, pitch, 0.0),
        )


# ---------------------------------------------------------------------------
# 6B. prop_usc_cs138_bench (Official USC Victor Stanley CS-138 6-ft Backed Bench)
# ---------------------------------------------------------------------------
def build_usc_cs138_bench(mb):
    # Slots: 0 BenchTavernGreen (#1E2C24 official USC Tavern Green satin powder-coat steel & ductile iron)
    S_GREEN = 0

    length = 1.83  # Y in [-0.915, +0.915]

    # Ergonomic S-curve centerline for the 12 horizontal contoured steel rods/slats (front facing +X)
    # Depth spans X in [-0.320, +0.330] (0.65 m), Seat height Z_top = 0.44 m, Overall height Z_max = 0.80 m
    slat_pts = [
        (0.312, 0.386),   # 0: rolled front waterfall lip
        (0.285, 0.427),   # 1: front waterfall knee crest
        (0.226, 0.433),   # 2: front seat crest (Z_top = 0.440 m)
        (0.160, 0.425),   # 3: front-mid seat
        (0.094, 0.414),   # 4: mid-rear seat
        (0.028, 0.409),   # 5: ergonomic hip trough
        (-0.034, 0.432),  # 6: lumbar transition
        (-0.086, 0.486),  # 7: lower lumbar
        (-0.132, 0.554),  # 8: lower-mid backrest
        (-0.176, 0.624),  # 9: mid backrest
        (-0.220, 0.695),  # 10: upper backrest
        (-0.265, 0.768),  # 11: top rolled backrest bar
    ]

    # Compute smooth tangent angles rot_y so local +X aligns forward along curve & +Z faces seated user
    slat_angles = []
    for i in range(len(slat_pts)):
        p_fwd = slat_pts[max(0, i - 1)]
        p_bck = slat_pts[min(len(slat_pts) - 1, i + 1)]
        vx = p_fwd[0] - p_bck[0]
        vz = p_fwd[1] - p_bck[1]
        slat_angles.append(math.atan2(-vz, vx))

    # A. 12 horizontal contoured steel rods/slats (1.83 m along Y)
    for i, ((sx, sz), rot_y) in enumerate(zip(slat_pts, slat_angles)):
        if i in (0, 11):
            # Heavier rolled tubular/oval edge bars at waterfall front & top backrest crown
            bar_w = 0.036
            bar_t = 0.018
            edge_r = 0.005
        else:
            bar_w = 0.034
            bar_t = 0.014
            edge_r = 0.0038
        add_chamfer_box(
            mb,
            "CS138Slats",
            (sx, 0.0, sz),
            (bar_w, length, bar_t),
            S_GREEN,
            edge=edge_r,
            corner=0.006,
            corner_segs=2,
            rot_euler=(0.0, rot_y, 0.0),
        )

    # Build underside spine centerline hugging 1.9 cm behind/below the 12 horizontal slats
    spine_pts = []
    for i, ((sx, sz), rot_y) in enumerate(zip(slat_pts, slat_angles)):
        # Outward seat normal is (+sin(rot_y), +cos(rot_y)); underside offset goes along -normal
        nx = -math.sin(rot_y)
        nz = -math.cos(rot_y)
        off = 0.022 if i in (0, 11) else 0.019
        hd = 0.021 if 1 <= i <= 9 else 0.017
        spine_pts.append((sx + nx * off, sz + nz * off, hd))

    # Extend top & front ends into classic Victor Stanley rolled cast-iron scroll finials (peaking at Z = 0.800 m)
    side_spine = (
        [(0.315, 0.365, 0.015)]
        + spine_pts
        + [(-0.285, 0.783, 0.016), (-0.302, 0.778, 0.014)]
    )

    # B. Two heavy sculpted cast ductile-iron side frames (Y = +/-0.835 m)
    for sy in (-1.0, 1.0):
        fy = sy * 0.835

        # 1. Sculpted S-curved cast ductile-iron contour cradle spine
        add_xz_cast_bar(mb, "CS138SideFrames", side_spine, fy, half_y=0.017, slot=S_GREEN, bevel_frac=0.30)

        # 2. Graceful sweeping curved loop armrest (springs from mid-backrest forward, loops cleanly to front leg knee)
        arm_stations = [
            (-0.146, 0.542, 0.014, 0.019),
            (-0.088, 0.592, 0.014, 0.021),
            (0.015, 0.614, 0.014, 0.023),
            (0.140, 0.614, 0.014, 0.023),
            (0.242, 0.598, 0.014, 0.022),
            (0.292, 0.556, 0.014, 0.020),
            (0.294, 0.494, 0.014, 0.019),
            (0.264, 0.436, 0.015, 0.019),
            (0.244, 0.404, 0.016, 0.019),
        ]
        add_xz_cast_bar(mb, "CS138Armrests", arm_stations, fy, half_y=0.021, slot=S_GREEN, bevel_frac=0.34)

        # 3. Sculpted cast ductile-iron front leg (graceful gentle forward cant to bolt-down foot)
        front_leg = [
            (0.242, 0.412, 0.021, 0.0185),
            (0.248, 0.310, 0.020, 0.0185),
            (0.260, 0.175, 0.019, 0.0185),
            (0.278, 0.018, 0.022, 0.0210),
        ]
        add_xz_cast_bar(mb, "CS138Legs", front_leg, fy, half_y=0.0185, slot=S_GREEN, bevel_frac=0.28)

        # 4. Sculpted sweeping S-curved cast ductile-iron rear leg (classic anti-tip CS-138 stance!)
        rear_leg = [
            (-0.056, 0.408, 0.022, 0.0185),
            (-0.115, 0.305, 0.021, 0.0185),
            (-0.195, 0.178, 0.020, 0.0185),
            (-0.272, 0.018, 0.023, 0.0210),
        ]
        add_xz_cast_bar(mb, "CS138Legs", rear_leg, fy, half_y=0.0185, slot=S_GREEN, bevel_frac=0.28)

        # 5. Sweeping arched cast-iron side brace tying front leg -> under-seat -> rear leg
        arch_brace = [
            (0.252, 0.218, 0.014, 0.014),
            (0.178, 0.302, 0.015, 0.014),
            (0.068, 0.348, 0.016, 0.014),
            (-0.048, 0.326, 0.015, 0.014),
            (-0.145, 0.242, 0.014, 0.014),
        ]
        add_xz_cast_bar(mb, "CS138SideFrames", arch_brace, fy, half_y=0.014, slot=S_GREEN, bevel_frac=0.30)

        # 6. Flared cast ductile-iron bolt-down foot pads flush at Z = 0.000 + anchor bolt bosses
        for fx in (0.282, -0.274):
            add_chamfer_box(
                mb,
                "CS138Feet",
                (fx, fy, 0.011),
                (0.092, 0.088, 0.022),
                S_GREEN,
                edge=0.004,
                corner=0.012,
                corner_segs=2,
            )
            # Subtle twin cast anchor bolt domes on outer foot flange
            for by in (-0.026, 0.026):
                add_lathe(
                    mb,
                    "CS138Feet",
                    [(0.020, 0.010), (0.028, 0.008), (0.031, 0.003)],
                    S_GREEN,
                    sides=8,
                    cx=fx + (0.024 if fx > 0 else -0.024),
                    cy=fy + by,
                )

    # C. Center under-seat cast contour spine brace (Y = 0.0) + twin longitudinal structural tie bars
    add_xz_cast_bar(mb, "CS138CenterBrace", spine_pts, 0.0, half_y=0.014, slot=S_GREEN, bevel_frac=0.28)
    # Two horizontal structural steel tie tubes connecting left frame -> center spine -> right frame
    for tx, tz, rad in ((0.125, 0.362, 0.014), (-0.048, 0.352, 0.014)):
        add_tube(
            mb,
            "CS138TieBars",
            [(tx, -0.832, tz, rad), (tx, 0.0, tz, rad), (tx, 0.832, tz, rad)],
            S_GREEN,
            sides=10,
        )
    # Subtle rear diagonal steel cross-braces from center spine lumbar down to side frames for realistic rigidity
    for sy in (-1.0, 1.0):
        add_tube(
            mb,
            "CS138TieBars",
            [(-0.085, sy * 0.014, 0.435, 0.010), (-0.112, sy * 0.825, 0.305, 0.010)],
            S_GREEN,
            sides=8,
        )


# ---------------------------------------------------------------------------
# 7. prop_usc_single_bin & prop_usc_dual_bin (Victor Stanley NSDC-36)
# ---------------------------------------------------------------------------
def add_tapered_arc_wall(mb, group, r_in0, r_out0, z0, r_in1, r_out1, z1, ang_start, ang_end, segs, slot=0, cx=0.0, cy=0.0, smooth=True):
    """Build a watertight tapered curved arc wall between (r_in0..r_out0, z0) and (r_in1..r_out1, z1)."""
    verts = []
    for i in range(segs + 1):
        ang = ang_start + (ang_end - ang_start) * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        for r, z in ((r_in0, z0), (r_out0, z0), (r_out1, z1), (r_in1, z1)):
            verts.append((cx + r * ca, cy + r * sa, z))
    faces = loft_faces(4, segs + 1, cap_bottom=True, cap_top=True)
    sm = [False] + [smooth] * (len(faces) - 2) + [False]
    mb.add(group, verts, faces, slot, sm)


def add_victor_stanley_bin_cylinder(mb, cy, s_green, s_liner, s_badge, add_badge=True):
    """Build one sleek official USC Victor Stanley NSDC-36 cylindrical vertical-bar receptacle at (0, cy, 0).

    Refined authentic NSDC-36 slender proportions (Ø 0.54 m x H 0.98 m, H/D = 1.81):
      - Clean recessed plinth foot ring (Z = 0.00..0.06 m, Ø 0.47 m)
      - 28 crisp vertical steel flat-bar ribs wrapping a dark recessed ribbed inner liner drum (Z = 0.06..0.76 m)
      - Distinct lower & upper horizontal structural steel bands (Z = 0.06..0.104 m, 0.72..0.764 m, Ø 0.54 m)
      - Sculpted tapered/domed rain bonnet hood (Z = 0.76..0.98 m) with dual deep dark recessed side-pitch
        disposal openings (+X / -X) and curved rain-visor dome cap (zero harsh flat glossy top!).
    """
    # A. Clean recessed shadow plinth foot ring (Z = 0.000..0.064 m, R = 0.236 m foot bead flush at Z=0)
    add_lathe(
        mb,
        "BinPlinth",
        [
            (0.000, 0.236),
            (0.014, 0.236),
            (0.022, 0.226),
            (0.064, 0.226),
        ],
        s_green,
        sides=32,
        cy=cy,
        smooth=True,
    )

    # B. Distinct Lower & Upper crisp horizontal structural steel bands (Ø 0.540 m outer, R = 0.270 m)
    for z0, z1 in ((0.060, 0.104), (0.720, 0.764)):
        ring_prof = [
            (0.236, z0),
            (0.267, z0),
            (0.270, z0 + 0.003),
            (0.270, z1 - 0.003),
            (0.267, z1),
            (0.236, z1),
        ]
        add_revolved_loop(mb, "BinSteelRings", ring_prof, s_green, sides=36, cy=cy, smooth=True)

    # Subtle recessed mid-height inner steel support band tucked strictly behind the 28 vertical ribs
    mid_ring_prof = [
        (0.240, 0.406),
        (0.252, 0.406),
        (0.252, 0.434),
        (0.240, 0.434),
    ]
    add_revolved_loop(mb, "BinSteelRings", mid_ring_prof, s_green, sides=32, cy=cy, smooth=True)

    # C. 28 crisp vertical solid steel flat-bar ribs radially arrayed around cylinder (Z = 0.098..0.726 m)
    n_bars = 28
    r_bar = 0.261  # spans R = 0.254..0.268 m cleanly inside the Ø 0.540 m upper/lower structural bands
    for k in range(n_bars):
        ang = TAU * k / n_bars
        bx = r_bar * math.cos(ang)
        by = cy + r_bar * math.sin(ang)
        add_chamfer_box(
            mb,
            "BinVerticalBars",
            (bx, by, 0.412),
            (0.014, 0.022, 0.628),
            s_green,
            edge=0.0020,
            corner=0.0025,
            corner_segs=1,
            rot_euler=(0.0, 0.0, ang),
        )

    # D. Dark recessed ribbed inner liner drum + deep matte-black rain-bonnet disposal throat (BinLinerBlack)
    # Recessed 7 cm behind the hooded side-pitch openings so mouths read pitch-dark from every angle!
    liner_rings = [
        (0.054, 0.226),
        (0.115, 0.235),
        (0.150, 0.229),
        (0.245, 0.235),
        (0.280, 0.229),
        (0.375, 0.235),
        (0.410, 0.229),
        (0.505, 0.235),
        (0.540, 0.229),
        (0.635, 0.235),
        (0.670, 0.229),
        (0.758, 0.234),
        (0.774, 0.228),
        (0.798, 0.184),  # sloped dark chute lip leading inward
        (0.850, 0.180),  # deep dark recessed disposal throat core (7 cm inside hood cheeks!)
        (0.900, 0.174),
        (0.904, 0.014),  # closed dark top tucked 4 mm below dome underside (zero coplanar overlap!)
    ]
    add_lathe(mb, "BinInnerLiner", liner_rings, s_liner, sides=32, cy=cy, smooth=True)

    # E. Sculpted Tapered/Domed Rain Bonnet Hood (Z = 0.760..0.980 m, BinTavernGreen)
    # E1. Lower flared hood collar skirt & beveled disposal sill rim (Z = 0.760..0.806 m, Ø 0.548 m outer lip)
    skirt_prof = [
        (0.236, 0.760),
        (0.269, 0.760),
        (0.274, 0.764),  # crisp 4 mm overhanging rolled hood lip
        (0.274, 0.778),
        (0.264, 0.793),
        (0.254, 0.804),  # tapered bonnet shoulder meeting cheek pillars
        (0.244, 0.806),  # smooth rolled lower sill crest
        (0.234, 0.798),
        (0.236, 0.772),
    ]
    add_revolved_loop(mb, "BinBonnetSkirt", skirt_prof, s_green, sides=36, cy=cy, smooth=True)

    # E2. Two wide contoured curved bonnet side cheek walls (+Y & -Y flanks, Z = 0.802..0.914 m)
    # Leaves TWO clean sculpted 96-deg wide x 10.4 cm tall hooded side-pitch disposal openings facing +X & -X!
    for deg0, deg1 in ((48.0, 132.0), (228.0, 312.0)):
        add_tapered_arc_wall(
            mb,
            "BinBonnetCheeks",
            r_in0=0.236,
            r_out0=0.254,
            z0=0.802,
            r_in1=0.226,
            r_out1=0.244,
            z1=0.914,
            ang_start=math.radians(deg0),
            ang_end=math.radians(deg1),
            segs=10,
            slot=s_green,
            cy=cy,
            smooth=True,
        )

    # E3. Sculpted overhanging domed rain-bonnet crown cap (Z = 0.908..0.980 m, smooth specular roll-off!)
    dome_rings = [
        (0.908, 0.242),  # recessed visor underside
        (0.912, 0.250),  # crisp overhanging rain-visor drip bead (Ø 0.500 m)
        (0.920, 0.250),  # upper drip bead edge
        (0.930, 0.238),  # curved dome lower shoulder
        (0.946, 0.208),  # tapered convex bonnet flank
        (0.961, 0.162),  # upper dome curve
        (0.972, 0.104),  # crown taper
        (0.978, 0.046),  # soft crown apex
        (0.980, 0.008),  # exact H = 0.980 m peak!
    ]
    add_lathe(mb, "BinBonnetDome", dome_rings, s_green, sides=36, cy=cy, smooth=True)

    # F. Subtle USC blue-green curved wrap placard strip on upper structural steel band (front +X & back -X)
    if add_badge:
        span = math.radians(34.0)
        add_curved_band(mb, "BinRecyclePlacard", 0.2705, 0.2740, 0.725, 0.759, -span, span, 10, s_badge, cy=cy, smooth=True)
        add_curved_band(mb, "BinRecyclePlacard", 0.2705, 0.2740, 0.725, 0.759, math.pi - span, math.pi + span, 10, s_badge, cy=cy, smooth=True)


def build_usc_single_bin(mb):
    # Slots: 0 BinTavernGreen, 1 BinLinerBlack, 2 BinRecycleBadge
    add_victor_stanley_bin_cylinder(mb, 0.0, 0, 1, 2, add_badge=True)


def build_usc_dual_bin(mb):
    # Slots: 0 BinTavernGreen, 1 BinLinerBlack, 2 BinRecycleBadge
    # Paired side-by-side Victor Stanley NSDC-36 cylinders at Y = -0.35 m (Recycle) & Y = +0.35 m (Waste)
    # Center-to-center = 0.70 m -> compact 1.248 m x 0.548 m x 0.980 m footprint with 0.16 m air gap!
    add_victor_stanley_bin_cylinder(mb, -0.35, 0, 1, 2, add_badge=True)
    add_victor_stanley_bin_cylinder(mb, 0.35, 0, 1, 2, add_badge=False)


# ---------------------------------------------------------------------------
# 8. prop_usc_cast_bollard
# ---------------------------------------------------------------------------
def build_usc_cast_bollard(mb):
    # Slots: 0 BollardCastIron, 1 BollardBronzeBand
    S_IRON, S_BRZ = 0, 1

    # Wide tiered circular molded base (Ø 0.28 m at Z = 0.000, transitioning to shaft at Z = 0.175)
    base_rings = [
        (0.000, 0.140),
        (0.028, 0.140),
        (0.044, 0.132),
        (0.072, 0.116),
        (0.108, 0.098),
        (0.142, 0.088),
        (0.156, 0.095),
        (0.172, 0.085),
    ]
    add_lathe(mb, "BollardBase", base_rings, S_IRON, sides=24)

    # Fluted gently tapered cast-iron shaft (Z = 0.168..0.705, 12 crisp deep cast flutes)
    shaft_rings = [
        (0.168, 0.084),
        (0.205, 0.083),
        (0.360, 0.078),
        (0.520, 0.072),
        (0.675, 0.067),
        (0.705, 0.066),
    ]
    add_lathe(
        mb,
        "BollardFlutedBody",
        shaft_rings,
        S_IRON,
        sides=36,
        flute_count=12,
        flute_amp=0.0068,
        flute_z_range=(0.190, 0.685, 0.03),
    )

    # Banded neck ring + domed acorn finial cap (Z = 0.702..0.920 m)
    head_rings = [
        (0.702, 0.068),
        (0.716, 0.076),
        (0.730, 0.070),
        (0.746, 0.078),  # prominent raised neck band (Bronze accent)
        (0.760, 0.078),
        (0.772, 0.068),
        (0.788, 0.078),  # crown lip
        (0.802, 0.080),
        (0.832, 0.072),
        (0.862, 0.054),
        (0.884, 0.028),
        (0.896, 0.022),  # finial collar (Bronze accent)
        (0.910, 0.017),
        (0.920, 0.004),
    ]
    spans = [
        S_IRON, S_IRON,
        S_BRZ, S_BRZ, S_BRZ,
        S_IRON, S_IRON, S_IRON, S_IRON, S_IRON,
        S_BRZ, S_BRZ, S_IRON,
    ]
    add_lathe(mb, "BollardCap", head_rings, S_IRON, sides=24, slot_per_span=spans)


# ---------------------------------------------------------------------------
# 9. prop_socal_pine_tall (Canary Island / Aleppo Pine, ~23.5 m hero skyline tree!)
# ---------------------------------------------------------------------------
def build_socal_pine_tall(mb):
    # Slots: 0 PineBark, 1 PineFoliage, 2 PineCrownFoliage
    S_BARK, S_FOL, S_SUN = 0, 1, 2
    rng = random.Random(20261202)

    # A. Gently sinuous, slightly leaning tall reddish-brown fissured trunk (0..22.8 m)
    def trunk_center(z):
        t = z / 22.8
        # Organic LA pine sweep: subtle lean +S-curve
        x = 0.42 * math.sin(math.pi * t * 0.82) + 0.14 * math.sin(math.pi * t * 1.9)
        y = -0.24 * math.sin(math.pi * t * 0.95) + 0.09 * math.cos(math.pi * t * 2.1) - 0.09
        return Vector((x, y, z))

    def trunk_radius(z):
        if z < 0.85:
            # Ground root flare from DBH ~0.62 m (R=0.31) down to R=0.41
            return 0.315 + 0.095 * ((1.0 - z / 0.85) ** 1.8)
        t = min(1.0, max(0.0, (z - 0.85) / (22.85 - 0.85)))
        return max(0.036, 0.315 * ((1.0 - t) ** 0.72) * (1.0 - 0.18 * t))

    trunk_zs = [0.0, 0.25, 0.55, 0.95, 1.5] + [2.4 + i * 1.05 for i in range(19)] + [22.2, 22.85]
    trunk_stations = []
    for z in trunk_zs:
        c = trunk_center(z)
        trunk_stations.append((c.x, c.y, c.z, trunk_radius(z)))
    add_tube(
        mb,
        "PineTrunk",
        trunk_stations,
        S_BARK,
        sides=14,
        smooth=True,
        bark_amp=0.048,
        bark_seed=1.3,
        root_flutes=5,
        root_z_max=0.90,
    )

    # B. Pruned branch-stub collars along high bare lower trunk (Z = 4.6..10.1 m)
    # Keeps 0..10.5 m completely clear of foliage so sightlines & signage stay unobstructed!
    for i, sz in enumerate((4.8, 5.9, 6.8, 7.7, 8.5, 9.3, 10.0)):
        az = i * 2.39996 + 0.4
        c = trunk_center(sz)
        r_t = trunk_radius(sz)
        d = Vector((math.cos(az), math.sin(az), 0.18)).normalized()
        p0 = c + d * (r_t * 0.65)
        p1 = c + d * (r_t + rng.uniform(0.14, 0.24))
        add_tube(mb, "PinePrunedStubs", [(*p0, 0.052), (*p1, 0.032)], S_BARK, sides=6)

    # C. Ascending-then-spreading upper boughs (Z = 10.8..22.5 m) + lush feathery Mediterranean pine needle fans
    # Matches the full picturesque Canary Island / Aleppo Pine behind Biegler Hall in equad_overview_01/03.jpg:
    # bare reddish-brown trunk 0-10.5 m, then rich multi-tiered feathery needle sprays with natural sky windows!
    whorl_specs = [
        # (z_base, reach_min, reach_max, pitch_start, pitch_end, n_boughs, sub_count, fan_span)
        (11.1, 2.7, 3.7, -0.04, 0.22, 4, 2, 1.38),
        (12.8, 3.3, 4.3, 0.02, 0.26, 4, 2, 1.48),
        (14.5, 3.3, 4.2, 0.08, 0.30, 4, 2, 1.44),
        (16.2, 2.9, 3.7, 0.14, 0.36, 4, 2, 1.38),
        (17.9, 2.4, 3.2, 0.22, 0.44, 4, 2, 1.30),
        (19.6, 1.8, 2.5, 0.32, 0.54, 4, 1, 1.22),
        (21.1, 1.1, 1.7, 0.45, 0.66, 3, 1, 1.12),
    ]

    fan_list = []  # (pos, dir, span, n_sprays, force_sun)

    for w_idx, (wz, r_lo, r_hi, p_lo, p_hi, nb, n_sub, f_span) in enumerate(whorl_specs):
        base_az = w_idx * 1.18 + 0.25
        for b_idx in range(nb):
            az = base_az + b_idx * (TAU / nb) + rng.uniform(-0.26, 0.26)
            z0 = wz + rng.uniform(-0.48, 0.48)
            reach = rng.uniform(r_lo, r_hi)
            c0 = trunk_center(z0)
            r0 = min(trunk_radius(z0) * 0.62, 0.112 * (1.0 - w_idx * 0.07))

            horiz = Vector((math.cos(az), math.sin(az), 0.0))
            side = Vector((-horiz.y, horiz.x, 0.0))

            pts = []
            n_pts = 5
            for s in range(n_pts):
                t = s / (n_pts - 1)
                dist = reach * t
                pitch_curve = p_lo * t + (p_hi - p_lo) * (t ** 1.85)
                dz = reach * pitch_curve - (0.24 * math.sin(math.pi * t) if w_idx <= 2 else 0.0)
                wiggle = side * (0.20 * math.sin(math.pi * t + b_idx) * (1.0 if b_idx % 2 == 0 else -1.0))
                pos = c0 + horiz * dist + Vector((0, 0, dz)) + wiggle
                rad = r0 * ((1.0 - t) ** 0.72) + 0.020
                pts.append((pos.x, pos.y, pos.z, rad))
            add_tube(mb, "PineBoughs", pts, S_BARK, sides=6, bark_amp=0.03, bark_seed=w_idx * 3.1 + b_idx)

            # Secondary lateral/ascending forks off mid-outer bough
            for sf in range(n_sub):
                anchor_idx = 2 if sf == 0 else 3
                a_pt = Vector(pts[anchor_idx][:3])
                a_rad = pts[anchor_idx][3] * 0.70
                sign = 1.0 if (sf + b_idx) % 2 == 0 else -1.0
                sub_dir = (horiz * 0.62 + side * (sign * 0.68) + Vector((0, 0, rng.uniform(0.22, 0.48)))).normalized()
                sub_len = reach * rng.uniform(0.32, 0.48)
                s_mid = a_pt + sub_dir * (sub_len * 0.52)
                s_tip = a_pt + sub_dir * sub_len + Vector((0, 0, sub_len * 0.18))
                add_tube(mb, "PineSubBranches", [(*a_pt, a_rad), (*s_mid, a_rad * 0.62), (*s_tip, 0.018)], S_BARK, sides=5)

                # Lush feathery needle fan crowning secondary fork tip & mid-sub-bough
                fan_list.append((s_tip + Vector((0, 0, 0.12)), sub_dir, f_span * rng.uniform(0.88, 1.12), 8, w_idx >= 4))
                fan_list.append((s_mid.lerp(s_tip, 0.52), sub_dir, f_span * rng.uniform(0.72, 0.94), 6, False))

            # Layered feathery needle fans along outer 65% of primary bough (leaving inner branch windows open!)
            p_mid = Vector(pts[2][:3])
            p_pre = Vector(pts[3][:3])
            p_tip = Vector(pts[4][:3])
            b_dir = (p_tip - p_pre).normalized()

            fan_list.append((p_mid.lerp(p_pre, 0.55) + Vector((0, 0, 0.10)), b_dir, f_span * rng.uniform(0.84, 1.04), 7, False))
            fan_list.append((p_pre.lerp(p_tip, 0.50) + side * rng.uniform(-0.24, 0.24) + Vector((0, 0, 0.18)), b_dir, f_span * rng.uniform(0.95, 1.18), 8, w_idx >= 3))
            fan_list.append((p_tip + horiz * 0.16 + Vector((0, 0, 0.16)), (b_dir + Vector((0, 0, 0.25))).normalized(), f_span * rng.uniform(0.82, 1.06), 7, w_idx >= 2))

    # D. Picturesque tall irregular Mediterranean pine crown apex (Z = 21.6..23.7 m)
    for az, rad, z_val, sp in [
        (0.2, 0.62, 22.0, 1.25),
        (2.3, 0.68, 22.2, 1.22),
        (4.4, 0.64, 22.4, 1.20),
        (1.1, 0.38, 22.8, 1.15),
        (3.5, 0.42, 22.9, 1.12),
        (5.5, 0.34, 23.1, 1.08),
        (0.0, 0.10, 23.35, 1.02),
    ]:
        tc = trunk_center(min(22.8, z_val))
        pos = Vector((tc.x + rad * math.cos(az), tc.y + rad * math.sin(az), z_val))
        fan_list.append((pos, Vector((math.cos(az) * 0.45, math.sin(az) * 0.45, 0.85)), sp, 8, True))

    for pos, d, sp, ns, upper in fan_list:
        add_pine_bough_fan(mb, "PineNeedleFans", pos, d, sp, S_FOL, S_SUN if upper else S_SUN, rng, n_sprays=ns)


# ---------------------------------------------------------------------------
# 10. prop_socal_fan_palm (Mexican Fan Palm / Washingtonia robusta, ~18.5 m)
# ---------------------------------------------------------------------------
def build_socal_fan_palm(mb):
    # Slots: 0 PalmTrunk, 1 PalmThatch, 2 PalmFoliage
    S_TRUNK, S_THATCH, S_FOL = 0, 1, 2
    rng = random.Random(20261203)

    # A. Gracefully curved ringed slender trunk (Z = 0.0..16.65 m)
    trunk_h = 16.65

    def palm_center(z):
        t = z / trunk_h
        # Graceful LA Washingtonia lean curving gently back upright near the crown
        x = 0.68 * math.sin(math.pi * t * 0.78) + 0.10 * (t ** 2)
        y = -0.26 * math.sin(math.pi * t * 0.92)
        return Vector((x, y, z))

    def palm_radius(z):
        if z < 0.75:
            return 0.195 + 0.032 * ((1.0 - z / 0.75) ** 1.5)  # Ø ~0.45 m base flare -> Ø 0.39 m
        if z < 2.2:
            t = (z - 0.75) / 1.45
            return 0.195 - 0.045 * t  # slenderize swiftly like real Washingtonia robusta
        t = (z - 2.2) / (trunk_h - 2.2)
        return 0.150 - 0.036 * t  # Ø 0.30 m tapering cleanly to Ø 0.228 m at crown

    n_rings = 52
    stations = []
    for i in range(n_rings):
        z = trunk_h * i / (n_rings - 1)
        c = palm_center(z)
        stations.append((c.x, c.y, c.z, palm_radius(z)))
    add_tube(
        mb,
        "PalmTrunk",
        stations,
        S_TRUNK,
        sides=12,
        smooth=True,
        ring_amp=0.0075,
        bark_amp=0.015,
        bark_seed=2.7,
    )

    # B. Shaggy golden-tan dried frond petticoat skirt collar (Z = 15.1..16.65 m)
    # Inner fibrous thatch collar core (ends at 16.61 m, 4 cm below trunk cap -> zero coplanar overlap)
    crown_base = palm_center(15.2)
    crown_top = palm_center(16.61)
    skirt_st = []
    for i, (tz, r_sk) in enumerate(((0.0, 0.24), (0.35, 0.28), (0.72, 0.26), (1.0, 0.20))):
        c = crown_base.lerp(crown_top, tz)
        skirt_st.append((c.x, c.y, c.z, r_sk))
    add_tube(mb, "PalmThatchCore", skirt_st, S_THATCH, sides=12, smooth=False, bark_amp=0.06, bark_seed=4.1)

    # 36 overlapping shaggy drooping dead frond thatch blades in 3 staggered rings
    for ring_i, (tz, n_th, b_len) in enumerate(((0.90, 12, 0.78), (0.58, 12, 0.85), (0.26, 12, 0.74))):
        rc = crown_base.lerp(crown_top, tz)
        for k in range(n_th):
            az = TAU * (k + ring_i * 0.37 + rng.uniform(-0.18, 0.18)) / n_th
            r_in = 0.22 + 0.04 * (1.0 - tz)
            root = rc + Vector((r_in * math.cos(az), r_in * math.sin(az), 0.0))
            out_splay = rng.uniform(0.18, 0.38)
            fwd = Vector((math.cos(az) * out_splay, math.sin(az) * out_splay, -1.0)).normalized()
            add_botanical_blade(
                mb,
                "PalmThatchBlades",
                root,
                fwd,
                length=b_len * rng.uniform(0.86, 1.15),
                width=rng.uniform(0.12, 0.17),
                arch_height=0.04,
                tip_drop=0.05,
                slot=S_THATCH,
                segs=3,
                thickness=0.012,
                v_fold=0.012,
                up_hint=Vector((math.cos(az), math.sin(az), 0.0)),
            )

    # C. Crown of 28 radiating curved arched petioles + pleated fan-shaped palm frond blades
    # 3 phyllotactic tiers using golden angle (137.508 deg)
    crown_origin = palm_center(16.65)
    golden = math.radians(137.507764)

    tiers = [
        # (count, z_off, elev_lo, elev_hi, pet_len, droop, fan_r)
        (9, -0.05, 0.06, 0.26, 1.18, 0.56, 0.92),   # lower gracefully drooping fronds
        (11, 0.14, 0.36, 0.68, 1.24, 0.36, 0.98),   # middle broad spreading fronds
        (8, 0.30, 0.82, 1.24, 1.08, 0.18, 0.88),    # upper ascending crown fronds peaking ~18.5 m
    ]

    frond_idx = 0
    for count, z_off, el_lo, el_hi, pet_l, droop_amt, fan_r in tiers:
        for k in range(count):
            az = frond_idx * golden + rng.uniform(-0.14, 0.14)
            frond_idx += 1
            elev = el_lo + (el_hi - el_lo) * ((k + rng.uniform(0.1, 0.9)) / count)
            horiz = Vector((math.cos(az), math.sin(az), 0.0))
            side = Vector((-horiz.y, horiz.x, 0.0))

            base_p = crown_origin + horiz * 0.12 + Vector((0, 0, z_off + rng.uniform(-0.04, 0.04)))

            # Curved arched petiole stalk (4 stations, 4-sided diamond tube)
            pet_pts = []
            for s in range(4):
                t = s / 3.0
                d_h = pet_l * math.cos(elev) * t
                d_z = pet_l * math.sin(elev) * t - droop_amt * (t ** 2.15)
                p = base_p + horiz * d_h + Vector((0, 0, d_z))
                rad = 0.032 * (1.0 - 0.55 * t)
                pet_pts.append((p.x, p.y, p.z, rad))
            add_tube(mb, "PalmPetioles", pet_pts, S_FOL, sides=4, smooth=False)

            # Fan blade orientation frame at petiole tip (hastula)
            tip = Vector(pet_pts[-1][:3])
            prev = Vector(pet_pts[-2][:3])
            f_fwd = (tip - prev).normalized()
            f_side = Vector((0, 0, 1)).cross(f_fwd)
            if f_side.length < 1e-4:
                f_side = side
            f_side.normalize()
            f_up = f_fwd.cross(f_side).normalized()

            # Pleated costapalmate fan blade: fuller 13 radiating V-pleated leaflet fingers over 225 deg
            # Wider overlapping inner palmate web tapering into crisp separated pleated frond tips!
            n_fingers = 13
            fan_span = math.radians(225.0)
            for j in range(n_fingers):
                u = j / (n_fingers - 1) - 0.5  # -0.5..+0.5
                f_ang = u * fan_span
                pleat = 0.15 if (j % 2 == 0) else -0.13
                f_len = fan_r * (1.0 - 0.22 * (2.0 * u) ** 2) * rng.uniform(0.95, 1.06)
                f_w = 0.145 * (1.0 - 0.16 * abs(2.0 * u))

                lf_dir = (
                    f_fwd * math.cos(f_ang)
                    + f_side * math.sin(f_ang)
                    + f_up * pleat
                ).normalized()

                # Slight costapalmate hastula arc offset at finger root -> lush webbed fan center & zero coincident caps
                finger_root = (
                    tip
                    - f_fwd * (0.045 - 0.012 * abs(2.0 * u))
                    + f_side * (u * 0.095)
                    + f_up * (0.006 if (j % 2 == 0) else -0.006)
                )
                add_botanical_blade(
                    mb,
                    "PalmFanFronds",
                    finger_root,
                    lf_dir,
                    length=f_len,
                    width=f_w,
                    arch_height=f_len * 0.10,
                    tip_drop=f_len * rng.uniform(0.22, 0.34),
                    slot=S_FOL,
                    segs=2,
                    thickness=0.012,
                    v_fold=0.016 if (j % 2 == 0) else -0.012,
                    up_hint=f_up,
                )


# ---------------------------------------------------------------------------
# Asset Registry & Manifest Schema Definitions
# ---------------------------------------------------------------------------
ASSET_SPECS = {
    "prop_usc_umbrella_set": {
        "title": "USC eQuad Cardinal Red 8-Rib Umbrella, Square Travertine Pedestal Table & 4 Espresso Woven Stacking Armchairs",
        "asset_name": "SM_USCUmbrellaSet",
        "builder": build_usc_umbrella_set,
        "tri_range": (4000, 12000),
        "evidence": "Verified from Google Photo 1 (media_1796194862127), step_19_shot_1.png, equad_overview_01/02/03.jpg.",
        "photos": ["media_1796194862127_b26279cc.jpg", "step_19_shot_1.png", "equad_overview_01.jpg"],
        "notes": "2.75 m USC Cardinal Red matte 8-rib octagonal market umbrella with vented wind cap, square 0.92x0.92 m light warm travertine-stone top (4 cm thick, Z=0.74 m) on single square dark central pedestal & flat 0.56x0.56 m steel base plate, surrounded by 4 sleek dark espresso-black woven stacking armchairs with natural +/-5 deg rotation jitter.",
        "parameters": {"umbrella_diameter_m": 2.75, "canopy_height_m": [2.095, 2.69], "table_size_m": [0.92, 0.92, 0.74], "chair_count": 4},
        "slots": [
            {"name": "UmbrellaCardinalFabric", "rgba": [0.46, 0.014, 0.028, 1.0], "roughness": 0.84, "metallic": 0.0},
            {"name": "FurnitureDarkMetal", "rgba": [0.036, 0.038, 0.042, 1.0], "roughness": 0.36, "metallic": 0.72},
            {"name": "TableWarmWood", "rgba": [0.58, 0.50, 0.39, 1.0], "roughness": 0.52, "metallic": 0.0},
            {"name": "ChairWovenDark", "rgba": [0.018, 0.013, 0.010, 1.0], "roughness": 0.66, "metallic": 0.02},
        ],
    },
    "prop_usc_acorn_lamp": {
        "title": "USC Classic Fluted Cast-Iron Acorn Pedestal Lamp Post",
        "asset_name": "SM_USCAcornLamp",
        "builder": build_usc_acorn_lamp,
        "tri_range": (2500, 6000),
        "evidence": "Verified from equad_overview_01.jpg, equad_plaza_planters_01.jpg, equad_dusk_plaza_01.jpg, and equad_vivian_pilotis_01.jpg (plaza_layout.md §3.6).",
        "photos": ["equad_overview_01.jpg", "equad_plaza_planters_01.jpg", "equad_dusk_plaza_01.jpg"],
        "notes": "3.88 m classic USC campus fluted black cast-iron lamp post with octagonal plinth, 12-flute tapered shaft, flared capital, bronze fitter scrolls, frosted ribbed milk-white acorn luminaire (GlobeGlow), and finial cap.",
        "parameters": {"height_m": 3.88, "flute_count": 12, "globe_height_m": [3.32, 3.80]},
        "slots": [
            {"name": "LampCastIron", "rgba": [0.046, 0.045, 0.044, 1.0], "roughness": 0.38, "metallic": 0.58},
            {"name": "LampBronzeTrim", "rgba": [0.13, 0.10, 0.068, 1.0], "roughness": 0.34, "metallic": 0.72},
            {"name": "GlobeGlow", "rgba": [1.0, 0.86, 0.64, 1.0], "roughness": 0.24, "metallic": 0.0},
        ],
    },
    "prop_usc_acorn_lamp_banner": {
        "title": "USC Classic Fluted Acorn Lamp Post with Viterbi Cardinal Banner",
        "asset_name": "SM_USCAcornLampBanner",
        "builder": build_usc_acorn_lamp_banner,
        "tri_range": (3000, 7000),
        "evidence": "Verified from equad_hedco_graduates_01.jpg and equad_plaza_planters_01.jpg (plaza_layout.md §3.6).",
        "photos": ["equad_hedco_graduates_01.jpg", "equad_plaza_planters_01.jpg"],
        "notes": "3.88 m USC fluted cast-iron acorn lamp post (GlobeGlow) fitted with dual cantilevered banner arms at Z=2.15 m and 3.10 m carrying a 0.42x0.95 m USC Viterbi Cardinal-Red vertical street banner with gold and white accent stripes.",
        "parameters": {"height_m": 3.88, "banner_size_m": [0.42, 0.95], "arm_heights_m": [2.15, 3.10]},
        "slots": [
            {"name": "LampCastIron", "rgba": [0.046, 0.045, 0.044, 1.0], "roughness": 0.38, "metallic": 0.58},
            {"name": "LampBronzeTrim", "rgba": [0.13, 0.10, 0.068, 1.0], "roughness": 0.34, "metallic": 0.72},
            {"name": "GlobeGlow", "rgba": [1.0, 0.86, 0.64, 1.0], "roughness": 0.24, "metallic": 0.0},
            {"name": "BannerCardinalCanvas", "rgba": [0.48, 0.014, 0.030, 1.0], "roughness": 0.82, "metallic": 0.0},
            {"name": "BannerGoldTrim", "rgba": [0.74, 0.52, 0.055, 1.0], "roughness": 0.42, "metallic": 0.25},
            {"name": "BannerWhiteTrim", "rgba": [0.74, 0.73, 0.70, 1.0], "roughness": 0.78, "metallic": 0.0},
        ],
    },
    "prop_usc_bollard_lamp": {
        "title": "USC Modern Square-Head Architectural Pole Lamp",
        "asset_name": "SM_USCBollardLamp",
        "builder": build_usc_bollard_lamp,
        "tri_range": (1500, 4000),
        "evidence": "Verified from equad_dusk_biegler_02.jpg along Downey Way NW terrace edge (plaza_layout.md §3.6).",
        "photos": ["equad_dusk_biegler_02.jpg"],
        "notes": "3.05 m modern square black/dark-bronze architectural pole lamp (14x14 cm mast) with stepped anchor-bolt base, 4-sided frosted glass lantern head (PlazaGlow) at Z=2.60-2.98 m, slim corner mullions, and crisp overhanging square cap.",
        "parameters": {"height_m": 3.05, "mast_width_m": 0.14, "lantern_z_m": [2.60, 2.98]},
        "slots": [
            {"name": "BollardPoleMetal", "rgba": [0.048, 0.046, 0.045, 1.0], "roughness": 0.36, "metallic": 0.58},
            {"name": "PlazaGlow", "rgba": [1.0, 0.84, 0.58, 1.0], "roughness": 0.22, "metallic": 0.0},
        ],
    },
    "prop_usc_bowl_planter": {
        "title": "USC eQuad Wide Shallow Cream-Concrete Saucer Bowl Planter with Woody Shrub & Hibiscus",
        "asset_name": "SM_USCBowlPlanter",
        "builder": build_usc_bowl_planter,
        "tri_range": (4000, 14000),
        "evidence": "Verified from Google Photos 2 & 4 (media_1796194883839, media_1796194926996) and step_19_shot_2.png far left.",
        "photos": ["media_1796194883839_f80677f1.jpg", "media_1796194926996_56f2c5cf.jpg", "step_19_shot_2.png"],
        "notes": "Wide shallow tapered cream-white concrete saucer bowl (1.38 m top rim, 0.62 m curved foot base, 0.48 m tall, thick 6.5 cm smooth rounded lip) with recessed dark soil mound, architectural multi-stemmed woody evergreen shrub, low ornamental flax grass blades, and subtle golden-yellow hibiscus blossoms.",
        "parameters": {"rim_diameter_m": 1.38, "foot_diameter_m": 0.62, "bowl_height_m": 0.48, "lip_thickness_m": 0.065},
        "slots": [
            {"name": "PlanterConcreteStone", "rgba": [0.64, 0.60, 0.52, 1.0], "roughness": 0.72, "metallic": 0.0},
            {"name": "PlanterSoil", "rgba": [0.068, 0.046, 0.032, 1.0], "roughness": 0.92, "metallic": 0.0},
            {"name": "PlanterFoliage", "rgba": [0.16, 0.28, 0.095, 1.0], "roughness": 0.48, "metallic": 0.0},
            {"name": "PlanterGreenLeaf", "rgba": [0.052, 0.150, 0.038, 1.0], "roughness": 0.38, "metallic": 0.0},
            {"name": "PlanterBlossomLeaf", "rgba": [0.78, 0.54, 0.038, 1.0], "roughness": 0.42, "metallic": 0.0},
        ],
    },
    "prop_usc_slat_bench": {
        "title": "USC Vivian Pilotis Black Steel Horizontal-Slat Backless Bench",
        "asset_name": "SM_USCSlatBench",
        "builder": build_usc_slat_bench,
        "tri_range": (1200, 3000),
        "evidence": "Verified from equad_vivian_pilotis_01.jpg beneath Vivian Hall west pilotis (plaza_layout.md §3.6).",
        "photos": ["equad_vivian_pilotis_01.jpg"],
        "notes": "1.85 x 0.52 x 0.45 m sleek black powder-coated steel horizontal-slat backless bench with 6 contoured steel slats, twin curved tubular end leg frames, floor pads, and central under-seat spine support.",
        "parameters": {"length_m": 1.85, "depth_m": 0.52, "height_m": 0.45, "slat_count": 6},
        "slots": [
            {"name": "BenchDarkMetal", "rgba": [0.042, 0.044, 0.048, 1.0], "roughness": 0.38, "metallic": 0.58},
            {"name": "BenchSlatSteel", "rgba": [0.056, 0.058, 0.062, 1.0], "roughness": 0.42, "metallic": 0.48},
        ],
    },
    "prop_usc_cs138_bench": {
        "title": "USC Victor Stanley Classic Series CS-138 6-ft Backed Contoured Steel Bench",
        "asset_name": "SM_USCCS138Bench",
        "builder": build_usc_cs138_bench,
        "tri_range": (2500, 12000),
        "evidence": "Verified from lawn_left_bench.jpg, lawn_right_bench.jpg, and official USC Victor Stanley CS-138 6-ft specification.",
        "photos": ["lawn_left_bench.jpg", "lawn_right_bench.jpg"],
        "notes": "Official USC 6-ft Victor Stanley Classic CS-138 backed bench (1.83 m long x 0.65 m deep x 0.80 m tall, seat Z=0.44 m) with two heavy sculpted cast ductile-iron side frames, curved loop armrests, flared bolt-down foot pads, center spine brace, and 12 horizontal contoured steel bars finished in USC Tavern Green (#1E2C24).",
        "parameters": {"length_m": 1.83, "depth_m": 0.65, "height_m": 0.80, "seat_height_m": 0.44, "slat_count": 12},
        "slots": [
            {"name": "BenchTavernGreen", "rgba": [0.022, 0.046, 0.030, 1.0], "roughness": 0.36, "metallic": 0.58},
        ],
    },
    "prop_usc_single_bin": {
        "title": "USC Victor Stanley NSDC-36 Single Tavern-Green Cylindrical Vertical-Bar Rain-Bonnet Bin",
        "asset_name": "SM_USCSingleBin",
        "builder": build_usc_single_bin,
        "tri_range": (2500, 10000),
        "evidence": "Verified from bin_and_bench_closeup.jpg, gsv1_bins_and_lawn.jpg, and official USC Victor Stanley NSDC-36 specification.",
        "photos": ["bin_and_bench_closeup.jpg", "gsv1_bins_and_lawn.jpg"],
        "notes": "Slender official USC Victor Stanley NSDC-36 cylindrical vertical-bar receptacle (0.54 m body diameter, 0.76 m body height, 0.98 m total height): clean 6 cm recessed plinth foot ring, 28 crisp vertical steel flat-bar ribs wrapping a dark recessed ribbed HDPE inner liner drum, distinct lower & upper horizontal steel bands, sculpted tapered/domed rain bonnet hood (Z=0.76-0.98 m) with dual deep dark recessed side-pitch disposal openings, and subtle blue-green wrap badge.",
        "parameters": {"outer_diameter_m": 0.54, "hood_diameter_m": 0.548, "body_height_m": 0.76, "total_height_m": 0.98, "bar_count": 28},
        "slots": [
            {"name": "BinTavernGreen", "rgba": [0.020, 0.044, 0.028, 1.0], "roughness": 0.44, "metallic": 0.52},
            {"name": "BinLinerBlack", "rgba": [0.018, 0.019, 0.021, 1.0], "roughness": 0.68, "metallic": 0.06},
            {"name": "BinRecycleBadge", "rgba": [0.035, 0.21, 0.36, 1.0], "roughness": 0.38, "metallic": 0.14},
        ],
    },
    "prop_usc_dual_bin": {
        "title": "USC Victor Stanley NSDC-36 Paired Tavern-Green Cylindrical Vertical-Bar Rain-Bonnet Bins",
        "asset_name": "SM_USCDualBin",
        "builder": build_usc_dual_bin,
        "tri_range": (5000, 18000),
        "evidence": "Verified from bin_and_bench_closeup.jpg, gsv1_bins_and_lawn.jpg, and lawn_west_bins.jpg.",
        "photos": ["bin_and_bench_closeup.jpg", "gsv1_bins_and_lawn.jpg", "lawn_west_bins.jpg"],
        "notes": "Paired side-by-side slender official USC Victor Stanley NSDC-36 Tavern-Green cylindrical vertical-bar bins centered at Y=-0.35 m and Y=+0.35 m (0.70 m center-to-center, 0.16 m air gap between 0.54 m bodies, 0.98 m tall, compact 1.25 m x 0.55 m footprint): 28 crisp vertical steel bars per cylinder, recessed matte-black ribbed HDPE inner liners, sculpted tapered/domed rain bonnet hoods with deep dark recessed side-pitch disposal openings, and blue-green recycling wrap placard on the left cylinder.",
        "parameters": {"cylinder_diameter_m": 0.54, "hood_diameter_m": 0.548, "body_height_m": 0.76, "total_height_m": 0.98, "center_y_m": [-0.35, 0.35], "center_to_center_m": 0.70, "air_gap_m": 0.16, "bar_count_per_bin": 28},
        "slots": [
            {"name": "BinTavernGreen", "rgba": [0.020, 0.044, 0.028, 1.0], "roughness": 0.44, "metallic": 0.52},
            {"name": "BinLinerBlack", "rgba": [0.018, 0.019, 0.021, 1.0], "roughness": 0.68, "metallic": 0.06},
            {"name": "BinRecycleBadge", "rgba": [0.035, 0.21, 0.36, 1.0], "roughness": 0.38, "metallic": 0.14},
        ],
    },
    "prop_usc_cast_bollard": {
        "title": "USC Fluted Dark-Bronze Cast-Iron Campus Bollard",
        "asset_name": "SM_USCCastBollard",
        "builder": build_usc_cast_bollard,
        "tri_range": (800, 2000),
        "evidence": "Verified from equad_hedco_graduates_01.jpg foreground campus walkway (plaza_layout.md §3.6).",
        "photos": ["equad_hedco_graduates_01.jpg"],
        "notes": "0.92 m classic USC dark-bronze fluted cast-iron bollard with tiered 0.28 m circular molded base, 12-flute tapered shaft, banded bronze neck ring, and domed acorn finial cap.",
        "parameters": {"height_m": 0.92, "base_diameter_m": 0.28, "flute_count": 12},
        "slots": [
            {"name": "BollardCastIron", "rgba": [0.068, 0.058, 0.050, 1.0], "roughness": 0.40, "metallic": 0.60},
            {"name": "BollardBronzeBand", "rgba": [0.135, 0.108, 0.080, 1.0], "roughness": 0.35, "metallic": 0.72},
        ],
    },
    "prop_socal_pine_tall": {
        "title": "Southern California Tall Canary Island / Aleppo Pine (23.5 m Skyline Tree)",
        "asset_name": "SM_SoCalPineTall",
        "builder": build_socal_pine_tall,
        "tri_range": (12000, 24000),
        "evidence": "Verified from equad_overview_01.jpg, equad_overview_03.jpg, equad_plaza_planters_01.jpg, and equad_dusk_plaza_01.jpg (plaza_layout.md §3.5).",
        "photos": ["equad_overview_01.jpg", "equad_overview_03.jpg", "equad_plaza_planters_01.jpg", "equad_dusk_plaza_01.jpg"],
        "notes": "23.5 m tall Southern California Canary Island / Aleppo Pine with sinuous reddish-brown fissured bark trunk (DBH 0.62 m), bare lower trunk 0-10.5 m with subtle pruned branch stubs, multi-tiered ascending upper boughs, and feathery multi-sprig 3D Mediterranean pine needle rosettes with open sky gaps.",
        "parameters": {"target_height_m": 23.5, "crown_radius_m": 4.8, "clear_trunk_m": 10.5, "dbh_m": 0.62},
        "slots": [
            {"name": "PineBark", "rgba": [0.145, 0.072, 0.042, 1.0], "roughness": 0.88, "metallic": 0.0},
            {"name": "PineFoliage", "rgba": [0.045, 0.112, 0.036, 1.0], "roughness": 0.58, "metallic": 0.0},
            {"name": "PineCrownFoliage", "rgba": [0.072, 0.148, 0.048, 1.0], "roughness": 0.54, "metallic": 0.0},
        ],
    },
    "prop_socal_fan_palm": {
        "title": "Southern California Mexican Fan Palm (Washingtonia robusta, 18.5 m)",
        "asset_name": "SM_SoCalFanPalm",
        "builder": build_socal_fan_palm,
        "tri_range": (8000, 16000),
        "evidence": "Verified from plaza_layout.md §3.5 and LA / USC campus Washingtonia robusta proportions.",
        "photos": ["equad_overview_01.jpg", "equad_olin_east_01.jpg"],
        "notes": "18.5 m slender curved Mexican Fan Palm (Washingtonia robusta) with ringed grey-brown trunk (0.42 m base tapering to 0.24 m), shaggy golden-tan dried frond petticoat collar (15.1-16.6 m, PalmThatch), and 28 radiating arched petioles with pleated 11-finger costapalmate fan fronds (PalmFoliage).",
        "parameters": {"target_height_m": 18.5, "trunk_height_m": 16.65, "frond_count": 28},
        "slots": [
            {"name": "PalmTrunk", "rgba": [0.165, 0.138, 0.108, 1.0], "roughness": 0.88, "metallic": 0.0},
            {"name": "PalmThatch", "rgba": [0.26, 0.185, 0.095, 1.0], "roughness": 0.90, "metallic": 0.0},
            {"name": "PalmFoliage", "rgba": [0.088, 0.182, 0.052, 1.0], "roughness": 0.48, "metallic": 0.0},
        ],
    },
}


def build_asset(asset_id):
    spec = ASSET_SPECS[asset_id]
    asset_dir = REPO / "Art/Source/street" / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    blend_path = asset_dir / f"{asset_id}.blend"
    manifest_path = asset_dir / "asset.json"
    content_path = f"/Game/USC/Assets/street/{asset_id}"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    coll_name = f"EXPORT_{asset_id}"
    coll = bpy.data.collections.new(coll_name)
    scene.collection.children.link(coll)

    materials = [make_material(s) for s in spec["slots"]]
    mb = MeshBuilder()
    spec["builder"](mb)
    obj = mb.to_object(spec["asset_name"], coll, materials)
    bpy.context.view_layer.update()

    stats = finalize_and_audit(obj, len(materials), spec["tri_range"])

    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

    slot_entries = []
    for idx, s in enumerate(spec["slots"]):
        slot_entries.append({
            "slot": idx,
            "name": s["name"],
            "ue_material": f"{content_path}/{s['name']}",
            "rgba": s["rgba"],
            "roughness": s["roughness"],
            "metallic": s["metallic"],
        })

    manifest = {
        "asset_id": asset_id,
        "kind": "street",
        "title": spec["title"],
        "status": "wip",
        "source": {
            "blend_file": f"{asset_id}.blend",
            "collection": coll_name,
            "generator": "Tools/blender/make_equad_furniture_and_trees.py",
            "parameters": spec["parameters"],
            "mesh_statistics": {
                "vertices": stats["vertices"],
                "triangles": stats["triangles"],
                "triangles_per_slot": {
                    s["name"]: stats["per_slot"][i] for i, s in enumerate(spec["slots"])
                },
            },
        },
        "provenance": [
            {
                "type": "photo",
                "source": "Data/City/raw/research/equad_2026-11/plaza_layout.md (" + ", ".join(spec["photos"]) + ")",
                "license": "USC Viterbi Public Press / Verified Plaza Photo Reference",
                "date": "2026-12-02",
                "notes": spec["notes"],
            }
        ],
        "dimensions_m": {
            "east": stats["dimensions_m"][0],
            "north": stats["dimensions_m"][1],
            "up": stats["dimensions_m"][2],
            "basis": "photo",
            "evidence": spec["evidence"],
        },
        "origin": {
            "rule": "bottom_center_ground",
            "notes": "Origin centered in XY at Z = 0.000 m; +X is front.",
        },
        "front_axis": "+X",
        "material_slots": slot_entries,
        "export": {
            "format": "FBX",
            "preset": "static_mesh_meters",
            "file": f"Art/Exports/street/{asset_id}/{asset_id}.fbx",
            "lod": "LOD0",
            "collision": "none",
        },
        "ue": {
            "content_path": content_path,
            "asset_name": spec["asset_name"],
            "nanite": True,
            "split_translucency": [],
        },
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"BUILT {asset_id} ({spec['asset_name']}): "
        f"verts={stats['vertices']} tris={stats['triangles']} "
        f"dims={stats['dimensions_m']} z_min={stats['z_min']} "
        f"slots={[s['name'] for s in spec['slots']]}",
        flush=True,
    )
    return stats


# ---------------------------------------------------------------------------
# Cycles Verification Contact Sheet Renderer (32 samples + denoiser)
# ---------------------------------------------------------------------------
def add_scale_mannequin(collection, pos):
    """Simple 1.70 m matte clay human silhouette for unambiguous scale verification."""
    mb = MeshBuilder()
    mat = make_material({"name": "ScaleClay", "rgba": [0.42, 0.40, 0.38, 1.0], "roughness": 0.85, "metallic": 0.0})
    add_lathe(mb, "Mannequin", [(0.0, 0.11), (0.82, 0.13), (0.95, 0.15), (1.36, 0.18), (1.44, 0.065), (1.50, 0.06), (1.58, 0.105), (1.68, 0.08), (1.70, 0.02)], 0, sides=12)
    obj = mb.to_object("Scale_170cm", collection, [mat])
    obj.location = Vector(pos)
    return obj


def render_tile(asset_id, out_png, view_dir, res, show_mannequin=False, mannequin_pos=None, zoom_z_frac=None):
    spec = ASSET_SPECS[asset_id]
    blend_path = REPO / "Art/Source/street" / asset_id / f"{asset_id}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    obj = bpy.data.objects[spec["asset_name"]]

    objs = [obj]
    if show_mannequin and mannequin_pos is not None:
        objs.append(add_scale_mannequin(scene.collection, mannequin_pos))

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    if zoom_z_frac is not None:
        z_lo, z_hi = zoom_z_frac
        zmin = min(p.z for p in pts)
        zmax = max(p.z for p in pts)
        z0 = zmin + (zmax - zmin) * z_lo
        z1 = zmin + (zmax - zmin) * z_hi
        pts = [p for p in pts if z0 <= p.z <= z1] or pts

    direction = Vector(view_dir).normalized()
    rot = (-direction).to_track_quat("-Z", "Y")
    right = rot @ Vector((1, 0, 0))
    up = rot @ Vector((0, 1, 0))
    hs = [p.dot(right) for p in pts]
    vs = [p.dot(up) for p in pts]
    ds = [p.dot(direction) for p in pts]
    aim = right * (0.5 * (min(hs) + max(hs))) + up * (0.5 * (min(vs) + max(vs))) + direction * (0.5 * (min(ds) + max(ds)))

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    span_w = max(hs) - min(hs)
    span_h = max(vs) - min(vs)
    cam_data.type = "PERSP"
    cam_data.lens = 58.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    aspect = res[0] / res[1]
    # Fit bounding projection comfortably with 18% margin
    fov_h = 2.0 * math.atan(cam_data.sensor_width / (2.0 * cam_data.lens))
    fov_v = 2.0 * math.atan((cam_data.sensor_width / aspect) / (2.0 * cam_data.lens))
    dist_w = (span_w * 0.62) / math.tan(fov_h * 0.5)
    dist_h = (span_h * 0.60) / math.tan(fov_v * 0.5)
    dist = max(dist_w, dist_h, 1.2) + (max(ds) - min(ds)) * 0.55

    cam_obj.location = aim + direction * dist
    cam_obj.rotation_euler = rot.to_euler()
    scene.camera = cam_obj

    # Subtle neutral warm studio floor pad
    bpy.ops.mesh.primitive_plane_add(size=max(30.0, span_w * 8.0), location=(0, 0, -0.002))
    floor = bpy.context.object
    floor.data.materials.append(make_material({"name": "StudioFloor", "rgba": [0.46, 0.44, 0.41, 1.0], "roughness": 0.92, "metallic": 0.0}))

    # Clean California daylight studio sky + warm raking key sun + cool sky fill
    world = bpy.data.worlds.new("SoCalStudio")
    if not world.use_nodes:
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = world.node_tree.nodes.new("ShaderNodeBackground")
        wout = next((n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None)
        if wout is None:
            wout = world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs["Background"], wout.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.68, 0.79, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.75
    scene.world = world

    sun_data = bpy.data.lights.new("SoCalSun", "SUN")
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.95, 0.87)
    sun_data.angle = math.radians(4.0)
    sun_obj = bpy.data.objects.new("SoCalSun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Vector((-0.55, 0.62, -0.82)).to_track_quat("-Z", "Y").to_euler()

    # Soft cool rim/fill light so dark cast iron & woven chairs show crisp form!
    rim_data = bpy.data.lights.new("RimFill", "SUN")
    rim_data.energy = 1.15
    rim_data.color = (0.80, 0.88, 1.0)
    rim_data.angle = math.radians(28.0)
    rim_obj = bpy.data.objects.new("RimFill", rim_data)
    scene.collection.objects.link(rim_obj)
    rim_obj.rotation_euler = Vector((0.75, -0.45, -0.55)).to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    out_png.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def stitch_contact_sheet(tiles, cols, rows, out_path):
    """Compose pre-rendered PNG tiles into a single crisp contact sheet using Blender's Image API."""
    loaded = [bpy.data.images.load(str(p)) for p in tiles]
    tw, th = loaded[0].size[0], loaded[0].size[1]
    pad = 12
    W = cols * tw + (cols + 1) * pad
    H = rows * th + (rows + 1) * pad

    # Dark neutral studio slate background
    buf = [0.10, 0.11, 0.13, 1.0] * (W * H)
    for idx, img in enumerate(loaded):
        r = idx // cols
        c = idx % cols
        # Top row has highest Y in Blender image coordinates (bottom-left origin)
        x0 = pad + c * (tw + pad)
        y0 = pad + (rows - 1 - r) * (th + pad)
        src = list(img.pixels[:])
        for row_y in range(th):
            dst_off = ((y0 + row_y) * W + x0) * 4
            src_off = (row_y * tw) * 4
            buf[dst_off : dst_off + tw * 4] = src[src_off : src_off + tw * 4]

    sheet = bpy.data.images.new("ContactSheet", width=W, height=H, alpha=True)
    sheet.pixels.foreach_set(buf)
    sheet.filepath_raw = str(out_path)
    sheet.file_format = "PNG"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save()
    for img in loaded:
        bpy.data.images.remove(img)
    bpy.data.images.remove(sheet)
    print(f"CONTACT SHEET SAVED: {out_path} ({W}x{H})", flush=True)


def render_sheets(out_dir: Path):
    out_dir = out_dir.resolve()
    tile_dir = out_dir / "_tiles"
    tile_dir.mkdir(parents=True, exist_ok=True)

    # Sheet 1: 8 Street Furniture Props (4 x 2 grid, each tile 560x560 -> 2300x1156 sheet)
    furniture_shots = [
        ("prop_usc_umbrella_set", (1.0, -0.78, 0.34), False, None),
        ("prop_usc_acorn_lamp", (1.0, -0.55, 0.12), True, (-0.30, -0.58, 0.0)),
        ("prop_usc_acorn_lamp_banner", (1.0, -0.40, 0.14), True, (-0.25, -0.52, 0.0)),
        ("prop_usc_bollard_lamp", (1.0, -0.60, 0.16), True, (-0.28, -0.56, 0.0)),
        ("prop_usc_bowl_planter", (1.0, -0.70, 0.45), False, None),
        ("prop_usc_slat_bench", (1.0, -0.65, 0.36), False, None),
        ("prop_usc_dual_bin", (1.0, -0.62, 0.36), False, None),
        ("prop_usc_cast_bollard", (1.0, -0.60, 0.28), False, None),
    ]
    furn_tiles = []
    for aid, vdir, show_m, mpos in furniture_shots:
        tp = tile_dir / f"{aid}.png"
        render_tile(aid, tp, vdir, (560, 560), show_mannequin=show_m, mannequin_pos=mpos)
        furn_tiles.append(tp)
    stitch_contact_sheet(furn_tiles, 4, 2, out_dir / "phase5b_furniture.png")

    # Sheet 2: 2 SoCal Trees (Full Height + Upper Crown Detail: 2 x 2 grid, 640x720 tiles -> 1316x1476 sheet)
    tree_shots = [
        ("prop_socal_pine_tall", "pine_full.png", (1.0, -0.75, 0.14), True, (-2.6, 0.0, 0.0), None),
        ("prop_socal_fan_palm", "palm_full.png", (1.0, -0.72, 0.14), True, (-1.8, 0.0, 0.0), None),
        ("prop_socal_pine_tall", "pine_crown.png", (0.85, 0.90, 0.24), False, None, (0.44, 1.0)),
        ("prop_socal_fan_palm", "palm_crown.png", (0.90, 0.78, 0.22), False, None, (0.76, 1.0)),
    ]
    tree_tiles = []
    for aid, fname, vdir, show_m, mpos, zfrac in tree_shots:
        tp = tile_dir / fname
        render_tile(aid, tp, vdir, (640, 720), show_mannequin=show_m, mannequin_pos=mpos, zoom_z_frac=zfrac)
        tree_tiles.append(tp)
    stitch_contact_sheet(tree_tiles, 2, 2, out_dir / "phase5b_socal_trees.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Build all 10 Phase 5B assets.")
    parser.add_argument("--asset", type=str, default=None, help="Build one asset by asset_id.")
    parser.add_argument("--render-sheets", type=Path, default=None, help="Render Cycles contact sheets to folder.")
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    if args.all:
        for aid in ASSET_SPECS:
            build_asset(aid)
    elif args.asset:
        build_asset(args.asset)

    if args.render_sheets is not None:
        render_sheets(args.render_sheets)


if __name__ == "__main__":
    main()
