"""Road classes, colours and the dimensions that more than one stage needs.

The dimensions of the road surface itself (crossfall, kerb, ramp slopes, paint lift) are data:
attributes.json `surface`, read into model.SurfaceSpec.
"""

VEHICLE = ("trunk_link", "primary", "secondary", "secondary_link", "tertiary", "unclassified", "service")
ALLEY_CLASSES = ("service", "unclassified", "residential", "living_street")
WALK = ("footway", "steps", "pedestrian")
MARKED = ("primary", "secondary", "tertiary", "unclassified")
# Linear albedo. Calibrated to Docs/lookdev/pbr-calibration-contract.md and Hangzhou street photography
# (Data/City/raw/research/equad_landmarks/street_character.md).
COLORS = {
    "carriageway": (0.072, 0.077, 0.083),
    "alley": (0.215, 0.212, 0.204),
    "cycle": (0.115, 0.122, 0.128),
    "sidewalk": (0.305, 0.300, 0.286),
    "plaza_grand": (0.382, 0.386, 0.380),
    "community_brick": (0.268, 0.256, 0.240),
    "block": (0.068, 0.056, 0.042),
    "turf": (0.082, 0.118, 0.064),
    "water": (0.25, 0.50, 0.65),
    "building": (0.78, 0.75, 0.70),
    "jet": (0.88, 0.93, 0.97),
    "stone": (0.58, 0.57, 0.54),
    "kerb": (0.340, 0.340, 0.332),
    "mark_white": (0.791, 0.784, 0.731),
    "mark_yellow": (0.72, 0.50, 0.05),
}

# Crossing and marking dimensions follow GB 5768.3 for urban roads.
CROSSWALK_WIDTH_M = 4.0
LINE_WIDTH_M = 0.15
DASH_M, GAP_M = 2.0, 4.0
# Lane lines turn solid this far before a stop line.
SOLID_LANE_M = 30.0
# Outlines are simplified by this much before they are meshed. It has to stay far below anything a
# wheel can feel: at 5 cm it left kerb-height slivers across the foot of ramps.
SIMPLIFY_M = 0.005
