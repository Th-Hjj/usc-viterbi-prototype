"""Offline 6-layer urban hydrology prior generator for PUD-01 v2 (natural continuous wetness & dispersed puddles).

Reads exact vector semantics from blockout.pipeline.build() (carriageway, cycle_track, sidewalk/plaza,
non-building paved setbacks, corridor lane centrelines, side roads/alleys, junctions, crosswalk ramps,
bus stations, tree pits) and bakes a deterministic 2048x2048 (33.2 cm/texel over 680 m x 680 m) RGBA8 prior:

    R: Macro HydroPotential (0..1) with medium/small-scale breakup (single pools capped <= 6 m,
       no 15 m intersection lakes, no 50 m bone-dry sidewalk corridors):
         1. Tight kerb gutter (0.2-1.2 m) + 28-36 m storm-drain dry gaps (32-45% carriageway gutter)
         2. Elongated dual wheel-track ruts (+/- 0.75 m) + bus/approach braking wear (12-18% mid-road)
         3. Dispersed flat-grade intersection pockets (18-25%) & compact crosswalk ramp mouth puddles
         4. Dispersed mid-road & older alley micro-depressions
         5. Uniformly dispersed sidewalk, plaza & forecourt flagstone puddles (16-24%, continuous wet grout floor)
            + eccentric tree-pit root-settling pockets
         6. Kerb-top shedding
    G: Placeholder 255 (UE C++ replaces with 5-ray height-aware slanted DirectRain 0..1)
    B: TrafficCarryWeight (0..1) — tells UE C++ how strongly vehicles/pedestrians carry moisture under
       footbridges, canopies & bus shelters (strongest on active wheel tracks, lighter on sidewalks)
    A: SurfaceClass semantic code:
         0   (0.000) = water / building interior
         85  (0.333) = sidewalk / plaza / footway / paved forecourt flagstones (TileX=0.6, TileY=0.3)
         170 (0.667) = cycle_track (asphalt)
         255 (1.000) = carriageway (asphalt)

Outputs into Data/City/build/<district>/:
    puddle_hydro_prior.bin   raw RGBA8 bytes consumed by UUSCPuddleFieldLibrary::BakePuddleAndShelterMask
    puddle_hydro_prior.json  bounds, resolution, and predicted per-surface coverage stats
    puddle_hydro_debug.png   visual diagnostic map
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import LineString

from .geometry import frame_at, polygons_of

DEFAULT_RESOLUTION = 2048

SURFACE_BLOCK = 0
SURFACE_SIDEWALK = 85
SURFACE_CYCLE = 170
SURFACE_CARRIAGEWAY = 255


def _noise_hash2d(ix: np.ndarray, iy: np.ndarray) -> np.ndarray:
    """Exact bit-compatible match with HLSL/C++ NoiseHash2D."""
    v = np.sin(ix * 127.1 + iy * 311.7) * 43758.5453
    return v - np.floor(v)


def _smooth_noise2d(x_m: np.ndarray, y_m: np.ndarray, freq: float) -> np.ndarray:
    """Exact match with HLSL/C++ SmoothNoise2D."""
    qx = x_m * freq
    qy = y_m * freq
    ix = np.floor(qx)
    iy = np.floor(qy)
    fx = qx - ix
    fy = qy - iy
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a = _noise_hash2d(ix, iy)
    b = _noise_hash2d(ix + 1.0, iy)
    c = _noise_hash2d(ix, iy + 1.0)
    d = _noise_hash2d(ix + 1.0, iy + 1.0)
    return (a * (1.0 - fx) + b * fx) * (1.0 - fy) + (c * (1.0 - fx) + d * fx) * fy


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def evaluate_shared_micro_height(ue_x_m: np.ndarray, ue_y_m: np.ndarray, surface_class_01: np.ndarray) -> np.ndarray:
    """Exact shared MicroHeight(WP_ue_m, SurfaceClass) matching HLSL M_BlkSurface & C++ USCPuddleField."""
    n1 = _smooth_noise2d(ue_x_m, ue_y_m, 0.85)
    n2 = _smooth_noise2d(ue_x_m + 19.3, ue_y_m - 11.7, 2.40)
    asphalt_h = 0.24 + 0.14 * n1 + 0.07 * n2

    qy = ue_y_m / 0.3
    qx = ue_x_m / 0.6 + 0.5 * np.floor(qy)
    cx = np.floor(qx)
    cy = np.floor(qy)
    fx = qx - cx
    fy = qy - cy
    joint = np.minimum(np.minimum(fx, 1.0 - fx) * 0.6, np.minimum(fy, 1.0 - fy) * 0.3)
    grout = 1.0 - _smoothstep(0.005, 0.018, joint)
    slab_rand = _noise_hash2d(cx, cy)
    slab_h = 0.27 + 0.18 * (slab_rand - 0.5)
    micro_tex = 0.045 * _smooth_noise2d(ue_x_m + 7.1, ue_y_m - 3.9, 1.80)
    paver_h = np.clip(slab_h + micro_tex - 0.15 * grout, 0.07, 0.48)

    is_paver = (surface_class_01 > 0.20) & (surface_class_01 < 0.50)
    return np.where(is_paver, paver_h, asphalt_h).astype(np.float32)


def _enu_to_px(x: float, y: float, half: float, res: int) -> tuple[float, float]:
    u = (x + half) / (2.0 * half)
    v = (half - y) / (2.0 * half)
    return u * res - 0.5, v * res - 0.5


def _rasterize_polygons(geom, half: float, res: int) -> np.ndarray:
    img = Image.new("L", (res, res), 0)
    draw = ImageDraw.Draw(img)
    for poly in polygons_of(geom):
        ext = [_enu_to_px(x, y, half, res) for x, y in poly.exterior.coords]
        if len(ext) >= 3:
            draw.polygon(ext, fill=255)
        for ring in poly.interiors:
            hole = [_enu_to_px(x, y, half, res) for x, y in ring.coords]
            if len(hole) >= 3:
                draw.polygon(hole, fill=0)
    return np.asarray(img, dtype=np.uint8) > 127


def _rasterize_points(points_xy: list[tuple[float, float]], half: float, res: int, radius_px: int = 1) -> np.ndarray:
    img = Image.new("L", (res, res), 0)
    draw = ImageDraw.Draw(img)
    for x, y in points_xy:
        px, py = _enu_to_px(x, y, half, res)
        if -radius_px <= px <= res + radius_px and -radius_px <= py <= res + radius_px:
            if radius_px <= 0:
                draw.point((px, py), fill=255)
            else:
                draw.ellipse((px - radius_px, py - radius_px, px + radius_px, py + radius_px), fill=255)
    return np.asarray(img, dtype=np.uint8) > 127


def _paint_disc(arr: np.ndarray, cx_m: float, cy_m: float, radius_m: float, peak: float, half: float, res: int, mode: str = "max"):
    px_m = (2.0 * half) / res
    cx, cy = _enu_to_px(cx_m, cy_m, half, res)
    r_px = int(math.ceil(radius_m / px_m)) + 1
    x0 = max(0, int(math.floor(cx)) - r_px)
    x1 = min(res, int(math.ceil(cx)) + r_px + 1)
    y0 = max(0, int(math.floor(cy)) - r_px)
    y1 = min(res, int(math.ceil(cy)) + r_px + 1)
    if x0 >= x1 or y0 >= y1:
        return
    xs = np.arange(x0, x1, dtype=np.float32) - cx
    ys = np.arange(y0, y1, dtype=np.float32) - cy
    d_m = np.hypot(xs[None, :], ys[:, None]) * px_m
    w = (1.0 - _smoothstep(radius_m * 0.22, radius_m, d_m)) * peak
    sub = arr[y0:y1, x0:x1]
    if mode == "add":
        arr[y0:y1, x0:x1] = sub + w
    else:
        arr[y0:y1, x0:x1] = np.maximum(sub, w)


def _sample_storm_drains(kerb_lines, half: float) -> list[tuple[float, float]]:
    """Place deterministic municipal storm-drain grates every ~26-34 m along road kerb lines."""
    drains: list[tuple[float, float]] = []
    for idx, line in enumerate(kerb_lines):
        if line is None or line.is_empty:
            continue
        length = float(line.length)
        if length < 8.0:
            continue
        c = line.centroid
        h = math.sin(c.x * 12.9898 + c.y * 78.233 + idx * 1.37) * 43758.5453
        h = h - math.floor(h)
        spacing = 26.0 + 8.0 * h
        s = spacing * (0.20 + 0.60 * ((h * 7.13) % 1.0))
        while s < length - 3.0:
            pt = line.interpolate(s)
            if abs(pt.x) <= half + 2.0 and abs(pt.y) <= half + 2.0:
                drains.append((pt.x, pt.y))
            s += spacing
    return drains


def _build_wheel_rut_and_carry_layers(
    result, half: float, res: int, is_carriageway: np.ndarray, is_cycle: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Build (wheel_ruts, tire_carry_mask).
    wheel_ruts: intermittent shallow puddles in tire tracks (broken longitudinally, capped natural depth).
    tire_carry_mask: continuous active wheel-track strip (1.0 along traffic wheel lines) used by C++
                     to carry wet tire moisture naturally underneath footbridges!"""
    rut_raw = np.zeros((res, res), dtype=np.float32)
    carry_raw = np.zeros((res, res), dtype=np.float32)

    brake_pts: list[tuple[float, float, float]] = []
    for st in result.stations.stations:
        brake_pts.append((float(st.shelter[0]), float(st.shelter[1]), 20.0))
    for app_list in result.junctions.approaches.values():
        for app in app_list:
            hdg = math.radians(app.heading)
            dx, dy = math.sin(hdg), math.cos(hdg)
            brake_pts.append((app.xy[0] - dx * 10.0, app.xy[1] - dy * 10.0, 16.0))

    brake_boost = np.ones((res, res), dtype=np.float32)
    for bx, by, brad in brake_pts:
        _paint_disc(brake_boost, bx, by, brad, 0.28, half, res, mode="add")
    brake_boost = np.clip(brake_boost, 1.0, 1.32)

    def _stamp_track(line: LineString, lateral_offset_m: float, base_strength: float, carry_strength: float, seed: float, step_m: float = 0.25):
        length = float(line.length)
        if length < 4.0:
            return
        n_steps = max(2, int(length / step_m))
        s_vals = np.linspace(0.5, length - 0.5, n_steps)
        all_x, all_y = [], []
        rut_x, rut_y, rut_a = [], [], []
        for s in s_vals:
            x, y, tx, ty, nx, ny = frame_at(line, float(s))
            px = x + nx * lateral_offset_m
            py = y + ny * lateral_offset_m
            if abs(px) > half + 1.0 or abs(py) > half + 1.0:
                continue
            all_x.append(px)
            all_y.append(py)
            w1 = 0.5 + 0.5 * math.sin(s * 0.165 + seed * 6.283)
            w2 = 0.5 + 0.5 * math.cos(s * 0.365 - seed * 11.71 + 1.3)
            w3 = 0.5 + 0.5 * math.sin(s * 0.085 + seed * 3.17)
            wave = 0.46 * w1 + 0.34 * w2 + 0.20 * w3
            amp = max(0.0, (wave - 0.46) / 0.54) * base_strength
            if amp > 0.05:
                rut_x.append(px)
                rut_y.append(py)
                rut_a.append(amp)
        if all_x:
            ix = np.clip(np.rint((np.asarray(all_x) + half) / (2.0 * half) * res - 0.5).astype(np.int32), 0, res - 1)
            iy = np.clip(np.rint((half - np.asarray(all_y)) / (2.0 * half) * res - 0.5).astype(np.int32), 0, res - 1)
            np.maximum.at(carry_raw, (iy, ix), carry_strength)
            np.maximum.at(carry_raw, (iy, np.clip(ix + 1, 0, res - 1)), carry_strength * 0.85)
            np.maximum.at(carry_raw, (np.clip(iy + 1, 0, res - 1), ix), carry_strength * 0.85)
        if rut_x:
            ix = np.clip(np.rint((np.asarray(rut_x) + half) / (2.0 * half) * res - 0.5).astype(np.int32), 0, res - 1)
            iy = np.clip(np.rint((half - np.asarray(rut_y)) / (2.0 * half) * res - 0.5).astype(np.int32), 0, res - 1)
            a_arr = np.asarray(rut_a, dtype=np.float32)
            np.maximum.at(rut_raw, (iy, ix), a_arr)
            np.maximum.at(rut_raw, (iy, np.clip(ix + 1, 0, res - 1)), a_arr * 0.70)
            np.maximum.at(rut_raw, (np.clip(iy + 1, 0, res - 1), ix), a_arr * 0.70)

    for c_idx, (key, corr) in enumerate(sorted(result.network.corridors.items())):
        sec = corr.section
        for l_idx, (lane_off, lane_w) in enumerate(sec.lane_centres):
            is_outer = (l_idx == len(sec.lane_centres) - 1)
            strength = 0.68 if is_outer else 0.60
            carry = 0.96 if is_outer else 0.88
            half_track = min(0.75, lane_w * 0.24)
            for side in (-1.0, 1.0):
                for wheel in (-half_track, half_track):
                    seed = (c_idx * 17.3 + l_idx * 5.7 + side * 2.9 + wheel * 4.1) % 10.0
                    _stamp_track(corr.line, side * lane_off + wheel, strength, carry, seed)
        if corr.spec.get("bike_m", 0.0) >= 2.0:
            bike_centre = 0.5 * (sec.separator + sec.bike)
            for side in (-1.0, 1.0):
                seed = (c_idx * 23.1 + side * 7.3 + 1.9) % 10.0
                _stamp_track(corr.line, side * bike_centre, 0.60, 0.82, seed)

    for r_idx, (road, line, width) in enumerate(result.network.side_roads):
        cls = road.get("class", "")
        strength = 0.64 if cls in ("alley", "service", "unclassified") else 0.56
        offsets = (-width * 0.25 - 0.65, -width * 0.25 + 0.65, width * 0.25 - 0.65, width * 0.25 + 0.65) if width >= 6.0 else (-0.70, 0.70)
        for o_idx, off in enumerate(offsets):
            seed = (r_idx * 3.17 + o_idx * 1.91) % 10.0
            _stamp_track(line, off, strength, 0.82, seed)

    rut = gaussian_filter(rut_raw, sigma=0.88) * 1.38 * brake_boost
    rut = np.clip(rut, 0.0, 0.68)
    rut[~(is_carriageway | is_cycle)] = 0.0

    carry = gaussian_filter(carry_raw, sigma=1.45) * 1.45
    carry = np.clip(carry, 0.0, 1.0)
    carry[~(is_carriageway | is_cycle)] = 0.0
    return rut.astype(np.float32), carry.astype(np.float32)


def build_puddle_hydro_prior(result, resolution: int = DEFAULT_RESOLUTION) -> dict:
    """Compute PUD-01 v2 dispersed multi-scale urban hydrology prior and write puddle_hydro_prior.{bin,json,png}."""
    half = float(result.inputs.half)
    res = int(resolution)
    px_m = (2.0 * half) / res
    build_dir = Path(result.inputs.build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)

    idx = np.arange(res, dtype=np.float32)
    u = (idx + 0.5) / res
    ue_x_1d = -half + (2.0 * half) * u
    ue_y_1d = -half + (2.0 * half) * u
    ue_x, ue_y = np.meshgrid(ue_x_1d, ue_y_1d)
    enu_x = ue_x
    enu_y = -ue_y

    # 1. Exact semantic surface masks
    # IMPORTANT v2 fix: do NOT clip sidewalk/forecourt strips by building 2F overhangs (`is_building`)!
    # UE C++ 5-ray slanted rain handles building overhangs physically, so recessed 1F shopfront walkways
    # & landmark setbacks never suffer dead-zero blind spots.
    is_carriageway = _rasterize_polygons(result.ground.carriageway, half, res)
    is_alley = _rasterize_polygons(result.ground.alley, half, res)
    is_cycle = _rasterize_polygons(result.ground.cycle_track, half, res)
    is_kerb = _rasterize_polygons(result.ground.kerb, half, res)
    is_water = _rasterize_polygons(result.ground.water, half, res)
    is_green = _rasterize_polygons(result.ground.block, half, res) | _rasterize_polygons(result.ground.turf, half, res)
    is_building = _rasterize_polygons(result.sites.built_up, half, res)
    is_motor = is_carriageway | is_alley
    is_road = is_motor | is_cycle
    is_sidewalk_explicit = _rasterize_polygons(result.ground.sidewalk_all, half, res) & ~is_road & ~is_water & ~is_green
    is_sidewalk_all = is_sidewalk_explicit

    surface_u8 = np.full((res, res), SURFACE_BLOCK, dtype=np.uint8)
    surface_u8[is_sidewalk_all] = SURFACE_SIDEWALK
    surface_u8[is_cycle] = SURFACE_CYCLE
    surface_u8[is_motor] = SURFACE_CARRIAGEWAY
    surface_u8[is_water | is_green] = SURFACE_BLOCK
    surface_01 = surface_u8.astype(np.float32) / 255.0

    # 2. Medium & small-scale domain-warped organic noise (wavelength 3..8 m, NOT 20 m giant lakes!)
    warp_x = (_smooth_noise2d(enu_x, enu_y, 0.085) - 0.5) * 3.8
    warp_y = (_smooth_noise2d(enu_x + 41.7, enu_y - 29.3, 0.085) - 0.5) * 3.8
    wx = enu_x + warp_x
    wy = enu_y + warp_y

    # Medium-scale dispersed pockets (typical puddle diameter 1.5..5.5 m)
    fbm_med = (
        0.54 * _smooth_noise2d(wx, wy, 0.14)
        + 0.31 * _smooth_noise2d(wx + 17.3, wy - 23.1, 0.28)
        + 0.15 * _smooth_noise2d(enu_x - 9.4, enu_y + 31.2, 0.56)
    ).astype(np.float32)

    # Secondary phase-shifted breakup noise ("dry ridges" preventing any single pool from growing into a 15 m lake!)
    fbm_ridge = (
        0.60 * _smooth_noise2d(enu_x - 53.2, enu_y + 27.6, 0.17)
        + 0.40 * _smooth_noise2d(wx + 29.1, wy + 44.3, 0.34)
    ).astype(np.float32)
    dry_ridge_cap = (0.48 + 0.52 * _smoothstep(0.24, 0.68, fbm_ridge)).astype(np.float32)

    fbm_gutter = (
        0.58 * _smooth_noise2d(wx + 63.1, wy + 14.7, 0.16)
        + 0.42 * _smooth_noise2d(enu_x - 27.8, enu_y - 43.2, 0.36)
    ).astype(np.float32)

    # ------------------------------------------------------------------
    # LAYER 1: Tight Kerb Gutter (0.25..1.18 m) + Crisp Storm-Drain Dry Gaps (target 32-45%)
    # ------------------------------------------------------------------
    kerb_dist_m = distance_transform_edt(is_road).astype(np.float32) * px_m
    drains_xy = _sample_storm_drains(result.ground.surface.kerb_lines, half)
    drain_mask = _rasterize_points(drains_xy, half, res, radius_px=0)
    drain_dist_m = distance_transform_edt(~drain_mask).astype(np.float32) * px_m if drain_mask.any() else np.full((res, res), 99.0, dtype=np.float32)

    drain_attenuation = (0.14 + 0.86 * _smoothstep(1.8, 7.6, drain_dist_m)).astype(np.float32)

    # Carriageway + concrete alley gutter: sleek narrow 0..1.25 m curb band, segmented by storm drains
    cw_gutter_band = (1.0 - _smoothstep(0.32, 1.25, kerb_dist_m)) * is_motor
    cw_gutter_mod = 0.36 + 0.64 * _smoothstep(0.24, 0.66, fbm_gutter)
    cw_gutter = cw_gutter_band * drain_attenuation * cw_gutter_mod * 0.94

    # Cycle track: slender intermittent side ribbons (0..1.05 m) + drain breaks -> target 18-26%
    cyc_edge_band = (1.0 - _smoothstep(0.26, 1.05, kerb_dist_m)) * is_cycle
    cyc_gutter_mod = 0.34 + 0.66 * _smoothstep(0.26, 0.68, fbm_gutter)
    cyc_gutter = cyc_edge_band * drain_attenuation * cyc_gutter_mod * 0.86

    layer_gutter = np.maximum(cw_gutter, cyc_gutter)

    # ------------------------------------------------------------------
    # LAYER 2: Anisotropic Wheel-Track Rutting + Active Tire-Carry Weight
    # ------------------------------------------------------------------
    layer_ruts, tire_carry_mask = _build_wheel_rut_and_carry_layers(result, half, res, is_motor, is_cycle)

    # ------------------------------------------------------------------
    # LAYER 3: Dispersed Intersection Flat-Grade Pockets & Compact Crosswalk Mouths (target 18-25%, NO lakes!)
    # ------------------------------------------------------------------
    layer_junc = np.zeros((res, res), dtype=np.float32)
    junc_zone_mask = np.zeros((res, res), dtype=bool)
    if result.junctions.zones or result.junctions.fork_zones:
        for poly in list(result.junctions.zones) + list(result.junctions.fork_zones):
            junc_zone_mask |= _rasterize_polygons(poly, half, res)
        junc_soft = gaussian_filter(junc_zone_mask.astype(np.float32), sigma=1.6 / px_m)
        # Dispersed 2.5..5.5 m flat-grade pockets broken up by dry_ridge_cap (NO 15 m intersection flood!)
        junc_pockets = _smoothstep(0.42, 0.72, fbm_med) * dry_ridge_cap * 0.70
        layer_junc = np.maximum(layer_junc, junc_soft * junc_pockets * is_road)

    ramp_mouth_mask = np.zeros((res, res), dtype=np.float32)
    for r_idx, ramp in enumerate(result.ground.ramps):
        fx, fy = ramp.foot
        ux, uy = ramp.up
        mx, my = fx - ux * 0.78, fy - uy * 0.78
        h = math.sin(mx * 19.7 + my * 43.1 + r_idx) * 43758.5453
        h = h - math.floor(h)
        if h > 0.22:
            peak = 0.56 + 0.18 * ((h * 3.7) % 1.0)
            _paint_disc(layer_junc, mx, my, 1.85, peak, half, res, mode="max")
            _paint_disc(ramp_mouth_mask, mx, my, 1.85, 1.0, half, res, mode="max")
    layer_junc *= is_road

    # ------------------------------------------------------------------
    # LAYER 4: Dispersed Mid-Road & Older Alley Micro-Depressions (no giant blobs!)
    # ------------------------------------------------------------------
    alley_mask = is_alley & is_road

    mid_cw = _smoothstep(0.50, 0.76, fbm_med) * dry_ridge_cap * 0.64 * is_carriageway
    mid_cyc = _smoothstep(0.48, 0.74, fbm_med) * dry_ridge_cap * 0.64 * is_cycle
    mid_alley = _smoothstep(0.42, 0.72, fbm_med) * dry_ridge_cap * 0.68 * alley_mask
    layer_mid = np.maximum(np.maximum(mid_cw, mid_cyc), mid_alley)

    # ------------------------------------------------------------------
    # LAYER 5: Uniformly Dispersed Sidewalk, Plaza & Forecourt Flagstone Puddles (target 16-22%)
    #          — Organic irregular 1.5..5.5 m stone puddles, NO 15 m swimming pools, NO 50 m dry gaps, NO cow-spots!
    # ------------------------------------------------------------------
    sw_med = (
        0.58 * _smooth_noise2d(wx - 31.4, wy + 52.8, 0.115)
        + 0.29 * _smooth_noise2d(wx + 19.7, wy - 14.3, 0.23)
        + 0.13 * _smooth_noise2d(enu_x + 5.1, enu_y - 18.9, 0.45)
    ).astype(np.float32)
    sw_small = _smooth_noise2d(enu_x + 77.3, enu_y - 61.9, 0.22).astype(np.float32)

    # Organic damp-grout baseline (0.08..0.21) keeps stone joints naturally glistening in patches (no rigid uniform grid)
    sw_grout_base = (0.08 + 0.13 * sw_med) * is_sidewalk_all
    sw_pockets_med = _smoothstep(0.49, 0.77, sw_med) * dry_ridge_cap * 0.59 * is_sidewalk_all
    sw_pockets_small = _smoothstep(0.65, 0.86, sw_small) * 0.46 * is_sidewalk_all

    # Eccentric root-settling pockets around ~55% of the 241 street tree pits
    pit_layer = np.zeros((res, res), dtype=np.float32)
    for p_idx, pit in enumerate(result.props.get("tree_pits", [])):
        px, py = float(pit[0]), float(pit[1])
        h1 = math.sin(px * 31.7 + py * 57.3 + p_idx) * 43758.5453
        h1 -= math.floor(h1)
        if h1 < 0.45:
            continue
        ang = ((h1 * 13.7) % 1.0) * math.tau
        shift = 0.65 + 0.55 * ((h1 * 5.3) % 1.0)
        cx = px + math.cos(ang) * shift
        cy = py + math.sin(ang) * shift
        rad = 1.00 + 0.55 * ((h1 * 9.1) % 1.0)
        peak = 0.43 + 0.15 * ((h1 * 7.7) % 1.0)
        _paint_disc(pit_layer, cx, cy, rad, peak, half, res, mode="max")
    pit_layer *= is_sidewalk_all

    layer_sidewalk = np.maximum.reduce([sw_grout_base, sw_pockets_med, sw_pockets_small, pit_layer])
    # Raised kerb stones shed standing water while remaining wet
    layer_sidewalk = np.where(is_kerb & (~is_road), np.minimum(layer_sidewalk, 0.24), layer_sidewalk)

    # ------------------------------------------------------------------
    # Combine into R (HydroPotential) & B (TrafficCarryWeight for C++ under-bridge diffusion)
    # ------------------------------------------------------------------
    # Soft cap at 0.78 on roads / 0.62 on sidewalks -> keeps standing water realistic & well-proportioned!
    road_hydro = np.maximum.reduce([layer_gutter, layer_ruts, layer_junc, layer_mid])
    overlap_bonus = np.clip((layer_gutter + layer_ruts + layer_junc) - road_hydro, 0.0, 0.30) * 0.18
    road_hydro = np.clip(road_hydro + overlap_bonus, 0.0, 0.80) * is_road

    hydro = np.where(is_road, road_hydro, layer_sidewalk)
    hydro[is_water | is_green] = 0.0
    hydro = np.clip(hydro, 0.0, 1.0).astype(np.float32)

    # B channel in prior: TrafficCarryWeight (0..1)
    #   - Active vehicle/bike wheel tracks: 0.75..1.00 (strongly carries wetness under footbridges!)
    #   - Road shoulders / kerb edges: 0.42
    #   - Sidewalks & plazas: 0.28 (pedestrian footprint & wind splash carry)
    carry_weight = np.zeros((res, res), dtype=np.float32)
    carry_weight[is_sidewalk_all] = 0.28
    carry_weight[is_road] = np.maximum(0.42, tire_carry_mask[is_road])
    carry_weight[is_water | is_green] = 0.0

    rgba = np.empty((res, res, 4), dtype=np.uint8)
    rgba[..., 0] = np.clip(np.rint(hydro * 255.0), 0, 255).astype(np.uint8)
    rgba[..., 1] = 255  # Placeholder; UE C++ writes 5-ray slanted DirectRain
    rgba[..., 2] = np.clip(np.rint(carry_weight * 255.0), 0, 255).astype(np.uint8)
    rgba[..., 3] = surface_u8

    # ------------------------------------------------------------------
    # Predict exact live UE open-sky standing-water coverage (using v2 smoothstep(0.00, 0.20, depthRaw))
    # ------------------------------------------------------------------
    micro_h = evaluate_shared_micro_height(ue_x, ue_y, surface_01)
    depth_raw = hydro - micro_h
    puddle_mix = _smoothstep(0.00, 0.20, depth_raw)

    cw_gutter_zone = is_carriageway & (kerb_dist_m <= 1.20)
    cw_mid_zone = is_carriageway & (kerb_dist_m > 1.25)
    junc_eval = (junc_zone_mask | (ramp_mouth_mask > 0.35)) & is_road

    def _stats(mask: np.ndarray) -> dict:
        n = int(mask.sum())
        if n == 0:
            return {"px": 0, "pct_puddle": 0.0, "mean_mix": 0.0}
        return {
            "px": n,
            "pct_puddle": round(100.0 * float((puddle_mix[mask] > 0.25).mean()), 1),
            "mean_mix": round(float(puddle_mix[mask].mean()), 3),
        }

    stats = {
        "carriageway_gutter_0_1p2m": _stats(cw_gutter_zone),
        "carriageway_mid_gt_1p25m": _stats(cw_mid_zone),
        "carriageway_all": _stats(is_carriageway),
        "alley_concrete": _stats(is_alley),
        "cycle_track": _stats(is_cycle),
        "junction_and_crosswalk": _stats(junc_eval),
        "sidewalk_and_plaza": _stats(is_sidewalk_explicit & (~is_kerb)),
        "green_soil_and_turf": _stats(is_green),
        "storm_drains_placed": len(drains_xy),
    }

    bin_path = build_dir / "puddle_hydro_prior.bin"
    json_path = build_dir / "puddle_hydro_prior.json"
    dbg_path = build_dir / "puddle_hydro_debug.png"

    bin_path.write_bytes(rgba.tobytes())
    meta = {
        "district": result.inputs.district,
        "schema": "pud01_v2_dispersed",
        "width": res,
        "height": res,
        "min_x_cm": round(-half * 100.0, 1),
        "min_y_cm": round(-half * 100.0, 1),
        "size_x_cm": round(2.0 * half * 100.0, 1),
        "size_y_cm": round(2.0 * half * 100.0, 1),
        "texel_cm": round(px_m * 100.0, 2),
        "channels": {
            "R": "HydroPotential (dispersed 6-layer hydrology, pool size <= 6 m)",
            "G": "Placeholder 255 (UE C++ writes 5-ray slanted DirectRain)",
            "B": "TrafficCarryWeight (UE C++ transforms into SurfaceWetFactor with tire/pedestrian carry)",
            "A": "SurfaceClass (0=water/interior, 85=sidewalk/plaza/forecourt, 170=cycle, 255=carriageway)",
        },
        "predicted_open_sky_coverage": stats,
    }
    json_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Visual diagnostic PNG
    vis = np.full((res, res, 3), 24, dtype=np.uint8)
    vis[is_sidewalk_all] = (72, 70, 68)
    vis[is_building & ~is_sidewalk_explicit & ~is_road] = (30, 30, 34)
    vis[is_cycle] = (52, 60, 64)
    vis[is_carriageway] = (38, 40, 46)
    vis[is_water] = (20, 72, 92)
    cap = _smoothstep(-0.14, 0.03, depth_raw)
    vis = (vis.astype(np.float32) * (1.0 - 0.28 * cap[..., None])).astype(np.uint8)
    pm = puddle_mix[..., None]
    puddle_col = np.zeros((res, res, 3), dtype=np.float32)
    puddle_col[is_carriageway] = (35, 195, 255)
    puddle_col[is_cycle] = (45, 235, 195)
    puddle_col[is_sidewalk_all] = (125, 190, 255)
    vis = np.clip(vis.astype(np.float32) * (1.0 - pm) + puddle_col * pm, 0, 255).astype(np.uint8)
    drain_vis = _rasterize_points(drains_xy, half, res, radius_px=2)
    vis[drain_vis] = (255, 165, 30)

    Image.fromarray(vis, mode="RGB").save(dbg_path)
    return {"bin": str(bin_path), "json": str(json_path), "debug_png": str(dbg_path), "stats": stats}
