"""Generate high-resolution 1024x512 (4x2 = 8-variant) crisp water-splash SubUV texture atlases
and matching tangent-space normal maps for PUD-04 wheel splash materials:
  - Art/Exports/weather/T_WheelSplash_Sheet_Atlas.png  (RGBA: R=alpha, G=specular glint, B=foam body, A=alpha)
  - Art/Exports/weather/T_WheelSplash_Sheet_Normal.png (RGB tangent-space liquid surface normal)
  - Art/Exports/weather/T_WheelSplash_Droplet_Atlas.png
  - Art/Exports/weather/T_WheelSplash_Droplet_Normal.png

Using real high-resolution fluid-ligament breakup + crisp anti-aliased surface-tension beads eliminates
low-frequency shader-noise blur completely.
"""

import math
from pathlib import Path
import numpy as np
from PIL import Image


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "Art" / "Exports" / "weather"
TILE = 256
COLS, ROWS = 4, 2


def _smoothstep(e0, e1, x):
    diff = np.asarray(e1, dtype=np.float32) - np.asarray(e0, dtype=np.float32)
    denom = np.where(np.abs(diff) < 1e-6, np.where(diff >= 0.0, 1e-6, -1e-6), diff)
    t = np.clip((x - e0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _value_noise(u, v, freq_x, freq_y, rng):
    """Smooth tileable-free 2D value noise evaluated on numpy grids."""
    gx = u * freq_x
    gy = v * freq_y
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)
    fx = gx - ix
    fy = gy - iy
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)

    w = int(math.ceil(freq_x)) + 4
    h = int(math.ceil(freq_y)) + 4
    grid = rng.random((h, w)).astype(np.float32)

    ix0 = np.clip(ix, 0, w - 2)
    iy0 = np.clip(iy, 0, h - 2)
    a = grid[iy0, ix0]
    b = grid[iy0, ix0 + 1]
    c = grid[iy0 + 1, ix0]
    d = grid[iy0 + 1, ix0 + 1]
    return (a * (1.0 - sx) + b * sx) * (1.0 - sy) + (c * (1.0 - sx) + d * sx) * sy


def _height_to_normal(height: np.ndarray, strength: float = 5.5) -> np.ndarray:
    """Convert scalar heightfield (0..1) to tangent-space RGB normal map (uint8)."""
    gy, gx = np.gradient(height)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv
    ny *= inv
    nz *= inv
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _make_sheet_tile(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize one razor-crisp 256x256 VelocityAligned liquid splash sheet with branching ligaments & satellite drops."""
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:TILE, 0:TILE].astype(np.float32)
    u = (xs + 0.5) / TILE  # 0..1 across jet width
    v = (ys + 0.5) / TILE  # 0..1 along velocity direction

    # Domain warp for organic liquid tearing & curvature
    wx = (_value_noise(u, v, 5.0, 4.0, rng) - 0.5) * 0.14 + (_value_noise(u, v, 13.0, 9.0, rng) - 0.5) * 0.045
    wy = (_value_noise(u, v, 4.0, 6.0, rng) - 0.5) * 0.10 + (_value_noise(u, v, 11.0, 14.0, rng) - 0.5) * 0.035
    uw = u + wx
    vw = v + wy

    # Bi-tapered aerodynamic liquid fan profile (fuller near leading crest, tearing into fine tendrils at ends)
    dx = (uw - 0.5) * 2.0
    dy = (vw - 0.5) * 2.0
    y_env = _smoothstep(0.96, 0.25, np.abs(dy))
    # Slight bow asymmetry so crest has a punchier liquid rim
    crest_width = 0.24 + 0.52 * (y_env ** 0.70) * (1.0 - 0.18 * np.clip(dy, -1.0, 1.0))
    x_norm = np.abs(dx) / np.maximum(crest_width, 0.05)
    ribbon_env = _smoothstep(1.0, 0.22, x_norm) * y_env

    # 1. Primary branching liquid ligaments (high-contrast stretched strands)
    strands = np.zeros((TILE, TILE), dtype=np.float32)
    num_strands = int(rng.integers(5, 8))
    for _ in range(num_strands):
        x0 = float(rng.uniform(0.32, 0.68))
        slope = float(rng.uniform(-0.22, 0.22))
        bend = float(rng.uniform(-0.14, 0.14))
        v_start = float(rng.uniform(0.06, 0.28))
        v_end = float(rng.uniform(0.68, 0.94))
        width = float(rng.uniform(0.018, 0.044))

        t = np.clip((vw - v_start) / max(v_end - v_start, 0.15), 0.0, 1.0)
        cx = x0 + slope * (vw - 0.5) + bend * (t - 0.5) ** 2
        # Taper thickness cleanly toward tips
        w_local = width * (0.35 + 0.65 * np.sin(np.pi * t) ** 0.6)
        dist = np.abs(uw - cx)
        seg_mask = _smoothstep(v_start - 0.03, v_start + 0.05, vw) * _smoothstep(v_end + 0.03, v_end - 0.06, vw)
        # Plateau-Rayleigh pinching breaks long filaments into beads
        pinch = 0.55 + 0.45 * np.sin(vw * float(rng.uniform(22.0, 42.0)) + float(rng.uniform(0, 6.28)))
        strand_h = _smoothstep(w_local * (1.15 + 0.35 * pinch), w_local * 0.15, dist) * seg_mask
        strands = np.maximum(strands, strand_h)

    # 2. Perforated thin liquid webbing connecting nearby strands (sharp lacy holes, ZERO cloudy blur!)
    n_web1 = _value_noise(uw, vw, 14.0, 8.0, rng)
    n_web2 = _value_noise(uw, vw, 28.0, 18.0, rng)
    n_web3 = _value_noise(uw, vw, 48.0, 34.0, rng)
    web_field = n_web1 * 0.50 + n_web2 * 0.32 + n_web3 * 0.18
    # Razor-sharp threshold (0.48..0.60) carves crisp lacy water webs instead of fuzzy fog!
    web = _smoothstep(0.47, 0.61, web_field) * ribbon_env * 0.72

    # 3. Crisp detached satellite micro-droplets flying around the liquid crest & tail!
    beads = np.zeros((TILE, TILE), dtype=np.float32)
    bead_spec = np.zeros((TILE, TILE), dtype=np.float32)
    num_beads = int(rng.integers(18, 28))
    for _ in range(num_beads):
        by = float(rng.uniform(0.08, 0.92))
        span = 0.34 * max(0.25, 1.0 - abs(by - 0.5) * 1.4)
        bx = float(rng.uniform(0.5 - span, 0.5 + span))
        rad = float(rng.uniform(0.011, 0.028))
        elong = float(rng.uniform(1.25, 2.2))
        du = (u - bx) * 1.15
        dv = (v - by) / elong
        r = np.sqrt(du * du + dv * dv)
        # Razor-crisp 2-pixel anti-aliased droplet edge!
        b = _smoothstep(rad, rad * 0.52, r)
        dome = np.sqrt(np.clip(1.0 - (r / max(rad, 1e-4)) ** 2, 0.0, 1.0))
        sp = _smoothstep(rad * 0.70, rad * 0.18, np.sqrt((du + rad * 0.16) ** 2 + (dv + rad * 0.14) ** 2)) * b
        beads = np.maximum(beads, dome * b)
        bead_spec = np.maximum(bead_spec, sp)

    # Combine crisp heightfield & sharp liquid alpha
    height = np.clip(np.maximum.reduce([strands * 0.92, web * 0.65, beads * 1.0]), 0.0, 1.0)
    # Apply strict edge fade near tile border so mipmaps NEVER bleed or clip quad edges
    border = _smoothstep(0.0, 0.05, u) * _smoothstep(1.0, 0.95, u) * _smoothstep(0.0, 0.04, v) * _smoothstep(1.0, 0.96, v)
    height *= border

    # Crisp alpha with clean thin liquid rim (0.14..0.34 sharp transition!)
    alpha = _smoothstep(0.10, 0.34, height)
    # Specular glint strongest on sharp liquid ridges, crest edges, and rounded satellite beads
    gy, gx = np.gradient(height)
    ridge = np.clip(np.sqrt(gx * gx + gy * gy) * 10.0, 0.0, 1.0)
    glint = np.clip(np.maximum(bead_spec * 0.95, ridge * 0.72 + (strands ** 1.4) * 0.55) * alpha, 0.0, 1.0)
    foam = np.clip((0.55 * strands + 0.45 * web + 0.85 * beads) * alpha, 0.0, 1.0)

    rgba = np.stack([alpha, glint, foam, alpha], axis=-1)
    rgba_u8 = np.clip(rgba * 255.0, 0, 255).astype(np.uint8)
    norm_u8 = _height_to_normal(height, strength=9.0)
    return rgba_u8, norm_u8


def _make_droplet_tile(seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize one razor-crisp 256x256 water-droplet cluster (6-10 distinct glossy beads, 0% fog)."""
    rng = np.random.default_rng(seed + 1000)
    ys, xs = np.mgrid[0:TILE, 0:TILE].astype(np.float32)
    u = (xs + 0.5) / TILE
    v = (ys + 0.5) / TILE

    height = np.zeros((TILE, TILE), dtype=np.float32)
    alpha = np.zeros((TILE, TILE), dtype=np.float32)
    glint = np.zeros((TILE, TILE), dtype=np.float32)

    # Keep beads well separated inside circular safe interior so they NEVER touch quad borders
    centers = []
    target_n = int(rng.integers(6, 10))
    for _ in range(target_n * 8):
        if len(centers) >= target_n:
            break
        ang = float(rng.uniform(0, 2.0 * math.pi))
        rr = float(rng.uniform(0.05, 0.34))
        bx = 0.5 + rr * math.cos(ang) * 0.85
        by = 0.5 + rr * math.sin(ang) * 1.05
        rad = float(rng.uniform(0.036, 0.082))
        if all(math.hypot(bx - cx, by - cy) > (rad + cr) * 1.18 for cx, cy, cr in centers):
            centers.append((bx, by, rad))

    for bx, by, rad in centers:
        elong = float(rng.uniform(1.20, 1.85))
        # Teardrop taper along velocity Y
        dv_raw = (v - by) / elong
        taper = 1.0 + 0.28 * np.clip(dv_raw / max(rad, 1e-4), -1.0, 1.0)
        du = (u - bx) * taper
        dv = dv_raw
        r = np.sqrt(du * du + dv * dv)
        # Razor-crisp 2-pixel liquid silhouette
        a = _smoothstep(rad, rad * 0.72, r)
        dome = np.sqrt(np.clip(1.0 - (r / max(rad, 1e-4)) ** 2, 0.0, 1.0))
        # Crisp bright specular highlight bead + grazing Fresnel rim
        sp_core = _smoothstep(rad * 0.45, rad * 0.12, np.sqrt((du + rad * 0.24) ** 2 + (dv + rad * 0.22) ** 2))
        fresnel = _smoothstep(rad * 0.45, rad * 0.92, r) * a * 0.55
        g = np.clip(np.maximum(sp_core, fresnel) * a, 0.0, 1.0)

        height = np.maximum(height, dome * a)
        alpha = np.maximum(alpha, a)
        glint = np.maximum(glint, g)

    rgba = np.stack([alpha, glint, height, alpha], axis=-1)
    rgba_u8 = np.clip(rgba * 255.0, 0, 255).astype(np.uint8)
    norm_u8 = _height_to_normal(height, strength=11.0)
    return rgba_u8, norm_u8


def generate_all() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sheet_atlas = np.zeros((ROWS * TILE, COLS * TILE, 4), dtype=np.uint8)
    sheet_norm = np.zeros((ROWS * TILE, COLS * TILE, 3), dtype=np.uint8)
    drop_atlas = np.zeros((ROWS * TILE, COLS * TILE, 4), dtype=np.uint8)
    drop_norm = np.zeros((ROWS * TILE, COLS * TILE, 3), dtype=np.uint8)

    for idx in range(COLS * ROWS):
        r = idx // COLS
        c = idx % COLS
        y0, y1 = r * TILE, (r + 1) * TILE
        x0, x1 = c * TILE, (c + 1) * TILE
        sa, sn = _make_sheet_tile(101 + idx * 37)
        da, dn = _make_droplet_tile(207 + idx * 53)
        sheet_atlas[y0:y1, x0:x1] = sa
        sheet_norm[y0:y1, x0:x1] = sn
        drop_atlas[y0:y1, x0:x1] = da
        drop_norm[y0:y1, x0:x1] = dn

    paths = {
        "sheet_atlas": OUT_DIR / "T_WheelSplash_Sheet_Atlas.png",
        "sheet_normal": OUT_DIR / "T_WheelSplash_Sheet_Normal.png",
        "droplet_atlas": OUT_DIR / "T_WheelSplash_Droplet_Atlas.png",
        "droplet_normal": OUT_DIR / "T_WheelSplash_Droplet_Normal.png",
    }
    Image.fromarray(sheet_atlas, mode="RGBA").save(paths["sheet_atlas"])
    Image.fromarray(sheet_norm, mode="RGB").save(paths["sheet_normal"])
    Image.fromarray(drop_atlas, mode="RGBA").save(paths["droplet_atlas"])
    Image.fromarray(drop_norm, mode="RGB").save(paths["droplet_normal"])
    return {k: str(v) for k, v in paths.items()}


if __name__ == "__main__":
    res = generate_all()
    for k, v in res.items():
        print(f"{k}: {v}")
