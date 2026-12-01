"""Generate 4K RGBA signage & architectural graphic atlas for Hangzhou Theatre (lm_hangzhou_theatre).

Matched to real photos:
- lm_theatre_front_2026.jpg / lm_theatre_reverse_2026.jpg: 杭州剧院 calligraphy header,
  silver-grey LED screen, south KFC + black/white chevron weave + 七彩云南 / 名品旗舰馆,
  north 世界名表维修中心 / ZOCAI 佐卡伊
- furniture_west_theatre_20191108.jpg: North End Wing 必胜客 Pizza Hut under sloped dark canopy
- lm_theatre_oblique_2022.png: 杭州剧院 票务中心 (SW ticket office), 瑞豪中心酒店 gold crown sign

All sign tiles have native aspect ratios matched to their real fascia shapes, and tile_aspect()
is used in theatre_facade.py to guarantee 1.000:1 undistorted typography.

Usage:
    uv run --with pillow python Tools/blender/make_theatre_atlas.py
"""
from pathlib import Path

W, H = 4096, 2048
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/landmarks/lm_hangzhou_theatre/T_Theatre_SignAtlas.png"

TILES = {
    # Row 0 (y = 0..384): Main Theatre Header & Hotel Crown Sign
    "theatre_main_title":   (0,    0,    2048, 384),   # 5.33 : 1
    "ruihao_hotel_sign":    (2048, 0,    4096, 384),   # 5.33 : 1
    # Row 1 (y = 384..640): Wide 1F/2F fascia signs (native 4.5:1 .. 6.25:1 so letters are NEVER squished!)
    "watch_repair_sign":    (0,    384,  1600, 640),   # 6.25 : 1  世界名表维修中心
    "zocai_sign":           (1600, 384,  2848, 640),   # 4.88 : 1  ZOCAI 佐卡伊
    "pizzahut_sign":        (2848, 384,  4096, 640),   # 4.88 : 1  必胜客 Pizza Hut
    # Row 2 (y = 640..896): South 1F signs & SW Ticket Office
    "qicai_yunnan_sign":    (0,    640,  1152, 896),   # 4.50 : 1  七彩云南
    "mingpin_sign":         (1152, 640,  2304, 896),   # 4.50 : 1  名品旗舰馆
    "kfc_sign":             (2304, 640,  2944, 896),   # 2.50 : 1  KFC red badge
    "ticket_office_sign":   (2944, 640,  4096, 896),   # 4.50 : 1  杭州剧院 · 票务中心
    # Row 3 (y = 896..1216): Iconic South 2F black-and-white diagonal chevron weave (opaque, A=0)
    "south_chevron_weave":  (0,    896,  4096, 1216),
    # Bottom (y = 1216..2048): Central 14.8 x 5.85 m LED Performance Screen
    "theatre_led_screen":   (0,    1216, 4096, 2048),
}


def tile_uv(name, pad_px=4):
    """Return Blender-space UV box (u0, v_bot, u1, v_top)."""
    x0, y0, x1, y1 = TILES[name]
    u0 = (x0 + pad_px) / W
    u1 = (x1 - pad_px) / W
    v_top = 1.0 - (y0 + pad_px) / H
    v_bot = 1.0 - (y1 - pad_px) / H
    return (u0, v_bot, u1, v_top)


def tile_aspect(name, pad_px=4):
    """Exact width/height pixel aspect ratio of the padded tile (guarantees 0% text distortion)."""
    x0, y0, x1, y1 = TILES[name]
    return ((x1 - x0) - 2 * pad_px) / max(1.0, (y1 - y0) - 2 * pad_px)


def _font(filename, size):
    from PIL import ImageFont
    for cand in (filename, "msyhbd.ttc", "simhei.ttf", "arialbd.ttf"):
        p = Path(r"C:\Windows\Fonts") / cand
        if p.is_file():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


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


def _draw_pizzahut_hat(draw, cx, cy, scale=1.0):
    """Iconic crimson Pizza Hut red roof hat emblem."""
    r = int(86 * scale)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(212, 26, 36, 255))
    # White sloped roof hat silhouette inside crimson disc
    pts_roof = [
        (cx - int(60 * scale), cy + int(16 * scale)),
        (cx - int(28 * scale), cy - int(18 * scale)),
        (cx - int(16 * scale), cy - int(42 * scale)),
        (cx + int(18 * scale), cy - int(42 * scale)),
        (cx + int(30 * scale), cy - int(18 * scale)),
        (cx + int(62 * scale), cy + int(16 * scale)),
        (cx + int(24 * scale), cy + int(8 * scale)),
        (cx - int(24 * scale), cy + int(8 * scale)),
    ]
    draw.polygon(pts_roof, fill=(252, 250, 248, 255))
    draw.arc([cx - int(58 * scale), cy + int(12 * scale), cx + int(58 * scale), cy + int(52 * scale)],
             195, 345, fill=(252, 250, 248, 255), width=max(5, int(10 * scale)))


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (22, 24, 28, 0))
    draw = ImageDraw.Draw(img)

    # 1. theatre_main_title (2048x384): 杭州剧院 authentic Chinese calligraphy
    x0, y0, x1, y1 = TILES["theatre_main_title"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 26, 30, 0))
    f_title = _font("STXINGKA.TTF", 210)
    if not (Path(r"C:\Windows\Fonts\STXINGKA.TTF")).is_file():
        f_title = _font("simsun.ttc", 196)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "杭州剧院", f_title, (242, 245, 248, 255), tracking=120)

    # 2. ruihao_hotel_sign (2048x384): Warm gold 瑞豪中心酒店 + circular emblem
    x0, y0, x1, y1 = TILES["ruihao_hotel_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(224, 236, 240, 0))
    cx, cy = x0 + 1024, y0 + 108
    draw.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(214, 152, 48, 235))
    draw.arc([cx - 38, cy - 38, cx + 38, cy + 38], 190, 350, fill=(252, 246, 230, 240), width=10)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 258, "瑞豪中心酒店", _font("msyhbd.ttc", 112), (206, 146, 44, 235), tracking=32)

    # 3. watch_repair_sign (1600x256, 6.25:1): 世界名表维修中心
    x0, y0, x1, y1 = TILES["watch_repair_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(184, 180, 172, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "世界名表维修中心", _font("msyhbd.ttc", 116), (252, 250, 244, 250), tracking=28)

    # 4. zocai_sign (1248x256, 4.88:1): ZOCAI 佐卡伊
    x0, y0, x1, y1 = TILES["zocai_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(26, 28, 32, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "ZOCAI  佐卡伊", _font("msyhbd.ttc", 104), (248, 248, 250, 255), tracking=16)

    # 5. pizzahut_sign (1248x256, 4.88:1): 必胜客 Pizza Hut (furniture_west_theatre_20191108.jpg bottom right!)
    x0, y0, x1, y1 = TILES["pizzahut_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(24, 26, 30, 0))
    _draw_pizzahut_hat(draw, x0 + 185, (y0 + y1) * 0.5, scale=0.96)
    _draw_tracked(draw, x0 + 680, y0 + 100, "必胜客", _font("msyhbd.ttc", 106), (252, 250, 248, 255), tracking=22)
    _draw_tracked(draw, x0 + 680, y0 + 196, "PIZZA HUT  欢乐餐厅", _font("msyhbd.ttc", 44), (236, 224, 210, 235), tracking=10)

    # 6. qicai_yunnan_sign (1152x256, 4.50:1): 七彩云南
    x0, y0, x1, y1 = TILES["qicai_yunnan_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(226, 218, 202, 0))
    draw.rectangle([x0 + 48, y0 + 28, x1 - 48, y1 - 28], fill=(246, 242, 232, 210))
    draw.ellipse([x0 + 150, y0 + 78, x0 + 250, y0 + 178], fill=(42, 132, 72, 240))
    _draw_tracked(draw, x0 + 650, (y0 + y1) * 0.5, "七彩云南", _font("msyhbd.ttc", 112), (166, 36, 32, 120), tracking=26)

    # 7. mingpin_sign (1152x256, 4.50:1): 名品旗舰馆
    x0, y0, x1, y1 = TILES["mingpin_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(182, 174, 158, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "名品旗舰馆", _font("msyhbd.ttc", 108), (252, 248, 238, 250), tracking=24)

    # 8. kfc_sign (640x256, 2.50:1): KFC red badge
    x0, y0, x1, y1 = TILES["kfc_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(198, 24, 34, 240))
    draw.rectangle([x0 + 18, y0 + 18, x1 - 18, y1 - 18], outline=(255, 255, 255, 255), width=6)
    _draw_tracked(draw, (x0 + x1) * 0.5, (y0 + y1) * 0.5, "KFC", _font("arialbd.ttf", 148), (255, 255, 255, 255), tracking=18)

    # 9. ticket_office_sign (1152x256, 4.50:1): 杭州剧院 · 票务中心
    x0, y0, x1, y1 = TILES["ticket_office_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(32, 36, 42, 0))
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 96, "杭州剧院", _font("msyhbd.ttc", 88), (246, 248, 250, 255), tracking=26)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 190, "票 务 中 心", _font("msyhbd.ttc", 56), (228, 232, 238, 245), tracking=28)

    # 10. south_chevron_weave (4096x320): Iconic black-and-white diagonal herringbone chevron (clipped cleanly)
    x0, y0, x1, y1 = TILES["south_chevron_weave"]
    cw, ch = x1 - x0, y1 - y0
    chev = Image.new("RGBA", (cw, ch), (20, 22, 26, 0))
    cdraw = ImageDraw.Draw(chev)
    col_w = 128
    stripe_step = 44
    for col in range(cw // col_w):
        cx0 = col * col_w
        cx1 = cx0 + col_w
        slope = 1 if col % 2 == 0 else -1
        for sy in range(-col_w, ch + col_w, stripe_step):
            p_a = (cx0, sy) if slope > 0 else (cx0, sy + col_w)
            p_b = (cx1, sy + col_w) if slope > 0 else (cx1, sy)
            cdraw.line([p_a, p_b], fill=(224, 226, 228, 0), width=12)
        cdraw.line([(cx0, 0), (cx0, ch)], fill=(18, 20, 24, 0), width=6)
    img.paste(chev, (x0, y0))

    # 11. theatre_led_screen (4096x832): Clean architectural silver-slate LED cabinet grid
    x0, y0, x1, y1 = TILES["theatre_led_screen"]
    for row in range(y0, y1, 8):
        t = (row - y0) / (y1 - y0)
        r = int(162 - 26 * abs(t - 0.5) * 2)
        g = int(170 - 24 * abs(t - 0.5) * 2)
        b = int(182 - 20 * abs(t - 0.5) * 2)
        draw.rectangle([x0, row, x1, min(y1, row + 8)], fill=(r, g, b, 95))
    for c in range(1, 16):
        gx = x0 + (x1 - x0) * c // 16
        draw.line([(gx, y0), (gx, y1)], fill=(116, 122, 132, 35), width=4)
    for r in range(1, 6):
        gy = y0 + (y1 - y0) * r // 6
        draw.line([(x0, gy), (x1, gy)], fill=(116, 122, 132, 35), width=4)
    draw.rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], outline=(52, 56, 64, 20), width=12)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG, "PNG")
    print(f"WROTE {OUT_PNG} ({img.size}, {OUT_PNG.stat().st_size} bytes)")


if __name__ == "__main__":
    build_atlas()
