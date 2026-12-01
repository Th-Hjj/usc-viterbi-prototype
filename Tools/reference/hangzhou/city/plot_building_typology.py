"""Validate building_typology.json and plot the Wulin Parcel Allocation Map.

Usage (from repository root):
    uv run --with shapely --with matplotlib --with pillow python Tools/city/plot_building_typology.py wulin
    uv run --with shapely --with matplotlib --with pillow python Tools/city/plot_building_typology.py wulin --sat-check path/to/check.png

Outputs:
    Docs/buildings/<district>-parcel-allocation-map.png  (pure vector map, safe for Git)
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Polygon, box, shape
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parents[2]

TYPE_COLORS = {
    "LM": ("#8E84B8", "#4B3F72", "LM · 精细地标建筑（10 组 / 15 轮廓）"),
    "RES-OLD": ("#E8835B", "#9A3F1F", "RES-OLD · 杭州 6F 老小区步梯楼"),
    "RES-HIGH": ("#D95F8C", "#8A244D", "RES-HIGH · 现代高层住宅/商住公寓"),
    "OFF-STD": ("#5B8EC9", "#284E7A", "OFF-STD · 普通办公/行政楼"),
    "COM-LOW": ("#F2B84B", "#9E6A0C", "COM-LOW · 沿街低层社区商铺"),
    "COM-MID": ("#68B0AB", "#286460", "COM-MID · 非地标中大型商业裙楼"),
    "PUB-CIVIC": ("#82B366", "#3E6B27", "PUB-CIVIC · 基层公服/历史小楼"),
}

GATE_STYLE = {
    "allow": ("#1B8A5A", "^", "小区门岗（电动车可入）"),
    "walk_only": ("#E67E22", "s", "小区门岗（人行/推车）"),
    "locker_only": ("#C0392B", "D", "小区门岗（仅门外外卖柜）"),
}


def add_poly_patch(ax, poly, **kwargs):
    rings = [np.asarray(poly.exterior.coords)[:, :2]] + [np.asarray(r.coords)[:, :2] for r in poly.interiors]
    path = matplotlib.path.Path.make_compound_path(*[matplotlib.path.Path(r) for r in rings])
    ax.add_patch(mpatches.PathPatch(path, **kwargs))


def iter_polys(geom):
    if geom.is_empty:
        return []
    if hasattr(geom, "geoms"):
        return [g for g in geom.geoms if hasattr(g, "exterior") and g.area > 0.01]
    return [geom] if hasattr(geom, "exterior") and geom.area > 0.01 else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("district", default="wulin", nargs="?")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--sat-check", type=Path, default=None)
    args = parser.parse_args()

    district = args.district
    typo_path = REPO / "Data/City/normalized" / district / "building_typology.json"
    local_path = REPO / "Data/City/build" / district / "local.json"
    blk_path = REPO / "Data/City/build" / district / "blockout.json"
    out_path = args.out or (REPO / "Docs/buildings" / f"{district}-parcel-allocation-map.png")

    typo = json.loads(typo_path.read_text(encoding="utf-8"))
    loc = json.loads(local_path.read_text(encoding="utf-8"))
    blk = json.loads(blk_path.read_text(encoding="utf-8"))

    half = float(blk["half_extent_m"])
    frame = box(-half, -half, half, half)
    rc = blk["road_clearance"]
    road_polys = {k: shape(rc[k]).buffer(0) for k in ("carriageway", "cycle_track", "sidewalk", "footway")}
    road_union = unary_union(list(road_polys.values()))

    # 1. Validate 100% coverage of all OSM buildings
    osm_blds = {b["id"]: b for b in loc["layers"]["buildings"]}
    classified = {b["id"]: b for b in typo["existing_buildings"]}
    missing = sorted(set(osm_blds) - set(classified))
    extra = sorted(set(classified) - set(osm_blds))
    if missing or extra:
        print(f"ERROR: building mismatch! missing={missing}, extra={extra}", file=sys.stderr)
        return 1

    # 2. Validate infill zones against road_clearance
    zone_reports = []
    overlap_errors = []
    for z in typo["infill_zones"]:
        zpoly = Polygon(z["polygon_xy"]).buffer(0)
        road_ov = zpoly.intersection(road_union).area
        cw_ov = zpoly.intersection(road_polys["carriageway"]).area
        sw_ov = zpoly.intersection(road_polys["sidewalk"]).area
        zone_reports.append({
            "id": z["id"],
            "area_m2": round(zpoly.area, 1),
            "road_overlap_m2": round(road_ov, 2),
            "carriageway_overlap_m2": round(cw_ov, 2),
            "sidewalk_overlap_m2": round(sw_ov, 2),
            "estimated_buildings": z["estimated_buildings"],
        })
        if road_ov > 5.0:
            overlap_errors.append(f"{z['id']}: road_overlap={road_ov:.2f} m2 (cw={cw_ov:.2f}, sw={sw_ov:.2f})")

    counts = {}
    for entry in typo["existing_buildings"]:
        counts[entry["typology"]] = counts.get(entry["typology"], 0) + 1
    total_infill_blds = sum(z["estimated_buildings"] for z in typo["infill_zones"])
    all_gates = [g for z in typo["infill_zones"] for g in z.get("gates", [])] + typo.get("existing_residential_gates", [])

    report = {
        "district": district,
        "osm_buildings_total": len(osm_blds),
        "osm_counts_by_typology": counts,
        "infill_zones_count": len(typo["infill_zones"]),
        "infill_estimated_buildings": total_infill_blds,
        "total_gates": len(all_gates),
        "zone_validation": zone_reports,
        "overlap_errors": overlap_errors,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

    # 3. Render pure-vector Parcel Allocation Map (and optional satellite check)
    def render_map(target_path: Path, sat_img_path: Path | None = None):
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False
        fig, ax = plt.subplots(figsize=(18, 16), dpi=140)

        if sat_img_path is not None and sat_img_path.is_file():
            from PIL import Image
            img = Image.open(sat_img_path)
            ax.imshow(img, extent=[-341.4, 341.3, -341.8, 340.9], origin="upper", alpha=0.68, zorder=0)
            ax.set_facecolor("#22252A")
        else:
            ax.set_facecolor("#F4F3EE")

        # Draw park / plaza / water areas
        for area in loc["layers"].get("areas", []):
            ap = Polygon(area["xy"]).buffer(0).intersection(frame)
            col = "#B7D9F0" if area["class"] == "water" else ("#CBE2BD" if area["class"] == "park" else "#EAE2CE")
            for poly in iter_polys(ap):
                add_poly_patch(ax, poly, facecolor=col, edgecolor="none", alpha=0.45 if sat_img_path else 0.95, zorder=1)

        # Draw generated road clearance surfaces (respecting interior holes!)
        surf_style = [
            ("sidewalk", "#DDD9CE", 0.35 if sat_img_path else 0.95),
            ("footway", "#E6E1D5", 0.30 if sat_img_path else 0.85),
            ("cycle_track", "#9BBFD9", 0.40 if sat_img_path else 0.88),
            ("carriageway", "#4A4E54", 0.45 if sat_img_path else 0.92),
        ]
        for key, col, alpha in surf_style:
            for poly in iter_polys(road_polys[key].intersection(frame)):
                add_poly_patch(ax, poly, facecolor=col, edgecolor="none", alpha=alpha, zorder=2)

        # Draw infill residential/life zones (hatched semi-transparent parcels)
        zone_label_overrides = {
            "zone.wulin.wulin-xincun": (-294.0, -8.0, "[补全区] 武林/环北新村\n~6 栋 (RES-OLD)"),
            "zone.wulin.zhongshan-east-life": (296.0, 185.0, "[补全区] 中山北路东\n~4 栋 (RES-OLD)"),
            "zone.wulin.wanshouting-north": (-215.0, -116.0, "[补全区] 体育场路-万寿亭\n~3 栋 (RES-OLD)"),
            "zone.wulin.xiaobeimen-west-court": (256.0, 14.0, "[补全区] 小北门西侧院落\n~4 栋 (COM-LOW)"),
            "zone.wulin.zhijietansi-south": (-76.0, -312.0, "[补全区] 浙江大酒店南西邻块\n~4 栋 (RES-OLD/COM)"),
        }
        for z in typo["infill_zones"]:
            zp = Polygon(z["polygon_xy"]).buffer(0).intersection(frame)
            prim = z["primary_typology"]
            fc, ec, _ = TYPE_COLORS[prim]
            for poly in iter_polys(zp):
                add_poly_patch(ax, poly, facecolor=fc, edgecolor=ec, linewidth=1.8, linestyle="--", alpha=0.25, hatch="///", zorder=3)
            if z["id"] in zone_label_overrides:
                lx, ly, ltxt = zone_label_overrides[z["id"]]
            else:
                pt = zp.representative_point()
                lx, ly = max(-290.0, min(290.0, pt.x)), pt.y
                ltxt = f"[补全区] {z['name'].split('（')[0]}\n~{z['estimated_buildings']} 栋 ({prim})"
            ax.text(
                lx, ly, ltxt,
                fontsize=7.2, fontweight="bold", color="#3A180B", ha="center", va="center",
                bbox=dict(facecolor="#FFF7ED", edgecolor=ec, alpha=0.90, pad=1.8, linewidth=0.9),
                zorder=8, clip_on=True,
            )

        # Draw existing OSM buildings color-coded by typology
        skip_labels = {"bld.wulin.unnamed-010", "bld.wulin.unnamed-014", "bld.wulin.ruihao-center-hotel", "bld.wulin.hangzhou-theatre-ticket-office"}
        for entry in typo["existing_buildings"]:
            t = entry["typology"]
            if t == "EXCLUDED":
                continue
            b = osm_blds[entry["id"]]
            bp = Polygon(b["xy"]).buffer(0).intersection(frame)
            if bp.is_empty:
                continue
            fc, ec, _ = TYPE_COLORS[t]
            for poly in iter_polys(bp):
                add_poly_patch(ax, poly, facecolor=fc, edgecolor=ec, linewidth=1.1, alpha=0.84 if sat_img_path is None else 0.65, zorder=4)
            pt = bp.representative_point()
            if bp.area >= 220 and entry["id"] not in skip_labels:
                nm = entry["name"]
                if entry["id"] == "bld.wulin.unnamed-013":
                    nm = "恒隆广场北区"
                elif entry["id"] == "bld.wulin.zhejiang-culture-bldg":
                    nm = "杭州剧院与瑞豪酒店"
                h_cur = entry["current_height_m"]
                h_rec = entry["recommended_height_m"]
                h_txt = f"{h_cur:g}→{h_rec:g}m" if abs(h_cur - h_rec) > 0.5 else f"{h_rec:g}m"
                label = f"{nm}\n{t} · {h_txt}" if t != "LM" else f"{nm}\n(LM)"
                lx = max(-318.0, min(312.0, pt.x))
                ax.text(
                    lx, pt.y, label,
                    fontsize=5.5 if bp.area < 800 else 6.2,
                    fontweight="bold" if t in ("RES-OLD", "RES-HIGH", "PUB-CIVIC") else "normal",
                    color="#1A1A1A", ha="center", va="center", zorder=7, clip_on=True,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.72, pad=0.7),
                )

        # Draw street-shopfront active corridors
        first_shop = True
        for z in typo["infill_zones"]:
            for sc in z.get("shopfront_corridors", []):
                pts = sc["line_xy"]
                ax.plot(
                    [p[0] for p in pts], [p[1] for p in pts],
                    color="#D9480F", linewidth=3.2, solid_capstyle="round", zorder=6,
                    label="沿街 1F 社区底商激活面" if first_shop else None,
                )
                first_shop = False

        # Draw community gates (COMP-GATE)
        seen_gate_types = set()
        for g in all_gates:
            acc = g["ebike_access"]
            col, mk, lbl = GATE_STYLE[acc]
            ax.plot(
                g["xy"][0], g["xy"][1],
                marker=mk, color=col, markersize=7.5, markeredgecolor="white", markeredgewidth=0.9,
                linestyle="none", zorder=9,
                label=lbl if acc not in seen_gate_types else None,
            )
            seen_gate_types.add(acc)

        # Road name labels (major arteries & residential lanes)
        labelled_roads = set()
        for r in loc["layers"].get("roads", []):
            nm = r.get("name")
            if not nm or nm in labelled_roads or r.get("tunnel") == "yes":
                continue
            if nm in ("体育场路", "延安路", "环城北路", "中山北路", "展览西路", "展览东路", "万寿亭街", "直戒坛寺巷", "耶稣堂弄", "镜清里", "小打枝巷", "国大路"):
                pts = [p for p in r["xy"] if -half + 15 <= p[0] <= half - 15 and -half + 15 <= p[1] <= half - 15]
                if not pts:
                    continue
                mid = pts[len(pts) // 2]
                ax.text(
                    mid[0], mid[1], nm, fontsize=7.5, fontweight="bold", color="#FFFFFF",
                    ha="center", va="center", zorder=6, clip_on=True,
                    bbox=dict(facecolor="#2C3036", edgecolor="none", alpha=0.78, pad=1.2),
                )
                labelled_roads.add(nm)

        # Origin crosshair
        ax.plot(0, 0, marker="+", color="#E03131", markersize=18, markeredgewidth=2.0, zorder=10)
        ax.text(8, -14, "原点 (0,0)\n八少女喷泉", fontsize=7.0, color="#C92A2A", fontweight="bold", zorder=10,
                bbox=dict(facecolor="white", alpha=0.78, edgecolor="none", pad=1.0))

        # Legend
        handles = [mpatches.Patch(facecolor=fc, edgecolor=ec, label=lbl) for fc, ec, lbl in TYPE_COLORS.values()]
        handles.append(mpatches.Patch(facecolor="#E8835B", edgecolor="#9A3F1F", alpha=0.28, hatch="///", linestyle="--",
                                      label=f"卫星图补全居住/生活区（{len(typo['infill_zones'])} 块 / ~{total_infill_blds} 栋）"))
        h_lines, l_lines = ax.get_legend_handles_labels()
        handles.extend(h_lines)
        ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8.0, frameon=True,
                  facecolor="white", edgecolor="#CCCCCC", title="武林建筑谱系与门岗图例", title_fontsize=9.0)

        ax.set_aspect("equal")
        ax.set_xlim(-half, half)
        ax.set_ylim(-half, half)
        ax.set_xticks(range(-300, 301, 50))
        ax.set_yticks(range(-300, 301, 50))
        ax.tick_params(labelsize=7.5)
        ax.grid(True, color="#000000" if sat_img_path is None else "#00FFFF", alpha=0.10 if sat_img_path is None else 0.18, linewidth=0.5)
        ax.set_xlabel("x 东 (m) · 相对武林广场原点", fontsize=9)
        ax.set_ylabel("y 北 (m) · 相对武林广场原点", fontsize=9)
        title_suffix = "（卫星底图校验版）" if sat_img_path else f"（TYP-01 签核版 · {len(osm_blds)} 现有轮廓 + {len(typo['infill_zones'])} 补全生活区 + {len(all_gates)} 处小区门岗）"
        ax.set_title(f"《杭州送外卖》武林片区建筑类型与地块分配图 {title_suffix}", fontsize=12, fontweight="bold", pad=12)

        target_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(target_path, bbox_inches="tight")
        plt.close(fig)
        print(f"Wrote {target_path}")

    render_map(out_path, None)
    if args.sat_check:
        sat_src = Path(r"E:\HangzhouDeliveryData\refs\wulin\plaza_orthographic-684m_2025.jpg")
        render_map(args.sat_check, sat_src)

    if overlap_errors:
        print("WARNING: road clearance overlaps detected:", overlap_errors, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
