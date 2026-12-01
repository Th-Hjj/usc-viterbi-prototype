"""Generate 2K RGBA signage & wayfinding atlas for Wulin Square Metro Exit A (str_metro_a).

Photo-matched directly to real on-site photos:
- E:\\HangzhouDeliveryData\\refs\\wulin\\metro_a_front_2024.jpg
- E:\\HangzhouDeliveryData\\refs\\wulin\\metro_a_door_2024.png
- E:\\HangzhouDeliveryData\\refs\\wulin\\metro_a_sign-reverse-railfan_202404.jpg

Usage:
    uv run --with pillow python Tools/blender/make_metro_a_atlas.py
"""
from pathlib import Path

W, H = 2048, 2048
REPO = Path(__file__).resolve().parents[2]
OUT_PNG = REPO / "Art/Source/structures/str_metro_a/T_MetroA_SignAtlas.png"
PREVIEW_PNG = REPO / "Game/Saved/Setup/metro_a_atlas_preview.png"

TILES = {
    # Top row: Main dark titanium fascia header (8.00 : 1)
    "metro_a_fascia":       (0,    0,    2048, 256),
    # Second row: Suspended stairwell LED sign & elevator lintel sign (4.00 : 1 each)
    "metro_a_hanging_sign": (0,    256,  1024, 512),
    "metro_a_lift_header":  (1024, 256,  2048, 512),
    # Bottom half: Tall vertical panels
    "metro_a_glass_letter": (0,    512,  640,  2048),  # 0.417 : 1  Right-side glass panel with bold 'A'
    "metro_a_totem_front":  (640,  512,  1024, 2048),  # 0.250 : 1  Dark brushed steel Hangzhou Metro totem
    "hc_wayfinding_totem":  (1024, 512,  1408, 2048),  # 0.250 : 1  Companion Hangzhou Center dark-bronze wayfinding totem
    "metro_a_blue_panel":   (1408, 512,  2048, 2048),  # 0.417 : 1  Seamless royal sapphire-blue architectural glass panel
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


def _draw_hz_metro_logo(draw, cx, cy, r, bg_col=(224, 228, 232, 220)):
    """Authentic red circular Hangzhou Metro 'm' emblem."""
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(196, 30, 42, 255), width=max(8, r // 7))
    # Stylized geometric 'm' inside red circle
    w_s = max(8, r // 6)
    draw.line([(cx - int(r * 0.48), cy - int(r * 0.46)), (cx - int(r * 0.48), cy + int(r * 0.46))], fill=(196, 30, 42, 255), width=w_s)
    draw.arc([cx - int(r * 0.48), cy - int(r * 0.36), cx + int(r * 0.04), cy + int(r * 0.28)], 180, 360, fill=(196, 30, 42, 255), width=w_s)
    draw.line([(cx, cy - int(r * 0.04)), (cx, cy + int(r * 0.46))], fill=(196, 30, 42, 255), width=w_s)
    draw.arc([cx, cy - int(r * 0.36), cx + int(r * 0.50), cy + int(r * 0.28)], 180, 360, fill=(196, 30, 42, 255), width=w_s)
    draw.line([(cx + int(r * 0.48), cy - int(r * 0.04)), (cx + int(r * 0.48), cy + int(r * 0.46))], fill=(196, 30, 42, 255), width=w_s)


def _v_gradient(draw, x0, y0, x1, y1, top_rgba, bot_rgba):
    h = max(1, y1 - y0 - 1)
    for row in range(y1 - y0):
        t = row / h
        col = tuple(int(a + (b - a) * t) for a, b in zip(top_rgba, bot_rgba))
        draw.line([(x0, y0 + row), (x1 - 1, y0 + row)], fill=col)


def build_atlas():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (36, 40, 46, 0))
    draw = ImageDraw.Draw(img)

    # 1. metro_a_fascia (2048x256, 8:1): Exact match to metro_a_front_2024.jpg
    x0, y0, x1, y1 = TILES["metro_a_fascia"]
    _v_gradient(draw, x0, y0, x1, y1, (82, 86, 90, 0), (54, 58, 62, 0))
    # Subtle brushed titanium horizontal border lines
    draw.line([(x0, y0 + 10), (x1, y0 + 10)], fill=(140, 146, 152, 40), width=4)
    draw.line([(x0, y1 - 10), (x1, y1 - 10)], fill=(30, 32, 36, 0), width=4)
    # Left Line 1 (crimson) & Line 3 (golden yellow) badges
    draw.rounded_rectangle([x0 + 115, y0 + 72, x0 + 210, y0 + 184], radius=12, fill=(214, 42, 62, 240))
    _draw_tracked(draw, x0 + 162, y0 + 114, "1", _font("arialbd.ttf", 52), (255, 255, 255, 255))
    _draw_tracked(draw, x0 + 162, y0 + 162, "号线", _font("msyhbd.ttc", 22), (255, 255, 255, 255))

    draw.rounded_rectangle([x0 + 228, y0 + 72, x0 + 323, y0 + 184], radius=12, fill=(232, 192, 32, 240))
    _draw_tracked(draw, x0 + 275, y0 + 114, "3", _font("arialbd.ttf", 52), (34, 30, 20, 220))
    _draw_tracked(draw, x0 + 275, y0 + 162, "号线", _font("msyhbd.ttc", 22), (34, 30, 20, 220))

    # Center red Hangzhou traditional seal + 武林广场站 / Wulin Square Station
    draw.rectangle([x0 + 756, y0 + 68, x0 + 846, y0 + 168], fill=(198, 42, 46, 230))
    draw.rectangle([x0 + 766, y0 + 78, x0 + 836, y0 + 158], outline=(248, 224, 220, 240), width=4)
    _draw_tracked(draw, x0 + 801, y0 + 118, "武林", _font("msyhbd.ttc", 28), (252, 236, 232, 245))
    _draw_tracked(draw, x0 + 1095, y0 + 102, "武林广场站", _font("msyhbd.ttc", 76), (252, 254, 255, 255), tracking=12)
    _draw_tracked(draw, x0 + 1095, y0 + 182, "Wulin Square Station", _font("segoeuib.ttf", 34), (232, 236, 242, 235), tracking=4)

    # Right [A] 出入口 Entrance
    draw.rounded_rectangle([x0 + 1590, y0 + 72, x0 + 1696, y0 + 184], radius=10, outline=(244, 246, 250, 250), width=6)
    _draw_tracked(draw, x0 + 1643, y0 + 128, "A", _font("segoeuib.ttf", 72), (252, 254, 255, 255))
    _draw_tracked(draw, x0 + 1815, y0 + 106, "出入口", _font("msyhbd.ttc", 42), (248, 250, 255, 250), tracking=6)
    _draw_tracked(draw, x0 + 1815, y0 + 160, "Entrance", _font("segoeuib.ttf", 30), (224, 228, 236, 230), tracking=2)

    # 2. metro_a_hanging_sign (1024x256, 4:1): LED display + ↓ 1号线 3号线
    x0, y0, x1, y1 = TILES["metro_a_hanging_sign"]
    draw.rectangle([x0, y0, x1, y1], fill=(22, 24, 28, 30))
    draw.rectangle([x0 + 24, y0 + 20, x1 - 24, y0 + 148], fill=(14, 18, 16, 45), outline=(120, 126, 134, 90), width=5)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 62, "欢迎乘坐杭州地铁  武林广场站 A 口", _font("msyhbd.ttc", 36), (112, 242, 118, 235), tracking=6)
    _draw_tracked(draw, (x0 + x1) * 0.5, y0 + 114, "1号线 湘湖/萧山国际机场   3号线 吴山前村/星桥", _font("msyhbd.ttc", 26), (248, 192, 68, 230), tracking=4)
    # Lower directional bar: ↓ 1号线 3号线
    draw.rectangle([x0 + 230, y0 + 166, x1 - 230, y1 - 16], fill=(26, 30, 34, 80))
    _draw_tracked(draw, x0 + 340, y0 + 204, "↓", _font("segoeuib.ttf", 52), (252, 254, 255, 255))
    draw.rounded_rectangle([x0 + 440, y0 + 174, x0 + 570, y1 - 24], radius=8, fill=(214, 42, 62, 245))
    _draw_tracked(draw, x0 + 505, y0 + 204, "1号线", _font("msyhbd.ttc", 32), (255, 255, 255, 255))
    draw.rounded_rectangle([x0 + 595, y0 + 174, x0 + 725, y1 - 24], radius=8, fill=(232, 192, 32, 245))
    _draw_tracked(draw, x0 + 660, y0 + 204, "3号线", _font("msyhbd.ttc", 32), (32, 28, 18, 220))

    # 3. metro_a_lift_header (1024x256, 4:1): Elevator lintel sign matching metro_a_door_2024.png
    x0, y0, x1, y1 = TILES["metro_a_lift_header"]
    draw.rectangle([x0, y0, x1, y1], fill=(28, 36, 52, 85))
    draw.rectangle([x0, y1 - 26, x1, y1], fill=(224, 168, 52, 220))
    draw.rounded_rectangle([x0 + 48, y0 + 62, x0 + 150, y0 + 178], radius=10, fill=(214, 42, 62, 245))
    _draw_tracked(draw, x0 + 99, y0 + 120, "1号线", _font("msyhbd.ttc", 32), (255, 255, 255, 255))
    draw.rounded_rectangle([x0 + 168, y0 + 62, x0 + 270, y0 + 178], radius=10, fill=(232, 192, 32, 245))
    _draw_tracked(draw, x0 + 219, y0 + 120, "3号线", _font("msyhbd.ttc", 32), (32, 28, 18, 220))
    _draw_tracked(draw, x0 + 615, y0 + 98, "武林广场站  无障碍电梯", _font("msyhbd.ttc", 48), (252, 254, 255, 255), tracking=6)
    _draw_tracked(draw, x0 + 615, y0 + 166, "Wulin Square Station  Elevator", _font("segoeuib.ttf", 28), (222, 232, 248, 230), tracking=2)

    # 4. metro_a_glass_letter (640x1536): Iconic sleek glazed side panel with bold white-filled blue-bordered 'A'
    x0, y0, x1, y1 = TILES["metro_a_glass_letter"]
    _v_gradient(draw, x0, y0, x1, y1, (168, 182, 192, 65), (126, 142, 152, 55))
    cx = (x0 + x1) * 0.5
    _draw_tracked(draw, cx, y0 + 620, "A", _font("segoeuib.ttf", 460), (252, 254, 255, 245), stroke_width=24, stroke_fill=(32, 56, 152, 230))

    # 5. metro_a_totem_front (384x1536, 0.25:1): Authentic Hangzhou Metro dark-steel totem (metro_a_sign-reverse-railfan_202404.jpg!)
    x0, y0, x1, y1 = TILES["metro_a_totem_front"]
    cx = (x0 + x1) * 0.5
    # Top silver-white backlit header carrying red Hangzhou Metro 'm' emblem
    _v_gradient(draw, x0, y0, x1, y0 + 320, (236, 240, 244, 225), (212, 218, 226, 215))
    _draw_hz_metro_logo(draw, cx, y0 + 162, 108)
    # Red HANGZHOU METRO band
    draw.rectangle([x0, y0 + 320, x1, y0 + 382], fill=(192, 34, 44, 240))
    _draw_tracked(draw, cx, y0 + 351, "HANGZHOU METRO", _font("segoeuib.ttf", 30), (255, 255, 255, 255), tracking=2)
    # Dark charcoal metallic body
    _v_gradient(draw, x0, y0 + 382, x1, y1, (54, 58, 64, 30), (36, 40, 44, 20))
    _draw_tracked(draw, cx, y0 + 448, "武林广场站", _font("msyhbd.ttc", 52), (250, 252, 255, 245), tracking=6)
    _draw_tracked(draw, cx, y0 + 506, "Wulin Square Station", _font("segoeuib.ttf", 24), (214, 220, 228, 220), tracking=1)
    # [A] 出入口
    draw.rounded_rectangle([x0 + 62, y0 + 548, x0 + 150, y0 + 636], radius=8, outline=(244, 246, 250, 245), width=5)
    _draw_tracked(draw, x0 + 106, y0 + 592, "A", _font("segoeuib.ttf", 56), (252, 254, 255, 255))
    _draw_tracked(draw, x0 + 248, y0 + 576, "出入口", _font("msyhbd.ttc", 36), (248, 250, 255, 240), tracking=4)
    _draw_tracked(draw, x0 + 248, y0 + 618, "Entrance", _font("segoeui.ttf", 24), (212, 218, 226, 220))
    # INFORMATION divider bar
    draw.rectangle([x0 + 18, y0 + 670, x1 - 18, y0 + 722], fill=(108, 114, 122, 95))
    _draw_tracked(draw, cx, y0 + 696, "INFORMATION", _font("segoeuib.ttf", 26), (242, 246, 250, 230), tracking=4)
    # Directional guidance items
    for idx, (arr, zh, en) in enumerate([
        ("↓", "中山北路", "Zhongshan Rd (N)"),
        ("↑", "武林广场", "Wulin Square"),
        ("→", "杭州中心", "Hangzhou Center"),
    ]):
        ry = y0 + 768 + idx * 82
        _draw_tracked(draw, x0 + 58, ry, arr, _font("segoeuib.ttf", 38), (244, 246, 250, 230))
        draw.text((x0 + 104, ry - 26), zh, font=_font("msyhbd.ttc", 30), fill=(244, 246, 250, 230))
        draw.text((x0 + 104, ry + 10), en, font=_font("segoeui.ttf", 20), fill=(192, 198, 208, 200))
    # Backlit miniature transit map panel
    draw.rectangle([x0 + 28, y0 + 1048, x1 - 28, y0 + 1272], fill=(224, 232, 238, 195), outline=(146, 152, 162, 140), width=4)
    draw.line([(x0 + 48, y0 + 1140), (x1 - 48, y0 + 1140)], fill=(212, 52, 66, 220), width=10)
    draw.line([(x0 + 148, y0 + 1068), (x0 + 260, y0 + 1252)], fill=(226, 184, 34, 220), width=10)
    draw.ellipse([cx - 16, y0 + 1124, cx + 16, y0 + 1156], fill=(32, 56, 152, 230), outline=(255, 255, 255, 255), width=4)
    draw.line([(x0 + 24, y0 + 1316), (x1 - 24, y0 + 1316)], fill=(196, 36, 46, 210), width=5)
    _draw_tracked(draw, cx, y0 + 1356, "杭州市地铁集团有限责任公司", _font("msyhbd.ttc", 20), (208, 214, 222, 180))

    # 6. hc_wayfinding_totem (384x1536, 0.25:1): Companion slim dark-bronze Hangzhou Center totem (metro_a_sign-reverse-railfan_202404.jpg right!)
    x0, y0, x1, y1 = TILES["hc_wayfinding_totem"]
    cx = (x0 + x1) * 0.5
    _v_gradient(draw, x0, y0, x1, y1, (68, 64, 60, 20), (40, 38, 36, 15))
    draw.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=(168, 152, 128, 95), width=4)
    _draw_tracked(draw, cx, y0 + 94, "杭州中心", _font("msyhbd.ttc", 44), (248, 240, 228, 240), tracking=8)
    _draw_tracked(draw, cx, y0 + 146, "HANGZHOU CENTER", _font("segoeuib.ttf", 22), (218, 206, 188, 215), tracking=3)
    draw.line([(x0 + 36, y0 + 190), (x1 - 36, y0 + 190)], fill=(164, 148, 124, 150), width=3)
    # Minimal architectural site plan graphic
    draw.rectangle([x0 + 48, y0 + 248, x1 - 48, y0 + 628], fill=(48, 46, 44, 60), outline=(140, 130, 118, 120), width=3)
    draw.rectangle([x0 + 150, y0 + 286, x0 + 312, y0 + 412], fill=(224, 218, 208, 185))
    draw.rectangle([x0 + 178, y0 + 436, x0 + 312, y0 + 584], fill=(186, 178, 166, 160))
    draw.ellipse([x0 + 96, y0 + 452, x0 + 120, y0 + 476], fill=(236, 178, 72, 245))
    _draw_tracked(draw, x0 + 108, y0 + 506, "You Are Here", _font("segoeui.ttf", 18), (226, 210, 186, 210))
    # Clean directional text
    draw.line([(x0 + 36, y0 + 690), (x1 - 36, y0 + 690)], fill=(164, 148, 124, 150), width=3)
    _draw_tracked(draw, x0 + 108, y0 + 762, "←", _font("segoeuib.ttf", 48), (242, 232, 216, 230))
    _draw_tracked(draw, x0 + 276, y0 + 762, "→", _font("segoeuib.ttf", 48), (242, 232, 216, 230))
    for lx, rx_off, zh1, en1, zh2, en2 in [
        (x0 + 34, x0 + 206, "写字楼", "Office Tower", "商场", "Mall"),
        (x0 + 34, x0 + 206, "地铁", "Metro A", "四季酒店", "Four Seasons"),
    ]:
        pass
    draw.text((x0 + 34, y0 + 820), "写字楼", font=_font("msyhbd.ttc", 30), fill=(244, 236, 224, 230))
    draw.text((x0 + 34, y0 + 860), "Office Tower", font=_font("segoeui.ttf", 20), fill=(198, 188, 176, 200))
    draw.text((x0 + 218, y0 + 820), "商 场", font=_font("msyhbd.ttc", 30), fill=(244, 236, 224, 230))
    draw.text((x0 + 218, y0 + 860), "Mall", font=_font("segoeui.ttf", 20), fill=(198, 188, 176, 200))

    draw.text((x0 + 34, y0 + 932), "地 铁", font=_font("msyhbd.ttc", 30), fill=(244, 236, 224, 230))
    draw.text((x0 + 34, y0 + 972), "Metro", font=_font("segoeui.ttf", 20), fill=(198, 188, 176, 200))
    draw.text((x0 + 218, y0 + 932), "四季酒店", font=_font("msyhbd.ttc", 30), fill=(244, 236, 224, 230))
    draw.text((x0 + 218, y0 + 972), "Four Seasons", font=_font("segoeui.ttf", 20), fill=(198, 188, 176, 200))

    # 7. metro_a_blue_panel (640x1536): Matching deep sapphire-cobalt architectural glazed panel
    x0, y0, x1, y1 = TILES["metro_a_blue_panel"]
    _v_gradient(draw, x0, y0, x1, y1, (36, 62, 168, 145), (22, 42, 128, 125))
    for k in range(1, 3):
        lx = x0 + (x1 - x0) * k // 3
        draw.line([(lx, y0), (lx, y1)], fill=(124, 152, 222, 115), width=3)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG, "PNG")

    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)
    rgb = img.convert("RGB").resize((1024, 1024))
    alpha = img.getchannel("A").convert("RGB").resize((1024, 1024))
    prev = Image.new("RGB", (2068, 1024), (18, 20, 24))
    prev.paste(rgb, (0, 0))
    prev.paste(alpha, (1044, 0))
    prev.save(PREVIEW_PNG, "PNG")
    print(f"WROTE {OUT_PNG} ({img.size}, {OUT_PNG.stat().st_size} bytes)")
    print(f"WROTE {PREVIEW_PNG} ({prev.size})")


if __name__ == "__main__":
    build_atlas()
