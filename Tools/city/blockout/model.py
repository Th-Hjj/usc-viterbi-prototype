"""The data handed from one stage of the blockout build to the next.

Every stage in pipeline.py takes some of these records and returns one. Plan geometry is shapely,
in local metres (x east, y north); heights are metres above the project datum. Offsets across a
corridor are measured from its centreline, the same on both sides.
"""
from dataclasses import dataclass, field
from pathlib import Path

import numpy
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union


@dataclass(frozen=True)
class SurfaceSpec:
    """attributes.json `surface`: the numbers that shape the road surface, the kerbs and the ramps."""
    crossfall: float            # rise of the road surface per metre away from the nearest kerb
    crown_rise_cap_m: float     # the road rises no further above the gutter than this
    kerb_reveal_m: float        # height of the kerb top above the gutter; levels_m must agree
    kerb_width_m: float         # width of a kerb stone's top
    ramp_slope: float           # front slope of a dropped kerb
    ramp_side_slope: float      # slope of its flares, measured along the kerb line
    mark_lift_m: float          # how far paint lies above the road surface

    @property
    def cap_distance_m(self):
        """Distance from the kerb beyond which the road surface is level."""
        return self.crown_rise_cap_m / self.crossfall


@dataclass
class Authored:
    """placements.json and landmarks.json, merged (see overrides.read_authored)."""
    kinds: dict                 # kind name -> entry: instances, asset, replaces_buildings, ...
    suppress: list              # zones that clear rule-made props: {kinds, polygon_xy}
    ground: list                # ground polygons: {surface: paving | lawn | bed, polygon_xy}
    replaced_buildings: set     # building IDs whose massing a landmark model replaces
    replace_fountain: bool      # a landmark model replaces the placeholder fountain


@dataclass
class Inputs:
    """Everything read from disk for one district, plus the square that is built."""
    repo: Path
    district: str
    half: float                 # half the side of the square, metres
    build_dir: Path             # Data/City/build/<district>
    layers: dict                # local.json: roads, areas, buildings, crossings, stops, entrances
    attributes: dict            # attributes.json
    proposed: dict              # proposed.json, {} when the district has none
    authored: Authored
    surface: SurfaceSpec
    frame: Polygon              # the square of side 2 * half around the origin
    typology: dict = field(default_factory=dict)  # optional building_typology.json for semantic ground zoning

    @property
    def defaults(self):
        return self.attributes["road_defaults"]

    @property
    def levels(self):
        return self.attributes["levels_m"]


@dataclass(frozen=True)
class CrossSection:
    """One side of a corridor's symmetric cross-section (sections.corridor_section).

    From the centreline outwards: half the median, the main lanes, on a road with aux lanes the
    island and the aux lanes, the separator, the bike lane, the sidewalk. The four edges are the
    offsets where one band ends and the next begins.
    """
    median: float               # outer edge of the half median; 0 when there is only paint
    motor: float                # outer edge of the motor lanes, aux lanes and edge strips included
    separator: float            # outer edge of the separator; equals motor when there is none
    bike: float                 # outer edge of the bike lane: the kerb line
    sidewalk_m: float           # width of the sidewalk beyond the kerb line
    aux: tuple                  # (inner, outer) edge of the island between main and aux lanes, or None
    lane_centres: list          # (offset, width) of every lane, main lanes first
    lane_lines: list            # offsets of the lines between lanes going the same way
    main_lanes: int             # how many of lane_centres are main lanes

    @property
    def edges(self):
        return self.median, self.motor, self.separator, self.bike


@dataclass
class Corridor:
    """A main road: one smooth centreline and a cross-section."""
    key: str
    spec: dict                  # its entry in attributes.json `corridors`
    line: object                # centreline, trimmed where the road ends at another one
    section: CrossSection
    crossings: list = field(default_factory=list)   # distances along of the zebra crossings over it

    def shape(self, offset):
        """The band from the centreline out to an offset, on both sides."""
        return self.line.buffer(offset, cap_style="flat") if offset > 0 else Polygon()


@dataclass
class Areas:
    """Mapped and authored areas that are not roads (ground.read_areas)."""
    plazas: list                # squares
    plaza_area: object          # their union
    forecourts: list            # paved ground the map does not draw as a square
    soil: object                # lawns and planting beds combined
    lawns: object               # authored lawns (turf)
    beds: object                # authored planting beds (soil)
    waters: list


@dataclass
class Sites:
    """Buildings that stand on the surface (buildings.read_footprints)."""
    footprints: list            # (building, footprint polygon)
    built_up: object            # union of the footprints


@dataclass
class RoadNetwork:
    """Roads as plan shapes, before they are merged into ground surfaces (network.build_network).

    The lists hold one shape per road or corridor band; ground.partition unions them.
    """
    corridors: dict             # key -> Corridor, in key order
    corridor_of_name: dict      # road name -> corridor key
    corridor_ids: set           # IDs of the map roads that a corridor replaces
    plaza_drives: set           # IDs of driveways that are part of a square's paving
    side_roads: list            # (road, centreline, carriageway_m) of every other vehicle road
    side_carriageway: object    # union of the side roads' carriageways
    vehicle: list               # all carriageway shapes: side roads, then corridors
    main_vehicle: list          # arterial/collector asphalt shapes: corridors + primary/secondary/tertiary/link side roads
    alley_vehicle: list         # backstreet/residential concrete lane shapes: service/unclassified/residential side roads
    cycle: list                 # bike lanes and separate cycle tracks
    walk: list                  # footways, steps, pedestrian streets
    verge: list                 # carriageway plus sidewalk of each road
    planters: list              # medians, islands and separators: raised and planted
    road_report: list           # blockout.json `roads`


@dataclass
class Approach:
    """A place where a corridor's traffic arrives at a junction (junctions.find_approaches)."""
    at: float                   # distance along the corridor of the stop line
    side: float                 # +1 left of the centreline, -1 right, seen along the line
    travel: float               # +1 when traffic runs along the line, -1 against it
    xy: tuple                   # stop line position on the centreline
    lanes: list                 # (offset, width) of the lanes that arrive here
    heading: float              # compass heading of travel
    uses: list                  # movements of each lane from the centre outwards, letters L S R
    marked: bool                # the stop line lies inside the marking frame and is painted


@dataclass
class Junctions:
    """Where roads meet (junctions.find_junctions, junctions.find_approaches)."""
    zones: list                 # open carriageway where two corridors overlap
    pairs: list                 # (first key, second key, zone, key of the road whose aux lanes are joined or None)
    corners: list               # kerb returns: fillets added to the carriageway
    forks: list                 # proposed.json junctions where a side road splits in two
    fork_zones: list            # the flared mouth of each fork
    approaches: dict = field(default_factory=dict)   # corridor key -> [Approach]


@dataclass
class Station:
    """A bus stop with a platform (stations.place_stations)."""
    stop: str                   # stop entity ID
    corridor: str
    side: float
    range: tuple                # platform from, to: distances along the corridor
    inner: bool                 # on the island between main and aux lanes
    shelter: list               # [x, y, heading_deg, stop ID]
    bike_lane_in_building_m2: float


@dataclass
class Stations:
    stations: list              # [Station]
    islands: list               # platforms: paved, at sidewalk level
    island_area: object         # their union
    cycles: list                # bike lane detours behind the islands
    verges: list                # sidewalk widened behind each detour


@dataclass
class Crossing:
    """A zebra crossing (crossings.locate)."""
    source: dict                # the crossing from local.json or proposed.json
    road_id: str                # the road it crosses; "corridor:<key>" on a corridor
    point: Point                # where it meets the road's centreline
    along: tuple                # unit vector along the road
    across: tuple               # unit vector across the road, to the left
    reach: list                 # length to the left and to the right of the centreline
    has_kerb: list              # whether each end meets a kerb, and so wants a dropped kerb
    band: Polygon               # the striped area
    ramp_built: list = field(default_factory=lambda: [False, False])    # whether each end got one (kerbs.build_ramps)


@dataclass
class Ramp:
    """A dropped kerb at one end of a crossing (kerbs.build_ramps): a three-sided ramp.

    In the ramp's own coordinates s runs along the kerb line from the crossing's centre and t from
    the kerb line into the sidewalk. The front slope spans |s| <= half_width and rises from the
    gutter at t = 0 to the sidewalk at t = depth. Beside it a triangular flare rises along the kerb
    line as well, reaching the sidewalk at |s| = half_width + flare, so no side of the ramp is a
    wall. In front of the kerb line (t < 0) the surface keeps the height it has on the line; that
    apron only exists where the road's edge falls short of the line.
    """
    crossing: str               # ID of the crossing it belongs to
    end: int                    # 0 at the crossing's left end, 1 at its right
    foot: tuple                 # where the crossing's centre meets the kerb line
    along: tuple                # unit vector along the kerb
    up: tuple                   # unit vector from the road into the sidewalk
    half_width: float           # half the width of the front slope
    depth: float                # run of the front slope from gutter to sidewalk level
    flare: float                # length of each flare along the kerb line
    apron: float                # how far the outline reaches in front of the kerb line
    polygons: list              # what was built, after clipping
    kept: float                 # share of the outline behind the kerb line that was built
    lost_m2: dict               # area behind the kerb line clipped away, by what
    front_kept: float = 0.0     # share of the front slope that was built
    setback: float = 0.0        # how far the foot was moved back from the kerb line found on the crossing's axis
    lip_m: float = 0.0          # highest step between the road and the ramp across its mouth (surface.build)

    def local(self, xy):
        """(s, t) of points given as an (n, 2) array."""
        xy = numpy.asarray(xy, dtype=float).reshape(-1, 2)
        dx, dy = xy[:, 0] - self.foot[0], xy[:, 1] - self.foot[1]
        return dx * self.along[0] + dy * self.along[1], dx * self.up[0] + dy * self.up[1]

    def at(self, s, t):
        return (self.foot[0] + self.along[0] * s + self.up[0] * t, self.foot[1] + self.along[1] * s + self.up[1] * t)

    def heights(self, xy, low, top):
        s, t = self.local(xy)
        rise = numpy.maximum(0.0, numpy.abs(s) - self.half_width) / self.flare + numpy.maximum(0.0, t) / self.depth
        return low + (top - low) * numpy.minimum(1.0, rise)

    def height_at(self, x, y, low, top):
        return float(self.heights([(x, y)], low, top)[0])

    def outline(self):
        """The whole ramp before clipping: front slope, two flares and the apron."""
        reach = self.half_width + self.flare
        return Polygon([self.at(-reach, -self.apron), self.at(reach, -self.apron), self.at(reach, 0.0),
                        self.at(self.half_width, self.depth), self.at(-self.half_width, self.depth), self.at(-reach, 0.0)])

    def behind(self):
        """The outline behind the kerb line: the front slope and both flares."""
        reach = self.half_width + self.flare
        return Polygon([self.at(-reach, 0.0), self.at(reach, 0.0), self.at(self.half_width, self.depth),
                        self.at(-self.half_width, self.depth)])

    def front(self):
        """The front slope behind the kerb line."""
        return Polygon([self.at(-self.half_width, 0.0), self.at(self.half_width, 0.0),
                        self.at(self.half_width, self.depth), self.at(-self.half_width, self.depth)])

    def folds(self):
        """The lines along which the surface creases: the kerb line and both sides of the front slope."""
        reach = self.half_width + self.flare
        return [LineString([self.at(-reach, 0.0), self.at(reach, 0.0)]),
                LineString([self.at(-self.half_width, -self.apron), self.at(-self.half_width, self.depth)]),
                LineString([self.at(self.half_width, -self.apron), self.at(self.half_width, self.depth)])]


@dataclass
class Ground:
    """The square partitioned into surfaces that do not overlap, and their heights.

    ground.partition fills in the plan shapes; Ground.open_crossings, kerbs.build_ramps and
    kerbs.raise_kerbs then change them, and surface.build lays them into one surface without
    cracks. From then on surface_at, height_at and sample describe that surface, and they are the
    one place ground heights come from.

    The road surface (carriageway and cycle track) is lowest along every kerb, at `low`, the gutter
    level, and rises with the distance d to the nearest raised ground:
        z = low + min(spec.crown_rise_cap_m, spec.crossfall * d)
    The edge of the square is not a kerb. Sidewalk, kerb top and block are level at `top`, water
    at its own level, and a ramp slopes from the gutter up to `top`.
    """
    frame: Polygon
    levels: dict                # attributes.json `levels_m`
    spec: SurfaceSpec
    carriageway: object         # main / arterial asphalt motor roads
    alley: object               # backstreet / residential concrete lanes
    cycle_track: object
    sidewalk: object            # default municipal granite paving (0.60 x 0.30 m)
    plaza_grand: object         # grand commercial / landmark plaza granite (1.00 x 0.50 m)
    community_brick: object     # residential / civic courtyard permeable brick (0.25 x 0.125 m)
    block: object               # explicit planting beds & road median soil (matte humus soil)
    turf: object                # explicit authored lawns (matte turf base)
    water: object
    planter: object             # the planted strips inside roadways; part of block
    road_surface: object        # carriageway, alley and cycle track
    sidewalk_all: object = None # all paved pedestrian surfaces before kerb stones and ramps were cut out
    kerb: object = None         # kerb stones
    ramps: list = field(default_factory=list)       # [Ramp]
    ramp_area: object = None    # union of the ramps
    ramps_dropped: list = field(default_factory=list)   # kerbed crossing ends that got no ramp, and why
    surface: object = None      # surface.RideSurface, the built surface

    @property
    def top(self):
        return self.levels["plaza_and_sidewalk"]

    @property
    def low(self):
        return self.levels["carriageway"]

    def open_crossings(self, bands):
        """Whatever raised ground lies inside a crossing band becomes road: the tip of a traffic
        island must not stand in the middle of a zebra crossing."""
        self.carriageway = unary_union([self.carriageway, bands.difference(self.alley).difference(self.cycle_track).difference(self.water)])
        self.sidewalk = self.sidewalk.difference(bands)
        self.plaza_grand = self.plaza_grand.difference(bands)
        self.community_brick = self.community_brick.difference(bands)
        self.block = self.block.difference(bands)
        self.turf = self.turf.difference(bands)
        self.road_surface = unary_union([self.carriageway, self.alley, self.cycle_track])

    def sample(self, xy):
        """Surface name and height under each point of an (n, 2) array; None and nan outside the square.

        The names are carriageway, cycle_track, sidewalk, block, kerb, ramp and water.
        """
        return self.surface.sample(xy)

    def surface_at(self, x, y):
        """Name of the surface under a point, or None outside the square."""
        return self.sample([(x, y)])[0][0]

    def height_at(self, x, y):
        """Height of the ground under a point, or None outside the square."""
        kinds, heights = self.sample([(x, y)])
        return None if kinds[0] is None else float(heights[0])

    def road_heights(self, xy):
        """Height the road surface has, or would have, at each point of an (n, 2) array.

        This is the road's own height function, whatever lies under the point; paint uses it so
        that a mark reaching past the road's edge does not climb the kerb.
        """
        return self.surface.road_heights(xy)


@dataclass
class Paint:
    """Road paint, in the order the stages lay it down."""
    white: object               # Mesh
    yellow: object              # Mesh
    heights: object             # height of a mark at each point of an (n, 2) array: the road plus the lift
    frame: Polygon              # paint has width, so marks are kept a little inside the square
    report: dict = field(default_factory=lambda: {"white_lines": 0, "yellow_lines": 0})


@dataclass
class CrossingMarks:
    """What painting the crossings leaves for later stages (crossings.paint_crossings)."""
    zones: list                 # each band with a margin; other paint keeps out
    report: list                # blockout.json `crossings`


@dataclass
class RuleProps:
    """Street furniture placed by rule (props.place_props)."""
    kinds: dict                 # kind name -> [[x, y, heading_deg] or [x, y, heading_deg, scale]]
    tree_count: int


@dataclass
class Blockout:
    """Everything the writers need (output.py)."""
    inputs: Inputs
    network: RoadNetwork
    junctions: Junctions
    stations: Stations
    sites: Sites
    ground: Ground
    paint: Paint
    surfaces: dict              # surface name -> plan geometry, for the plan drawing
    meshes: dict                # mesh name -> Mesh, in output order
    areas: dict                 # blockout.json `surface_area_m2`
    building_report: list
    crossings: list             # [Crossing]
    crossing_report: list
    props: dict                 # rule-made and authored instances per kind
    prop_assets: dict           # kind name -> asset manifest, for kinds the rules do not know
    suppressed: dict            # kind name -> how many rule-made instances authored zones removed
    settled: list               # instances on the road or on a ramp, and the height each was given
    tree_count: int
    ride_surface: dict = None   # ride_surface.json: report, sample points, test sites
