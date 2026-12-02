"""Procedural Blender 5.3 generator for USC Viterbi eQuad Phase 5 V2 Plaza Props.

Generates 4 photo-verified Epstein Family Engineering Plaza assets under
Art/Source/street/<asset_id>/:
  1. prop_usc_lounge_chair_pair - Pair of wide-arm dark-espresso woven club armchairs
                                  with caramel-tan cushions flanking a low wood-slat table
  2. prop_usc_lounge_sofa       - 3-seat dark-espresso woven outdoor lounge sofa with
                                  caramel-tan cushions + matching rectangular coffee table
  3. prop_usc_patio_bar         - 6.00 m NW Terrace cast-in-place light-grey concrete bar
                                  counter wall + 5 dark aluminum & woven-back high bar stools
  4. prop_equad_linear_planter  - 7.80 x 2.30 x 0.48 m cantilevered precast concrete
                                  seat-wall linear planter with open center mulch bed &
                                  end-clustered ornamental flax/grass tufts

Usage (from repository root, offline Blender 5.3):
  blender --background --python Tools/blender/make_equad_plaza_v2_props.py -- --all
  blender --background --python Tools/blender/make_equad_plaza_v2_props.py -- --asset prop_usc_patio_bar
  blender --background --python Tools/blender/make_equad_plaza_v2_props.py -- --render-sheet <path.png>
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[2]
TAU = math.tau


# ---------------------------------------------------------------------------
# Material & Mesh Builder Utilities
# ---------------------------------------------------------------------------
def make_material(slot_spec: dict) -> bpy.types.Material:
    """Create a Principled BSDF material matching the manifest PBR parameters."""
    name = slot_spec["name"]
    rgba = tuple(slot_spec["rgba"])
    roughness = float(slot_spec.get("roughness", 0.65))
    metallic = float(slot_spec.get("metallic", 0.0))

    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = rgba
    if not getattr(mat, "node_tree", None):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


class MeshBuilder:
    """Accumulates cleanly validated closed 3D solids into one StaticMesh (+X front, +Z up)."""

    def __init__(self):
        self.bm = bmesh.new()
        self.smooth_layer = self.bm.faces.layers.int.new("use_smooth")

    def _finish_sub(
        self,
        sub: bmesh.types.BMesh,
        mat_idx: int,
        smooth: bool | list[bool],
        recalc_normals: bool = True,
        xform: Matrix | None = None,
    ):
        if xform is not None:
            bmesh.ops.transform(sub, matrix=xform, verts=sub.verts)
        if recalc_normals:
            bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        vmap = {v: self.bm.verts.new(v.co) for v in sub.verts}
        for idx, f in enumerate(sub.faces):
            verts = [vmap[v] for v in f.verts]
            try:
                nf = self.bm.faces.new(verts)
            except ValueError:
                continue
            nf.material_index = mat_idx
            sm_val = smooth[idx] if isinstance(smooth, list) else smooth
            nf[self.smooth_layer] = 1 if sm_val else 0
        sub.free()

    def add_box(
        self,
        cx: float,
        cy: float,
        cz: float,
        sx: float,
        sy: float,
        sz: float,
        mat_idx: int,
        bevel: float = 0.0,
        bevel_segs: int = 1,
        smooth: bool = False,
        xform: Matrix | None = None,
    ):
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        bmesh.ops.scale(sub, vec=(sx, sy, sz), verts=sub.verts)
        if bevel > 1e-5:
            b = min(bevel, min(sx, sy, sz) * 0.35)
            bmesh.ops.bevel(
                sub,
                geom=list(sub.edges),
                offset=b,
                segments=bevel_segs,
                affect="EDGES",
                clamp_overlap=True,
            )
        bmesh.ops.translate(sub, vec=(cx, cy, cz), verts=sub.verts)
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True, xform=xform)

    def add_box_bounds(
        self,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z0: float,
        z1: float,
        mat_idx: int,
        bevel: float = 0.0,
        bevel_segs: int = 1,
        smooth: bool = False,
        xform: Matrix | None = None,
    ):
        self.add_box(
            0.5 * (x0 + x1),
            0.5 * (y0 + y1),
            0.5 * (z0 + z1),
            x1 - x0,
            y1 - y0,
            z1 - z0,
            mat_idx,
            bevel=bevel,
            bevel_segs=bevel_segs,
            smooth=smooth,
            xform=xform,
        )

    def add_hollow_frame(
        self,
        ox0: float,
        ox1: float,
        oy0: float,
        oy1: float,
        ix0: float,
        ix1: float,
        iy0: float,
        iy1: float,
        z0: float,
        z1: float,
        mat_idx: int,
        bevel: float = 0.0,
        bevel_segs: int = 1,
    ):
        """Build a clean mitered watertight hollow rectangular frame."""
        outer = [(ox0, oy0), (ox1, oy0), (ox1, oy1), (ox0, oy1)]
        inner = [(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)]
        sub = bmesh.new()
        b_out = [sub.verts.new((x, y, z0)) for x, y in outer]
        t_out = [sub.verts.new((x, y, z1)) for x, y in outer]
        b_in = [sub.verts.new((x, y, z0)) for x, y in inner]
        t_in = [sub.verts.new((x, y, z1)) for x, y in inner]
        for i in range(4):
            j = (i + 1) % 4
            sub.faces.new([b_out[i], b_out[j], t_out[j], t_out[i]])
            sub.faces.new([b_in[j], b_in[i], t_in[i], t_in[j]])
            sub.faces.new([t_out[i], t_out[j], t_in[j], t_in[i]])
            sub.faces.new([b_out[j], b_out[i], b_in[i], b_in[j]])
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        if bevel > 1e-5:
            top_edges = [e for e in sub.edges if all(v.co.z > z1 - 1e-4 for v in e.verts)]
            vert_edges = [e for e in sub.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.01]
            bmesh.ops.bevel(
                sub,
                geom=list(set(top_edges + vert_edges)),
                offset=min(bevel, (z1 - z0) * 0.30),
                segments=bevel_segs,
                affect="EDGES",
                clamp_overlap=True,
            )
        self._finish_sub(sub, mat_idx, smooth=False, recalc_normals=True)

    def add_loft(
        self,
        rings_xyz,
        mat_idx: int,
        smooth: bool = True,
        cap_start: bool = True,
        cap_end: bool = True,
        closed_ring: bool = True,
        xform: Matrix | None = None,
    ):
        sub = bmesh.new()
        bm_rings = [[sub.verts.new(p) for p in ring] for ring in rings_xyz]
        n = len(bm_rings[0])
        if cap_start and closed_ring and n >= 3:
            sub.faces.new(list(reversed(bm_rings[0])))
        for r in range(len(bm_rings) - 1):
            r0, r1 = bm_rings[r], bm_rings[r + 1]
            count = n if closed_ring else n - 1
            for i in range(count):
                j = (i + 1) % n
                sub.faces.new([r0[i], r0[j], r1[j], r1[i]])
        if cap_end and closed_ring and n >= 3:
            sub.faces.new(bm_rings[-1])
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True, xform=xform)

    def add_tube(
        self,
        stations,
        sides: int,
        mat_idx: int,
        smooth: bool = True,
        cap_start: bool = True,
        cap_end: bool = True,
        oval_aspect: float = 1.0,
        ref_up=None,
        xform: Matrix | None = None,
        closed_loop: bool = False,
    ):
        """Parallel-transport swept tube along stations = [(x, y, z, radius), ...]."""
        centers = [Vector(s[:3]) for s in stations]
        radii = [s[3] for s in stations]
        n_st = len(centers)
        prev_u = Vector(ref_up) if ref_up is not None else Vector((0.0, 0.0, 1.0))
        rings = []
        for i, c in enumerate(centers):
            if closed_loop:
                tang = (centers[(i + 1) % n_st] - centers[(i - 1) % n_st]).normalized()
            elif i == 0:
                tang = (centers[1] - centers[0]).normalized()
            elif i == n_st - 1:
                tang = (centers[-1] - centers[-2]).normalized()
            else:
                tang = (centers[i + 1] - centers[i - 1]).normalized()
            u = prev_u - tang * prev_u.dot(tang)
            if u.length < 1e-4:
                u = tang.orthogonal()
            u.normalize()
            v = tang.cross(u).normalized()
            prev_u = u
            r = radii[i]
            ring = []
            for j in range(sides):
                ang = TAU * j / sides
                p = c + (math.cos(ang) * r) * u + (math.sin(ang) * r * oval_aspect) * v
                ring.append((p.x, p.y, p.z))
            rings.append(ring)

        if closed_loop:
            sub = bmesh.new()
            bm_rings = [[sub.verts.new(p) for p in ring] for ring in rings]
            for r in range(n_st):
                r0 = bm_rings[r]
                r1 = bm_rings[(r + 1) % n_st]
                for i in range(sides):
                    j = (i + 1) % sides
                    sub.faces.new([r0[i], r0[j], r1[j], r1[i]])
            self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True, xform=xform)
        else:
            self.add_loft(rings, mat_idx, smooth=smooth, cap_start=cap_start, cap_end=cap_end, xform=xform)

    def add_thick_grid(
        self,
        grid,
        thickness: float,
        mat_idx: int,
        smooth: bool = True,
        xform: Matrix | None = None,
    ):
        """Build a watertight double-sided solid sheet from an R x C grid of 3D points."""
        rows = len(grid)
        cols = len(grid[0])
        pts = [[Vector(grid[r][c]) for c in range(cols)] for r in range(rows)]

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
        sub = bmesh.new()
        top_v = [[sub.verts.new(pts[r][c] + norms[r][c] * half) for c in range(cols)] for r in range(rows)]
        bot_v = [[sub.verts.new(pts[r][c] - norms[r][c] * half) for c in range(cols)] for r in range(rows)]

        sm_flags = []
        for r in range(rows - 1):
            for c in range(cols - 1):
                sub.faces.new([top_v[r][c], top_v[r][c + 1], top_v[r + 1][c + 1], top_v[r + 1][c]])
                sm_flags.append(smooth)
                sub.faces.new([bot_v[r][c], bot_v[r + 1][c], bot_v[r + 1][c + 1], bot_v[r][c + 1]])
                sm_flags.append(smooth)

        for c in range(cols - 1):
            sub.faces.new([top_v[0][c], bot_v[0][c], bot_v[0][c + 1], top_v[0][c + 1]])
            sm_flags.append(False)
            sub.faces.new([top_v[rows - 1][c + 1], bot_v[rows - 1][c + 1], bot_v[rows - 1][c], top_v[rows - 1][c]])
            sm_flags.append(False)
        for r in range(rows - 1):
            sub.faces.new([top_v[r + 1][0], bot_v[r + 1][0], bot_v[r][0], top_v[r][0]])
            sm_flags.append(False)
            sub.faces.new([top_v[r][cols - 1], bot_v[r][cols - 1], bot_v[r + 1][cols - 1], top_v[r + 1][cols - 1]])
            sm_flags.append(False)

        self._finish_sub(sub, mat_idx, smooth=sm_flags, recalc_normals=True, xform=xform)

    def add_plush_cushion(
        self,
        size: tuple[float, float, float],
        mat_idx: int,
        nx: int = 8,
        ny: int = 8,
        nz: int = 4,
        px: float = 7.5,
        py: float = 7.5,
        pz: float = 4.2,
        top_crown: float = 0.016,
        front_puff: float = 0.0,
        add_welt: bool = True,
        welt_radius: float = 0.0055,
        xform: Matrix | None = None,
    ):
        """Build a clean manifold quad-topology superellipsoid upholstered outdoor cushion.

        Centered at local origin before xform; guaranteed watertight with smooth pillowed dome
        and optional subtle perimeter piping/welt seam.
        """
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5

        def make_axis_coords(n: int) -> list[float]:
            # Non-uniform spacing clusters loops cleanly near beveled edges
            out = []
            for i in range(n + 1):
                t = (2.0 * i / n) - 1.0  # -1..1
                # Gentle sin-clustering toward edges
                u = math.sin(0.5 * math.pi * t)
                out.append(u)
            return out

        ux = make_axis_coords(nx)
        uy = make_axis_coords(ny)
        uz = make_axis_coords(nz)

        def map_pt(u: float, v: float, w: float) -> Vector:
            au, av, aw = abs(u), abs(v), abs(w)
            # Solve (s*au)^px + (s*av)^py + (s*aw)^pz = 1 via fast bisection
            lo, hi = 0.0, 1.0
            for _ in range(18):
                mid = 0.5 * (lo + hi)
                val = (mid * au) ** px + (mid * av) ** py + (mid * aw) ** pz
                if val < 1.0:
                    lo = mid
                else:
                    hi = mid
            s = 0.5 * (lo + hi)
            x = s * u * hx
            y = s * v * hy
            z = s * w * hz
            # Plush pillow crown bulge on top (+Z) and/or front (+X)
            if top_crown > 0.0 and w > 0.0:
                dome = max(0.0, (1.0 - u * u) * (1.0 - v * v)) * (w ** 1.5)
                z += top_crown * dome
            if front_puff > 0.0 and u > 0.0:
                dome_f = max(0.0, (1.0 - v * v) * (1.0 - w * w)) * (u ** 1.4)
                x += front_puff * dome_f
            return Vector((x, y, z))

        sub = bmesh.new()
        vdict: dict[tuple[int, int, int], bmesh.types.BMVert] = {}

        def get_v(ix: int, iy: int, iz: int):
            key = (ix, iy, iz)
            v = vdict.get(key)
            if v is None:
                v = sub.verts.new(map_pt(ux[ix], uy[iy], uz[iz]))
                vdict[key] = v
            return v

        # 6 boundary faces of the lattice (all strictly shared edges -> watertight manifold)
        # +Z top (iz = nz) & -Z bottom (iz = 0)
        for ix in range(nx):
            for iy in range(ny):
                sub.faces.new([get_v(ix, iy, nz), get_v(ix + 1, iy, nz), get_v(ix + 1, iy + 1, nz), get_v(ix, iy + 1, nz)])
                sub.faces.new([get_v(ix, iy, 0), get_v(ix, iy + 1, 0), get_v(ix + 1, iy + 1, 0), get_v(ix + 1, iy, 0)])
        # +X front (ix = nx) & -X back (ix = 0)
        for iy in range(ny):
            for iz in range(nz):
                sub.faces.new([get_v(nx, iy, iz), get_v(nx, iy + 1, iz), get_v(nx, iy + 1, iz + 1), get_v(nx, iy, iz + 1)])
                sub.faces.new([get_v(0, iy, iz), get_v(0, iy, iz + 1), get_v(0, iy + 1, iz + 1), get_v(0, iy + 1, iz)])
        # +Y right (iy = ny) & -Y left (iy = 0)
        for ix in range(nx):
            for iz in range(nz):
                sub.faces.new([get_v(ix, ny, iz), get_v(ix, ny, iz + 1), get_v(ix + 1, ny, iz + 1), get_v(ix + 1, ny, iz)])
                sub.faces.new([get_v(ix, 0, iz), get_v(ix + 1, 0, iz), get_v(ix + 1, 0, iz + 1), get_v(ix, 0, iz + 1)])

        self._finish_sub(sub, mat_idx, smooth=True, recalc_normals=True, xform=xform)

        if add_welt:
            # Subtle continuous stitched piping bead tracing the main cushion face shoulder
            # For seat cushions (thin along Z): trace top (+Z) perimeter; for upright back cushions (thin along X): trace front (+X) perimeter!
            n_loop = 28
            stations = []
            if size[2] <= size[0]:
                # Seat cushion: horizontal loop near top shoulder
                w_seam = 0.78
                for k in range(n_loop):
                    ang = TAU * k / n_loop
                    cu, cv = math.cos(ang), math.sin(ang)
                    m = max(abs(cu), abs(cv), 1e-6)
                    p = map_pt(cu / m, cv / m, w_seam)
                    stations.append((p.x, p.y, p.z, welt_radius))
                ref_u = (0.0, 0.0, 1.0)
            else:
                # Back cushion: vertical loop near front (+X) shoulder
                u_seam = 0.74
                for k in range(n_loop):
                    ang = TAU * k / n_loop
                    cv, cw = math.cos(ang), math.sin(ang)
                    m = max(abs(cv), abs(cw), 1e-6)
                    p = map_pt(u_seam, cv / m, cw / m)
                    stations.append((p.x, p.y, p.z, welt_radius))
                ref_u = (1.0, 0.0, 0.0)
            self.add_tube(
                stations,
                sides=5,
                mat_idx=mat_idx,
                smooth=True,
                ref_up=ref_u,
                xform=xform,
                closed_loop=True,
            )


# ---------------------------------------------------------------------------
# UV0 World-Metre Projection, Outward Normal Check & Quality Audit
# ---------------------------------------------------------------------------
def apply_world_metre_uv(mesh: bpy.types.Mesh):
    """Author clean world-metre UV0 (1.0 UV unit = 1.0 m) on all polygons."""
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


def build_and_audit_object(
    mb: MeshBuilder,
    name: str,
    collection: bpy.types.Collection,
    materials: list[bpy.types.Material],
    tri_budget: tuple[int, int],
) -> tuple[bpy.types.Object, dict]:
    """Finalize bmesh into a validated Blender Object and run full geometric QA checks."""
    bm = mb.bm
    z_min_raw = min(v.co.z for v in bm.verts)
    if abs(z_min_raw) > 1e-6:
        for v in bm.verts:
            v.co.z -= z_min_raw
    else:
        for v in bm.verts:
            if abs(v.co.z) < 1e-6:
                v.co.z = 0.0

    # Check zero coplanar overlapping faces (centroid within 1 mm + parallel/anti-parallel normal)
    bm.normal_update()
    seen_planes = set()
    coplanar_count = 0
    for f in bm.faces:
        if f.calc_area() < 1e-9:
            continue
        c = f.calc_center_median()
        n = f.normal
        # Canonicalize normal sign as a vector (so +n and -n match, while orthogonal (0,+0.7,+0.7) vs (0,-0.7,+0.7) do NOT)
        nx_c, ny_c, nz_c = n.x, n.y, n.z
        if nx_c < -1e-4 or (abs(nx_c) <= 1e-4 and ny_c < -1e-4) or (abs(nx_c) <= 1e-4 and abs(ny_c) <= 1e-4 and nz_c < 0.0):
            nx_c, ny_c, nz_c = -nx_c, -ny_c, -nz_c
        pkey = (
            round(c.x * 1000),
            round(c.y * 1000),
            round(c.z * 1000),
            round(nx_c * 20),
            round(ny_c * 20),
            round(nz_c * 20),
        )
        if pkey in seen_planes:
            coplanar_count += 1
        seen_planes.add(pkey)

    smooth_flags = [bool(f[mb.smooth_layer]) for f in bm.faces]
    mat_indices = [f.material_index for f in bm.faces]

    data = bpy.data.meshes.new(name)
    bm.to_mesh(data)
    bm.free()

    for mat in materials:
        data.materials.append(mat)
    for poly, m_idx, sm in zip(data.polygons, mat_indices, smooth_flags):
        poly.material_index = m_idx
        poly.use_smooth = sm

    data.update()
    if data.validate(verbose=True):
        raise RuntimeError(f"{name}: mesh.validate() failed (repaired invalid geometry)!")
    if coplanar_count > 0:
        raise RuntimeError(f"{name}: detected {coplanar_count} overlapping coplanar faces!")

    apply_world_metre_uv(data)
    data.update()
    data.calc_loop_triangles()

    tri_count = len(data.loop_triangles)
    vert_count = len(data.vertices)
    used_slots = {p.material_index for p in data.polygons}
    expected_slots = set(range(len(materials)))
    if used_slots != expected_slots:
        missing = [materials[i].name for i in sorted(expected_slots - used_slots)]
        raise RuntimeError(f"{name}: unused material slots: {missing}")

    z_min = min(v.co.z for v in data.vertices)
    z_max = max(v.co.z for v in data.vertices)
    if abs(z_min) > 1e-5:
        raise RuntimeError(f"{name}: Z_min = {z_min:.6f} != 0.000")

    lo, hi = tri_budget
    if not (lo <= tri_count <= hi):
        raise RuntimeError(f"{name}: triangle count {tri_count} outside target [{lo}, {hi}]")

    tris_per_slot = [0] * len(materials)
    for tri in data.loop_triangles:
        tris_per_slot[tri.material_index] += 1

    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    bpy.context.view_layer.update()

    dims = [round(float(d), 4) for d in obj.dimensions]
    stats = {
        "vertices": vert_count,
        "triangles": tri_count,
        "per_slot": tris_per_slot,
        "dimensions_m": dims,
        "z_bounds_m": [round(float(z_min), 6), round(float(z_max), 4)],
        "coplanar_overlaps": coplanar_count,
    }
    return obj, stats


# ---------------------------------------------------------------------------
# Shared Architectural Components (Lounge Frame, Coffee Table, Bar Stool)
# ---------------------------------------------------------------------------
def add_woven_rib_courses(
    mb: MeshBuilder,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    mat_idx: int,
    sides: tuple[str, ...],
    pitch: float = 0.044,
    rib_h: float = 0.024,
    protrude: float = 0.004,
    embed: float = 0.004,
    xform: Matrix | None = None,
):
    """Add proud horizontal resin-wicker strapping ribs onto selected faces of a woven box."""
    n_courses = max(1, int((z1 - z0 - 0.030) / pitch))
    span_z = (n_courses - 1) * pitch
    z_start = 0.5 * (z0 + z1) - 0.5 * span_z
    inset = 0.014
    t_bar = protrude + embed

    for k in range(n_courses):
        zc = z_start + k * pitch
        if "left" in sides:
            # -Y face
            yc = y0 - 0.5 * protrude + 0.5 * embed
            mb.add_box(0.5 * (x0 + x1), yc, zc, (x1 - x0) - 2 * inset, t_bar, rib_h, mat_idx, xform=xform)
        if "right" in sides:
            # +Y face
            yc = y1 + 0.5 * protrude - 0.5 * embed
            mb.add_box(0.5 * (x0 + x1), yc, zc, (x1 - x0) - 2 * inset, t_bar, rib_h, mat_idx, xform=xform)
        if "front" in sides:
            # +X face
            xc = x1 + 0.5 * protrude - 0.5 * embed
            mb.add_box(xc, 0.5 * (y0 + y1), zc, t_bar, (y1 - y0) - 2 * inset, rib_h, mat_idx, xform=xform)
        if "back" in sides:
            # -X face
            xc = x0 - 0.5 * protrude + 0.5 * embed
            mb.add_box(xc, 0.5 * (y0 + y1), zc, t_bar, (y1 - y0) - 2 * inset, rib_h, mat_idx, xform=xform)


def add_lounge_seating_unit(
    mb: MeshBuilder,
    width_y: float,
    depth_x: float,
    n_seats: int,
    m_woven: int,
    m_cushion: int,
    m_metal: int,
    xform: Matrix | None = None,
    cushion_res: tuple[int, int, int] = (8, 8, 4),
    add_welt: bool = True,
):
    """Build USC Epstein Plaza dark-espresso wide-arm woven club armchair (n=1) or 3-seat sofa (n=3).

    Matches ohe_12_viterbi_2022_east_fountain.jpg (lower-left) & equad_overview_01.jpg:
      - Box-woven dark-espresso wide armrests (13.5 cm), rear back wall (11 cm), lower front skirt
      - Short dark aluminum corner feet raising skirt 5.2 cm above plaza pavers
      - Thick plush beveled warm caramel-tan seat cushions (Z = 0.27..0.435 m)
      - Plush angled caramel-tan back cushions rising cleanly to Z = 0.78 m
    """
    hx = depth_x * 0.5
    hy = width_y * 0.5
    arm_w = 0.135
    back_t = 0.120
    foot_h = 0.052
    apron_top = 0.275
    arm_top = 0.620
    back_top = 0.690

    # 1. Short dark aluminum corner feet (+ center support feet for 3-seat sofa)
    foot_xs = (-hx + 0.065, hx - 0.065)
    foot_ys = (-hy + 0.065, hy - 0.065) if n_seats == 1 else (-hy + 0.065, 0.0, hy - 0.065)
    for fx in foot_xs:
        for fy in foot_ys:
            # Lower floor glide pad + slightly wider tapered aluminum block foot (2 mm overlap -> zero coplanar!)
            mb.add_box_bounds(fx - 0.022, fx + 0.022, fy - 0.022, fy + 0.022, 0.000, 0.013, m_metal, bevel=0.002, xform=xform)
            mb.add_box_bounds(fx - 0.028, fx + 0.028, fy - 0.028, fy + 0.028, 0.010, foot_h + 0.006, m_metal, bevel=0.004, xform=xform)

    # 2. Architectural dark-espresso box-woven U-frame (full-width rear wall + side arms + front apron)
    # Full-width rear backrest wall spanning seamlessly across -hy..+hy (eliminates any floating rear corner bars!)
    mb.add_box_bounds(-hx, -hx + back_t, -hy, hy, foot_h, back_top, m_woven, bevel=0.012, bevel_segs=2, xform=xform)
    # Left (-Y) & Right (+Y) wide rectangular armrests extending forward from rear wall (2 mm tuck -> watertight!)
    mb.add_box_bounds(-hx + back_t - 0.004, hx, -hy, -hy + arm_w, foot_h + 0.001, arm_top, m_woven, bevel=0.012, bevel_segs=2, xform=xform)
    mb.add_box_bounds(-hx + back_t - 0.004, hx, hy - arm_w, hy, foot_h + 0.001, arm_top, m_woven, bevel=0.012, bevel_segs=2, xform=xform)
    # Front woven lower apron beam spanning cleanly between inner arm faces (Z = foot_h..apron_top)
    mb.add_box_bounds(hx - 0.095, hx - 0.004, -hy + arm_w - 0.003, hy - arm_w + 0.003, foot_h + 0.002, apron_top, m_woven, bevel=0.010, bevel_segs=2, xform=xform)
    # Recessed structural seat deck supporting cushions (Z = 0.205..0.268 m)
    mb.add_box_bounds(-hx + back_t - 0.002, hx - 0.092, -hy + arm_w - 0.002, hy - arm_w + 0.002, 0.205, 0.268, m_woven, bevel=0.004, xform=xform)
    # Lower dark aluminum structural under-frame tucked cleanly beneath base
    mb.add_box_bounds(-hx + 0.09, hx - 0.09, -hy + 0.07, hy - 0.07, foot_h - 0.003, foot_h + 0.022, m_metal, xform=xform)

    # 3. Crisp horizontal box-woven resin texture ribs cleanly bounded to each solid face!
    add_woven_rib_courses(mb, -hx, hx, -hy, -hy + arm_w, foot_h, arm_top, m_woven, ("left",), pitch=0.048, rib_h=0.025, xform=xform)
    add_woven_rib_courses(mb, -hx + back_t, hx, -hy, -hy + arm_w, foot_h, arm_top, m_woven, ("front",), pitch=0.048, rib_h=0.025, xform=xform)
    add_woven_rib_courses(mb, -hx, hx, hy - arm_w, hy, foot_h, arm_top, m_woven, ("right",), pitch=0.048, rib_h=0.025, xform=xform)
    add_woven_rib_courses(mb, -hx + back_t, hx, hy - arm_w, hy, foot_h, arm_top, m_woven, ("front",), pitch=0.048, rib_h=0.025, xform=xform)
    add_woven_rib_courses(mb, hx - 0.095, hx - 0.004, -hy + arm_w, hy - arm_w, foot_h, apron_top, m_woven, ("front",), pitch=0.046, rib_h=0.024, xform=xform)
    add_woven_rib_courses(mb, -hx, -hx + back_t, -hy, hy, foot_h, back_top, m_woven, ("back",), pitch=0.050, rib_h=0.026, xform=xform)

    # 4. Plush Caramel-Tan Seat & Angled Back Cushions
    inner_w = width_y - 2.0 * arm_w
    gap_y = 0.010 if n_seats > 1 else 0.0
    seat_w = (inner_w - gap_y * (n_seats - 1) - 0.012) / n_seats
    seat_d = depth_x - back_t + 0.018  # projects ~1.8 cm proudly over front apron!
    seat_h = 0.162
    seat_cx = -hx + back_t + 0.5 * seat_d - 0.004
    seat_cz = 0.268 + 0.5 * seat_h - 0.004

    back_w = seat_w - 0.008
    back_t_cush = 0.168
    back_h = 0.392
    recline_rad = math.radians(-15.5)  # tilts top smoothly back toward -X!

    cnx, cny, cnz = cushion_res
    for i in range(n_seats):
        yc = -0.5 * inner_w + 0.006 + 0.5 * seat_w + i * (seat_w + gap_y)
        # Subtle handcrafted micro-variation between adjacent sofa cushions
        z_jit = 0.002 if (n_seats > 1 and i == 1) else 0.0

        # Seat cushion (plush pillowed top + slight front waterfall)
        seat_xf = Matrix.Translation((seat_cx, yc, seat_cz + z_jit))
        if xform is not None:
            seat_xf = xform @ seat_xf
        mb.add_plush_cushion(
            (seat_d, seat_w, seat_h),
            m_cushion,
            nx=cnx,
            ny=cny,
            nz=cnz,
            px=8.0,
            py=8.0,
            pz=4.0,
            top_crown=0.015,
            front_puff=0.008,
            add_welt=add_welt,
            welt_radius=0.0042,
            xform=seat_xf,
        )

        # Angled plush back cushion resting cleanly on top of rear seat cushion & leaning on backrest
        # Bottom center near (-hx + back_t + 0.12, yc, 0.43), leaning back 15.5 deg so top peaks at Z ~ 0.78 m
        back_cx = -hx + back_t + 0.105
        back_cz = 0.588 + z_jit
        back_xf = Matrix.Translation((back_cx, yc, back_cz)) @ Matrix.Rotation(recline_rad, 4, "Y")
        if xform is not None:
            back_xf = xform @ back_xf
        mb.add_plush_cushion(
            (back_t_cush, back_w, back_h),
            m_cushion,
            nx=max(4, cnz),
            ny=cny,
            nz=max(6, cnx - 1),
            px=3.2,
            py=6.2,
            pz=4.8,
            top_crown=0.010,
            front_puff=0.024,
            add_welt=add_welt,
            welt_radius=0.0038,
            xform=back_xf,
        )


def add_low_wood_coffee_table(
    mb: MeshBuilder,
    size_x: float,
    size_y: float,
    height_z: float,
    n_slats: int,
    m_wood: int,
    m_metal: int,
    center_xy: tuple[float, float] = (0.0, 0.0),
):
    """Build a crisp dark-aluminum & warm cedar/teak wood-slat low outdoor coffee table."""
    cx, cy = center_xy
    xf = Matrix.Translation((cx, cy, 0.0))
    hx, hy = size_x * 0.5, size_y * 0.5
    leg_w = 0.032
    apron_h = 0.034
    top_t = 0.024
    z_top_bot = height_z - top_t
    z_apron_bot = z_top_bot - apron_h

    # 4 slender square-tube dark aluminum legs with small leveling feet (clean non-coplanar joint tuck)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            lx = sx * (hx - 0.028)
            ly = sy * (hy - 0.028)
            mb.add_box_bounds(lx - 0.013, lx + 0.013, ly - 0.013, ly + 0.013, 0.000, 0.012, m_metal, bevel=0.002, xform=xf)
            mb.add_box_bounds(lx - leg_w * 0.5, lx + leg_w * 0.5, ly - leg_w * 0.5, ly + leg_w * 0.5, 0.009, z_top_bot + 0.004, m_metal, bevel=0.003, xform=xf)

    # Upper perimeter metal apron rails (clean non-coplanar tuck into legs & wood border)
    in_x = hx - 0.028 - leg_w * 0.5 + 0.002
    in_y = hy - 0.028 - leg_w * 0.5 + 0.002
    for sy in (-1.0, 1.0):
        ly = sy * (hy - 0.028)
        mb.add_box_bounds(-in_x, in_x, ly - 0.013, ly + 0.013, z_apron_bot, z_top_bot + 0.001, m_metal, bevel=0.002, xform=xf)
        # Lower perimeter stretchers at Z = 0.11..0.132 m (sleek architectural silhouette)
        mb.add_box_bounds(-in_x, in_x, ly - 0.010, ly + 0.010, 0.110, 0.132, m_metal, bevel=0.002, xform=xf)
    for sx in (-1.0, 1.0):
        lx = sx * (hx - 0.028)
        mb.add_box_bounds(lx - 0.013, lx + 0.013, -in_y, in_y, z_apron_bot, z_top_bot + 0.001, m_metal, bevel=0.002, xform=xf)
        mb.add_box_bounds(lx - 0.010, lx + 0.010, -in_y, in_y, 0.110, 0.132, m_metal, bevel=0.002, xform=xf)

    # Outer warm-wood tabletop border frame
    bw = 0.036
    mb.add_box_bounds(-hx, hx, -hy, -hy + bw, z_top_bot, height_z, m_wood, bevel=0.003, xform=xf)
    mb.add_box_bounds(-hx, hx, hy - bw, hy, z_top_bot, height_z, m_wood, bevel=0.003, xform=xf)
    mb.add_box_bounds(-hx, -hx + bw, -hy + bw + 0.001, hy - bw - 0.001, z_top_bot, height_z, m_wood, bevel=0.003, xform=xf)
    mb.add_box_bounds(hx - bw, hx, -hy + bw + 0.001, hy - bw - 0.001, z_top_bot, height_z, m_wood, bevel=0.003, xform=xf)

    # Interior warm-wood slats running along the longer horizontal dimension (Y)
    slat_span_x = size_x - 2.0 * bw
    slat_len_y = size_y - 2.0 * bw - 0.010
    gap = 0.007
    slat_w = (slat_span_x - (n_slats + 1) * gap) / n_slats
    for i in range(n_slats):
        x0 = -0.5 * slat_span_x + gap + i * (slat_w + gap)
        x1 = x0 + slat_w
        mb.add_box_bounds(x0, x1, -0.5 * slat_len_y, 0.5 * slat_len_y, z_top_bot + 0.001, height_z - 0.0005, m_wood, bevel=0.0025, xform=xf)


# ---------------------------------------------------------------------------
# ASSET 1: prop_usc_lounge_chair_pair (Pair of Club Armchairs + Coffee Table)
# ---------------------------------------------------------------------------
def build_usc_lounge_chair_pair(mb: MeshBuilder):
    """Build 2 angled wide-arm dark-espresso woven club armchairs flanking a low wood-slat table.

    Material slots:
      0: LoungeWovenFrame     (dark espresso #221B17 box-woven resin frame)
      1: LoungeCushionCaramel (warm saddle-tan / caramel-ochre #8E542B outdoor fabric)
      2: TableWarmWood        (warm cedar/teak wood-slat tabletop)
      3: FurnitureDarkMetal   (matte charcoal-black aluminum table frame & chair feet)
    """
    M_WOVEN, M_CUSHION, M_WOOD, M_METAL = 0, 1, 2, 3

    # Two plush club armchairs (0.88 m wide x 0.86 m deep x 0.78 m tall) angled +/-14 deg inward
    # Facing +X; centers at y = +/-0.855 m -> inner front corner gap = 0.65 m!
    for y_pos, yaw_deg in ((-0.855, 14.0), (0.855, -14.0)):
        xf = Matrix.Translation((-0.03, y_pos, 0.0)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        add_lounge_seating_unit(
            mb,
            width_y=0.88,
            depth_x=0.86,
            n_seats=1,
            m_woven=M_WOVEN,
            m_cushion=M_CUSHION,
            m_metal=M_METAL,
            xform=xf,
            cushion_res=(8, 8, 4),
            add_welt=True,
        )

    # Compact low square outdoor wood-slat coffee table (0.56 x 0.56 x 0.44 m) cleanly centered between them
    add_low_wood_coffee_table(
        mb,
        size_x=0.56,
        size_y=0.56,
        height_z=0.44,
        n_slats=5,
        m_wood=M_WOOD,
        m_metal=M_METAL,
        center_xy=(0.07, 0.0),
    )


# ---------------------------------------------------------------------------
# ASSET 2: prop_usc_lounge_sofa (3-Seat Outdoor Woven Lounge Sofa + Table)
# ---------------------------------------------------------------------------
def build_usc_lounge_sofa(mb: MeshBuilder):
    """Build 3-seat dark-espresso woven outdoor sofa (2.18 x 0.88 x 0.78 m) + coffee table 0.48 m in front.

    Material slots:
      0: LoungeWovenFrame     (dark espresso #221B17 box-woven resin frame)
      1: LoungeCushionCaramel (warm saddle-tan / caramel-ochre #8E542B outdoor fabric)
      2: TableWarmWood        (warm cedar/teak wood-slat coffee tabletop)
      3: FurnitureDarkMetal   (matte charcoal-black aluminum coffee table frame & sofa feet)
    """
    M_WOVEN, M_CUSHION, M_WOOD, M_METAL = 0, 1, 2, 3

    # Center entire assembly cleanly around X = 0:
    # Sofa: X in [-0.95, -0.07] (depth 0.88 m), gap: [-0.07, +0.41] (0.48 m), Table: [+0.41, +0.95] (depth 0.54 m)
    sofa_xf = Matrix.Translation((-0.51, 0.0, 0.0))
    add_lounge_seating_unit(
        mb,
        width_y=2.18,
        depth_x=0.88,
        n_seats=3,
        m_woven=M_WOVEN,
        m_cushion=M_CUSHION,
        m_metal=M_METAL,
        xform=sofa_xf,
        cushion_res=(6, 6, 4),
        add_welt=True,
    )

    # Matching rectangular low wood-slat coffee table (1.05 wide along Y x 0.54 deep along X x 0.42 tall)
    add_low_wood_coffee_table(
        mb,
        size_x=0.54,
        size_y=1.05,
        height_z=0.42,
        n_slats=5,
        m_wood=M_WOOD,
        m_metal=M_METAL,
        center_xy=(0.68, 0.0),
    )


# ---------------------------------------------------------------------------
# ASSET 3: prop_usc_patio_bar (6.00 m NW Terrace Concrete Bar + 5 Bar Stools)
# ---------------------------------------------------------------------------
def build_usc_patio_bar(mb: MeshBuilder):
    """Build 6.00 m light-grey cast-in-place concrete bar counter + 5 woven-back high bar stools.

    Matches ohe_10_viterbi_patio_2023.jpg & ohe_12_viterbi_2022_east_fountain.jpg:
      - Counter centered at X=0, spanning Y in [-3.00, +3.00]
      - Smooth overhanging concrete bar tabletop (0.58 m wide, Z = 0.96..1.06 m; +19 cm overhang on +X dining side)
      - Recessed 0.36 m architectural concrete pedestal base wall (Z = 0.00..0.96 m) with toe-kick & expansion joints
      - 5 black aluminum & dark woven-back high bar stools (seat Z = 0.75 m, footrest Z = 0.28 m)
        tucked along +X dining side with slight organic pull-out & yaw variation (+/-6 deg)

    Material slots:
      0: BarConcreteWall    (cast-in-place light-grey architectural concrete base wall)
      1: BarConcreteTop     (smooth troweled light-grey concrete bar tabletop slab)
      2: FurnitureDarkMetal (black aluminum high bar stool legs, stretchers & footrest ring)
      3: ChairWovenDark     (dark charcoal-espresso woven-resin contoured seat & backrest)
    """
    M_WALL, M_TOP, M_METAL, M_WOVEN = 0, 1, 2, 3

    # 1. Architectural Concrete Bar Counter (Y in [-3.00, +3.00])
    # A. Recessed toe-kick shadow base (Z = 0.000..0.098 m, inset 6 cm from wall face for crisp ground shadow!)
    mb.add_box_bounds(-0.20, 0.040, -2.86, 2.86, 0.000, 0.098, M_WALL, bevel=0.004)

    # B. Cast-in-place 0.36 m thick concrete pedestal base wall (X in [-0.26, +0.10], Z = 0.095..0.945 m)
    # Split cleanly into 4 poured architectural panels with 1.4 cm vertical expansion reveals + inner shadow core!
    mb.add_box_bounds(-0.242, 0.082, -2.90, 2.90, 0.091, 0.949, M_WALL)
    panel_spans = [(-2.94, -1.507), (-1.493, -0.007), (0.007, 1.493), (1.507, 2.94)]
    for py0, py1 in panel_spans:
        mb.add_box_bounds(-0.260, 0.100, py0, py1, 0.095, 0.945, M_WALL, bevel=0.007, bevel_segs=2)
        # Subtle architectural formwork tie-cone plugs (2 per panel x 2 rows) matching cast-in-place campus concrete
        yc_a = py0 + (py1 - py0) * 0.28
        yc_b = py0 + (py1 - py0) * 0.72
        for ty in (yc_a, yc_b):
            for tz in (0.34, 0.72):
                mb.add_tube([(0.094, ty, tz, 0.013), (0.103, ty, tz, 0.009)], 8, M_WALL, smooth=True)
                mb.add_tube([(-0.254, ty, tz, 0.013), (-0.263, ty, tz, 0.009)], 8, M_WALL, smooth=True)

    # C. Crisp recessed architectural shadow-reveal neck right under overhanging slab (Z = 0.938..0.966 m)
    mb.add_box_bounds(-0.230, 0.070, -2.90, 2.90, 0.938, 0.966, M_WALL)

    # D. Smooth overhanging concrete bar tabletop slab (6.00 m x 0.58 m, X in [-0.29, +0.29], Z = 0.960..1.060 m)
    # +0.19 m generous dining knee overhang on +X side, +0.03 m crisp lip on -X back side
    # Split cleanly at expansion control joints (y = -1.50, 0.0, +1.50) over recessed core so joints catch real shadow!
    mb.add_box_bounds(-0.275, 0.275, -2.98, 2.98, 0.964, 1.052, M_TOP)
    slab_spans = [(-3.00, -1.506), (-1.494, -0.006), (0.006, 1.494), (1.506, 3.00)]
    for sy0, sy1 in slab_spans:
        mb.add_box_bounds(-0.290, 0.290, sy0, sy1, 0.960, 1.060, M_TOP, bevel=0.009, bevel_segs=2)

    # E. Under-counter slim dark-metal architectural support brackets & shadow reveal strip on +X overhang
    mb.add_box_bounds(0.088, 0.112, -2.92, 2.92, 0.942, 0.964, M_METAL, bevel=0.002)
    for by in (-2.25, -0.75, 0.75, 2.25):
        mb.add_box_bounds(0.096, 0.245, by - 0.013, by + 0.013, 0.930, 0.964, M_METAL, bevel=0.003)

    # 2. 5 Modern Black Aluminum & Woven-Back High Bar Stools along +X Dining Side
    def add_high_bar_stool(cx: float, cy: float, yaw_deg: float):
        # Local stool faces +X; rotated ~180 deg so stool faces -X toward the concrete bar counter!
        xf = Matrix.Translation((cx, cy, 0.0)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")

        # 4 slender splayed tubular aluminum legs (10-sided smooth tubes) + tapered floor glides
        leg_paths = [
            # Front-left & front-right legs (Z = 0.008..0.735 m)
            [(0.220, 0.225, 0.008, 0.0135), (0.205, 0.214, 0.280, 0.014), (0.190, 0.202, 0.735, 0.0145)],
            [(0.220, -0.225, 0.008, 0.0135), (0.205, -0.214, 0.280, 0.014), (0.190, -0.202, 0.735, 0.0145)],
            # Rear-left & rear-right legs rising cleanly into reclined backrest uprights (Z = 1.135 m, peeking cleanly above 1.06 m bar!)
            [(-0.235, 0.225, 0.008, 0.0135), (-0.212, 0.212, 0.280, 0.014), (-0.190, 0.200, 0.740, 0.0145), (-0.255, 0.210, 1.135, 0.0125)],
            [(-0.235, -0.225, 0.008, 0.0135), (-0.212, -0.212, 0.280, 0.014), (-0.190, -0.200, 0.740, 0.0145), (-0.255, -0.210, 1.135, 0.0125)],
        ]
        for pts in leg_paths:
            mb.add_tube(pts, sides=10, mat_idx=M_METAL, smooth=True, xform=xf)
            fx, fy = pts[0][0], pts[0][1]
            mb.add_tube([(fx, fy, 0.000, 0.016), (fx, fy, 0.014, 0.0145)], 10, M_METAL, smooth=True, xform=xf)

        # Crisp 4-sided perimeter footrest rail at Z = 0.280 m (front boot bar slightly reinforced)
        fr_z = 0.280
        mb.add_tube([(0.205, -0.214, fr_z, 0.0125), (0.205, 0.214, fr_z, 0.0125)], 10, M_METAL, xform=xf)
        mb.add_tube([(-0.212, -0.212, fr_z, 0.0105), (-0.212, 0.212, fr_z, 0.0105)], 8, M_METAL, xform=xf)
        for sy in (-1.0, 1.0):
            mb.add_tube([(-0.212, sy * 0.212, fr_z, 0.0105), (0.205, sy * 0.214, fr_z, 0.0105)], 8, M_METAL, xform=xf)

        # Under-seat 4-sided structural support frame (Z = 0.725 m) + lower lumbar bar + top backrest cap rail
        us_z = 0.725
        mb.add_tube([(0.188, -0.200, us_z, 0.011), (0.188, 0.200, us_z, 0.011)], 8, M_METAL, xform=xf)
        mb.add_tube([(-0.188, -0.200, us_z, 0.011), (-0.188, 0.200, us_z, 0.011)], 8, M_METAL, xform=xf)
        for sy in (-1.0, 1.0):
            mb.add_tube([(-0.188, sy * 0.200, us_z, 0.011), (0.188, sy * 0.200, us_z, 0.011)], 8, M_METAL, xform=xf)
        # Upper backrest tie bar & mid-back tie rail
        mb.add_tube([(-0.255, -0.210, 1.132, 0.011), (-0.272, 0.0, 1.136, 0.011), (-0.255, 0.210, 1.132, 0.011)], 8, M_METAL, xform=xf)
        mb.add_tube([(-0.205, -0.202, 0.805, 0.010), (-0.218, 0.0, 0.805, 0.010), (-0.205, 0.202, 0.805, 0.010)], 8, M_METAL, xform=xf)

        # Gently contoured solid woven-resin bar stool seat pan (5 x 5 curved grid, Z ~ 0.750 m, waterfall front)
        seat_grid = []
        for ix in range(5):
            tx = ix / 4.0
            x = -0.188 + tx * 0.386
            z_base = 0.754 - 0.014 * math.sin(math.pi * tx) - (0.020 if ix == 4 else (0.005 if ix == 3 else 0.0))
            row = []
            for iy in range(5):
                ty = iy / 4.0
                y = -0.198 + ty * 0.396
                scoop = 0.009 * math.sin(math.pi * ty)
                row.append((x, y, z_base - scoop))
            seat_grid.append(row)
        mb.add_thick_grid(seat_grid, thickness=0.024, mat_idx=M_WOVEN, smooth=True, xform=xf)

        # Gently curved wraparound woven-resin backrest (5 height x 7 width curved grid, Z = 0.792..1.136 m)
        back_grid = []
        for iz in range(5):
            tz = iz / 4.0
            z = 0.792 + tz * 0.340
            recline_x = -0.194 - tz * 0.068
            half_w = 0.198 + tz * 0.016
            row = []
            for iy in range(7):
                ty = iy / 6.0
                u = (ty - 0.5) * 2.0
                y = u * half_w
                x_curve = recline_x + 0.038 * (u * u)
                row.append((x_curve, y, z))
            back_grid.append(row)
        mb.add_thick_grid(back_grid, thickness=0.022, mat_idx=M_WOVEN, smooth=True, xform=xf)

    # 5 neatly spaced bar stools with organic human pull-out (X = +0.43..+0.51 m) & yaw (+/-6 deg)
    stool_specs = [
        (0.45, -2.22, 180.0 + 4.5),
        (0.49, -1.12, 180.0 - 5.2),
        (0.44, 0.02, 180.0 + 2.8),
        (0.51, 1.08, 180.0 - 5.8),
        (0.46, 2.20, 180.0 + 3.6),
    ]
    for sx, sy, syaw in stool_specs:
        add_high_bar_stool(sx, sy, syaw)


# ---------------------------------------------------------------------------
# ASSET 4: prop_equad_linear_planter (5.60 x 2.15 m Low-Curb + Single-Sided Bench-Ledge)
# ---------------------------------------------------------------------------
def build_equad_linear_planter(mb: MeshBuilder):
    """Build compact low-curb architectural rectangular planting bed with ONE-sided +X cantilevered bench-ledge.

    Matches step_19_shot_1.png (student seated on cantilevered concrete ledge), step_19_shot_2.png,
    and Google Photos 4 & 5:
      - Outer footprint: 5.60 m long (Y in [-2.80, +2.80]) x 2.15 m wide (X in [-1.075, +1.075])
      - Low 0.20 m crisp light-grey architectural concrete curb (16 cm thick) on 3 sides (-X, +Y, -Y)
      - Cantilevered concrete bench-ledge (Z_top = 0.45 m, 0.48 m wide, 12 cm thick overhanging slab
        Z = 0.33..0.45 m over recessed 0.33 m dark shadow toe-kick) along the +X front seating side ONLY
      - Subtle brushed stainless steel anti-skate clips & precast control joints along the +X sitting edge
      - Crisp recessed dark bark-mulch planting bed at Z = 0.14 m (PlanterSoil -> zero collision)
      - 6 compact end-clustered ornamental flax/grass tufts (PlanterGrassFoliage -> zero collision),
        leaving the central span open for UE 5.9 PVE shrubs & trees!

    Material slots:
      0: PlanterSeatConcrete (light-grey architectural concrete bench-ledge & low 0.20 m U-curb)
      1: PlanterToeKickStone (recessed 0.33 m dark shadow concrete toe-kick support & control joints)
      2: PlanterSteelClip    (brushed stainless anti-skate clips along +X outer sitting edge)
      3: PlanterSoil         (recessed dark bark-mulch soil bed at Z = 0.14 m -> NO_COLLISION!)
      4: PlanterGrassFoliage (6 end-clustered ornamental grass tufts -> NO_COLLISION!)
    """
    M_SEAT, M_BASE, M_STEEL, M_SOIL, M_GRASS = 0, 1, 2, 3, 4

    hx = 1.075   # 2.15 m wide along X (X in [-1.075, +1.075])
    hy = 2.800   # 5.60 m long along Y (Y in [-2.800, +2.800])
    curb_t = 0.16
    curb_h = 0.20
    bench_w = 0.48
    bench_x0 = hx - bench_w  # +0.595 m (inner planter edge of bench)
    bench_z0, bench_z1 = 0.33, 0.45  # 12 cm overhanging slab, Z_top = 0.45 m

    ix0 = -hx + curb_t       # -0.915 m
    ix1 = bench_x0           # +0.595 m (inner bed width = 1.51 m)
    iy0 = -hy + curb_t       # -2.640 m
    iy1 = hy - curb_t        # +2.640 m (inner bed length = 5.28 m)

    # 1. Single watertight mitered 3-sided low architectural concrete curb (-X back, -Y south end, +Y north end)
    # Z in [0.000, 0.200], terminating cleanly at X = bench_x0 + 0.045 tucked under the cantilevered bench overhang
    sub_c = bmesh.new()
    ring_xy = [
        (bench_x0 + 0.045, -hy),   # 0
        (ix0, -hy),                # 1
        (-hx, -hy),                # 2
        (-hx, iy0),                # 3
        (-hx, iy1),                # 4
        (-hx, hy),                 # 5
        (ix0, hy),                 # 6
        (bench_x0 + 0.045, hy),    # 7
        (bench_x0 + 0.045, iy1),   # 8
        (ix0, iy1),                # 9
        (ix0, iy0),                # 10
        (bench_x0 + 0.045, iy0),   # 11
    ]
    bv = [sub_c.verts.new((x, y, 0.000)) for x, y in ring_xy]
    tv = [sub_c.verts.new((x, y, curb_h)) for x, y in ring_xy]
    n_r = len(ring_xy)
    for i in range(n_r):
        j = (i + 1) % n_r
        sub_c.faces.new([bv[i], bv[j], tv[j], tv[i]])
    quad_loops = [
        (0, 1, 10, 11),  # -Y curb arm
        (1, 2, 3, 10),   # -X/-Y corner square
        (3, 4, 9, 10),   # -X long back curb
        (4, 5, 6, 9),    # -X/+Y corner square
        (6, 7, 8, 9),    # +Y curb arm
    ]
    for a, b, c, d in quad_loops:
        sub_c.faces.new([tv[a], tv[b], tv[c], tv[d]])
        sub_c.faces.new([bv[d], bv[c], bv[b], bv[a]])
    bmesh.ops.recalc_face_normals(sub_c, faces=sub_c.faces)
    # Bevel crisp outer/top perimeter edges (skip internal quad-partition diagonals/seams)
    perimeter_set = {(i, (i + 1) % n_r) for i in range(n_r)}
    bevel_edges = []
    for e in sub_c.edges:
        v0, v1 = e.verts
        if v0.co.z > curb_h - 1e-4 and v1.co.z > curb_h - 1e-4:
            # Top perimeter edge if both verts share one of the outer/inner ring edges
            if any(
                (v0 is tv[a] and v1 is tv[b]) or (v0 is tv[b] and v1 is tv[a])
                for a, b in perimeter_set
            ):
                bevel_edges.append(e)
    if bevel_edges:
        bmesh.ops.bevel(sub_c, geom=bevel_edges, offset=0.007, segments=2, affect="EDGES", clamp_overlap=True)
    mb._finish_sub(sub_c, M_SEAT, smooth=False, recalc_normals=True)

    # Subtle dark expansion control joint strips across the low -X back curb at Y = -1.40, 0.0, +1.40
    for jy in (-1.40, 0.0, 1.40):
        mb.add_box(-hx + curb_t * 0.5, jy, curb_h + 0.0005, curb_t - 0.018, 0.008, 0.003, M_BASE)

    # 2. Dark recessed 0.33 m shadow toe-kick support wall under the +X cantilevered bench-ledge ONLY
    # Recessed 0.14 m back from the +X bench nose (+1.075 -> +0.935) and inset 0.14 m at both Y ends (+/-2.66)
    mb.add_box_bounds(bench_x0, hx - 0.140, -hy + 0.140, hy - 0.140, 0.000, bench_z0 + 0.008, M_BASE, bevel=0.005)

    # 3. Cantilevered 0.48 m wide x 0.12 m thick architectural concrete bench-ledge along +X front ONLY (Z = 0.33..0.45 m)
    # Recessed inner dark expansion shadow core + 4 crisp beveled precast bench slab panels (5.60 m total)
    mb.add_box_bounds(bench_x0 + 0.012, hx - 0.012, -hy + 0.014, hy - 0.014, bench_z0 + 0.005, bench_z1 - 0.006, M_BASE)
    slab_spans = [(-hy, -1.405), (-1.395, -0.005), (0.005, 1.395), (1.405, hy)]
    for sy0, sy1 in slab_spans:
        mb.add_box_bounds(bench_x0, hx, sy0, sy1, bench_z0, bench_z1, M_SEAT, bevel=0.010, bevel_segs=2)

    # 4. Subtle brushed stainless steel anti-skate clips along the +X bench sitting edge (aligned with panel joints)
    for jy in (-1.40, 0.0, 1.40):
        mb.add_box(hx - 0.098, jy, bench_z1 + 0.005, 0.148, 0.018, 0.012, M_STEEL, bevel=0.0025)
        mb.add_box(hx - 0.044, jy, bench_z1 + 0.013, 0.026, 0.014, 0.007, M_STEEL, bevel=0.0018)

    # 5. Crisp recessed dark bark-mulch bed at Z = 0.14 m (PlanterSoil -> NO_COLLISION!)
    nx_s, ny_s = 6, 16
    soil_x0, soil_x1 = ix0 - 0.008, ix1 + 0.008
    soil_y0, soil_y1 = iy0 - 0.008, iy1 + 0.008
    sub_s = bmesh.new()
    top_grid = []
    bot_grid = []
    for iy_i in range(ny_s + 1):
        ty = iy_i / ny_s
        py = soil_y0 + (soil_y1 - soil_y0) * ty
        t_row, b_row = [], []
        for ix_i in range(nx_s + 1):
            tx = ix_i / nx_s
            px = soil_x0 + (soil_x1 - soil_x0) * tx
            mound = 0.018 * (math.sin(math.pi * tx) ** 0.65) * (math.sin(math.pi * ty) ** 0.55)
            micro = (
                0.0035 * math.sin(px * 4.2 + py * 3.1) * math.cos(px * 3.5 - py * 2.2)
                + 0.0020 * math.sin(px * 6.8 - py * 7.1)
            )
            pz = 0.132 + mound + (micro if (0 < ix_i < nx_s and 0 < iy_i < ny_s) else 0.0)
            t_row.append(sub_s.verts.new((px, py, pz)))
            b_row.append(sub_s.verts.new((px, py, 0.080)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    sm_s = []
    for iy_i in range(ny_s):
        for ix_i in range(nx_s):
            sub_s.faces.new([top_grid[iy_i][ix_i], top_grid[iy_i][ix_i + 1], top_grid[iy_i + 1][ix_i + 1], top_grid[iy_i + 1][ix_i]])
            sm_s.append(True)
            sub_s.faces.new([bot_grid[iy_i][ix_i], bot_grid[iy_i + 1][ix_i], bot_grid[iy_i + 1][ix_i + 1], bot_grid[iy_i][ix_i + 1]])
            sm_s.append(False)
    for ix_i in range(nx_s):
        sub_s.faces.new([top_grid[0][ix_i], bot_grid[0][ix_i], bot_grid[0][ix_i + 1], top_grid[0][ix_i + 1]])
        sm_s.append(False)
        sub_s.faces.new([top_grid[ny_s][ix_i + 1], bot_grid[ny_s][ix_i + 1], bot_grid[ny_s][ix_i], top_grid[ny_s][ix_i]])
        sm_s.append(False)
    for iy_i in range(ny_s):
        sub_s.faces.new([top_grid[iy_i + 1][0], bot_grid[iy_i + 1][0], bot_grid[iy_i][0], top_grid[iy_i][0]])
        sm_s.append(False)
        sub_s.faces.new([top_grid[iy_i][nx_s], bot_grid[iy_i][nx_s], bot_grid[iy_i + 1][nx_s], top_grid[iy_i + 1][nx_s]])
        sm_s.append(False)
    mb._finish_sub(sub_s, M_SOIL, smooth=sm_s, recalc_normals=True)

    # 6. 6 Tasteful Low End-Clustered Ornamental Grass / Flax Tufts rooted at Z = 0.135 m
    # Leaves Y in [-1.35, +1.35] open for UE 5.9 PVE shrubs & trees!
    rng = random.Random(20261202)
    bed_cx = 0.5 * (ix0 + ix1)  # -0.16 m
    tufts = [
        # (gx, gy, gz, n_blades, scale_reach, scale_rise)
        (bed_cx - 0.06, -2.18, 0.136, 15, 1.06, 1.04),
        (bed_cx - 0.34, -1.72, 0.140, 13, 0.96, 0.96),
        (bed_cx + 0.28, -1.66, 0.140, 13, 0.94, 0.94),
        (bed_cx + 0.05, 2.16, 0.136, 15, 1.05, 1.02),
        (bed_cx + 0.30, 1.70, 0.140, 13, 0.95, 0.95),
        (bed_cx - 0.32, 1.68, 0.140, 13, 0.96, 0.94),
    ]
    for gx, gy, gz, n_blades, s_reach, s_rise in tufts:
        for k in range(n_blades):
            is_inner = (k % 3 == 0)
            ang = TAU * k / n_blades + rng.uniform(-0.22, 0.22)
            along = Vector((math.cos(ang), math.sin(ang), 0.0))
            across = Vector((-along.y, along.x, 0.0))
            if is_inner:
                reach = rng.uniform(0.18, 0.30) * s_reach
                rise = rng.uniform(0.36, 0.50) * s_rise
                arch_phase = 1.72
                bw = rng.uniform(0.024, 0.034)
            else:
                reach = rng.uniform(0.28, 0.42) * s_reach
                rise = rng.uniform(0.28, 0.40) * s_rise
                arch_phase = 2.24
                bw = rng.uniform(0.020, 0.030)

            # Keep blades cleanly inside the low curb and behind the +X bench-ledge!
            min_x, max_x = ix0 + 0.05, ix1 - 0.04
            min_y, max_y = iy0 + 0.05, iy1 - 0.05
            tip_x = gx + along.x * reach
            tip_y = gy + along.y * reach
            if tip_x < min_x and along.x < -1e-4:
                reach = min(reach, max(0.10, (gx - min_x) / (-along.x)))
            elif tip_x > max_x and along.x > 1e-4:
                reach = min(reach, max(0.10, (max_x - gx) / along.x))
            if tip_y < min_y and along.y < -1e-4:
                reach = min(reach, max(0.10, (gy - min_y) / (-along.y)))
            elif tip_y > max_y and along.y > 1e-4:
                reach = min(reach, max(0.10, (max_y - gy) / along.y))

            r_off = along * rng.uniform(0.008, 0.032)
            rx, ry = gx + r_off.x, gy + r_off.y

            blade_rings = []
            for t, spread in ((0.0, 0.50), (0.36, 1.0), (0.74, 0.62), (1.0, 0.06)):
                center = Vector((rx, ry, gz + rise * math.sin(t * arch_phase))) + along * (reach * (t ** 1.42))
                w = bw * spread
                blade_rings.append([
                    tuple(center - across * w),
                    tuple(center + Vector((0.0, 0.0, 0.008 * spread))),
                    tuple(center + across * w),
                    tuple(center - Vector((0.0, 0.0, 0.005 * spread))),
                ])
            mb.add_loft(blade_rings, M_GRASS, smooth=True, cap_start=True, cap_end=True)


# ---------------------------------------------------------------------------
# Asset Registry & Manifest Definitions
# ---------------------------------------------------------------------------
ASSET_SPECS = {
    "prop_usc_lounge_chair_pair": {
        "title": "USC Epstein Plaza Woven Outdoor Club Armchair Pair & Low Wood-Slat Coffee Table",
        "asset_name": "SM_USCLoungeChairPair",
        "builder": build_usc_lounge_chair_pair,
        "tri_budget": (4000, 9000),
        "origin": {
            "rule": "bottom_center_ground",
            "notes": "Origin centered in XY between the two angled club armchairs flush at z=0.000 m; +X is forward viewing direction.",
        },
        "parameters": {
            "chair_size_m": [0.86, 0.88, 0.78],
            "chair_inward_yaw_deg": 14.0,
            "chair_inner_gap_m": 0.65,
            "coffee_table_size_m": [0.56, 0.56, 0.44],
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/buildings/olin_hall/ohe_12_viterbi_2022_east_fountain.jpg, E:/USCViterbiData/refs/equad/plaza/equad_overview_01.jpg",
                "license": "USC Viterbi Public Press / Verified Plaza Photo Reference",
                "date": "2026-12-02",
                "notes": "Pair of wide-arm dark-espresso box-woven outdoor club armchairs angled +/-14 deg toward each other with thick warm caramel-tan Sunbrella seat & back cushions flanking a compact low dark-metal & warm wood-slat square coffee table.",
            }
        ],
        "dim_evidence": "Club armchair (~0.88 x 0.86 x 0.78 m) and cushion/armrest proportions verified directly from ohe_12_viterbi_2022_east_fountain.jpg (lower-left seated student) and equad_overview_01.jpg (right of fountain beside lawn).",
        "material_slots": [
            {"name": "LoungeWovenFrame",     "rgba": [0.034, 0.021, 0.015, 1.0], "roughness": 0.76, "metallic": 0.0},
            {"name": "LoungeCushionCaramel", "rgba": [0.225, 0.070, 0.018, 1.0], "roughness": 0.86, "metallic": 0.0},
            {"name": "TableWarmWood",        "rgba": [0.215, 0.118, 0.055, 1.0], "roughness": 0.62, "metallic": 0.0},
            {"name": "FurnitureDarkMetal",   "rgba": [0.045, 0.048, 0.052, 1.0], "roughness": 0.38, "metallic": 0.62},
        ],
    },
    "prop_usc_lounge_sofa": {
        "title": "USC Epstein Plaza 3-Seat Woven Outdoor Lounge Sofa & Rectangular Coffee Table",
        "asset_name": "SM_USCLoungeSofa",
        "builder": build_usc_lounge_sofa,
        "tri_budget": (3500, 8000),
        "origin": {
            "rule": "bottom_center_ground",
            "notes": "Origin centered in XY across the 3-seat sofa + front coffee table assembly flush at z=0.000 m; +X is forward facing direction (coffee table sits 0.48 m in front of sofa).",
        },
        "parameters": {
            "sofa_size_m": [0.88, 2.18, 0.78],
            "seat_count": 3,
            "table_gap_m": 0.48,
            "coffee_table_size_m": [0.54, 1.05, 0.42],
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/buildings/olin_hall/ohe_12_viterbi_2022_east_fountain.jpg, E:/USCViterbiData/refs/equad/plaza/equad_overview_01.jpg",
                "license": "USC Viterbi Public Press / Verified Plaza Photo Reference",
                "date": "2026-12-02",
                "notes": "3-seat outdoor woven lounge sofa (2.18 x 0.88 x 0.78 m) in matching Epstein Plaza dark-espresso wide-arm woven frame with 3 plush beveled caramel-tan seat cushions, 3 plush angled back cushions, and a matching 1.05 x 0.54 x 0.42 m low wood-slat coffee table 0.48 m in front.",
            }
        ],
        "dim_evidence": "3-seat sofa width (2.18 m), depth (0.88 m), height (0.78 m) and cushion proportions match the verified Epstein Plaza woven outdoor lounge suite in ohe_12_viterbi_2022_east_fountain.jpg and equad_overview_01.jpg.",
        "material_slots": [
            {"name": "LoungeWovenFrame",     "rgba": [0.034, 0.021, 0.015, 1.0], "roughness": 0.76, "metallic": 0.0},
            {"name": "LoungeCushionCaramel", "rgba": [0.225, 0.070, 0.018, 1.0], "roughness": 0.86, "metallic": 0.0},
            {"name": "TableWarmWood",        "rgba": [0.215, 0.118, 0.055, 1.0], "roughness": 0.62, "metallic": 0.0},
            {"name": "FurnitureDarkMetal",   "rgba": [0.045, 0.048, 0.052, 1.0], "roughness": 0.38, "metallic": 0.62},
        ],
    },
    "prop_usc_patio_bar": {
        "title": "USC NW Terrace Cast-in-Place Concrete Bar Counter & 5 High Bar Stools",
        "asset_name": "SM_USCPatioBar",
        "builder": build_usc_patio_bar,
        "tri_budget": (3500, 8000),
        "origin": {
            "rule": "counter_center_ground",
            "notes": "Origin centered on the 6.00 m concrete bar counter centerline flush at z=0.000 m; Y spans the 6.00 m bar length; +X is the dining overhang side with 5 high bar stools.",
        },
        "parameters": {
            "counter_length_m": 6.00,
            "counter_top_width_m": 0.58,
            "counter_height_m": 1.06,
            "pedestal_thickness_m": 0.36,
            "stool_count": 5,
            "stool_seat_height_m": 0.75,
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/buildings/olin_hall/ohe_10_viterbi_patio_2023.jpg, E:/USCViterbiData/refs/equad/buildings/olin_hall/ohe_12_viterbi_2022_east_fountain.jpg",
                "license": "USC Viterbi Public Press / Verified Plaza Photo Reference",
                "date": "2026-12-02",
                "notes": "6.00 m sleek light-grey cast-in-place architectural concrete bar counter (0.58 m overhanging tabletop at Z=1.06 m over recessed 0.36 m pedestal base wall with toe-kick & expansion seams) paired with 5 black aluminum & dark woven-back high bar stools along the +X dining side.",
            }
        ],
        "dim_evidence": "Counter height (1.06 m), cantilevered concrete slab profile, and row of black high bar stools (seat ~0.75 m, backrest peeking above bar top) verified from ohe_10_viterbi_patio_2023.jpg and ohe_12_viterbi_2022_east_fountain.jpg.",
        "material_slots": [
            {"name": "BarConcreteWall",    "rgba": [0.330, 0.322, 0.305, 1.0], "roughness": 0.78, "metallic": 0.0},
            {"name": "BarConcreteTop",     "rgba": [0.470, 0.460, 0.438, 1.0], "roughness": 0.56, "metallic": 0.0},
            {"name": "FurnitureDarkMetal", "rgba": [0.045, 0.048, 0.052, 1.0], "roughness": 0.38, "metallic": 0.62},
            {"name": "ChairWovenDark",     "rgba": [0.058, 0.048, 0.042, 1.0], "roughness": 0.72, "metallic": 0.0},
        ],
    },
    "prop_equad_linear_planter": {
        "title": "Epstein Plaza Low-Curb Architectural Planting Bed with Single-Sided Cantilevered Bench-Ledge",
        "asset_name": "SM_EquadLinearPlanter",
        "builder": build_equad_linear_planter,
        "tri_budget": (1500, 6000),
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at 5.60 x 2.15 m rectangular bed center flush at z=0.000 m; Y spans 5.60 m length, X spans 2.15 m width, +X is the front cantilevered bench-ledge seating side.",
        },
        "parameters": {
            "outer_length_m": 5.60,
            "outer_width_m": 2.15,
            "curb_height_m": 0.20,
            "bench_height_m": 0.45,
            "bench_width_m": 0.48,
            "bench_slab_thickness_m": 0.12,
            "toekick_recess_m": 0.14,
            "mulch_height_m": 0.14,
            "end_grass_tufts": 6,
        },
        "provenance": [
            {
                "type": "photo",
                "source": "step_19_shot_1.png, step_19_shot_2.png, media_1796194926996_56f2c5cf.jpg",
                "license": "USC Viterbi Public Press / Verified Plaza Photo Reference",
                "date": "2026-12-02",
                "notes": "Compact 5.60 x 2.15 m low-curb architectural rectangular concrete planting bed with crisp 0.20 m curb on 3 sides (-X/+Y/-Y), one-sided cantilevered light-grey concrete bench-ledge (Z_top=0.45 m, 0.48 m wide, 12 cm thick overhanging slab over dark recessed 0.33 m shadow kick) along the +X front seating side ONLY with brushed stainless anti-skate clips, recessed bark-mulch bed at Z=0.14 m, and 6 end-clustered ornamental grass tufts leaving the center open for UE 5.9 PVE foliage.",
            }
        ],
        "dim_evidence": "Low 0.20 m concrete curb on 3 sides, single-sided cantilevered concrete bench-ledge (Z_top=0.45 m, 12 cm thick overhanging slab over deep shadow recess), stainless anti-skate clips, and recessed Z=0.14 m mulch bed verified directly from step_19_shot_1.png, step_19_shot_2.png, and Google Photo 4.",
        "material_slots": [
            {"name": "PlanterSeatConcrete", "rgba": [0.520, 0.508, 0.480, 1.0], "roughness": 0.72, "metallic": 0.0},
            {"name": "PlanterToeKickStone", "rgba": [0.165, 0.165, 0.158, 1.0], "roughness": 0.80, "metallic": 0.0},
            {"name": "PlanterSteelClip",    "rgba": [0.580, 0.600, 0.620, 1.0], "roughness": 0.28, "metallic": 0.88},
            {"name": "PlanterSoil",         "rgba": [0.068, 0.046, 0.032, 1.0], "roughness": 0.92, "metallic": 0.0},
            {"name": "PlanterGrassFoliage", "rgba": [0.088, 0.165, 0.046, 1.0], "roughness": 0.48, "metallic": 0.0},
        ],
    },
}


# ---------------------------------------------------------------------------
# Build & Save One Asset
# ---------------------------------------------------------------------------
def build_asset(asset_id: str) -> dict:
    spec = ASSET_SPECS[asset_id]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    coll_name = f"EXPORT_{asset_id}"
    coll = bpy.data.collections.new(coll_name)
    scene.collection.children.link(coll)

    content_path = f"/Game/USC/Assets/street/{asset_id}"
    slots_json = []
    materials = []
    for idx, s in enumerate(spec["material_slots"]):
        entry = {
            "slot": idx,
            "name": s["name"],
            "ue_material": f"{content_path}/{s['name']}",
            "rgba": s["rgba"],
            "roughness": s["roughness"],
            "metallic": s["metallic"],
        }
        slots_json.append(entry)
        materials.append(make_material(entry))

    mb = MeshBuilder()
    spec["builder"](mb)
    obj, stats = build_and_audit_object(mb, spec["asset_name"], coll, materials, spec["tri_budget"])

    asset_dir = REPO / "Art" / "Source" / "street" / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    blend_path = asset_dir / f"{asset_id}.blend"
    manifest_path = asset_dir / "asset.json"

    dims = stats["dimensions_m"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.shading.color_type = "MATERIAL"
                view.region_3d.view_location = (0.0, 0.0, dims[2] * 0.5)
                view.region_3d.view_distance = max(dims) * 1.65
                view.region_3d.view_rotation = Vector((1.0, -0.75, 0.35)).to_track_quat("-Z", "Y")

    bpy.context.preferences.filepaths.save_version = 0
    res = bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    if "FINISHED" not in res:
        raise RuntimeError(f"Failed to save {blend_path}: {res}")

    manifest = {
        "asset_id": asset_id,
        "kind": "street",
        "title": spec["title"],
        "status": "wip",
        "source": {
            "blend_file": f"{asset_id}.blend",
            "collection": coll_name,
            "generator": "Tools/blender/make_equad_plaza_v2_props.py",
            "parameters": spec["parameters"],
            "mesh_statistics": {
                "vertices": stats["vertices"],
                "triangles": stats["triangles"],
                "triangles_per_slot": {
                    slots_json[i]["name"]: stats["per_slot"][i] for i in range(len(slots_json))
                },
            },
        },
        "provenance": spec["provenance"],
        "dimensions_m": {
            "east": dims[0],
            "north": dims[1],
            "up": dims[2],
            "basis": "photo",
            "evidence": spec["dim_evidence"],
        },
        "origin": spec["origin"],
        "front_axis": "+X",
        "material_slots": slots_json,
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
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "asset_id": asset_id,
        "asset_name": spec["asset_name"],
        "blend": str(blend_path.relative_to(REPO)),
        "manifest": str(manifest_path.relative_to(REPO)),
        "vertices": stats["vertices"],
        "triangles": stats["triangles"],
        "z_bounds_m": stats["z_bounds_m"],
        "dimensions_m": dims,
        "slots": [s["name"] for s in slots_json],
        "per_slot_tris": {slots_json[i]["name"]: stats["per_slot"][i] for i in range(len(slots_json))},
    }
    print("BUILT", json.dumps(summary), flush=True)
    return summary


# ---------------------------------------------------------------------------
# Cycles 32-Sample 4-Panel Verification Contact Sheet Renderer
# ---------------------------------------------------------------------------
def render_contact_sheet(output_path: Path):
    """Render 4 crisp Cycles 32-sample views (2 x 2 sheet) with OpenImageDenoise."""
    import numpy as np

    panel_w, panel_h = 900, 660
    # 4 panels: (asset_id, view_dir_vec, lens_mm, ground_rgba)
    # Terracotta brick-plaza tone for lounge & linear planter; light concrete terrace for patio bar!
    panels = [
        ("prop_usc_lounge_chair_pair", (1.00, -0.52, 0.34), 52.0, [0.24, 0.125, 0.095, 1.0]),
        ("prop_usc_lounge_sofa",       (1.00, -0.56, 0.34), 52.0, [0.24, 0.125, 0.095, 1.0]),
        ("prop_usc_patio_bar",         (1.00, -0.64, 0.28), 48.0, [0.22, 0.22, 0.215, 1.0]),
        ("prop_equad_linear_planter",  (0.68, -1.00, 0.42), 46.0, [0.24, 0.125, 0.095, 1.0]),
    ]

    tmp_dir = output_path.parent / "_v2_panels"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rendered_arrays = []

    for idx, (aid, view_vec, lens, ground_rgba) in enumerate(panels):
        blend_file = REPO / "Art" / "Source" / "street" / aid / f"{aid}.blend"
        bpy.ops.wm.open_mainfile(filepath=str(blend_file))
        scene = bpy.context.scene
        obj = bpy.data.objects[ASSET_SPECS[aid]["asset_name"]]
        bpy.context.view_layer.update()

        # Fit camera precisely to projected bounding extents with clean framing margin
        pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
        direction = Vector(view_vec).normalized()
        rot = (-direction).to_track_quat("-Z", "Y")
        right = rot @ Vector((1.0, 0.0, 0.0))
        up = rot @ Vector((0.0, 1.0, 0.0))
        hs = [p.dot(right) for p in pts]
        vs = [p.dot(up) for p in pts]
        ds = [p.dot(direction) for p in pts]
        aim = (
            right * (0.5 * (min(hs) + max(hs)))
            + up * (0.5 * (min(vs) + max(vs)))
            + direction * (0.5 * (min(ds) + max(ds)))
        )

        span_w = max(hs) - min(hs)
        span_h = max(vs) - min(vs)

        # Studio plaza ground plane flush below Z = 0
        bpy.ops.mesh.primitive_plane_add(size=max(40.0, span_w * 8.0), location=(0.0, 0.0, -0.002))
        g_obj = bpy.context.object
        g_obj.data.materials.append(make_material({"name": "PlazaGround", "rgba": ground_rgba, "roughness": 0.86, "metallic": 0.0}))

        cam_data = bpy.data.cameras.new("PreviewCam")
        cam_data.type = "PERSP"
        cam_data.lens = lens
        cam_data.clip_start = 0.05
        cam_data.clip_end = 500.0
        cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
        scene.collection.objects.link(cam_obj)

        aspect = panel_w / panel_h
        fov_h = 2.0 * math.atan(cam_data.sensor_width / (2.0 * cam_data.lens))
        fov_v = 2.0 * math.atan((cam_data.sensor_width / aspect) / (2.0 * cam_data.lens))
        dist_w = (span_w * 0.55) / math.tan(fov_h * 0.5)
        dist_h = (span_h * 0.55) / math.tan(fov_v * 0.5)
        dist = max(dist_w, dist_h, 1.4) + (max(ds) - min(ds)) * 0.50

        cam_obj.location = aim + direction * dist
        cam_obj.rotation_euler = rot.to_euler()
        scene.camera = cam_obj

        # Calibrated SoCal daylight sky + raking golden-afternoon key sun + gentle cool fill (zero blown highlights!)
        world = bpy.data.worlds.new("SoCalSky")
        if not getattr(world, "node_tree", None):
            world.use_nodes = True
        nt = world.node_tree
        bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_disc = False
        sky.sun_elevation = math.radians(36.0)
        sky.sun_rotation = math.radians(145.0)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.16
        scene.world = world

        sun_data = bpy.data.lights.new("KeySun", "SUN")
        sun_data.energy = 2.6
        sun_data.color = (1.0, 0.94, 0.85)
        sun_data.angle = math.radians(1.6)
        sun_obj = bpy.data.objects.new("KeySun", sun_data)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = Vector((-0.65, 0.48, -0.68)).to_track_quat("-Z", "Y").to_euler()

        fill_data = bpy.data.lights.new("FillSun", "SUN")
        fill_data.energy = 0.48
        fill_data.color = (0.82, 0.90, 1.0)
        fill_data.angle = math.radians(24.0)
        fill_obj = bpy.data.objects.new("FillSun", fill_data)
        scene.collection.objects.link(fill_obj)
        fill_obj.rotation_euler = Vector((0.72, -0.58, -0.45)).to_track_quat("-Z", "Y").to_euler()

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 32
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 4
        scene.render.resolution_x = panel_w
        scene.render.resolution_y = panel_h
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"

        panel_file = tmp_dir / f"panel_{idx}_{aid}.png"
        scene.render.filepath = str(panel_file)
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(str(panel_file))
        arr = np.array(img.pixels[:], dtype=np.float32).reshape((panel_h, panel_w, 4))
        rendered_arrays.append(arr)
        bpy.data.images.remove(img)
        print(f"RENDERED panel {idx + 1}/4: {panel_file.name}", flush=True)

    # Composite into crisp 2 x 2 contact sheet with dark border gutters
    cols, rows = 2, 2
    pad = 14
    sheet_w = cols * panel_w + (cols + 1) * pad
    sheet_h = rows * panel_h + (rows + 1) * pad
    canvas = np.full((sheet_h, sheet_w, 4), (0.09, 0.095, 0.105, 1.0), dtype=np.float32)

    for idx, arr in enumerate(rendered_arrays):
        r = idx // cols
        c = idx % cols
        y0 = pad + (rows - 1 - r) * (panel_h + pad)
        x0 = pad + c * (panel_w + pad)
        canvas[y0:y0 + panel_h, x0:x0 + panel_w, :] = arr

    output_path.parent.mkdir(parents=True, exist_ok=True)
    out_img = bpy.data.images.new("PlazaV2PropsSheet", width=sheet_w, height=sheet_h, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(output_path)
    out_img.file_format = "PNG"
    out_img.save()
    print(f"CONTACT_SHEET saved: {output_path} ({sheet_w}x{sheet_h})", flush=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Run make_equad_plaza_v2_props.py in Blender background mode.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Build all 4 Phase 5 V2 plaza props.")
    parser.add_argument("--asset", choices=list(ASSET_SPECS.keys()), help="Build one specific asset.")
    parser.add_argument("--render-sheet", type=Path, help="Render Cycles 32-sample 4-panel contact sheet to path.")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    if not args.all and not args.asset and not args.render_sheet:
        parser.error("Specify --all, --asset <id>, and/or --render-sheet <png>")

    targets = list(ASSET_SPECS.keys()) if args.all else ([args.asset] if args.asset else [])
    for aid in targets:
        build_asset(aid)

    if args.render_sheet:
        render_contact_sheet(args.render_sheet.resolve())


if __name__ == "__main__":
    main()
