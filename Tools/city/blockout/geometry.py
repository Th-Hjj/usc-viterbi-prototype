"""Plan geometry helpers: parts of a geometry, frames along a line, strips beside it."""
import math

import numpy
from shapely.geometry import LineString, Point, Polygon


def line_parts(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "LineString":
        return [geometry]
    return [g for g in getattr(geometry, "geoms", []) if g.geom_type == "LineString" and g.length > 0.5]


def polygons_of(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [g for g in getattr(geometry, "geoms", []) if g.geom_type == "Polygon" and g.area > 0.05]


def smooth_centreline(lines, bin_m=20.0, extend_m=40.0):
    """One smooth centreline for a road that the map draws as several lines.

    The map has a line per carriageway and per short section, each with its own kinks. Their points
    are projected on the road's main axis, the midpoint between the outermost lines is taken every
    bin_m metres, and the result is smoothed. This is for roads that run roughly straight through
    the district; a road that doubles back would need to be split first.
    """
    points = []
    for line in lines:
        count = max(2, int(line.length // 4) + 1)
        points += [line.interpolate(i / (count - 1), normalized=True).coords[0] for i in range(count)]
    cloud = numpy.array(points)
    mean = cloud.mean(axis=0)
    axis = numpy.linalg.svd(cloud - mean)[2][0]
    across = numpy.array([-axis[1], axis[0]])
    bins = {}
    for t, u in zip((cloud - mean) @ axis, (cloud - mean) @ across):
        bins.setdefault(math.floor(t / bin_m), []).append(u)
    keys = sorted(bins)
    offsets = [(min(bins[k]) + max(bins[k])) / 2 for k in keys]
    for _ in range(3):
        offsets = [sum(offsets[max(0, i - 1):i + 2]) / len(offsets[max(0, i - 1):i + 2]) for i in range(len(offsets))]
    path = [mean + axis * ((k + 0.5) * bin_m) + across * u for k, u in zip(keys, offsets)]
    if len(path) < 2:
        path = [mean - axis * bin_m, mean + axis * bin_m]
    head = path[0] - (path[1] - path[0]) / numpy.linalg.norm(path[1] - path[0]) * (extend_m + bin_m / 2)
    tail = path[-1] + (path[-1] - path[-2]) / numpy.linalg.norm(path[-1] - path[-2]) * (extend_m + bin_m / 2)
    path = [head] + path + [tail]
    for _ in range(2):
        # Chaikin corner cutting, keeping the end points.
        cut = [path[0]]
        for a, b in zip(path, path[1:]):
            cut += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        path = cut + [path[-1]]
    return LineString([(float(x), float(y)) for x, y in path])


def frame_at(line, station):
    """Point, tangent and left normal of a line at a distance along it."""
    a = line.interpolate(max(0.0, station - 0.25))
    b = line.interpolate(min(line.length, station + 0.25))
    span = math.hypot(b.x - a.x, b.y - a.y) or 1.0
    tx, ty = (b.x - a.x) / span, (b.y - a.y) / span
    here = line.interpolate(station)
    return here.x, here.y, tx, ty, -ty, tx


def ribbon(line, start, end, inner, outer, side, step=1.0):
    """The strip on one side of a line between two offsets, each a function of the distance along."""
    count = max(2, int(math.ceil((end - start) / step)) + 1)
    near, far = [], []
    for index in range(count):
        station = start + (end - start) * index / (count - 1)
        x, y, _, _, nx, ny = frame_at(line, station)
        near.append((x + nx * side * inner(station), y + ny * side * inner(station)))
        far.append((x + nx * side * outer(station), y + ny * side * outer(station)))
    return Polygon(near + far[::-1]).buffer(0)


def span_along(line, geometry):
    """First and last distance along a line covered by a geometry."""
    stations = [line.project(Point(xy)) for polygon in polygons_of(geometry) for xy in polygon.exterior.coords]
    return (min(stations), max(stations)) if stations else None


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def heading_of(east, north):
    """Compass heading of a direction: north is 0, clockwise, to a tenth of a degree."""
    return round(math.degrees(math.atan2(east, north)) % 360.0, 1)


def unit_hash(*values):
    """Deterministic pseudo-random number in [0, 1) from coordinates, so reruns give the same scene."""
    x = math.sin(sum(v * k for v, k in zip(values, (127.1, 311.7, 74.7, 269.5)))) * 43758.5453
    return x - math.floor(x)


def clear_of(point, others, distance):
    """Whether a point is further than `distance` from every one of the others."""
    return all(math.hypot(point[0] - o[0], point[1] - o[1]) > distance for o in others)
