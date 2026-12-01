"""Generate 4K RGBA storefront signage & editorial poster atlas for Guoda City Plaza.

RGB = crisp sRGB albedo/artwork for real Guoda City Plaza ground-floor brands & entrances
(matched to lm_guoda_corner_2017.jpg, underpass_guoda_street-543s_202112.jpg,
underpass_guoda_walk-678s_202112.jpg, baida_guoda_2020.jpg).
Alpha = Emissive Mask (0 = matte opaque architectural cladding backing, 255 = lit acrylic
letters/emblems, 180-235 = backlit editorial lightboxes & menu boards).

Usage:
    uv run --with pillow python Tools/blender/make_guoda_ground_atlas.py
"""
from pathlib import Path

W, H = 4096, 2048
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/landmarks/lm_guoda_city_plaza/T_Guoda_StorefrontAtlas.png"

# Pixel rectangles (x0, y0, x1, y1) in Pillow image space (top-left origin).
TILES = {
    # Row 0: Primary flagship fascia signs (1024 x 256 each)
    "gda_main_sign":       (0,    0,    1024, 256),
    "red_valentino_sign":  (1024, 0,    2048, 256),
    "y3_sign":             (2048, 0,    3072, 256),
    "starbucks_sign":      (3072, 0,    4096, 256),
    # Row 1: North street flagship signs (1024 x 256 each)
    "heytea_sign":         (0,    256,  1024, 512),
    "sephora_sign":        (1024, 256,  2048, 512),
    "it_sign":             (2048, 256,  3072, 512),
    "nio_sign":            (3072, 256,  4096, 512),
    # Row 2: East-South & NW lifestyle signs (1024 x 256 each)
    "lululemon_sign":      (0,    512,  1024, 768),
    "mstand_sign":         (1024, 512,  2048, 768),
    "popmart_sign":        (2048, 512,  3072, 768),
    "gda_cinema_sign":     (3072, 512,  4096, 768),
    # Row 3: Courtyard, secondary entrance, stripes & service (1024 x 256 each)
    "manner_sign":         (0,    768,  1024, 1024),
    "gda_sub_sign":        (1024, 768,  2048, 1024),
    "sephora_stripes":     (2048, 768,  3072, 1024),
    "service_plaque":      (3072, 768,  4096, 1024),
    # Bottom half: Full-height backlit editorial lightboxes, menu boards & lobby panels
    "poster_y3_left":      (0,    1024, 512,  2048),
    "poster_y3_right":     (512,  1024, 1024, 2048),
    "poster_ne_g_white":   (1024, 1024, 1536, 2048),
    "poster_ne_cyan":      (1536, 1024, 2048, 2048),
    "poster_starbucks":    (2048, 1024, 3072, 1536),
    "poster_heytea":       (2048, 1536, 3072, 2048),
    "poster_gda_lobby":    (3072, 1024, 4096, 1536),
    "poster_popmart":      (3072, 1536, 3584, 2048),
    "poster_nio":          (3584, 1536, 4096, 2048),
}


def tile_uv(name, pad_px=4):
    """Return Blender-space UV box (u0, v_bot, u1, v_top) with pixel padding to avoid bleed."""
    x0, y0, x1, y1 = TILES[name]
    u0 = (x0 + pad_px) / W
    u1 = (x1 - pad_px) / W
    v_top = 1.0 - (y0 + pad_px) / H
    v_bot = 1.0 - (y1 - pad_px) / H
    return (u0, v_bot, u1, v_top)


def _font(filename, size):
    from PIL import ImageFont
    p = Path(r"C:\Windows\Fonts") / filename
    return ImageFont.truetype(str(p), size)


def _draw_tracked(draw, x_center, y_center, text, font, fill, tracking=0):
    widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    bbox = draw.textbbox((0, 0), text, font=font)
    h = bbox[3] - bbox[1]
    cx = x_center - total_w * 0.5
    cy = y_center - h * 0.5 - bbox[1]
    for ch, cw in zip(text, widths):
        draw.text((cx, cy), ch, font=font, fill=fill)
        cx += cw + tracking


def _draw_centered(draw, x_center, y_center, text, font, fill):
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    draw.text((x_center - w * 0.5 - bbox[0], y_center - h * 0.5 - bbox[1]), text, font=font, fill=fill)


def _draw_gda_emblem(draw, x0, y0, size):
    """Authentic red geometric folded-ribbon GDA square emblem (baida_guoda_2020.jpg)."""
    draw.rectangle([x0, y0, x0 + size, y0 + size], fill=(214, 34, 38, 255))
    # Subtle dark diagonal geometric fold inside the red GDA mark
    m = int(size * 0.14)
    c = int(size * 0.50)
    draw.polygon([(x0 + m, y0 + m), (x0 + size - m, y0 + m), (x0 + c, y0 + c)], fill=(158, 20, 26, 255))
    draw.polygon([(x0 + m, y0 + size - m), (x0 + c, y0 + c), (x0 + size - m, y0 + size - m)], fill=(236, 56, 52, 255))
    draw.line([(x0 + m, y0 + m), (x0 + size - m, y0 + size - m)], fill=(28, 28, 34, 200), width=max(4, size // 18))
    draw.line([(x0 + size - m, y0 + m), (x0 + m, y0 + size - m)], fill=(248, 240, 236, 230), width=max(3, size // 24))


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (20, 24, 30, 0))
    draw = ImageDraw.Draw(img)

    # 1. gda_main_sign: Red GDA emblem + 国大城市广场 / G D A  P L A Z A
    x0, y0, x1, y1 = TILES["gda_main_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 24, 31, 0))
    _draw_gda_emblem(draw, x0 + 96, y0 + 50, 156)
    _draw_tracked(draw, x0 + 610, y0 + 96, "国大城市广场", _font("msyhbd.ttc", 86), (250, 248, 244, 255), tracking=14)
    _draw_tracked(draw, x0 + 610, y0 + 188, "GDA PLAZA", _font("segoeuib.ttf", 46), (236, 238, 242, 245), tracking=22)

    # 2. red_valentino_sign: Warm champagne-bronze (matched to GuodaChampagneMetal) + crisp ivory serif RED / VALENTINO
    x0, y0, x1, y1 = TILES["red_valentino_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(186, 170, 148, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 84, "RED", _font("georgiab.ttf", 58), (255, 252, 244, 255), tracking=16)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 166, "VALENTINO", _font("georgiab.ttf", 72), (255, 252, 244, 255), tracking=14)

    # 3. y3_sign: Pitch black matte + iconic bold glowing red Y-3
    x0, y0, x1, y1 = TILES["y3_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(13, 15, 18, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "Y-3", _font("arialbd.ttf", 142), (255, 42, 34, 255), tracking=12)

    # 4. starbucks_sign: Deep espresso charcoal + white STARBUCKS / RESERVE (drawn 5-pt star)
    x0, y0, x1, y1 = TILES["starbucks_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(22, 20, 19, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 96, "STARBUCKS", _font("segoeuib.ttf", 82), (248, 246, 242, 255), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5 + 36, y0 + 184, "R  ·  RESERVE", _font("segoeuib.ttf", 40), (222, 192, 140, 235), tracking=12)
    # Crisp 5-point Reserve star left of R
    import math as _m
    scx, scy, r_out, r_in = x0 + 286, y0 + 182, 22, 9
    star_pts = []
    for k in range(10):
        ang = -_m.pi * 0.5 + k * _m.pi / 5.0
        rr = r_out if k % 2 == 0 else r_in
        star_pts.append((scx + rr * _m.cos(ang), scy + rr * _m.sin(ang)))
    draw.polygon(star_pts, fill=(226, 196, 142, 240))

    # 5. heytea_sign: Minimalist white limestone + backlit cream lightbox with crisp dark HEYTEA 喜茶
    x0, y0, x1, y1 = TILES["heytea_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(232, 229, 222, 0))
    draw.rectangle([x0 + 140, y0 + 40, x1 - 140, y1 - 40], fill=(248, 246, 240, 215))
    draw.rectangle([x0 + 140, y0 + 40, x1 - 140, y1 - 40], outline=(32, 32, 34, 60), width=6)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 104, "HEYTEA", _font("segoeuib.ttf", 70), (24, 24, 26, 20), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 178, "喜 茶 热 麦", _font("msyhbd.ttc", 44), (42, 40, 38, 20), tracking=16)

    # 6. sephora_sign: Pitch black + iconic flame mark + crisp white SEPHORA
    x0, y0, x1, y1 = TILES["sephora_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(12, 14, 17, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 114, "SEPHORA", _font("segoeuib.ttf", 88), (252, 252, 254, 255), tracking=22)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 194, "丝 芙 兰", _font("msyhbd.ttc", 36), (218, 220, 226, 220), tracking=18)

    # 7. it_sign: Dark charcoal + iconic white i.t + THE GALLERY
    x0, y0, x1, y1 = TILES["it_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 23, 29, 0))
    _draw_centered(draw, x0 + 250, (y0 + y1) * 0.5 - 6, "i.t", _font("arialbd.ttf", 140), (252, 252, 254, 255))
    draw.line([(x0 + 410, y0 + 62), (x0 + 410, y1 - 62)], fill=(180, 184, 192, 200), width=5)
    _draw_tracked(draw, x0 + 685, y0 + 104, "THE GALLERY", _font("segoeuib.ttf", 48), (244, 246, 250, 245), tracking=10)
    _draw_tracked(draw, x0 + 685, y0 + 168, "HANGZHOU GDA", _font("segoeui.ttf", 32), (195, 202, 212, 210), tracking=12)

    # 8. nio_sign: Pure white backlit architectural gallery + sky-blue/dark NIO 蔚来
    x0, y0, x1, y1 = TILES["nio_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(238, 240, 242, 0))
    draw.rectangle([x0 + 110, y0 + 38, x1 - 110, y1 - 38], fill=(246, 249, 252, 210))
    # Horizon arc emblem
    ex, ey = x0 + 240, y0 + 128
    draw.arc([ex - 64, ey - 58, ex + 64, ey + 24], 200, 340, fill=(28, 128, 214, 180), width=12)
    draw.polygon([(ex, ey - 4), (ex - 54, ey + 46), (ex - 28, ey + 46), (ex, ey + 18), (ex + 28, ey + 46), (ex + 54, ey + 46)],
                 fill=(32, 40, 52, 60))
    _draw_tracked(draw, x0 + 530, y0 + 124, "NIO", _font("segoeuib.ttf", 84), (26, 32, 42, 40), tracking=22)
    _draw_tracked(draw, x0 + 760, y0 + 128, "蔚来空间", _font("msyhbd.ttc", 48), (44, 52, 64, 40), tracking=8)

    # 9. lululemon_sign: Warm white architectural portal + red circle emblem + lululemon
    x0, y0, x1, y1 = TILES["lululemon_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(236, 234, 228, 0))
    draw.rectangle([x0 + 120, y0 + 44, x1 - 120, y1 - 44], fill=(250, 248, 244, 210))
    cx, cy = x0 + 235, y0 + 128
    draw.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(206, 26, 38, 255))
    draw.arc([cx - 32, cy - 30, cx + 32, cy + 44], 205, 335, fill=(255, 255, 255, 255), width=11)
    _draw_tracked(draw, x0 + 585, y0 + 126, "lululemon", _font("segoeuib.ttf", 72), (32, 30, 30, 40), tracking=6)

    # 10. mstand_sign: Concrete dark charcoal + crisp bold white M Stand
    x0, y0, x1, y1 = TILES["mstand_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(32, 34, 38, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "M Stand", _font("arialbd.ttf", 104), (250, 250, 250, 255), tracking=10)

    # 11. popmart_sign: Bright modern backlit plaque + red POP MART badge
    x0, y0, x1, y1 = TILES["popmart_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(242, 240, 236, 0))
    draw.rectangle([x0 + 140, y0 + 42, x1 - 140, y1 - 42], fill=(228, 34, 42, 250))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "POP MART", _font("impact.ttf", 108), (255, 255, 255, 255), tracking=14)

    # 12. gda_cinema_sign: Deep navy-charcoal + warm gold 纷腾电影生活馆
    x0, y0, x1, y1 = TILES["gda_cinema_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(18, 24, 34, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 96, "纷腾电影生活馆", _font("msyhbd.ttc", 74), (246, 212, 146, 255), tracking=12)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 186, "FUNTENG CINEMA · GDA", _font("segoeuib.ttf", 38), (222, 214, 198, 230), tracking=14)

    # 13. manner_sign: Warm off-white backlit plaque + MANNER COFFEE
    x0, y0, x1, y1 = TILES["manner_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(234, 231, 224, 0))
    draw.rectangle([x0 + 110, y0 + 44, x1 - 110, y1 - 44], fill=(248, 246, 240, 210))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 106, "MANNER", _font("segoeuib.ttf", 72), (24, 24, 24, 30), tracking=22)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 178, "C O F F E E", _font("segoeui.ttf", 36), (62, 58, 54, 30), tracking=16)

    # 14. gda_sub_sign: Secondary entrance GDA PLAZA sign
    x0, y0, x1, y1 = TILES["gda_sub_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 24, 31, 0))
    _draw_gda_emblem(draw, x0 + 130, y0 + 58, 140)
    _draw_tracked(draw, x0 + 590, y0 + 98, "国大城市广场", _font("msyhbd.ttc", 72), (248, 246, 242, 255), tracking=12)
    _draw_tracked(draw, x0 + 590, y0 + 180, "GDA PLAZA", _font("segoeuib.ttf", 40), (232, 236, 242, 240), tracking=20)

    # 15. sephora_stripes: Iconic bold matte black & white vertical stripes (opaque!)
    x0, y0, x1, y1 = TILES["sephora_stripes"]
    n_st = 8
    sw = (x1 - x0) // n_st
    for i in range(n_st):
        col = (16, 18, 22, 0) if i % 2 == 0 else (238, 240, 244, 0)
        draw.rectangle([x0 + i * sw, y0, x0 + (i + 1) * sw, y1], fill=col)

    # 16. service_plaque: Clean architectural service wayfinding plaque
    x0, y0, x1, y1 = TILES["service_plaque"]
    draw.rectangle([x0, y0, x1, y1], fill=(28, 32, 38, 0))
    draw.rectangle([x0 + 40, y0 + 32, x1 - 40, y1 - 32], outline=(110, 118, 128, 40), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 98, "国大城市广场 · 货流通道", _font("msyhbd.ttc", 48), (210, 214, 220, 75), tracking=8)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 172, "SERVICE & LOADING", _font("segoeuib.ttf", 34), (170, 178, 188, 65), tracking=14)

    # 17 & 18. Y-3 Flanking Backlit Editorial Fashion Lightboxes (crop_corner_ground.jpg exact mood!)
    for key, pose in (("poster_y3_left", 0), ("poster_y3_right", 1)):
        x0, y0, x1, y1 = TILES[key]
        for row in range(y0, y1, 8):
            t = (row - y0) / (y1 - y0)
            v = int(246 - 20 * t)
            draw.rectangle([x0, row, x1, min(y1, row + 8)], fill=(v, v + 2, min(255, v + 5), 225))
        cx = (x0 + x1) * 0.5
        # Sleek runway monochrome fashion silhouette (head, neck, tailored shoulders, flowing coat, legs)
        draw.ellipse([cx - 26, y0 + 150, cx + 26, y0 + 216], fill=(32, 34, 40, 145))
        draw.rectangle([cx - 11, y0 + 212, cx + 11, y0 + 244], fill=(42, 44, 50, 145))
        if pose == 0:
            # Long avant-garde asymmetric trench coat + wide trousers
            draw.polygon([
                (cx - 74, y0 + 246), (cx + 72, y0 + 244),
                (cx + 96, y0 + 490), (cx + 114, y0 + 780),
                (cx + 42, y0 + 795), (cx + 38, y0 + 950),
                (cx + 6, y0 + 950), (cx + 2, y0 + 790),
                (cx - 8, y0 + 790), (cx - 14, y0 + 950),
                (cx - 52, y0 + 950), (cx - 56, y0 + 775),
                (cx - 104, y0 + 760), (cx - 88, y0 + 470),
            ], fill=(22, 24, 30, 115))
            draw.polygon([(cx - 18, y0 + 252), (cx + 18, y0 + 252), (cx + 6, y0 + 420), (cx - 10, y0 + 420)], fill=(228, 232, 238, 210))
        else:
            # Oversized athletic parka + 3 signature Y-3 vertical stripes
            draw.polygon([
                (cx - 78, y0 + 248), (cx + 78, y0 + 248),
                (cx + 112, y0 + 520), (cx + 92, y0 + 710),
                (cx + 48, y0 + 715), (cx + 52, y0 + 950),
                (cx + 14, y0 + 950), (cx + 4, y0 + 720),
                (cx - 10, y0 + 720), (cx - 18, y0 + 950),
                (cx - 56, y0 + 950), (cx - 52, y0 + 710),
                (cx - 98, y0 + 695), (cx - 106, y0 + 505),
            ], fill=(26, 30, 36, 120))
            for ox in (44, 60, 76):
                draw.line([(cx + ox, y0 + 266), (cx + ox + 16, y0 + 690)], fill=(226, 230, 238, 215), width=8)
        _draw_tracked(draw, cx, y0 + 78, "Y-3", _font("arialbd.ttf", 48), (24, 26, 30, 160), tracking=6)
        _draw_tracked(draw, cx, y1 - 46, "YOHJI YAMAMOTO", _font("segoeui.ttf", 24), (48, 52, 58, 175), tracking=8)

    # 19. poster_ne_g_white: Exact match to crop_ne_2021_closeup.jpg (2 chic editorial figures + giant white 'G')
    x0, y0, x1, y1 = TILES["poster_ne_g_white"]
    for row in range(y0, y1, 8):
        t = (row - y0) / (y1 - y0)
        r = int(228 - 26 * t)
        g = int(225 - 24 * t)
        b = int(220 - 18 * t)
        draw.rectangle([x0, row, x1, min(y1, row + 8)], fill=(r, g, b, 195))
    # Left model (warm ochre camel coat)
    lx = x0 + 158
    draw.ellipse([lx - 24, y0 + 155, lx + 24, y0 + 218], fill=(64, 58, 52, 165))
    draw.polygon([
        (lx - 58, y0 + 236), (lx + 56, y0 + 236), (lx + 72, y0 + 760),
        (lx + 36, y0 + 765), (lx + 30, y0 + 945), (lx + 4, y0 + 945),
        (lx - 4, y0 + 765), (lx - 12, y0 + 945), (lx - 42, y0 + 945),
        (lx - 46, y0 + 760), (lx - 70, y0 + 755),
    ], fill=(196, 176, 122, 185))
    # Right model (slate denim overcoat)
    rx = x0 + 342
    draw.ellipse([rx - 26, y0 + 135, rx + 26, y0 + 202], fill=(54, 58, 66, 165))
    draw.polygon([
        (rx - 64, y0 + 220), (rx + 64, y0 + 224), (rx + 82, y0 + 780),
        (rx + 42, y0 + 785), (rx + 36, y0 + 955), (rx + 6, y0 + 955),
        (rx - 4, y0 + 785), (rx - 14, y0 + 955), (rx - 46, y0 + 955),
        (rx - 52, y0 + 780), (rx - 78, y0 + 775),
    ], fill=(92, 122, 152, 185))
    _draw_centered(draw, (x0 + x1) * 0.5, y0 + 575, "G", _font("arialbd.ttf", 360), (252, 252, 250, 235))

    # 20. poster_ne_cyan: Exact match to luminous cyan corner vertical lightbox in crop_ne_2021_closeup.jpg!
    x0, y0, x1, y1 = TILES["poster_ne_cyan"]
    for row in range(y0, y1, 8):
        t = (row - y0) / (y1 - y0)
        r = int(18 + 54 * (1 - abs(t - 0.5) * 1.4))
        g = int(158 + 70 * (1 - abs(t - 0.5) * 1.2))
        b = int(224 + 28 * (1 - abs(t - 0.5) * 1.2))
        draw.rectangle([x0, row, x1, min(y1, row + 8)], fill=(max(0, r), min(255, g), min(255, b), 240))
    cx = (x0 + x1) * 0.5
    draw.ellipse([cx - 150, y0 + 280, cx + 150, y0 + 580], outline=(235, 250, 255, 255), width=14)
    _draw_tracked(draw, cx, y0 + 430, "GDA", _font("segoeuib.ttf", 92), (250, 254, 255, 255), tracking=12)
    _draw_tracked(draw, cx, y0 + 670, "NEW SEASON", _font("segoeuib.ttf", 40), (235, 250, 255, 245), tracking=10)

    # 21. poster_starbucks: Warm coffee bar chalkboard menu
    x0, y0, x1, y1 = TILES["poster_starbucks"]
    draw.rectangle([x0, y0, x1, y1], fill=(28, 25, 22, 60))
    draw.rectangle([x0 + 26, y0 + 26, x1 - 26, y1 - 26], outline=(168, 134, 86, 175), width=6)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 82, "STARBUCKS RESERVE MENU", _font("segoeuib.ttf", 44), (238, 210, 158, 225), tracking=10)
    cols = [
        ("ESPRESSO", ["Flat White   38", "Caffe Latte  36", "Americano    32", "Caramel Mac  40"]),
        ("POUR OVER", ["Kenya AA     48", "Ethiopia     46", "Geisha Lot   68", "Cold Brew    42"]),
    ]
    for ci, (hdr, items) in enumerate(cols):
        bx = x0 + 110 + ci * 450
        draw.text((bx, y0 + 146), hdr, font=_font("segoeuib.ttf", 34), fill=(216, 178, 118, 220))
        for ri, line in enumerate(items):
            draw.text((bx, y0 + 206 + ri * 62), line, font=_font("segoeui.ttf", 30), fill=(238, 232, 220, 205))

    # 22. poster_heytea: Minimalist warm-stone tea & bakery menu board
    x0, y0, x1, y1 = TILES["poster_heytea"]
    draw.rectangle([x0, y0, x1, y1], fill=(242, 238, 228, 195))
    draw.rectangle([x0 + 30, y0 + 30, x1 - 30, y1 - 30], outline=(190, 182, 168, 120), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 90, "HEYTEA · 喜茶热麦", _font("msyhbd.ttc", 52), (34, 32, 30, 50), tracking=10)
    lines = ["多肉葡萄   28", "芝芝莓莓   30", "烤黑糖波波 22", "芋泥波波包 24"]
    for i, ln in enumerate(lines):
        bx = x0 + 120 + (i % 2) * 440
        by = y0 + 185 + (i // 2) * 115
        draw.text((bx, by), ln, font=_font("msyhbd.ttc", 38), fill=(52, 48, 44, 60))

    # 23. poster_gda_lobby: Bright upscale mall lobby directory & seasonal art showcase
    x0, y0, x1, y1 = TILES["poster_gda_lobby"]
    draw.rectangle([x0, y0, x1, y1], fill=(246, 242, 234, 225))
    draw.rectangle([x0 + 32, y0 + 32, x1 - 32, y1 - 32], outline=(186, 158, 116, 180), width=6)
    _draw_gda_emblem(draw, x0 + 92, y0 + 96, 118)
    _draw_tracked(draw, x0 + 560, y0 + 130, "国大城市广场", _font("msyhbd.ttc", 74), (28, 32, 40, 70), tracking=12)
    _draw_tracked(draw, x0 + 560, y0 + 210, "GDA PLAZA · 现代生活的艺术", _font("msyh.ttc", 36), (118, 96, 68, 90), tracking=8)
    floors = ["1F  奢尚服饰 / 旗舰咖啡", "2F  潮流美学 / 天桥连廊", "3F-6F 精致餐饮 / 生活方式", "7F-9F 纷腾电影生活馆"]
    for i, fl in enumerate(floors):
        bx = x0 + 96 + (i % 2) * 450
        by = y0 + 295 + (i // 2) * 86
        draw.text((bx, by), fl, font=_font("msyh.ttc", 30), fill=(54, 58, 66, 80))

    # 24. poster_popmart: Playful vivid art-toy showcase wall
    x0, y0, x1, y1 = TILES["poster_popmart"]
    draw.rectangle([x0, y0, x1, y1], fill=(252, 244, 224, 220))
    colors = [(238, 72, 82, 235), (68, 176, 232, 235), (248, 198, 56, 235), (156, 108, 228, 235)]
    for i, col in enumerate(colors):
        cx = x0 + 128 + (i % 2) * 256
        cy = y0 + 185 + (i // 2) * 185
        draw.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=col)
        draw.ellipse([cx - 24, cy - 28, cx + 24, cy + 20], fill=(255, 250, 244, 240))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 62, "POP MART", _font("impact.ttf", 62), (226, 36, 44, 245), tracking=6)

    # 25. poster_nio: Sleek minimalist NIO EV lifestyle showroom backdrop
    x0, y0, x1, y1 = TILES["poster_nio"]
    for row in range(y0, y1, 8):
        t = (row - y0) / (y1 - y0)
        r = int(228 - 44 * t)
        g = int(238 - 30 * t)
        b = int(248 - 16 * t)
        draw.rectangle([x0, row, x1, min(y1, row + 8)], fill=(r, g, b, 215))
    cx = (x0 + x1) * 0.5
    draw.arc([cx - 90, y0 + 120, cx + 90, y0 + 230], 200, 340, fill=(28, 128, 214, 235), width=14)
    _draw_tracked(draw, cx, y0 + 270, "NIO", _font("segoeuib.ttf", 84), (30, 38, 50, 100), tracking=20)
    _draw_tracked(draw, cx, y0 + 365, "BLUE SKY COMING", _font("segoeui.ttf", 30), (62, 84, 112, 130), tracking=8)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG, "PNG")
    print(f"WROTE {OUT_PNG} ({img.size}, {OUT_PNG.stat().st_size} bytes)")


if __name__ == "__main__":
    build_atlas()
