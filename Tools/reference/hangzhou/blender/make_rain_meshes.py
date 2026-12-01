"""Generate self-contained procedural 3D rain meshes for Hangzhou Rain & Light v5 (Blender 5.3 headless).

Retires all 2D concentric cylinders (SM_RainCone_*) and generates 3 tightly focused, overlapping
3D discrete volumetric filament fields + ground splashes + architectural eaves drips:
  - SM_RainField_Close.fbx    :  8,000 discrete 3D filaments in 10x10x8 m (~10 drops/m^3 around rider &
                                 scooter headlight/taillight cones; Z = -2.2..+5.8 m)
  - SM_RainField_Street.fbx   : 14,000 discrete 3D filaments in 24x24x15 m (streetlamps, shopfronts,
                                 crosswalks & roadside plane trees; Z = -3.0..+12.0 m, well above lamps!)
  - SM_RainField_Vista.fbx    : 14,000 discrete 3D filaments in 40x40x20 m (long avenue depth & Jiangnan
                                 misty rain curtain; Z = -4.0..+16.0 m)
  - SM_RainGroundSplashes.fbx :  3,600 camera-wrapped ground/puddle micro-splash cross-quads (20x20 m box)
  - SM_Wulin_EavesDrips.fbx   :  World-space eaves/bridge/bus-shelter/canopy drip curtains from
                                 Data/City/build/<district>/eaves_drips.json

  - SM_ScooterRain_Sprung/Steer.fbx, SM_<District>_FixtureRain.fbx (rain v6): rim-drip emitters as collapsed seed quads
    with per-emitter data in UV1..UV3 (o_i, m_i, kind, zone/lamp proximity, fall height, group/wake); see the tables below.

Wrap-period invariant:
  HZDWeatherDirector integrates RainAdvectionOffset modulo 240,000 cm with 8 quantized speed steps of 0.05
  (sub-period = 12,000 cm). Every box dimension in {800, 1000, 1500, 2000, 2400, 4000} divides 12,000 cm
  into an exact integer (15, 12, 8, 6, 5, 3) -> bit-for-bit ZERO wrap-jump forever!
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy


REPO = Path(__file__).resolve().parents[2]
EXPORT_DIR = REPO / "Art" / "Exports" / "weather"


def _clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _export_mesh(obj, fbx_path: Path):
    fbx_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )


def _build_camera_wrapped_quads(
    name: str,
    count: int,
    box_xyz_m: tuple[float, float, float],
    seed: int,
    crossed: bool = False,
):
    """Build count camera-wrapped 3D quads (or crossed vertical pairs) with ±360 m world bounds anchors."""
    _clear_scene()
    rng = random.Random(seed)
    bx, by, bz = box_xyz_m

    verts = []
    faces = []
    uv0_data = []
    uv1_data = []
    uv2_data = []

    eps = 0.004  # 4 mm non-degenerate seed spread (recovered to exact 5 cm quantized quad center in WPO!)
    planes = 2 if crossed else 1

    # Stratified 3D grid + jitter so spatial distribution is rich, organic, and free of empty voids
    nx = max(1, int(round((count * (bx / max(bz, 1.0))) ** (1.0 / 3.0))))
    ny = nx
    nz = max(1, int(math.ceil(count / float(nx * ny)))) if bz > 0.01 else 1
    cells = [(ix, iy, iz) for ix in range(nx) for iy in range(ny) for iz in range(nz)]
    rng.shuffle(cells)

    for i in range(count):
        if bz > 0.01:
            ix, iy, iz = cells[i % len(cells)]
            ux = (ix + rng.random()) / float(nx) - 0.5
            uy = (iy + rng.random()) / float(ny) - 0.5
            uz = (iz + rng.random()) / float(nz) - 0.5
        else:
            n2 = max(1, int(math.ceil(math.sqrt(count))))
            ix, iy = (i % n2), ((i // n2) % n2)
            ux = (ix + rng.random()) / float(n2) - 0.5
            uy = (iy + rng.random()) / float(n2) - 0.5
            uz = 0.0

        sx = round((ux * bx) / 0.05) * 0.05
        sy = round((uy * by) / 0.05) * 0.05
        sz = round((uz * bz) / 0.05) * 0.05 if bz > 0.01 else 0.0

        r_speed = rng.random()
        r_size = rng.random()
        r_density = (i + 0.5) / float(count)
        r_phase = rng.random()

        for p_idx in range(planes):
            base = len(verts)
            if crossed:
                ang = (0.0 if p_idx == 0 else math.pi * 0.5) + r_phase * math.pi
                dx = math.cos(ang) * eps
                dy = math.sin(ang) * eps
                verts.extend([
                    (sx - dx, sy - dy, sz),
                    (sx + dx, sy + dy, sz),
                    (sx + dx, sy + dy, sz + eps * 2.0),
                    (sx - dx, sy - dy, sz + eps * 2.0),
                ])
                plane_flag = 0.0 if p_idx == 0 else 0.25
            else:
                verts.extend([
                    (sx - eps, sy, sz - eps),
                    (sx + eps, sy, sz - eps),
                    (sx + eps, sy, sz + eps),
                    (sx - eps, sy, sz + eps),
                ])
                plane_flag = 0.0

            faces.append((base, base + 1, base + 2, base + 3))
            uv0_data.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
            uv1_data.extend([(r_speed, 1.0 - r_size)] * 4)
            uv2_data.extend([(r_density, 1.0 - plane_flag)] * 4)

    # ±360 m world bounds sentinel anchors (collapsed in WPO)
    for bx_a, by_a, bz_a in [(-360.0, -360.0, -5.0), (360.0, 360.0, 60.0)]:
        base = len(verts)
        verts.extend([
            (bx_a, by_a, bz_a),
            (bx_a + 0.01, by_a, bz_a),
            (bx_a + 0.01, by_a + 0.01, bz_a),
            (bx_a, by_a + 0.01, bz_a),
        ])
        faces.append((base, base + 1, base + 2, base + 3))
        uv0_data.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
        uv1_data.extend([(0.0, 1.0)] * 4)
        uv2_data.extend([(0.0, 0.0)] * 4)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv0 = mesh.uv_layers.new(name="UVMap")
    uv1 = mesh.uv_layers.new(name="UVAttr1")
    uv2 = mesh.uv_layers.new(name="UVAttr2")
    for idx, loop in enumerate(mesh.loops):
        uv0.data[idx].uv = uv0_data[idx]
        uv1.data[idx].uv = uv1_data[idx]
        uv2.data[idx].uv = uv2_data[idx]

    mat = bpy.data.materials.new(name=f"M_Slot_{name}")
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    out_path = EXPORT_DIR / f"{name}.fbx"
    _export_mesh(obj, out_path)
    return {"mesh": name, "box_m": list(box_xyz_m), "quads": count * planes, "fbx": str(out_path)}


def _build_eaves_drips_mesh(district: str = "wulin"):
    """Build single world-space StaticMesh of crossed vertical drip strips from eaves_drips.json."""
    drips_json = REPO / "Data" / "City" / "build" / district / "eaves_drips.json"
    if not drips_json.is_file():
        return {"skipped": True, "reason": f"Missing {drips_json}"}

    data = json.loads(drips_json.read_text(encoding="utf-8"))
    anchors = data.get("anchors", [])
    if not anchors:
        return {"skipped": True, "reason": "No anchors in eaves_drips.json"}

    _clear_scene()
    rng = random.Random(20261127)
    verts = []
    faces = []
    uv0_data = []
    uv1_data = []
    uv2_data = []

    half_w = 0.022
    for i, a in enumerate(anchors):
        xm, ym, top_z, bot_z, nx, ny = float(a[0]), float(a[1]), float(a[2]), float(a[3]), float(a[4]), float(a[5])
        drop_h = max(top_z - bot_z, 1.5)
        r_phase = rng.random()
        r_rate = 0.72 + 0.56 * rng.random()
        r_weight = 0.55 + 0.45 * rng.random()

        base_ang = math.atan2(ny, nx) + 0.785398
        for p_idx in range(2):
            ang = base_ang + p_idx * 1.570796
            dx = math.cos(ang) * half_w
            dy = math.sin(ang) * half_w
            base = len(verts)
            verts.extend([
                (xm - dx, ym - dy, bot_z),
                (xm + dx, ym + dy, bot_z),
                (xm + dx, ym + dy, top_z),
                (xm - dx, ym - dy, top_z),
            ])
            faces.append((base, base + 1, base + 2, base + 3))
            uv0_data.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
            uv1_data.extend([(r_phase, 1.0 - r_rate)] * 4)
            uv2_data.extend([(min(drop_h / 12.0, 1.0), 1.0 - r_weight)] * 4)

    name = f"SM_{district.capitalize()}_EavesDrips"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    uv0 = mesh.uv_layers.new(name="UVMap")
    uv1 = mesh.uv_layers.new(name="UVAttr1")
    uv2 = mesh.uv_layers.new(name="UVAttr2")
    for idx, loop in enumerate(mesh.loops):
        uv0.data[idx].uv = uv0_data[idx]
        uv1.data[idx].uv = uv1_data[idx]
        uv2.data[idx].uv = uv2_data[idx]

    mat = bpy.data.materials.new(name=f"M_Slot_{name}")
    mesh.materials.append(mat)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    out_path = EXPORT_DIR / f"{name}.fbx"
    _export_mesh(obj, out_path)
    return {"mesh": name, "anchors": len(anchors), "quads": len(anchors) * 2, "fbx": str(out_path)}


# ---------------------------------------------------------------------------
# Rain v6 e-bike tables (Unreal component-local cm -> Blender ENU m). Ready to re-anchor when S5 VEH-01 upgrades the asset.
# zone_id: 0.15 = neutral chassis/deck, 0.50 = front headlight/dash, 0.88 = rear taillight/box (emissive lens tint)
# group: "top" = fed by top surfaces (CPD 2/3 DripPhaseTop/DripRateTop), "front" = forward-facing (CPD 6/7)
# wake w_i: 1.0 in the free stream, 0.5 in the bike's rear wake (shader: A.xy = Drag.xy * w^2 + Inertial.xy)
#
# UV layout shared with M_ScooterRainBeads (UE values; Blender stores V flipped):
#   UV0 = quad corner (x across, y along the fall / up the crown)
#   UV1 = rim: (o_i offset [0,1), m_i rate multiplier = k/16)   impact: (phase, azimuth/pi)
#   UV2 = (kind, zone)  kind 0 = bounds anchor, 0.20 = rim emitter, 0.55..0.96 = surface impact (encodes size)
#   UV3 = (h_i fall height above the ground in m, +w_i top-fed / -w_i front-fed); impacts (0, +/-1)
# Ground reference: VisualRoot (parent of SprungRoot) sits on the ground plane (HZDScooterPawn::UpdateVisuals:
# VisualRoot z = -RideHeightCm, wheels at z = radius) and SprungRoot is at z = 0 at static sag, so Sprung-local z = height
# above ground. SteerAssembly hangs from SteerPivot at Sprung (30, 0, 100) pitched by Spec.HeadAngleDeg = 26 deg.
# ---------------------------------------------------------------------------
SCOOTER_STEER_PIVOT_CM = (30.0, 0.0, 100.0)
SCOOTER_HEAD_ANGLE_DEG = 26.0

SCOOTER_SPRUNG_SURFACE_ZONES = [
    # (x_min_cm, x_max_cm, y_min_cm, y_max_cm, z_cm, count, size_cm, zone_id, group)
    (-90.5, -49.5, -20.5,  20.5, 112.6, 28, 2.0, 0.88, "top"),    # DeliveryBox top lid
    (-46.5, -21.0, -14.5,  14.5,  65.2, 10, 1.8, 0.15, "top"),    # RearBody top deck ahead of box
    (-16.0,  33.0, -13.5,  13.5,  33.2, 14, 1.8, 0.15, "top"),    # Footboard Deck
    ( 26.5,  30.5, -16.5,  16.5,  84.8,  8, 1.7, 0.50, "top"),    # LegShield top crest
    ( 33.0,  45.0, -16.5,  16.5,  66.0,  8, 1.7, 0.50, "front"),  # LegShield inclined front apron
]

SCOOTER_SPRUNG_RIM_EMITTERS = [
    # (x_cm, y_cm, z_cm, m_i, group, wake_w, zone_id)
    (-92.3, -21.8, 68.0, 1.000, "top", 0.5, 0.88),     # DeliveryBox rear lower corner L (above TaillightSpot)
    (-92.3,  21.8, 68.0, 0.750, "top", 0.5, 0.88),     # DeliveryBox rear lower corner R
    (-70.0, -22.3, 68.0, 0.500, "top", 1.0, 0.45),     # DeliveryBox side mid L
    (-70.0,  22.3, 68.0, 0.375, "top", 1.0, 0.45),     # DeliveryBox side mid R
    (-79.6,   1.5, 35.5, 0.625, "top", 0.5, 0.88),     # RearBody rear fender tip
    ( 48.0, -17.4, 39.5, 0.875, "front", 1.0, 0.50),   # LegShield lower outer corner L
    ( 48.0,  17.4, 39.5, 0.500, "front", 1.0, 0.50),   # LegShield lower outer corner R
]

SCOOTER_STEER_SURFACE_ZONES = [
    ( 1.8, 12.2, -9.8,  9.8, 7.65, 10, 1.55, 0.50, "top"),       # Instrument Dash top cowling
    (-1.8,  1.8, -29.8, -12.0, 2.62, 6, 1.45, 0.50, "top"),      # Left Handlebar & grip top
    (-1.8,  1.8,  12.0,  29.8, 2.62, 6, 1.45, 0.50, "top"),      # Right Handlebar & grip top
]

SCOOTER_STEER_RIM_EMITTERS = [
    ( 0.0, -30.8, -2.4, 0.375, "front", 1.0, 0.50),   # Handlebar bar-end L
    ( 0.0,  30.8, -2.4, 0.250, "front", 1.0, 0.50),   # Handlebar bar-end R
    (13.5,   0.5,  0.6, 0.750, "front", 1.0, 0.50),   # Headlight cowling lower lip
]


def _steer_local_to_sprung_cm(x: float, y: float, z: float) -> tuple[float, float, float]:
    """SteerAssembly-local -> SprungRoot-local at zero steer (UE FRotator pitch: +X tips toward +Z)."""
    a = math.radians(SCOOTER_HEAD_ANGLE_DEG)
    px, py, pz = SCOOTER_STEER_PIVOT_CM
    return (px + x * math.cos(a) - z * math.sin(a), py + y, pz + x * math.sin(a) + z * math.cos(a))


def _quantize_rate(m: float) -> float:
    """m_i must be a multiple of 1/16 in [0.25, 1.25] so the 4096 phase wrap is seamless (4096 * m_i is a multiple of 256)."""
    return min(max(round(m * 16.0) / 16.0, 0.25), 1.25)


def _export_scooter_rain_part(name: str, surf_zones: list, rim_emitters: list, seed: int, steer: bool) -> dict:
    """Export world-WPO-expanded seed quads glued to exact scooter local coordinates."""
    _clear_scene()
    rng = random.Random(seed)
    verts = []
    faces = []
    uv0_data = []
    uv1_data = []
    uv2_data = []
    uv3_data = []
    eps = 0.0005  # 0.5 mm non-degenerate seed quad (expanded along the drop path / crown axis in WPO)

    def add_seed(ux_cm: float, uy_cm: float, uz_cm: float, uv1_ue, uv2_ue, uv3_ue, planes: int, base_az: float = 0.0):
        # Unreal local (ux_cm, uy_cm, uz_cm) <-> Blender ENU meters (ux/100, -uy/100, uz/100); UE V = 1 - Blender V
        bx = ux_cm * 0.01
        by = -uy_cm * 0.01
        bz = uz_cm * 0.01
        for p_idx in range(planes):
            az_norm = base_az + p_idx * 0.5
            ang = az_norm * math.pi
            dx = math.cos(ang) * eps
            dy = math.sin(ang) * eps
            base = len(verts)
            verts.extend([
                (bx - dx, by - dy, bz - eps),
                (bx + dx, by + dy, bz - eps),
                (bx + dx, by + dy, bz + eps),
                (bx - dx, by - dy, bz + eps),
            ])
            faces.append((base, base + 1, base + 2, base + 3))
            uv0_data.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])  # UE (0,0) (1,0) (1,1) (0,1)
            u1 = uv1_ue(az_norm) if callable(uv1_ue) else uv1_ue
            uv1_data.extend([(u1[0], 1.0 - u1[1])] * 4)
            uv2_data.extend([(uv2_ue[0], 1.0 - uv2_ue[1])] * 4)
            uv3_data.extend([(uv3_ue[0], 1.0 - uv3_ue[1])] * 4)

    n_impacts = 0
    for x0, x1, y0, y1, z_cm, cnt, size_cm, zone_id, group in surf_zones:
        nx = max(1, int(round(math.sqrt(cnt * max(x1 - x0, 1.0) / max(y1 - y0, 1.0)))))
        ny = max(1, int(math.ceil(cnt / float(nx))))
        cells = [(ix, iy) for ix in range(nx) for iy in range(ny)]
        rng.shuffle(cells)
        for k in range(cnt):
            ix, iy = cells[k % len(cells)]
            ux = x0 + (ix + 0.18 + 0.64 * rng.random()) / float(nx) * (x1 - x0)
            uy = y0 + (iy + 0.18 + 0.64 * rng.random()) / float(ny) * (y1 - y0)
            uz = z_cm
            if x0 > 31.0 and z_cm < 75.0:
                # Follow 26-deg inclined LegShield plane
                uz = 62.0 + (38.0 - ux) * 2.05 + 1.2
            sz = size_cm * (0.82 + 0.36 * rng.random())
            kind = min(max(0.50 + sz * 0.10, 0.55), 0.96)
            r_phase = rng.random()
            sign = -1.0 if group == "front" else 1.0
            # Two crossed crown planes; UV1.y carries each plane's azimuth / pi (as in v5)
            add_seed(ux, uy, uz, lambda az, p=r_phase: (p, az), (kind, zone_id), (0.0, sign), planes=2,
                     base_az=rng.random() * 0.5)
            n_impacts += 1

    rim_info = []
    for ux, uy, uz, m_i, group, wake, zone_id in rim_emitters:
        m_q = _quantize_rate(m_i)
        o_i = rng.random()
        hx, hy, hz = _steer_local_to_sprung_cm(ux, uy, uz) if steer else (ux, uy, uz)
        h_m = max(hz * 0.01, 0.05)
        sign = -1.0 if group == "front" else 1.0
        add_seed(ux, uy, uz, (o_i, m_q), (0.20, zone_id), (h_m, sign * wake), planes=1)
        rim_info.append({"local_cm": [ux, uy, uz], "h_m": round(h_m, 3), "m": m_q, "group": group, "w": wake})

    # Local bounds anchors (collapsed in WPO) so culling never clips drops falling to the ground behind/below the part.
    anchors = [(-2.4, -1.2, -1.4), (1.6, 1.2, 0.6)] if steer else [(-2.6, -1.2, -0.3), (1.8, 1.2, 1.6)]
    for ax, ay, az in anchors:
        base = len(verts)
        verts.extend([(ax, ay, az), (ax + 0.005, ay, az), (ax + 0.005, ay + 0.005, az), (ax, ay + 0.005, az)])
        faces.append((base, base + 1, base + 2, base + 3))
        uv0_data.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
        uv1_data.extend([(0.0, 1.0)] * 4)
        uv2_data.extend([(0.0, 1.0)] * 4)
        uv3_data.extend([(0.0, 1.0)] * 4)

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layers = [mesh.uv_layers.new(name=n) for n in ("UVMap", "UVAttr1", "UVAttr2", "UVAttr3")]
    for idx, loop in enumerate(mesh.loops):
        for layer, data in zip(uv_layers, (uv0_data, uv1_data, uv2_data, uv3_data)):
            layer.data[idx].uv = data[idx]

    mat = bpy.data.materials.new(name=f"M_Slot_{name}")
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    out_path = EXPORT_DIR / f"{name}.fbx"
    _export_mesh(obj, out_path)
    return {
        "mesh": name,
        "rim_emitters": len(rim_emitters),
        "impact_points": n_impacts,
        "quads": len(faces) - len(anchors),
        "uv_channels": len(uv_layers),
        "rims": rim_info,
        "fbx": str(out_path),
    }


def _build_scooter_rain_meshes() -> list[dict]:
    return [
        _export_scooter_rain_part("SM_ScooterRain_Sprung", SCOOTER_SPRUNG_SURFACE_ZONES, SCOOTER_SPRUNG_RIM_EMITTERS,
                                  seed=61505, steer=False),
        _export_scooter_rain_part("SM_ScooterRain_Steer", SCOOTER_STEER_SURFACE_ZONES, SCOOTER_STEER_RIM_EMITTERS,
                                  seed=61606, steer=True),
    ]


def _build_fixture_rain_mesh(district: str = "wulin") -> dict:
    """Build bespoke short rim-lit droplets & cap micro-sparks for streetlamps, signals, bins, signs, parasols & parked scooters."""
    blockout_path = REPO / "Data" / "City" / "build" / district / "blockout.json"
    if not blockout_path.is_file():
        return {"skipped": True, "reason": f"Missing {blockout_path}"}

    blockout = json.loads(blockout_path.read_text(encoding="utf-8"))
    props = blockout.get("props", {})
    ground_base_m = float(blockout.get("levels_m", {}).get("plaza_and_sidewalk", 0.0))

    # Optional ceiling shelter filter so fixtures standing under footbridges / mall canopies stay dry
    ceil_meta_p = REPO / "Data" / "City" / "build" / district / "rain_ceiling.json"
    ceil_bin_p = REPO / "Data" / "City" / "build" / district / "rain_ceiling.bin"
    ceil_bytes = ceil_bin_p.read_bytes() if (ceil_meta_p.is_file() and ceil_bin_p.is_file()) else None
    ceil_meta = json.loads(ceil_meta_p.read_text(encoding="utf-8")) if ceil_bytes else None

    def is_sheltered_enu(bx_m: float, by_m: float, fixture_top_m: float) -> bool:
        if not ceil_bytes or not ceil_meta:
            return False
        wx_cm = bx_m * 100.0
        wy_cm = -by_m * 100.0
        w = int(ceil_meta["width"])
        h = int(ceil_meta["height"])
        u = (wx_cm - float(ceil_meta["min_x_cm"])) / max(float(ceil_meta["size_x_cm"]), 1.0)
        v = (wy_cm - float(ceil_meta["min_y_cm"])) / max(float(ceil_meta["size_y_cm"]), 1.0)
        if u < 0.0 or u >= 1.0 or v < 0.0 or v >= 1.0:
            return False
        off = (min(int(v * h), h - 1) * w + min(int(u * w), w - 1)) * 4
        if ceil_bytes[off + 3] < 128:
            return False
        roof_bot_m = (ceil_bytes[off + 0] / 255.0 * 2800.0 - 200.0) * 0.01
        roof_top_m = (ceil_bytes[off + 1] / 255.0 * 4000.0 - 200.0) * 0.01
        return roof_top_m > fixture_top_m + 0.55 and roof_bot_m <= fixture_top_m + 8.0

    # Rain v6 templates per prop kind (local Blender-space metres, before heading/scale):
    #   drips : (lx_m, ly_m, rim_z_m, m_i, lamp_prox)   one emitter = one rim drip line (+ one ground flash seed)
    #   sparks: (lx_m, ly_m, surf_z_m, size_m, lamp_prox)   real cap-impact geometry, only for tops <= 2.2 m
    # Counts follow the v6 spec "Target look and counts". m_i are multiples of 1/16 (per-instance jitter +-1/16).
    lamp_drips = [
        (1.50 + 0.20, 0.03, 6.32, 1.00, 0.92),   # lowest rim point (lens lip, bulb light at 6.35 m), street side
        (1.50 - 0.12, -0.17, 6.32, 0.50, 0.92),  # lowest rim point, pole side
    ]
    dbl_drips = [
        (2.81 * s + dx, dy, 11.32, m, 0.92)  # lens lip (bulb light at 11.35 m)
        for s, (dx, dy, m) in ((-1.0, (0.40, 0.08, 1.00)), (-1.0, (-0.30, -0.12, 0.50)),
                               (1.0, (0.40, -0.08, 0.875)), (1.0, (-0.30, 0.12, 0.4375)))
    ]
    globe_drips = [
        (0.48, 0.0, 5.02, 1.00, 0.85),
        (0.48 * math.cos(4.0 * math.tau / 7.0), 0.48 * math.sin(4.0 * math.tau / 7.0), 5.02, 0.50, 0.85),
    ]
    sig_drips = [
        (3.98, -0.345, 5.36, 0.75, 0.65),   # visor arm
        (3.98, 0.345, 5.36, 0.50, 0.65),
        (0.40, 0.0, 2.29, 0.625, 0.55),     # low pedestrian box
    ]
    sign_drips = [(0.058, 0.275, 2.34, 0.625, 0.20)]
    bin_drips = [(0.185, 0.435, 0.955, 0.50, 0.18)]
    bin_sparks = [(0.0, ly, 1.004, 0.022, 0.18) for ly in (-0.22, 0.22)]
    parked_drips = [
        (-0.84, -0.14, 0.72, 0.75, 0.18),   # rear box/fender lower corner
        (0.47, 0.28, 1.03, 0.375, 0.18),    # leg shield / bar end
    ]
    parked_sparks = [
        (-0.68, 0.00, 1.01, 0.022, 0.18),
        (-0.41, 0.00, 0.77, 0.020, 0.18),
        (0.50, 0.00, 0.97, 0.020, 0.18),
    ]
    parasol_drips = [
        (sx * 1.41, sy * 1.41, 2.18, m, 0.25)
        for (sx, sy), m in (((1.0, 1.0), 1.00), ((-1.0, 1.0), 0.75), ((-1.0, -1.0), 0.50), ((1.0, -1.0), 0.875))
    ]

    templates = {
        "street_lights": (6.80, lamp_drips, []),
        "prop_huanbei_double_arm_lamp": (11.75, dbl_drips, []),
        "prop_plaza_globe_lamp": (5.30, globe_drips, []),
        "signals": (5.55, sig_drips, []),
        "bus_stop_signs": (2.40, sign_drips, []),
        "bins": (1.00, bin_drips, bin_sparks),
        "prop_theatre_scooter": (1.05, parked_drips, parked_sparks),
        "prop_plaza_parasol": (2.55, parasol_drips, []),
    }
    SPARK_MAX_TOP_M = 2.2  # top surfaces above this are not visible from the ground

    _clear_scene()
    rng = random.Random(20261129)
    verts = []
    faces = []
    uv0_data = []
    uv1_data = []
    uv2_data = []
    uv3_data = []
    kept_props = 0
    skipped_sheltered = 0
    emitters_by_kind = {}
    sparks_by_kind = {}
    bb_min = [1e9, 1e9, 1e9]
    bb_max = [-1e9, -1e9, -1e9]
    eps = 0.0005

    def push_quad(corners, uv1_ue, uv2_ue, uv3_ue):
        base = len(verts)
        verts.extend(corners)
        faces.append((base, base + 1, base + 2, base + 3))
        # corners are given bottom-left, bottom-right, top-right, top-left -> UE UV0 (0,0) (1,0) (1,1) (0,1)
        uv0_data.extend([(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)])
        uv1_data.extend([(uv1_ue[0], 1.0 - uv1_ue[1])] * 4)
        uv2_data.extend([(uv2_ue[0], 1.0 - uv2_ue[1])] * 4)
        uv3_data.extend([(uv3_ue[0], 1.0 - uv3_ue[1])] * 4)

    def seed_quad(x, y, z):
        return [(x - eps, y, z - eps), (x + eps, y, z - eps), (x + eps, y, z + eps), (x - eps, y, z + eps)]

    for kind, (check_top_m, drips, sparks) in templates.items():
        entries = props.get(kind, [])
        for entry in entries:
            px, py, heading = float(entry[0]), float(entry[1]), float(entry[2])
            scale = float(entry[3]) if len(entry) > 3 and isinstance(entry[3], (int, float)) else 1.0
            lift_m = float(entry[4]) if len(entry) > 4 and isinstance(entry[4], (int, float)) else 0.0
            base_z = ground_base_m + lift_m

            if is_sheltered_enu(px, py, base_z + check_top_m * scale):
                skipped_sheltered += 1
                continue

            kept_props += 1
            h_rad = math.radians(heading)
            sh = math.sin(h_rad)
            ch = math.cos(h_rad)

            def to_world_enu(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
                # Exact match to setup_street_props.py Unreal Yaw=(heading - 90) & ENU->UE Y-inversion
                return (
                    px + scale * (lx * sh - ly * ch),
                    py + scale * (lx * ch + ly * sh),
                    base_z + scale * lz,
                )

            for lx, ly, rim_z, m_i, lamp_prox in drips:
                wx, wy, wz = to_world_enu(lx, ly, rim_z)
                h_m = max(wz - base_z, 0.10)  # fall height to the ground at this prop
                m_q = _quantize_rate(m_i + rng.choice((-0.0625, 0.0, 0.0625)))
                o_i = rng.random()
                # Rim drip line seed (collapsed at the rim) and its ground-flash seed (same emitter data)
                push_quad(seed_quad(wx, wy, wz), (o_i, m_q), (0.20, lamp_prox), (h_m, 1.0))
                push_quad(seed_quad(wx, wy, wz), (o_i, m_q), (0.40, lamp_prox), (h_m, 1.0))
                emitters_by_kind[kind] = emitters_by_kind.get(kind, 0) + 1
                for i, v in enumerate((wx, wy, wz)):
                    bb_min[i] = min(bb_min[i], v)
                    bb_max[i] = max(bb_max[i], v)
                bb_min[2] = min(bb_min[2], base_z)

            for lx, ly, surf_z, size_m, lamp_prox in sparks:
                if surf_z * scale > SPARK_MAX_TOP_M:
                    continue
                wx, wy, wz_bot = to_world_enu(lx, ly, surf_z)
                eff_sz = size_m * scale * (0.85 + 0.30 * rng.random())
                wz_top = wz_bot + eff_sz * 0.92
                hw = eff_sz * 0.62
                r_phase = rng.random()
                r_rate = 0.80 + 0.45 * rng.random()
                base_ang = rng.random() * 1.570796
                for p_idx in range(2):
                    ang = base_ang + p_idx * 1.570796
                    dx = math.cos(ang) * hw
                    dy = math.sin(ang) * hw
                    # wz_bot -> UE UV0.y = 0 (surface contact), wz_top -> UE UV0.y = 1 (crown tip)
                    push_quad(
                        [(wx - dx, wy - dy, wz_bot), (wx + dx, wy + dy, wz_bot), (wx + dx, wy + dy, wz_top), (wx - dx, wy - dy, wz_top)],
                        (r_phase, r_rate), (0.75, lamp_prox), (0.0, 0.0),
                    )
                sparks_by_kind[kind] = sparks_by_kind.get(kind, 0) + 1

    # Bounds anchors (hidden by WPO): the mesh's own bounds must contain every full fall down to the ground,
    # plus up to ~1.5 m of wind shear at the bottom of the tallest lamps.
    n_anchor = 0
    if faces:
        for ax, ay, az in ((bb_min[0] - 2.0, bb_min[1] - 2.0, bb_min[2] - 0.5), (bb_max[0] + 2.0, bb_max[1] + 2.0, bb_max[2] + 0.5)):
            push_quad(seed_quad(ax, ay, az), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0))
            n_anchor += 1

    name = f"SM_{district.capitalize()}_FixtureRain"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layers = [mesh.uv_layers.new(name=n) for n in ("UVMap", "UVAttr1", "UVAttr2", "UVAttr3")]
    for idx, loop in enumerate(mesh.loops):
        for layer, data in zip(uv_layers, (uv0_data, uv1_data, uv2_data, uv3_data)):
            layer.data[idx].uv = data[idx]

    mat = bpy.data.materials.new(name=f"M_Slot_{name}")
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    out_path = EXPORT_DIR / f"{name}.fbx"
    _export_mesh(obj, out_path)
    n_emit = sum(emitters_by_kind.values())
    n_spark = sum(sparks_by_kind.values())
    return {
        "mesh": name,
        "kept_props": kept_props,
        "skipped_sheltered": skipped_sheltered,
        "rim_emitters": n_emit,
        "emitters_by_kind": emitters_by_kind,
        "spark_points_by_kind": sparks_by_kind,
        "quads": len(faces),
        "quads_breakdown": {"drip_lines": n_emit, "ground_flashes": n_emit, "spark_planes": n_spark * 2, "anchors": n_anchor},
        "uv_channels": len(uv_layers),
        "fbx": str(out_path),
    }


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--district", default="wulin")
    parser.add_argument("--eaves-only", action="store_true")
    parser.add_argument("--bespoke-only", action="store_true")
    args = parser.parse_args(argv)

    results = []
    if not args.eaves_only and not args.bespoke_only:
        results.append(_build_camera_wrapped_quads("SM_RainField_Close", 8000, (10.0, 10.0, 8.0), seed=51101, crossed=False))
        results.append(_build_camera_wrapped_quads("SM_RainField_Street", 14000, (24.0, 24.0, 15.0), seed=51202, crossed=False))
        results.append(_build_camera_wrapped_quads("SM_RainField_Vista", 14000, (40.0, 40.0, 20.0), seed=51303, crossed=False))
        results.append(_build_camera_wrapped_quads("SM_RainGroundSplashes", 3600, (20.0, 20.0, 0.0), seed=51404, crossed=True))
    if not args.bespoke_only:
        results.append(_build_eaves_drips_mesh(args.district))
    if not args.eaves_only:
        results.extend(_build_scooter_rain_meshes())
        results.append(_build_fixture_rain_mesh(args.district))
    print("RAIN_V6_MESHES_OK:", json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
