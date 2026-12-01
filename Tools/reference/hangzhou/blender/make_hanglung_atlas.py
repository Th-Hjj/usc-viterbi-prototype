"""Generate 4K RGBA signage & architectural display atlas for Hang Lung Plaza North (lm_hanglung_north).

Matched to real photos:
- lm_hanglung_ad-13_2026.jpg: Freestanding white backlit 恒隆广场 WESTLAKE 66 letters over slim silver
  entrance canopy (no black box), plus restrained white B1OCK SELECT STORE over deep wine-burgundy
  glass bays on NE wing.
- lm_hanglung_street_2026.jpg / lm_hanglung_ad-05_2026.jpg: Bold sculptural intertwined 66 emblem +
  恒隆广场 / WESTLAKE 66 floating proud of NW red ceramic curve; DESCENTE behind NW 2F clear glass.
- lm_hanglung_06_2026.webp: West street secondary entrance fascia (恒隆广场 WESTLAKE 66).
- Smooth deep burgundy interior backdrop (zero tile seams) for B1OCK + wordless architectural light
  panels for boutique interiors (strictly zero fabricated menu/directory text).

Usage:
    uv run --with pillow python Tools/blender/make_hanglung_atlas.py
"""
from pathlib import Path

W, H = 4096, 2048
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/landmarks/lm_hanglung_north/T_Hanglung_SignAtlas.png"
PREVIEW_PNG = REPO / "Game/Saved/Setup/hanglung_atlas_preview.png"

TILES = {
    # Row 0 (y = 0..256): Wide entrance freestanding white cutout & west sub-entry (8.00 : 1)
    "entry_main_bar":         (0,    0,    2048, 256),
    "west_sub_entry":         (2048, 0,    4096, 256),
    # Row 1 (y = 256..512): Brand cutout signs (5.00 : 1)
    "descente_sign":          (1536, 256,  2816, 512),
    "b1ock_sign":             (2816, 256,  4096, 512),
    # Left block (y = 256..768): Bold sculptural 66 Westlake 66 facade emblem (3.00 : 1)
    "nw_corner_66_sign":      (0,    256,  1536, 768),
    # Large wordless architectural light compositions + smooth wine-burgundy B1OCK backdrop
    "editorial_warm_1":       (0,    768,  1536, 2048),
    "editorial_cool_2":       (1536, 512,  2816, 1280),
    "b1ock_backdrop":         (1536, 1280, 2816, 2048),
    "editorial_terracotta_3": (2816, 512,  4096, 2048),
}


def tile_uv(name, pad_px=4):
    """Return Blender-space UV box (u0, v_bot, u1, v_top) with pixel padding to prevent bleed."""
    x0, y0, x1, y1 = TILES[name]
    u0 = (x0 + pad_px) / W
    u1 = (x1 - pad_px) / W
    v_top = 1.0 - (y0 + pad_px) / H
    v_bot = 1.0 - (y1 - pad_px) / H
    return (u0, v_bot, u1, v_top)


def tile_aspect(name, pad_px=4):
    """Exact width/height pixel aspect ratio of the padded tile (guarantees 1:1 undistorted glyphs)."""
    x0, y0, x1, y1 = TILES[name]
    return ((x1 - x0) - 2 * pad_px) / max(1.0, (y1 - y0) - 2 * pad_px)


def _font(filename, size):
    from PIL import ImageFont
    for cand in (filename, "msyhbd.ttc", "simhei.ttf", "arialbd.ttf"):
        p = Path(r"C:\Windows\Fonts") / cand
        if p.is_file():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _draw_tracked(draw, x_center, y_center, text, font, fill, tracking=0, stroke_width=0, stroke_fill=None):
    widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    bbox = draw.textbbox((0, 0), text, font=font)
    h = bbox[3] - bbox[1]
    cx = x_center - total_w * 0.5
    cy = y_center - h * 0.5 - bbox[1]
    for ch, cw in zip(text, widths):
        draw.text(
            (cx, cy), ch, font=font, fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill if stroke_width > 0 else None,
        )
        cx += cw + tracking


def _draw_66_emblem(draw, cx, cy, scale=1.0, fill=(252, 254, 255, 255), outline_col=(92, 98, 108, 255)):
    """Draw the bold intertwined Westlake 66 double-6 ribbon mark seen on the NW terracotta curve."""
    r1 = int(98 * scale)
    w = max(10, int(30 * scale))
    ow = w + int(12 * scale)
    c1x, c1y = cx - int(66 * scale), cy + int(44 * scale)
    c2x, c2y = cx + int(64 * scale), cy - int(20 * scale)
    r2 = int(90 * scale)

    # Metallic silhouette rim first so white ribbon reads sharply over sunlit silver cells
    draw.ellipse([c1x - r1, c1y - r1, c1x + r1, c1y + r1], outline=outline_col, width=ow)
    draw.arc([c1x - r1, c1y - int(204 * scale), c1x + int(174 * scale), c1y + r1], 162, 322, fill=outline_col, width=ow)
    draw.ellipse([c2x - r2, c2y - r2, c2x + r2, c2y + r2], outline=outline_col, width=ow)
    draw.arc([c2x - r2, c2y - int(186 * scale), c2x + int(160 * scale), c2y + r2], 166, 318, fill=outline_col, width=ow)

    # Pure crisp white luminous ribbon faces
    draw.ellipse([c1x - r1, c1y - r1, c1x + r1, c1y + r1], outline=fill, width=w)
    draw.arc([c1x - r1, c1y - int(204 * scale), c1x + int(174 * scale), c1y + r1], 162, 322, fill=fill, width=w)
    # Interlace break around second 6
    draw.ellipse([c2x - r2, c2y - r2, c2x + r2, c2y + r2], outline=outline_col, width=ow)
    draw.ellipse([c2x - r2, c2y - r2, c2x + r2, c2y + r2], outline=fill, width=w)
    draw.arc([c2x - r2, c2y - int(186 * scale), c2x + int(160 * scale), c2y + r2], 166, 318, fill=fill, width=w)


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (24, 26, 30, 0))
    draw = ImageDraw.Draw(img)

    # 1. entry_main_bar (2048x256, 8:1): Freestanding backlit white letters (transparent background, NO black box!)
    x0, y0, x1, y1 = TILES["entry_main_bar"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 26, 30, 0))
    _draw_tracked(
        draw, x0 + 620, (y0 + y1) * 0.5, "恒隆广场",
        _font("msyhbd.ttc", 122), (252, 254, 255, 255),
        tracking=24, stroke_width=4, stroke_fill=(96, 102, 110, 255),
    )
    _draw_tracked(
        draw, x0 + 1430, (y0 + y1) * 0.5 + 4, "WESTLAKE 66",
        _font("segoeuib.ttf", 104), (248, 250, 255, 255),
        tracking=16, stroke_width=4, stroke_fill=(96, 102, 110, 255),
    )

    # 2. west_sub_entry (2048x256, 8:1): Freestanding warm-white letters over west sub-entrance canopy
    x0, y0, x1, y1 = TILES["west_sub_entry"]
    draw.rectangle([x0, y0, x1, y1], fill=(38, 34, 32, 0))
    _draw_tracked(
        draw, x0 + 640, (y0 + y1) * 0.5, "恒隆广场",
        _font("msyhbd.ttc", 112), (255, 246, 232, 255),
        tracking=22, stroke_width=3, stroke_fill=(90, 82, 74, 255),
    )
    _draw_tracked(
        draw, x0 + 1420, (y0 + y1) * 0.5 + 4, "WESTLAKE 66",
        _font("segoeuib.ttf", 96), (250, 242, 228, 255),
        tracking=14, stroke_width=3, stroke_fill=(90, 82, 74, 255),
    )

    # 3. nw_corner_66_sign (1536x512, 3:1): Bold sculptural 66 emblem + 恒隆广场 / WESTLAKE 66 (transparent bg)
    x0, y0, x1, y1 = TILES["nw_corner_66_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(28, 32, 36, 0))
    _draw_66_emblem(draw, x0 + 275, y0 + 265, scale=1.08, fill=(254, 255, 255, 255), outline_col=(76, 82, 92, 255))
    _draw_tracked(
        draw, x0 + 1005, y0 + 178, "恒隆广场",
        _font("msyhbd.ttc", 146), (254, 255, 255, 255),
        tracking=24, stroke_width=6, stroke_fill=(74, 80, 90, 255),
    )
    _draw_tracked(
        draw, x0 + 1005, y0 + 358, "WESTLAKE 66",
        _font("segoeuib.ttf", 102), (248, 252, 255, 255),
        tracking=16, stroke_width=5, stroke_fill=(74, 80, 90, 255),
    )

    # 4. descente_sign (1280x256, 5:1): Crisp backlit white DESCENTE (transparent cutout)
    x0, y0, x1, y1 = TILES["descente_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 28, 32, 0))
    _draw_tracked(
        draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "DESCENTE",
        _font("segoeuib.ttf", 124), (252, 254, 255, 255),
        tracking=34, stroke_width=3, stroke_fill=(70, 76, 84, 255),
    )

    # 5. b1ock_sign (1280x256, 5:1): Restrained crisp white B1OCK / SELECT STORE (transparent cutout)
    x0, y0, x1, y1 = TILES["b1ock_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(54, 14, 22, 0))
    _draw_tracked(
        draw, (x0 + x1) * 0.5, y0 + 96, "B1OCK",
        _font("segoeuib.ttf", 110), (252, 250, 252, 255),
        tracking=30, stroke_width=3, stroke_fill=(68, 20, 28, 255),
    )
    _draw_tracked(
        draw, (x0 + x1) * 0.5, y0 + 196, "SELECT STORE",
        _font("segoeuib.ttf", 46), (236, 230, 232, 255),
        tracking=22, stroke_width=2, stroke_fill=(68, 20, 28, 255),
    )

    # 6. b1ock_backdrop (1280x768): Smooth deep wine-burgundy interior wall (rich studio glow at night!)
    x0, y0, x1, y1 = TILES["b1ock_backdrop"]
    bh = y1 - y0
    for row_y in range(bh):
        t = row_y / max(1, bh - 1)
        # Subtle warm-top to deep-oxblood-bottom architectural studio lighting gradient
        r = int(106 - 38 * t)
        g = int(24 - 10 * t)
        b = int(34 - 12 * t)
        a = int(160 - 65 * t)
        draw.line([(x0, y0 + row_y), (x1 - 1, y0 + row_y)], fill=(r, g, b, a))

    # 7. editorial_warm_1 (1536x1280): Wordless warm travertine & light arches
    x0, y0, x1, y1 = TILES["editorial_warm_1"]
    draw.rectangle([x0, y0, x1, y1], fill=(162, 134, 106, 175))
    for i in range(6):
        t = i / 5.0
        col = (int(214 - 40 * t), int(184 - 48 * t), int(150 - 48 * t), 190)
        pad = 90 + i * 76
        draw.rectangle([x0 + pad, y0 + 110 + i * 48, x1 - pad, y1 - 80], fill=col)
    draw.ellipse([x0 + 420, y0 + 260, x1 - 420, y0 + 960], fill=(240, 222, 196, 205))
    draw.rectangle([x0 + 20, y0 + 20, x1 - 20, y1 - 20], outline=(82, 68, 56, 0), width=18)

    # 8. editorial_cool_2 (1280x768): Wordless cool slate/silver vertical architectural light ribs
    x0, y0, x1, y1 = TILES["editorial_cool_2"]
    draw.rectangle([x0, y0, x1, y1], fill=(108, 124, 138, 175))
    cols = 10
    col_w = (x1 - x0 - 120) // cols
    for c in range(cols):
        cx = x0 + 60 + c * col_w
        tint = 172 + (c % 3) * 16
        draw.rectangle([cx + 12, y0 + 50, cx + col_w - 12, y1 - 50], fill=(tint - 16, tint - 4, tint + 10, 190))
    draw.rectangle([x0 + 240, y0 + 180, x1 - 240, y1 - 180], fill=(220, 228, 236, 200))
    draw.rectangle([x0 + 20, y0 + 20, x1 - 20, y1 - 20], outline=(48, 56, 64, 0), width=16)

    # 9. editorial_terracotta_3 (1280x1536): Wordless amber-terracotta gallery light composition
    x0, y0, x1, y1 = TILES["editorial_terracotta_3"]
    draw.rectangle([x0, y0, x1, y1], fill=(138, 72, 42, 180))
    for k in range(4):
        bx0 = x0 + 110 + k * 270
        draw.rectangle([bx0, y0 + 140, bx0 + 220, y1 - 140], fill=(192, 116, 62, 195))
        draw.rectangle([bx0 + 32, y0 + 210, bx0 + 188, y1 - 210], fill=(238, 192, 140, 205))
    draw.rectangle([x0 + 20, y0 + 20, x1 - 20, y1 - 20], outline=(58, 36, 24, 0), width=18)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG, "PNG")

    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB").resize((1536, 768))
    alpha = img.getchannel("A").convert("RGB").resize((1536, 768))
    prev = Image.new("RGB", (1536, 1556), (18, 20, 24))
    prev.paste(rgb, (0, 0))
    prev.paste(alpha, (0, 788))
    prev.save(PREVIEW_PNG, "PNG")
    print(f"WROTE {OUT_PNG} ({img.size}, {OUT_PNG.stat().st_size} bytes)")
    print(f"WROTE {PREVIEW_PNG} ({prev.size})")


if __name__ == "__main__":
    build_atlas()
