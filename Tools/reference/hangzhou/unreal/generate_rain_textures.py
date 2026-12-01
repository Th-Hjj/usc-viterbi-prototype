"""Generate seamless 1024x1024 Garg-Nayar photometric rain streak texture for PUD-05 Rain v4.

Based on Garg & Nayar (SIGGRAPH 2006) "Photorealistic Rendering of Rain Streaks":
  - Falling raindrops (d = 1.5..3.5 mm, v = 7..9.5 m/s) sweep 25..38 cm during eye/shutter
    integration, producing delicate tapered gossamer filaments WITHOUT hard circular bullet heads.
  - Surface-tension drop oscillations (60..120 Hz) imprint subtle longitudinal luminous nodes
    (2..4 soft brightness swells along each streak, 25..35% depth) rather than uniform plastic bars.
  - Generous dark empty space (~80% empty per channel) eliminates the "dense grey noise wall" feel.

4-Channel Seamless RGBA Packing (1024x1024, linear, TA_WRAP in U and V):
  - R: Primary sparse bright gossamer streaks (~44 streaks/tile, crisp 1.4..2.4 px core)
  - G: Secondary medium delicate streaks (~56 streaks/tile, 1.6..2.6 px core, scrolled at 0.8x)
  - B: Fine heavy-rain background filaments (~68 ultra-thin threads, 1.2..2.0 px, scrolled at 1.2x)
  - A: Soft atmospheric rain-curtain luminance carrier (silky continuity for mid/far light cones)

Outputs:
  - Art/Exports/weather/T_RainStreaks_GargNayar.png
  - Game/Saved/Setup/TechEval_2026_11/pud05_verify/garg_nayar_channels.png (QA contact sheet)
"""

import math
from pathlib import Path
import numpy as np
from PIL import Image


REPO = Path(__file__).resolve().parents[2]
EXPORT_PATH = REPO / "Art" / "Exports" / "weather" / "T_RainStreaks_GargNayar.png"
QA_SHEET_PATH = REPO / "Game" / "Saved" / "Setup" / "TechEval_2026_11" / "pud05_verify" / "garg_nayar_channels.png"
SIZE = 1024


def _draw_wrapped_garg_nayar_layer(
    num_streaks: int,
    seed: int,
    len_range: tuple[float, float],
    width_px_range: tuple[float, float],
    amp_range: tuple[float, float],
    osc_depth_range: tuple[float, float],
    soft_halo: float = 0.0,
) -> np.ndarray:
    """Synthesize one seamlessly tileable [SIZE, SIZE] float32 Garg-Nayar rain-streak field."""
    rng = np.random.default_rng(seed)
    field = np.zeros((SIZE, SIZE), dtype=np.float32)

    # Stratified horizontal placement with jitter avoids ugly clumping while staying organic
    base_xs = (np.arange(num_streaks, dtype=np.float64) + 0.5) / float(num_streaks)
    rng.shuffle(base_xs)

    for idx in range(num_streaks):
        cx = (base_xs[idx] + rng.uniform(-0.42, 0.42) / float(num_streaks)) % 1.0
        cy = float(rng.uniform(0.0, 1.0))
        length_uv = float(rng.uniform(len_range[0], len_range[1]))
        width_px = float(rng.uniform(width_px_range[0], width_px_range[1]))
        amp = float(rng.uniform(amp_range[0], amp_range[1]))
        # Garg-Nayar drop oscillation: 2..4.5 cycles along the streak, phase randomized
        osc_cycles = float(rng.uniform(1.8, 4.2))
        osc_phase = float(rng.uniform(0.0, 2.0 * math.pi))
        osc_depth = float(rng.uniform(osc_depth_range[0], osc_depth_range[1]))
        # Tiny angular micro-variance (±0.8 deg) prevents sterile CAD-parallel lines
        tilt_px_per_len = float(rng.uniform(-1.8, 1.8))

        half_len_px = max(14.0, 0.5 * length_uv * SIZE)
        half_w_px = max(3.5, width_px * (4.2 if soft_halo > 0.0 else 3.2))

        cx_px = cx * SIZE
        cy_px = cy * SIZE

        y_min = int(math.floor(cy_px - half_len_px - 2.0))
        y_max = int(math.ceil(cy_px + half_len_px + 2.0))
        x_pad = int(math.ceil(half_w_px + abs(tilt_px_per_len) + 2.0))
        x_min = int(math.floor(cx_px - x_pad))
        x_max = int(math.ceil(cx_px + x_pad))

        ys = np.arange(y_min, y_max + 1, dtype=np.float32)
        xs = np.arange(x_min, x_max + 1, dtype=np.float32)
        yy, xx = np.meshgrid(ys, xs, indexing="ij")

        # Normalized longitudinal coordinate t in [-1, 1] along streak (-1 top, +1 bottom)
        t = (yy - cy_px) / half_len_px
        in_len = np.abs(t) < 1.0
        if not np.any(in_len):
            continue

        # Smooth entry & exit envelope: ZERO hard bullet dot, slightly firmer leading (lower) edge
        u_long = np.clip((t + 1.0) * 0.5, 0.0, 1.0)  # 0 at top -> 1 at bottom
        # Smooth asymmetric silk profile: gentle entry at top, graceful taper at bottom
        env = np.maximum(np.sin(np.pi * u_long), 0.0) ** 0.72 * (
            0.86 + 0.14 * np.maximum(np.sin(np.pi * np.clip(u_long, 0.0, 1.0) ** 0.7), 0.0)
        )

        # Garg-Nayar longitudinal oscillation nodes (never drops to zero -> continuous gossamer thread!)
        osc = (1.0 - osc_depth) + osc_depth * (0.5 + 0.5 * np.cos(u_long * osc_cycles * 2.0 * np.pi + osc_phase))
        # Subtle width breathing synchronized with oblate/prolate oscillation
        w_local = width_px * (0.86 + 0.24 * (0.5 + 0.5 * np.sin(u_long * osc_cycles * 2.0 * np.pi + osc_phase)))

        x_center = cx_px + t * tilt_px_per_len
        dx = xx - x_center
        core = np.exp(-0.5 * (dx / np.maximum(w_local * 0.52, 0.45)) ** 2)
        if soft_halo > 0.0:
            halo = np.exp(-0.5 * (dx / np.maximum(w_local * 1.85, 1.2)) ** 2) * soft_halo
            cross = np.maximum(core, halo)
        else:
            cross = core

        val = (amp * env * osc * cross * in_len).astype(np.float32)

        # Wrap seamlessly onto [0, SIZE) x [0, SIZE)
        yi = np.mod(ys.astype(np.int32), SIZE)
        xi = np.mod(xs.astype(np.int32), SIZE)
        sub = field[np.ix_(yi, xi)]
        # Soft screen-blend avoids hard clipping if two delicate streaks cross
        field[np.ix_(yi, xi)] = np.clip(sub + val * (1.0 - 0.55 * sub), 0.0, 1.0)

    return field


def generate_rain_textures() -> dict:
    # R: Primary sparse delicate gossamer streaks (physically accurate 2-3.5 mm width, 24-45 cm length!)
    ch_r = _draw_wrapped_garg_nayar_layer(
        num_streaks=44,
        seed=501,
        len_range=(0.075, 0.145),
        width_px_range=(1.05, 1.65),
        amp_range=(0.38, 0.92),
        osc_depth_range=(0.24, 0.40),
        soft_halo=0.0,
    )
    # G: Secondary medium delicate streaks (independent seed, scrolled at 0.8x)
    ch_g = _draw_wrapped_garg_nayar_layer(
        num_streaks=56,
        seed=502,
        len_range=(0.060, 0.125),
        width_px_range=(0.95, 1.50),
        amp_range=(0.30, 0.78),
        osc_depth_range=(0.22, 0.36),
        soft_halo=0.0,
    )
    # B: Fine heavy-rain background filaments (fades in at higher RainIntensity, scrolled at 1.2x)
    ch_b = _draw_wrapped_garg_nayar_layer(
        num_streaks=72,
        seed=503,
        len_range=(0.050, 0.105),
        width_px_range=(0.90, 1.35),
        amp_range=(0.24, 0.62),
        osc_depth_range=(0.20, 0.34),
        soft_halo=0.0,
    )
    # A: Soft atmospheric rain-curtain carrier (wide airy vertical bands for far cone & streetlamp cones)
    ch_a = _draw_wrapped_garg_nayar_layer(
        num_streaks=34,
        seed=504,
        len_range=(0.22, 0.44),
        width_px_range=(6.0, 13.0),
        amp_range=(0.14, 0.34),
        osc_depth_range=(0.10, 0.22),
        soft_halo=0.35,
    )

    rgba = np.stack([ch_r, ch_g, ch_b, ch_a], axis=-1)
    rgba_u8 = np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8)

    EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba_u8, mode="RGBA").save(EXPORT_PATH)

    # Save 2x2 channel QA contact sheet (R, G, B, A boosted slightly for inspection)
    QA_SHEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    half = SIZE // 2
    sheet = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    panels = [
        (0, 0, ch_r, (1.0, 1.0, 1.0)),
        (0, half, ch_g, (0.85, 0.96, 1.0)),
        (half, 0, ch_b, (0.78, 0.90, 1.0)),
        (half, half, np.clip(ch_a * 2.0, 0.0, 1.0), (0.95, 0.92, 0.85)),
    ]
    for y0, x0, ch, tint in panels:
        small = np.array(Image.fromarray(np.clip(ch * 255.0, 0, 255).astype(np.uint8)).resize((half, half), Image.Resampling.BILINEAR), dtype=np.float32)
        for c in range(3):
            sheet[y0:y0 + half, x0:x0 + half, c] = np.clip(small * tint[c], 0, 255).astype(np.uint8)
    sheet[half - 1:half + 1, :, :] = 90
    sheet[:, half - 1:half + 1, :] = 90
    Image.fromarray(sheet, mode="RGB").save(QA_SHEET_PATH)

    return {
        "texture": str(EXPORT_PATH),
        "qa_sheet": str(QA_SHEET_PATH),
        "coverage_gt_0p05": {
            "R": round(float((ch_r > 0.05).mean()), 4),
            "G": round(float((ch_g > 0.05).mean()), 4),
            "B": round(float((ch_b > 0.05).mean()), 4),
            "A": round(float((ch_a > 0.05).mean()), 4),
        },
        "mean_luma": {
            "R": round(float(ch_r.mean()), 4),
            "G": round(float(ch_g.mean()), 4),
            "B": round(float(ch_b.mean()), 4),
            "A": round(float(ch_a.mean()), 4),
        },
    }


if __name__ == "__main__":
    import json
    print(json.dumps(generate_rain_textures(), indent=2))
