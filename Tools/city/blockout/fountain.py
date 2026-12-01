"""The placeholder fountain at the project origin."""
import math

from shapely.geometry import Point

from .mesh import Mesh, add_arc, add_column


def placeholder(water, level, replaced):
    """Jets and stone meshes; both empty when a landmark model replaces the placeholder."""
    # Fountain placeholder at the project origin: a ring of jets arcing inwards, a tall centre jet and
    # a plain plinth with three columns standing in for the sculpture, which is a landmark to be modelled.
    jets, stone = Mesh(), Mesh()
    if not water.is_empty and water.contains(Point(0.0, 0.0)) and not replaced:
        for index in range(16):
            angle = 2 * math.pi * index / 16
            add_arc(jets, (11.0 * math.cos(angle), 11.0 * math.sin(angle), level),
                    (4.0 * math.cos(angle), 4.0 * math.sin(angle), level), 4.5)
        for index in range(8):
            angle = 2 * math.pi * (index + 0.5) / 8
            add_arc(jets, (15.0 * math.cos(angle), 15.0 * math.sin(angle), level),
                    (12.0 * math.cos(angle), 12.0 * math.sin(angle), level), 2.2, radius=0.08, segments=6)
        add_column(jets, 0.0, 0.0, level + 5.5, level + 12.0, 0.22, 0.05, sides=5)
        add_column(stone, 0.0, 0.0, level, level + 1.3, 3.0, 2.6, sides=12)
        for index in range(3):
            angle = 2 * math.pi * index / 3 + 0.5
            add_column(stone, 1.1 * math.cos(angle), 1.1 * math.sin(angle), level + 1.3, level + 5.6, 0.45, 0.22, sides=6)
    return jets, stone
