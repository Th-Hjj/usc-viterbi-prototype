"""Lay the weather review captures out on one sheet: a row per preset, a column per view.

Usage (from the repository root, after Tools/unreal/capture_weather.py has run for each preset):
    uv run --with pillow python Tools/make_weather_sheet.py

Reads Game/Saved/Setup/N-weather-<preset>-<view>.png and writes N-weather-contact-sheet.jpg
beside them. Presets without captures are skipped.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
CAPTURES = REPO / "Game" / "Saved" / "Setup"
VIEWS = [("plaza", "广场南侧向北"), ("street", "展览西路向北"), ("aerial", "东南高空")]
CELL = (860, 529)
PAD, HEAD = 12, 44


def main() -> int:
    presets = json.loads((REPO / "Tools" / "unreal" / "weather_presets.json").read_text(encoding="utf-8"))["presets"]
    rows = [(key, preset) for key, preset in presets.items()
            if all((CAPTURES / f"N-weather-{key}-{view}.png").exists() for view, _ in VIEWS)]
    if not rows:
        print("no captures found")
        return 1
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 26)
    width, height = CELL
    sheet = Image.new("RGB", (PAD + (width + PAD) * len(VIEWS), HEAD + (height + HEAD) * len(rows)), (24, 24, 26))
    draw = ImageDraw.Draw(sheet)
    for row, (key, preset) in enumerate(rows):
        y = HEAD + row * (height + HEAD)
        draw.text((PAD, y - 38), f"{preset['title']}  ·  EV100 {preset['exposure_ev100']}", font=font, fill=(235, 235, 235))
        for column, (view, label) in enumerate(VIEWS):
            x = PAD + column * (width + PAD)
            image = Image.open(CAPTURES / f"N-weather-{key}-{view}.png").convert("RGB").resize(CELL, Image.LANCZOS)
            sheet.paste(image, (x, y))
            if row == 0:
                draw.text((x + width - 12 - draw.textlength(label, font=font), y - 38), label, font=font, fill=(160, 160, 165))
    out = CAPTURES / "N-weather-contact-sheet.jpg"
    sheet.save(out, quality=88)
    print(out, sheet.size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
