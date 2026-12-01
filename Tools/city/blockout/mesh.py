"""Triangle meshes: the container written to blockout.json and the shapes added to it.

Plan coordinates are written to the millimetre and heights to a tenth of a millimetre.
"""
import math

import mapbox_earcut
import numpy

from .constants import SIMPLIFY_M


def tidy(value, digits=3):
    """A coordinate as it is written out: rounded, and never a negative zero."""
    return round(value, digits) + 0.0


def level(z):
    """A height as it is written out, to a tenth of a millimetre."""
    return tidy(z, 4)


class Mesh:
    def __init__(self):
        self.vertices = []
        self.triangles = []
        # Optional RGBA per vertex; used to carry per-building facade data to the material.
        self.colors = []
        self._welded = {}

    def weld(self, x, y, z):
        """Index of the vertex at a position, shared by everything that asks for the same position."""
        vertex = (tidy(x), tidy(y), level(z))
        index = self._welded.get(vertex)
        if index is None:
            index = self._welded[vertex] = len(self.vertices)
            self.vertices.append(list(vertex))
        return index

    def add_prism(self, polygon, top, bottom, color=None):
        """Top face of polygon at z=top, plus walls down to z=bottom when lower. For solids that
        stand on the ground; the ground itself is laid as one surface in surface.py."""
        polygon = polygon.simplify(SIMPLIFY_M)
        if polygon.is_empty or polygon.area < 0.05:
            return
        rings = [list(polygon.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in polygon.interiors]
        flat = numpy.array([p for ring in rings for p in ring], dtype=numpy.float64)
        ends = numpy.cumsum([len(ring) for ring in rings]).astype(numpy.uint32)
        indices = mapbox_earcut.triangulate_float64(flat, ends)
        base = len(self.vertices)
        top, bottom = level(top), level(bottom)
        self.vertices.extend([tidy(x), tidy(y), top] for x, y in flat.tolist())
        if color is not None:
            self.colors.extend([list(color)] * len(flat))
        for a, b, c in indices.reshape(-1, 3).tolist():
            # Make the top face wind counter-clockwise seen from above.
            (ax, ay), (bx, by), (cx, cy) = flat[a], flat[b], flat[c]
            if (bx - ax) * (cy - ay) - (cx - ax) * (by - ay) < 0:
                b, c = c, b
            self.triangles.append([base + a, base + b, base + c])
        if bottom >= top:
            return
        for index, ring in enumerate(rings):
            signed = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1]))
            # Outward walls: the exterior runs counter-clockwise, holes clockwise.
            if (signed < 0) == (index == 0):
                ring = ring[::-1]
            for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
                start = len(self.vertices)
                self.vertices.extend([
                    [tidy(x0), tidy(y0), bottom], [tidy(x1), tidy(y1), bottom],
                    [tidy(x1), tidy(y1), top], [tidy(x0), tidy(y0), top],
                ])
                self.triangles.extend([[start, start + 1, start + 2], [start, start + 2, start + 3]])
                if color is not None:
                    self.colors.extend([list(color)] * 4)


def _corners_to_keep(profiles, tolerance):
    """Stations along a strip that are needed for straight runs between them to follow the profiles."""
    last = profiles.shape[1] - 1
    keep, pending = {0, last}, [(0, last)]
    while pending:
        low, high = pending.pop()
        if high - low < 2:
            continue
        share = (numpy.arange(low + 1, high) - low) / (high - low)
        chord = profiles[:, low, None] + (profiles[:, high, None] - profiles[:, low, None]) * share
        miss = numpy.abs(profiles[:, low + 1:high] - chord).max(axis=0)
        worst = int(miss.argmax())
        if miss[worst] > tolerance:
            keep.add(low + 1 + worst)
            pending += [(low, low + 1 + worst), (low + 1 + worst, high)]
    return sorted(keep)


def add_strip(mesh, start, end, half_width, heights, step=0.25, tolerance=0.001):
    """A rectangle from start to end, facing up and lying on a surface: one paint mark.

    `heights` gives the height at each point of an (n, 2) array. The surface is read every `step`
    metres along both edges of the strip, and the strip is cut across wherever a straight run
    would leave the surface by more than `tolerance`.
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1e-4:
        return
    nx, ny = -dy / length * half_width, dx / length * half_width
    share = numpy.linspace(0.0, 1.0, max(1, int(math.ceil(length / step))) + 1)
    centre = numpy.column_stack([start[0] + dx * share, start[1] + dy * share])
    right, left = centre - (nx, ny), centre + (nx, ny)
    profiles = numpy.asarray(heights(numpy.concatenate([right, left]))).reshape(2, len(share))
    base = len(mesh.vertices)
    kept = _corners_to_keep(profiles, tolerance)
    for index in kept:
        mesh.vertices.append([tidy(right[index][0]), tidy(right[index][1]), level(profiles[0][index])])
        mesh.vertices.append([tidy(left[index][0]), tidy(left[index][1]), level(profiles[1][index])])
    for k in range(len(kept) - 1):
        r0, l0, r1, l1 = base + 2 * k, base + 2 * k + 1, base + 2 * k + 2, base + 2 * k + 3
        mesh.triangles.extend([[r0, r1, l1], [r0, l1, l0]])


def add_triangle(mesh, corners, heights, tolerance=0.001):
    """A triangle facing up and lying on a surface, cut into 4, 16 or 64 where the surface bends under it."""
    (ax, ay), (bx, by), (cx, cy) = corners
    if (bx - ax) * (cy - ay) - (cx - ax) * (by - ay) < 0:
        corners = [corners[0], corners[2], corners[1]]
    a, b, c = (numpy.array(corner, dtype=float) for corner in corners)

    def lattice(n):
        nodes = [(i, j) for i in range(n + 1) for j in range(n + 1 - i)]
        points = numpy.array([a + (b - a) * (i / n) + (c - a) * (j / n) for i, j in nodes])
        return nodes, points, dict(zip(nodes, numpy.asarray(heights(points)).tolist()))

    n = 1
    nodes, points, z = lattice(n)
    while n < 8:
        _, _, finer = lattice(2 * n)
        miss = 0.0
        for (i, j), value in finer.items():
            if i % 2 == 0 and j % 2 == 0:
                continue
            # The two coarse nodes this finer node lies halfway between.
            if i % 2 and j % 2:
                ends = ((i + 1) // 2, (j - 1) // 2), ((i - 1) // 2, (j + 1) // 2)
            elif i % 2:
                ends = ((i - 1) // 2, j // 2), ((i + 1) // 2, j // 2)
            else:
                ends = (i // 2, (j - 1) // 2), (i // 2, (j + 1) // 2)
            miss = max(miss, abs(value - (z[ends[0]] + z[ends[1]]) / 2))
        if miss <= tolerance:
            break
        n *= 2
        nodes, points, z = lattice(n)
    base = len(mesh.vertices)
    index = {node: base + k for k, node in enumerate(nodes)}
    mesh.vertices.extend([tidy(x), tidy(y), level(z[node])] for node, (x, y) in zip(nodes, points.tolist()))
    for i in range(n):
        for j in range(n - i):
            mesh.triangles.append([index[(i, j)], index[(i + 1, j)], index[(i, j + 1)]])
            if i + j < n - 1:
                mesh.triangles.append([index[(i + 1, j)], index[(i + 1, j + 1)], index[(i, j + 1)]])


def add_solid(mesh, vertices, triangles, centre):
    """Append a closed convex-ish solid, winding every triangle to face away from `centre`."""
    base = len(mesh.vertices)
    mesh.vertices.extend([tidy(x), tidy(y), level(z)] for x, y, z in vertices)
    for a, b, c in triangles:
        pa, pb, pc = vertices[a], vertices[b], vertices[c]
        normal = [(pb[i - 2] - pa[i - 2]) * (pc[i - 1] - pa[i - 1]) - (pb[i - 1] - pa[i - 1]) * (pc[i - 2] - pa[i - 2]) for i in range(3)]
        outward = [(pa[i] + pb[i] + pc[i]) / 3 - centre[i] for i in range(3)]
        if sum(n * o for n, o in zip(normal, outward)) < 0:
            b, c = c, b
        mesh.triangles.append([base + a, base + b, base + c])


def add_column(mesh, x, y, z0, z1, r0, r1, sides=7):
    """Tapered column standing on (x, y), closed at both ends."""
    ring = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    vertices = [(x + r0 * c, y + r0 * s, z0) for c, s in ring] + [(x + r1 * c, y + r1 * s, z1) for c, s in ring]
    vertices += [(x, y, z0), (x, y, z1)]
    triangles = []
    for i in range(sides):
        j = (i + 1) % sides
        triangles += [(i, j, sides + j), (i, sides + j, sides + i), (2 * sides, i, j), (2 * sides + 1, sides + i, sides + j)]
    add_solid(mesh, vertices, triangles, (x, y, (z0 + z1) / 2))


def add_arc(mesh, start, end, apex_height, radius=0.10, segments=8):
    """A thin triangular tube along a parabola from start to end, for a fountain jet."""
    points = []
    for i in range(segments + 1):
        t = i / segments
        points.append((start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t,
                       start[2] + (end[2] - start[2]) * t + apex_height * 4 * t * (1 - t)))
    for (x0, y0, z0), (x1, y1, z1) in zip(points, points[1:]):
        vertices = []
        for px, py, pz in ((x0, y0, z0), (x1, y1, z1)):
            vertices += [(px + radius * math.cos(a), py + radius * math.sin(a), pz + radius * 0.6 * math.cos(a * 2)) for a in (0.0, 2.094, 4.189)]
        triangles = []
        for i in range(3):
            j = (i + 1) % 3
            triangles += [(i, j, 3 + j), (i, 3 + j, 3 + i)]
        add_solid(mesh, vertices, triangles, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
