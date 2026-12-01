"""Generate 4K RGBA signage, real 1F flagship brands & curated art atlas for Hangzhou Center (lm_hangzhou_center).

Matched to real on-site & architect completion photography + verified Hangzhou Center 1F/2F street tenants:
- center_landscape_014_full_2024.jpg & lm_hz-center_street-night_undated.jpg:
  * Freestanding white backlit HC ribbed-C emblem + 杭州中心 / HANGZHOU CENTER (cantilever corner, west glass lobby, east/south podium, south tower)
  * Seamless deep royal-sapphire 2F facade band with HANGZHOU CENTER / BE CENTER BE YOURSELF (and matching clean sapphire flanks, zero stripes)
- Verified real Hangzhou Center 1F flagship tenants:
  * Vivienne Westwood Zhejiang Flagship (SE double-height corner, gold Saturn Orb + script + gilded salon backdrop)
  * MITHRIDATE (NW North Wing 1F pioneer fashion flagship)
  * % ΔRΔBICΔ (NW North Wing & Chamfer 1F minimalist Kyoto coffee flagship)
  * FUJIFILM X-SPACE (NW South Wing L104 — verified Exhibition East Rd 150 1F photography gallery & store)
  * M Stand MARKET (NW South Wing 1F Zhejiang first Market Concept coffee flagship)
  * ENG CONCEPT STATION, PARCOIN, AZABUYA 麻布屋, 裕莲茶楼 YULIAN TEA (East Zhongshan N Rd & North Huancheng N Rd 1F boutiques)
- lm_hz-center_twilight_2024.jpg & lm_hz-center_gp-05_2025.jpg & lm_hz-center_reverse_2024.jpg:
  * Four Seasons Hotel Hangzhou at Hangzhou Centre: gold tree emblem + FOUR SEASONS (entry granite wall & north tower crown)
- lm_hz-center_corner_2024.jpg & lm_hz-center_reverse-night_undated.jpg & center_landscape_004_full_2024.jpg:
  * Museum-grade contemporary exhibition posters (中心美术馆 · 艺起共潮生 / LIVING ART), arcade gallery lightboxes, and north cyan LED media screen.

Usage:
    uv run --with pillow python Tools/blender/make_hangzhou_center_atlas.py
"""
import math
from pathlib import Path

W, H = 4096, 2048
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/landmarks/lm_hangzhou_center/T_HangzhouCenter_SignAtlas.png"
PREVIEW_PNG = REPO / "Game/Saved/Setup/hangzhou_center_atlas_preview.png"

TILES = {
    # --- Cutout Identity Marks (rendered with M_CenterSignCutout, transparent bg A=0) ---
    "hc_cantilever_logo":      (0,    0,    1536, 512),   # 3.00 : 1  HC emblem + 杭州中心 / HANGZHOU CENTER
    "four_seasons_crown":      (1536, 0,    3328, 320),   # 5.60 : 1  Tree emblem + FOUR SEASONS (north tower crown)
    "hc_lobby_vertical":       (3328, 0,    4096, 384),   # 2.00 : 1  Stacked HC emblem + 杭州中心 (west lobby glass)
    "four_seasons_wall":       (1536, 320,  2816, 576),   # 5.00 : 1  Gold tree emblem + FOUR SEASONS (hotel granite wall)
    "vivienne_sign":           (2816, 384,  4096, 640),   # 5.00 : 1  Gold Orb + Vivienne Westwood (SE flagship cutout)

    # --- Real 1F Flagship Fascia Signs (rendered with M_GuodaSignAtlas, Alpha = emissive mask) ---
    "mithridate_sign":         (0,    512,  1024, 720),   # 4.92 : 1  MITHRIDATE · LONDON (NW North 1F)
    "arabica_sign":            (0,    720,  1024, 928),   # 4.92 : 1  % ΔRΔBICΔ (NW North / Chamfer 1F)
    "xspace_sign":             (1024, 576,  2048, 784),   # 4.92 : 1  FUJIFILM X-SPACE (NW South 1F L104)
    "mstand_sign":             (1024, 784,  2048, 992),   # 4.92 : 1  M Stand MARKET (NW South 1F)
    "eng_sign":                (2048, 640,  3072, 848),   # 4.92 : 1  ENG CONCEPT STATION (East / North 1F)
    "parcoin_sign":            (3072, 640,  4096, 848),   # 4.92 : 1  PARCOIN (North 1F)
    "azabuya_sign":            (2048, 848,  3072, 1056),  # 4.92 : 1  AZABUYA 麻布屋 (East / North 1F)
    "yulian_sign":             (3072, 848,  4096, 1056),  # 4.92 : 1  裕莲茶楼 YULIAN TEA (East / North 1F)

    # --- 2F Architectural Blue Glazed Wings & North LED Media Screen ---
    "plaza_blue_banner_l":     (0,    960,  1024, 1472),  # 2.00 : 1  Deep sapphire NW north wing HANGZHOU CENTER
    "plaza_blue_banner_r":     (1024, 992,  2048, 1504),  # 2.00 : 1  Deep cobalt NW south wing HANGZHOU CENTER
    "plaza_blue_clean":        (0,    1472, 512,  2048),  # 0.89 : 1  Seamless deep sapphire glazed flank (ZERO stripes!)
    "north_media_screen":      (2048, 1056, 3200, 1632),  # 2.00 : 1  North Huancheng N Rd architectural cyan media screen

    # --- Curated Exhibition Posters, Arcade Lightboxes & Luxury Salon Backdrops ---
    "art_poster_vertical":     (512,  1472, 1024, 2048),  # 0.89 : 1  East protruding box 中心美术馆 exhibition poster
    "art_poster_wide":         (1024, 1504, 2048, 1848),  # 2.98 : 1  East upper podium wide exhibition banner
    "arcade_gallery_a":        (3200, 1056, 3648, 1632),  # 0.78 : 1  Recessed arcade fashion/monochrome gallery lightbox
    "arcade_gallery_b":        (3648, 1056, 4096, 1632),  # 0.78 : 1  Recessed arcade 中心美术馆 LIVING ART lightbox
    "vw_salon_wall":           (2048, 1632, 3072, 2048),  # 2.46 : 1  Warm gilded heritage salon backdrop (Vivienne Westwood)
    "boutique_gallery_warm":   (3072, 1632, 4096, 2048),  # 2.46 : 1  Warm travertine & oak architectural showroom wall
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
    for cand in (filename, "msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf", "simhei.ttf"):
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


def _draw_hc_emblem(draw, cx, cy, size, fill=(252, 253, 255, 255), outline=(60, 64, 72, 255)):
    """Signature Hangzhou Center 4-bar + nested-C architectural monogram."""
    half = int(size * 0.5)
    bar_w = max(4, int(size * 0.055))
    gap = max(3, int(size * 0.042))
    x_start = cx - half
    for i in range(4):
        bx0 = x_start + i * (bar_w + gap)
        bx1 = bx0 + bar_w
        y_top = cy - half + int(size * (0.04 if i == 3 else 0.0))
        y_bot = cy + half - int(size * (0.04 if i == 3 else 0.0))
        draw.rectangle([bx0 - 2, y_top - 2, bx1 + 2, y_bot + 2], fill=outline)
        draw.rectangle([bx0, y_top, bx1, y_bot], fill=fill)
    arc_cx = cx + int(size * 0.08)
    for k in range(4):
        rad = int(half * (0.34 + 0.21 * k))
        w_arc = max(4, int(size * 0.052))
        box = [arc_cx - rad, cy - rad, arc_cx + rad, cy + rad]
        draw.arc(box, start=68, end=292, fill=outline, width=w_arc + 4)
        draw.arc(box, start=68, end=292, fill=fill, width=w_arc)


def _draw_fs_tree(draw, cx, cy, size, fill=(246, 212, 134, 255), outline=(52, 44, 34, 255)):
    """Minimalist Four Seasons stylized tree emblem."""
    r = int(size * 0.44)
    draw.ellipse([cx - int(r * 0.78) - 2, cy - r - 2, cx + int(r * 0.78) + 2, cy + int(r * 0.55) + 2], outline=outline, width=max(5, int(size * 0.08)))
    draw.ellipse([cx - int(r * 0.78), cy - r, cx + int(r * 0.78), cy + int(r * 0.55)], outline=fill, width=max(3, int(size * 0.055)))
    tw = max(4, int(size * 0.06))
    draw.line([(cx, cy - int(r * 0.72)), (cx, cy + int(r * 0.95))], fill=outline, width=tw + 3)
    draw.line([(cx, cy - int(r * 0.72)), (cx, cy + int(r * 0.95))], fill=fill, width=tw)
    for dy, spread in ((-0.38, 0.42), (-0.08, 0.56), (0.20, 0.40)):
        by = cy + int(r * dy)
        sx = int(r * spread)
        draw.line([(cx, by), (cx - sx, by - int(r * 0.24))], fill=fill, width=max(2, tw - 1))
        draw.line([(cx, by), (cx + sx, by - int(r * 0.24))], fill=fill, width=max(2, tw - 1))


def _draw_orb(draw, cx, cy, size, fill=(248, 212, 124, 255), outline=(44, 34, 20, 255)):
    """Signature Vivienne Westwood Saturn Orb emblem."""
    r = int(size * 0.30)
    w = max(3, int(size * 0.055))
    draw.line([(cx, cy - r - int(size * 0.24)), (cx, cy - r + 2)], fill=outline, width=w + 3)
    draw.line([(cx - int(size * 0.14), cy - r - int(size * 0.14)), (cx + int(size * 0.14), cy - r - int(size * 0.14))], fill=outline, width=w + 3)
    draw.line([(cx, cy - r - int(size * 0.24)), (cx, cy - r + 2)], fill=fill, width=w)
    draw.line([(cx - int(size * 0.14), cy - r - int(size * 0.14)), (cx + int(size * 0.14), cy - r - int(size * 0.14))], fill=fill, width=w)
    draw.ellipse([cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2], outline=outline, width=w + 3)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fill, width=w)
    rx, ry = int(size * 0.64), int(size * 0.21)
    draw.ellipse([cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2], outline=outline, width=w + 3)
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=fill, width=w)


def _v_gradient(draw, x0, y0, x1, y1, top_rgba, bot_rgba):
    h = max(1, y1 - y0 - 1)
    for row in range(y1 - y0):
        t = row / h
        col = tuple(int(a + (b - a) * t) for a, b in zip(top_rgba, bot_rgba))
        draw.line([(x0, y0 + row), (x1 - 1, y0 + row)], fill=col)


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (22, 24, 30, 0))
    draw = ImageDraw.Draw(img)

    # ==================================================================
    # A. CUTOUT IDENTITY MARKS (A=0 background, A=255 letters)
    # ==================================================================
    x0, y0, x1, y1 = TILES["hc_cantilever_logo"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 26, 30, 0))
    _draw_hc_emblem(draw, x0 + 295, y0 + 256, 330)
    _draw_tracked(draw, x0 + 1015, y0 + 150, "杭州中心", _font("msyhbd.ttc", 150), (252, 253, 255, 255), tracking=22, stroke_width=5, stroke_fill=(62, 66, 74, 255))
    _draw_tracked(draw, x0 + 1015, y0 + 302, "HANGZHOU", _font("segoeuib.ttf", 88), (246, 248, 255, 255), tracking=14, stroke_width=4, stroke_fill=(62, 66, 74, 255))
    _draw_tracked(draw, x0 + 1015, y0 + 398, "CENTER", _font("segoeuib.ttf", 84), (246, 248, 255, 255), tracking=24, stroke_width=4, stroke_fill=(62, 66, 74, 255))

    x0, y0, x1, y1 = TILES["four_seasons_crown"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 24, 30, 0))
    _draw_fs_tree(draw, x0 + 210, (y0 + y1) * 0.5, 200, fill=(250, 246, 234, 255), outline=(48, 54, 62, 255))
    _draw_tracked(draw, x0 + 1050, (y0 + y1) * 0.5, "FOUR SEASONS", _font("georgia.ttf", 118), (252, 248, 238, 255), tracking=18, stroke_width=4, stroke_fill=(48, 54, 62, 255))

    x0, y0, x1, y1 = TILES["hc_lobby_vertical"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 26, 30, 0))
    _draw_hc_emblem(draw, (x0 + x1) * 0.5, y0 + 112, 146)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 236, "杭州中心", _font("msyhbd.ttc", 68), (252, 253, 255, 255), tracking=14, stroke_width=3, stroke_fill=(62, 66, 74, 255))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 318, "HANGZHOU CENTER", _font("segoeuib.ttf", 40), (244, 248, 255, 255), tracking=8, stroke_width=2, stroke_fill=(62, 66, 74, 255))

    x0, y0, x1, y1 = TILES["four_seasons_wall"]
    draw.rectangle([x0, y0, x1, y1], fill=(26, 22, 18, 0))
    _draw_fs_tree(draw, x0 + 170, (y0 + y1) * 0.5, 168)
    _draw_tracked(draw, x0 + 760, (y0 + y1) * 0.5, "FOUR SEASONS", _font("georgia.ttf", 84), (248, 214, 134, 255), tracking=14, stroke_width=3, stroke_fill=(56, 42, 22, 255))

    x0, y0, x1, y1 = TILES["vivienne_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 20, 16, 0))
    _draw_orb(draw, (x0 + x1) * 0.5, y0 + 78, 112)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 188, "Vivienne Westwood", _font("georgiai.ttf", 88), (248, 216, 134, 255), tracking=6, stroke_width=3, stroke_fill=(52, 38, 18, 255))

    # ==================================================================
    # B. REAL HANGZHOU CENTER 1F FLAGSHIP FASCIA SIGNS (M_GuodaSignAtlas)
    # ==================================================================
    # 1. MITHRIDATE (deep obsidian matte + glowing champagne-ivory luxury serif)
    x0, y0, x1, y1 = TILES["mithridate_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(18, 19, 23, 0))
    draw.rectangle([x0 + 22, y0 + 18, x1 - 22, y1 - 18], outline=(168, 146, 108, 130), width=3)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 86, "MITHRIDATE", _font("georgia.ttf", 72), (252, 244, 226, 255), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 158, "LONDON  ·  HANGZHOU", _font("segoeui.ttf", 28), (218, 196, 158, 210), tracking=14)

    # 2. % Arabica (minimalist backlit warm-white Kyoto lightbox + crisp dark %)
    x0, y0, x1, y1 = TILES["arabica_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(236, 234, 228, 0))
    draw.rectangle([x0 + 68, y0 + 26, x1 - 68, y1 - 26], fill=(252, 250, 246, 225))
    draw.rectangle([x0 + 68, y0 + 26, x1 - 68, y1 - 26], outline=(42, 42, 44, 40), width=4)
    # Iconic % emblem (two crisp circles + diagonal slash)
    pcx, pcy = x0 + 215, (y0 + y1) * 0.5
    draw.ellipse([pcx - 44, pcy - 44, pcx - 10, pcy - 10], outline=(24, 24, 26, 25), width=10)
    draw.ellipse([pcx + 10, pcy + 10, pcx + 44, pcy + 44], outline=(24, 24, 26, 25), width=10)
    draw.line([(pcx - 36, pcy + 44), (pcx + 36, pcy - 44)], fill=(24, 24, 26, 25), width=11)
    _draw_tracked(draw, x0 + 615, (y0 + y1) * 0.5, "ARABICA", _font("segoeuib.ttf", 78), (24, 24, 26, 25), tracking=22)

    # 3. FUJIFILM X-SPACE (verified L104 Exhibition East Rd 150! Matte graphite + red accent + crisp white)
    x0, y0, x1, y1 = TILES["xspace_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(22, 24, 28, 0))
    draw.rectangle([x0 + 78, y0 + 64, x0 + 96, y1 - 64], fill=(214, 34, 42, 255))
    _draw_tracked(draw, x0 + 305, (y0 + y1) * 0.5, "FUJIFILM", _font("arialbd.ttf", 54), (246, 248, 250, 245), tracking=8)
    draw.line([(x0 + 505, y0 + 54), (x0 + 505, y1 - 54)], fill=(150, 156, 166, 180), width=4)
    _draw_tracked(draw, x0 + 735, y0 + 82, "X-SPACE", _font("segoeuib.ttf", 64), (255, 255, 255, 255), tracking=10)
    _draw_tracked(draw, x0 + 735, y0 + 148, "富士影像共享空间", _font("msyhbd.ttc", 28), (210, 214, 222, 215), tracking=6)

    # 4. M Stand MARKET (verified Zhejiang first concept flagship at Hangzhou Center 1F!)
    x0, y0, x1, y1 = TILES["mstand_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(32, 34, 38, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 86, "M Stand", _font("arialbd.ttf", 84), (252, 252, 254, 255), tracking=10)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 162, "MARKET  CONCEPT  STORE", _font("segoeuib.ttf", 26), (214, 218, 224, 210), tracking=12)

    # 5. ENG CONCEPT STATION (futuristic brushed titanium + bold geometric white)
    x0, y0, x1, y1 = TILES["eng_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(26, 28, 34, 0))
    _draw_tracked(draw, x0 + 240, (y0 + y1) * 0.5, "ENG", _font("impact.ttf", 104), (252, 254, 255, 255), tracking=12)
    draw.line([(x0 + 408, y0 + 48), (x0 + 408, y1 - 48)], fill=(180, 188, 198, 200), width=4)
    _draw_tracked(draw, x0 + 690, y0 + 80, "CONCEPT STATION", _font("segoeuib.ttf", 44), (242, 246, 252, 245), tracking=8)
    _draw_tracked(draw, x0 + 690, y0 + 142, "HANGZHOU CENTER", _font("segoeui.ttf", 26), (192, 200, 212, 205), tracking=12)

    # 6. PARCOIN (warm architectural travertine backlit plaque + bold dark typography)
    x0, y0, x1, y1 = TILES["parcoin_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(224, 216, 202, 0))
    draw.rectangle([x0 + 82, y0 + 28, x1 - 82, y1 - 28], fill=(248, 244, 236, 220))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "PARCOIN", _font("segoeuib.ttf", 82), (28, 26, 24, 30), tracking=24)

    # 7. AZABUYA 麻布屋 (warm Japanese patisserie ivory/walnut + vermilion seal)
    x0, y0, x1, y1 = TILES["azabuya_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(232, 224, 210, 0))
    draw.rectangle([x0 + 64, y0 + 26, x1 - 64, y1 - 26], fill=(250, 246, 238, 215))
    draw.ellipse([x0 + 132, y0 + 58, x0 + 224, y0 + 150], fill=(188, 44, 38, 240))
    _draw_tracked(draw, x0 + 178, y0 + 104, "麻", _font("msyhbd.ttc", 48), (252, 248, 242, 255))
    _draw_tracked(draw, x0 + 595, y0 + 82, "AZABUYA", _font("georgia.ttf", 62), (38, 32, 28, 35), tracking=16)
    _draw_tracked(draw, x0 + 595, y0 + 148, "麻 布 屋  ·  GELATO", _font("msyhbd.ttc", 30), (112, 82, 58, 45), tracking=10)

    # 8. 裕莲茶楼 YULIAN TEA (verified Hangzhou Center flagship tea house — deep espresso & warm gold/amber)
    x0, y0, x1, y1 = TILES["yulian_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(38, 24, 18, 0))
    draw.rectangle([x0 + 26, y0 + 20, x1 - 26, y1 - 20], outline=(218, 172, 102, 180), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 82, "裕 莲 茶 楼", _font("msyhbd.ttc", 68), (248, 214, 148, 255), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 154, "YULIAN TEA HOUSE  ·  EST. 2019", _font("segoeui.ttf", 26), (222, 186, 128, 215), tracking=10)

    # ==================================================================
    # C. 2F SEAMLESS SAPPHIRE ARCHITECTURAL BLUE BAND & NORTH MEDIA SCREEN
    # ==================================================================
    def _draw_sapphire_glass_bg(x0, y0, x1, y1, top_col, bot_col, n_panes):
        _v_gradient(draw, x0, y0, x1, y1, top_col, bot_col)
        # Subtle glass reflection sheen & crisp fine architectural glazing joints (NO ugly wide stripes!)
        w_t = x1 - x0
        h_t = y1 - y0
        for row in range(0, h_t, 4):
            t = row / max(1, h_t)
            # Soft sky reflection band near top of glass
            if t < 0.25:
                boost = int(16 * (1.0 - t / 0.25))
                draw.line([(x0, y0 + row), (x1 - 1, y0 + row)], fill=(
                    min(255, top_col[0] + boost),
                    min(255, top_col[1] + boost + 4),
                    min(255, top_col[2] + boost + 8),
                    top_col[3],
                ), width=4)
        for k in range(1, n_panes):
            lx = x0 + int(w_t * k / n_panes)
            draw.line([(lx, y0), (lx, y1)], fill=(120, 148, 218, 120), width=3)

    x0, y0, x1, y1 = TILES["plaza_blue_banner_l"]
    _draw_sapphire_glass_bg(x0, y0, x1, y1, (36, 56, 152, 145), (22, 36, 118, 125), 4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 216, "HANGZHOU CENTER", _font("segoeuib.ttf", 58), (250, 252, 255, 250), tracking=10)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 286, "BE CENTER BE YOURSELF", _font("segoeuib.ttf", 24), (222, 232, 252, 225), tracking=8)

    x0, y0, x1, y1 = TILES["plaza_blue_banner_r"]
    _draw_sapphire_glass_bg(x0, y0, x1, y1, (36, 56, 152, 145), (22, 36, 118, 125), 4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 216, "HANGZHOU CENTER", _font("segoeuib.ttf", 58), (250, 252, 255, 250), tracking=10)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 286, "BE CENTER BE YOURSELF", _font("segoeuib.ttf", 24), (222, 232, 252, 225), tracking=8)

    # Seamless pure sapphire blue flank (identical color to banners with ZERO cartoon stripes!)
    x0, y0, x1, y1 = TILES["plaza_blue_clean"]
    _draw_sapphire_glass_bg(x0, y0, x1, y1, (36, 56, 152, 145), (22, 36, 118, 125), 2)

    # North facade architectural cyan-cobalt LED media screen (004_full_2024.jpg)
    x0, y0, x1, y1 = TILES["north_media_screen"]
    _v_gradient(draw, x0, y0, x1, y1, (54, 148, 218, 220), (26, 86, 168, 200))
    for band in range(7):
        pts = []
        base_y = y0 + 96 + band * 68
        for step in range(32):
            t = step / 31.0
            px = x0 + int(t * (x1 - x0))
            py = base_y + int(36 * math.sin(t * math.pi * 2.4 + band * 0.65))
            pts.append((px, py))
        col = (108 + band * 18, 198 + band * 8, 246, 230)
        draw.line(pts, fill=col, width=18)
    draw.ellipse([x0 + 300, y0 + 90, x0 + 852, y0 + 486], outline=(224, 246, 255, 230), width=8)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5 - 14, "HANGZHOU CENTER", _font("segoeuib.ttf", 52), (248, 252, 255, 250), tracking=12)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5 + 48, "西 湖 潮 声  ·  LIVING ART", _font("msyhbd.ttc", 26), (220, 242, 255, 230), tracking=10)

    # ==================================================================
    # D. CURATED CONTEMPORARY EXHIBITION POSTERS & SALON BACKDROPS
    # ==================================================================
    # 1. art_poster_vertical (512x576): Refined crimson-burgundy museum poster (corner_2024 & reverse-night!)
    x0, y0, x1, y1 = TILES["art_poster_vertical"]
    _v_gradient(draw, x0, y0, x1, y1, (86, 42, 52, 185), (34, 18, 24, 165))
    # Architectural chiaroscuro light folds (inspired by actual "艺起共潮生" sculpture poster in reverse-night!)
    for i in range(9):
        t = i / 8.0
        ox = x0 + 90 + int(330 * t)
        rad_x = int(58 + 26 * math.sin(t * math.pi))
        rad_y = int(175 + 45 * math.cos(t * math.pi * 1.5))
        c_r = int(124 + 86 * math.sin(t * math.pi))
        c_g = int(72 + 64 * math.sin(t * math.pi))
        c_b = int(68 + 52 * math.sin(t * math.pi))
        draw.ellipse([ox - rad_x, y0 + 295 - rad_y, ox + rad_x, y0 + 295 + rad_y], fill=(c_r, c_g, c_b, 195))
    draw.rectangle([x0 + 22, y0 + 22, x1 - 22, y1 - 22], outline=(218, 188, 166, 200), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 92, "艺 起 共 潮 生", _font("msyhbd.ttc", 42), (248, 236, 224, 245), tracking=8)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 144, "CENTER ART MUSEUM", _font("segoeuib.ttf", 20), (224, 196, 176, 215), tracking=6)
    _draw_tracked(draw, (x0 + x1) * 0.5, y1 - 54, "HANGZHOU CENTER  ·  L3", _font("segoeui.ttf", 18), (220, 194, 178, 210), tracking=6)

    # 2. art_poster_wide (1024x344): Refined warm bronze/amber wide gallery banner (reverse-night top right!)
    x0, y0, x1, y1 = TILES["art_poster_wide"]
    _v_gradient(draw, x0, y0, x1, y1, (72, 42, 28, 185), (34, 20, 14, 165))
    for k in range(12):
        t = k / 11.0
        px = x0 + 80 + int(860 * t)
        h_wave = int(110 * (0.4 + 0.6 * math.sin(t * math.pi * 2.0 + 0.5) ** 2))
        col = (int(142 + 62 * math.sin(t * math.pi)), int(88 + 44 * math.sin(t * math.pi)), int(52 + 28 * math.sin(t * math.pi)), 195)
        draw.ellipse([px - 68, (y0 + y1) // 2 - h_wave, px + 68, (y0 + y1) // 2 + h_wave], fill=col)
    draw.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=(222, 186, 142, 190), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5 - 24, "艺 起 共 潮 生", _font("msyhbd.ttc", 64), (252, 238, 216, 245), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5 + 48, "HANGZHOU CENTER  ·  CONTEMPORARY EXHIBITION", _font("segoeuib.ttf", 22), (226, 198, 164, 215), tracking=8)

    # 3. arcade_gallery_a (448x576): Sculptural architectural light-and-arch fashion exhibition poster
    from PIL import ImageFilter
    x0, y0, x1, y1 = TILES["arcade_gallery_a"]
    _v_gradient(draw, x0, y0, x1, y1, (238, 232, 222, 210), (196, 186, 172, 190))
    cx = (x0 + x1) * 0.5
    # Layered minimalist travertine & bronze architectural perspective arches
    for k, (pw, ph, col) in enumerate([
        (165, 360, (172, 154, 134, 195)),
        (128, 305, (124, 108, 92, 185)),
        (92, 245, (72, 62, 54, 170)),
        (56, 180, (246, 226, 192, 230)),
    ]):
        by = y1 - 36
        draw.rectangle([cx - pw, by - ph + pw, cx + pw, by], fill=col)
        draw.ellipse([cx - pw, by - ph, cx + pw, by - ph + 2 * pw], fill=col)
    draw.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=(146, 132, 114, 185), width=4)
    _draw_tracked(draw, cx, y0 + 58, "HANGZHOU CENTER", _font("segoeuib.ttf", 24), (42, 38, 34, 165), tracking=6)
    _draw_tracked(draw, cx, y0 + 92, "ARCHITECTURAL EDIT", _font("segoeui.ttf", 18), (98, 86, 74, 165), tracking=5)

    # 4. arcade_gallery_b (448x576): Warm golden-amber contemporary art exhibition lightbox for recessed arcade
    x0, y0, x1, y1 = TILES["arcade_gallery_b"]
    _v_gradient(draw, x0, y0, x1, y1, (56, 42, 34, 190), (26, 20, 18, 175))
    cx, cy = (x0 + x1) * 0.5, y0 + 300
    for k in range(5):
        r = 152 - k * 24
        col = (182 + k * 15, 132 + k * 18, 78 + k * 16, 205 + k * 8)
        draw.ellipse([cx - r, cy - int(r * 1.15), cx + r, cy + int(r * 1.15)], outline=col, width=14)
    draw.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill=(248, 224, 176, 235))
    draw.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=(216, 184, 136, 190), width=4)
    _draw_tracked(draw, cx, y0 + 62, "中 心 美 术 馆", _font("msyhbd.ttc", 34), (250, 232, 198, 245), tracking=8)
    _draw_tracked(draw, cx, y0 + 104, "LIVING ART  ·  L3", _font("segoeuib.ttf", 18), (222, 194, 152, 220), tracking=6)
    _draw_tracked(draw, cx, y1 - 46, "BE CENTER BE YOURSELF", _font("segoeui.ttf", 16), (210, 186, 152, 210), tracking=4)

    # 5. vw_salon_wall (1024x416): Warm gilded heritage salon interior wall with soft blurred lighting
    x0, y0, x1, y1 = TILES["vw_salon_wall"]
    vw_sub = Image.new("RGBA", (x1 - x0, y1 - y0), (192, 152, 98, 180))
    vd = ImageDraw.Draw(vw_sub)
    _v_gradient(vd, 0, 0, x1 - x0, y1 - y0, (226, 188, 132, 200), (132, 96, 56, 155))
    n_bay = 6
    bw = (x1 - x0 - 48) // n_bay
    for b in range(n_bay):
        bx0 = 24 + b * bw
        cx_b = bx0 + bw // 2
        vd.ellipse([cx_b - bw // 2, 12, cx_b + bw // 2, 240], fill=(252, 228, 178, 225))
    vw_sub = vw_sub.filter(ImageFilter.GaussianBlur(radius=14))
    vd = ImageDraw.Draw(vw_sub)
    for b in range(n_bay):
        bx0 = 24 + b * bw
        vd.rectangle([bx0 + 10, 24, bx0 + bw - 10, (y1 - y0) - 24], outline=(146, 108, 60, 150), width=4)
        vd.line([(bx0 + 14, (y1 - y0) - 110), (bx0 + bw - 14, (y1 - y0) - 110)], fill=(138, 102, 58, 145), width=3)
    img.paste(vw_sub, (x0, y0))

    # 6. boutique_gallery_warm (1024x416): Softly wall-washed warm travertine showroom wall (Gaussian blurred pools!)
    x0, y0, x1, y1 = TILES["boutique_gallery_warm"]
    bg_sub = Image.new("RGBA", (x1 - x0, y1 - y0), (218, 196, 166, 190))
    bd = ImageDraw.Draw(bg_sub)
    _v_gradient(bd, 0, 0, x1 - x0, y1 - y0, (246, 228, 198, 215), (168, 144, 116, 165))
    for k in range(5):
        sx = 104 + k * 204
        bd.ellipse([sx - 86, -40, sx + 86, 250], fill=(255, 244, 222, 232))
    bg_sub = bg_sub.filter(ImageFilter.GaussianBlur(radius=24))
    bd = ImageDraw.Draw(bg_sub)
    for r in range(1, 5):
        ry = (y1 - y0) * r // 5
        bd.line([(0, ry), (x1 - x0, ry)], fill=(166, 146, 122, 150), width=2)
    for c in range(1, 8):
        cx_l = (x1 - x0) * c // 8
        bd.line([(cx_l, 0), (cx_l, y1 - y0)], fill=(172, 152, 128, 150), width=2)
    img.paste(bg_sub, (x0, y0))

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
