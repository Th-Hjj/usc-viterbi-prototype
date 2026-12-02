"""Procedural Blender 5.3 generator for USC Viterbi eQuad Phase 5A Hero Fountain & Monuments.

Generates 5 photo-verified hero plaza assets under Art/Source/street/<asset_id>/:
  1. str_equad_fountain       - Epstein Family Plaza Stepped Cascading Fountain (10.40 x 10.40 x 1.72 m)
  2. prop_tau_beta_pi_bent    - Tau Beta Pi "Bent" Honor Society Monument (~1.75 m)
  3. prop_graduates_sculpture - The Graduates Stainless Steel Sculpture by Pascal '82 (~5.45 m)
  4. prop_armstrong_statue    - Neil Armstrong 8-Foot Bronze Statue by Jon Hair (~2.95 m)
  5. prop_equad_seat_planter  - Cantilevered Concrete Seat-Wall Planter Module (6.00 x 5.50 m)

Usage (from repository root):
  blender --background --python Tools/blender/make_equad_hero_props.py -- --all
  blender --background --python Tools/blender/make_equad_hero_props.py -- --asset str_equad_fountain
  blender --background --python Tools/blender/make_equad_hero_props.py -- --render-sheet <path.png>
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

REPO = Path(__file__).resolve().parents[2]
TAU = math.tau


# ---------------------------------------------------------------------------
# Material & Mesh Builder Utilities
# ---------------------------------------------------------------------------
def make_material(slot_spec: dict) -> bpy.types.Material:
    """Create a Principled BSDF material matching the manifest PBR parameters."""
    name = slot_spec["name"]
    rgba = slot_spec["rgba"]
    roughness = float(slot_spec.get("roughness", 0.65))
    metallic = float(slot_spec.get("metallic", 0.0))

    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = tuple(rgba)
    if not getattr(mat, "node_tree", None):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = tuple(rgba)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if name == "FountainWater":
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.80
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.333
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.52
        elif name == "FountainFoamWater":
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = 0.38
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.333
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.56
        elif name.endswith("Glow"):
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = tuple(rgba)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 3.5
    return mat


class MeshBuilder:
    """Accumulates cleanly validated bmesh sub-solids into one watertight/clean StaticMesh."""

    def __init__(self):
        self.bm = bmesh.new()
        self.smooth_layer = self.bm.faces.layers.int.new("use_smooth")
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.custom_uv_layer = self.bm.faces.layers.int.new("has_custom_uv")

    def _finish_sub(self, sub: bmesh.types.BMesh, mat_idx: int, smooth: bool,
                    recalc_normals: bool = True, has_custom_uv: bool = False):
        if recalc_normals:
            bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        sub_uv = sub.loops.layers.uv.active if has_custom_uv else None
        vmap = {v: self.bm.verts.new(v.co) for v in sub.verts}
        for f in sub.faces:
            verts = [vmap[v] for v in f.verts]
            try:
                nf = self.bm.faces.new(verts)
            except ValueError:
                continue
            nf.material_index = mat_idx
            nf[self.smooth_layer] = 1 if smooth else 0
            nf[self.custom_uv_layer] = 1 if (has_custom_uv and sub_uv is not None) else 0
            if has_custom_uv and sub_uv is not None:
                for src_l, dst_l in zip(f.loops, nf.loops):
                    dst_l[self.uv_layer].uv = src_l[sub_uv].uv.copy()
        sub.free()

    def add_box(self, cx, cy, cz, sx, sy, sz, mat_idx: int, bevel: float = 0.0,
                bevel_segs: int = 1, smooth: bool = False, rot_z: float = 0.0):
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        bmesh.ops.scale(sub, vec=(sx, sy, sz), verts=sub.verts)
        if bevel > 1e-5:
            b = min(bevel, min(sx, sy, sz) * 0.35)
            bmesh.ops.bevel(
                sub, geom=list(sub.edges), offset=b, segments=bevel_segs,
                affect="EDGES", clamp_overlap=True,
            )
        if abs(rot_z) > 1e-6:
            bmesh.ops.rotate(sub, matrix=Matrix.Rotation(rot_z, 3, "Z"), verts=sub.verts)
        bmesh.ops.translate(sub, vec=(cx, cy, cz), verts=sub.verts)
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True)

    def add_box_bounds(self, x0, x1, y0, y1, z0, z1, mat_idx: int, bevel: float = 0.0,
                       bevel_segs: int = 1, smooth: bool = False):
        self.add_box(
            0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1),
            x1 - x0, y1 - y0, z1 - z0,
            mat_idx, bevel=bevel, bevel_segs=bevel_segs, smooth=smooth,
        )

    def add_frustum_rect(self, rings, mat_idx: int, smooth: bool = False, cap_bottom=True, cap_top=True):
        """Loft rectangular/chamfered horizontal rings: list of (z, half_x, half_y, corner_chamfer)."""
        sub = bmesh.new()
        bm_rings = []
        for z, hx, hy, ch in rings:
            ch = max(0.0, min(ch, hx * 0.45, hy * 0.45))
            if ch > 1e-5:
                pts = [
                    (-hx + ch, -hy), (hx - ch, -hy),
                    (hx, -hy + ch), (hx, hy - ch),
                    (hx - ch, hy), (-hx + ch, hy),
                    (-hx, hy - ch), (-hx, -hy + ch),
                ]
            else:
                pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
            bm_rings.append([sub.verts.new((px, py, z)) for px, py in pts])

        n = len(bm_rings[0])
        if cap_bottom:
            sub.faces.new(list(reversed(bm_rings[0])))
        for r in range(len(bm_rings) - 1):
            r0, r1 = bm_rings[r], bm_rings[r + 1]
            for i in range(n):
                j = (i + 1) % n
                sub.faces.new([r0[i], r0[j], r1[j], r1[i]])
        if cap_top:
            sub.faces.new(bm_rings[-1])
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True)

    def add_loft(self, rings_xyz, mat_idx: int, smooth: bool = True,
                 cap_start: bool = True, cap_end: bool = True, closed_ring: bool = True):
        """Loft arbitrary 3D rings (all rings must have same vertex count)."""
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
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=cap_start and cap_end and closed_ring)

    def add_cylinder(self, cx, cy, z0, z1, r0, r1, sides, mat_idx: int,
                     smooth: bool = True, cap_bottom=True, cap_top=True):
        rings = [
            [(cx + r0 * math.cos(TAU * j / sides), cy + r0 * math.sin(TAU * j / sides), z0) for j in range(sides)],
            [(cx + r1 * math.cos(TAU * j / sides), cy + r1 * math.sin(TAU * j / sides), z1) for j in range(sides)],
        ]
        self.add_loft(rings, mat_idx, smooth=smooth, cap_start=cap_bottom, cap_end=cap_top)

    def add_tube(self, stations, sides, mat_idx: int, smooth: bool = True,
                 cap_start: bool = True, cap_end: bool = True,
                 oval_aspect: float = 1.0, ref_up=None):
        """Parallel-transport swept tube along stations = [(x, y, z, radius), ...]."""
        centers = [Vector(s[:3]) for s in stations]
        radii = [s[3] for s in stations]
        prev_u = Vector(ref_up) if ref_up is not None else Vector((0.0, 1.0, 0.0))
        rings = []
        for i, c in enumerate(centers):
            if i == 0:
                tang = (centers[1] - centers[0]).normalized()
            elif i == len(centers) - 1:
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
        self.add_loft(rings, mat_idx, smooth=smooth, cap_start=cap_start, cap_end=cap_end)

    def add_beam_between(self, p0, p1, width, depth, mat_idx: int, bevel: float = 0.004, bevel_segs: int = 1):
        """Create a cleanly beveled rectangular beam connecting two 3D points."""
        a, b = Vector(p0), Vector(p1)
        vec = b - a
        length = vec.length
        if length < 1e-5:
            return
        mid = 0.5 * (a + b)
        z_axis = vec / length
        ref = Vector((1.0, 0.0, 0.0)) if abs(z_axis.x) < 0.9 else Vector((0.0, 1.0, 0.0))
        x_axis = (ref - z_axis * ref.dot(z_axis)).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        rot = Matrix((
            (x_axis.x, y_axis.x, z_axis.x, 0.0),
            (x_axis.y, y_axis.y, z_axis.y, 0.0),
            (x_axis.z, y_axis.z, z_axis.z, 0.0),
            (0.0, 0.0, 0.0, 1.0),
        ))
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        bmesh.ops.scale(sub, vec=(depth, width, length), verts=sub.verts)
        if bevel > 1e-5:
            bmesh.ops.bevel(
                sub, geom=list(sub.edges), offset=min(bevel, min(width, depth) * 0.3),
                segments=bevel_segs, affect="EDGES", clamp_overlap=True,
            )
        bmesh.ops.transform(sub, matrix=Matrix.Translation(mid) @ rot, verts=sub.verts)
        self._finish_sub(sub, mat_idx, smooth=False, recalc_normals=True)

    def add_upward_water_grid(self, x0, x1, y0, y1, z, nx, ny, mat_idx: int,
                              ripple_amp: float = 0.0, ripple_centers=None):
        """Add a single-sided strictly upward-facing (+Z) water sheet (zero inverted normals)."""
        sub = bmesh.new()
        grid = []
        for iy in range(ny + 1):
            row = []
            ty = iy / ny
            py = y0 + (y1 - y0) * ty
            for ix in range(nx + 1):
                tx = ix / nx
                px = x0 + (x1 - x0) * tx
                dz = 0.0
                if ripple_amp > 0.0 and 0 < ix < nx and 0 < iy < ny:
                    edge_fade = math.sin(math.pi * tx) * math.sin(math.pi * ty)
                    if ripple_centers:
                        val = 0.0
                        for rx, ry in ripple_centers:
                            d = math.hypot(px - rx, py - ry)
                            val += math.sin(d * 11.0) * math.exp(-d * 0.45)
                        dz = ripple_amp * edge_fade * max(-1.0, min(1.0, val * 0.55))
                    else:
                        dz = ripple_amp * edge_fade * math.sin(px * 4.5 + py * 3.8)
                row.append(sub.verts.new((px, py, z + dz)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                # CCW from above -> strictly +Z normal!
                f = sub.faces.new([grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]])
                f.normal_update()
                if f.normal.z < 0.0:
                    f.normal_flip()
        self._finish_sub(sub, mat_idx, smooth=True, recalc_normals=False)

    def add_hollow_frame(self, ox0, ox1, oy0, oy1, ix0, ix1, iy0, iy1, z0, z1,
                         mat_idx: int, bevel: float = 0.0, bevel_segs: int = 1):
        """Build a clean mitered hollow rectangular frame as 4 non-overlapping mitered trapezoids."""
        # 4 mitered quads around perimeter, extruded smoothly with clean bevels
        outer = [(ox0, oy0), (ox1, oy0), (ox1, oy1), (ox0, oy1)]
        inner = [(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)]
        sub = bmesh.new()
        b_out = [sub.verts.new((x, y, z0)) for x, y in outer]
        t_out = [sub.verts.new((x, y, z1)) for x, y in outer]
        b_in = [sub.verts.new((x, y, z0)) for x, y in inner]
        t_in = [sub.verts.new((x, y, z1)) for x, y in inner]
        for i in range(4):
            j = (i + 1) % 4
            # Outer wall
            sub.faces.new([b_out[i], b_out[j], t_out[j], t_out[i]])
            # Inner wall
            sub.faces.new([b_in[j], b_in[i], t_in[i], t_in[j]])
            # Top cap
            sub.faces.new([t_out[i], t_out[j], t_in[j], t_in[i]])
            # Bottom cap
            sub.faces.new([b_out[j], b_out[i], b_in[i], b_in[j]])
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        if bevel > 1e-5:
            # Bevel top & vertical corner edges for crisp architectural concrete chamfers
            top_edges = [e for e in sub.edges if all(v.co.z > z1 - 1e-4 for v in e.verts)]
            vert_edges = [e for e in sub.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.01]
            bmesh.ops.bevel(
                sub, geom=list(set(top_edges + vert_edges)),
                offset=min(bevel, (z1 - z0) * 0.3), segments=bevel_segs,
                affect="EDGES", clamp_overlap=True,
            )
        self._finish_sub(sub, mat_idx, smooth=False, recalc_normals=True)

    def add_ellipsoid(self, cx, cy, cz, rx, ry, rz, segs, rings, mat_idx: int,
                      smooth: bool = True, noise_fn=None):
        """Create an organically modulated smooth ellipsoid (used for portraits, foliage, foam)."""
        sub = bmesh.new()
        ring_verts = []
        v_bot = sub.verts.new((cx, cy, cz - rz))
        for r in range(1, rings):
            phi = -math.pi * 0.5 + math.pi * r / rings
            cphi, sphi = math.cos(phi), math.sin(phi)
            row = []
            for s in range(segs):
                th = TAU * s / segs
                dx = rx * cphi * math.cos(th)
                dy = ry * cphi * math.sin(th)
                dz = rz * sphi
                if noise_fn is not None:
                    dx, dy, dz = noise_fn(dx, dy, dz, th, phi)
                row.append(sub.verts.new((cx + dx, cy + dy, cz + dz)))
            ring_verts.append(row)
        v_top = sub.verts.new((cx, cy, cz + rz))
        if noise_fn is not None:
            dx, dy, dz = noise_fn(0.0, 0.0, -rz, 0.0, -math.pi * 0.5)
            v_bot.co = Vector((cx + dx, cy + dy, cz + dz))
            dx, dy, dz = noise_fn(0.0, 0.0, rz, 0.0, math.pi * 0.5)
            v_top.co = Vector((cx + dx, cy + dy, cz + dz))

        for s in range(segs):
            sn = (s + 1) % segs
            sub.faces.new([v_bot, ring_verts[0][sn], ring_verts[0][s]])
        for r in range(len(ring_verts) - 1):
            r0, r1 = ring_verts[r], ring_verts[r + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                sub.faces.new([r0[s], r0[sn], r1[sn], r1[s]])
        for s in range(segs):
            sn = (s + 1) % segs
            sub.faces.new([ring_verts[-1][s], ring_verts[-1][sn], v_top])
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True)

    def add_prism_poly(self, poly_xy, z0: float, z1: float, mat_idx: int,
                       bevel: float = 0.0, bevel_segs: int = 1, smooth: bool = False):
        """Extrude a clean simple 2D polygon (CCW) from z0 to z1 with crisp architectural edge bevels."""
        sub = bmesh.new()
        bot = [sub.verts.new((px, py, z0)) for px, py in poly_xy]
        top = [sub.verts.new((px, py, z1)) for px, py in poly_xy]
        n = len(poly_xy)
        sub.faces.new(list(reversed(bot)))
        for i in range(n):
            j = (i + 1) % n
            sub.faces.new([bot[i], bot[j], top[j], top[i]])
        sub.faces.new(top)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        # Triangulate non-convex top/bottom caps before beveling so concave L-corners stay clean!
        bmesh.ops.triangulate(sub, faces=[f for f in sub.faces if len(f.verts) > 4], quad_method="BEAUTY", ngon_method="EAR_CLIP")
        if bevel > 1e-5:
            # Bevel perimeter silhouette edges (exclude internal diagonal cap edges)
            perim_edges = [
                e for e in sub.edges
                if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < 0.85
            ]
            if perim_edges:
                bmesh.ops.bevel(
                    sub, geom=perim_edges, offset=min(bevel, (z1 - z0) * 0.30),
                    segments=bevel_segs, affect="EDGES", clamp_overlap=True,
                )
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True)

    def add_uv_grid(self, grid_pts, grid_uvs, mat_idx: int, smooth: bool = True, expected_normal=None):
        """Add an open single-sided quad surface with exact authored per-vertex UVs."""
        sub = bmesh.new()
        uv_l = sub.loops.layers.uv.new("UVMap")
        nv = len(grid_pts) - 1
        nu = len(grid_pts[0]) - 1
        v_grid = [[sub.verts.new(p) for p in row] for row in grid_pts]
        exp_n = Vector(expected_normal).normalized() if expected_normal is not None else None
        for iv in range(nv):
            for iu in range(nu):
                quad_v = [v_grid[iv][iu], v_grid[iv][iu + 1], v_grid[iv + 1][iu + 1], v_grid[iv + 1][iu]]
                quad_uv = [grid_uvs[iv][iu], grid_uvs[iv][iu + 1], grid_uvs[iv + 1][iu + 1], grid_uvs[iv + 1][iu]]
                try:
                    f = sub.faces.new(quad_v)
                except ValueError:
                    continue
                f.normal_update()
                if exp_n is not None and f.normal.dot(exp_n) < 0.0:
                    f.normal_flip()
                    # Re-map UVs matching vertex order after flip
                    v_to_uv = {v: uv for v, uv in zip(quad_v, quad_uv)}
                    for loop in f.loops:
                        loop[uv_l].uv = v_to_uv[loop.vert]
                else:
                    for loop, uv in zip(f.loops, quad_uv):
                        loop[uv_l].uv = uv
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=False, has_custom_uv=True)

    def add_uv_loft(self, rings_xyz, rings_v, mat_idx: int, smooth: bool = True,
                    apex_top=None, cap_start: bool = False):
        """Loft closed tubular rings with exact seamless U in [0,1] around ring and V = rings_v[r]."""
        sub = bmesh.new()
        uv_l = sub.loops.layers.uv.new("UVMap")
        bm_rings = [[sub.verts.new(p) for p in ring] for ring in rings_xyz]
        n = len(bm_rings[0])
        if cap_start and n >= 3:
            fb = sub.faces.new(list(reversed(bm_rings[0])))
            for k, loop in enumerate(fb.loops):
                loop[uv_l].uv = (k / n, rings_v[0])
        for r in range(len(bm_rings) - 1):
            r0, r1 = bm_rings[r], bm_rings[r + 1]
            v0, v1 = rings_v[r], rings_v[r + 1]
            for i in range(n):
                j = (i + 1) % n
                u0, u1 = i / n, (i + 1) / n
                try:
                    f = sub.faces.new([r0[i], r0[j], r1[j], r1[i]])
                except ValueError:
                    continue
                for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv_l].uv = uv
        if apex_top is not None:
            v_top = sub.verts.new(apex_top)
            r_last = bm_rings[-1]
            v_prev = rings_v[-1]
            for i in range(n):
                j = (i + 1) % n
                u0, u1 = i / n, (i + 1) / n
                try:
                    f = sub.faces.new([r_last[i], r_last[j], v_top])
                except ValueError:
                    continue
                for loop, uv in zip(f.loops, ((u0, v_prev), (u1, v_prev), (0.5 * (u0 + u1), 1.0))):
                    loop[uv_l].uv = uv
        self._finish_sub(sub, mat_idx, smooth=smooth, recalc_normals=True, has_custom_uv=True)

    def build_object(self, name: str, collection: bpy.types.Collection,
                     materials: list[bpy.types.Material]) -> bpy.types.Object:
        # Clamp tiny floating-point negatives at Z=0 cleanly
        z_min = min(v.co.z for v in self.bm.verts)
        if abs(z_min) < 1e-4:
            for v in self.bm.verts:
                if v.co.z < 0.0:
                    v.co.z = 0.0
        elif z_min < 0.0:
            # Shift up so Z_min == 0.000 strictly
            for v in self.bm.verts:
                v.co.z -= z_min

        # Capture smooth flags, materials & custom-UV flags before converting to mesh
        smooth_flags = [bool(f[self.smooth_layer]) for f in self.bm.faces]
        mat_indices = [f.material_index for f in self.bm.faces]
        custom_uv_flags = [bool(f[self.custom_uv_layer]) for f in self.bm.faces]

        data = bpy.data.meshes.new(name)
        self.bm.to_mesh(data)
        self.bm.free()

        for mat in materials:
            data.materials.append(mat)
        for poly, m_idx, sm in zip(data.polygons, mat_indices, smooth_flags):
            poly.material_index = m_idx
            poly.use_smooth = sm

        # Preserve authored custom UVs (waterfalls/jets/foam) & assign world-meter UV0 (1.0 UV = 1.0 m) elsewhere
        uv_layer = data.uv_layers.get("UVMap") or data.uv_layers.new(name="UVMap")
        uv_data = uv_layer.data
        for poly, has_uv in zip(data.polygons, custom_uv_flags):
            if has_uv:
                continue
            n = poly.normal
            if abs(n.z) > 0.70:
                for li in poly.loop_indices:
                    co = data.vertices[data.loops[li].vertex_index].co
                    uv_data[li].uv = (co.x, co.y)
            else:
                tang = Vector((-n.y, n.x, 0.0))
                if tang.length < 1e-6:
                    tang = Vector((1.0, 0.0, 0.0))
                else:
                    tang.normalize()
                for li in poly.loop_indices:
                    co = data.vertices[data.loops[li].vertex_index].co
                    uv_data[li].uv = (tang.dot(co), co.z)

        data.update()
        if data.validate(verbose=True):
            raise RuntimeError(f"Mesh validation failed (repaired geometry) for {name}!")

        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        return obj


# ---------------------------------------------------------------------------
# ASSET 1: str_equad_fountain (Epstein Plaza Stepped Cascading Fountain)
# ---------------------------------------------------------------------------
def build_equad_fountain(mb: MeshBuilder):
    """Build the photo-accurate 10.40 x 10.40 m 2-fold symmetric Epstein Family Plaza Fountain.

    Matches real USC reference photos (gsv6_fountain_closeup, ohe12_fountain_closeup, step_19_shot_3):
      - Clean light-grey smooth precast concrete curb (10.40 x 10.40 m, 0.34 m wide, 0.20 m tall)
      - Dark mottled river-pebble aggregate basin floor (Z = 0.04 m) + flush 1.20 x 1.20 m West corner pump pad
      - Translucent main basin water surface at Z = 0.14 m
      - Exact 2-fold 180-deg symmetric cantilevered mossy-ochre stone slabs (Tier 3 upper 2.85 m square jet trays,
        Tier 2 broad mid-level L-platforms + central cascade weir, Tier 1.5 long parallel spill bars & outer ledges,
        Tier 1 signature 0.85 m square corner catch-blocks) over deeply recessed dark wet pedestals (0.50 m inset)
      - Continuous parabolic translucent waterfall curtains along EVERY overhanging slab lip (clean UV u=length_m, v=0..1)
      - Razor-thin flat wavy continuous translucent foam bands at every impact line (ZERO icospheres, ZERO stick tubes!)
      - 18 realistic soft rounded aerated bubbling vertical jets (2 x 3x3 grid, spacing 0.54 m, H = 0.46..0.64 m,
        v=0..1 nozzle-to-crest UV + base foam collars + crossed internal feathery fins) on flush stainless nozzles
      - Hidden slim recessed under-slab LED light bars tucked strictly underneath overhangs (ZERO floor disc lights!)

    Material slots (preserving exact UE LookDev / VFX contract):
      0: FountainConcrete    (smooth light-grey precast concrete outer curb & flush West corner pump pad)
      1: FountainWetStone    (warm mossy-ochre cantilevered architectural stone slabs)
      2: FountainBasinFloor  (dark river-pebble aggregate basin floor & recessed dark wet supporting pedestals)
      3: FountainWater       (translucent basin/tray water sheets & continuous parabolic waterfall curtains -> _Glass)
      4: FountainFoamWater   (18 translucent aerated bubbling jets & razor-thin flat wavy foam bands -> _Glass)
      5: FountainNozzleMetal (18 flush brushed stainless nozzle rings, floor grates, under-slab LED housings)
      6: FountainLampGlow    (slim recessed hidden under-slab LED strip lenses)
    """
    M_CONC, M_WET, M_FLOOR, M_WATER, M_FOAM, M_METAL, M_GLOW = 0, 1, 2, 3, 4, 5, 6

    # 1. Outer square basin curb: 10.40 x 10.40 m outer, 0.34 m wide (inner 9.72 x 9.72 m), Z = 0.00..0.20 m
    mb.add_hollow_frame(-5.20, 5.20, -5.20, 5.20, -4.86, 4.86, -4.86, 4.86, 0.00, 0.20, M_CONC, bevel=0.014, bevel_segs=2)
    # Subtle inner wet dark waterline band flush inside curb (Z = 0.04..0.155 m, 1 cm proud -> zero coplanar overlap)
    mb.add_hollow_frame(-4.86, 4.86, -4.86, 4.86, -4.85, 4.85, -4.85, 4.85, 0.04, 0.155, M_FLOOR, bevel=0.004)
    # Crisp precast expansion control joints on curb top every 2.60 m
    for pos in (-2.60, 0.0, 2.60):
        for sgn in (-1.0, 1.0):
            mb.add_box(pos, sgn * 5.03, 0.201, 0.006, 0.312, 0.003, M_FLOOR)
            mb.add_box(sgn * 5.03, pos, 0.201, 0.312, 0.006, 0.003, M_FLOOR)

    # 2. Dark mottled river-pebble aggregate basin floor (Z = 0.00..0.04 m)
    mb.add_box_bounds(-4.86, 4.86, -4.86, 4.86, 0.00, 0.04, M_FLOOR)

    # Subtle flush 1.20 x 1.20 m smooth concrete corner pump pad at West corner (-X, -Y) matching gsv6 & ohe12
    mb.add_box_bounds(-4.85, -3.65, -4.85, -3.65, 0.04, 0.115, M_CONC, bevel=0.008)
    # Subtle flush stainless access plate & two inconspicuous return drain grates
    mb.add_box(-4.25, -4.25, 0.117, 0.30, 0.30, 0.005, M_METAL, bevel=0.001)
    for dx, dy in ((4.22, 4.18), (4.22, -4.18)):
        mb.add_box(dx, dy, 0.043, 0.26, 0.26, 0.006, M_METAL, bevel=0.002)
        for k in range(-2, 3):
            mb.add_box(dx + k * 0.042, dy, 0.047, 0.012, 0.20, 0.003, M_FLOOR)

    # 3. Main translucent basin water surface at Z = 0.140 m (single-sheet strictly +Z normal)
    Z_BASIN_WATER = 0.140
    basin_ripples = [(-1.48, 1.12), (1.48, -1.12), (-3.5, 0.2), (3.5, -0.2), (0.0, 3.5), (0.0, -3.5)]
    mb.add_upward_water_grid(-4.855, 4.855, -4.855, 4.855, Z_BASIN_WATER, 24, 24, M_WATER,
                             ripple_amp=0.003, ripple_centers=basin_ripples)

    # Registry of all horizontal receiving water surfaces (list of (rects_xy, z_water)) for exact curtain termination
    water_surfaces: list[tuple[list[tuple[float, float, float, float]], float]] = []

    def get_receiving_water_z(px: float, py: float, z_from: float) -> float:
        best = Z_BASIN_WATER
        for rects, zw in water_surfaces:
            if zw >= z_from - 0.02:
                continue
            for rx0, rx1, ry0, ry1 in rects:
                if rx0 <= px <= rx1 and ry0 <= py <= ry1:
                    if zw > best:
                        best = zw
        return best

    # Helper: rectangular cantilevered mossy-ochre stone slab + recessed dark pedestal + glossy top water sheet
    def add_rect_slab(x0, x1, y0, y1, z_bot, z_top, ped_inset=(0.45, 0.45, 0.45, 0.45),
                      rim_width=0.0, rim_depth=0.044, water_ripple=0.0025, register_water=True,
                      water_subdiv=None, ripple_centers=None):
        # Recessed dark wet supporting pedestal down to basin floor Z = 0.04 m
        px0, px1 = x0 + ped_inset[0], x1 - ped_inset[1]
        py0, py1 = y0 + ped_inset[2], y1 - ped_inset[3]
        if px1 > px0 + 0.10 and py1 > py0 + 0.10 and z_bot > 0.045:
            mb.add_box_bounds(px0, px1, py0, py1, 0.04, z_bot, M_FLOOR, bevel=0.008)

        if rim_width > 1e-4:
            # Upper jet tray: solid lower slab + wide flat weir rim + recessed ~3.9 cm dark wet flooded inner pan
            # Deep dark wet stone pan floor clearly beneath the brimming water surface makes reflection & depth pop!
            pan_floor_top = z_top - 0.035  # 3.5 cm below weir rim (3.9 cm below brimming water at z_top + 0.004)
            mb.add_box_bounds(x0, x1, y0, y1, z_bot, z_top - rim_depth, M_WET, bevel=0.012, bevel_segs=2)
            mb.add_hollow_frame(x0, x1, y0, y1, x0 + rim_width, x1 - rim_width, y0 + rim_width, y1 - rim_width,
                                z_top - rim_depth, z_top, M_WET, bevel=0.006, bevel_segs=2)
            # Dark wet aggregate inner pan floor + slim dark wet inner wall liner (zero dry-beige concrete floor look!)
            mb.add_box_bounds(x0 + rim_width, x1 - rim_width, y0 + rim_width, y1 - rim_width,
                              z_top - rim_depth, pan_floor_top, M_FLOOR)
            mb.add_hollow_frame(x0 + rim_width, x1 - rim_width, y0 + rim_width, y1 - rim_width,
                                x0 + rim_width + 0.010, x1 - rim_width - 0.010,
                                y0 + rim_width + 0.010, y1 - rim_width - 0.010,
                                pan_floor_top, z_top - 0.004, M_FLOOR)
        else:
            # Clean cantilevered solid mossy-ochre slab
            mb.add_box_bounds(x0, x1, y0, y1, z_bot, z_top, M_WET, bevel=0.010, bevel_segs=2)

        # Glossy shallow water sheet brimming across top of slab
        zw = z_top + 0.004
        if water_subdiv is not None:
            nx, ny = water_subdiv
        else:
            nx = max(4, int(round((x1 - x0) * 3.0)))
            ny = max(4, int(round((y1 - y0) * 3.0)))
        mb.add_upward_water_grid(x0 + 0.025, x1 - 0.025, y0 + 0.025, y1 - 0.025, zw, nx, ny, M_WATER,
                                 ripple_amp=water_ripple, ripple_centers=ripple_centers)
        if register_water:
            water_surfaces.append(([(x0, x1, y0, y1)], zw))
        return zw

    # 4. Exact 2-Fold 180-deg Symmetric Cantilevered Mossy-Ochre Stone Slabs
    # -----------------------------------------------------------------------
    # TIER 3: TWO diagonally offset 2.85 x 2.85 m Upper Square Jet Trays (Z_top = 0.88 m, thickness 0.20 m -> 0.68..0.88)
    # Centered at (-1.48, +1.12) and (+1.48, -1.12) -> exact 2.85 m squares with clean 0.11 m central shadow gap (zero Z-fight!)
    T3_CENTERS = ((-1.48, 1.12), (1.48, -1.12))
    T3_HALF = 1.425
    for cx, cy in T3_CENTERS:
        tray_nozzles = [(cx + ix * 0.54, cy + iy * 0.54) for iy in (-1, 0, 1) for ix in (-1, 0, 1)]
        add_rect_slab(
            cx - T3_HALF, cx + T3_HALF, cy - T3_HALF, cy + T3_HALF,
            z_bot=0.68, z_top=0.88,
            ped_inset=(0.50, 0.50, 0.50, 0.50),  # Deep dramatic 0.50 m overhang on ALL 4 sides!
            rim_width=0.22, rim_depth=0.044, water_ripple=0.0042,
            water_subdiv=(14, 14), ripple_centers=tray_nozzles,
        )

    # TIER 2: TWO Broad Cantilevered Mid-Level L-Platforms (Z_top = 0.56 m, thickness 0.18 m -> 0.38..0.56 m)
    # Built as strictly convex rectangular boxes (ZERO concave N-gon bevel triangulation shards!)
    for sign in (1.0, -1.0):
        # Recessed dark wet supporting pedestals inset 0.42 m from free outer edges
        if sign > 0:
            mb.add_box_bounds(-3.35, -0.35, -1.78, 0.45, 0.38, 0.56, M_WET, bevel=0.010, bevel_segs=2)
            mb.add_box_bounds(-3.35, -2.38, 0.44, 2.05, 0.38, 0.56, M_WET, bevel=0.010, bevel_segs=2)
            mb.add_box_bounds(-2.93, -0.77, -1.36, 0.25, 0.04, 0.38, M_FLOOR, bevel=0.008)
            mb.add_box_bounds(-2.93, -2.42, 0.25, 1.63, 0.04, 0.38, M_FLOOR, bevel=0.008)
            # Two clean non-overlapping glossy water sheets matching exact L-footprint
            mb.add_upward_water_grid(-3.32, -0.38, -1.75, 0.43, 0.564, 10, 8, M_WATER, ripple_amp=0.0025)
            mb.add_upward_water_grid(-3.32, -2.40, 0.43, 2.02, 0.564, 4, 6, M_WATER, ripple_amp=0.0025)
            water_surfaces.append(([(-3.35, -0.35, -1.78, 0.45), (-3.35, -2.38, 0.45, 2.05)], 0.564))
        else:
            mb.add_box_bounds(0.35, 3.35, -0.45, 1.78, 0.38, 0.56, M_WET, bevel=0.010, bevel_segs=2)
            mb.add_box_bounds(2.38, 3.35, -2.05, -0.44, 0.38, 0.56, M_WET, bevel=0.010, bevel_segs=2)
            mb.add_box_bounds(0.77, 2.93, -0.25, 1.36, 0.04, 0.38, M_FLOOR, bevel=0.008)
            mb.add_box_bounds(2.42, 2.93, -1.63, -0.25, 0.04, 0.38, M_FLOOR, bevel=0.008)
            mb.add_upward_water_grid(0.38, 3.32, -0.43, 1.75, 0.564, 10, 8, M_WATER, ripple_amp=0.0025)
            mb.add_upward_water_grid(2.40, 3.32, -2.02, -0.43, 0.564, 4, 6, M_WATER, ripple_amp=0.0025)
            water_surfaces.append(([(0.35, 3.35, -0.45, 1.78), (2.38, 3.35, -2.05, -0.45)], 0.564))

    # Central Intermediate Cascade Weir between the two upper trays (visible center of step_19_shot_3.png!)
    # Z_top = 0.52 m (4 cm step cleanly below Tier 2's 0.56 m -> zero coplanar overlap at x = +/-0.35)
    add_rect_slab(-0.35, 0.35, -1.62, 1.62, z_bot=0.36, z_top=0.52, ped_inset=(0.08, 0.08, 0.40, 0.40))

    # TIER 1.5: TWO Long Low Parallel Spill Bars (Z_top = 0.40 m, thickness 0.16 m -> 0.24..0.40 m)
    # Framing North & South opposite sides cleanly (gsv6, ohe12 right foreground, step_19_shot_3 foreground!)
    add_rect_slab(-1.65, 2.65, 1.88, 3.40, z_bot=0.24, z_top=0.40, ped_inset=(0.38, 0.38, 0.36, 0.38))
    add_rect_slab(-2.65, 1.65, -3.40, -1.88, z_bot=0.24, z_top=0.40, ped_inset=(0.38, 0.38, 0.38, 0.36))

    # Flanking Low Outer Side Spill Ledges (Z_top = 0.34 m -> 0.20..0.34 m, peeking cleanly below Tier 2 outer wings)
    add_rect_slab(-3.92, -3.05, -1.18, 1.55, z_bot=0.20, z_top=0.34, ped_inset=(0.30, 0.08, 0.30, 0.30))
    add_rect_slab(3.05, 3.92, -1.55, 1.18, z_bot=0.20, z_top=0.34, ped_inset=(0.08, 0.30, 0.30, 0.30))

    # TIER 1: TWO Small Square Catch-Blocks (0.85 x 0.85 m, Z_top = 0.32 m -> 0.17..0.32 m)
    # Signature foreground corner catch-block seen in gsv6 & ohe12 right beside the long parallel spill bar!
    add_rect_slab(-2.85, -2.00, 2.35, 3.20, z_bot=0.17, z_top=0.32, ped_inset=(0.18, 0.18, 0.18, 0.18))
    add_rect_slab(2.00, 2.85, -3.20, -2.35, z_bot=0.17, z_top=0.32, ped_inset=(0.18, 0.18, 0.18, 0.18))

    # 5. Hidden Slim Recessed Under-Slab LED Light Bars (FountainNozzleMetal + FountainLampGlow)
    # Tucked strictly UNDERNEATH cantilevered overhangs facing down/out — ZERO floor dinner plates!
    def add_underslab_led(p0, p1, z_soffit):
        a = Vector((p0[0], p0[1], 0.0))
        b = Vector((p1[0], p1[1], 0.0))
        mid = 0.5 * (a + b)
        vec = b - a
        span = vec.length
        if span < 0.25:
            return
        rot_z = math.atan2(vec.y, vec.x)
        # Slim recessed brushed stainless channel housing (0.056 m wide x 0.020 m tall) tucked flush under soffit
        mb.add_box(mid.x, mid.y, z_soffit - 0.011, span, 0.056, 0.020, M_METAL, bevel=0.002, rot_z=rot_z)
        # Slim downward-facing luminous diffuser bar (0.040 m wide x 0.008 m tall)
        mb.add_box(mid.x, mid.y, z_soffit - 0.023, span - 0.03, 0.040, 0.008, M_GLOW, rot_z=rot_z)

    # Under Tier 3 overhangs (Z_soffit = 0.68 m, inset 0.35 m behind outer lip, right in front of recessed dark pedestal)
    for cx, cy in T3_CENTERS:
        off = T3_HALF - 0.35  # 1.075 m from tray center
        hspan = 0.88
        add_underslab_led((cx - hspan, cy - off), (cx + hspan, cy - off), 0.68)
        add_underslab_led((cx - hspan, cy + off), (cx + hspan, cy + off), 0.68)
        add_underslab_led((cx - off, cy - hspan), (cx - off, cy + hspan), 0.68)
        add_underslab_led((cx + off, cy - hspan), (cx + off, cy + hspan), 0.68)
    # Under Tier 2 main overhangs (Z_soffit = 0.38 m)
    add_underslab_led((-2.75, -1.48), (-0.85, -1.48), 0.38)
    add_underslab_led((-3.05, -1.25), (-3.05, 1.45), 0.38)
    add_underslab_led((0.85, 1.48), (2.75, 1.48), 0.38)
    add_underslab_led((3.05, -1.45), (3.05, 1.25), 0.38)
    # Under Tier 1.5 long spill bar overhangs (Z_soffit = 0.24 m)
    add_underslab_led((-1.35, 3.12), (2.15, 3.12), 0.24)
    add_underslab_led((-2.15, -3.12), (1.35, -3.12), 0.24)

    # 6. Continuous Parabolic Waterfall Curtains (FountainWater) + Razor-Thin Wavy Foam Bands (FountainFoamWater)
    # Automatically segmented by exact receiving pool water elevation so every curtain lands cleanly with ZERO clipping!
    def add_curtain_and_foam_segment(a: Vector, b: Vector, out: Vector, z_slab_bot: float,
                                     z_bot: float, seed_val: float, out_arc: float):
        span = (b - a).length
        z_start = z_slab_bot + 0.012
        drop = z_start - z_bot
        if span < 0.16 or drop < 0.035:
            return
        along = (b - a) / span

        # A. Smooth Parabolic Continuous Waterfall Sheet (FountainWater -> _Glass)
        # 8..12 horizontal segments x 7 vertical arc segments, exact UV: u = length_m, v = 0..1 top-to-bottom!
        nu = max(8, min(12, int(round(span * 4.5))))
        nv = 7
        grid_pts = []
        grid_uvs = []
        for iv in range(nv + 1):
            tv = iv / nv
            z = z_start - drop * (tv ** 1.24)
            arc = 0.008 + out_arc * (tv ** 0.66)
            row_pts = []
            row_uvs = []
            for iu in range(nu + 1):
                tu = iu / nu
                u_m = tu * span
                # Delicate fine flow waviness (zero chunky wavy plastic curtain creases!)
                ripple = (
                    0.0026 * math.sin(u_m * 16.0 + seed_val)
                    + 0.0016 * math.cos(u_m * 28.0 + tv * 2.5 + seed_val * 1.7)
                ) * (0.20 + 0.80 * tv)
                pt = a + along * u_m + out * (arc + ripple)
                row_pts.append((pt.x, pt.y, z))
                row_uvs.append((u_m, tv))
            grid_pts.append(row_pts)
            grid_uvs.append(row_uvs)
        mb.add_uv_grid(grid_pts, grid_uvs, M_WATER, smooth=True, expected_normal=out)

        # B. Razor-Thin Flat Wavy Continuous Translucent Impact Foam Band (FountainFoamWater -> _Glass)
        # ~1.5 cm above receiving water surface, ~0.19 m wide with exact UV v=0 (inner), 0.5 (crest), 1.0 (outer)
        # so UE shader pow(sin(UV.y * pi), 2.2) dissolves ALL edges & lengthwise tips cleanly — ZERO hard puddles!
        nu_f = max(8, min(14, int(round(span * 5.0))))
        half_w_base = 0.095
        foam_pts = [[], [], []]  # 3 rows across band width (inner edge v=0, crest v=0.5, outer edge v=1)
        foam_uvs = [[], [], []]
        for iu in range(nu_f + 1):
            tu = iu / nu_f
            u_m = tu * span
            # Smooth organic width taper at ends + delicate lacy ripple along length
            end_fade = math.sin(math.pi * tu) ** 0.50
            w_mod = (0.80 + 0.20 * math.sin(u_m * 6.5 + seed_val * 2.1)
                     + 0.12 * math.cos(u_m * 14.0 - seed_val * 1.3)) * end_fade
            hw = max(0.022, half_w_base * w_mod)
            wiggle = 0.010 * math.sin(u_m * 8.5 + seed_val)
            center_xy = a + along * u_m + out * (0.008 + out_arc + 0.010 + wiggle)
            p_in = center_xy - out * (hw * 0.65)
            p_mid = center_xy
            p_out = center_xy + out * (hw * 1.30)
            # Razor-thin flat profile: 0.3 cm at edges, 1.3 cm peak at impact crest (strictly +Z!)
            foam_pts[0].append((p_in.x, p_in.y, z_bot + 0.003))
            foam_pts[1].append((p_mid.x, p_mid.y, z_bot + 0.013))
            foam_pts[2].append((p_out.x, p_out.y, z_bot + 0.003))
            # Taper crest UV to 0.0 right at the two endpoints so ribbon tips feather smoothly to zero opacity too
            v_mid = 0.0 if (iu == 0 or iu == nu_f) else 0.5
            foam_uvs[0].append((u_m, 0.0))
            foam_uvs[1].append((u_m, v_mid))
            foam_uvs[2].append((u_m, 1.0))
        mb.add_uv_grid(foam_pts, foam_uvs, M_FOAM, smooth=True, expected_normal=(0.0, 0.0, 1.0))

    def add_segmented_waterfall(p0, p1, outward_dir, z_slab_bot: float, seed_val: float, out_arc: float = 0.075):
        a = Vector((p0[0], p0[1], 0.0))
        b = Vector((p1[0], p1[1], 0.0))
        span = (b - a).length
        if span < 0.18:
            return
        along = (b - a) / span
        out = Vector((outward_dir[0], outward_dir[1], 0.0)).normalized()
        # Sample along edge every ~4 cm to detect exact receiving-pool elevation changes
        n_samp = max(16, int(math.ceil(span / 0.04)))
        z_samples = []
        for i in range(n_samp + 1):
            t = i / n_samp
            test_xy = a + along * (t * span) + out * (0.010 + out_arc)
            z_samples.append((t, get_receiving_water_z(test_xy.x, test_xy.y, z_slab_bot)))

        # Group contiguous intervals with identical receiving elevation (to within 2 mm)
        seg_start_t = z_samples[0][0]
        seg_z = z_samples[0][1]
        segments = []
        for i in range(1, len(z_samples)):
            ti, zi = z_samples[i]
            if abs(zi - seg_z) > 0.002:
                # Binary search exact transition between z_samples[i-1][0] and ti
                lo, hi = z_samples[i - 1][0], ti
                for _ in range(8):
                    mid = 0.5 * (lo + hi)
                    txy = a + along * (mid * span) + out * (0.010 + out_arc)
                    if abs(get_receiving_water_z(txy.x, txy.y, z_slab_bot) - seg_z) <= 0.002:
                        lo = mid
                    else:
                        hi = mid
                segments.append((seg_start_t, lo, seg_z))
                seg_start_t = hi
                seg_z = zi
        segments.append((seg_start_t, 1.0, seg_z))

        for k_seg, (t0, t1, z_bot) in enumerate(segments):
            # Inset 2 cm at outer ends so corner curtains meet cleanly without self-overlap
            s0 = a + along * (t0 * span + (0.025 if k_seg == 0 else 0.010))
            s1 = a + along * (t1 * span - (0.025 if k_seg == len(segments) - 1 else 0.010))
            if (s1 - s0).dot(along) > 0.16:
                add_curtain_and_foam_segment(s0, s1, out, z_slab_bot, z_bot, seed_val + k_seg * 1.37, out_arc)

    # Apply continuous parabolic waterfall curtains along EVERY overhanging slab lip on ALL 4 sides!
    # Tier 3 upper trays (both NW & SE — all 4 overhanging lips each)
    for idx_t3, (cx, cy) in enumerate(T3_CENTERS):
        x0, x1 = cx - T3_HALF, cx + T3_HALF
        y0, y1 = cy - T3_HALF, cy + T3_HALF
        s0 = 1.0 + idx_t3 * 5.0
        add_segmented_waterfall((x0, y0), (x1, y0), (0.0, -1.0), 0.68, s0 + 0.1, out_arc=0.088)
        add_segmented_waterfall((x0, y1), (x1, y1), (0.0,  1.0), 0.68, s0 + 1.2, out_arc=0.088)
        add_segmented_waterfall((x0, y0), (x0, y1), (-1.0, 0.0), 0.68, s0 + 2.3, out_arc=0.088)
        add_segmented_waterfall((x1, y0), (x1, y1), ( 1.0, 0.0), 0.68, s0 + 3.4, out_arc=0.088)

    # Tier 2 mid-level L-platforms (all exposed free overhanging lips — 180-deg symmetric!)
    # T2_SW free outer lips
    add_segmented_waterfall((-3.35, -1.78), (-0.35, -1.78), (0.0, -1.0), 0.38, 11.1, out_arc=0.082)
    add_segmented_waterfall((-3.35, -1.78), (-3.35,  2.05), (-1.0, 0.0), 0.38, 12.2, out_arc=0.078)
    add_segmented_waterfall((-3.35,  2.05), (-2.38,  2.05), (0.0,  1.0), 0.38, 13.3, out_arc=0.072)
    # T2_NE free outer lips (180-deg twin)
    add_segmented_waterfall(( 0.35,  1.78), ( 3.35,  1.78), (0.0,  1.0), 0.38, 14.1, out_arc=0.082)
    add_segmented_waterfall(( 3.35, -2.05), ( 3.35,  1.78), ( 1.0, 0.0), 0.38, 15.2, out_arc=0.078)
    add_segmented_waterfall(( 2.38, -2.05), ( 3.35, -2.05), (0.0, -1.0), 0.38, 16.3, out_arc=0.072)

    # Central Intermediate Cascade Weir (North & South spilling lips)
    add_segmented_waterfall((-0.34,  1.62), ( 0.34,  1.62), (0.0,  1.0), 0.36, 17.1, out_arc=0.075)
    add_segmented_waterfall((-0.34, -1.62), ( 0.34, -1.62), (0.0, -1.0), 0.36, 17.8, out_arc=0.075)

    # Tier 1.5 long low parallel spill bars (North & South — all 4 overhanging lips each!)
    for idx_b, (x0, x1, y0, y1) in enumerate(((-1.65, 2.65, 1.88, 3.40), (-2.65, 1.65, -3.40, -1.88))):
        sb = 20.0 + idx_b * 5.0
        add_segmented_waterfall((x0, y0), (x1, y0), (0.0, -1.0), 0.24, sb + 0.1, out_arc=0.068)
        add_segmented_waterfall((x0, y1), (x1, y1), (0.0,  1.0), 0.24, sb + 1.2, out_arc=0.068)
        add_segmented_waterfall((x0, y0), (x0, y1), (-1.0, 0.0), 0.24, sb + 2.3, out_arc=0.068)
        add_segmented_waterfall((x1, y0), (x1, y1), ( 1.0, 0.0), 0.24, sb + 3.4, out_arc=0.068)

    # Tier 1.5 flanking outer side ledges (West & East — 3 free outer lips each!)
    add_segmented_waterfall((-3.92, -1.18), (-3.92,  1.55), (-1.0, 0.0), 0.20, 31.1, out_arc=0.062)
    add_segmented_waterfall((-3.92, -1.18), (-3.05, -1.18), ( 0.0,-1.0), 0.20, 31.6, out_arc=0.060)
    add_segmented_waterfall((-3.92,  1.55), (-3.05,  1.55), ( 0.0, 1.0), 0.20, 32.1, out_arc=0.060)
    add_segmented_waterfall(( 3.92, -1.55), ( 3.92,  1.18), ( 1.0, 0.0), 0.20, 33.1, out_arc=0.062)
    add_segmented_waterfall(( 3.05,  1.18), ( 3.92,  1.18), ( 0.0, 1.0), 0.20, 33.6, out_arc=0.060)
    add_segmented_waterfall(( 3.05, -1.55), ( 3.92, -1.55), ( 0.0,-1.0), 0.20, 34.1, out_arc=0.060)

    # Tier 1 small square catch-blocks (0.85 x 0.85 m — all 4 overhanging lips each!)
    for idx_c, (x0, x1, y0, y1) in enumerate(((-2.85, -2.00, 2.35, 3.20), (2.00, 2.85, -3.20, -2.35))):
        sc = 40.0 + idx_c * 5.0
        add_segmented_waterfall((x0, y0), (x1, y0), (0.0, -1.0), 0.17, sc + 0.1, out_arc=0.052)
        add_segmented_waterfall((x0, y1), (x1, y1), (0.0,  1.0), 0.17, sc + 1.2, out_arc=0.052)
        add_segmented_waterfall((x0, y0), (x0, y1), (-1.0, 0.0), 0.17, sc + 2.3, out_arc=0.052)
        add_segmented_waterfall((x1, y0), (x1, y1), ( 1.0, 0.0), 0.17, sc + 3.4, out_arc=0.052)

    # 7. 18 Realistic Aerated Bubbling Vertical Jets (2 x 3x3 grid, spacing 0.54 m, H = 0.46..0.72 m)
    # Matching real USC photos (equad_overview_01, ohe_12_viterbi_2022_east_fountain, equad_fountain_01):
    #   - Organic varied heights across each 3x3 cluster (center & staggered inner jets tallest, outer staggered)
    #   - Flared bubbly base (r ~ 0.085..0.095 m) -> undulating multi-lobe frothy mid-column (r ~ 0.060..0.075 m)
    #     -> soft ruffled tapered frothy crown (NEVER uniform smooth sausages!)
    #   - Crisp low scalloped bubbling base collar ring on upper tray water (UV.y = 0 outer -> 0.5 crest -> 1 inner)
    #   - Subtle crossed curved frothy splash fins (UV.x = 0..1 across width, UV.y = 0..1 base-to-crest)
    def add_bubbling_jet(jx: float, jy: float, z_tray: float, height_m: float, seed_idx: int):
        rng = random.Random(2400 + seed_idx * 53)

        # A. Flush brushed stainless steel nozzle rooted cleanly into recessed dark wet pan floor (Z = 0.842..0.890 m)
        mb.add_cylinder(jx, jy, z_tray - 0.038, z_tray - 0.002, 0.042, 0.038, 16, M_METAL, smooth=True)
        mb.add_cylinder(jx, jy, z_tray - 0.002, z_tray + 0.010, 0.025, 0.021, 16, M_METAL, smooth=True)

        n_sides = 16
        ph1, ph2, ph3, ph4 = (
            rng.uniform(0.0, TAU),
            rng.uniform(0.0, TAU),
            rng.uniform(0.0, TAU),
            rng.uniform(0.0, TAU),
        )
        # Mid-column nominal radius (0.066..0.078 m); flared boiling base reaches ~0.088..0.100 m!
        r_mid = rng.uniform(0.066, 0.078)
        base_flare = rng.uniform(1.26, 1.38)
        sway_amp = rng.uniform(0.006, 0.014)
        lobe3_amp = rng.uniform(0.18, 0.26)
        lobe4_amp = rng.uniform(0.13, 0.19)
        lobe5_amp = rng.uniform(0.08, 0.13)
        # Per-jet organic billow surge locations so no two plumes have identical bulges!
        puff_f1 = rng.uniform(13.0, 19.0)
        puff_f2 = rng.uniform(22.0, 31.0)

        # B. 2 Subtle Crossed Curved Frothy Splash Fins (added BEFORE outer loft; UV.x = 0..1, UV.y = 0..1)
        # Protrude organically past the core silhouette with scalloped frothy bursts so plumes NEVER look like smooth cones!
        base_ang = rng.uniform(0.0, math.pi)
        fin_v_steps = [0.00, 0.10, 0.22, 0.36, 0.50, 0.64, 0.76, 0.86, 0.94, 1.00]
        fin_w_scales = [1.46, 1.32, 1.24, 1.18, 1.16, 1.08, 0.96, 0.76, 0.46, 0.16]
        for f_idx in range(2):
            ang = base_ang + f_idx * (math.pi * 0.5) + rng.uniform(-0.22, 0.22)
            dx, dy = math.cos(ang), math.sin(ang)
            nx_f, ny_f = -dy, dx
            f_pts = []
            f_uvs = []
            for vn, ws in zip(fin_v_steps, fin_w_scales):
                z = z_tray + 0.004 + height_m * vn
                sway_x = sway_amp * math.sin(vn * 4.8 + ph1) * vn
                sway_y = sway_amp * math.cos(vn * 4.3 + ph2) * vn
                # Scalloped asymmetric frothy burst edges (left vs right edge modulated independently!)
                w_left = 1.0 + 0.22 * math.sin(vn * 18.0 + ph3 + f_idx * 2.1) + 0.12 * math.cos(vn * 29.0 + ph1)
                w_right = 1.0 + 0.22 * math.cos(vn * 17.0 + ph4 - f_idx * 1.7) + 0.12 * math.sin(vn * 27.0 + ph2)
                bow = 0.015 * math.sin(vn * math.pi) * (1.0 if f_idx == 0 else -1.0)
                # 5 vertices across width for smooth curved normals (zero flat hard card look!)
                row_p = []
                row_u = []
                for u_val in (0.0, 0.25, 0.50, 0.75, 1.0):
                    s_x = (u_val - 0.5) * 2.0  # -1..+1
                    w_side = w_left if s_x < 0.0 else w_right
                    hw = r_mid * ws * w_side
                    curve_off = bow * (1.0 - s_x * s_x)
                    px = jx + sway_x + dx * (hw * s_x) + nx_f * curve_off
                    py = jy + sway_y + dy * (hw * s_x) + ny_f * curve_off
                    row_p.append((px, py, z))
                    row_u.append((u_val, vn))
                f_pts.append(row_p)
                f_uvs.append(row_u)
            mb.add_uv_grid(f_pts, f_uvs, M_FOAM, smooth=True, expected_normal=(nx_f, ny_f, 0.0))

        # C. Sculpted 16-Sided Turbulent Frothy Multi-Lobe Billowing Plume (clean UV.y = 0 base -> 1 crest tip!)
        # Flared boiling base (r ~ 0.088..0.100 m) -> billowy frothy mid-column with organic puffs -> tufted frothy crown
        profile = [
            (0.000, base_flare),
            (0.065, base_flare * 0.90),
            (0.155, 1.08),
            (0.265, 1.04),
            (0.385, 0.96),
            (0.510, 1.00),
            (0.635, 0.90),
            (0.750, 0.80),
            (0.845, 0.64),
            (0.920, 0.44),
            (0.968, 0.25),
        ]
        rings_xyz = []
        rings_v = []
        for v_n, r_sc in profile:
            z = z_tray + 0.004 + height_m * v_n
            sway_x = sway_amp * math.sin(v_n * 4.8 + ph1) * v_n
            sway_y = sway_amp * math.cos(v_n * 4.3 + ph2) * v_n
            # Pronounced organic vertical boiling surge puffs along column height (cauliflower foam silhouette!)
            vert_puff = (
                1.0
                + 0.14 * math.sin(v_n * puff_f1 + ph3)
                + 0.08 * math.cos(v_n * puff_f2 + ph4)
            )
            row = []
            for s in range(n_sides):
                th = TAU * s / n_sides
                # Strong multi-lobe turbulent frothy vertical crests & erupting side-puffs (zero smooth cone look!)
                lobe_env = 0.72 + 0.58 * math.sin(v_n * math.pi)
                soft_lobe = (
                    1.0
                    + lobe3_amp * math.sin(th * 3.0 + v_n * 9.5 + ph1) * lobe_env
                    + lobe4_amp * math.cos(th * 4.0 - v_n * 14.0 + ph2) * lobe_env
                    + lobe5_amp * math.sin(th * 5.0 + v_n * 19.0 + ph4) * (0.45 + 0.55 * v_n)
                ) * (1.0 - 0.25 * (v_n ** 5))
                r = max(0.010, r_mid * r_sc * vert_puff * soft_lobe)
                # Irregular tufted frothy crown height undulations
                z_ruffle = 0.020 * (v_n ** 1.6) * (1.0 - 0.75 * v_n) * (
                    0.65 * math.sin(th * 3.0 + ph2) + 0.35 * math.cos(th * 5.0 + ph3)
                )
                row.append((jx + sway_x + r * math.cos(th), jy + sway_y + r * math.sin(th), z + z_ruffle))
            rings_xyz.append(row)
            rings_v.append(v_n)
        apex_top = (
            jx + sway_amp * math.sin(4.8 + ph1),
            jy + sway_amp * math.cos(4.3 + ph2),
            z_tray + 0.004 + height_m,
        )
        mb.add_uv_loft(rings_xyz, rings_v, M_FOAM, smooth=True, apex_top=apex_top, cap_start=False)

        # D. Crisp Bubbling White Base Collar Ring hugging upper tray water (Z = 0.886..0.900 m, strictly +Z normal)
        # UV.y runs 0.0 (feathered scalloped outer edge) -> 0.44 (churning foam crest) -> 1.0 (tucked inside jet base)
        collar_spec = [
            (0.006, 0.168, 0.00),
            (0.014, 0.118, 0.44),
            (0.019, 0.086, 0.72),
            (0.011, 0.050, 1.00),
        ]
        c_pts = []
        c_uvs = []
        for z_off, r_c, v_c in collar_spec:
            row_p = []
            row_u = []
            for s in range(n_sides + 1):
                u_s = s / n_sides
                th = TAU * (s % n_sides) / n_sides
                wob = (
                    1.0
                    + 0.18 * math.sin(th * 4.0 + ph1)
                    + 0.12 * math.cos(th * 6.0 + ph2)
                    + 0.08 * math.sin(th * 3.0 + ph4)
                )
                r = r_c * wob
                row_p.append((jx + r * math.cos(th), jy + r * math.sin(th), z_tray + z_off))
                row_u.append((u_s, v_c))
            c_pts.append(row_p)
            c_uvs.append(row_u)
        mb.add_uv_grid(c_pts, c_uvs, M_FOAM, smooth=True, expected_normal=(0.0, 0.0, 1.0))

    # 2 x (3 x 3) = 18 bubbling vertical jets cleanly centered on both upper trays (spacing = 0.54 m!)
    # Distinct organic staggered heights (0.46 m .. 0.72 m): center & selected inner jets tallest, outer naturally varied!
    JET_HEIGHT_GRIDS = (
        # Tray 0 (West, (-1.48, +1.12)): rows iy = -1, 0, +1; cols ix = -1, 0, +1
        (
            (0.475, 0.615, 0.525),
            (0.585, 0.720, 0.645),
            (0.505, 0.565, 0.460),
        ),
        # Tray 1 (East, (+1.48, -1.12)): non-identical lively variation across second 3x3 cluster
        (
            (0.495, 0.575, 0.465),
            (0.635, 0.705, 0.595),
            (0.530, 0.650, 0.485),
        ),
    )
    jet_idx = 0
    for tray_i, (cx, cy) in enumerate(T3_CENTERS):
        h_grid = JET_HEIGHT_GRIDS[tray_i]
        for row_i, iy in enumerate((-1, 0, 1)):
            for col_i, ix in enumerate((-1, 0, 1)):
                jx = cx + ix * 0.54
                jy = cy + iy * 0.54
                add_bubbling_jet(jx, jy, 0.880, h_grid[row_i][col_i], jet_idx)
                jet_idx += 1


# ---------------------------------------------------------------------------
# ASSET 2: prop_tau_beta_pi_bent (Tau Beta Pi "Bent" Monument)
# ---------------------------------------------------------------------------
def build_tau_beta_pi_bent(mb: MeshBuilder):
    """Build the 1.75 m Tau Beta Pi 'Bent' Honor Society Monument (equad_lawn_vivian_01.jpg).

    +X = front face (bronze memorial plaque & front elevation of Bent trestle).
    Material slots:
      0: MonumentPlinthStone  (stepped light-buff architectural stone plinth)
      1: MonumentBlackGranite (tapered polished black granite trapezoidal pedestal)
      2: MonumentBronze       (recessed front plaque + 3D engineering trestle Bent)
    """
    M_STONE, M_GRANITE, M_BRONZE = 0, 1, 2

    # 1. Stepped light-buff square stone plinth (0.90 x 0.90 x 0.42 m, base shoe 0.94 x 0.94 m)
    mb.add_frustum_rect([
        (0.000, 0.470, 0.470, 0.012),
        (0.055, 0.470, 0.470, 0.012),
        (0.072, 0.450, 0.450, 0.012),
        (0.375, 0.450, 0.450, 0.012),
        (0.392, 0.460, 0.460, 0.014),
        (0.408, 0.460, 0.460, 0.014),
        (0.420, 0.425, 0.425, 0.014),
    ], M_STONE, smooth=False)

    # Recessed front bronze memorial plaque on +X face of stone plinth
    # Stone molding surround frame proud by 8 mm, bronze plaque tablet centered
    mb.add_box(0.454, 0.0, 0.228, 0.016, 0.356, 0.224, M_STONE, bevel=0.004, bevel_segs=2)
    # Beveled bronze plaque border & inset plate
    mb.add_box(0.462, 0.0, 0.228, 0.012, 0.328, 0.196, M_BRONZE, bevel=0.004, bevel_segs=2)
    mb.add_box(0.466, 0.0, 0.228, 0.008, 0.296, 0.164, M_GRANITE, bevel=0.002, bevel_segs=2)
    # 4 bronze corner mounting rosettes (circular domed studs)
    for sy in (-0.145, 0.145):
        for sz in (0.148, 0.308):
            mb.add_tube([(0.466, sy, sz, 0.010), (0.474, sy, sz, 0.008)], 12, M_BRONZE, smooth=True)
    # Raised miniature Bent glyph + sculpted relief bronze inscription lines
    mb.add_box(0.471, 0.0, 0.285, 0.006, 0.210, 0.016, M_BRONZE, bevel=0.002, bevel_segs=2)
    for lz, lw in ((0.262, 0.175), (0.244, 0.230), (0.226, 0.195), (0.208, 0.215), (0.190, 0.180), (0.172, 0.145)):
        mb.add_box(0.471, 0.0, lz, 0.005, lw, 0.008, M_BRONZE, bevel=0.001, bevel_segs=2)

    # 2. Tapered polished black granite trapezoidal pedestal (0.68 -> 0.50 m, Z = 0.42..1.10 m)
    mb.add_frustum_rect([
        (0.420, 0.365, 0.365, 0.014),
        (0.436, 0.368, 0.368, 0.014),
        (0.456, 0.365, 0.365, 0.014),
        (0.474, 0.340, 0.340, 0.014),
        (1.046, 0.250, 0.250, 0.014),
        (1.062, 0.262, 0.262, 0.014),
        (1.080, 0.262, 0.262, 0.014),
        (1.092, 0.246, 0.246, 0.014),
        (1.100, 0.230, 0.230, 0.014),
    ], M_GRANITE, smooth=False)

    # 3. 3D Bronze Tau Beta Pi "Bent" (Engineering Trestle Frame, Z = 1.10..1.75 m, height 0.65 m)
    # Beveled bronze mounting plinth & 4 hex anchor bolts with circular washers
    mb.add_frustum_rect([
        (1.100, 0.115, 0.225, 0.008),
        (1.124, 0.115, 0.225, 0.008),
        (1.136, 0.102, 0.212, 0.006),
    ], M_BRONZE, smooth=False)
    for bx in (-0.082, 0.082):
        for by in (-0.185, 0.185):
            mb.add_cylinder(bx, by, 1.132, 1.140, 0.015, 0.015, 12, M_BRONZE, smooth=True)
            mb.add_cylinder(bx, by, 1.140, 1.154, 0.010, 0.009, 6, M_BRONZE, smooth=False)

    # Stepped bolted base shoes for the two battered legs
    for sgn in (-1.0, 1.0):
        mb.add_box(0.0, sgn * 0.168, 1.156, 0.148, 0.092, 0.042, M_BRONZE, bevel=0.006, bevel_segs=2)
        mb.add_box(0.0, sgn * 0.162, 1.186, 0.132, 0.074, 0.022, M_BRONZE, bevel=0.004, bevel_segs=2)

    # Two battered flanged I-beam legs: bottom (y=±0.162, z=1.18) -> top (y=±0.100, z=1.665)
    # Each leg has front & back heavy beveled flanges + recessed structural web + rivet rows!
    for sgn in (-1.0, 1.0):
        p_bot = (0.0, sgn * 0.162, 1.180)
        p_top = (0.0, sgn * 0.100, 1.665)
        mb.add_beam_between(p_bot, p_top, 0.056, 0.044, M_BRONZE, bevel=0.004, bevel_segs=2)
        for fx in (-0.048, 0.048):
            mb.add_beam_between((fx, p_bot[1], p_bot[2]), (fx, p_top[1], p_top[2]),
                                0.064, 0.024, M_BRONZE, bevel=0.004, bevel_segs=2)
        mb.add_beam_between((0.0, sgn * 0.118, 1.545), (0.0, sgn * 0.225, 1.665),
                            0.036, 0.078, M_BRONZE, bevel=0.004, bevel_segs=2)
        # Rivet line along each battered leg web
        for kr in range(1, 7):
            tr = kr / 7.0
            ry = p_bot[1] * (1.0 - tr) + p_top[1] * tr
            rz = p_bot[2] * (1.0 - tr) + p_top[2] * tr
            mb.add_tube([(-0.064, ry, rz, 0.0065), (0.064, ry, rz, 0.0065)], 10, M_BRONZE, smooth=True)

    # Heavy overhanging horizontal trestle CAP BEAM (Z = 1.655..1.750 m, width 0.54 m along Y!)
    mb.add_box(0.0, 0.0, 1.678, 0.148, 0.490, 0.048, M_BRONZE, bevel=0.007, bevel_segs=2)
    mb.add_box(0.0, 0.0, 1.716, 0.128, 0.520, 0.034, M_BRONZE, bevel=0.006, bevel_segs=2)
    mb.add_frustum_rect([
        (1.728, 0.088, 0.278, 0.008),
        (1.740, 0.088, 0.278, 0.008),
        (1.750, 0.076, 0.266, 0.008),
    ], M_BRONZE, smooth=False)
    for sgn in (-1.0, 1.0):
        for fx in (-0.046, 0.046):
            mb.add_cylinder(fx, sgn * 0.245, 1.655, 1.728, 0.012, 0.012, 14, M_BRONZE, smooth=True)

    # Lower sill beam (Z = 1.245 m) & Mid girt beam (Z = 1.445 m) between battered legs
    mb.add_box(0.0, 0.0, 1.245, 0.104, 0.302, 0.036, M_BRONZE, bevel=0.005, bevel_segs=2)
    mb.add_box(0.0, 0.0, 1.445, 0.104, 0.256, 0.036, M_BRONZE, bevel=0.005, bevel_segs=2)

    # Crisp diagonal X-bracing bars in BOTH bays + central riveted cast-bronze gusset medallions!
    mb.add_beam_between((0.0, -0.142, 1.250), (0.0, 0.120, 1.440), 0.026, 0.072, M_BRONZE, bevel=0.003, bevel_segs=2)
    mb.add_beam_between((0.0, 0.142, 1.250), (0.0, -0.120, 1.440), 0.026, 0.072, M_BRONZE, bevel=0.003, bevel_segs=2)
    mb.add_beam_between((0.0, -0.120, 1.450), (0.0, 0.096, 1.658), 0.026, 0.072, M_BRONZE, bevel=0.003, bevel_segs=2)
    mb.add_beam_between((0.0, 0.120, 1.450), (0.0, -0.096, 1.658), 0.026, 0.072, M_BRONZE, bevel=0.003, bevel_segs=2)

    # Central cast-bronze boss medallions at both X intersections (facing +X & -X!)
    for cz_med in (1.345, 1.552):
        mb.add_tube([(-0.048, 0.0, cz_med, 0.038), (0.048, 0.0, cz_med, 0.038)], 24, M_BRONZE, smooth=True)
        mb.add_tube([(-0.056, 0.0, cz_med, 0.024), (0.056, 0.0, cz_med, 0.024)], 20, M_BRONZE, smooth=True)
        mb.add_tube([(-0.062, 0.0, cz_med, 0.011), (0.062, 0.0, cz_med, 0.011)], 14, M_BRONZE, smooth=True)

    # Rivet studs at structural gusset joints on +X and -X faces
    rivets = [
        (-0.145, 1.245), (0.145, 1.245), (-0.125, 1.445), (0.125, 1.445),
        (-0.104, 1.662), (0.104, 1.662), (0.0, 1.445), (0.0, 1.245),
        (-0.195, 1.678), (-0.095, 1.678), (0.0, 1.678), (0.095, 1.678), (0.195, 1.678),
    ]
    for ry, rz in rivets:
        mb.add_tube([(-0.078 if rz > 1.66 else -0.058, ry, rz, 0.009),
                     (0.078 if rz > 1.66 else 0.058, ry, rz, 0.009)], 12, M_BRONZE, smooth=True)


# ---------------------------------------------------------------------------
# ASSET 3: prop_graduates_sculpture (The Graduates by Pascal '82)
# ---------------------------------------------------------------------------
def build_graduates_sculpture(mb: MeshBuilder):
    """Build The Graduates stainless steel sculpture on curved C-arc bronze pedestal (~5.45 m).

    Matches equad_hedco_graduates_01.jpg:
      - Low square stone base plinth (1.40 x 1.40 x 0.25 m)
      - Sweeping C-shaped thick dark-bronze ribbon arc (Z = 0.25..2.56 m, R ~ 1.06 m)
      - Two slender faceted modernist stainless-steel graduates standing side-by-side
        on the upper cantilevered arm in folded angular academic gowns & mortarboards (~2.89 m tall).

    Material slots:
      0: SculpturePlinthStone (architectural light-grey square stone plinth)
      1: SculptureArcBronze   (sweeping curved dark-bronze/weathering-steel C-ribbon)
      2: SculptureStainless   (high-metallic faceted satin stainless-steel graduate figures)
    """
    M_STONE, M_ARC, M_STEEL = 0, 1, 2

    # 1. Low square stone base plinth (1.40 x 1.40 x 0.25 m)
    mb.add_frustum_rect([
        (0.000, 0.700, 0.700, 0.018),
        (0.228, 0.700, 0.700, 0.018),
        (0.250, 0.680, 0.680, 0.018),
    ], M_STONE, smooth=False)

    # Flush bronze anchor mounting saddle & bolts connecting plinth to belly of C-arc
    mb.add_box(0.0, 0.02, 0.278, 0.44, 0.56, 0.056, M_ARC, bevel=0.008, bevel_segs=2)
    for bx in (-0.175, 0.175):
        for by in (-0.21, 0.25):
            mb.add_cylinder(bx, by, 0.304, 0.324, 0.015, 0.013, 10, M_ARC, smooth=False)

    # 2. Sweeping thick C-shaped dark-bronze ribbon arc in Y-Z plane (Z = 0.25..2.56 m)
    arc_pts = []
    for k in range(10):
        t = k / 9.0
        y = -0.52 + 0.58 * t
        z = 0.42 - 0.08 * math.sin(t * math.pi * 0.5)
        arc_pts.append((y, z))
    cy_arc, cz_arc, r_arc = 0.06, 1.41, 1.07
    n_arc = 58
    for k in range(1, n_arc + 1):
        th = -math.pi * 0.5 + math.pi * (k / n_arc)
        arc_pts.append((cy_arc + r_arc * math.cos(th), cz_arc + r_arc * math.sin(th)))
    for k in range(1, 14):
        t = k / 13.0
        arc_pts.append((cy_arc - 0.56 * t, cz_arc + r_arc))

    # High-craft rounded-chamfer rectangular ribbon cross-section (16 pts around perimeter!)
    hx, ht, ch = 0.22, 0.102, 0.022
    sec_2d = []
    for cx_c, ct_c, a0 in (
        (hx - ch, -ht + ch, -math.pi * 0.5),
        (hx - ch, ht - ch, 0.0),
        (-hx + ch, ht - ch, math.pi * 0.5),
        (-hx + ch, -ht + ch, math.pi),
    ):
        for s_i in range(4):
            ang = a0 + (math.pi * 0.5) * (s_i / 3.0)
            sec_2d.append((cx_c + ch * math.cos(ang), ct_c + ch * math.sin(ang)))

    arc_rings = []
    for i, (py, pz) in enumerate(arc_pts):
        if i == 0:
            dy, dz = arc_pts[1][0] - py, arc_pts[1][1] - pz
        elif i == len(arc_pts) - 1:
            dy, dz = py - arc_pts[-2][0], pz - arc_pts[-2][1]
        else:
            dy, dz = arc_pts[i + 1][0] - arc_pts[i - 1][0], arc_pts[i + 1][1] - arc_pts[i - 1][1]
        ln = max(math.hypot(dy, dz), 1e-6)
        ty, tz = dy / ln, dz / ln
        ny, nz = -tz, ty
        scale_t = 0.65 + 0.35 * min(1.0, i / 7.0)
        ring = [(sx, py + ny * (st * scale_t), pz + nz * (st * scale_t)) for sx, st in sec_2d]
        arc_rings.append(ring)
    mb.add_loft(arc_rings, M_ARC, smooth=True, cap_start=True, cap_end=True)

    # Subtle recessed bronze structural collar bands along the C-arc
    for idx_b in (16, 36, 56, 72):
        py, pz = arc_pts[idx_b]
        dy = arc_pts[idx_b + 1][0] - arc_pts[idx_b - 1][0]
        dz = arc_pts[idx_b + 1][1] - arc_pts[idx_b - 1][1]
        ln = max(math.hypot(dy, dz), 1e-6)
        ny, nz = -dz / ln, dy / ln
        p_a = (0.0, py - ny * 0.090, pz - nz * 0.090)
        p_b = (0.0, py + ny * 0.090, pz + nz * 0.090)
        mb.add_beam_between(p_a, p_b, 0.392, 0.022, M_ARC, bevel=0.003, bevel_segs=2)

    # 3. Two Slender Faceted Modernist Stainless-Steel Graduate Figures (Pascal '82!)
    z_plat = cz_arc + r_arc + ht  # Top of cantilevered C-arm = 2.565 m

    def add_graduate_figure(gx, gy, z_base, fig_h, yaw_deg, seed_val):
        """Sculpt one slender angular folded-stainless-steel modernist graduate figure."""
        s = fig_h / 2.88
        cyaw, syaw = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

        def to_world(lx, ly, lz):
            return (gx + lx * cyaw - ly * syaw, gy + lx * syaw + ly * cyaw, z_base + lz * s)

        def add_faceted_loft(stations, cap_s=True, cap_e=True):
            rings = [[to_world(lx, ly, zr) for lx, ly in poly] for zr, poly in stations]
            mb.add_loft(rings, M_STEEL, smooth=False, cap_start=cap_s, cap_end=cap_e)

        # A. Welded base shoe + paired slender faceted steel leg/ankle supports (Z_rel = 0.00..0.40 m)
        mb.add_box(gx, gy, z_base + 0.014, 0.25, 0.29, 0.028, M_STEEL, bevel=0.004, bevel_segs=2,
                   rot_z=math.radians(yaw_deg))
        for ly_leg in (-0.068, 0.068):
            add_faceted_loft([
                (0.015, [(-0.048, ly_leg - 0.028), (0.055, ly_leg - 0.028), (0.062, ly_leg),
                         (0.055, ly_leg + 0.028), (-0.048, ly_leg + 0.028), (-0.054, ly_leg)]),
                (0.220, [(-0.040, ly_leg - 0.025), (0.046, ly_leg - 0.025), (0.052, ly_leg),
                         (0.046, ly_leg + 0.025), (-0.040, ly_leg + 0.025), (-0.045, ly_leg)]),
                (0.420, [(-0.036, ly_leg - 0.024), (0.040, ly_leg - 0.024), (0.044, ly_leg),
                         (0.040, ly_leg + 0.024), (-0.036, ly_leg + 0.024), (-0.040, ly_leg)]),
            ])

        # B. Tall richly pleated modernist academic gown (Z_rel = 0.34..2.28 m)
        # 24-point crisp alternating folded-sheet ridges and recessed vertical pleats!
        def gown_poly(z_rel, rx, ry, pleat_depth, skew_x=0.0):
            pts = []
            n_pts = 24
            for j in range(n_pts):
                ang = TAU * j / n_pts
                ridge = 1.0 + pleat_depth * (1.0 if j % 2 == 0 else -0.82)
                asym = 1.0 + 0.08 * math.sin(ang * 3.0 + seed_val + z_rel * 1.15)
                lx = skew_x + rx * ridge * asym * math.cos(ang)
                ly = ry * ridge * asym * math.sin(ang)
                pts.append((lx, ly))
            return pts

        gown_stations = [
            (0.34, gown_poly(0.34, 0.148, 0.196, 0.19, 0.012)),
            (0.54, gown_poly(0.54, 0.144, 0.190, 0.18, 0.008)),
            (0.78, gown_poly(0.78, 0.138, 0.180, 0.17, 0.004)),
            (1.04, gown_poly(1.04, 0.130, 0.168, 0.16, 0.002)),
            (1.28, gown_poly(1.28, 0.125, 0.160, 0.15, 0.004)),
            (1.52, gown_poly(1.52, 0.122, 0.156, 0.14, 0.008)),
            (1.74, gown_poly(1.74, 0.128, 0.174, 0.13, 0.010)),
            (1.94, gown_poly(1.94, 0.134, 0.194, 0.12, 0.012)),
            (2.14, gown_poly(2.14, 0.125, 0.215, 0.10, 0.005)),
            (2.28, gown_poly(2.28, 0.082, 0.125, 0.06, 0.0)),
        ]
        add_faceted_loft(gown_stations)

        # C. Dramatic multi-fold hanging triangular academic-gown sleeves on left & right sides!
        for side in (-1.0, 1.0):
            sleeve_stations = [
                (2.18, [(-0.07, side * 0.17), (0.08, side * 0.17), (0.09, side * 0.21),
                        (0.04, side * 0.24), (-0.01, side * 0.21), (-0.06, side * 0.24)]),
                (1.96, [(-0.08, side * 0.16), (0.10, side * 0.16), (0.11, side * 0.22),
                        (0.06, side * 0.27), (0.00, side * 0.23), (-0.07, side * 0.26)]),
                (1.72, [(-0.09, side * 0.15), (0.11, side * 0.16), (0.11, side * 0.22),
                        (0.06, side * 0.28), (-0.01, side * 0.22), (-0.08, side * 0.26)]),
                (1.48, [(-0.10, side * 0.14), (0.10, side * 0.14), (0.08, side * 0.20),
                        (0.02, side * 0.25), (-0.03, side * 0.19), (-0.09, side * 0.22)]),
                (1.18, [(-0.08, side * 0.14), (0.04, side * 0.14), (0.02, side * 0.17),
                        (-0.02, side * 0.19), (-0.05, side * 0.16), (-0.08, side * 0.18)]),
            ]
            add_faceted_loft(sleeve_stations)

        # D. Angular V-shaped folded academic hood lapels, rear cape fold, forearms & diploma scroll
        for side in (-1.0, 1.0):
            stole = [
                (2.25, [(0.06, side * 0.06), (0.118, side * 0.08), (0.118, side * 0.135), (0.06, side * 0.115)]),
                (2.02, [(0.085, side * 0.035), (0.142, side * 0.045), (0.142, side * 0.105), (0.085, side * 0.095)]),
                (1.80, [(0.10, side * 0.02), (0.158, side * 0.03), (0.158, side * 0.085), (0.10, side * 0.075)]),
                (1.42, [(0.09, side * 0.04), (0.148, side * 0.04), (0.148, side * 0.092), (0.09, side * 0.092)]),
            ]
            add_faceted_loft(stole)
            # Folded forearm planes reaching across waist toward diploma scroll
            mb.add_beam_between(to_world(0.04, side * 0.20, 1.78),
                                to_world(0.165, side * 0.075, 1.60 + side * 0.03),
                                0.044, 0.056, M_STEEL, bevel=0.005, bevel_segs=2)

        # Rear angular academic hood cape draping down upper back
        add_faceted_loft([
            (2.26, [(-0.08, -0.10), (-0.13, -0.09), (-0.15, 0.0), (-0.13, 0.09), (-0.08, 0.10)]),
            (1.94, [(-0.11, -0.13), (-0.17, -0.11), (-0.19, 0.0), (-0.17, 0.11), (-0.11, 0.13)]),
            (1.56, [(-0.10, -0.09), (-0.15, -0.07), (-0.17, 0.0), (-0.15, 0.07), (-0.10, 0.09)]),
            (1.36, [(-0.09, -0.04), (-0.13, -0.03), (-0.14, 0.0), (-0.13, 0.03), (-0.09, 0.04)]),
        ])

        # Rolled stainless-steel diploma scroll held diagonally across waist with central ribbon band
        p_d0 = to_world(0.168, -0.115, 1.56)
        p_d1 = to_world(0.188, 0.115, 1.66)
        mb.add_tube([(*p_d0, 0.022), (*p_d1, 0.022)], 12, M_STEEL, smooth=False)
        p_m0 = to_world(0.176, -0.015, 1.603)
        p_m1 = to_world(0.180, 0.015, 1.617)
        mb.add_tube([(*p_m0, 0.027), (*p_m1, 0.027)], 12, M_STEEL, smooth=False)

        # E. Elongated faceted modernist neck & stylized angular sculptural head (Z_rel = 2.26..2.73 m)
        def head_12(rx_f, rx_b, ry, nose_peak=0.0, brow_w=0.0):
            return [
                (rx_f + nose_peak, 0.0),
                (rx_f * 0.88 + brow_w, ry * 0.38),
                (rx_f * 0.62, ry * 0.78),
                (0.0, ry),
                (-rx_b * 0.55, ry * 0.88),
                (-rx_b * 0.86, ry * 0.45),
                (-rx_b, 0.0),
                (-rx_b * 0.86, -ry * 0.45),
                (-rx_b * 0.55, -ry * 0.88),
                (0.0, -ry),
                (rx_f * 0.62, -ry * 0.78),
                (rx_f * 0.88 + brow_w, -ry * 0.38),
            ]

        head_stations = [
            (2.26, head_12(0.062, 0.065, 0.062, 0.0)),
            (2.39, head_12(0.056, 0.060, 0.055, 0.0)),
            (2.45, head_12(0.088, 0.068, 0.068, 0.014)),
            (2.51, head_12(0.092, 0.078, 0.078, 0.020)),
            (2.56, head_12(0.095, 0.084, 0.082, 0.030)),
            (2.63, head_12(0.098, 0.092, 0.085, 0.010, 0.008)),
            (2.73, head_12(0.075, 0.082, 0.072, 0.0)),
        ]
        add_faceted_loft(head_stations)

        # F. Crisp Tilted Diamond Mortarboard Graduation Cap + Tassel (Z_rel = 2.69..2.88 m!)
        add_faceted_loft([
            (2.69, head_12(0.088, 0.092, 0.082, 0.0)),
            (2.77, head_12(0.082, 0.086, 0.078, 0.0)),
        ])
        tilt = math.radians(-11.0 if seed_val < 1.5 else -7.0)
        ct, st = math.cos(tilt), math.sin(tilt)
        cap_r = 0.192
        cap_z = 2.795
        # Chamfered diamond board (bottom chamfer, middle edge, top chamfer)
        cap_rings = []
        for dz_c, sc_c in ((0.000, 0.96), (0.005, 1.00), (0.017, 1.00), (0.022, 0.96)):
            row = []
            for ang_d in (0.0, 90.0, 180.0, 270.0):
                rad = math.radians(ang_d)
                lx = cap_r * sc_c * math.cos(rad)
                ly = cap_r * sc_c * math.sin(rad)
                row.append(to_world(lx * ct, ly, cap_z + lx * st + dz_c))
            cap_rings.append(row)
        mb.add_loft(cap_rings, M_STEEL, smooth=False, cap_start=True, cap_end=True)

        # Center mortarboard button & angular draped multi-strand stainless tassel
        mb.add_tube([(*to_world(0.0, 0.0, cap_z + 0.020), 0.018),
                     (*to_world(0.0, 0.0, cap_z + 0.042), 0.014)], 10, M_STEEL, smooth=False)
        tassel_side = 1.0 if seed_val < 1.5 else -1.0
        mb.add_beam_between(to_world(0.0, 0.0, cap_z + 0.028),
                            to_world(0.04, tassel_side * 0.148, cap_z + 0.014), 0.014, 0.012, M_STEEL, bevel=0.002, bevel_segs=2)
        for dt in (-0.012, 0.0, 0.012):
            mb.add_beam_between(to_world(0.04 + dt, tassel_side * 0.148, cap_z + 0.014),
                                to_world(0.05 + dt * 1.3, tassel_side * 0.168, cap_z - 0.175),
                                0.012, 0.010, M_STEEL, bevel=0.002, bevel_segs=2)

    # Graduate A (Taller, Z -> 5.45 m) & Graduate B (Slightly Shorter, Z -> 5.30 m)
    add_graduate_figure(gx=0.05, gy=0.00, z_base=z_plat, fig_h=2.87, yaw_deg=-8.0, seed_val=1.0)
    add_graduate_figure(gx=-0.04, gy=-0.30, z_base=z_plat, fig_h=2.72, yaw_deg=11.0, seed_val=2.0)


# ---------------------------------------------------------------------------
# ASSET 4: prop_armstrong_statue (Neil Armstrong 8-Foot Bronze Statue)
# ---------------------------------------------------------------------------
def build_armstrong_statue(mb: MeshBuilder):
    """Build the photo-accurate 8-ft Neil Armstrong bronze statue + concrete plinth (Z = 0.00..2.89 m).

    Matches real USC reference photo (media_1796194899177_9ea9b4b1.jpg / gsv3, Jon Hair 2013):
      - Crisp monolithic square cast-in-place brushed concrete pedestal (1.10 x 1.10 x 0.45 m)
        with subtle 1.5 cm top chamfer (boots stand directly on the flat concrete top!)
      - Centered front bronze dedication plaque on +X face (0.46 m wide x 0.30 m tall,
        raised beveled gold-bronze border frame around dark engraved bronze backing plate + relief text)
      - 2.44 m heroic bronze figure (total height 2.89 m) in Apollo A7L pre-launch pressure suit:
        ribbed lunar overshoe boots, shin/knee bellows flexion creases, thigh cargo pockets,
        tailored torso with circular shoulder mobility seams & 4 chest umbilical connector valves,
        tilted open circular neck disconnect ring, open-visor domed Apollo helmet cradled cleanly
        under his right arm (-Y) supported by both gloved hands, and a crisp high-resolution sculpted
        bronze portrait head (strong brow ridge, recessed eyelids, cheekbones, nose bridge, square jaw,
        and neatly side-parted combed 1960s hair — zero egg-head!).

    Material slots:
      0: MonumentConcrete (1.10 x 1.10 x 0.45 m brushed precast concrete plinth)
      1: MonumentBronze   (raised beveled gold-bronze plaque border frame & inscription relief)
      2: StatueBronze     (recessed dark engraved plaque backing + sculpted bronze statue)
    """
    M_CONC, M_PLAQUE, M_BRONZE = 0, 1, 2

    # 1. Monolithic square brushed concrete pedestal: exact 1.10 x 1.10 m x 0.45 m tall, 1.5 cm top chamfer!
    mb.add_frustum_rect([
        (0.000, 0.550, 0.550, 0.008),
        (0.435, 0.550, 0.550, 0.008),
        (0.450, 0.535, 0.535, 0.008),
    ], M_CONC, smooth=False)

    # 2. Centered Front Bronze Dedication Plaque on +X face (0.46 m wide x 0.30 m tall, Z = 0.075..0.375 m)
    # Raised beveled gold-bronze outer border frame
    mb.add_box(0.556, 0.0, 0.225, 0.014, 0.460, 0.300, M_PLAQUE, bevel=0.004, bevel_segs=2)
    # Inner stepped bevel molding lip
    mb.add_box(0.562, 0.0, 0.225, 0.006, 0.438, 0.278, M_PLAQUE, bevel=0.002, bevel_segs=2)
    # Recessed dark engraved bronze backing plate
    mb.add_box(0.564, 0.0, 0.225, 0.006, 0.418, 0.258, M_BRONZE, bevel=0.001)
    # 4 neat bronze corner mounting rosette studs
    for sy in (-0.194, 0.194):
        for sz in (0.112, 0.338):
            mb.add_tube([(0.564, sy, sz, 0.0075), (0.571, sy, sz, 0.006)], 10, M_PLAQUE, smooth=True)
    # Sculpted raised gold-bronze title "NEIL ARMSTRONG", dates & dedication text rows matching gsv3
    mb.add_box(0.569, 0.0, 0.324, 0.004, 0.245, 0.019, M_PLAQUE, bevel=0.001)
    for lz, lw, lh in (
        (0.296, 0.160, 0.010),
        (0.272, 0.305, 0.010),
        (0.248, 0.275, 0.009),
        (0.220, 0.340, 0.009),
        (0.196, 0.320, 0.009),
        (0.172, 0.335, 0.009),
        (0.148, 0.285, 0.009),
        (0.122, 0.230, 0.009),
    ):
        mb.add_box(0.569, 0.0, lz, 0.0035, lw, lh, M_PLAQUE, bevel=0.0008)

    # 3. Heroic 8-ft (2.44 m) Neil Armstrong Apollo A7L Bronze Statue (Z = 0.45..2.89 m)
    Z0 = 0.450  # Top of concrete pedestal — boots stand directly on bare concrete matching gsv3!

    # Helper for organic pressurized-fabric suit limbs with realistic A7L flexion creases
    def add_suit_limb(stations, sides=20, crease_amp=0.028, crease_freq=4.5, aspect=1.0, phase=0.0):
        """stations: [(x, y, z, radius), ...] densified with authentic Apollo suit bellows/folds."""
        dense = []
        for i in range(len(stations) - 1):
            a, b = stations[i], stations[i + 1]
            sub_n = 4
            for k in range(sub_n):
                t = k / sub_n
                dense.append(tuple(a[c] * (1.0 - t) + b[c] * t for c in range(4)))
        dense.append(stations[-1])

        centers = [Vector(s[:3]) for s in dense]
        prev_u = Vector((0.0, 1.0, 0.0))
        rings = []
        for i, s in enumerate(dense):
            c = centers[i]
            if i == 0:
                tang = (centers[1] - centers[0]).normalized()
            elif i == len(centers) - 1:
                tang = (centers[-1] - centers[-2]).normalized()
            else:
                tang = (centers[i + 1] - centers[i - 1]).normalized()
            u = prev_u - tang * prev_u.dot(tang)
            if u.length < 1e-4:
                u = tang.orthogonal()
            u.normalize()
            v = tang.cross(u).normalized()
            prev_u = u
            t_along = i / max(1, len(dense) - 1)
            fold = 1.0 + crease_amp * math.sin(t_along * TAU * crease_freq + phase)
            r = s[3] * fold
            ring = []
            for j in range(sides):
                ang = TAU * j / sides
                wr = 1.0 + 0.030 * math.sin(ang * 3.0 + t_along * 12.0 + phase)
                p = c + (math.cos(ang) * r * wr) * u + (math.sin(ang) * r * aspect * wr) * v
                ring.append((p.x, p.y, p.z))
            rings.append(ring)
        mb.add_loft(rings, M_BRONZE, smooth=True, cap_start=True, cap_end=True)

    # A. Ribbed Apollo Lunar Overshoe Boots standing directly on concrete Z = 0.450 m (Z = 0.45..0.66 m)
    def add_apollo_boot(fx, fy, yaw_deg):
        cy, sy = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

        def tw(lx, ly, lz):
            return (fx + lx * cy - ly * sy, fy + lx * sy + ly * cy, Z0 + lz)

        boot_rings = []
        n_s = 28  # High circumferential detail for crisp molded Apollo lunar overshoe toe-tread ribs!
        for z_r, rx_f, rx_b, ry, rib_a, sole_lip in (
            (0.000, 0.222, 0.108, 0.102, 0.000, 0.006),
            (0.024, 0.226, 0.110, 0.106, 0.004, 0.006),  # Heavy molded treaded rubber sole rim
            (0.036, 0.214, 0.104, 0.098, 0.008, 0.000),  # Sole upper step
            (0.072, 0.210, 0.104, 0.100, 0.011, 0.000),  # Ribbed lunar overshoe toe wall
            (0.112, 0.172, 0.100, 0.096, 0.008, 0.000),  # Instep taper
            (0.155, 0.120, 0.096, 0.092, 0.003, 0.000),  # Ankle collar
            (0.195, 0.110, 0.098, 0.096, 0.000, 0.000),  # Lower calf socket
        ):
            row = []
            for j in range(n_s):
                ang = TAU * j / n_s
                ca, sa = math.cos(ang), math.sin(ang)
                rx = (rx_f if ca >= 0.0 else rx_b) + sole_lip
                # Crisp vertical rubber toe-tread ribs wrapping front & sides of Apollo overshoe!
                rib = rib_a * math.sin(ang * 16.0) if ca > -0.25 else 0.0
                row.append(tw((rx + rib) * ca, (ry + sole_lip + rib) * sa, z_r))
            boot_rings.append(row)
        mb.add_loft(boot_rings, M_BRONZE, smooth=True, cap_start=True, cap_end=True)

        # Buckled ankle restraint band & instep strap
        mb.add_cylinder(fx, fy, Z0 + 0.165, Z0 + 0.205, 0.114, 0.111, 20, M_BRONZE, smooth=True)
        mb.add_box(fx + 0.068 * cy, fy + 0.068 * sy, Z0 + 0.125, 0.095, 0.056, 0.022, M_BRONZE,
                   bevel=0.005, smooth=True, rot_z=math.radians(yaw_deg))

    add_apollo_boot(fx=0.075, fy=0.165, yaw_deg=11.0)    # Left boot stepped cleanly forward (+Y)
    add_apollo_boot(fx=-0.038, fy=-0.162, yaw_deg=-10.0) # Right boot solidly planted (-Y)

    # B. Bulky Apollo A7L Pressure Suit Legs with horizontal bellows folds & thigh pockets (Z = 0.63..1.58 m)
    # Top hip stations tucked cleanly inside pelvis volume so ZERO ridge pokes through front hips!
    # Left leg (+Y, viewer's right in gsv3)
    add_suit_limb([
        (0.068, 0.165, Z0 + 0.18, 0.108),
        (0.058, 0.168, Z0 + 0.36, 0.122),
        (0.062, 0.162, Z0 + 0.58, 0.132),   # Knee
        (0.032, 0.152, Z0 + 0.80, 0.144),   # Mid thigh
        (0.008, 0.138, Z0 + 0.98, 0.140),   # Upper thigh
        (-0.010, 0.118, Z0 + 1.12, 0.112),  # Tapered inner hip cleanly inside pelvis!
    ], sides=22, crease_amp=0.048, crease_freq=5.5, aspect=1.04, phase=0.2)

    # Right leg (-Y, viewer's left in gsv3)
    add_suit_limb([
        (-0.035, -0.162, Z0 + 0.18, 0.108),
        (-0.028, -0.165, Z0 + 0.36, 0.122),
        (0.005, -0.158, Z0 + 0.58, 0.134),  # Slight natural forward knee flex
        (-0.006, -0.146, Z0 + 0.80, 0.144),
        (-0.008, -0.136, Z0 + 0.98, 0.140),
        (-0.012, -0.116, Z0 + 1.12, 0.112), # Tapered inner hip cleanly inside pelvis!
    ], sides=22, crease_amp=0.048, crease_freq=5.5, aspect=1.04, phase=1.4)

    # Sculpted A7L horizontal bellows flexion rings at knees & lower shins (signature visual cue in gsv3!)
    for leg_x, leg_y, knee_z in ((0.064, 0.162, Z0 + 0.58), (0.006, -0.158, Z0 + 0.58)):
        for dz_b in (-0.052, -0.018, 0.016, 0.050):
            mb.add_cylinder(leg_x + 0.010, leg_y, knee_z + dz_b - 0.011, knee_z + dz_b + 0.011,
                            0.134, 0.134, 20, M_BRONZE, smooth=True)
        # Molded front knee-pad reinforcement cap
        mb.add_ellipsoid(leg_x + 0.104, leg_y, knee_z + 0.005, 0.040, 0.068, 0.082, 14, 8, M_BRONZE, smooth=True)

    # Sleek tailored Apollo utility pockets hugging both outer thighs cleanly (aligned tangent to thighs!)
    mb.add_box(0.062, 0.256, Z0 + 0.755, 0.112, 0.040, 0.210, M_BRONZE, bevel=0.014, bevel_segs=2,
               smooth=True, rot_z=math.radians(14.0))
    mb.add_box(0.065, 0.260, Z0 + 0.840, 0.115, 0.044, 0.034, M_BRONZE, bevel=0.008,
               smooth=True, rot_z=math.radians(14.0))
    mb.add_box(0.012, -0.256, Z0 + 0.765, 0.102, 0.038, 0.180, M_BRONZE, bevel=0.014,
               smooth=True, rot_z=math.radians(-12.0))
    mb.add_box(0.014, -0.260, Z0 + 0.834, 0.105, 0.042, 0.032, M_BRONZE, bevel=0.008,
               smooth=True, rot_z=math.radians(-12.0))

    # C. Pelvis, Waist & Heroic Apollo A7L Upper Torso (Z = 1.38..2.43 m)
    # Clean anatomical A7L pre-launch suit silhouette (NO giant PLSS backpack box — matching gsv3!)
    torso_stations = [
        # (z_rel, cx, rx_front, rx_back, ry_halfwidth, wrinkle_mul)
        (0.91, 0.002, 0.158, 0.148, 0.244, 0.014),  # Rounded lower pelvis seam
        (1.03, 0.008, 0.180, 0.164, 0.282, 0.022),  # Full hips blending seamlessly over both thighs!
        (1.16, 0.010, 0.178, 0.162, 0.276, 0.026),  # Upper pelvis
        (1.26, 0.012, 0.168, 0.154, 0.260, 0.028),  # Tailored waist mobility seam
        (1.40, 0.018, 0.188, 0.168, 0.284, 0.024),  # Lower ribcage
        (1.57, 0.022, 0.208, 0.178, 0.314, 0.020),  # Broad athletic chest
        (1.74, 0.016, 0.210, 0.182, 0.338, 0.018),  # Upper chest & deltoid shelf
        (1.88, 0.008, 0.184, 0.168, 0.305, 0.014),  # Rounded A7L shoulder slope
        (1.98, 0.004, 0.158, 0.152, 0.198, 0.006),  # Trapezius rising cleanly into neck ring!
    ]
    torso_rings = []
    n_t = 28
    for zr, cx, rxf, rxb, ry, wr in torso_stations:
        row = []
        for j in range(n_t):
            ang = TAU * j / n_t
            ca, sa = math.cos(ang), math.sin(ang)
            rx = rxf if ca >= 0.0 else rxb
            mod = 1.0 + wr * math.sin(ang * 4.0 + zr * 9.0)
            chest_full = 1.0 + (0.04 * abs(sa) * max(0.0, ca) if 1.45 <= zr <= 1.82 else 0.0)
            px = cx + rx * (ca * (1.0 - 0.08 * abs(sa))) * mod * chest_full
            py = ry * sa * mod
            row.append((px, py, Z0 + zr))
        torso_rings.append(row)
    mb.add_loft(torso_rings, M_BRONZE, smooth=True, cap_start=True, cap_end=True)

    # Organic sculpted pelvic crotch restraint band & vertical center-front A7L zipper welt (no sharp plate corners!)
    mb.add_ellipsoid(0.012, 0.0, Z0 + 1.02, 0.176, 0.088, 0.145, 16, 10, M_BRONZE, smooth=True)
    mb.add_box(0.202, 0.0, Z0 + 1.48, 0.020, 0.036, 0.42, M_BRONZE, bevel=0.008, smooth=True)
    mb.add_cylinder(0.012, 0.0, Z0 + 1.24, Z0 + 1.28, 0.258, 0.262, 24, M_BRONZE, smooth=True)
    # Subtle sculpted rear A7L pressure-suit zipper spine ridge (clean back silhouette, zero PLSS box!)
    mb.add_box(-0.174, 0.0, Z0 + 1.56, 0.028, 0.068, 0.56, M_BRONZE, bevel=0.012, smooth=True)

    # Smooth rounded deltoid shoulder domes + flush circular Apollo A7L scye seams (ZERO protruding armor points!)
    for side in (-1.0, 1.0):
        mb.add_ellipsoid(0.008, side * 0.292, Z0 + 1.765, 0.132, 0.118, 0.128, 18, 12, M_BRONZE, smooth=True)
        scye_pts = []
        n_sc = 18
        for j in range(n_sc + 1):
            ang = TAU * j / n_sc
            sx = 0.010 + 0.132 * math.cos(ang)
            sz = Z0 + 1.73 + 0.136 * math.sin(ang)
            sy = side * (0.285 - 0.030 * math.sin(ang))
            scye_pts.append((sx, sy, sz, 0.009))
        mb.add_tube(scye_pts, 8, M_BRONZE, smooth=True, cap_start=False, cap_end=False)

    # D. Iconic Tilted Open Circular Pressure-Suit Neck Disconnect Ring (Z = 2.38..2.49 m, right below chin!)
    neck_ring = []
    n_nr = 28
    tilt = math.radians(11.0)
    for z_off, r_out in (
        (1.930, 0.168),
        (1.956, 0.184),  # Bold stepped metal locking collar rim!
        (1.992, 0.184),
        (2.022, 0.170),
        (2.040, 0.148),
    ):
        row = []
        for j in range(n_nr):
            ang = TAU * j / n_nr
            lx = r_out * math.cos(ang)
            ly = r_out * math.sin(ang)
            row.append((0.012 + lx, ly, Z0 + z_off - lx * math.sin(tilt)))
        neck_ring.append(row)
    mb.add_loft(neck_ring, M_BRONZE, smooth=True, cap_start=True, cap_end=True)
    # Recessed inner collar throat well
    mb.add_cylinder(0.012, 0.0, Z0 + 1.94, Z0 + 2.028, 0.126, 0.122, 22, M_BRONZE, smooth=True)

    # E. Sleek Low-Profile Apollo A7L Chest Umbilical Connector Valves (4 round bayonet ports matching gsv3!) + Mission Patches
    valves = [
        (0.205, -0.078, Z0 + 1.710, 0.032, 0.020),  # Upper right O2/gas port
        (0.205,  0.082, Z0 + 1.710, 0.032, 0.020),  # Upper left O2/gas port
        (0.198, -0.058, Z0 + 1.610, 0.025, 0.018),  # Lower right water/comm port
        (0.198,  0.062, Z0 + 1.610, 0.025, 0.018),  # Lower left water/comm port
    ]
    for vx, vy, vz, r_out, depth in valves:
        mb.add_tube([(vx - 0.016, vy, vz, r_out), (vx + depth, vy, vz, r_out * 0.88)], 16, M_BRONZE, smooth=True)
        mb.add_tube([(vx + depth * 0.65, vy, vz, r_out * 0.48), (vx + depth + 0.008, vy, vz, r_out * 0.36)],
                    12, M_BRONZE, smooth=True)
    # Subtle circular NASA & Apollo 11 mission patch relief bosses on upper chest
    for py_p in (-0.170, 0.170):
        mb.add_tube([(0.172, py_p, Z0 + 1.795, 0.042), (0.186, py_p, Z0 + 1.795, 0.040)], 16, M_BRONZE, smooth=True)

    # F. Short Thick Muscular Neck + Proportionate Sculpted Portrait Head of Neil Armstrong (Z = 2.42..2.89 m!)
    # Short strong neck nestled cleanly inside open collar ring — chin sits just ~5.5 cm above front collar lip!
    neck_rings = []
    n_nk = 22
    for z_nk, rx_nk, ry_nk, cx_nk in (
        (Z0 + 1.96, 0.104, 0.100, 0.016),
        (Z0 + 2.02, 0.096, 0.092, 0.018),
        (Z0 + 2.08, 0.092, 0.088, 0.020),
        (Z0 + 2.13, 0.094, 0.090, 0.020),
    ):
        row = []
        for j in range(n_nk):
            ang = TAU * j / n_nk
            ca, sa = math.cos(ang), math.sin(ang)
            scm = 0.005 * math.exp(-((abs(ang - 0.72) if ang < math.pi else abs(TAU - ang - 0.72)) / 0.38) ** 2)
            row.append((cx_nk + (rx_nk + scm) * ca, (ry_nk + scm) * sa, z_nk))
        neck_rings.append(row)
    mb.add_loft(neck_rings, M_BRONZE, smooth=True, cap_start=True, cap_end=True)

    # Proportionate heroic portrait head (48 x 32 mesh, full heroic scale rx=0.146, ry=0.130, rz=0.175 m!)
    head_cx, head_cy, head_cz = 0.028, 0.002, Z0 + 2.240  # Chin ~2.52 m, crown ~2.885 m -> 2.89 m total!
    head_yaw = math.radians(4.0)
    head_pitch = math.radians(2.0)
    chy, shy = math.cos(head_yaw), math.sin(head_yaw)
    chp, shp = math.cos(head_pitch), math.sin(head_pitch)

    def rot_head(dx, dy, dz):
        x1 = dx * chp + dz * shp
        z1 = -dx * shp + dz * chp
        x2 = x1 * chy - dy * shy
        y2 = x1 * shy + dy * chy
        return x2, y2, z1

    def armstrong_face_sculpt(dx, dy, dz, th, phi):
        """Crisp, readable heroic bronze portrait sculpture (clear brow, eye sockets, nose, cheeks, jaw & combed hair!)."""
        fwd = max(0.0, math.cos(th))
        back = max(0.0, -math.cos(th))
        ay = abs(dy)

        # 1. Architectural masculine cranium: flat side temples & fuller occipital back (zero egg-head!)
        temple_flat = math.exp(-((dz - 0.045) / 0.052) ** 2) * math.exp(-((dx - 0.010) / 0.072) ** 2)
        dy *= (1.0 - 0.10 * temple_flat)
        if dz > 0.010 and back > 0.15:
            occ = math.exp(-((dz - 0.045) / 0.085) ** 2) * (back ** 1.3)
            dx -= 0.018 * occ

        # 2. Strong masculine square jawline, gonial corners & dignified chin
        if dz < -0.005:
            jt = min(1.0, (-dz - 0.005) / 0.165)
            dy *= (1.0 - 0.17 * (jt ** 1.20) * (0.45 + 0.55 * fwd))
            gonion = math.exp(-((ay - 0.088) / 0.030) ** 2) * math.exp(-((dz + 0.086) / 0.036) ** 2) * math.exp(-((dx + 0.012) / 0.058) ** 2)
            dy += math.copysign(0.016 * gonion, dy)
            chin = math.exp(-((dz + 0.130) / 0.026) ** 2) * math.exp(-(ay / 0.042) ** 2) * (fwd ** 2.0)
            dx += 0.022 * chin

        # 3. Bold overhanging supraorbital brow ridge & distinct forehead plane
        brow = math.exp(-((dz - 0.036) / 0.018) ** 2) * math.exp(-(ay / 0.074) ** 2) * (fwd ** 1.8)
        dx += 0.019 * brow

        # 4. Clearly recessed left & right orbital eye sockets (clean nose bridge separating them!)
        eye_socket = math.exp(-((dz - 0.005) / 0.019) ** 2) * math.exp(-((ay - 0.044) / 0.017) ** 2) * (fwd ** 2.2)
        dx -= 0.021 * eye_socket
        eyeball = math.exp(-((dz - 0.004) / 0.011) ** 2) * math.exp(-((ay - 0.043) / 0.012) ** 2) * (fwd ** 2.6)
        upper_lid = math.exp(-((dz - 0.013) / 0.006) ** 2) * math.exp(-((ay - 0.043) / 0.015) ** 2) * (fwd ** 2.6)
        dx += 0.008 * eyeball + 0.007 * upper_lid

        # 5. Prominent masculine zygomatic cheekbones + clean buccal plane transition below
        cheek = math.exp(-((dz + 0.026) / 0.026) ** 2) * math.exp(-((ay - 0.070) / 0.026) ** 2) * (fwd ** 1.4)
        dx += 0.016 * cheek
        dy += math.copysign(0.013 * cheek, dy)
        cheek_hollow = math.exp(-((dz + 0.072) / 0.028) ** 2) * math.exp(-((ay - 0.072) / 0.022) ** 2) * (fwd ** 1.3)
        dx -= 0.009 * cheek_hollow

        # 6. Crisp straight sculpted nose bridge, tip & nostril wings (alae)
        nose_bridge = math.exp(-(ay / 0.014) ** 2) * math.exp(-((dz + 0.006) / 0.036) ** 2) * (fwd ** 3.2)
        nose_tip = math.exp(-(ay / 0.015) ** 2) * math.exp(-((dz + 0.038) / 0.015) ** 2) * (fwd ** 3.8)
        nostrils = math.exp(-((ay - 0.021) / 0.010) ** 2) * math.exp(-((dz + 0.043) / 0.010) ** 2) * (fwd ** 3.2)
        philtrum = math.exp(-(ay / 0.019) ** 2) * math.exp(-((dz + 0.058) / 0.008) ** 2) * (fwd ** 3.0)
        dx += 0.024 * nose_bridge + 0.027 * nose_tip + 0.011 * nostrils - 0.007 * philtrum
        dz -= 0.006 * nose_tip

        # 7. Crisp dignified closed mouth (upper lip, crease, fuller lower lip & labiomental dip)
        upper_lip = math.exp(-(ay / 0.026) ** 2) * math.exp(-((dz + 0.073) / 0.0085) ** 2) * (fwd ** 2.8)
        mouth_line = math.exp(-(ay / 0.029) ** 2) * math.exp(-((dz + 0.083) / 0.0048) ** 2) * (fwd ** 2.8)
        lower_lip = math.exp(-(ay / 0.023) ** 2) * math.exp(-((dz + 0.093) / 0.0095) ** 2) * (fwd ** 2.8)
        labio_dip = math.exp(-(ay / 0.026) ** 2) * math.exp(-((dz + 0.110) / 0.0095) ** 2) * (fwd ** 2.5)
        dx += 0.013 * upper_lip - 0.007 * mouth_line + 0.012 * lower_lip - 0.007 * labio_dip

        # 8. Crisp close-cropped 1960s side-parted astronaut combed hair with clean forehead hairline!
        # Sharp forehead hairline step at dz ~ +0.082 in front, curving neatly down above ears & nape
        hairline_z = 0.082 * (fwd ** 1.15) - 0.008 * (1.0 - fwd) - 0.048 * back
        if dz > hairline_z:
            # Crisp 1.4 cm transition at hairline so hair clearly breaks silhouette against forehead!
            ht = min(1.0, (dz - hairline_z) / 0.014)
            part = math.exp(-((dy - 0.054) / 0.010) ** 2) * math.exp(-((dz - 0.122) / 0.055) ** 2) * (0.45 + 0.55 * fwd)
            # Subtle neat 1960s swept frontal lift on right-center crown (NO oversized beret!)
            crown_lift = math.exp(-((dz - 0.122) / 0.045) ** 2) * math.exp(-((dy + 0.012) / 0.068) ** 2) * (0.55 + 0.45 * fwd)
            combed = 0.0036 * math.sin(dy * 105.0 + dz * 16.0) + 0.0022 * math.cos(th * 18.0)
            side_trim = 0.52 + 0.48 * max(0.0, (dz - 0.03) / 0.14)
            thick = ht * (0.0145 * side_trim + 0.008 * crown_lift - 0.0075 * part + combed)
            r_len = max(1e-4, math.sqrt(dx * dx + dy * dy + dz * dz))
            dx += (dx / r_len) * thick
            dy += (dy / r_len) * thick
            dz += (dz / r_len) * thick

        return rot_head(dx, dy, dz)

    # High-resolution sculpted bronze cranium, face & close-cropped combed hair (52 segs x 36 rings!)
    mb.add_ellipsoid(head_cx, head_cy, head_cz, 0.146, 0.130, 0.175, 52, 36, M_BRONZE,
                     smooth=True, noise_fn=armstrong_face_sculpt)

    # Crisp sculpted supraorbital eyebrow arches catching raking California sunlight cleanly!
    for sgn in (-1.0, 1.0):
        b0 = rot_head(0.142, sgn * 0.016, 0.034)
        b1 = rot_head(0.138, sgn * 0.045, 0.040)
        b2 = rot_head(0.124, sgn * 0.072, 0.033)
        mb.add_tube([
            (head_cx + b0[0], head_cy + b0[1], head_cz + b0[2], 0.0085),
            (head_cx + b1[0], head_cy + b1[1], head_cz + b1[2], 0.0095),
            (head_cx + b2[0], head_cy + b2[1], head_cz + b2[2], 0.0070),
        ], 8, M_BRONZE, smooth=True, cap_start=True, cap_end=True)

    # Anatomically sculpted bronze ears nestled neatly at jaw-to-brow level on both sides
    for sgn in (-1.0, 1.0):
        ex, ey, ez = rot_head(-0.010, sgn * 0.128, -0.010)
        mb.add_ellipsoid(head_cx + ex, head_cy + ey, head_cz + ez, 0.024, 0.015, 0.045, 12, 8, M_BRONZE, smooth=True)
        hx_e, hy_e, hz_e = rot_head(-0.020, sgn * 0.136, -0.005)
        mb.add_ellipsoid(head_cx + hx_e, head_cy + hy_e, head_cz + hz_e, 0.015, 0.010, 0.038, 10, 6, M_BRONZE, smooth=True)

    # G. Cradled Open-Visor Apollo Helmet under Right Arm (-Y) + Both Gloved Hands Wrapping It (gsv3!)
    hx, hy, hz = 0.212, -0.308, Z0 + 1.490  # Centered cleanly at Z = 1.94 m (right against right ribs/waist!)

    # Smooth gleaming inner polycarbonate spherical bubble visor dome (faces cleanly forward-outward!)
    mb.add_ellipsoid(hx + 0.036, hy - 0.012, hz + 0.018, 0.166, 0.160, 0.156, 28, 16, M_BRONZE, smooth=True)

    # Sculpted outer Apollo LEVA protective cowl hood shell with bold open-visor rim lip & flared lower opening!
    hood_rings = []
    n_hr = 28
    for off_x, rad_y, rad_z, lip_drop in (
        (-0.195, 0.068, 0.066,  0.000),
        (-0.158, 0.156, 0.152,  0.000),
        (-0.082, 0.210, 0.206, -0.016),
        ( 0.018, 0.218, 0.216, -0.026),
        ( 0.086, 0.214, 0.210, -0.024),  # Thick beveled outer open-visor rim!
        ( 0.098, 0.196, 0.192, -0.018),
        ( 0.068, 0.172, 0.168, -0.010),  # Inner turned lip framing gleaming spherical visor dome!
    ):
        row = []
        for j in range(n_hr):
            ang = TAU * j / n_hr
            cy_h = rad_y * math.cos(ang)
            cz_h = rad_z * math.sin(ang) + (lip_drop if math.sin(ang) < 0 else 0.0)
            row.append((hx + off_x, hy + cy_h, hz + cz_h))
        hood_rings.append(row)
    mb.add_loft(hood_rings, M_BRONZE, smooth=True, cap_start=True, cap_end=False)

    # Side Apollo LEVA sun-visor pivot hinge bosses + crisp lower circular neck-ring locking rim!
    for sgn in (-1.0, 1.0):
        mb.add_tube([
            (hx + 0.015, hy + sgn * 0.198, hz + 0.015, 0.032),
            (hx + 0.015, hy + sgn * 0.226, hz + 0.015, 0.026),
        ], 14, M_BRONZE, smooth=True)
    # Flared open lower helmet neck-ring brim & sculpted draped shadow rim underneath helmet
    mb.add_cylinder(hx + 0.005, hy - 0.008, hz - 0.228, hz - 0.155, 0.186, 0.172, 24, M_BRONZE, smooth=True)
    mb.add_ellipsoid(hx + 0.008, hy - 0.010, hz - 0.195, 0.168, 0.184, 0.072, 18, 10, M_BRONZE, smooth=True)

    # Right Arm (-Y): starts smoothly INSIDE upper torso -> curves cleanly OUTSIDE outer helmet cowl -> grips outer rim!
    add_suit_limb([
        (0.010, -0.220, Z0 + 1.79, 0.118),  # Seamless inner torso anchor (zero protruding pauldron corner!)
        (0.002, -0.325, Z0 + 1.73, 0.118),  # Smooth rounded deltoid cap
        (-0.015, -0.425, Z0 + 1.61, 0.108), # Upper arm clearing outer cowl
        (-0.002, -0.528, Z0 + 1.48, 0.098), # Bent elbow framing outer helmet cleanly
        (0.140, -0.548, Z0 + 1.42, 0.084),  # Forearm hugging outer helmet side cleanly
        (0.268, -0.518, Z0 + 1.41, 0.066),  # Apollo wrist disconnect cuff outside cowl rim
    ], sides=20, crease_amp=0.048, crease_freq=4.5, phase=0.5)
    # Sculpted right gloved hand + curling fingers gripping outer cowl lip (100% clear of gleaming inner bubble!)
    mb.add_ellipsoid(0.312, -0.492, Z0 + 1.412, 0.052, 0.038, 0.048, 14, 8, M_BRONZE, smooth=True)
    for dz_f in (-0.022, -0.007, 0.008, 0.023):
        mb.add_tube([
            (0.326, -0.482, Z0 + 1.412 + dz_f, 0.010),
            (0.318, -0.458, Z0 + 1.410 + dz_f * 1.05, 0.0085),
        ], 8, M_BRONZE, smooth=True)

    # Left Arm (+Y): starts smoothly INSIDE upper torso -> bent elbow -> forearm crossing waist -> cradling helmet bottom!
    add_suit_limb([
        (0.010, 0.225, Z0 + 1.79, 0.118),   # Seamless inner torso anchor (zero protruding pauldron corner!)
        (0.012, 0.322, Z0 + 1.73, 0.118),   # Smooth rounded deltoid cap
        (0.022, 0.395, Z0 + 1.58, 0.108),   # Upper arm
        (0.068, 0.392, Z0 + 1.41, 0.098),   # Bent elbow
        (0.200, 0.215, Z0 + 1.35, 0.086),   # Forearm crossing front waist cleanly
        (0.270, 0.032, Z0 + 1.34, 0.068),   # Left wrist disconnect cuff
    ], sides=20, crease_amp=0.048, crease_freq=4.5, phase=2.1)
    # Sculpted left gloved hand + 4 fingers & thumb cradling lower-front helmet rim!
    mb.add_ellipsoid(0.288, -0.052, Z0 + 1.342, 0.052, 0.072, 0.046, 14, 8, M_BRONZE, smooth=True)
    for dz_f in (-0.026, -0.009, 0.008, 0.025):
        mb.add_tube([
            (0.288, -0.102, Z0 + 1.340 + dz_f, 0.011),
            (0.274, -0.162, Z0 + 1.336 + dz_f * 1.1, 0.009),
        ], 8, M_BRONZE, smooth=True)
    # Left gloved thumb resting gently on upper rim lip
    mb.add_tube([
        (0.292, -0.048, Z0 + 1.375, 0.012),
        (0.285, -0.108, Z0 + 1.405, 0.010),
    ], 8, M_BRONZE, smooth=True)


# ---------------------------------------------------------------------------
# ASSET 5: prop_equad_seat_planter (Cantilevered Concrete Seat-Wall Planter)
# ---------------------------------------------------------------------------
def build_equad_seat_planter(mb: MeshBuilder):
    """Build the 6.00 x 5.50 m cantilevered concrete seat-wall planter (equad_overview_02/03.jpg).

    Open mounded redwood mulch bed in the center ready for UE 5.9 PVE Nanite shrubs & hibiscus,
    framed by varied radiating spiky ornamental flax/Dianella grass clumps at the corners & edges.

    Material slots:
      0: PlanterSeatConcrete  (smooth architectural precast concrete cantilevered seat rim)
      1: PlanterToeKickStone  (recessed 10 cm dark shadow toe-kick base Z = 0.00..0.33 m)
      2: PlanterSteelClip     (brushed stainless anti-skate clips along seat rim)
      3: PlanterSoil          (mounded dark redwood bark mulch bed -> NO_COLLISION!)
      4: PlanterGrassFoliage  (radiating spiky ornamental flax/grass clumps -> NO_COLLISION!)
    """
    M_SEAT, M_BASE, M_STEEL, M_SOIL, M_GRASS = 0, 1, 2, 3, 4

    # Outer footprint: 6.00 m (X in [-3.00, 3.00]) x 5.50 m (Y in [-2.75, 2.75])
    # Seat width: 0.46 m -> inner planting bed: 5.08 m (X in [-2.54, 2.54]) x 4.58 m (Y in [-2.29, 2.29])
    # 1. Recessed 10 cm dark toe-kick shadow base (Z = 0.00..0.33 m)
    mb.add_hollow_frame(-2.90, 2.90, -2.65, 2.65, -2.54, 2.54, -2.29, 2.29, 0.00, 0.33, M_BASE, bevel=0.006)

    # 2. Cantilevered smooth precast concrete seat-wall rim (Z = 0.33..0.48 m, 0.46 m wide!)
    mb.add_hollow_frame(-3.00, 3.00, -2.75, 2.75, -2.54, 2.54, -2.29, 2.29, 0.33, 0.48, M_SEAT, bevel=0.012)

    # Subtle precast expansion joints + brushed stainless anti-skate clips (seen in equad_overview_02.jpg!)
    for px in (-1.50, 0.0, 1.50):
        for sgn in (-1.0, 1.0):
            mb.add_box(px, sgn * 2.52, 0.481, 0.008, 0.435, 0.004, M_BASE)
            mb.add_box(px, sgn * 2.62, 0.486, 0.022, 0.145, 0.012, M_STEEL, bevel=0.003)
    for py in (-1.35, 0.0, 1.35):
        for sgn in (-1.0, 1.0):
            mb.add_box(sgn * 2.77, py, 0.481, 0.435, 0.008, 0.004, M_BASE)
            mb.add_box(sgn * 2.87, py, 0.486, 0.145, 0.022, 0.012, M_STEEL, bevel=0.003)

    # 3. Mounded dark redwood bark mulch bed (Z = 0.35..0.44 m, open center ready for PVE shrubs!)
    sub_s = bmesh.new()
    nx, ny = 14, 12
    grid = []
    for iy in range(ny + 1):
        ty = iy / ny
        py = -2.30 + 4.60 * ty
        row = []
        for ix in range(nx + 1):
            tx = ix / nx
            px = -2.55 + 5.10 * tx
            mound = 0.082 * (math.sin(math.pi * tx) ** 0.65) * (math.sin(math.pi * ty) ** 0.65)
            bump = (
                0.014 * math.sin(px * 2.9 + py * 2.3) * math.cos(px * 2.1 - py * 3.2)
                + 0.008 * math.sin(px * 6.3 - py * 5.1)
            )
            pz = 0.352 + mound + (bump if (0 < ix < nx and 0 < iy < ny) else 0.0)
            row.append(sub_s.verts.new((px, py, pz)))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            f = sub_s.faces.new([grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]])
            f.normal_update()
            if f.normal.z < 0.0:
                f.normal_flip()
    mb._finish_sub(sub_s, M_SOIL, smooth=True, recalc_normals=False)

    # 4. Varied Radiating Spiky Ornamental Flax / Dianella Grass Clumps Clustered Near Corners & Edges
    # Leaves the generous central bark mulch bed open & uncluttered for UE 5.9 PVE shrubs & hibiscus!
    rng = random.Random(2026)
    grass_clumps = [
        # (gx, gy, gz, n_blades, scale_reach, scale_rise)
        # NW corner cluster (3 staggered varied clumps)
        (-2.06, -1.78, 0.37, 16, 1.08, 1.12),
        (-1.52, -1.86, 0.38, 13, 0.90, 0.92),
        (-2.12, -1.24, 0.38, 12, 0.85, 0.88),
        # NE corner cluster (3 staggered varied clumps)
        (2.06, -1.76, 0.37, 16, 1.06, 1.10),
        (1.54, -1.85, 0.38, 13, 0.88, 0.90),
        (2.10, -1.20, 0.38, 12, 0.84, 0.86),
        # SW corner cluster (3 staggered varied clumps)
        (-2.04, 1.76, 0.37, 16, 1.10, 1.12),
        (-1.48, 1.84, 0.38, 13, 0.92, 0.90),
        (-2.10, 1.22, 0.38, 12, 0.86, 0.88),
        # SE corner cluster (3 staggered varied clumps)
        (2.04, 1.78, 0.37, 16, 1.08, 1.08),
        (1.50, 1.85, 0.38, 13, 0.90, 0.92),
        (2.08, 1.24, 0.38, 12, 0.85, 0.86),
    ]
    for gi, (gx, gy, gz, n_blades, s_reach, s_rise) in enumerate(grass_clumps):
        # Inner tall spiky sword-blade ring + outer gracefully arching perimeter ring!
        for k in range(n_blades):
            is_inner = (k % 3 == 0)
            ang = TAU * k / n_blades + rng.uniform(-0.20, 0.20)
            along = Vector((math.cos(ang), math.sin(ang), 0.0))
            across = Vector((-along.y, along.x, 0.0))
            if is_inner:
                # Taller upright spiky flax sword blades
                reach = rng.uniform(0.22, 0.38) * s_reach
                rise = rng.uniform(0.52, 0.68) * s_rise
                arch_phase = 1.78
                bw = rng.uniform(0.024, 0.036)
            else:
                # Gracefully arching outer ornamental grass blades
                reach = rng.uniform(0.36, 0.56) * s_reach
                rise = rng.uniform(0.38, 0.54) * s_rise
                arch_phase = 2.28
                bw = rng.uniform(0.020, 0.032)

            # Keep outer blade tips safely tucked inside or barely kissing the inner concrete rim
            tip_x = gx + along.x * reach
            tip_y = gy + along.y * reach
            if abs(tip_x) > 2.48:
                reach *= max(0.35, (2.48 - abs(gx)) / max(abs(along.x * reach), 1e-4))
            if abs(tip_y) > 2.23:
                reach *= max(0.35, (2.23 - abs(gy)) / max(abs(along.y * reach), 1e-4))

            blade_rings = []
            for t, spread in ((0.0, 0.52), (0.36, 1.0), (0.74, 0.64), (1.0, 0.06)):
                center = Vector((gx, gy, gz + rise * math.sin(t * arch_phase))) + along * (reach * (t ** 1.42))
                w = bw * spread
                blade_rings.append([
                    tuple(center - across * w),
                    tuple(center + Vector((0, 0, 0.008 * spread))),
                    tuple(center + across * w),
                    tuple(center - Vector((0, 0, 0.005 * spread))),
                ])
            mb.add_loft(blade_rings, M_GRASS, smooth=True, cap_start=True, cap_end=True)


# ---------------------------------------------------------------------------
# Asset Registry & Manifest Definitions
# ---------------------------------------------------------------------------
ASSET_SPECS = {
    "str_equad_fountain": {
        "kind": "structure",
        "title": "Epstein Family Engineering Plaza Stepped Cascading Fountain",
        "asset_name": "SM_EquadFountain",
        "builder": build_equad_fountain,
        "tri_budget": (10000, 32000),
        "nanite": True,
        "split_translucency": ["FountainWater", "FountainFoamWater"],
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at square fountain basin center flush at z=0.00 m; +X aligns with quad ESE axis (118.13 deg); +Y aligns with quad NNE axis (28.13 deg).",
        },
        "provenance": [
            {
                "type": "photo",
                "source": "gsv6_fountain_closeup.jpg, ohe12_fountain_closeup.jpg, step_19_shot_3.png, William Schwerin GSV 2016-06 (USC Viterbi Epstein Plaza)",
                "license": "USC Viterbi Public Press / Reference Only",
                "date": "2026-12-02",
                "notes": "10.40 m x 10.40 m square precast concrete curb (0.34 m wide, 0.20 m tall), dark river-pebble basin floor (Z=0.04 m) + flush 1.20 m West corner pump pad, main water sheet at Z=0.14 m, exact 2-fold 180-deg symmetric cantilevered mossy-ochre stone slabs over 0.50 m inset dark pedestals, continuous parabolic translucent waterfall curtains (u=length_m, v=0..1), razor-thin wavy impact foam bands, 18 (2 x 3x3, spacing 0.54 m) soft rounded bubbling jets (v=0..1) on flush stainless nozzles, and hidden slim recessed under-slab LED light bars.",
            },
            {
                "type": "map",
                "source": "Data/City/normalized/equad/attributes.json plaza.fountain + Data/City/raw/research/equad_2026-11/plaza_layout.md §3.2",
                "license": "Project Data",
                "date": "2026-12-01",
                "notes": "Center (-40.5, 23.0), outer_size_m=10.40, aligned to 118.13 deg campus axis.",
            },
        ],
        "dim_evidence": "10.40 x 10.40 m footprint from attributes.json & Esri Zoom-20 imagery; 0.20 m curb, 0.88 m upper jet trays, and ~1.52 m peak bubbling jet crest verified from gsv6_fountain_closeup, ohe12_fountain_closeup & step_19_shot_3.",
        "material_slots": [
            {"name": "FountainConcrete",    "rgba": [0.58, 0.56, 0.52, 1.0], "roughness": 0.72, "metallic": 0.0},
            {"name": "FountainWetStone",    "rgba": [0.24, 0.22, 0.14, 1.0], "roughness": 0.34, "metallic": 0.0},
            {"name": "FountainBasinFloor",  "rgba": [0.09, 0.105, 0.095, 1.0], "roughness": 0.28, "metallic": 0.0},
            {"name": "FountainWater",       "rgba": [0.14, 0.28, 0.30, 1.0], "roughness": 0.04, "metallic": 0.0},
            {"name": "FountainFoamWater",   "rgba": [0.86, 0.91, 0.94, 1.0], "roughness": 0.25, "metallic": 0.0},
            {"name": "FountainNozzleMetal", "rgba": [0.56, 0.58, 0.60, 1.0], "roughness": 0.26, "metallic": 0.88},
            {"name": "FountainLampGlow",    "rgba": [1.00, 0.82, 0.56, 1.0], "roughness": 0.15, "metallic": 0.0},
        ],
    },
    "prop_tau_beta_pi_bent": {
        "kind": "street",
        "title": "Tau Beta Pi Honor Society Bent Monument",
        "asset_name": "SM_TauBetaPiBent",
        "builder": build_tau_beta_pi_bent,
        "tri_budget": (3000, 8000),
        "nanite": True,
        "split_translucency": [],
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at square plinth center flush at z=0.00 m; +X faces forward (memorial plaque & front elevation of Bent trestle).",
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/plaza/equad_lawn_vivian_01.jpg + plaza_layout.md §3.3",
                "license": "USC Viterbi Reference Only",
                "date": "2026-12-01",
                "notes": "Stepped buff stone plinth (0.90 m) with front bronze memorial plaque, tapered black granite pedestal, and 3D bronze Tau Beta Pi engineering trestle Bent (~1.75 m total height).",
            },
        ],
        "dim_evidence": "Height 1.75 m and stepped plinth proportions derived from equad_lawn_vivian_01.jpg relative to adjacent pedestrians and Vivian Hall pilotis steps.",
        "material_slots": [
            {"name": "MonumentPlinthStone",  "rgba": [0.58, 0.55, 0.50, 1.0], "roughness": 0.74, "metallic": 0.0},
            {"name": "MonumentBlackGranite", "rgba": [0.028, 0.030, 0.034, 1.0], "roughness": 0.14, "metallic": 0.04},
            {"name": "MonumentBronze",       "rgba": [0.44, 0.31, 0.14, 1.0], "roughness": 0.30, "metallic": 0.86},
        ],
    },
    "prop_graduates_sculpture": {
        "kind": "street",
        "title": "The Graduates Stainless Steel Sculpture (Pascal '82)",
        "asset_name": "SM_GraduatesSculpture",
        "builder": build_graduates_sculpture,
        "tri_budget": (5000, 14000),
        "nanite": True,
        "split_translucency": [],
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at square stone base plinth center flush at z=0.00 m; +X is the forward viewing face of both graduate figures; C-arc bows toward +Y.",
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/plaza/equad_hedco_graduates_01.jpg + plaza_layout.md §3.3",
                "license": "USC Viterbi Reference Only",
                "date": "2026-12-01",
                "notes": "Pascal '82 modernist sculpture at HEDCO SW corner: square stone plinth, sweeping thick C-shaped dark bronze ribbon arc, and two slender faceted stainless-steel graduate figures in academic gowns & mortarboards (~5.45 m total height).",
            },
        ],
        "dim_evidence": "Total height ~5.45 m derived from equad_hedco_graduates_01.jpg compared against adjacent 3-story HEDCO brick piers and pedestrians.",
        "material_slots": [
            {"name": "SculpturePlinthStone", "rgba": [0.52, 0.50, 0.47, 1.0], "roughness": 0.74, "metallic": 0.0},
            {"name": "SculptureArcBronze",   "rgba": [0.14, 0.095, 0.072, 1.0], "roughness": 0.42, "metallic": 0.76},
            {"name": "SculptureStainless",   "rgba": [0.64, 0.66, 0.69, 1.0], "roughness": 0.22, "metallic": 0.92},
        ],
    },
    "prop_armstrong_statue": {
        "kind": "street",
        "title": "Neil Armstrong 8-Foot Bronze Statue (Jon Hair, 2013)",
        "asset_name": "SM_ArmstrongStatue",
        "builder": build_armstrong_statue,
        "tri_budget": (8000, 26000),
        "nanite": True,
        "split_translucency": [],
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at concrete pedestal center flush at z=0.00 m; +X is the front dedication plaque and gaze direction of Neil Armstrong.",
        },
        "provenance": [
            {
                "type": "photo",
                "source": "Adam Chung GSV 2016-06 (media_1796194899177_9ea9b4b1.jpg / gsv3) + E:/USCViterbiData/refs/equad/plaza/equad_armstrong_statue_01.jpg + plaza_layout.md §3.3",
                "license": "USC Viterbi Reference Only",
                "date": "2026-12-02",
                "notes": "8-ft (2.44 m) bronze statue by Jon Hair standing directly on a crisp 1.10 x 1.10 x 0.45 m chamfered brushed concrete plinth (~2.89 m overall) with centered 0.46 x 0.30 m raised-border gold-bronze dedication plaque on +X; Apollo A7L pre-launch pressure suit with shoulder mobility seams, chest umbilical valves, ribbed lunar overshoe boots, open-visor Apollo helmet cradled under right arm (-Y), and high-res sculpted bronze portrait head with combed 1960s hair.",
            },
        ],
        "dim_evidence": "1.10 x 1.10 x 0.45 m square concrete pedestal with 0.46 x 0.30 m front plaque plus 2.44 m bronze figure (~2.89 m total) verified from Adam Chung GSV 2016-06 (gsv3).",
        "material_slots": [
            {"name": "MonumentConcrete", "rgba": [0.56, 0.55, 0.52, 1.0], "roughness": 0.74, "metallic": 0.0},
            {"name": "MonumentBronze",   "rgba": [0.52, 0.38, 0.17, 1.0], "roughness": 0.28, "metallic": 0.86},
            {"name": "StatueBronze",     "rgba": [0.13, 0.098, 0.068, 1.0], "roughness": 0.32, "metallic": 0.80},
        ],
    },
    "prop_equad_seat_planter": {
        "kind": "street",
        "title": "Epstein Plaza Cantilevered Concrete Seat-Wall Planter",
        "asset_name": "SM_EquadSeatPlanter",
        "builder": build_equad_seat_planter,
        "tri_budget": (2000, 6000),
        "nanite": True,
        "split_translucency": [],
        "origin": {
            "rule": "center_ground",
            "notes": "Origin at 6.00 x 5.50 m planter footprint center flush at z=0.00 m; +X along 6.00 m ESE dimension (118.13 deg); +Y along 5.50 m NNE dimension.",
        },
        "provenance": [
            {
                "type": "photo",
                "source": "E:/USCViterbiData/refs/equad/plaza/equad_overview_02.jpg, equad_overview_03.jpg, equad_axis_east_01.jpg + build_equad_blockout.py",
                "license": "USC Viterbi Reference Only",
                "date": "2026-12-01",
                "notes": "Precast cantilevered concrete seat-wall rim (0.46 m wide, 0.48 m seat height) with 10 cm recessed dark toe-kick shadow base, stainless anti-skate clips, open mounded redwood mulch bed (ready for UE 5.9 PVE Nanite shrubs & hibiscus), and 12 corner-clustered radiating spiky ornamental flax/grass clumps.",
            },
        ],
        "dim_evidence": "6.00 x 5.50 m outer plan matching the brick-plaza planter islands in build_equad_blockout.py; 0.48 m seat height and 10 cm cantilever verified from equad_overview_02.jpg & equad_overview_03.jpg.",
        "material_slots": [
            {"name": "PlanterSeatConcrete", "rgba": [0.57, 0.56, 0.53, 1.0], "roughness": 0.72, "metallic": 0.0},
            {"name": "PlanterToeKickStone", "rgba": [0.18, 0.18, 0.17, 1.0], "roughness": 0.80, "metallic": 0.0},
            {"name": "PlanterSteelClip",    "rgba": [0.56, 0.58, 0.60, 1.0], "roughness": 0.28, "metallic": 0.88},
            {"name": "PlanterSoil",         "rgba": [0.068, 0.046, 0.032, 1.0], "roughness": 0.92, "metallic": 0.0},
            {"name": "PlanterGrassFoliage", "rgba": [0.095, 0.175, 0.052, 1.0], "roughness": 0.48, "metallic": 0.0},
        ],
    },
}


# ---------------------------------------------------------------------------
# Build & Verify One Asset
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
    obj = mb.build_object(spec["asset_name"], coll, materials)
    bpy.context.view_layer.update()

    # Strict geometric validation
    data = obj.data
    data.calc_loop_triangles()
    tri_count = len(data.loop_triangles)
    vert_count = len(data.vertices)
    z_min = min(v.co.z for v in data.vertices)
    z_max = max(v.co.z for v in data.vertices)
    used_slots = {p.material_index for p in data.polygons}
    expected_slots = set(range(len(materials)))
    if used_slots != expected_slots:
        missing = [materials[i].name for i in sorted(expected_slots - used_slots)]
        raise RuntimeError(f"{asset_id}: unused material slots: {missing}")
    if abs(z_min) > 1e-4:
        raise RuntimeError(f"{asset_id}: Z_min={z_min:.5f} != 0.000")
    lo, hi = spec["tri_budget"]
    if not (lo <= tri_count <= hi):
        raise RuntimeError(f"{asset_id}: tri_count={tri_count} outside target [{lo}, {hi}]")

    # Verify outward/upward normals on translucent water slot (horizontal sheets face +Z; curved cascade veils face outward!)
    if "FountainWater" in spec["split_translucency"]:
        w_idx = next(i for i, m in enumerate(materials) if m.name == "FountainWater")
        bad = sum(
            1 for p in data.polygons
            if p.material_index == w_idx and p.normal.z < -0.1
        )
        if bad > 0:
            raise RuntimeError(f"{asset_id}: {bad} FountainWater polygons face downward!")

    # Per-slot triangle breakdown
    tris_per_slot = [0] * len(materials)
    for tri in data.loop_triangles:
        tris_per_slot[tri.material_index] += 1

    dims = [round(float(v), 4) for v in obj.dimensions]

    # Save .blend and asset.json
    asset_dir = REPO / "Art" / "Source" / "street" / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    blend_path = asset_dir / f"{asset_id}.blend"
    manifest_path = asset_dir / "asset.json"

    # Nice viewport camera framing inside saved .blend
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
        "kind": spec["kind"],
        "title": spec["title"],
        "status": "wip",
        "source": {
            "blend_file": f"{asset_id}.blend",
            "collection": coll_name,
            "generator": "Tools/blender/make_equad_hero_props.py",
            "parameters": {
                "asset": asset_id,
            },
            "mesh_statistics": {
                "vertices": vert_count,
                "triangles": tri_count,
                "triangles_per_slot": {
                    slots_json[i]["name"]: tris_per_slot[i] for i in range(len(slots_json))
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
            "nanite": spec["nanite"],
            "split_translucency": spec["split_translucency"],
        },
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary = {
        "asset_id": asset_id,
        "blend": str(blend_path.relative_to(REPO)),
        "manifest": str(manifest_path.relative_to(REPO)),
        "vertices": vert_count,
        "triangles": tri_count,
        "z_bounds_m": [round(z_min, 5), round(z_max, 4)],
        "dimensions_m": dims,
        "slots": [s["name"] for s in slots_json],
    }
    print("BUILT", json.dumps(summary), flush=True)
    return summary


# ---------------------------------------------------------------------------
# Cycles 32-Sample Verification Contact Sheet Renderer
# ---------------------------------------------------------------------------
def render_contact_sheet(output_path: Path):
    """Render 6 crisp Cycles 32-sample views (all 5 assets + Fountain closeup) & composite 3x2 sheet."""
    import numpy as np

    panel_w, panel_h = 800, 620
    # 6 panels: (asset_id, camera_dir_vec, dist_mult, aim_z_frac, lens_mm, label)
    panels = [
        ("str_equad_fountain",       (0.62, -1.00, 0.34), 1.32, 0.44, 42.0, "1. str_equad_fountain (Overview)"),
        ("str_equad_fountain",       (-0.34, -1.00, 0.20), 0.74, 0.54, 52.0, "1b. str_equad_fountain (Jets & Tiers)"),
        ("prop_tau_beta_pi_bent",    (1.00, -0.52, 0.22), 1.85, 0.50, 50.0, "2. prop_tau_beta_pi_bent"),
        ("prop_graduates_sculpture", (1.00, -0.45, 0.20), 1.72, 0.50, 48.0, "3. prop_graduates_sculpture"),
        ("prop_armstrong_statue",    (1.00, -0.42, 0.14), 1.78, 0.51, 52.0, "4. prop_armstrong_statue"),
        ("prop_equad_seat_planter",  (0.75, -0.92, 0.48), 1.34, 0.42, 42.0, "5. prop_equad_seat_planter"),
    ]

    tmp_dir = output_path.parent / "_panels"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rendered_arrays = []

    for idx, (aid, view_vec, d_mul, z_frac, lens, _label) in enumerate(panels):
        blend_file = REPO / "Art" / "Source" / "street" / aid / f"{aid}.blend"
        bpy.ops.wm.open_mainfile(filepath=str(blend_file))
        scene = bpy.context.scene
        obj = bpy.data.objects[ASSET_SPECS[aid]["asset_name"]]
        bpy.context.view_layer.update()

        # Compute bounding box center & radius
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        mins = Vector((min(p.x for p in corners), min(p.y for p in corners), min(p.z for p in corners)))
        maxs = Vector((max(p.x for p in corners), max(p.y for p in corners), max(p.z for p in corners)))
        ext = maxs - mins
        aim = Vector((0.5 * (mins.x + maxs.x), 0.5 * (mins.y + maxs.y), mins.z + ext.z * z_frac))
        radius = max(ext.x, ext.y, ext.z) * 0.5

        # Studio terracotta-plaza / neutral architectural ground plane
        bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 0.0, -0.002))
        g_obj = bpy.context.object
        g_col = (0.36, 0.21, 0.16, 1.0) if aid in ("str_equad_fountain", "prop_equad_seat_planter") else (0.46, 0.44, 0.41, 1.0)
        g_mat = make_material({"name": "PreviewGround", "rgba": list(g_col), "roughness": 0.85, "metallic": 0.0})
        g_obj.data.materials.append(g_mat)

        # Camera
        cam_data = bpy.data.cameras.new("PreviewCam")
        cam_data.lens = lens
        cam_data.clip_start = 0.05
        cam_data.clip_end = 500.0
        cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
        scene.collection.objects.link(cam_obj)
        vdir = Vector(view_vec).normalized()
        dist = max(1.8, radius * 2.55 * d_mul)
        cam_obj.location = aim + vdir * dist
        cam_obj.rotation_euler = (aim - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_obj

        # Warm SoCal sunny sky + key sunlight + soft rim fill
        world = bpy.data.worlds.new("SoCalSky")
        if not getattr(world, "node_tree", None):
            world.use_nodes = True
        nt = world.node_tree
        bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_disc = False
        sky.sun_elevation = math.radians(38.0)
        sky.sun_rotation = math.radians(145.0)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.28
        scene.world = world

        sun_data = bpy.data.lights.new("KeySun", "SUN")
        sun_data.energy = 3.8
        sun_data.color = (1.0, 0.955, 0.88)
        sun_data.angle = math.radians(1.5)
        sun_obj = bpy.data.objects.new("KeySun", sun_data)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = Vector((-0.65, 0.48, -0.78)).to_track_quat("-Z", "Y").to_euler()

        # Subtle cool fill light on shadow side so dark bronze/granite silhouettes read clearly
        fill_data = bpy.data.lights.new("FillSun", "SUN")
        fill_data.energy = 0.75
        fill_data.color = (0.78, 0.88, 1.0)
        fill_data.angle = math.radians(24.0)
        fill_obj = bpy.data.objects.new("FillSun", fill_data)
        scene.collection.objects.link(fill_obj)
        fill_obj.rotation_euler = Vector((0.70, -0.60, -0.45)).to_track_quat("-Z", "Y").to_euler()

        # Cycles 32 samples + OpenImageDenoise
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 32
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 6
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
        print(f"RENDERED panel {idx + 1}/6: {panel_file.name}", flush=True)

    # Composite into crisp 3 x 2 contact sheet with dark border gutters
    cols, rows = 3, 2
    pad = 12
    sheet_w = cols * panel_w + (cols + 1) * pad
    sheet_h = rows * panel_h + (rows + 1) * pad
    canvas = np.full((sheet_h, sheet_w, 4), (0.09, 0.095, 0.105, 1.0), dtype=np.float32)

    for idx, arr in enumerate(rendered_arrays):
        r = idx // cols       # 0 = top row, 1 = bottom row
        c = idx % cols
        # Blender image pixels have row 0 at bottom -> top row in final image is y_off high!
        y0 = pad + (rows - 1 - r) * (panel_h + pad)
        x0 = pad + c * (panel_w + pad)
        canvas[y0:y0 + panel_h, x0:x0 + panel_w, :] = arr

    output_path.parent.mkdir(parents=True, exist_ok=True)
    out_img = bpy.data.images.new("Phase5AHeroSheet", width=sheet_w, height=sheet_h, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(output_path)
    out_img.file_format = "PNG"
    out_img.save()
    print(f"CONTACT_SHEET saved: {output_path} ({sheet_w}x{sheet_h})", flush=True)


def render_single_panel(aid: str, output_path: Path, view_vec=(0.75, -0.92, 0.48),
                        d_mul=1.32, z_frac=0.40, lens=42.0, res=(1024, 768)):
    """Render one crisp Cycles 32-sample standalone confirmation PNG for a single asset."""
    blend_file = REPO / "Art" / "Source" / "street" / aid / f"{aid}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(blend_file))
    scene = bpy.context.scene
    obj = bpy.data.objects[ASSET_SPECS[aid]["asset_name"]]
    bpy.context.view_layer.update()

    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mins = Vector((min(p.x for p in corners), min(p.y for p in corners), min(p.z for p in corners)))
    maxs = Vector((max(p.x for p in corners), max(p.y for p in corners), max(p.z for p in corners)))
    ext = maxs - mins
    aim = Vector((0.5 * (mins.x + maxs.x), 0.5 * (mins.y + maxs.y), mins.z + ext.z * z_frac))
    radius = max(ext.x, ext.y, ext.z) * 0.5

    bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 0.0, -0.002))
    g_obj = bpy.context.object
    g_col = (0.36, 0.21, 0.16, 1.0) if aid in ("str_equad_fountain", "prop_equad_seat_planter") else (0.46, 0.44, 0.41, 1.0)
    g_obj.data.materials.append(make_material({"name": "PreviewGround", "rgba": list(g_col), "roughness": 0.85, "metallic": 0.0}))

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = aim + Vector(view_vec).normalized() * max(1.8, radius * 2.55 * d_mul)
    cam_obj.rotation_euler = (aim - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    world = bpy.data.worlds.new("SoCalSky")
    if not getattr(world, "node_tree", None):
        world.use_nodes = True
    nt = world.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(38.0)
    sky.sun_rotation = math.radians(145.0)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.28
    scene.world = world

    sun_data = bpy.data.lights.new("KeySun", "SUN")
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.955, 0.88)
    sun_data.angle = math.radians(1.5)
    sun_obj = bpy.data.objects.new("KeySun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Vector((-0.65, 0.48, -0.78)).to_track_quat("-Z", "Y").to_euler()

    fill_data = bpy.data.lights.new("FillSun", "SUN")
    fill_data.energy = 0.75
    fill_data.color = (0.78, 0.88, 1.0)
    fill_data.angle = math.radians(24.0)
    fill_obj = bpy.data.objects.new("FillSun", fill_data)
    scene.collection.objects.link(fill_obj)
    fill_obj.rotation_euler = Vector((0.70, -0.60, -0.45)).to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(output_path)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_SINGLE: {output_path}", flush=True)


def render_track2_proof(output_path: Path):
    """Render crisp 2-panel Cycles 40-sample Track 2 proof sheet:
    Left:  str_equad_fountain close oblique view (gsv6/ohe12 vantage: curb, slabs, curtains, 18 soft jets, zero icospheres)
    Right: prop_armstrong_statue frontal close-up on 0.45 m plaque plinth (face, A7L suit, cradled helmet, plaque)
    """
    import numpy as np

    panel_w, panel_h = 1000, 800
    panels = [
        # (asset_id, cam_dir, dist_mult, aim_z_frac, lens_mm, sun_dir, ground_rgba)
        ("str_equad_fountain",    (-0.78, -0.94, 0.34), 1.04, 0.42, 42.0, (-0.55,  0.48, -0.78), (0.36, 0.21, 0.16, 1.0)),
        ("prop_armstrong_statue", ( 1.00, -0.26, 0.08), 1.64, 0.50, 52.0, (-0.72, -0.52, -0.62), (0.14, 0.10, 0.07, 1.0)),
    ]

    tmp_dir = output_path.parent / "_track2_panels"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    rendered_arrays = []

    for idx, (aid, view_vec, d_mul, z_frac, lens, sun_dir, g_col) in enumerate(panels):
        blend_file = REPO / "Art" / "Source" / "street" / aid / f"{aid}.blend"
        bpy.ops.wm.open_mainfile(filepath=str(blend_file))
        scene = bpy.context.scene
        obj = bpy.data.objects[ASSET_SPECS[aid]["asset_name"]]
        bpy.context.view_layer.update()

        # In daytime proof shot, keep hidden under-slab LED strip unlit (matches California daytime!)
        for mat in obj.data.materials:
            if mat and mat.name == "FountainLampGlow" and getattr(mat, "node_tree", None):
                bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf and "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = 0.2

        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        mins = Vector((min(p.x for p in corners), min(p.y for p in corners), min(p.z for p in corners)))
        maxs = Vector((max(p.x for p in corners), max(p.y for p in corners), max(p.z for p in corners)))
        ext = maxs - mins
        aim = Vector((0.5 * (mins.x + maxs.x), 0.5 * (mins.y + maxs.y), mins.z + ext.z * z_frac))
        radius = max(ext.x, ext.y, ext.z) * 0.5

        bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 0.0, -0.002))
        g_obj = bpy.context.object
        g_obj.data.materials.append(make_material({"name": "PreviewGround", "rgba": list(g_col), "roughness": 0.86, "metallic": 0.0}))

        cam_data = bpy.data.cameras.new("Track2Cam")
        cam_data.lens = lens
        cam_data.clip_start = 0.05
        cam_data.clip_end = 500.0
        cam_obj = bpy.data.objects.new("Track2Cam", cam_data)
        scene.collection.objects.link(cam_obj)
        cam_obj.location = aim + Vector(view_vec).normalized() * max(1.8, radius * 2.45 * d_mul)
        cam_obj.rotation_euler = (aim - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_obj

        world = bpy.data.worlds.new("SoCalSky")
        if not getattr(world, "node_tree", None):
            world.use_nodes = True
        nt = world.node_tree
        bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_disc = False
        sky.sun_elevation = math.radians(40.0)
        sky.sun_rotation = math.radians(145.0)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.30
        scene.world = world

        sun_data = bpy.data.lights.new("KeySun", "SUN")
        sun_data.energy = 4.0
        sun_data.color = (1.0, 0.96, 0.89)
        sun_data.angle = math.radians(1.5)
        sun_obj = bpy.data.objects.new("KeySun", sun_data)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = Vector(sun_dir).to_track_quat("-Z", "Y").to_euler()

        fill_data = bpy.data.lights.new("FillSun", "SUN")
        fill_data.energy = 0.85
        fill_data.color = (0.78, 0.88, 1.0)
        fill_data.angle = math.radians(24.0)
        fill_obj = bpy.data.objects.new("FillSun", fill_data)
        scene.collection.objects.link(fill_obj)
        fill_obj.rotation_euler = Vector((-sun_dir[0], -sun_dir[1], -0.45)).to_track_quat("-Z", "Y").to_euler()

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 40
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 8
        scene.cycles.transparent_max_bounces = 8
        scene.render.resolution_x = panel_w
        scene.render.resolution_y = panel_h
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"

        panel_file = tmp_dir / f"track2_{idx}_{aid}.png"
        scene.render.filepath = str(panel_file)
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(str(panel_file))
        arr = np.array(img.pixels[:], dtype=np.float32).reshape((panel_h, panel_w, 4))
        rendered_arrays.append(arr)
        bpy.data.images.remove(img)
        print(f"RENDERED Track2 panel {idx + 1}/2: {panel_file.name}", flush=True)

    pad = 12
    sheet_w = 2 * panel_w + 3 * pad
    sheet_h = panel_h + 2 * pad
    canvas = np.full((sheet_h, sheet_w, 4), (0.09, 0.095, 0.105, 1.0), dtype=np.float32)
    for idx, arr in enumerate(rendered_arrays):
        x0 = pad + idx * (panel_w + pad)
        canvas[pad:pad + panel_h, x0:x0 + panel_w, :] = arr

    output_path.parent.mkdir(parents=True, exist_ok=True)
    out_img = bpy.data.images.new("Track2ProofSheet", width=sheet_w, height=sheet_h, alpha=False)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = str(output_path)
    out_img.file_format = "PNG"
    out_img.save()
    print(f"TRACK2_PROOF saved: {output_path} ({sheet_w}x{sheet_h})", flush=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Run make_equad_hero_props.py in Blender background mode.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Build all 5 Phase 5A hero assets.")
    parser.add_argument("--asset", choices=list(ASSET_SPECS.keys()), help="Build one specific hero asset.")
    parser.add_argument("--render-sheet", type=Path, help="Render Cycles 32-sample contact sheet to path.")
    parser.add_argument("--render-single", type=Path, help="Render standalone Cycles 32-sample PNG for --asset.")
    parser.add_argument("--render-track2", type=Path, help="Render crisp 2-panel Track 2 proof sheet to path.")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)

    if not args.all and not args.asset and not args.render_sheet and not args.render_track2:
        parser.error("Specify --all, --asset <id>, --render-sheet <png>, and/or --render-track2 <png>")

    targets = list(ASSET_SPECS.keys()) if args.all else ([args.asset] if args.asset else [])
    for aid in targets:
        build_asset(aid)

    if args.render_single:
        if not args.asset:
            parser.error("--render-single requires --asset <id>")
        render_single_panel(args.asset, args.render_single.resolve())

    if args.render_sheet:
        render_contact_sheet(args.render_sheet.resolve())

    if args.render_track2:
        render_track2_proof(args.render_track2.resolve())


if __name__ == "__main__":
    main()
