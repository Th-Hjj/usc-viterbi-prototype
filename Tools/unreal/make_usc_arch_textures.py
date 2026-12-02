"""Procedural PBR Texture Generator for USC Viterbi eQuad Architecture (UE 5.9).

Generates seamless, physically calibrated, photo-matched PBR texture sets for
`M_Arch_TexturedPBR` (`Tools/unreal/build_arch_materials.py`):
  - `*_BaseColor.png` : sRGB 8-bit RGB, physically calibrated mid-albedo
  - `*_Normal.png`    : DirectX tangent-space normal map (+X right, +Y down, +Z out)
  - `*_ORM.png`       : Linear 8-bit RGB packed map (R = AO, G = Roughness, B = Metallic)

UE 5.9 UV scaling convention:
  `make_building.py` authors metre-scale UVs (`1.0 UV unit = 1.0 metre`).
  For any tileable texture with physical patch size `tile_size_m`:
      UVTileU = 1.0 / tile_size_m
      UVTileV = 1.0 / tile_size_m
  For non-tiling `0..1` UV decals/medallions (`tile_size_m = None`):
      UVTileU = 1.0, UVTileV = 1.0

Usage (from repository root):
  uv run --with pillow --with numpy python Tools/unreal/make_usc_arch_textures.py
  uv run --with pillow --with numpy python Tools/unreal/make_usc_arch_textures.py --only soldier seal
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
USC_ARCH_DIR = REPO_ROOT / "Art" / "Source" / "materials" / "usc_arch"
BIEGLER_DIR = REPO_ROOT / "Art" / "Source" / "landmarks" / "lm_biegler_hall"


# ---------------------------------------------------------------------------
# Color & Signal Processing Primitives (100% Periodic for Seamless Tiling)
# ---------------------------------------------------------------------------


def hex_to_rgb01(hex_color: str) -> np.ndarray:
    s = hex_color.lstrip("#")
    return np.array([int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)], dtype=np.float32) / 255.0


def smoothstep(edge0: float | np.ndarray, edge1: float | np.ndarray, x: np.ndarray) -> np.ndarray:
    denom = edge1 - edge0
    safe_denom = np.where(np.abs(denom) < 1e-7, 1e-7, denom)
    t = np.clip((x - edge0) / safe_denom, 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def quintic(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def periodic_value_noise(
    h: int,
    w: int,
    fy: int,
    fx: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Mathematically 100% periodic smooth value noise in [0, 1] over an (h, w) torus."""
    grid = rng.random((fy, fx), dtype=np.float32)
    ys = (np.arange(h, dtype=np.float32) + 0.5) * (fy / float(h))
    xs = (np.arange(w, dtype=np.float32) + 0.5) * (fx / float(w))

    y0 = np.floor(ys).astype(np.int32) % fy
    x0 = np.floor(xs).astype(np.int32) % fx
    y1 = (y0 + 1) % fy
    x1 = (x0 + 1) % fx

    ty = quintic(ys - np.floor(ys))[:, None]
    tx = quintic(xs - np.floor(xs))[None, :]

    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]

    top = v00 + (v10 - v00) * tx
    bot = v01 + (v11 - v01) * tx
    return (top + (bot - top) * ty).astype(np.float32)


def periodic_fbm(
    h: int,
    w: int,
    octaves: list[tuple[int, int, float]],
    rng: np.random.Generator,
) -> np.ndarray:
    """Periodic multi-octave fBm normalized to [0, 1]. Each octave is (fy, fx, weight)."""
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for fy, fx, weight in octaves:
        acc += periodic_value_noise(h, w, fy, fx, rng) * weight
        wsum += weight
    return acc / max(1e-7, wsum)


def fft_gaussian_blur(
    arr: np.ndarray,
    sigma_y: float,
    sigma_x: float | None = None,
) -> np.ndarray:
    """Exact anisotropic Gaussian blur with periodic (toroidal) boundary wrap via rfft2."""
    if sigma_x is None:
        sigma_x = sigma_y
    if sigma_y <= 0.0 and sigma_x <= 0.0:
        return arr.copy()
    h, w = arr.shape
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
    kernel = np.exp(-2.0 * (math.pi ** 2) * ((fy * sigma_y) ** 2 + (fx * sigma_x) ** 2))
    spec = np.fft.rfft2(arr.astype(np.float32))
    return np.fft.irfft2(spec * kernel, s=(h, w)).astype(np.float32)


def height_to_normal_dx(
    height: np.ndarray,
    strength: float,
    periodic: bool = True,
) -> np.ndarray:
    """Convert scalar height field to UE5 / DirectX tangent-space normal map [0, 1] RGB.

    DirectX / UE5 tangent-space convention (+X right, +Y down, +Z out):
      - Left bevel of raised brick  (dH/dx > 0) -> faces -X -> Nx < 0 (R < 128)
      - Right bevel of raised brick (dH/dx < 0) -> faces +X -> Nx > 0 (R > 128)
      - Top bevel of raised brick   (dH/dy > 0) -> faces UP (-Y_down) -> Ny < 0 (G < 128)
      - Bottom bevel of raised brick(dH/dy < 0) -> faces DOWN (+Y_down) -> Ny > 0 (G > 128)
    Uses 3x3 Scharr operator for crisp, rotationally isotropic gradients.
    """
    h = height.astype(np.float32)
    if periodic:
        # Periodic roll gives zero boundary seams on tileable textures
        tl = np.roll(np.roll(h, 1, axis=0), 1, axis=1)
        tc = np.roll(h, 1, axis=0)
        tr = np.roll(np.roll(h, 1, axis=0), -1, axis=1)
        ml = np.roll(h, 1, axis=1)
        mr = np.roll(h, -1, axis=1)
        bl = np.roll(np.roll(h, -1, axis=0), 1, axis=1)
        bc = np.roll(h, -1, axis=0)
        br = np.roll(np.roll(h, -1, axis=0), -1, axis=1)
    else:
        p = np.pad(h, 1, mode="edge")
        tl, tc, tr = p[:-2, :-2], p[:-2, 1:-1], p[:-2, 2:]
        ml, mr = p[1:-1, :-2], p[1:-1, 2:]
        bl, bc, br = p[2:, :-2], p[2:, 1:-1], p[2:, 2:]

    # Scharr derivative weights (normalized by 32.0 so gradient is per-pixel height delta)
    gx = ((3.0 * tr + 10.0 * mr + 3.0 * br) - (3.0 * tl + 10.0 * ml + 3.0 * bl)) / 32.0
    gy = ((3.0 * bl + 10.0 * bc + 3.0 * br) - (3.0 * tl + 10.0 * tc + 3.0 * tr)) / 32.0

    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    out = np.empty((h.shape[0], h.shape[1], 3), dtype=np.float32)
    out[..., 0] = nx * 0.5 + 0.5
    out[..., 1] = ny * 0.5 + 0.5
    out[..., 2] = nz * 0.5 + 0.5
    return np.clip(out, 0.0, 1.0)


def save_rgb_png(arr01: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(np.rint(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(path, format="PNG", compress_level=6)


def verify_dx_normal_polarity() -> None:
    """Self-test ensuring DirectX (+X right, +Y down, +Z out) normal polarity."""
    yy, xx = np.mgrid[-32:32, -32:32].astype(np.float32)
    bump = np.clip(1.0 - (xx * xx + yy * yy) / (20.0 ** 2), 0.0, 1.0)
    nmap = height_to_normal_dx(bump, strength=12.0, periodic=False)
    # Center is (32, 32). Check top (20, 32), bottom (44, 32), left (32, 20), right (32, 44).
    assert nmap[20, 32, 1] < 0.45, f"Top bevel G should be < 0.5 in DX, got {nmap[20, 32, 1]:.3f}"
    assert nmap[44, 32, 1] > 0.55, f"Bottom bevel G should be > 0.5 in DX, got {nmap[44, 32, 1]:.3f}"
    assert nmap[32, 20, 0] < 0.45, f"Left bevel R should be < 0.5 in DX, got {nmap[32, 20, 0]:.3f}"
    assert nmap[32, 44, 0] > 0.55, f"Right bevel R should be > 0.5 in DX, got {nmap[32, 44, 0]:.3f}"


def check_seamless_wrap(arr: np.ndarray, label: str) -> tuple[float, float]:
    """Compare mean absolute difference across wrap seam vs adjacent interior rows/cols."""
    h_wrap = float(np.mean(np.abs(arr[:, 0] - arr[:, -1])))
    h_int = float(np.mean(np.abs(arr[:, 1:] - arr[:, :-1])))
    v_wrap = float(np.mean(np.abs(arr[0, :] - arr[-1, :])))
    v_int = float(np.mean(np.abs(arr[1:, :] - arr[:-1, :])))
    # Allow slight variation due to periodic alignment, fail on genuine discontinuity
    assert h_wrap <= max(0.035, h_int * 2.5), f"{label}: horizontal seam detected ({h_wrap:.4f} vs {h_int:.4f})"
    assert v_wrap <= max(0.035, v_int * 2.5), f"{label}: vertical seam detected ({v_wrap:.4f} vs {v_int:.4f})"
    return h_wrap, v_wrap


# ---------------------------------------------------------------------------
# Reusable Architectural Brick PBR Generator
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BrickSpec:
    """Physical and artistic specification for a tileable USC masonry texture set."""

    key: str
    asset_prefix: str
    out_dir: Path
    size: int
    tile_size_m: float
    n_cols: int
    n_rows: int
    stagger_odd_rows: float  # 0.0 for stack bond, 0.5 for running bond
    mortar_v_mm: float       # vertical head joint width (mm)
    mortar_h_mm: float       # horizontal bed joint height (mm)
    bevel_mm: float          # chamfer transition width at brick perimeter (mm)
    corner_radius_mm: float  # slight brick corner rounding (mm)
    edge_wobble_mm: float    # subtle organic edge wobble (mm)
    mortar_depth_v: float    # vertical joint recess depth [0..1]
    mortar_depth_h: float    # horizontal joint recess depth [0..1]
    brick_palette_hex: tuple[str, ...]
    brick_palette_weights: tuple[float, ...]
    clinker_hex: str | None  # optional darker kiln-flashed accent brick color
    clinker_prob: float
    brick_luma_jitter: float
    brick_chroma_jitter: float
    mortar_hex: str
    mortar_shadow_hex: str
    mortar_grain_amp: float
    clay_grain_amp: float
    comb_scoring_amp: float  # >0 for horizontal wire-combed Roman/tapestry brick
    brick_tilt_amp: float    # subtle per-brick proudness/tilt variation
    normal_strength: float
    brick_ao_range: tuple[float, float]
    mortar_ao_v: float
    mortar_ao_h: float
    brick_rough_range: tuple[float, float]
    mortar_rough_range: tuple[float, float]
    seed: int


def generate_brick_pbr(spec: BrickSpec) -> dict[str, object]:
    """Generate BaseColor, DirectX Normal, and linear ORM PNGs for a brick masonry spec."""
    rng = np.random.default_rng(spec.seed)
    n = spec.size
    tile_mm = spec.tile_size_m * 1000.0
    cell_w_mm = tile_mm / spec.n_cols
    cell_h_mm = tile_mm / spec.n_rows

    if spec.stagger_odd_rows != 0.0 and (spec.n_rows % 2 != 0):
        raise ValueError(f"{spec.key}: n_rows ({spec.n_rows}) must be even for staggered seamless tiling")

    # Normalized pixel centers in [0, 1)
    u = (np.arange(n, dtype=np.float32) + 0.5) / float(n)
    v = (np.arange(n, dtype=np.float32) + 0.5) / float(n)

    # Subtle periodic edge wobble field (in mm) applied to coordinates before SDF
    wobble_u_mm = (
        periodic_fbm(n, n, [(32, 32, 0.55), (64, 64, 0.30), (128, 128, 0.15)], rng) - 0.5
    ) * (2.0 * spec.edge_wobble_mm)
    wobble_v_mm = (
        periodic_fbm(n, n, [(32, 32, 0.55), (64, 64, 0.30), (128, 128, 0.15)], rng) - 0.5
    ) * (2.0 * spec.edge_wobble_mm)

    # Periodic cell indices & local coordinates
    v_grid = (v[:, None] * spec.n_rows + wobble_v_mm / cell_h_mm) % spec.n_rows
    row_idx = np.floor(v_grid).astype(np.int32) % spec.n_rows
    lv = v_grid - np.floor(v_grid)  # [0, 1)

    row_shift = (row_idx & 1).astype(np.float32) * spec.stagger_odd_rows
    u_grid = (u[None, :] * spec.n_cols + row_shift + wobble_u_mm / cell_w_mm) % spec.n_cols
    col_idx = np.floor(u_grid).astype(np.int32) % spec.n_cols
    lu = u_grid - np.floor(u_grid)  # [0, 1)

    # Signed distance to brick rectangle in physical millimetres (positive inside brick)
    half_brick_w = 0.5 * (cell_w_mm - spec.mortar_v_mm)
    half_brick_h = 0.5 * (cell_h_mm - spec.mortar_h_mm)
    dx_mm = np.abs(lu - 0.5) * cell_w_mm - (half_brick_w - spec.corner_radius_mm)
    dy_mm = np.abs(lv - 0.5) * cell_h_mm - (half_brick_h - spec.corner_radius_mm)

    # Exact rounded-box SDF (negative inside brick, positive in mortar)
    out_dist = np.sqrt(np.maximum(dx_mm, 0.0) ** 2 + np.maximum(dy_mm, 0.0) ** 2)
    in_dist = np.minimum(np.maximum(dx_mm, dy_mm), 0.0)
    sdf_mm = out_dist + in_dist - spec.corner_radius_mm  # <=0 inside brick, >0 inside mortar

    # Brick face mask (1.0 on flat brick face, 0.0 inside mortar)
    brick_core = smoothstep(spec.bevel_mm * 0.45, -spec.bevel_mm * 0.85, sdf_mm)
    # Crisp edge mask for albedo transition (slightly narrower than height bevel)
    albedo_brick_mask = smoothstep(spec.bevel_mm * 0.15, -spec.bevel_mm * 0.45, sdf_mm)

    # Separate horizontal vs vertical joint dominance for raked Roman bed joints
    dist_to_v_joint = np.minimum(lu, 1.0 - lu) * cell_w_mm
    dist_to_h_joint = np.minimum(lv, 1.0 - lv) * cell_h_mm
    in_h_joint = smoothstep(spec.mortar_h_mm * 0.72, spec.mortar_h_mm * 0.15, dist_to_h_joint)
    in_v_joint = smoothstep(spec.mortar_v_mm * 0.72, spec.mortar_v_mm * 0.15, dist_to_v_joint)
    # Joint depth at each mortar pixel: horizontal bed joint vs vertical head joint
    joint_depth = np.maximum(in_h_joint * spec.mortar_depth_h, in_v_joint * spec.mortar_depth_v)

    # Concave tooled mortar trough (slightly deeper at exact center of joint)
    mortar_center_h = np.clip(1.0 - dist_to_h_joint / max(1e-4, 0.5 * spec.mortar_h_mm), 0.0, 1.0)
    mortar_center_v = np.clip(1.0 - dist_to_v_joint / max(1e-4, 0.5 * spec.mortar_v_mm), 0.0, 1.0)
    concave_dip = 0.10 * np.maximum(mortar_center_h ** 1.6, mortar_center_v ** 1.6)

    # ------------------------------------------------------------------
    # Per-brick deterministic kiln properties (independent per brick cell!)
    # ------------------------------------------------------------------
    n_cells_y, n_cells_x = spec.n_rows, spec.n_cols
    palette = np.stack([hex_to_rgb01(c) for c in spec.brick_palette_hex], axis=0)
    weights = np.array(spec.brick_palette_weights, dtype=np.float64)
    weights /= weights.sum()

    pal_pick = rng.choice(len(palette), size=(n_cells_y, n_cells_x), p=weights)
    cell_rgb = palette[pal_pick].copy()  # (n_rows, n_cols, 3)

    # Optional kiln-flashed darker clinker bricks (authentic for 1940 Roman tapestry brick)
    if spec.clinker_hex and spec.clinker_prob > 0.0:
        clinker_col = hex_to_rgb01(spec.clinker_hex)
        clinker_mask = rng.random((n_cells_y, n_cells_x)) < spec.clinker_prob
        blend = rng.uniform(0.65, 1.0, size=(n_cells_y, n_cells_x, 1)).astype(np.float32)
        cell_rgb = np.where(clinker_mask[..., None], cell_rgb * (1.0 - blend) + clinker_col * blend, cell_rgb)

    # Gentle kiln firing luma & warm-cool chroma jitter per brick
    luma_shift = rng.normal(0.0, spec.brick_luma_jitter, size=(n_cells_y, n_cells_x, 1)).astype(np.float32)
    luma_shift = np.clip(luma_shift, -spec.brick_luma_jitter * 2.1, spec.brick_luma_jitter * 2.1)
    chroma_shift = rng.normal(0.0, spec.brick_chroma_jitter, size=(n_cells_y, n_cells_x, 3)).astype(np.float32)
    chroma_shift = np.clip(chroma_shift, -spec.brick_chroma_jitter * 2.0, spec.brick_chroma_jitter * 2.0)
    cell_rgb = np.clip(cell_rgb * (1.0 + luma_shift) + chroma_shift, 0.04, 0.92)

    # Per-brick proudness, subtle plane tilt, roughness offset, and independent noise UV offsets
    cell_height = rng.uniform(-spec.brick_tilt_amp, spec.brick_tilt_amp, size=(n_cells_y, n_cells_x)).astype(np.float32)
    cell_slope_u = rng.uniform(-spec.brick_tilt_amp * 0.9, spec.brick_tilt_amp * 0.9, size=(n_cells_y, n_cells_x)).astype(np.float32)
    cell_slope_v = rng.uniform(-spec.brick_tilt_amp * 0.9, spec.brick_tilt_amp * 0.9, size=(n_cells_y, n_cells_x)).astype(np.float32)
    cell_rough = rng.uniform(spec.brick_rough_range[0], spec.brick_rough_range[1], size=(n_cells_y, n_cells_x)).astype(np.float32)
    cell_off_y = rng.integers(0, n, size=(n_cells_y, n_cells_x), dtype=np.int32)
    cell_off_x = rng.integers(0, n, size=(n_cells_y, n_cells_x), dtype=np.int32)

    # Broadcast per-cell attributes to full image
    brick_base_rgb = cell_rgb[row_idx, col_idx]  # (n, n, 3)
    brick_proud = cell_height[row_idx, col_idx]
    brick_tilt = cell_slope_u[row_idx, col_idx] * (lu - 0.5) + cell_slope_v[row_idx, col_idx] * (lv - 0.5)
    brick_base_rough = cell_rough[row_idx, col_idx]

    # ------------------------------------------------------------------
    # Independent Per-Brick Clay Micro-Texture & Kiln Mottling
    # ------------------------------------------------------------------
    # Base periodic clay texture pools, indexed with per-brick random periodic shift
    # so adjacent bricks NEVER share continuous grain across a mortar joint!
    clay_mottle_pool = periodic_fbm(
        n, n, [(16, 16, 0.45), (32, 32, 0.35), (64, 64, 0.20)], rng
    )
    clay_fine_pool = periodic_fbm(
        n, n, [(64, 64, 0.30), (128, 128, 0.35), (256, 256, 0.22), (512, 512, 0.13)], rng
    )
    # Fine sandy clay pitting (sharp small pits, periodic)
    pit_raw = periodic_value_noise(n, n, 256, 256, rng) * 0.6 + periodic_value_noise(n, n, 512, 512, rng) * 0.4
    clay_pits_pool = smoothstep(0.24, 0.08, pit_raw)

    yy_idx = (np.arange(n, dtype=np.int32)[:, None] + cell_off_y[row_idx, col_idx]) & (n - 1)
    xx_idx = (np.arange(n, dtype=np.int32)[None, :] + cell_off_x[row_idx, col_idx]) & (n - 1)

    brick_mottle = clay_mottle_pool[yy_idx, xx_idx]
    brick_fine = clay_fine_pool[yy_idx, xx_idx]
    brick_pits = clay_pits_pool[yy_idx, xx_idx]

    # Subtle kiln edge firing blush (slight edge darkening/warming on each brick)
    edge_proximity = smoothstep(-spec.bevel_mm * 0.4, -min(cell_w_mm, cell_h_mm) * 0.28, sdf_mm)
    kiln_edge_tint = 1.0 - 0.035 * (1.0 - edge_proximity)

    # Optional horizontal wire-combed tapestry scoring (1940 Roman brick)
    comb_height = np.zeros((n, n), dtype=np.float32)
    comb_albedo_mod = np.ones((n, n), dtype=np.float32)
    if spec.comb_scoring_amp > 0.0:
        # Crisp fine horizontal wire-cut comb grooves (high vertical freq, coherent along brick length)
        comb_raw = (
            periodic_value_noise(n, n, 1024, 16, rng) * 0.45
            + periodic_value_noise(n, n, 512, 8, rng) * 0.35
            + periodic_value_noise(n, n, 256, 32, rng) * 0.20
        )
        comb_shifted = comb_raw[yy_idx, xx_idx]
        comb_ridges = (comb_shifted - 0.5) * 2.0
        # Fine micro-grit along the combed ridges (avoids blotchy spots!)
        micro_grit = periodic_value_noise(n, n, 512, 256, rng)[yy_idx, xx_idx] - 0.5
        comb_height = (comb_ridges * 0.80 + micro_grit * 0.30) * spec.comb_scoring_amp
        comb_albedo_mod = 1.0 + comb_ridges * (0.055 * spec.comb_scoring_amp / 0.12) + micro_grit * 0.04

    # Very subtle continuous low-frequency macro wall weathering (2.5% amplitude, 100% periodic)
    wall_macro = periodic_fbm(n, n, [(2, 2, 0.45), (4, 4, 0.35), (8, 8, 0.20)], rng)
    wall_macro_mod = 1.0 + (wall_macro - 0.5) * 0.045

    # Assemble Brick Albedo
    brick_mod = (
        (1.0 + (brick_mottle - 0.5) * 0.095 + (brick_fine - 0.5) * 0.055)
        * kiln_edge_tint
        * comb_albedo_mod
        * wall_macro_mod
        * (1.0 - brick_pits * 0.07)
    )
    brick_albedo = brick_base_rgb * brick_mod[..., None]

    # ------------------------------------------------------------------
    # Sandy Cement Mortar Albedo & Grain
    # ------------------------------------------------------------------
    mortar_base = hex_to_rgb01(spec.mortar_hex)
    mortar_dark = hex_to_rgb01(spec.mortar_shadow_hex)
    mortar_sand = periodic_fbm(
        n, n, [(64, 64, 0.25), (128, 128, 0.30), (256, 256, 0.25), (512, 512, 0.20)], rng
    )
    # Subtle depth shading inside deeply raked joints (stronger for Roman horizontal bed joints)
    raked_shade = np.clip((joint_depth - 0.55) / 0.45, 0.0, 1.0)
    mortar_col = (
        mortar_base[None, None, :] * (1.0 - 0.54 * raked_shade[..., None])
        + mortar_dark[None, None, :] * (0.54 * raked_shade[..., None])
    )
    mortar_col *= (1.0 + (mortar_sand - 0.5) * 0.11)[..., None] * wall_macro_mod[..., None]

    # Subtle brick-mortar crease transition
    crease_band = np.exp(-((sdf_mm / max(0.8, spec.bevel_mm * 0.7)) ** 2))
    base_color = mortar_col * (1.0 - albedo_brick_mask[..., None]) + brick_albedo * albedo_brick_mask[..., None]
    # Gentle warm mortar dust right at brick edge (subtle realism, keeps mortar bright & crisp!)
    base_color *= (1.0 - 0.055 * crease_band[..., None])
    base_color = np.clip(base_color, 0.02, 0.96)

    # ------------------------------------------------------------------
    # Unified Physical Height Field -> DirectX Normal Map
    # ------------------------------------------------------------------
    mortar_base_height = (1.0 - joint_depth) - concave_dip + (mortar_sand - 0.5) * spec.mortar_grain_amp
    brick_face_height = (
        1.0
        + brick_proud
        + brick_tilt
        + (brick_mottle - 0.5) * (spec.clay_grain_amp * 0.55)
        + (brick_fine - 0.5) * spec.clay_grain_amp
        - brick_pits * (spec.clay_grain_amp * 0.65)
        + comb_height
    )
    # Softly blend bevel transition so normals have a crisp, clean architectural shoulder
    height = mortar_base_height * (1.0 - brick_core) + brick_face_height * brick_core
    # Micro periodic anti-alias blur (0.55 px) prevents single-pixel normal aliasing at distance
    height_smooth = fft_gaussian_blur(height, sigma_y=0.55, sigma_x=0.55)
    normal_dx = height_to_normal_dx(height_smooth, strength=spec.normal_strength, periodic=True)

    # ------------------------------------------------------------------
    # ORM Map (Linear: R=Ambient Occlusion, G=Roughness, B=Metallic=0)
    # ------------------------------------------------------------------
    # Ambient Occlusion: bright on brick face (~242-255), darker in recessed mortar (~150-190)
    mortar_ao_target = np.where(
        in_h_joint >= in_v_joint,
        spec.mortar_ao_h,
        spec.mortar_ao_v,
    )
    # Slightly darker right inside the recessed wall-edge crease where brick overhangs mortar
    mortar_ao = mortar_ao_target - 0.045 * crease_band + (mortar_sand - 0.5) * 0.03
    brick_ao = (
        spec.brick_ao_range[1]
        - (1.0 - edge_proximity) * (spec.brick_ao_range[1] - spec.brick_ao_range[0]) * 0.45
        - brick_pits * 0.045
        - np.maximum(0.0, -comb_height) * 0.45
    )
    ao = mortar_ao * (1.0 - brick_core) + brick_ao * brick_core
    ao = np.clip(fft_gaussian_blur(ao, sigma_y=1.2, sigma_x=1.2), 0.45, 1.0)

    # Roughness: matte mortar (0.88-0.94), fired terracotta clay (0.68-0.82)
    mortar_rough = (
        0.5 * (spec.mortar_rough_range[0] + spec.mortar_rough_range[1])
        + (mortar_sand - 0.5) * (spec.mortar_rough_range[1] - spec.mortar_rough_range[0])
    )
    brick_rough = (
        brick_base_rough
        + (brick_fine - 0.5) * 0.06
        + brick_pits * 0.05
        + np.maximum(0.0, -comb_height) * 0.35
    )
    roughness = mortar_rough * (1.0 - albedo_brick_mask) + brick_rough * albedo_brick_mask
    roughness = np.clip(roughness, 0.55, 0.97)

    metallic = np.zeros((n, n), dtype=np.float32)
    orm = np.stack([ao, roughness, metallic], axis=-1)

    # Seamlessness verification across all three PBR maps
    bc_seam = check_seamless_wrap(base_color, f"{spec.asset_prefix}_BaseColor")
    nm_seam = check_seamless_wrap(normal_dx, f"{spec.asset_prefix}_Normal")
    orm_seam = check_seamless_wrap(orm, f"{spec.asset_prefix}_ORM")

    out_bc = spec.out_dir / f"{spec.asset_prefix}_BaseColor.png"
    out_nm = spec.out_dir / f"{spec.asset_prefix}_Normal.png"
    out_orm = spec.out_dir / f"{spec.asset_prefix}_ORM.png"
    save_rgb_png(base_color, out_bc)
    save_rgb_png(normal_dx, out_nm)
    save_rgb_png(orm, out_orm)

    return {
        "key": spec.key,
        "files": [out_bc, out_nm, out_orm],
        "size": (n, n),
        "tile_size_m": spec.tile_size_m,
        "uv_tile": 1.0 / spec.tile_size_m,
        "grid": f"{spec.n_cols} cols x {spec.n_rows} rows",
        "mean_albedo_rgb": tuple(int(round(x * 255)) for x in base_color.mean(axis=(0, 1))),
        "mean_orm_u8": tuple(int(round(x * 255)) for x in orm.mean(axis=(0, 1))),
        "seam_max_diff": round(max(*bc_seam, *nm_seam, *orm_seam), 5),
    }


# ---------------------------------------------------------------------------
# High-Craft Embossed Cast-Bronze USC Seal Medallion (Non-Tiling 0..1 UV)
# ---------------------------------------------------------------------------


def _find_serif_font(size_px: int) -> ImageFont.FreeTypeFont:
    """Locate an authentic classical serif Bold font on Windows (Palatino / Garamond / Georgia)."""
    candidates = [
        Path(r"C:\Windows\Fonts\palab.ttf"),     # Palatino Linotype Bold (crisp classical engraved serif)
        Path(r"C:\Windows\Fonts\GARABD.TTF"),    # Garamond Bold
        Path(r"C:\Windows\Fonts\georgiab.ttf"),  # Georgia Bold
        Path(r"C:\Windows\Fonts\timesbd.ttf"),   # Times New Roman Bold
        Path(r"C:\Windows\Fonts\constanb.ttf"),  # Constantia Bold
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size_px)
    return ImageFont.load_default()


def _draw_arc_text(
    canvas: Image.Image,
    text: str,
    center: tuple[float, float],
    radius: float,
    start_deg: float,
    end_deg: float,
    font: ImageFont.FreeTypeFont,
    bottom_arc: bool = False,
    fill: int = 255,
) -> None:
    """Render crisp rotated serif characters along a circular arc (0 deg = 12 o'clock, CW positive)."""
    cx, cy = center
    # Measure character widths for proportional angular spacing
    widths = []
    for ch in text:
        bbox = font.getbbox(ch)
        w = max(8, (bbox[2] - bbox[0])) if ch != " " else int(font.size * 0.42)
        widths.append(w)
    tracking = font.size * 0.14
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    arc_span = end_deg - start_deg

    # Accumulate glyph centers along arc
    cursor = 0.0
    pad = int(font.size * 1.8)
    for ch, gw in zip(text, widths):
        ch_center = cursor + 0.5 * gw
        cursor += gw + tracking
        if ch == " ":
            continue
        frac = ch_center / max(1.0, total_w)
        angle_deg = start_deg + frac * arc_span
        angle_rad = math.radians(angle_deg)

        # Position on circle (0 deg = top: x = cx + r*sin(a), y = cy - r*cos(a))
        px = cx + radius * math.sin(angle_rad)
        py = cy - radius * math.cos(angle_rad)

        # Render glyph centered in temporary supersampled patch
        glyph_img = Image.new("L", (pad, pad), 0)
        gdraw = ImageDraw.Draw(glyph_img)
        gdraw.text((pad / 2.0, pad / 2.0), ch, font=font, fill=fill, anchor="mm")

        # Rotate glyph tangent to circle (PIL rotate is CCW positive)
        rot_deg = (180.0 - angle_deg) if bottom_arc else (-angle_deg)
        rotated = glyph_img.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=False)

        # Composite maximum so overlapping bounding boxes never erase adjacent glyphs
        x0 = int(round(px - pad / 2.0))
        y0 = int(round(py - pad / 2.0))
        region = canvas.crop((x0, y0, x0 + pad, y0 + pad))
        blended = Image.fromarray(np.maximum(np.asarray(region), np.asarray(rotated)), mode="L")
        canvas.paste(blended, (x0, y0))


def _shield_polygon(cx: float, cy: float, half_w: float, top_y: float, bot_y: float) -> list[tuple[float, float]]:
    """Build classical USC pointed heater shield contour with graceful concave top crest."""
    pts: list[tuple[float, float]] = []
    # Top arch: slight double-ogee crest peaking subtly at center (matches real USC shield!)
    n_top = 40
    for i in range(n_top + 1):
        t = -1.0 + 2.0 * (i / n_top)  # -1 .. +1
        x = cx + t * half_w
        # Slight dip near +/-0.55 and graceful peak at center (0) and corners (+/-1)
        crest = -0.048 * half_w * math.cos(t * math.pi) - 0.032 * half_w * math.cos(t * 2.0 * math.pi)
        y = top_y + crest
        pts.append((x, y))

    # Right side descending smoothly to bottom point
    side_h = bot_y - top_y
    n_side = 48
    for i in range(1, n_side + 1):
        s = i / n_side  # 0 (top-right) -> 1 (bottom tip)
        if s < 0.34:
            # Upper third: nearly vertical with very slight outward fullness
            u = s / 0.34
            x = cx + half_w * (1.0 - 0.025 * (u ** 2))
            y = top_y + s * side_h
        else:
            # Lower two-thirds: graceful heraldic ogive curve to bottom apex
            u = (s - 0.34) / 0.66
            x = cx + half_w * 0.975 * (1.0 - (u ** 1.72))
            y = top_y + s * side_h
        pts.append((x, y))

    # Left side ascending symmetrically back to top-left
    for i in range(n_side - 1, 0, -1):
        s = i / n_side
        if s < 0.34:
            u = s / 0.34
            x = cx - half_w * (1.0 - 0.025 * (u ** 2))
            y = top_y + s * side_h
        else:
            u = (s - 0.34) / 0.66
            x = cx - half_w * 0.975 * (1.0 - (u ** 1.72))
            y = top_y + s * side_h
        pts.append((x, y))

    return pts


def _draw_classical_torch(
    draw_flat: ImageDraw.ImageDraw,
    draw_dome: ImageDraw.ImageDraw,
    tx: float,
    top_y: float,
    bot_y: float,
    scale: float,
) -> None:
    """Draw a sculpted classical Trojan torch (tapered fluted handle, brazier cup, multi-tongue flame)."""
    h = bot_y - top_y
    flame_h = h * 0.30
    cup_y = top_y + flame_h
    shaft_bot = bot_y

    # 1. Sculpted classical flame (central main tongue + two subtle side licks)
    flame_w = 24.0 * scale
    flame_pts = []
    for i in range(25):
        t = i / 24.0  # 0 (bottom-left of flame) -> 1 (tip)
        y = cup_y - t * flame_h
        # Teardrop flame with gentle organic S-wave
        sway = math.sin(t * math.pi * 1.5) * 3.5 * scale * (1.0 - t * 0.3)
        half = flame_w * (math.sin(t * math.pi) ** 0.72) * (1.0 - 0.32 * t)
        flame_pts.append((tx - half + sway, y))
    for i in range(24, -1, -1):
        t = i / 24.0
        y = cup_y - t * flame_h
        sway = math.sin(t * math.pi * 1.5) * 3.5 * scale * (1.0 - t * 0.3)
        half = flame_w * (math.sin(t * math.pi) ** 0.72) * (1.0 - 0.32 * t)
        flame_pts.append((tx + half + sway, y))
    draw_flat.polygon(flame_pts, fill=245)
    # Inner flame core slightly taller in dome height
    inner_pts = [(tx + (x - tx) * 0.55, cup_y + (y - cup_y) * 0.78) for x, y in flame_pts]
    draw_dome.polygon(inner_pts, fill=255)

    # Flanking flame tongues
    for side in (-1.0, 1.0):
        lick = [
            (tx + side * 6.0 * scale, cup_y + 2.0 * scale),
            (tx + side * 24.0 * scale, cup_y - flame_h * 0.35),
            (tx + side * 21.0 * scale, cup_y - flame_h * 0.68),
            (tx + side * 10.0 * scale, cup_y - flame_h * 0.42),
        ]
        draw_flat.polygon(lick, fill=225)

    # 2. Flared classical brazier cup & collar rings
    cup_top_w = 27.0 * scale
    cup_bot_w = 13.5 * scale
    cup_h = h * 0.11
    cup_poly = [
        (tx - cup_top_w, cup_y),
        (tx + cup_top_w, cup_y),
        (tx + cup_top_w * 0.85, cup_y + cup_h * 0.45),
        (tx + cup_bot_w, cup_y + cup_h),
        (tx - cup_bot_w, cup_y + cup_h),
        (tx - cup_top_w * 0.85, cup_y + cup_h * 0.45),
    ]
    draw_flat.polygon(cup_poly, fill=250)
    draw_dome.rounded_rectangle(
        (tx - cup_top_w * 1.04, cup_y - 3.5 * scale, tx + cup_top_w * 1.04, cup_y + 5.0 * scale),
        radius=4.0 * scale,
        fill=255,
    )

    # 3. Tapering fluted torch shaft
    shaft_top = cup_y + cup_h
    shaft_top_w = 12.5 * scale
    shaft_bot_w = 6.2 * scale
    shaft_poly = [
        (tx - shaft_top_w, shaft_top),
        (tx + shaft_top_w, shaft_top),
        (tx + shaft_bot_w, shaft_bot - 12.0 * scale),
        (tx, shaft_bot),
        (tx - shaft_bot_w, shaft_bot - 12.0 * scale),
    ]
    draw_flat.polygon(shaft_poly, fill=238)
    # Raised center flute highlight on shaft
    flute_poly = [
        (tx - shaft_top_w * 0.35, shaft_top + 4.0 * scale),
        (tx + shaft_top_w * 0.35, shaft_top + 4.0 * scale),
        (tx + shaft_bot_w * 0.35, shaft_bot - 15.0 * scale),
        (tx - shaft_bot_w * 0.35, shaft_bot - 15.0 * scale),
    ]
    draw_dome.polygon(flute_poly, fill=248)

    # Decorative collar rings along shaft
    for frac, rw in ((0.06, 16.5), (0.38, 13.5), (0.72, 10.5)):
        ry = shaft_top + (shaft_bot - shaft_top) * frac
        draw_dome.rounded_rectangle(
            (tx - rw * scale, ry - 4.0 * scale, tx + rw * scale, ry + 4.0 * scale),
            radius=3.5 * scale,
            fill=255,
        )


def _draw_laurel_sprig(
    draw_flat: ImageDraw.ImageDraw,
    draw_dome: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    side: float,
) -> None:
    """Draw stylized California poppy / laurel sprig gracefully flanking the shield."""
    # Curved stem rising cleanly above the banner scroll ends along each shield flank
    stem_pts = []
    n_pts = 28
    for i in range(n_pts):
        t = i / (n_pts - 1)  # 0 (above banner end) -> 1 (blossom)
        ang = math.radians(114.0 - t * 44.0) * side
        r = radius * (0.555 - 0.035 * t + 0.025 * math.sin(t * math.pi))
        sx = cx + r * math.sin(ang)
        sy = cy - r * math.cos(ang)
        stem_pts.append((sx, sy))
    draw_flat.line(stem_pts, fill=228, width=9)
    draw_dome.line(stem_pts, fill=244, width=4)

    # Pairs of sculpted botanical laurel leaves along stem
    for idx in (4, 10, 16, 21):
        sx, sy = stem_pts[idx]
        nx, ny = stem_pts[min(n_pts - 1, idx + 2)]
        tang = math.atan2(ny - sy, nx - sx)
        for leaf_side in (-1.0, 1.0):
            lang = tang + leaf_side * 0.58
            leaf_len = 56.0 if idx < 18 else 46.0
            leaf_w = 18.0 if idx < 18 else 15.0
            tip_x = sx + math.cos(lang) * leaf_len
            tip_y = sy + math.sin(lang) * leaf_len
            perp_x = -math.sin(lang) * leaf_w
            perp_y = math.cos(lang) * leaf_w
            mid_x = sx + math.cos(lang) * (leaf_len * 0.46)
            mid_y = sy + math.sin(lang) * (leaf_len * 0.46)
            leaf_poly = [
                (sx, sy),
                (mid_x + perp_x, mid_y + perp_y),
                (tip_x, tip_y),
                (mid_x - perp_x, mid_y - perp_y),
            ]
            draw_flat.polygon(leaf_poly, fill=236)
            draw_dome.line([(sx, sy), (tip_x, tip_y)], fill=252, width=4)

    # Symmetric sculpted 5-petal California poppy rosette at top of sprig
    bx, by = stem_pts[-1]
    bx -= side * 4.0
    by -= 22.0
    for k in range(5):
        pang = math.radians(-90.0 + k * 72.0)
        px = bx + math.cos(pang) * 23.0
        py = by + math.sin(pang) * 23.0
        draw_flat.ellipse((px - 21, py - 21, px + 21, py + 21), fill=244)
        draw_dome.ellipse((px - 11, py - 11, px + 11, py + 11), fill=252)
    # Sculpted dark ring & raised center stamen button inside blossom
    draw_flat.ellipse((bx - 16, by - 16, bx + 16, by + 16), fill=40)
    draw_flat.ellipse((bx - 10, by - 10, bx + 10, by + 10), fill=252)
    draw_dome.ellipse((bx - 9, by - 9, bx + 9, by + 9), fill=255)


def _draw_star(
    draw_flat: ImageDraw.ImageDraw,
    draw_dome: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r_outer: float,
    r_inner: float,
) -> None:
    """Draw a crisp sculpted 5-pointed classical heraldic star."""
    pts = []
    pts_inner = []
    for k in range(10):
        ang = math.radians(-90.0 + k * 36.0)
        rr = r_outer if (k % 2 == 0) else r_inner
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
        pts_inner.append((cx + math.cos(ang) * rr * 0.55, cy + math.sin(ang) * rr * 0.55))
    draw_flat.polygon(pts, fill=248)
    draw_dome.polygon(pts_inner, fill=255)


def generate_usc_seal_pbr(out_dir: Path, final_size: int = 1024, seed: int = 1880) -> dict[str, object]:
    """Generate 1024x1024 embossed cast-bronze USC Seal medallion PBR set (supersampled at 2048)."""
    rng = np.random.default_rng(seed)
    ss = final_size * 2  # 2048x2048 supersampling for razor-sharp serif engraving & bevels
    cx = cy = ss * 0.5
    rad = ss * 0.482  # Outer radius (~987 px inside 2048)

    yy, xx = np.mgrid[0:ss, 0:ss].astype(np.float32)
    dx = (xx - cx) / rad
    dy = (yy - cy) / rad
    r = np.sqrt(dx * dx + dy * dy)
    theta = np.arctan2(dx, -dy)  # 0 at 12 o'clock, +CW

    # ------------------------------------------------------------------
    # 1. Sculpted Concentric Bronze Rings (Analytic Smooth Profiles)
    # ------------------------------------------------------------------
    # Base plaque elevation (outer dark collar keeps UV rim clean outside medallion)
    ring_height = np.full((ss, ss), 0.10, dtype=np.float32)
    ring_metal_mask = np.zeros((ss, ss), dtype=np.float32)

    # Outer raised sculpted bezel (r = 0.905 .. 0.995)
    outer_rim = np.clip(1.0 - ((r - 0.950) / 0.048) ** 2, 0.0, 1.0)
    outer_rim_h = (outer_rim ** 0.55) * 0.82
    outer_rim_m = smoothstep(0.900, 0.916, r) * smoothstep(1.002, 0.986, r)

    # Fine inner step bead inside outer bezel (r = 0.878 .. 0.900)
    outer_bead = np.clip(1.0 - ((r - 0.889) / 0.013) ** 2, 0.0, 1.0) ** 0.65 * 0.55
    outer_bead_m = smoothstep(0.875, 0.883, r) * smoothstep(0.903, 0.895, r)

    # Sculpted inner concentric bronze ring separating inscription ring & central crest (r = 0.692 .. 0.734)
    inner_rim = np.clip(1.0 - ((r - 0.713) / 0.022) ** 2, 0.0, 1.0) ** 0.55 * 0.78
    inner_rim_m = smoothstep(0.689, 0.700, r) * smoothstep(0.737, 0.726, r)

    # Delicate fine inner fillet ring just inside inner rim (r = 0.666 .. 0.680)
    inner_fillet = np.clip(1.0 - ((r - 0.673) / 0.0085) ** 2, 0.0, 1.0) ** 0.65 * 0.48
    inner_fillet_m = smoothstep(0.664, 0.669, r) * smoothstep(0.682, 0.677, r)

    # Recessed dark bronze fields: outer text ring (0.734..0.878) and central medallion field (<0.666)
    in_plaque = smoothstep(1.015, 0.992, r)
    ring_height = np.where(r <= 1.0, 0.14, 0.06).astype(np.float32)
    ring_height = np.maximum(ring_height, 0.14 + outer_rim_h)
    ring_height = np.maximum(ring_height, 0.14 + outer_bead)
    ring_height = np.maximum(ring_height, 0.14 + inner_rim)
    ring_height = np.maximum(ring_height, 0.14 + inner_fillet)

    ring_metal_mask = np.maximum.reduce([outer_rim_m, outer_bead_m, inner_rim_m, inner_fillet_m])

    # ------------------------------------------------------------------
    # 2. Vector Relief Layer (Pillow Supersampled 2048x2048)
    # ------------------------------------------------------------------
    relief_flat_img = Image.new("L", (ss, ss), 0)
    relief_dome_img = Image.new("L", (ss, ss), 0)
    d_flat = ImageDraw.Draw(relief_flat_img)
    d_dome = ImageDraw.Draw(relief_dome_img)

    # A. Perimeter serif inscription in recessed dark ring (r ~ 0.806)
    font_ring = _find_serif_font(size_px=112)
    font_year = _find_serif_font(size_px=106)
    text_r = rad * 0.806
    _draw_arc_text(
        relief_flat_img,
        "UNIVERSITY OF SOUTHERN CALIFORNIA",
        center=(cx, cy),
        radius=text_r,
        start_deg=-130.0,
        end_deg=130.0,
        font=font_ring,
        bottom_arc=False,
        fill=248,
    )
    # Upright year at 6 o'clock in perimeter ring (tight cohesive spacing)
    _draw_arc_text(
        relief_flat_img,
        "1880",
        center=(cx, cy),
        radius=text_r,
        start_deg=196.0,
        end_deg=164.0,
        font=font_year,
        bottom_arc=True,
        fill=248,
    )
    # Sculpted circular bronze separator rosettes at ~4:50 and ~7:10
    for dot_deg in (146.0, -146.0):
        ang = math.radians(dot_deg)
        px = cx + text_r * math.sin(ang)
        py = cy - text_r * math.cos(ang)
        d_flat.ellipse((px - 17, py - 17, px + 17, py + 17), fill=248)
        d_dome.ellipse((px - 10, py - 10, px + 10, py + 10), fill=255)

    # B. Flanking botanical laurel/poppy sprigs inside central field
    _draw_laurel_sprig(d_flat, d_dome, cx, cy, rad, side=-1.0)
    _draw_laurel_sprig(d_flat, d_dome, cx, cy, rad, side=+1.0)

    # C. Central Sculpted USC Heater Shield
    sh_half_w = rad * 0.360
    sh_top_y = cy - rad * 0.435
    sh_bot_y = cy + rad * 0.390
    shield_outer = _shield_polygon(cx, cy, sh_half_w, sh_top_y, sh_bot_y)
    shield_inner = _shield_polygon(cx, cy, sh_half_w - 28.0, sh_top_y + 26.0, sh_bot_y - 30.0)

    # Create shield interior clip mask so rays & waves clip razor-cleanly inside shield border!
    shield_clip = Image.new("L", (ss, ss), 0)
    ImageDraw.Draw(shield_clip).polygon(shield_inner, fill=255)
    shield_clip_arr = np.asarray(shield_clip, dtype=np.float32) / 255.0

    # Clear recessed field inside shield first, then paint crisp shield contents
    shield_layer_flat = Image.new("L", (ss, ss), 0)
    shield_layer_dome = Image.new("L", (ss, ss), 0)
    sd_flat = ImageDraw.Draw(shield_layer_flat)
    sd_dome = ImageDraw.Draw(shield_layer_dome)

    # Horizon line separating rising-sun chief (top ~36%) from 3-torch field (bottom ~64%)
    horizon_y = sh_top_y + (sh_bot_y - sh_top_y) * 0.355

    # Rising sun rays (13 sculpted rays fanning from horizon center upward)
    sun_cx, sun_cy = cx, horizon_y + 10.0
    n_rays = 13
    for k in range(n_rays):
        frac = (k / (n_rays - 1)) * 2.0 - 1.0  # -1 .. +1
        ang = math.radians(-90.0 + frac * 76.0)
        # Alternate slightly wider primary rays and slimmer secondary rays
        half_ang = math.radians(3.4 if k % 2 == 0 else 2.2)
        r_in = 82.0
        r_out = sh_half_w * 1.38
        ray_poly = [
            (sun_cx + math.cos(ang - half_ang * 0.72) * r_in, sun_cy + math.sin(ang - half_ang * 0.72) * r_in),
            (sun_cx + math.cos(ang - half_ang) * r_out, sun_cy + math.sin(ang - half_ang) * r_out),
            (sun_cx + math.cos(ang + half_ang) * r_out, sun_cy + math.sin(ang + half_ang) * r_out),
            (sun_cx + math.cos(ang + half_ang * 0.72) * r_in, sun_cy + math.sin(ang + half_ang * 0.72) * r_in),
        ]
        sd_flat.polygon(ray_poly, fill=232)
        # Raised centerline ridge along each sun ray
        sd_dome.line(
            [(sun_cx + math.cos(ang) * r_in, sun_cy + math.sin(ang) * r_in),
             (sun_cx + math.cos(ang) * r_out, sun_cy + math.sin(ang) * r_out)],
            fill=245,
            width=5,
        )

    # Sculpted Rising Sun half-dome sitting on horizon
    sun_r = 96.0
    sd_flat.pieslice(
        (sun_cx - sun_r, sun_cy - sun_r, sun_cx + sun_r, sun_cy + sun_r),
        start=180,
        end=360,
        fill=245,
    )
    sd_dome.pieslice(
        (sun_cx - sun_r * 0.68, sun_cy - sun_r * 0.68, sun_cx + sun_r * 0.68, sun_cy + sun_r * 0.68),
        start=180,
        end=360,
        fill=255,
    )

    # Dark recess band right below horizon before wavy divider bars
    sd_flat.rectangle((cx - sh_half_w, horizon_y, cx + sh_half_w, sh_bot_y), fill=0)
    sd_dome.rectangle((cx - sh_half_w, horizon_y, cx + sh_half_w, sh_bot_y), fill=0)

    # Three classical wavy horizontal bands dividing the chief from the torches
    for band_idx in range(3):
        by = horizon_y + 12.0 + band_idx * 22.0
        wave_pts = []
        for i in range(65):
            t = i / 64.0
            wx = (cx - sh_half_w) + t * (2.0 * sh_half_w)
            wy = by + math.sin(t * math.pi * 6.0) * 6.5
            wave_pts.append((wx, wy))
        sd_flat.line(wave_pts, fill=236, width=10)
        sd_dome.line(wave_pts, fill=248, width=4)

    # Three classical sculpted torches in lower two-thirds of shield!
    torch_top = horizon_y + 84.0
    _draw_classical_torch(sd_flat, sd_dome, tx=cx, top_y=torch_top - 10.0, bot_y=sh_bot_y - 54.0, scale=1.08)
    _draw_classical_torch(sd_flat, sd_dome, tx=cx - sh_half_w * 0.44, top_y=torch_top + 10.0, bot_y=sh_bot_y - 118.0, scale=0.92)
    _draw_classical_torch(sd_flat, sd_dome, tx=cx + sh_half_w * 0.44, top_y=torch_top + 10.0, bot_y=sh_bot_y - 118.0, scale=0.92)

    # Clip shield interior artwork to inner shield mask and merge onto main canvas
    clipped_flat = (np.asarray(shield_layer_flat, dtype=np.float32) * shield_clip_arr).astype(np.uint8)
    clipped_dome = (np.asarray(shield_layer_dome, dtype=np.float32) * shield_clip_arr).astype(np.uint8)
    relief_flat_img = Image.fromarray(np.maximum(np.asarray(relief_flat_img), clipped_flat), mode="L")
    relief_dome_img = Image.fromarray(np.maximum(np.asarray(relief_dome_img), clipped_dome), mode="L")
    d_flat = ImageDraw.Draw(relief_flat_img)
    d_dome = ImageDraw.Draw(relief_dome_img)

    # Raised sculpted heater shield border frame (outer bevel + crisp ridge)
    d_flat.polygon(shield_outer, outline=252, width=28)
    # Fill cleanly between outer and inner shield polygons using an exact border mask
    sh_frame_mask = Image.new("L", (ss, ss), 0)
    sh_fd = ImageDraw.Draw(sh_frame_mask)
    sh_fd.polygon(shield_outer, fill=255)
    sh_fd.polygon(shield_inner, fill=0)
    relief_flat_img = Image.fromarray(np.maximum(np.asarray(relief_flat_img), np.asarray(sh_frame_mask)), mode="L")
    # Raised crown along shield border centerline
    shield_mid = _shield_polygon(cx, cy, sh_half_w - 14.0, sh_top_y + 13.0, sh_bot_y - 15.0)
    d_dome = ImageDraw.Draw(relief_dome_img)
    d_dome.line(shield_mid + [shield_mid[0]], fill=255, width=10)
    d_flat = ImageDraw.Draw(relief_flat_img)

    # Delicate classical 5-pointed heraldic star centered gracefully above shield apex
    _draw_star(d_flat, d_dome, cx=cx, cy=cy - rad * 0.562, r_outer=28.0, r_inner=12.0)

    # D. Sculpted Bottom Ribbon Scroll ("PALMAM QUI MERUIT FERAT")
    # Clean concentric curved ribbon with swallowtail ends so every motto letter is dead-center!
    banner_r_mid = rad * 0.548
    banner_half_h = 44.0
    banner_outer_pts = []
    banner_inner_pts = []
    n_ban = 72
    span_deg = 62.0
    for i in range(n_ban + 1):
        t = -1.0 + 2.0 * (i / n_ban)  # -1 (left) .. +1 (right)
        ang = math.radians(180.0 - t * span_deg)
        r_top = banner_r_mid - banner_half_h
        r_bot = banner_r_mid + banner_half_h
        banner_inner_pts.append((cx + r_top * math.sin(ang), cy - r_top * math.cos(ang)))
        banner_outer_pts.append((cx + r_bot * math.sin(ang), cy - r_bot * math.cos(ang)))

    # Swallowtail end notch points at left (t=-1) and right (t=+1) ribbon tips
    end_notch_l_ang = math.radians(180.0 + (span_deg - 4.5))
    end_notch_r_ang = math.radians(180.0 - (span_deg - 4.5))
    notch_l = (cx + banner_r_mid * math.sin(end_notch_l_ang), cy - banner_r_mid * math.cos(end_notch_l_ang))
    notch_r = (cx + banner_r_mid * math.sin(end_notch_r_ang), cy - banner_r_mid * math.cos(end_notch_r_ang))

    # Draw sculpted ribbon border (dark bronze recessed scroll interior + bright raised bronze borders & text!)
    banner_poly = [notch_l] + banner_inner_pts + [notch_r] + list(reversed(banner_outer_pts))
    banner_mask_img = Image.new("L", (ss, ss), 0)
    ImageDraw.Draw(banner_mask_img).polygon(banner_poly, fill=255)
    banner_mask = np.asarray(banner_mask_img, dtype=np.float32) / 255.0

    # Raised bronze edges of scroll ribbon + swallowtail notched tips
    d_flat.line(banner_inner_pts, fill=248, width=13)
    d_flat.line(banner_outer_pts, fill=248, width=13)
    d_flat.line([banner_inner_pts[0], notch_l, banner_outer_pts[0]], fill=245, width=12)
    d_flat.line([banner_inner_pts[-1], notch_r, banner_outer_pts[-1]], fill=245, width=12)
    d_dome.line(banner_inner_pts, fill=255, width=6)
    d_dome.line(banner_outer_pts, fill=255, width=6)

    # Embossed Latin motto centered dead-on along the concentric ribbon centerline
    font_motto = _find_serif_font(size_px=52)
    _draw_arc_text(
        relief_flat_img,
        "PALMAM QUI MERUIT FERAT",
        center=(cx, cy),
        radius=banner_r_mid,
        start_deg=235.0,
        end_deg=125.0,
        font=font_motto,
        bottom_arc=True,
        fill=248,
    )

    # ------------------------------------------------------------------
    # 3. Sculpted 3D Beveled Cast-Bronze Height Field
    # ------------------------------------------------------------------
    flat_arr = np.asarray(relief_flat_img, dtype=np.float32) / 255.0
    dome_arr = np.asarray(relief_dome_img, dtype=np.float32) / 255.0

    # Multi-scale chamfered bevel (crisp cast-bronze shoulder + smooth rounded top crown!)
    bevel_crisp = fft_gaussian_blur(flat_arr, sigma_y=2.2, sigma_x=2.2)
    bevel_med = fft_gaussian_blur(flat_arr, sigma_y=6.5, sigma_x=6.5)
    dome_soft = fft_gaussian_blur(dome_arr, sigma_y=5.0, sigma_x=5.0)

    # Crisp cast-bronze relief height: sharp climb at edge, softly crowned top
    vector_height = (
        0.50 * smoothstep(0.10, 0.85, bevel_crisp)
        + 0.24 * np.clip(bevel_med * 1.15, 0.0, 1.0)
        + 0.22 * dome_soft
    ) * 0.74

    # Raised banner scroll plateau (slight lift above dark field so motto stands proudly)
    banner_plateau = fft_gaussian_blur(banner_mask, sigma_y=4.0, sigma_x=4.0) * 0.16

    # Cast-bronze surface micro-textures:
    # - Recessed dark patina: fine sand-cast pebble texture
    # - Raised bronze relief: subtle directional/radial brushed cast sheen
    pebble = (
        periodic_value_noise(ss, ss, 256, 256, rng) * 0.50
        + periodic_value_noise(ss, ss, 512, 512, rng) * 0.50
    )
    patina_mottle = periodic_fbm(ss, ss, [(12, 12, 0.45), (28, 28, 0.35), (64, 64, 0.20)], rng)
    # Very subtle cast-bronze surface grain on raised reliefs (no harsh lathe stripes)
    brushed = periodic_value_noise(ss, ss, 192, 192, rng) * 0.75 + (0.5 * np.sin(r * 360.0) + 0.5) * 0.25

    relief_mask = np.clip(np.maximum(ring_metal_mask, smoothstep(0.18, 0.62, bevel_crisp)), 0.0, 1.0)

    height_ss = (
        np.maximum(ring_height, 0.14 + banner_plateau + vector_height)
        + (1.0 - relief_mask) * (pebble - 0.5) * 0.030
        + relief_mask * ((brushed - 0.5) * 0.004 + (patina_mottle - 0.5) * 0.010)
    )

    # Compute crisp DirectX Normal Map at 2048 supersample then downsample cleanly to 1024!
    normal_ss = height_to_normal_dx(fft_gaussian_blur(height_ss, sigma_y=0.9, sigma_x=0.9), strength=14.5, periodic=False)

    # ------------------------------------------------------------------
    # 4. Physically Calibrated Aged-Bronze & Champagne-Bronze Albedo + ORM
    # ------------------------------------------------------------------
    # Colors calibrated to real photos (01/02/04) and bld.equad.biegler-hall.md Section 4:
    #   Raised bronze relief: champagne-bronze #C8A878 -> highlights #D8BC8E
    #   Dark patinated recessed bronze: #3B3328 -> #483F32
    bronze_mid = hex_to_rgb01("#C8A878")
    bronze_hi = hex_to_rgb01("#DCC195")
    bronze_edge = hex_to_rgb01("#A88657")
    patina_dark = hex_to_rgb01("#3B3328")
    patina_warm = hex_to_rgb01("#4C4335")

    # Crevice patina right around the base of raised reliefs (classic museum cast-bronze patina!)
    relief_halo = fft_gaussian_blur(relief_mask, sigma_y=11.0, sigma_x=11.0)
    crevice = np.clip(relief_halo * (1.0 - relief_mask) * 2.1, 0.0, 1.0)
    # Crown highlight on tallest sculpted features (rings, shield frame, flames, letters)
    crown = np.clip((height_ss - 0.55) / 0.42, 0.0, 1.0)

    raised_col = (
        bronze_edge[None, None, :] * (1.0 - crown[..., None])
        + bronze_hi[None, None, :] * crown[..., None]
    )
    raised_col = raised_col * 0.65 + bronze_mid[None, None, :] * 0.35
    raised_col *= (1.0 + (patina_mottle - 0.5) * 0.09 + (brushed - 0.5) * 0.03)[..., None]

    recess_col = (
        patina_dark[None, None, :] * (1.0 - patina_mottle[..., None] * 0.65)
        + patina_warm[None, None, :] * (patina_mottle[..., None] * 0.65)
    )
    recess_col *= (1.0 + (pebble - 0.5) * 0.10 - crevice * 0.26)[..., None]

    base_color_ss = recess_col * (1.0 - relief_mask[..., None]) + raised_col * relief_mask[..., None]
    # Darken outer border beyond plaque rim slightly to avoid edge fringing
    base_color_ss = base_color_ss * (0.72 + 0.28 * in_plaque[..., None])
    base_color_ss = np.clip(base_color_ss, 0.03, 0.94)

    # ORM Map:
    #   R (AO): ~155-185 in crevices around letters/rings, ~210 on recessed patina, ~248-255 on bronze crowns
    ao_ss = (
        (0.84 - 0.22 * crevice) * (1.0 - relief_mask)
        + (0.94 + 0.06 * crown) * relief_mask
    )
    ao_ss = np.clip(fft_gaussian_blur(ao_ss, sigma_y=2.0, sigma_x=2.0), 0.55, 1.0)

    #   G (Roughness):
    #     Bronze reliefs: ~85-110 / 255 = 0.33-0.43 (brushed architectural bronze)
    #     Dark patina recessed field: ~158-186 / 255 = 0.62-0.73 (oxidized matte patina)
    bronze_rough = 0.40 - 0.055 * crown + (patina_mottle - 0.5) * 0.05
    patina_rough = 0.67 + 0.05 * crevice + (pebble - 0.5) * 0.06
    rough_ss = patina_rough * (1.0 - relief_mask) + bronze_rough * relief_mask
    rough_ss = np.clip(rough_ss, 0.30, 0.82)

    #   B (Metallic):
    #     Bronze reliefs: ~218-235 / 255 = 0.855-0.922
    #     Dark patina recessed field: ~45-68 / 255 = 0.176-0.267
    bronze_metal = 0.865 + 0.048 * crown + (patina_mottle - 0.5) * 0.03
    patina_metal = 0.225 - 0.045 * crevice + (patina_mottle - 0.5) * 0.04
    metal_ss = patina_metal * (1.0 - relief_mask) + bronze_metal * relief_mask
    metal_ss = np.clip(metal_ss, 0.15, 0.94)

    orm_ss = np.stack([ao_ss, rough_ss, metal_ss], axis=-1)

    # Downsample cleanly 2x with LANCZOS and re-normalize NormalMap unit vectors!
    def _down2x(arr: np.ndarray, renormalize_normal: bool = False) -> np.ndarray:
        img = Image.fromarray(np.clip(np.rint(arr * 255.0), 0, 255).astype(np.uint8), mode="RGB")
        small = img.resize((final_size, final_size), resample=Image.Resampling.LANCZOS)
        out = np.asarray(small, dtype=np.float32) / 255.0
        if renormalize_normal:
            v3 = out * 2.0 - 1.0
            v3 /= np.maximum(1e-6, np.linalg.norm(v3, axis=-1, keepdims=True))
            out = np.clip(v3 * 0.5 + 0.5, 0.0, 1.0)
        return out

    base_color = _down2x(base_color_ss)
    normal_dx = _down2x(normal_ss, renormalize_normal=True)
    orm = _down2x(orm_ss)

    out_bc = out_dir / "T_Biegler_USCSeal_BaseColor.png"
    out_nm = out_dir / "T_Biegler_USCSeal_Normal.png"
    out_orm = out_dir / "T_Biegler_USCSeal_ORM.png"
    save_rgb_png(base_color, out_bc)
    save_rgb_png(normal_dx, out_nm)
    save_rgb_png(orm, out_orm)

    return {
        "key": "seal",
        "files": [out_bc, out_nm, out_orm],
        "size": (final_size, final_size),
        "tile_size_m": None,
        "uv_tile": 1.0,
        "grid": "non-tiling 0..1 circular medallion",
        "mean_albedo_rgb": tuple(int(round(x * 255)) for x in base_color.mean(axis=(0, 1))),
        "mean_orm_u8": tuple(int(round(x * 255)) for x in orm.mean(axis=(0, 1))),
        "seam_max_diff": None,
    }


# ---------------------------------------------------------------------------
# USC eQuad Architectural Texture Catalog
# ---------------------------------------------------------------------------


BRICK_SPECS: dict[str, BrickSpec] = {
    # 1. Biegler Hall West Feature Wall: Vertical Soldier-Course Stack-Bond Brick
    #    1.60 m x 1.60 m -> 20 cols x 6 rows (8.0 cm wide x 26.67 cm tall incl. 10 mm pale warm-gray mortar)
    "soldier": BrickSpec(
        key="soldier",
        asset_prefix="T_USC_SoldierBrick",
        out_dir=USC_ARCH_DIR,
        size=2048,
        tile_size_m=1.60,
        n_cols=20,
        n_rows=6,
        stagger_odd_rows=0.0,
        mortar_v_mm=8.6,
        mortar_h_mm=9.0,
        bevel_mm=2.2,
        corner_radius_mm=1.7,
        edge_wobble_mm=0.42,
        mortar_depth_v=0.68,
        mortar_depth_h=0.68,
        brick_palette_hex=(
            "#9E5E44",  # core Biegler warm terracotta
            "#A4654C",  # warm reddish clay
            "#A86A51",  # sunlit terracotta
            "#975840",  # slightly toasted russet
            "#AC7056",  # light cinnamon clay
            "#91563F",  # gently deeper kiln clay
        ),
        brick_palette_weights=(0.30, 0.26, 0.20, 0.12, 0.07, 0.05),
        clinker_hex=None,
        clinker_prob=0.0,
        brick_luma_jitter=0.032,
        brick_chroma_jitter=0.008,
        mortar_hex="#D2CEC7",
        mortar_shadow_hex="#B5B0A8",
        mortar_grain_amp=0.045,
        clay_grain_amp=0.055,
        comb_scoring_amp=0.0,
        brick_tilt_amp=0.032,
        normal_strength=7.5,
        brick_ao_range=(0.945, 0.995),
        mortar_ao_v=0.68,
        mortar_ao_h=0.68,
        brick_rough_range=(0.71, 0.79),
        mortar_rough_range=(0.89, 0.94),
        seed=2014,
    ),
    # 2. Classic USC Campus Horizontal Running-Bond Terracotta Brick
    #    Used on Biegler SW Pylon crown/base, Vivian Hall, HEDCO, Olin, Tutor Hall
    #    1.60 m x 1.60 m -> 8 cols x 24 rows (20.0 cm wide x 6.67 cm tall, half-brick staggered)
    "running": BrickSpec(
        key="running",
        asset_prefix="T_USC_RunningBrick",
        out_dir=USC_ARCH_DIR,
        size=2048,
        tile_size_m=1.60,
        n_cols=8,
        n_rows=24,
        stagger_odd_rows=0.5,
        mortar_v_mm=9.8,
        mortar_h_mm=10.2,
        bevel_mm=2.5,
        corner_radius_mm=2.0,
        edge_wobble_mm=0.65,
        mortar_depth_v=0.72,
        mortar_depth_h=0.74,
        brick_palette_hex=(
            "#9E5A42",  # classic USC terracotta
            "#A76249",  # warm salmon-terracotta
            "#B0684E",  # lighter sun-baked clay
            "#95533C",  # kiln-baked brick red
            "#AC674E",  # bright Trojan clay
            "#8A4B36",  # occasional deeper baked brick
        ),
        brick_palette_weights=(0.26, 0.25, 0.19, 0.14, 0.10, 0.06),
        clinker_hex=None,
        clinker_prob=0.0,
        brick_luma_jitter=0.036,
        brick_chroma_jitter=0.010,
        mortar_hex="#C8C3BA",
        mortar_shadow_hex="#A9A39A",
        mortar_grain_amp=0.052,
        clay_grain_amp=0.068,
        comb_scoring_amp=0.0,
        brick_tilt_amp=0.040,
        normal_strength=8.2,
        brick_ao_range=(0.940, 0.992),
        mortar_ao_v=0.66,
        mortar_ao_h=0.65,
        brick_rough_range=(0.70, 0.79),
        mortar_rough_range=(0.89, 0.94),
        seed=1880,
    ),
    # 3. Biegler Hall 1940 Downey Way Textured Roman/Tapestry Horizontal Brick
    #    1.60 m x 1.60 m -> 5 cols x 32 rows (32.0 cm wide x 5.0 cm tall, staggered running bond)
    #    Deep raked horizontal bed joints, tighter vertical head joints, combed tapestry face texture
    "roman": BrickSpec(
        key="roman",
        asset_prefix="T_USC_RomanBrick",
        out_dir=USC_ARCH_DIR,
        size=2048,
        tile_size_m=1.60,
        n_cols=5,
        n_rows=32,
        stagger_odd_rows=0.5,
        mortar_v_mm=6.8,
        mortar_h_mm=9.6,
        bevel_mm=2.2,
        corner_radius_mm=1.5,
        edge_wobble_mm=0.80,
        mortar_depth_v=0.58,
        mortar_depth_h=0.92,
        brick_palette_hex=(
            "#8C5C47",  # 1940 warm reddish-brown Roman brick
            "#95644F",  # weathered sienna-clay
            "#9B6954",  # warm russet clay
            "#845441",  # deeper earthy brown-red
            "#90604C",  # mid tapestry brick
        ),
        brick_palette_weights=(0.28, 0.25, 0.20, 0.15, 0.12),
        clinker_hex="#6D4434",  # authentic 1940 darker flashed tapestry accent bricks (photo 07)
        clinker_prob=0.11,
        brick_luma_jitter=0.038,
        brick_chroma_jitter=0.010,
        mortar_hex="#B0A89E",
        mortar_shadow_hex="#716961",
        mortar_grain_amp=0.055,
        clay_grain_amp=0.064,
        comb_scoring_amp=0.135,
        brick_tilt_amp=0.042,
        normal_strength=9.5,
        brick_ao_range=(0.915, 0.988),
        mortar_ao_v=0.69,
        mortar_ao_h=0.57,
        brick_rough_range=(0.74, 0.83),
        mortar_rough_range=(0.90, 0.95),
        seed=1940,
    ),
    # 4. Deep Kiln-Fired USC Dark Brick (Olin Hall 1F auditoriums, Vivian flanking cores, HEDCO accent brick)
    #    1.60 m x 1.60 m -> 8 cols x 24 rows (20.0 cm wide x 6.67 cm tall, running bond)
    "dark_brick": BrickSpec(
        key="dark_brick",
        asset_prefix="T_USC_DarkBrick",
        out_dir=USC_ARCH_DIR,
        size=2048,
        tile_size_m=1.60,
        n_cols=8,
        n_rows=24,
        stagger_odd_rows=0.5,
        mortar_v_mm=9.2,
        mortar_h_mm=9.8,
        bevel_mm=2.3,
        corner_radius_mm=1.8,
        edge_wobble_mm=0.68,
        mortar_depth_v=0.72,
        mortar_depth_h=0.76,
        brick_palette_hex=(
            "#783E30",  # deep USC mahogany-terracotta
            "#824535",  # rich kiln brick red
            "#6F382B",  # dark iron-spot russet
            "#8A4C3B",  # warm weathered red clay
            "#743B2E",  # medium clinker red
            "#653328",  # toasted deep kiln brick
        ),
        brick_palette_weights=(0.28, 0.24, 0.18, 0.14, 0.10, 0.06),
        clinker_hex="#542B22",
        clinker_prob=0.09,
        brick_luma_jitter=0.036,
        brick_chroma_jitter=0.010,
        mortar_hex="#A7A097",
        mortar_shadow_hex="#7D766F",
        mortar_grain_amp=0.055,
        clay_grain_amp=0.072,
        comb_scoring_amp=0.045,
        brick_tilt_amp=0.042,
        normal_strength=8.6,
        brick_ao_range=(0.925, 0.990),
        mortar_ao_v=0.64,
        mortar_ao_h=0.62,
        brick_rough_range=(0.73, 0.82),
        mortar_rough_range=(0.90, 0.95),
        seed=1963,
    ),
    # 5. Warm California Buff Coursed Ashlar Sandstone (Ronald Tutor Hall bands/bay + eQuad stone coping)
    #    1.60 m x 1.60 m -> 2 cols x 6 rows (80.0 cm wide x 26.67 cm tall ashlar blocks, tight 4.5 mm joints)
    "sandstone": BrickSpec(
        key="sandstone",
        asset_prefix="T_USC_BuffSandstone",
        out_dir=USC_ARCH_DIR,
        size=2048,
        tile_size_m=1.60,
        n_cols=2,
        n_rows=6,
        stagger_odd_rows=0.5,
        mortar_v_mm=8.0,
        mortar_h_mm=8.6,
        bevel_mm=1.8,
        corner_radius_mm=1.2,
        edge_wobble_mm=0.35,
        mortar_depth_v=0.55,
        mortar_depth_h=0.60,
        brick_palette_hex=(
            "#C8B79E",  # warm California buff sandstone
            "#C2B096",  # honed travertine buff
            "#CEBEA6",  # sunlit cream limestone
            "#BCAA8F",  # slightly deeper ochre-tan
            "#C6B59C",  # mid neutral sandstone
        ),
        brick_palette_weights=(0.30, 0.25, 0.20, 0.15, 0.10),
        clinker_hex=None,
        clinker_prob=0.0,
        brick_luma_jitter=0.025,
        brick_chroma_jitter=0.008,
        mortar_hex="#A49886",
        mortar_shadow_hex="#877C6C",
        mortar_grain_amp=0.035,
        clay_grain_amp=0.048,
        comb_scoring_amp=0.032,
        brick_tilt_amp=0.015,
        normal_strength=5.0,
        brick_ao_range=(0.950, 0.996),
        mortar_ao_v=0.74,
        mortar_ao_h=0.72,
        brick_rough_range=(0.72, 0.80),
        mortar_rough_range=(0.88, 0.93),
        seed=2005,
    ),
}


def generate_precast_concrete_pbr(out_dir: Path, size: int = 2048, tile_size_m: float = 2.0) -> dict[str, object]:
    """Generate seamless 2.0 m sandblasted warm-cream architectural precast concrete (Pereira VHE/OHE/PCE)."""
    rng = np.random.default_rng(1966)
    broad = periodic_fbm(size, size, [(2, 2, 0.50), (4, 4, 0.30), (8, 8, 0.20)], rng)
    med = periodic_fbm(size, size, [(16, 16, 0.45), (32, 32, 0.35), (64, 64, 0.20)], rng)
    fine = periodic_fbm(size, size, [(128, 128, 0.50), (256, 256, 0.35), (512, 512, 0.15)], rng)
    # Subtle sandblasted quartz/travertine aggregate flecks + micro-pores (zero obvious repeating blobs!)
    pores = smoothstep(0.76, 0.92, periodic_value_noise(size, size, 192, 192, rng))
    specks = smoothstep(0.78, 0.94, periodic_value_noise(size, size, 256, 256, rng))
    # Subtle horizontal architectural lift/panel micro-reveal line (1 seam per 2.0 m height)
    yy = (np.arange(size, dtype=np.float32) + 0.5) / float(size)
    seam_dist = np.minimum(yy, 1.0 - yy) * tile_size_m * 1000.0  # mm from top/bottom wrap
    panel_seam = 1.0 - smoothstep(1.8, 4.5, seam_dist)[:, None]

    base_rgb = hex_to_rgb01("#DFD9CC")
    warm_shift = hex_to_rgb01("#D5CEBF")
    tone = base_rgb * (0.94 + 0.11 * broad[..., None]) + (warm_shift - base_rgb) * (0.35 * med[..., None])
    tone *= (0.96 + 0.07 * fine[..., None])
    tone *= (1.0 - 0.10 * pores[..., None] + 0.04 * specks[..., None])
    tone *= (1.0 - 0.14 * panel_seam[..., None])
    base_color = np.clip(tone, 0.0, 1.0).astype(np.float32)

    height = (0.55 + 0.10 * broad + 0.14 * med + 0.16 * fine - 0.22 * pores + 0.08 * specks - 0.28 * panel_seam).astype(np.float32)
    normal_dx = height_to_normal_dx(height, strength=3.6, periodic=True)

    ao = np.clip(0.985 - 0.08 * pores - 0.14 * panel_seam - 0.025 * (1.0 - med), 0.72, 1.0).astype(np.float32)
    rough = np.clip(0.79 + 0.07 * (fine - 0.5) + 0.05 * pores - 0.03 * specks + 0.06 * panel_seam, 0.70, 0.92).astype(np.float32)
    metal = np.zeros((size, size), dtype=np.float32)
    orm = np.stack([ao, rough, metal], axis=-1)

    h_wrap, v_wrap = check_seamless_wrap(base_color, "T_USC_PrecastConcrete BaseColor")
    check_seamless_wrap(normal_dx, "T_USC_PrecastConcrete Normal")
    check_seamless_wrap(orm, "T_USC_PrecastConcrete ORM")

    out_bc = out_dir / "T_USC_PrecastConcrete_BaseColor.png"
    out_nm = out_dir / "T_USC_PrecastConcrete_Normal.png"
    out_orm = out_dir / "T_USC_PrecastConcrete_ORM.png"
    save_rgb_png(base_color, out_bc)
    save_rgb_png(normal_dx, out_nm)
    save_rgb_png(orm, out_orm)
    return {
        "key": "precast",
        "files": [out_bc, out_nm, out_orm],
        "size": (size, size),
        "tile_size_m": tile_size_m,
        "uv_tile": round(1.0 / tile_size_m, 4),
        "grid": f"{tile_size_m:.2f}m sandblasted architectural precast concrete",
        "mean_albedo_rgb": tuple(int(round(x * 255)) for x in base_color.mean(axis=(0, 1))),
        "mean_orm_u8": tuple(int(round(x * 255)) for x in orm.mean(axis=(0, 1))),
        "seam_max_diff": round(max(h_wrap, v_wrap), 5),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate USC Viterbi eQuad PBR texture sets.")
    parser.add_argument(
        "--only",
        nargs="+",
        choices=["soldier", "running", "roman", "dark_brick", "sandstone", "precast", "seal"],
        default=["soldier", "running", "roman", "dark_brick", "sandstone", "precast", "seal"],
        help="Subset of texture sets to generate (default: all).",
    )
    args = parser.parse_args()

    verify_dx_normal_polarity()
    results = []
    for key in args.only:
        if key == "seal":
            print("[gen] T_Biegler_USCSeal (1024x1024, 2x supersampled)...")
            results.append(generate_usc_seal_pbr(BIEGLER_DIR, final_size=1024))
        elif key == "precast":
            print("[gen] T_USC_PrecastConcrete (2048x2048, 2.00m tile)...")
            results.append(generate_precast_concrete_pbr(USC_ARCH_DIR, size=2048, tile_size_m=2.0))
        else:
            spec = BRICK_SPECS[key]
            print(f"[gen] {spec.asset_prefix} ({spec.size}x{spec.size}, {spec.tile_size_m:.2f}m tile, {spec.n_cols}x{spec.n_rows})...")
            results.append(generate_brick_pbr(spec))

    print("\n=== USC Architectural PBR Texture Generation Summary ===")
    for r in results:
        tile_str = f"{r['tile_size_m']:.2f}m x {r['tile_size_m']:.2f}m (UVTileU/V={r['uv_tile']:.4f})" if r["tile_size_m"] else "non-tiling 0..1 UV (UVTileU/V=1.0)"
        seam_str = f", wrap_diff={r['seam_max_diff']}" if r["seam_max_diff"] is not None else ""
        print(
            f"- {r['key']:8s} | {r['size'][0]}x{r['size'][1]} | {tile_str} | {r['grid']}\n"
            f"  mean BaseColor RGB={r['mean_albedo_rgb']}, mean ORM={r['mean_orm_u8']}{seam_str}"
        )
        for fp in r["files"]:
            print(f"  -> {fp}")


if __name__ == "__main__":
    main()
