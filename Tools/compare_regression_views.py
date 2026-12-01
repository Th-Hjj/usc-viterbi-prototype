"""Compare two sets of stills from Tools/unreal/capture_regression_views.py.

    uv run --with pillow --with numpy python Tools/compare_regression_views.py before after

Prints, per still, the mean absolute difference and the share of pixels that differ by more than 12/255,
and writes side-by-side sheets (before | after | difference x4) next to the second set.
Rain streaks, clouds and water move between runs, so rainy stills never compare to zero.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "Game" / "Saved" / "Setup" / "VisualRegression"


def main(a_label, b_label):
    a_dir, b_dir = ROOT / a_label, ROOT / b_label
    sheet_dir = b_dir / f"vs_{a_label}"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for a_path in sorted(a_dir.glob("*.png")):
        b_path = b_dir / a_path.name
        if not b_path.exists():
            print(f"{a_path.name}: missing in {b_label}")
            continue
        a = Image.open(a_path).convert("RGB")
        b = Image.open(b_path).convert("RGB")
        if a.size != b.size:
            b = b.resize(a.size)
        da = np.asarray(a).astype(np.int16)
        db = np.asarray(b).astype(np.int16)
        diff = np.abs(da - db).max(axis=2)
        rows.append((a_path.stem, float(diff.mean()), float((diff > 12).mean() * 100.0)))
        w, h = a.size
        half = (w // 2, h // 2)
        sheet = Image.new("RGB", (half[0] * 3, half[1]))
        sheet.paste(a.resize(half), (0, 0))
        sheet.paste(b.resize(half), (half[0], 0))
        amp = np.clip(diff * 4, 0, 255).astype(np.uint8)
        sheet.paste(Image.fromarray(amp).convert("RGB").resize(half), (half[0] * 2, 0))
        sheet.save(sheet_dir / f"{a_path.stem}.jpg", quality=88)
    print(f"{'still':48s} {'mean':>6s} {'>12 %':>7s}")
    for name, mean, share in sorted(rows, key=lambda r: -r[2]):
        print(f"{name:48s} {mean:6.2f} {share:7.2f}")
    print(f"sheets: {sheet_dir}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
