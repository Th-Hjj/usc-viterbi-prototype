"""Compare the frame sequences taken by Tools/unreal/flicker_probe.py.

    uv run --with pillow --with numpy python Tools/flicker_compare.py Game/Saved/Flicker/<label> [x0 y0 x1 y1]

Per condition: the share of pixels whose brightness changes by more than 6/255 between consecutive frames,
averaged over the sequence (the camera moves a quarter of a pixel or less per frame at these distances, so a
stable picture changes almost nowhere). The optional box, as fractions of the frame, limits it to the building.
Writes <label>/flicker_map.jpg: per condition, the first frame and where it changed (brighter = more often).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

THRESHOLD = 6.0


def main(folder, box=(0.0, 0.0, 1.0, 1.0)):
    folder = Path(folder)
    names = sorted({f.name.rsplit("_", 1)[0] for f in folder.glob("*_0.png")})
    tiles = []
    for name in names:
        files = sorted(folder.glob(f"{name}_*.png"), key=lambda f: int(f.stem.rsplit("_", 1)[1]))
        frames = []
        for f in files:
            a = np.asarray(Image.open(f).convert("L"), dtype=np.float32)
            h, w = a.shape
            frames.append(a[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w)])
        changed = np.stack([np.abs(b - a) > THRESHOLD for a, b in zip(frames, frames[1:])])
        strong = np.stack([np.abs(b - a) > 4 * THRESHOLD for a, b in zip(frames, frames[1:])])
        print(f"{name:10s} frames {len(frames):2d}  changed {100 * changed.mean():5.2f}%  strongly {100 * strong.mean():5.2f}%")
        heat = (changed.mean(axis=0) * 255 * 2).clip(0, 255).astype(np.uint8)
        first = Image.fromarray(frames[0].clip(0, 255).astype(np.uint8)).convert("RGB")
        tiles.append((first, Image.fromarray(heat).convert("RGB")))
    if tiles:
        w, h = tiles[0][0].size
        scale = min(1.0, 900 / w)
        tw, th = int(w * scale), int(h * scale)
        sheet = Image.new("RGB", (tw * 2, th * len(tiles)))
        for i, (a, b) in enumerate(tiles):
            sheet.paste(a.resize((tw, th)), (0, i * th))
            sheet.paste(b.resize((tw, th)), (tw, i * th))
        sheet.save(folder / "flicker_map.jpg", quality=88)


if __name__ == "__main__":
    main(sys.argv[1], tuple(float(v) for v in sys.argv[2:6]) if len(sys.argv) >= 6 else (0.0, 0.0, 1.0, 1.0))
