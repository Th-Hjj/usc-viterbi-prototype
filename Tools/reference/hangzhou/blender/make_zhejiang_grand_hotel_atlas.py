"""Generate refined 4K RGBA architectural signage atlas for Zhejiang Grand Hotel (lm_zhejiang_grand_hotel).

Design philosophy: Minimalist, atmospheric, quiet-luxury architectural signage —
ZERO cartoon 2D clipart, ZERO cluttered menus, ZERO flat painted fake shelves!
All interior richness comes from pure 3D architectural geometry, real materials, and warm Lumen GI light & shadow.

Usage:
    uv run --with pillow python Tools/blender/make_zhejiang_grand_hotel_atlas.py
"""
import math
from pathlib import Path

W, H = 4096, 1536
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/landmarks/lm_zhejiang_grand_hotel/T_ZhejiangGrandHotel_SignAtlas.png"
PREVIEW_PNG = REPO / "Game/Saved/Setup/zhejiang_grand_hotel_atlas_preview.png"

TILES = {
    # --- Cutout Identity Marks (M_CenterSignCutout, A=0 bg, A=255 crisp bright glyphs) ---
    "canopy_hotel_cutout":   (0,    0,    1536, 384),   # 4.00 : 1  浙江大酒店 / ZHEJIANG GRAND HOTEL
    "crown_char_0":          (1536, 0,    2016, 480),   # 1.00 : 1  浙
    "crown_char_1":          (2016, 0,    2496, 480),   # 1.00 : 1  江
    "crown_char_2":          (2496, 0,    2976, 480),   # 1.00 : 1  大
    "crown_char_3":          (2976, 0,    3456, 480),   # 1.00 : 1  酒
    "crown_char_4":          (3456, 0,    3936, 480),   # 1.00 : 1  店
    "zara_cutout":           (0,    384,  1024, 640),   # 4.00 : 1  ZARA minimalist white serif cutout
    "kfc_cn_cutout":         (1024, 384,  1536, 640),   # 2.00 : 1  肯德基 glowing white cutout

    # --- Restrained Minimalist Brand Fascias & Blade Signs (M_GuodaSignAtlas) ---
    "kfc_corner_lightbox":   (0,    640,  768,  1280),  # 1.20 : 1  Clean iconic red/white KFC corner lightbox
    "zhechen_wine_sign":     (768,  640,  1152, 1280),  # 0.60 : 1  Quiet dark-burgundy vertical 浙晨烟酒
    "tea_bar_vertical":      (1152, 640,  1536, 1280),  # 0.60 : 1  Quiet deep-jade vertical 西湖茶舍
    "hotel_address_plaque":  (1536, 480,  2048, 768),   # 1.78 : 1  延安路 595 号 · 浙江大酒店
    "hotel_deli_sign":       (2048, 480,  3072, 736),   # 4.00 : 1  静余轩 · PATISSERIE (minimalist)
    "hotel_cafe_sign":       (3072, 480,  4096, 736),   # 4.00 : 1  HOTEL CAFÉ (understated)
    "silk_boutique_sign":    (1536, 768,  2560, 1024),  # 4.00 : 1  杭城丝绸 · SILK GALLERY (quiet ivory)
    "lawson_sign":           (2560, 768,  3584, 1024),  # 4.00 : 1  LAWSON 罗森 (clean architectural blue bar)
    "west_lobby_sign":       (3584, 768,  4096, 1024),  # 2.00 : 1  浙江宴会厅 · BANQUET
    "zara_fascia_sign":      (1536, 1024, 2304, 1280),  # 3.00 : 1  Minimalist matte charcoal ZARA
    "guming_tea_sign":       (2304, 1024, 3072, 1280),  # 3.00 : 1  西湖茶舍 · TEA HOUSE (restrained)
    "bookstore_sign":        (3072, 1024, 3712, 1280),  # 2.50 : 1  武林书房 · BOOKS
    "parking_sign":          (3712, 1024, 4096, 1280),  # 1.50 : 1  P 地下车库

    # --- Subtle Tonal Architectural Feature Wall (Lobby only — atmospheric champagne/umber gradient, zero clipart) ---
    "hotel_lobby_screen":    (0,    1280, 2048, 1536),  # Warm tonal champagne-gold & misty-stone lobby art screen
    "cool_diffuser_wall":    (2048, 1280, 4096, 1536),  # Clean soft frosted cool-white architectural light wall (Lawson)
}


def tile_uv(name, pad_px=4):
    x0, y0, x1, y1 = TILES[name]
    u0 = (x0 + pad_px) / W
    u1 = (x1 - pad_px) / W
    v_top = 1.0 - (y0 + pad_px) / H
    v_bot = 1.0 - (y1 - pad_px) / H
    return (u0, v_bot, u1, v_top)


def tile_aspect(name, pad_px=4):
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


def _draw_vertical(draw, x_center, y_top, y_bot, text, font, fill):
    n = len(text)
    if n == 0:
        return
    step = (y_bot - y_top) / n
    for i, ch in enumerate(text):
        cy = y_top + (i + 0.5) * step
        bbox = draw.textbbox((0, 0), ch, font=font)
        cw = bbox[2] - bbox[0]
        ch_h = bbox[3] - bbox[1]
        draw.text((x_center - cw * 0.5 - bbox[0], cy - ch_h * 0.5 - bbox[1]), ch, font=font, fill=fill)


def _v_gradient(draw, x0, y0, x1, y1, top_rgba, bot_rgba):
    h = max(1, y1 - y0 - 1)
    for row in range(y1 - y0):
        t = row / h
        c = tuple(int(top_rgba[k] * (1.0 - t) + bot_rgba[k] * t) for k in range(4))
        draw.line([(x0, y0 + row), (x1 - 1, y0 + row)], fill=c)


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. CUTOUT IDENTITY MARKS
    x0, y0, x1, y1 = TILES["canopy_hotel_cutout"]
    cx = (x0 + x1) * 0.5
    _draw_tracked(
        draw, cx, y0 + 138, "浙江大酒店",
        _font("msyhbd.ttc", 168), (255, 252, 246, 255),
        tracking=44, stroke_width=6, stroke_fill=(45, 48, 54, 255),
    )
    draw.rectangle([x0 + 170, y0 + 242, x1 - 170, y0 + 252], fill=(245, 236, 222, 240))
    _draw_tracked(
        draw, cx, y0 + 306, "ZHEJIANG GRAND HOTEL",
        _font("segoeuib.ttf", 62), (248, 244, 236, 255),
        tracking=14, stroke_width=3, stroke_fill=(45, 48, 54, 255),
    )

    for idx, ch in enumerate("浙江大酒店"):
        x0, y0, x1, y1 = TILES[f"crown_char_{idx}"]
        _draw_tracked(
            draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, ch,
            _font("msyhbd.ttc", 340), (255, 254, 250, 255),
            tracking=0, stroke_width=10, stroke_fill=(42, 48, 56, 255),
        )

    x0, y0, x1, y1 = TILES["zara_cutout"]
    _draw_tracked(
        draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "ZARA",
        _font("georgia.ttf", 172), (255, 254, 252, 255),
        tracking=36, stroke_width=4, stroke_fill=(38, 38, 42, 255),
    )

    x0, y0, x1, y1 = TILES["kfc_cn_cutout"]
    _draw_tracked(
        draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "肯德基",
        _font("msyhbd.ttc", 124), (255, 252, 248, 255),
        tracking=18, stroke_width=5, stroke_fill=(46, 36, 32, 255),
    )

    # 2. MINIMALIST RESTRAINED ARCHITECTURAL SIGNAGE
    # kfc_corner_lightbox: Clean bold red-and-white iconic KFC architectural lightbox (no busy cartoon strokes)
    x0, y0, x1, y1 = TILES["kfc_corner_lightbox"]
    draw.rectangle([x0, y0, x1, y1], fill=(208, 24, 34, 230))
    # Classic 3 iconic white vertical stripes on left side + bold italic KFC wordmark on right
    for k in range(3):
        sx = x0 + 68 + k * 72
        draw.rectangle([sx, y0 + 72, sx + 34, y1 - 72], fill=(252, 250, 248, 245))
    _draw_tracked(draw, x0 + 516, (y0 + y1) * 0.5 - 26, "KFC", _font("arialbi.ttf", 156), (255, 254, 252, 255), tracking=6)
    _draw_tracked(draw, x0 + 516, (y0 + y1) * 0.5 + 114, "肯德基", _font("msyhbd.ttc", 68), (255, 246, 238, 245), tracking=10)

    # zhechen_wine_sign: Quiet dark burgundy vertical blade sign
    x0, y0, x1, y1 = TILES["zhechen_wine_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(56, 22, 20, 45))
    draw.rectangle([x0 + 22, y0 + 22, x1 - 22, y1 - 22], outline=(214, 182, 130, 165), width=4)
    _draw_vertical(draw, (x0 + x1) * 0.5, y0 + 54, y1 - 54, "浙晨烟酒", _font("msyhbd.ttc", 92), (250, 236, 202, 250))

    # tea_bar_vertical: Quiet deep forest-slate vertical blade sign
    x0, y0, x1, y1 = TILES["tea_bar_vertical"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 52, 42, 45))
    draw.rectangle([x0 + 22, y0 + 22, x1 - 22, y1 - 22], outline=(206, 222, 204, 155), width=4)
    _draw_vertical(draw, (x0 + x1) * 0.5, y0 + 52, y1 - 110, "西湖茶舍", _font("msyhbd.ttc", 88), (244, 250, 242, 250))
    _draw_tracked(draw, (x0 + x1) * 0.5, y1 - 64, "TEA", _font("segoeuib.ttf", 40), (214, 232, 214, 225), tracking=12)

    # hotel_address_plaque
    x0, y0, x1, y1 = TILES["hotel_address_plaque"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 28, 34, 0))
    draw.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=(208, 184, 138, 175), width=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 96, "延安路 595 号", _font("msyhbd.ttc", 50), (250, 244, 232, 250), tracking=4)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 178, "浙江大酒店", _font("msyhbd.ttc", 38), (226, 202, 156, 225), tracking=14)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 234, "NO.595 YAN'AN RD", _font("segoeuib.ttf", 24), (206, 210, 216, 195), tracking=6)

    # hotel_deli_sign: Ultra-clean quiet luxury bakery/patisserie sign (lots of negative space!)
    x0, y0, x1, y1 = TILES["hotel_deli_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(42, 28, 24, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 104, "静 余 轩", _font("msyhbd.ttc", 74), (252, 240, 214, 250), tracking=28)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 188, "JINGYUXUAN  ·  PATISSERIE", _font("georgia.ttf", 28), (222, 196, 154, 215), tracking=12)

    # hotel_cafe_sign: Minimalist luxury hotel café sign
    x0, y0, x1, y1 = TILES["hotel_cafe_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(22, 25, 29, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 102, "HOTEL CAFÉ", _font("georgia.ttf", 64), (252, 244, 228, 250), tracking=24)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 186, "COFFEE  &  LOUNGE", _font("segoeuib.ttf", 28), (218, 196, 158, 210), tracking=18)

    # silk_boutique_sign: Quiet limestone-cream luxury gallery wordmark
    x0, y0, x1, y1 = TILES["silk_boutique_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(228, 218, 200, 45))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 104, "杭 城 丝 绸", _font("msyhbd.ttc", 70), (54, 40, 30, 220), tracking=28)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 188, "SILK  GALLERY", _font("georgia.ttf", 28), (96, 72, 48, 195), tracking=18)

    # lawson_sign: Sleek minimalist Lawson blue band (clean modern urban convenience read)
    x0, y0, x1, y1 = TILES["lawson_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 96, 178, 155))
    draw.rectangle([x0, y1 - 18, x1, y1], fill=(224, 52, 72, 185))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 114, "LAWSON  罗森", _font("msyhbd.ttc", 74), (255, 255, 255, 255), tracking=12)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 190, "24H", _font("segoeuib.ttf", 30), (222, 238, 255, 230), tracking=16)

    # west_lobby_sign
    x0, y0, x1, y1 = TILES["west_lobby_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(26, 24, 24, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 102, "浙江宴会厅", _font("msyhbd.ttc", 58), (252, 240, 212, 250), tracking=12)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 184, "BANQUET  HALL", _font("georgia.ttf", 26), (222, 198, 156, 215), tracking=10)

    # zara_fascia_sign
    x0, y0, x1, y1 = TILES["zara_fascia_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(18, 20, 24, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "ZARA", _font("georgia.ttf", 112), (254, 252, 248, 255), tracking=38)

    # guming_tea_sign: Quiet modern Hangzhou tea salon
    x0, y0, x1, y1 = TILES["guming_tea_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 52, 42, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 104, "西 湖 茶 舍", _font("msyhbd.ttc", 62), (246, 252, 244, 250), tracking=18)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 186, "WEST LAKE TEA HOUSE", _font("segoeuib.ttf", 26), (206, 228, 210, 210), tracking=12)

    # bookstore_sign
    x0, y0, x1, y1 = TILES["bookstore_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(38, 32, 28, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 102, "武 林 书 房", _font("msyhbd.ttc", 56), (252, 244, 228, 250), tracking=16)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 186, "BOOKS  &  DESIGN", _font("georgia.ttf", 24), (222, 202, 170, 210), tracking=10)

    # parking_sign
    x0, y0, x1, y1 = TILES["parking_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(20, 70, 140, 185))
    draw.rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], outline=(245, 248, 255, 230), width=5)
    _draw_tracked(draw, x0 + 95, (y0 + y1) * 0.5, "P", _font("segoeuib.ttf", 128), (255, 255, 255, 255), tracking=0)
    _draw_tracked(draw, x0 + 265, y0 + 104, "地下车库", _font("msyhbd.ttc", 42), (255, 255, 255, 255), tracking=4)
    _draw_tracked(draw, x0 + 265, y0 + 178, "PARKING", _font("segoeuib.ttf", 28), (225, 238, 255, 235), tracking=6)

    # 3. SUBTLE ATMOSPHERIC TONAL BACKLIGHT WALLS (Zero clipart — pure architectural light & tone!)
    # hotel_lobby_screen: Soft warm champagne-gold to misty bronze horizontal tonal art gradient + fine architectural brass seams
    x0, y0, x1, y1 = TILES["hotel_lobby_screen"]
    _v_gradient(draw, x0, y0, x1, y1, (242, 220, 178, 175), (176, 144, 102, 145))
    w_s, h_s = x1 - x0, y1 - y0
    # Soft atmospheric misty hill wave (extremely understated tonal silk-screen look)
    for base_f, amp_f, freq, col in [
        (0.62, 0.14, 2.0, (198, 168, 126, 155)),
        (0.76, 0.10, 3.0, (154, 126, 90, 145)),
    ]:
        pts = [(x0, y1)]
        for k in range(65):
            t = k / 64.0
            px = x0 + int(w_s * t)
            py = y0 + int(h_s * (base_f - amp_f * math.sin(t * math.pi * freq) * math.sin(t * math.pi)))
            pts.append((px, py))
        pts.append((x1, y1))
        draw.polygon(pts, fill=col)
    for k in range(1, 6):
        gx = x0 + int(w_s * k / 6)
        draw.rectangle([gx - 3, y0, gx + 3, y1], fill=(128, 98, 62, 95))

    # cool_diffuser_wall: Soft luminous cool-white frosted glass light wall (gives modern convenience store clean ambient glow!)
    x0, y0, x1, y1 = TILES["cool_diffuser_wall"]
    _v_gradient(draw, x0, y0, x1, y1, (242, 248, 254, 195), (214, 226, 238, 155))
    for k in range(1, 8):
        gx = x0 + int((x1 - x0) * k / 8)
        draw.rectangle([gx - 3, y0, gx + 3, y1], fill=(168, 184, 202, 110))

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG, "PNG")

    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)
    rgb_flat = img.convert("RGB")
    alpha_prev = img.split()[3].convert("RGB")
    pw, ph = W // 2, H // 2
    comp = Image.new("RGB", (pw, ph * 2), (18, 20, 24))
    comp.paste(rgb_flat.resize((pw, ph), Image.LANCZOS), (0, 0))
    comp.paste(alpha_prev.resize((pw, ph), Image.LANCZOS), (0, ph))
    comp.save(PREVIEW_PNG, "PNG")
    print(f"Saved {OUT_PNG} ({W}x{H}) and preview {PREVIEW_PNG}")


if __name__ == "__main__":
    build_atlas()
