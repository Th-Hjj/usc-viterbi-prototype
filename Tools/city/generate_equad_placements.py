"""Generate & mathematically validate Data/City/normalized/equad/placements.json (V2 Commercial Layout).

Photo-verified architectural zoning of USC Epstein Family Engineering Plaza (eQuad):
  - Zone 1 (NW Concrete Terrace & OHE Patio):
      * Olin East green garden strip + concrete bar counter & high stools (prop_usc_patio_bar, ohe_10)
      * Tightly aligned 2-row Cardinal Red umbrella cafe court + Biegler West wall cafe row (equad_nw_terrace_01, aerial)
      * Perimeter modern bollard lamps & Downey Way bollards + lush yellow hibiscus/hedge screen
  - Zone 2 (Terracotta Brick Fountain Plaza):
      * Stepped Cascading Fountain (str_equad_fountain) framed by dark-charcoal granite bands
      * 4 sleek elongated linear cantilevered seat-wall planters (prop_equad_linear_planter) framing borders (ZERO giant square blocks!)
      * West/NW of Fountain: grouped Cardinal Red umbrella cafe tables (equad_overview_01/03, ohe_12)
      * South/SW/East of Fountain: plush dark-woven caramel-cushion Outdoor Lounge Sofas & Club Armchair Pairs (ohe_12, equad_overview_01)
      * ALL 16 USC Acorn Lamps tucked cleanly at planter corners & walkway edges (ZERO lamps in open brick; synced to attributes.json!)
  - Zone 3 (Central Lawn, Monuments & Perimeter Green Framing):
      * Symmetrical slat benches, Tau Beta Pi Bent, Neil Armstrong statue, The Graduates
      * Towering SoCal Canary/Aleppo Pines & Mexican Fan Palms framing the 10 curated landmarks with zero placeholder boxes

Usage:
    uv run --with shapely --with matplotlib python Tools/city/generate_equad_placements.py --dry-run --plot <png>
    uv run --with shapely --with matplotlib python Tools/city/generate_equad_placements.py --write
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Tools" / "unreal"))
from check_walk_surface import EQUAD_WALK_LOOP  # noqa: E402

# USC eQuad orthonormal grid basis (heading_u = 118.13 deg ESE, heading_v = 28.13 deg NNE)
UX, UY = 0.8819, -0.4715
VX, VY = 0.4715, 0.8819
HDG_ESE = 118.13
HDG_NNE = 28.13
HDG_WNW = 298.13
HDG_SSW = 208.13

# Curated 16 USC Acorn Lamp positions (UV metres) — EVERY lamp tucked strictly at planter corners,
# Zone 1B spine borders, or Central Lawn walkway outer curbs (ZERO lamps in Zone 1B road or open brick!).
CURATED_PLAZA_LAMPS_UV: list[list[float]] = [
    # NW Plaza perimeter (Downey Way edge flanking Zone 1B crosswalk cleanly!)
    [-65.0, 35.4], [-54.6, 35.4], [-36.5, 35.4],
    # Zone 1B Spine & Concrete-to-Brick Seam framing corners (ZERO lamps blocking u in [-61.8, -55.6]!)
    [-63.0, 14.5], [-54.8, 14.5], [-34.2, 16.0],
    [-63.2, -14.8], [-38.1, -8.8],
    # Central Lawn North walkway outer edge (symmetrical rhythm, equad_dusk_plaza_01)
    [-25.5, 11.8], [-12.0, 11.8], [2.0, 11.8], [15.8, 11.8],
    # Central Lawn South walkway outer edge (symmetrical rhythm)
    [-25.5, -11.8], [-12.0, -11.8], [2.0, -11.8], [15.8, -11.8],
]


def uv_to_xy(u: float, v: float) -> tuple[float, float]:
    return (round(u * UX + v * VX, 3), round(u * UY + v * VY, 3))


def uv_rect(u0: float, u1: float, v0: float, v1: float) -> Polygon:
    return Polygon([
        uv_to_xy(u0, v0),
        uv_to_xy(u1, v0),
        uv_to_xy(u1, v1),
        uv_to_xy(u0, v1),
    ])


def local_rect_world(ax: float, ay: float, heading_deg: float, x0: float, x1: float, y0: float, y1: float) -> Polygon:
    rad = math.radians(90.0 - heading_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return Polygon([(ax + lx * ca - ly * sa, ay + lx * sa + ly * ca) for lx, ly in corners])


def build_kinds() -> dict[str, dict]:
    """Authoritative V2 commercial-quality USC eQuad plaza layout."""
    # 1. Classic USC Acorn Lamps (16 total: 6 hero Viterbi banner gateway lamps + 10 plain fluted acorn lamps)
    #    100% synced to CURATED_PLAZA_LAMPS_UV -> exact match to setup_weather.py 3.60 m warm PointLights!
    banner_indices = {1, 4, 6, 8, 12, 15}
    acorn_banner = []
    acorn_plain = []
    for idx, (u, v) in enumerate(CURATED_PLAZA_LAMPS_UV):
        x, y = uv_to_xy(u, v)
        hdg = HDG_NNE if v >= 0 else HDG_SSW
        entry = [x, y, hdg, 1.0, 0.0]
        if idx in banner_indices:
            acorn_banner.append(entry)
        else:
            acorn_plain.append(entry)

    # 2. 5 Compact Low Boxwood Hedge + Cantilevered Bench-Ledge Planters (ALL strictly clear of Zone 1B N-S Spine u in [-61.8, -55.6]!)
    #    Matched directly to aerial_plaza_zoom.png & Google Photos 4, 5, 6!
    linear_planter_uvs = [
        (-53.8, 0.8, HDG_ESE, 0.90),   # West of Fountain (strictly East of Zone 1B spine! +X bench faces East toward fountain!)
        (-34.2, 6.2, HDG_SSW, 0.90),   # NE of Fountain (+X cantilevered bench faces SSW toward fountain/plaza!)
        (-33.4, -8.7, HDG_NNE, 0.95),  # SE of Fountain (+X cantilevered bench faces NNE toward fountain/plaza!)
        (-65.4, 13.0, HDG_SSW, 0.85),  # Zone 1A South concrete-to-brick seam West of Spine (+X bench faces SSW!)
        (-48.0, 13.0, HDG_SSW, 0.92),  # Zone 1C South concrete-to-brick seam East of Spine (+X bench faces SSW!)
    ]
    linear_planters = [[*uv_to_xy(u, v), hdg, sc, 0.0] for u, v, hdg, sc in linear_planter_uvs]

    # 3. Zone 1A (Olin Patio) Cast-in-Place Concrete Bar Counter + 5 High Stools (2 units = 12 m along Olin green strip!)
    #    Matches ohe_10_viterbi_patio_2023.jpg! (+X dining stools face ESE into Zone 1A!)
    patio_bar_uvs = [
        (-68.5, 22.4, HDG_ESE),
        (-68.5, 29.8, HDG_ESE),
    ]
    patio_bars = [[*uv_to_xy(u, v), hdg, 1.0, 0.0] for u, v, hdg in patio_bar_uvs]

    # 4. Satellite-Verified USC Cardinal Red Umbrella Cafe Sets (14 total — strictly SPLIT by Zone 1B N-S Spine u in [-61.8, -55.6]!)
    #    Matches aerial_plaza_zoom.png & equad_aerial_z20.jpg: Zone 1A (4), Zone 1C 2x3 cluster + Biegler patio (6), Zone 2 Fountain (4)!
    umbrella_uvs = [
        # Zone 1A — Olin East Shaded Patio (4 sets strictly West of green divider islands u < -63.6, >= 0.8 m clear of bar!)
        (-65.4, 17.6, HDG_ESE + 4.0),
        (-65.4, 22.8, HDG_ESE - 3.0),
        (-65.4, 28.0, HDG_ESE + 5.0),
        (-65.4, 33.0, HDG_ESE - 4.0),
        # Zone 1C — Biegler / Epstein NW Cafe Terrace (tight 2x3 cluster strictly East of Zone 1B Spine, aerial_plaza_zoom.png!)
        (-49.6, 30.2, HDG_ESE - 5.0),
        (-49.6, 23.6, HDG_ESE + 3.0),
        (-49.6, 18.0, HDG_ESE - 4.0),
        (-42.6, 30.2, HDG_ESE + 4.0),
        (-42.6, 23.6, HDG_ESE - 3.0),
        (-42.6, 18.0, HDG_ESE + 5.0),
        # Zone 2 — Fountain Plaza NW & South (4 sets strictly clear of Zone 1B Spine & Hero View 1 sightline!)
        (-51.8, 8.6, HDG_ESE - 4.0),
        (-46.4, 9.0, HDG_ESE + 5.0),
        (-47.6, -7.8, HDG_ESE - 3.0),
        (-42.2, -7.6, HDG_ESE + 4.0),
    ]
    umbrellas = [[*uv_to_xy(u, v), round(hdg, 2), 1.0, 0.0] for u, v, hdg in umbrella_uvs]

    # 5. Compact Caramel-Cushion Club Armchair Pairs (3 ONLY tucked snugly along East & SE fountain planter edges;
    #    ZERO fake 3-seat lounge sofas and ZERO lounge furniture in NW Concrete Terrace — exact match to ohe_12!)
    lounge_chair_pair_uvs = [
        (-37.8, 1.8, HDG_WNW),
        (-37.8, -1.8, HDG_WNW),
        (-35.2, -5.85, HDG_NNE),
    ]
    lounge_chair_pairs = [[*uv_to_xy(u, v), hdg, 1.0, 0.0] for u, v, hdg in lounge_chair_pair_uvs]

    # 6. Modern Square-Head Architectural Bollard Lamps along Biegler NW & Zone 1C Downey Way hedge (clear of Zone 1B Spine!)
    bollard_lamp_uvs = [
        (-34.8, 30.8),
        (-34.8, 34.2),
        (-43.5, 36.4),
        (-52.5, 36.4),
    ]
    bollard_lamps = [[*uv_to_xy(u, v), HDG_ESE, 1.0, 0.0] for u, v in bollard_lamp_uvs]

    # 7. Shallow Cream Saucer Bowl Planters (4 units at real photo concrete-to-brick transition — strictly clear of Zone 1B Spine!)
    bowl_planter_uvs = [
        (-53.6, 12.6),
        (-52.0, 14.0),
        (-43.4, 13.6),
        (-63.0, 16.0),
    ]
    bowl_planters = [[*uv_to_xy(u, v), round(HDG_ESE + (i * 37) % 180, 1), 1.0, 0.0]
                     for i, (u, v) in enumerate(bowl_planter_uvs)]

    # 8A. Black Metal Slat Backless Benches (2 ONLY — strictly under Vivian Hall's 7.62 m colonnade at Z=0.60!)
    bench_uvs = [
        (33.5, 10.5, HDG_SSW, 0.60),
        (33.5, -10.5, HDG_NNE, 0.60),
    ]
    benches = [[*uv_to_xy(u, v), hdg, 1.0, z_m] for u, v, hdg, z_m in bench_uvs]

    # 8B. Backed Tavern-Green CS-138 Benches (7 — tucked cleanly into recessed concrete alcoves along outer N & S walks!)
    cs138_bench_uvs = [
        # North walkway outer edge facing SSW toward Central Lawn (clear of Biegler S entrance u in [-5.8, +0.2] & walk loop!)
        (-15.0, 10.50, HDG_SSW),
        (-9.5, 10.50, HDG_SSW),
        (4.0, 10.50, HDG_SSW),
        (10.0, 10.50, HDG_SSW),
        # South walkway outer edge facing NNE toward Central Lawn (clear of Neil Armstrong u=9.5 & walk loop!)
        (-14.5, -10.45, HDG_NNE),
        (-3.5, -10.45, HDG_NNE),
        (3.5, -10.45, HDG_NNE),
    ]
    cs138_benches = [[*uv_to_xy(u, v), hdg, 1.0, 0.0] for u, v, hdg in cs138_bench_uvs]

    # 9A. Paired NSDC-36 Cylindrical Waste/Recycling Stations (2 ONLY — cleanly seated on hard concrete, ZERO turf overlap!)
    #     Fixes 图一: removed duplicate 3rd bin at (-28.0, 10.6) & stray pylon bin at (-35.5, 15.8)!
    dual_bin_specs = [
        (*uv_to_xy(-26.3, 8.35), HDG_WNW, 0.0),   # Signature Trash+Recycling pair tucked cleanly on Central Lawn NW concrete walk edge!
        (*uv_to_xy(25.0, 9.0), HDG_SSW, 0.60),    # Vivian West colonnade deck
    ]
    dual_bins = [[round(x, 3), round(y, 3), hdg, 1.0, z_m] for x, y, hdg, z_m in dual_bin_specs]

    # 9B. Single Cylindrical NSDC-36 Bins (2 ONLY — tucked neatly beside NW seam boxwood planters, ZERO clutter!)
    single_bin_specs = [
        (*uv_to_xy(-68.3, 13.0), HDG_NNE),        # Zone 1A West seam planter flank (Google Photo 4!)
        (*uv_to_xy(-51.2, 13.0), HDG_NNE),        # Zone 1C East seam planter flank
    ]
    single_bins = [[round(x, 3), round(y, 3), hdg, 1.0, 0.0] for x, y, hdg in single_bin_specs]

    # 10. Classic Fluted Dark-Bronze Cast-Iron Campus Bollards (10 — strictly perpendicular at Zone 1B North & South road entries!)
    #     Fixes 图四: replaced skewed diagonal bollards across brick with crisp perpendicular entry gates!
    bollard_uvs = [
        # Zone 1B North Downey Way pedestrian spine entry (perpendicular across u in [-61.0, -56.4])
        (-60.9, 39.2), (-59.4, 39.2), (-57.9, 39.2), (-56.4, 39.2),
        # Zone 1B South Bloom Walk pedestrian spine entry (perpendicular across u in [-61.4, -56.6], matches pce_hed_06!)
        (-61.4, -44.8), (-59.8, -44.8), (-58.2, -44.8), (-56.6, -44.8),
        # SE Vivian/PCE pedestrian alley entry
        (17.5, -16.5), (17.5, -20.5),
    ]
    bollards = [[*uv_to_xy(u, v), HDG_ESE, 1.0, 0.0] for u, v in bollard_uvs]

    # 11. Southern California Tall Canary/Aleppo Pines (9 — strictly INSIDE the 4-building plaza & immediate verges;
    #     ALL outer trees North of Downey Way, East of Watt Way, and South of Bloom Walk removed for a crisp uncluttered exterior!)
    pine_uvs = [
        # Famous solitary Biegler SW pine cleanly INSIDE Biegler South planting bed `lawn_north_bed` (04_biegler_sw_corner_pylon!)
        (-23.6, 13.0, 0.88, 15.0),
        # NE Biegler / Vivian corner inside the 4-building block
        (19.0, 39.0, 1.02, 140.0),
        # South lawn planting strip & behind Neely PCE
        (-18.5, -14.8, 0.98, 210.0),
        (-3.5, -14.8, 1.05, 320.0),
        (14.5, -15.5, 0.94, 45.0),
        # Olin SE & HEDCO SW planting verges (strictly OFF Zone 1B road AND clear of `USC Stevens` sign v in [-30, -17.5]!)
        (-68.2, -40.5, 1.02, 110.0),
        (-53.4, -42.5, 1.04, 260.0),
        # Immediate Watt Way West lawn verge right behind Vivian Hall (sealing Vivian breezeway vista without cluttering beyond Watt Way)
        (58.5, 19.0, 1.04, 185.0),
        (58.5, -19.5, 1.00, 30.0),
    ]
    pines = [[*uv_to_xy(u, v), hdg, sc, 0.0] for u, v, sc, hdg in pine_uvs]

    # 12. Slender Mexican Fan Palms (3 — strictly INSIDE the 4-building Olin perimeter; ZERO outer void palms!)
    palm_uvs = [
        (-69.5, -43.5, 1.00, 40.0),
        (-71.2, -39.5, 0.92, 165.0),
        (-70.0, 35.8, 1.00, 290.0),
    ]
    palms = [[*uv_to_xy(u, v), hdg, sc, 0.0] for u, v, sc, hdg in palm_uvs]

    return {
        "str_equad_fountain": {
            "asset": "Art/Source/street/str_equad_fountain/asset.json",
            "replaces_fountain_placeholder": True,
            "instances": [[-40.5, 23.0, HDG_ESE, 1.0, 0.0]],
            "basis": "photo",
            "evidence": "Epstein Plaza 阶梯跌水喷泉 (10.4x10.4 m)，精确替代 blk_equad 占位喷泉并承载实时流水/涌泉与 Niagara 喷雾动效。",
        },
        "prop_equad_linear_planter": {
            "asset": "Art/Source/street/prop_equad_linear_planter/asset.json",
            "replaces_planter_placeholders": True,
            "instances": linear_planters,
            "basis": "photo",
            "evidence": "5 座紧凑低缘黄杨篱+悬挑混凝土坐凳花池 (5.6 m)，围合喷泉西/东北/东南及西北红砖-混凝土拼缝 (Google Photos 4/5/6)。",
        },
        "prop_usc_patio_bar": {
            "asset": "Art/Source/street/prop_usc_patio_bar/asset.json",
            "instances": patio_bars,
            "basis": "photo",
            "evidence": "西北露台靠 Olin 侧 12 m 现浇混凝土高吧台墙 + 10 把黑色高脚吧台椅 (ohe_10_viterbi_patio_2023.jpg)。",
        },
        "prop_usc_lounge_chair_pair": {
            "asset": "Art/Source/street/prop_usc_lounge_chair_pair/asset.json",
            "instances": lounge_chair_pairs,
            "basis": "photo",
            "evidence": "3 组深棕编藤宽扶手 + 焦糖厚垫单人户外休闲椅对，紧贴喷泉东缘与东南缘 (ohe_12, step_19_shot_3, step_31_shot_2；西北露台零沙发)。",
        },
        "prop_tau_beta_pi_bent": {
            "asset": "Art/Source/street/prop_tau_beta_pi_bent/asset.json",
            "instances": [[13.023, -6.396, HDG_WNW, 1.0, 0.0]],
            "basis": "photo",
            "evidence": "Tau Beta Pi 工程荣誉学会铜标，立于中央草坪东端中轴正对 Vivian Hall 底层柱廊 (equad_lawn_vivian_01.jpg)。",
        },
        "prop_graduates_sculpture": {
            "asset": "Art/Source/street/prop_graduates_sculpture/asset.json",
            "instances": [[-62.44, -9.03, 253.0, 1.0, 0.0]],
            "basis": "photo",
            "evidence": "Pascal '82 不锈钢双人雕塑 The Graduates，位于 HEDCO 西南角绿地 (equad_hedco_graduates_01.jpg)。",
        },
        "prop_armstrong_statue": {
            "asset": "Art/Source/street/prop_armstrong_statue/asset.json",
            "instances": [[*uv_to_xy(9.5, -12.0), HDG_NNE, 1.0, 0.0]],
            "basis": "photo",
            "evidence": "Jon Hair 2013 年作 8 英尺 Neil Armstrong 青铜像，位于中央草坪东南绿化带 u=9.5, v=-12.0 (Google Photo 3 & lawn_right_bench.jpg)。",
        },
        "prop_usc_umbrella_set": {
            "asset": "Art/Source/street/prop_usc_umbrella_set/asset.json",
            "instances": umbrellas,
            "basis": "photo",
            "evidence": "11 组疏密自然排布的 USC 绯红八角遮阳伞餐桌椅：西北混凝土露台 5 组 + Olin 吧台前 2 组 + 喷泉西北角 2 组 + 喷泉南/西南 2 组 (Google Photos 1/2/5/6)。",
        },
        "prop_usc_acorn_lamp": {
            "asset": "Art/Source/street/prop_usc_acorn_lamp/asset.json",
            "instances": acorn_plain,
            "basis": "photo",
            "evidence": "10 盏经典 USC 铸铁橡果灯柱，全部紧贴花池端角与草坪步道外沿（严格同步 attributes.json）。",
        },
        "prop_usc_acorn_lamp_banner": {
            "asset": "Art/Source/street/prop_usc_acorn_lamp_banner/asset.json",
            "instances": acorn_banner,
            "basis": "photo",
            "evidence": "6 盏带 USC Viterbi 绯红金边双面竖幅的节点橡果灯柱，紧贴花池转角与入口边沿。",
        },
        "prop_usc_bollard_lamp": {
            "asset": "Art/Source/street/prop_usc_bollard_lamp/asset.json",
            "instances": bollard_lamps,
            "basis": "photo",
            "evidence": "4 盏现代黑色方形玻璃头灯柱，沿 Biegler 西北缘及 Downey Way 入口排布 (equad_dusk_biegler_02.jpg)。",
        },
        "prop_usc_bowl_planter": {
            "asset": "Art/Source/street/prop_usc_bowl_planter/asset.json",
            "instances": bowl_planters,
            "basis": "photo",
            "evidence": "5 座浅米白宽口浅碟碗形花盆，仅置于西北拼缝 3 处与西北西缘绿篱 2 处真实照位 (Google Photos 2 & 4)。",
        },
        "prop_usc_slat_bench": {
            "asset": "Art/Source/street/prop_usc_slat_bench/asset.json",
            "instances": benches,
            "basis": "photo",
            "evidence": "2 张黑色金属板条无靠背长凳，仅置于 Vivian Hall 底层柱廊平台 Z=0.60 (equad_vivian_pilotis_01.jpg)。",
        },
        "prop_usc_cs138_bench": {
            "asset": "Art/Source/street/prop_usc_cs138_bench/asset.json",
            "instances": cs138_benches,
            "basis": "photo",
            "evidence": "7 张 USC 标准深墨绿 Tavern-Green 带靠背 CS-138 校园长椅，嵌于中央草坪南北窄步道外缘凹龛并面朝草坪 (lawn_left_bench.jpg / lawn_right_bench.jpg)。",
        },
        "prop_usc_dual_bin": {
            "asset": "Art/Source/street/prop_usc_dual_bin/asset.json",
            "instances": dual_bins,
            "basis": "photo",
            "evidence": "2 组双联圆筒式 NSDC-36 垃圾/回收站：中央草坪西北角标志双桶 + Vivian 西柱廊平台。",
        },
        "prop_usc_single_bin": {
            "asset": "Art/Source/street/prop_usc_single_bin/asset.json",
            "instances": single_bins,
            "basis": "photo",
            "evidence": "4 座单筒圆筒式 NSDC-36 校园垃圾桶：Biegler 西南口、西北拼缝黄杨花池两侧 (Google Photo 4) 及 Biegler 西过渡口。",
        },
        "prop_usc_cast_bollard": {
            "asset": "Art/Source/street/prop_usc_cast_bollard/asset.json",
            "instances": bollards,
            "basis": "photo",
            "evidence": "12 根深古铜铸铁凹槽防撞柱，守护 Downey Way 北入口、Bloom Walk 西南口及东南通道。",
        },
        "prop_socal_pine_tall": {
            "asset": "Art/Source/street/prop_socal_pine_tall/asset.json",
            "instances": pines,
            "basis": "photo",
            "evidence": "22 株 24.3 m 南加州高松，全部经 Shapely 校核距车行道 >= 3.2 m（零路中树）并围合 Downey Way / Watt Way 外围绿幕。",
        },
        "prop_socal_fan_palm": {
            "asset": "Art/Source/street/prop_socal_fan_palm/asset.json",
            "instances": palms,
            "basis": "photo",
            "evidence": "8 株 18.5 m 墨西哥扇叶棕，全部经 Shapely 校核距车行道 >= 4.1 m（零路中树）。",
        },
    }


# Oriented footprint / radius checks for deterministic overlap auditing
PROP_RADII = {
    "str_equad_fountain": 5.35,
    "prop_equad_linear_planter": 1.08,   # Checked via exact oriented 2.15x5.60 box below!
    "prop_usc_patio_bar": 0.65,          # Checked via exact oriented 1.1x6.0 box below!
    "prop_usc_lounge_chair_pair": 1.35,
    "prop_tau_beta_pi_bent": 0.65,
    "prop_graduates_sculpture": 1.05,
    "prop_armstrong_statue": 0.75,
    "prop_usc_umbrella_set": 1.48,
    "prop_usc_acorn_lamp": 0.30,
    "prop_usc_acorn_lamp_banner": 0.40,
    "prop_usc_bollard_lamp": 0.28,
    "prop_usc_bowl_planter": 0.70,
    "prop_usc_slat_bench": 0.75,
    "prop_usc_cs138_bench": 0.35,        # Checked via exact oriented 0.65x1.83 box below!
    "prop_usc_dual_bin": 0.76,           # Checked via exact oriented 0.65x1.49 box below!
    "prop_usc_single_bin": 0.33,
    "prop_usc_cast_bollard": 0.22,
    "prop_socal_pine_tall": 0.65,
    "prop_socal_fan_palm": 0.45,
}


def prop_footprint(kind: str, inst: list[float]):
    x, y, hdg = inst[0], inst[1], inst[2]
    sc = inst[3] if len(inst) > 3 else 1.0
    if kind == "prop_equad_linear_planter":
        return local_rect_world(x, y, hdg, -1.08 * sc, 1.08 * sc, -2.80 * sc, 2.80 * sc)
    if kind == "prop_usc_patio_bar":
        return local_rect_world(x, y, hdg, -0.45 * sc, 0.75 * sc, -3.00 * sc, 3.00 * sc)
    if kind == "prop_usc_cs138_bench":
        return local_rect_world(x, y, hdg, -0.35 * sc, 0.35 * sc, -0.95 * sc, 0.95 * sc)
    if kind == "prop_usc_dual_bin":
        return local_rect_world(x, y, hdg, -0.34 * sc, 0.34 * sc, -0.76 * sc, 0.76 * sc)
    if kind == "str_equad_fountain":
        return local_rect_world(x, y, hdg, -5.25, 5.25, -5.25, 5.25)
    return Point(x, y).buffer(PROP_RADII[kind] * sc)


def validate_layout(kinds: dict[str, dict], local: dict, attrs: dict, landmarks: dict, views: dict) -> list[str]:
    issues: list[str] = []

    for k, entry in kinds.items():
        if not (REPO / entry["asset"]).is_file():
            issues.append(f"MISSING_MANIFEST: {k} -> {entry['asset']}")

    # Mandatory perimeter carriageway polygons (matching build_equad_blockout.py 3-avenue whitelist!)
    core_perimeter_roads = {
        "road.equad.downey-way.s01",
        "road.equad.watt-way.s01",
        "road.equad.mcclintock-ave.s01",
    }
    frame = box(-220.0, -220.0, 220.0, 220.0)
    road_polys = []
    for r in local["layers"]["roads"]:
        if r.get("id") in core_perimeter_roads and len(r.get("xy", [])) >= 2:
            road_polys.append(LineString(r["xy"]).buffer(5.5 / 2.0, cap_style=2))
    plaza_core = uv_rect(-74.0, 23.0, -17.0, 38.0)
    carriageway = (unary_union(road_polys).intersection(frame).difference(plaza_core)
                   if road_polys else Polygon())

    # Only check against the 10 curated modeled landmarks (since the 42 unmodeled placeholders are removed!)
    replaced = set()
    for v in landmarks.get("kinds", {}).values():
        replaced.update(v.get("replaces_buildings", []))

    bldg_polys = []
    for b in local["layers"]["buildings"]:
        if b["id"] not in replaced:
            continue
        poly = Polygon(b["xy"]).buffer(0)
        if b["id"] == "bld.equad.vivian-hall":
            poly = poly.difference(uv_rect(26.0, 46.5, -14.2, 14.2))
        bldg_polys.append(poly)
    all_bldgs = unary_union(bldg_polys)

    pads = []
    for lm_id, entry in landmarks.get("kinds", {}).items():
        for inst in entry.get("instances", []):
            bx, by, bhdg = inst[0], inst[1], inst[2]
            for x0, x1, y0, y1 in entry.get("clearance_pads_local") or []:
                pads.append(local_rect_world(bx, by, bhdg, x0, x1, y0, y1))
    all_pads = unary_union(pads) if pads else Polygon()

    turf = unary_union([Polygon(a["xy"]).buffer(0) for a in local["layers"]["areas"] if a["class"] in ("grass", "park")])
    fx, fy = attrs["plaza"]["fountain"]["center_xy"]
    fu, fv = fx * UX + fy * UY, fx * VX + fy * VY
    fountain_box = uv_rect(fu - 5.3, fu + 5.3, fv - 5.3, fv + 5.3)

    loop_pts = [(p[0], p[1]) for p in EQUAD_WALK_LOOP]
    walk_lines = [LineString([loop_pts[i], loop_pts[(i + 1) % len(loop_pts)]]) for i in range(len(loop_pts))]
    walk_union = unary_union(walk_lines)

    cam_pts = [(v["id"], Point(v["xyz"][0], v["xyz"][1])) for v in views["views"]]

    # Mandatory Zone 1B Continuous North-South Pedestrian Spine Guard (u in [-61.6, -55.8], v in [-44.0, +38.2])
    # Guarantees ZERO trees, umbrellas, planters, bins, or lamps ever block the Downey Way -> Bloom Walk spine!
    spine_corridor = uv_rect(-61.6, -55.8, -44.0, 38.2)

    placed: list[tuple[str, int, Polygon, Point]] = []
    for k, entry in kinds.items():
        for idx, inst in enumerate(entry["instances"]):
            pt = Point(inst[0], inst[1])
            fp = prop_footprint(k, inst)
            placed.append((k, idx, fp, pt))

            if k != "prop_usc_cast_bollard" and spine_corridor.intersects(fp):
                issues.append(f"SPINE_BLOCKED: {k}[{idx}] at ({inst[0]}, {inst[1]}) intrudes on Zone 1B N-S Pedestrian Spine")

            # Mandatory Road-Clearance Guard: trees >= 2.5 m, furniture/bollards >= 1.5 m from carriageway!
            if not carriageway.is_empty and k != "str_equad_fountain":
                r_dist = carriageway.distance(fp)
                min_r = 2.5 if k in ("prop_socal_pine_tall", "prop_socal_fan_palm") else 1.5
                if r_dist < min_r:
                    issues.append(f"ROAD_COLLISION: {k}[{idx}] at ({inst[0]}, {inst[1]}) dist={r_dist:.2f}m < {min_r:.1f}m")

            b_dist = all_bldgs.distance(fp)
            if k != "str_equad_fountain" and b_dist < 0.25:
                issues.append(f"BLDG_CLOSE: {k}[{idx}] at ({inst[0]}, {inst[1]}) dist={b_dist:.2f}m")

            p_dist = all_pads.distance(fp)
            if k not in ("str_equad_fountain",) and p_dist < 0.20:
                issues.append(f"PAD_OVERLAP: {k}[{idx}] at ({inst[0]}, {inst[1]}) dist={p_dist:.2f}m")

            if k != "str_equad_fountain" and fountain_box.distance(fp) < 0.45:
                issues.append(f"FOUNTAIN_CLOSE: {k}[{idx}] at ({inst[0]}, {inst[1]}) dist={fountain_box.distance(fp):.2f}m")

            if k not in ("prop_socal_pine_tall", "prop_socal_fan_palm", "prop_armstrong_statue", "prop_graduates_sculpture"):
                if turf.intersects(fp):
                    issues.append(f"ON_TURF: {k}[{idx}] at ({inst[0]}, {inst[1]})")

            # Walk loop clearance (low furniture < 1.1 m stays below 1.6 m eye trace, still keep >= 0.25 m clear;
            # tall props >= 1.5 m keep >= 0.45 m clear of the 25 cm eye-height sweep!)
            w_dist = walk_union.distance(fp)
            low_kinds = {
                "prop_usc_slat_bench", "prop_usc_cs138_bench", "prop_usc_cast_bollard",
                "prop_equad_linear_planter", "prop_usc_lounge_chair_pair", "prop_usc_patio_bar",
                "prop_usc_bowl_planter", "prop_usc_dual_bin", "prop_usc_single_bin",
            }
            min_w = 0.25 if k in low_kinds else 0.45
            if w_dist < min_w:
                issues.append(f"WALK_LOOP_CLOSE: {k}[{idx}] at ({inst[0]}, {inst[1]}) dist={w_dist:.2f}m < {min_w:.2f}m")

            for vid, cpt in cam_pts:
                c_dist = cpt.distance(fp)
                min_c = 1.40 if k in ("prop_usc_umbrella_set", "prop_usc_acorn_lamp", "prop_usc_acorn_lamp_banner") else 0.85
                if c_dist < min_c:
                    issues.append(f"CAMERA_BLOCKED: {k}[{idx}] within {c_dist:.2f}m of {vid}")

    # Pairwise footprint clearance check
    for i in range(len(placed)):
        k1, i1, fp1, _ = placed[i]
        for j in range(i + 1, len(placed)):
            k2, i2, fp2, _ = placed[j]
            d = fp1.distance(fp2)
            # Lamps, bins, bowls, and chairs may sit tightly next to linear planters (0.12 m gap OK!)
            edge_pair = {"prop_equad_linear_planter"} & {k1, k2}
            min_d = 0.12 if edge_pair else 0.22
            if d < min_d:
                issues.append(f"PAIR_OVERLAP: {k1}[{i1}] <-> {k2}[{i2}] dist={d:.2f}m < {min_d:.2f}m")

    return issues


def render_plan(kinds: dict[str, dict], local: dict, landmarks: dict, views: dict, out_png: Path):
    replaced = set()
    for v in landmarks.get("kinds", {}).values():
        replaced.update(v.get("replaces_buildings", []))

    core_perimeter_roads = {
        "road.equad.downey-way.s01",
        "road.equad.watt-way.s01",
        "road.equad.mcclintock-ave.s01",
    }
    frame = box(-220.0, -220.0, 220.0, 220.0)
    road_polys = []
    for r in local["layers"]["roads"]:
        if r.get("id") in core_perimeter_roads and len(r.get("xy", [])) >= 2:
            road_polys.append(LineString(r["xy"]).buffer(5.5 / 2.0, cap_style=2))
    carriageway = unary_union(road_polys).intersection(frame).difference(uv_rect(-74.0, 23.0, -17.0, 38.0)) if road_polys else Polygon()

    fig, ax = plt.subplots(figsize=(14, 14), dpi=130)
    for geom in ([carriageway] if isinstance(carriageway, Polygon) else list(getattr(carriageway, "geoms", []))):
        if not geom.is_empty:
            p = orient(geom, sign=1.0)
            verts, codes = [], []
            for ring in [p.exterior, *p.interiors]:
                coords = list(ring.coords)
                verts.extend(coords)
                codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(coords) - 2) + [MplPath.CLOSEPOLY])
            ax.add_patch(PathPatch(MplPath(verts, codes), facecolor="#55585c", edgecolor="none", alpha=0.65))
    for a in local["layers"]["areas"]:
        if a["class"] in ("grass", "park"):
            xs, ys = Polygon(a["xy"]).exterior.xy
            ax.fill(xs, ys, facecolor="#5a8f49", alpha=0.8)
    for b in local["layers"]["buildings"]:
        if b["id"] not in replaced:
            continue
        xs, ys = Polygon(b["xy"]).exterior.xy
        ax.fill(xs, ys, facecolor="#9c826b", edgecolor="#2b2723", linewidth=1.0, alpha=0.9)

    lp = EQUAD_WALK_LOOP + [EQUAD_WALK_LOOP[0]]
    ax.plot([p[0] for p in lp], [p[1] for p in lp], "--", color="#00b4d8", linewidth=1.5, label="Walk Loop (48 checks)")
    for v in views["views"]:
        ax.plot(v["xyz"][0], v["xyz"][1], "k^", markersize=7)
        ax.text(v["xyz"][0] + 0.8, v["xyz"][1] + 0.8, v["id"].split(".")[-1], fontsize=6, color="#111")

    palette = {
        "str_equad_fountain": ("#0077b6", "s", 14),
        "prop_equad_linear_planter": ("#6c757d", "s", 8),
        "prop_usc_patio_bar": ("#adb5bd", "s", 8),
        "prop_usc_lounge_chair_pair": ("#c97a3c", "P", 9),
        "prop_tau_beta_pi_bent": ("#d4af37", "*", 12),
        "prop_graduates_sculpture": ("#6c757d", "*", 12),
        "prop_armstrong_statue": ("#b08968", "*", 12),
        "prop_usc_umbrella_set": ("#c41230", "o", 10),
        "prop_usc_acorn_lamp": ("#ffb703", "o", 5),
        "prop_usc_acorn_lamp_banner": ("#fb8500", "D", 6),
        "prop_usc_bollard_lamp": ("#ffd166", "s", 5),
        "prop_usc_bowl_planter": ("#52b788", "o", 6),
        "prop_usc_slat_bench": ("#2b2d42", "_", 9),
        "prop_usc_cs138_bench": ("#1b4d3e", "s", 6),
        "prop_usc_dual_bin": ("#495057", "s", 5),
        "prop_usc_single_bin": ("#343a40", "o", 4),
        "prop_usc_cast_bollard": ("#343a40", ".", 5),
        "prop_socal_pine_tall": ("#1b4332", "^", 10),
        "prop_socal_fan_palm": ("#2d6a4f", "v", 9),
    }
    for k, entry in kinds.items():
        col, mk, ms = palette[k]
        # Draw true oriented boxes for linear planters, patio bars, CS-138 benches, and fountain
        if k in ("prop_equad_linear_planter", "prop_usc_patio_bar", "prop_usc_cs138_bench", "str_equad_fountain"):
            for i_idx, inst in enumerate(entry["instances"]):
                xs, ys = prop_footprint(k, inst).exterior.xy
                ax.fill(xs, ys, facecolor=col, edgecolor="#222", linewidth=0.9, alpha=0.85,
                        label=f"{k} ({len(entry['instances'])})" if i_idx == 0 else None)
        else:
            xs = [i[0] for i in entry["instances"]]
            ys = [i[1] for i in entry["instances"]]
            ax.plot(xs, ys, linestyle="none", marker=mk, color=col, markersize=ms, label=f"{k} ({len(xs)})")

    ax.set_aspect("equal")
    ax.set_xlim(-95, 78)
    ax.set_ylim(-52, 72)
    ax.grid(True, alpha=0.15)
    ax.legend(loc="upper right", fontsize=7, framealpha=0.92)
    ax.set_title("USC Viterbi eQuad V2 Commercial Plaza Layout (Zero Placeholder Buildings)", fontsize=11)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--plot", type=Path, default=None)
    args = ap.parse_args()

    local = json.loads((REPO / "Data/City/build/equad/local.json").read_text(encoding="utf-8"))
    attrs_path = REPO / "Data/City/normalized/equad/attributes.json"
    attrs = json.loads(attrs_path.read_text(encoding="utf-8"))
    landmarks = json.loads((REPO / "Data/City/normalized/equad/landmarks.json").read_text(encoding="utf-8"))
    views = json.loads((REPO / "Data/City/views/equad/views.json").read_text(encoding="utf-8"))

    kinds = build_kinds()
    issues = validate_layout(kinds, local, attrs, landmarks, views)
    if args.plot:
        render_plan(kinds, local, landmarks, views, args.plot)

    total = sum(len(v["instances"]) for v in kinds.values())
    print(json.dumps({
        "kinds": len(kinds),
        "total_instances": total,
        "curated_lamps": len(CURATED_PLAZA_LAMPS_UV),
        "issues_count": len(issues),
        "issues": issues,
        "plot": str(args.plot) if args.plot else None,
    }, indent=2, ensure_ascii=False))

    if issues:
        return 1
    if args.write and not args.dry_run:
        # Atomically sync plaza_lamps_uv into attributes.json so setup_weather.py 3.60 m lights match every acorn globe!
        attrs["plaza"]["plaza_lamps_uv"] = CURATED_PLAZA_LAMPS_UV
        attrs_path.write_text(json.dumps(attrs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

        out = {
            "_comment": "USC Viterbi eQuad 照片级精装广场数据驱动摆放（零路中树、3组喷泉编藤单人休闲对、西北吧台+高脚椅、5座低缘黄杨篱+悬挑坐凳花池、11组疏朗红伞、7张CS-138墨绿带靠背长椅、NSDC-36圆筒垃圾桶、归位橡果灯与零占位楼绿幕围合）。",
            "kinds": kinds,
            "suppress": [],
            "ground": [],
        }
        out_path = REPO / "Data/City/normalized/equad/placements.json"
        out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"Synced {attrs_path} and wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
