"""Read a district's files."""
import json
from pathlib import Path

from shapely.geometry import box

from .model import Inputs, SurfaceSpec
from .overrides import read_authored

REPO = Path(__file__).resolve().parents[3]


def read_surface(attributes):
    """The surface parameters, each written as {value, basis, ...} in attributes.json `surface`."""
    if "surface" not in attributes:
        raise ValueError("attributes.json has no `surface` block; the road surface, kerbs and ramps are built from it")
    spec = SurfaceSpec(**{name: float(attributes["surface"][name]["value"]) for name in SurfaceSpec.__dataclass_fields__})
    levels = attributes["levels_m"]
    if abs(levels["plaza_and_sidewalk"] - levels["carriageway"] - spec.kerb_reveal_m) > 1e-9:
        raise ValueError("attributes.json: surface.kerb_reveal_m must equal levels_m.plaza_and_sidewalk - levels_m.carriageway")
    return spec


def load(district, half):
    build_dir = REPO / "Data" / "City" / "build" / district
    layers = json.loads((build_dir / "local.json").read_text(encoding="utf-8"))["layers"]
    attributes = json.loads((REPO / "Data" / "City" / "normalized" / district / "attributes.json").read_text(encoding="utf-8"))
    proposed_path = REPO / "Data" / "City" / "normalized" / district / "proposed.json"
    proposed = json.loads(proposed_path.read_text(encoding="utf-8")) if proposed_path.exists() else {}
    typology_path = REPO / "Data" / "City" / "normalized" / district / "building_typology.json"
    typology = json.loads(typology_path.read_text(encoding="utf-8")) if typology_path.exists() else {}
    authored = read_authored(REPO / "Data" / "City" / "normalized" / district)
    return Inputs(repo=REPO, district=district, half=half, build_dir=build_dir, layers=layers, attributes=attributes,
                  proposed=proposed, authored=authored, surface=read_surface(attributes), frame=box(-half, -half, half, half),
                  typology=typology)
