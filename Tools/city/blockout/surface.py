"""The ground as one surface without cracks.

ground.py and kerbs.py say what every part of the square is. Here the outlines of those parts,
offset contours of the road surface and the fold lines of the ramps are laid into one planar
arrangement on a millimetre grid. Each face of the arrangement belongs to one kind of ground and
takes its heights from that kind's height function. Two faces that meet share their edge vertex for
vertex, so the surface cannot open between them, and wherever their heights differ along the edge a
wall closes the step: that is the kerb face.

The road's height depends only on the distance to the nearest kerb, so it is constant along the
contours and nearly straight between them. A crown that falls between two contours is cut off
flat at the lower one, so the mesh lies at most crossfall * CONTOUR_STEP_M below the height
function, and only there.

Needs shapely 2.1 or later, for noding on a grid and constrained_delaunay_triangles.
"""
import numpy
import shapely
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.strtree import STRtree

from .constants import SIMPLIFY_M
from .mesh import Mesh

GRID_M = 0.001
CONTOUR_STEP_M = 0.5
# A contour is only a row of mesh edges; its vertices get their true heights wherever they lie, and
# at the road's slope a few centimetres in plan are a fraction of a millimetre in height.
CONTOUR_SIMPLIFY_M = 0.03
# Slopes are reported for facets at least this wide: the size of the ball a wheel is found with.
FACET_WIDTH_M = 0.2
ROAD = ("carriageway", "alley", "cycle_track")
KINDS = ("carriageway", "alley", "cycle_track", "water", "kerb", "sidewalk", "plaza_grand", "community_brick", "block", "turf")
# Ramps have no material slot of their own; they are part of the kerb.
MESH_OF = {
    "carriageway": "carriageway",
    "alley": "alley",
    "cycle_track": "cycle",
    "sidewalk": "sidewalk",
    "plaza_grand": "plaza_grand",
    "community_brick": "community_brick",
    "block": "block",
    "turf": "turf",
    "water": "water",
    "kerb": "kerb",
    "ramp": "kerb",
}


class RideSurface:
    """The built ground: its faces, what each one is, and the height at any point."""

    def __init__(self, ground, faces, kinds, ramp_of, kerb_lines):
        self.ground = ground
        self.faces = faces              # polygons that tile the square
        self.kinds = kinds              # kind of each face
        self.ramp_of = ramp_of          # index into ground.ramps of each ramp face, else -1
        self.kerb_lines = kerb_lines    # every edge where the road surface meets other ground
        self.walls = []                 # (x0, y0, x1, y1, height) of every step closed by a wall
        self.stats = {}                 # per kind: plan area, height range, steepest slope, triangles
        self.checks = {}                # what building the surface found
        self._tree = STRtree(faces)
        self._kerb_tree = STRtree(kerb_lines) if len(kerb_lines) else None

    def kerb_distances(self, xy):
        """Distance from each point to the nearest edge of the road surface that is not the square's own."""
        points = shapely.points(numpy.asarray(xy, dtype=float).reshape(-1, 2))
        distances = numpy.full(len(points), numpy.inf)
        if self._kerb_tree is not None and len(points):
            (which, _), nearest = self._kerb_tree.query_nearest(points, return_distance=True, all_matches=False)
            distances[which] = nearest
        return distances

    def road_heights(self, xy):
        spec = self.ground.spec
        return self.ground.low + numpy.minimum(spec.crown_rise_cap_m, spec.crossfall * self.kerb_distances(xy))

    def heights_of(self, kind, ramp, xy):
        """Heights of one kind of ground at the points of an (n, 2) array."""
        xy = numpy.asarray(xy, dtype=float).reshape(-1, 2)
        if kind in ROAD:
            return self.road_heights(xy)
        if kind == "ramp":
            return self.ground.ramps[ramp].heights(xy, self.ground.low, self.ground.top)
        return numpy.full(len(xy), self.ground.levels["water"] if kind == "water" else self.ground.top, dtype=float)

    def heights_by_face(self, face_of, xy):
        """Heights of points that each belong to a known face."""
        heights = numpy.empty(len(xy))
        kinds, ramps = self.kinds[face_of], self.ramp_of[face_of]
        for kind in set(kinds.tolist()):
            if kind == "ramp":
                for ramp in set(ramps[kinds == kind].tolist()):
                    chosen = (kinds == kind) & (ramps == ramp)
                    heights[chosen] = self.heights_of(kind, ramp, xy[chosen])
            else:
                heights[kinds == kind] = self.heights_of(kind, -1, xy[kinds == kind])
        return heights

    def faces_at(self, xy):
        """Index of the face under each point, -1 outside the square."""
        points = shapely.points(numpy.asarray(xy, dtype=float).reshape(-1, 2))
        face_of = numpy.full(len(points), -1)
        which, face = self._tree.query(points, predicate="intersects")
        # A point on an edge lies in two faces; take the same one every time.
        order = numpy.lexsort((face, which))[::-1]
        face_of[which[order]] = face[order]
        return face_of

    def sample(self, xy):
        xy = numpy.asarray(xy, dtype=float).reshape(-1, 2)
        face_of = self.faces_at(xy)
        inside = face_of >= 0
        heights = numpy.full(len(xy), numpy.nan)
        heights[inside] = self.heights_by_face(face_of[inside], xy[inside])
        kinds = [self.kinds[face] if face >= 0 else None for face in face_of.tolist()]
        return kinds, heights


def contour_levels(spec):
    """Distances from the kerb at which the road surface gets a row of mesh edges."""
    count = int(numpy.ceil(spec.cap_distance_m / CONTOUR_STEP_M - 1e-9))
    return [min(spec.cap_distance_m, CONTOUR_STEP_M * k) for k in range(1, count + 1)]


def lines_of(geometry):
    """The line strings in a geometry, whatever else it holds."""
    if geometry.is_empty:
        return []
    if geometry.geom_type in ("LineString", "LinearRing"):
        return [geometry]
    return [line for part in getattr(geometry, "geoms", []) for line in lines_of(part)]


def area_of(geometry):
    """The polygons in a geometry as one shape, whatever else it holds."""
    if geometry.geom_type in ("Polygon", "MultiPolygon"):
        return geometry
    return unary_union([part for part in getattr(geometry, "geoms", []) if part.geom_type in ("Polygon", "MultiPolygon")])


def noded(lines):
    """Lines cut wherever they meet, on the grid."""
    return shapely.unary_union(numpy.array([line for geometry in lines for line in lines_of(geometry)], dtype=object), grid_size=GRID_M)


def faces_of(edges):
    faces, _, _, invalid = shapely.polygonize_full([edges])
    if not invalid.is_empty:
        raise ValueError(f"ground surface: {len(shapely.get_parts(invalid))} outlines do not close")
    return numpy.array([orient(face, 1.0) for face in shapely.get_parts(faces)], dtype=object)


def arrange(ground):
    """The faces of the arrangement of every outline, fold line and contour, and what each face is."""
    outlines = [ground.frame.boundary] + [area_of(getattr(ground, kind)).boundary for kind in KINDS]
    for ramp in ground.ramps:
        area = unary_union(ramp.polygons)
        outlines += [polygon.boundary for polygon in ramp.polygons] + [fold.intersection(area) for fold in ramp.folds()]
    # Noding on the grid makes outlines that were computed separately, and differ in their last
    # digits, one and the same line. Each edge between two nodes is then simplified once, for the
    # faces on both of its sides, and noded again in case two simplified edges now cross.
    edges = shapely.simplify(shapely.line_merge(noded(outlines)), SIMPLIFY_M, preserve_topology=False)
    edges = noded([edges])
    # The contours are drawn around the kerb lines as they now are: a tip of raised ground too thin
    # to survive the grid is no longer there to be kept away from.
    faces = faces_of(edges)
    kinds, _, _ = classify(ground, faces)
    road = unary_union(faces[numpy.isin(kinds, ROAD)].tolist())
    kerb_lines = road.boundary.difference(ground.frame.boundary)
    contours = []
    for distance in contour_levels(ground.spec):
        beyond = road.difference(kerb_lines.buffer(distance, quad_segs=8))
        if beyond.is_empty:
            break
        contours.append(beyond.simplify(CONTOUR_SIMPLIFY_M).boundary)
    faces = faces_of(noded([edges] + contours))
    return (faces, *classify(ground, faces), len(contours))


def classify(ground, faces):
    """Kind of ground of each face, and for a ramp face which ramp."""
    points = shapely.point_on_surface(faces)
    kinds = numpy.full(len(faces), None, dtype=object)
    ramp_of = numpy.full(len(faces), -1)
    done = numpy.zeros(len(faces), dtype=bool)
    shapes = [("ramp", index, unary_union(ramp.polygons)) for index, ramp in enumerate(ground.ramps)]
    shapes += [(kind, -1, area_of(getattr(ground, kind))) for kind in KINDS]
    for kind, ramp, shape in shapes:
        shapely.prepare(shape)
        hit = shapely.contains(shape, points) & ~done
        kinds[hit], ramp_of[hit], done[hit] = kind, ramp, True
    # A sliver left between two simplified outlines can have its inner point outside every shape.
    stray = numpy.flatnonzero(~done)
    if len(stray):
        nearest = numpy.argmin([shapely.distance(shape, points[stray]) for _, _, shape in shapes], axis=0)
        for face, choice in zip(stray.tolist(), nearest.tolist()):
            kinds[face], ramp_of[face] = shapes[choice][0], shapes[choice][1]
    return kinds, ramp_of, len(stray)


def add_wall(mesh, p, q, bottom_p, bottom_q, top_p, top_q):
    """A vertical face along p -> q that looks to the right of that direction."""
    a, b = mesh.weld(p[0], p[1], bottom_p), mesh.weld(q[0], q[1], bottom_q)
    c, d = mesh.weld(q[0], q[1], top_q), mesh.weld(p[0], p[1], top_p)
    # Where the step runs out to nothing at one end the wall is a triangle.
    corners = [a, b, c, d] if a != d and b != c else [a, b, c] if b != c else [a, b, d]
    if len(set(corners)) == len(corners):
        mesh.triangles.extend([[corners[0], corners[1], corners[2]]] + ([[corners[0], corners[2], corners[3]]] if len(corners) == 4 else []))


def build(ground):
    """Lay the ground into one surface: sets ground.surface and returns the meshes of the ground."""
    faces, kinds, ramp_of, strays, contours = arrange(ground)
    is_road = numpy.isin(kinds, ROAD)

    # Every ring of every face as a row of edges with the face on their left.
    rings, ring_face = shapely.get_rings(faces, return_index=True)
    corners, corner_ring = shapely.get_coordinates(rings, return_index=True)
    first = numpy.flatnonzero(corner_ring[:-1] == corner_ring[1:])
    edge_face = ring_face[corner_ring[first]]
    grid = numpy.rint(corners / GRID_M).astype(numpy.int64)
    start, end = grid[first], grid[first + 1]
    swap = (start[:, 0] > end[:, 0]) | ((start[:, 0] == end[:, 0]) & (start[:, 1] > end[:, 1]))
    keys = numpy.where(swap[:, None], numpy.hstack([end, start]), numpy.hstack([start, end]))
    order = numpy.lexsort(keys.T[::-1])
    keys = keys[order]
    same = (keys[1:] == keys[:-1]).all(axis=1)
    # An edge inside the square belongs to exactly two faces, one on the square's outline to one.
    paired = numpy.flatnonzero(same)
    overused = int((same[1:] & same[:-1]).sum())
    single = numpy.ones(len(keys), dtype=bool)
    single[paired] = False
    single[paired + 1] = False
    one, other, alone = order[paired], order[paired + 1], order[single]

    kerb = is_road[edge_face[one]] != is_road[edge_face[other]]
    kerb_lines = shapely.linestrings(numpy.stack([corners[first[one[kerb]]], corners[first[one[kerb]] + 1]], axis=1))
    surface = RideSurface(ground, faces, kinds, ramp_of, kerb_lines)

    # Top faces. The triangulation uses every vertex and every edge of a face, so two faces that
    # share an edge also share the triangle edges along it.
    pieces, piece_face = shapely.get_parts(shapely.constrained_delaunay_triangles(faces), return_index=True)
    triangles = shapely.get_coordinates(pieces).reshape(-1, 4, 2)[:, :3]
    doubled = ((triangles[:, 1, 0] - triangles[:, 0, 0]) * (triangles[:, 2, 1] - triangles[:, 0, 1])
               - (triangles[:, 2, 0] - triangles[:, 0, 0]) * (triangles[:, 1, 1] - triangles[:, 0, 1]))
    triangles[doubled < 0] = triangles[doubled < 0][:, ::-1]
    areas = shapely.area(faces)
    mismatch = float(numpy.abs(numpy.bincount(piece_face, numpy.abs(doubled) / 2, len(faces)) - areas).max())
    heights = numpy.round(surface.heights_by_face(numpy.repeat(piece_face, 3), triangles.reshape(-1, 2)), 4).reshape(-1, 3)
    meshes = {name: Mesh() for name in (
        "carriageway", "alley", "cycle", "sidewalk", "plaza_grand", "community_brick", "block", "turf", "water", "kerb"
    )}
    piece_kind = kinds[piece_face]
    for kind in sorted(set(piece_kind.tolist())):
        mesh = meshes[MESH_OF[kind]]
        chosen = piece_kind == kind
        for corner, z in zip(triangles[chosen].tolist(), heights[chosen].tolist()):
            mesh.triangles.append([mesh.weld(x, y, h) for (x, y), h in zip(corner, z)])

    # Walls. Along an edge p -> q of face A, with A on the left and B beyond it, a step is closed
    # by a wall that belongs to the higher face and looks out over the lower one.
    low = ground.low
    corner_z = numpy.round(surface.heights_by_face(ring_face[corner_ring], corners), 4)
    crossed = 0
    for a, b in zip(first[one].tolist(), first[other].tolist()):
        p, q = corners[a], corners[a + 1]
        own_p, own_q, far_p, far_q = corner_z[a], corner_z[a + 1], corner_z[b + 1], corner_z[b]
        step_p, step_q = own_p - far_p, own_q - far_q
        if step_p == 0 and step_q == 0:
            continue
        face_a, face_b = ring_face[corner_ring[a]], ring_face[corner_ring[b]]
        mesh_a, mesh_b = meshes[MESH_OF[kinds[face_a]]], meshes[MESH_OF[kinds[face_b]]]
        if step_p >= 0 and step_q >= 0:
            add_wall(mesh_a, p, q, far_p, far_q, own_p, own_q)
        elif step_p <= 0 and step_q <= 0:
            add_wall(mesh_b, q, p, own_q, own_p, far_q, far_p)
        else:
            # The two faces cross along the edge: each owns the part where it is the higher one.
            share = step_p / (step_p - step_q)
            m, level_m = p + (q - p) * share, own_p + (own_q - own_p) * share
            if step_p > 0:
                add_wall(mesh_a, p, m, far_p, level_m, own_p, level_m)
                add_wall(mesh_b, q, m, own_q, level_m, far_q, level_m)
            else:
                add_wall(mesh_b, m, p, level_m, own_p, level_m, far_p)
                add_wall(mesh_a, m, q, level_m, far_q, level_m, own_q)
            crossed += 1
        surface.walls.append((p[0], p[1], q[0], q[1], max(abs(step_p), abs(step_q))))
        # A step between the road and the mouth of a ramp is a lip a wheel has to climb. Further
        # up the front slope a step is where another road cuts the ramp short.
        for ramp_face, road_face in ((face_a, face_b), (face_b, face_a)):
            if kinds[ramp_face] == "ramp" and is_road[road_face]:
                ramp = ground.ramps[ramp_of[ramp_face]]
                s, t = ramp.local((p + q) / 2)
                if abs(s[0]) < ramp.half_width and t[0] < ramp.depth / 2:
                    ramp.lip_m = max(ramp.lip_m, float(max(abs(step_p), abs(step_q))))
    # Along the outline of the square a skirt drops to the gutter level, so nothing shows from below.
    half = ground.frame.bounds[2]
    open_edges = 0
    for a in first[alone].tolist():
        p, q = corners[a], corners[a + 1]
        if not all(abs(abs(v[0]) - half) < GRID_M / 2 or abs(abs(v[1]) - half) < GRID_M / 2 for v in (p, q)):
            open_edges += 1
            continue
        if corner_z[a] > low or corner_z[a + 1] > low:
            add_wall(meshes[MESH_OF[kinds[ring_face[corner_ring[a]]]]], p, q, low, low, corner_z[a], corner_z[a + 1])
            surface.walls.append((p[0], p[1], q[0], q[1], max(corner_z[a], corner_z[a + 1]) - low))

    edge_a, edge_b = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    rise_a, rise_b = heights[:, 1] - heights[:, 0], heights[:, 2] - heights[:, 0]
    slopes = numpy.hypot(edge_a[:, 1] * rise_b - rise_a * edge_b[:, 1], rise_a * edge_b[:, 0] - edge_a[:, 0] * rise_b) / numpy.maximum(
        numpy.abs(doubled), 1e-12)
    # A facet narrower than the wheel is not a slope the wheel rides; where the crown is cut off
    # such facets tilt steeply over a few millimetres of rise, and that rise is what matters.
    longest = numpy.linalg.norm(triangles - numpy.roll(triangles, 1, axis=1), axis=2).max(axis=1)
    wide = numpy.abs(doubled) / numpy.maximum(longest, 1e-12) >= FACET_WIDTH_M
    rise = heights.max(axis=1) - heights.min(axis=1)
    for kind in ("carriageway", "alley", "cycle_track", "sidewalk", "plaza_grand", "community_brick", "block", "turf", "kerb", "ramp", "water"):
        chosen = piece_kind == kind
        surface.stats[kind] = {
            "area_m2": round(float(areas[kinds == kind].sum()), 1), "triangles": int(chosen.sum()),
            "height_m": [round(float(heights[chosen].min()), 4) + 0.0, round(float(heights[chosen].max()), 4) + 0.0] if chosen.any() else None,
            "max_slope": round(float(slopes[chosen & wide].max(initial=0.0)), 4)}
        if kind in ROAD:
            surface.stats[kind]["max_rise_in_narrower_facets_m"] = round(float(rise[chosen & ~wide].max(initial=0.0)), 4)
    surface.checks = {
        "faces": len(faces), "contours": contours, "faces_placed_by_nearest_kind": strays,
        "uncovered_m2": round(float(ground.frame.area - areas.sum()), 4) + 0.0, "triangulation_mismatch_m2": round(mismatch, 6),
        "edges_shared_by_more_than_two_faces": overused, "open_edges_inside_square": open_edges,
        "walls": len(surface.walls), "walls_where_faces_cross": crossed,
        "kerb_line_m": round(float(shapely.length(kerb_lines).sum()), 1)}
    ground.surface = surface
    return meshes
