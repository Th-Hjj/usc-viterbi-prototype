"""Antigravity run_workflow 2/3-stage relay orchestrator tailored for USC Viterbi eQuad (`equad`).

Designed specifically for USC eQuad's pedestrian campus plaza (NOT a Hangzhou commercial-street port):
1. Fidelity-Tier Driven ("只做看得到的", driven directly by queue Priority):
   - P0 (`academic_hero` / `plaza_structure` — Biegler, Vivian, Olin, HEDCO-PCE):
     Full hero facade detail on quad-facing sides + real visible foyers/breezeways (`split_translucency`),
     <= 200k tris, 8 eQuad viewpoints across `clear_afternoon` + `dusk` (LA 17:48 PST twilight) + `rain_night`.
   - P1 (`academic_midground` — Ronald Tutor Hall):
     Detailed only on quad-visible North/NE sandstone-glass wing, stepped brick tower & 5 chimneys;
     <= 80k tris, 6 eQuad sightline viewpoints across `clear_afternoon` + `rain_night`.
   - P2 (`academic_background` — Rapp, Seeley Mudd, HNB, SSC, SSL):
     Lightweight horizon backdrop massing on the 1-2 quad-visible faces only (NO translucent foyers or unseen
     back alleys); <= 25k tris, 4 eQuad plaza-sightline viewpoints across `clear_afternoon` + `rain_night`.
2. Zero-Manifest New-Building Onboarding + Serial Blockout Sync (Phase 1.5):
   - Relay 1 (`landmark-modeling`, offline & optionally parallel) may author `Art/Source/landmarks/<id>/asset.json`
     and `Tools/blender/<slug>_facade.py` from scratch using `local.json`, `attributes.json`, and
     `Data/City/raw/research/equad_2026-11/`.
   - Between Relay 1 and Relay 2, the coordinator serially registers any new landmark placement & data-driven
     `clearance_pads_local` into `Data/City/normalized/equad/landmarks.json` (zero concurrent edit conflicts!),
     rebuilds `blk_equad` when `landmarks.json` changes so old blockout prisms never Z-fight, and runs
     `check_asset_clearance.py --ground-slice` deterministically.
3. Shared USC Campus Material & Texture Library First (Relay 2 — Serial UE 5.9 on MCP Port 8010):
   - Reuses `/Game/USC/Materials/Arch/` masters and `/Game/USC/Materials/Arch/SharedTextures/`
     (`Tools/unreal/make_usc_arch_textures.py`), anchored on the verified exemplar
     `Tools/unreal/setup_biegler_hall_lookdev.py` (zero Hangzhou commercial templates).
   - Verifies pedestrian loop with `Tools/unreal/check_walk_surface.py` (48 floor + 1.6 m eye-clearance samples),
     captures tiered contact sheets via `Tools/unreal/capture_landmark_review.py`, restores `clear_afternoon`,
     stops PIE, and checks `dirty_packages == 0`.
4. Built-in Wall-Clock Timing:
   - Tracks real elapsed minutes per building & batch; optionally logs to `Tools/timelog.py` when
     `record_timelog=True`.

Optional Args:
- district (str): default "equad"
- queue_path (str): default "Docs/buildings/<district>-landmark-queue.md"
- count (int): default 2
- asset_ids (list[str]): optional explicit subset (never allows `done` landmarks)
- presets (list[str]): optional override of tier weather presets (default: P0=(clear_afternoon,dusk,rain_night), P1/P2=(clear_afternoon,rain_night))
- parallel_offline (bool): default True
- enable_critic (bool): default False (recommended: human in-editor flythrough is final sign-off)
- max_rework (int): default 1
- record_timelog (bool): default False
- modeling_model (str): default "inherit"
- lookdev_model (str): default "inherit"
- critic_model (str): default "inherit"
"""

import json
import os
import re
import runpy
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(WORKSPACES[0]) if WORKSPACES else Path.cwd()
ROOT = ROOT.resolve()
evidence = runpy.run_path(str(ROOT / "Tools/workflows/landmark_evidence.py"))
DISTRICT = str(args.get("district", "equad")).strip()
QUEUE_REL = str(args.get("queue_path") or f"Docs/buildings/{DISTRICT}-landmark-queue.md")
QUEUE_PATH = ROOT / QUEUE_REL
COUNT = int(args.get("count", 2))
EXPLICIT_IDS = args.get("asset_ids") or []
PRESETS_OVERRIDE = tuple(args["presets"]) if args.get("presets") else None
PARALLEL_OFFLINE = bool(args.get("parallel_offline", True))
ENABLE_CRITIC = bool(args.get("enable_critic", False))
MAX_REWORK = int(args.get("max_rework", 1))
RECORD_TIMELOG = bool(args.get("record_timelog", False))
if MAX_REWORK < 0 or COUNT < 1:
    raise ValueError("Invalid retry or batch count")
MODELING_MODEL = args.get("modeling_model", args.get("builder_model", "inherit"))
LOOKDEV_MODEL = args.get("lookdev_model", args.get("builder_model", "inherit"))
CRITIC_MODEL = args.get("critic_model", "inherit")

TIER_CONTRACTS = evidence["TIER_CONTRACTS"]

MODELING_SCHEMA = {
    "type": "object",
    "properties": {
        "asset_id": {"type": "string"},
        "asset_category": {
            "type": "string",
            "enum": [
                "academic_hero",
                "academic_midground",
                "academic_background",
                "plaza_structure",
                "academic_building",
                "cultural_historic",
                "sculpture_plaza",
            ],
        },
        "manifest_path": {"type": "string"},
        "clearance_pass": {"type": "boolean"},
        "clearance_summary": {"type": "string"},
        "facade_module": {"type": "string"},
        "fbx_path": {"type": "string"},
        "openings_and_slots": {"type": "string"},
        "placement": {
            "type": "object",
            "properties": {
                "replaces_buildings": {"type": "array", "items": {"type": "string"}},
                "anchor_xy": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
                "heading_deg": {"type": "number"},
                "scale": {"type": "number"},
                "z_m": {"type": "number"},
                "clearance_pads_local": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                },
                "basis": {"type": "string"},
                "evidence": {"type": "string"},
            },
        },
        "summary": {"type": "string"},
    },
    "required": [
        "asset_id",
        "asset_category",
        "clearance_pass",
        "clearance_summary",
        "facade_module",
        "fbx_path",
        "openings_and_slots",
        "summary",
    ],
}

LOOKDEV_SCHEMA = {
    "type": "object",
    "properties": {
        "asset_id": {"type": "string"},
        "identity_brief": {"type": "string"},
        "shared_textures": {"type": "array", "items": {"type": "string"}},
        "atlas_script": {"type": "string"},
        "material_script": {"type": "string"},
        "clearance_pass": {"type": "boolean"},
        "walk_surface_pass": {"type": "boolean"},
        "dirty_packages": {"type": "integer"},
        "in_pie": {"type": "boolean"},
        "fbx_sha256": {"type": "string"},
        "verts": {"type": "integer"},
        "day_sheet": {"type": "string"},
        "dusk_sheet": {"type": "string"},
        "night_sheet": {"type": "string"},
        "changes_summary": {"type": "string"},
    },
    "required": [
        "asset_id",
        "identity_brief",
        "material_script",
        "clearance_pass",
        "walk_surface_pass",
        "dirty_packages",
        "in_pie",
        "fbx_sha256",
        "verts",
        "day_sheet",
        "night_sheet",
        "changes_summary",
    ],
}

CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "approved": {"type": "boolean"},
        "failed_red_lines": {"type": "array", "items": {"type": "string"}},
        "issues": {"type": "array", "items": {"type": "string"}},
        "must_fix_actions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["approved", "failed_red_lines", "issues", "must_fix_actions"],
}


def tier_for(priority: str) -> dict:
    """Resolve USC eQuad fidelity tier contract from queue Priority (P0 / P1 / P2)."""
    key = (priority or "P0").strip().upper()
    base = dict(TIER_CONTRACTS.get(key, TIER_CONTRACTS["P0"]))
    base["tier"] = key if key in TIER_CONTRACTS else "P0"
    if PRESETS_OVERRIDE is not None:
        base["presets"] = evidence["normalize_presets"](PRESETS_OVERRIDE)
    return base


def resolve_manifest_info(asset_id: str, *, allow_missing: bool = True) -> dict:
    """Locate Art/Source/<kind>/<asset_id>/asset.json, or return the canonical scaffold path for new USC assets."""
    candidates = [
        ROOT / f"Art/Source/landmarks/{asset_id}/asset.json",
        ROOT / f"Art/Source/structures/{asset_id}/asset.json",
    ]
    manifest = next((p for p in candidates if p.is_file()), None)
    if manifest is None and (ROOT / "Art/Source").is_dir():
        found = list((ROOT / "Art/Source").rglob(f"{asset_id}/asset.json"))
        manifest = found[0] if found else None
    if manifest is None:
        if not allow_missing:
            raise FileNotFoundError(f"Could not locate asset.json for {asset_id} under Art/Source/")
        kind_dir = "structures" if asset_id.startswith("str_") else "landmarks"
        manifest = ROOT / f"Art/Source/{kind_dir}/{asset_id}/asset.json"
        return {
            "manifest_path": manifest,
            "manifest_rel": f"Art/Source/{kind_dir}/{asset_id}/asset.json",
            "generator": "Tools/blender/make_building.py",
            "kind": "structure" if asset_id.startswith("str_") else "landmark",
            "exists": False,
        }
    data = json.loads(manifest.read_text(encoding="utf-8"))
    generator = data.get("source", {}).get("generator", "Tools/blender/make_building.py")
    rel_manifest = str(manifest.relative_to(ROOT)).replace("\\", "/")
    return {
        "manifest_path": manifest,
        "manifest_rel": rel_manifest,
        "generator": generator,
        "kind": data.get("kind", "landmark"),
        "exists": True,
    }


def parse_queue_rows(md_path: Path) -> list[dict]:
    """Parse numbered 9-column markdown rows from a district landmark queue file."""
    rows = []
    text = md_path.read_text(encoding="utf-8")
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 9 or not cells[0].isdigit():
            continue
        aid = cells[3].strip("` ")
        rows.append(
            {
                "order": int(cells[0]),
                "priority": cells[1],
                "status": cells[2].strip("` "),
                "asset_id": aid,
                "name": cells[4],
                "clearance_status": cells[5],
                "notes": cells[6],
                "modules": cells[7],
                "sheets": cells[8],
            }
        )
    return rows


def parse_queue_todos(
    md_path: Path,
    count: int,
    explicit_ids: list[str],
    *,
    resolve_manifests: bool = True,
    allow_missing_manifests: bool = True,
) -> list[dict]:
    rows = parse_queue_rows(md_path)

    if len({r["asset_id"] for r in rows}) != len(rows):
        raise ValueError(f"Duplicate asset IDs in {md_path}")
    active = [r for r in rows if r["status"] == "in_progress"]
    if len(active) > 1:
        raise ValueError(f"Multiple active landmark rows in {md_path}")
    if active and explicit_ids and explicit_ids[0] != active[0]["asset_id"]:
        raise ValueError(f"Resume {active[0]['asset_id']} before claiming another landmark")
    if explicit_ids:
        by_id = {r["asset_id"]: r for r in rows}
        selected = []
        for aid in dict.fromkeys(explicit_ids):
            if aid not in by_id:
                raise ValueError(f"Asset {aid} not found in {md_path}")
            if by_id[aid]["status"] == "done":
                raise ValueError(f"Refusing to modify already-approved `done` landmark: {aid}")
            selected.append(by_id[aid])
    else:
        selected = (active + [r for r in rows if r["status"] == "todo"])[:count]

    for item in selected:
        item["tier"] = tier_for(item["priority"])
        if resolve_manifests:
            item["meta"] = resolve_manifest_info(item["asset_id"], allow_missing=allow_missing_manifests)
    return selected


def make_modeling_prompt(item: dict) -> str:
    aid = item["asset_id"]
    slug = re.sub(r"^(lm_|str_)", "", aid)
    meta = item["meta"]
    tier = item["tier"]
    local_json_rel = f"Data/City/build/{DISTRICT}/local.json"
    tier_rules = {
        "P0": (
            f"**P0 核心环广场英雄级（`academic_hero` / `plaza_structure`，三角面预算 ≤ {tier['tri_limit']:,}）**：\n"
            "  - 面向 Epstein Family Engineering Plaza 与中央草坪的全部可见立面做足建筑结构细部（柱廊/挑檐/窗格/实体立体字/浮雕徽章/台阶护栏）；\n"
            "  - 仅在实拍确认透明的主入口门厅或架空柱廊切穿真实空腔并配单层薄片清玻璃（`split_translucency`），不造无关商业橱窗。"
        ),
        "P1": (
            f"**P1 广场中景级（`academic_midground`，三角面预算 ≤ {tier['tri_limit']:,}）**：\n"
            "  - 只精修从 eQuad 广场越过矮楼可见的立面与标志屋顶构件（如悬挑玻璃体、砖塔、烟囱）；背对广场的不可见立面收平实墙，不做背面门厅。"
        ),
        "P2": (
            f"**P2 广场远景/背景天际线级（`academic_background`，三角面预算 ≤ {tier['tri_limit']:,}）**：\n"
            "  - 严格贯彻“只做看得到的”：只建从 eQuad 广场/柱廊透视可见的 1–2 个主要立面节奏（体量轮廓、砖/混凝土分带、窗洞网格）与天际线顶饰；\n"
            "  - **严禁建透明大堂、严禁切内部空腔或 `split_translucency`、严禁堆砌不可见背街台阶与细部**。"
        ),
    }[tier["tier"]]

    scaffold_note = (
        f"该建筑当前尚无 `{meta['manifest_rel']}`，请以 `Art/Source/landmarks/lm_biegler_hall/asset.json` 为模板新建清单，并在返回 JSON 的 `placement` 字段填写 `replaces_buildings`、`anchor_xy`、`heading_deg` 与（如有外伸台阶/坡道/采光井）`clearance_pads_local`；**切勿直接修改 `Data/City/normalized/{DISTRICT}/landmarks.json`（由调度器在阶段 1.5 统一串行登记，避免并行写冲突）**。"
        if not meta["exists"]
        else f"读取现有 `{meta['manifest_rel']}`；若调整了锚点或新增外伸台阶/坡道，在返回 JSON 的 `placement` 中声明以便调度器同步 `landmarks.json`。"
    )

    return f"""第 1 棒 — USC eQuad 主体建模与净空自检（纯离线，严禁触碰 Unreal 编辑器、Game/Content/、landmarks.json、队列文件或 E:\\HangzhouDelivery）：{aid}（{item['name']}｜{tier['tier']}）

请先完整阅读：
- `Docs/CONVENTIONS.md`、`Docs/PROJECT.md`
- `.agents/skills/landmark-modeling/SKILL.md` 及 `references/modeling-spec.md`
- 调研与参考图：`Data/City/raw/research/equad_2026-11/`（`plaza_layout.md` 及本楼报告 `bld.equad.*.md`）、`Data/City/normalized/equad/attributes.json`、`{local_json_rel}`、`E:\\USCViterbiData\\refs\\{DISTRICT}\\`
- 样板实现参考：`Tools/blender/biegler_hall_facade.py`（唯一本仓库已验收样板）

分级建模标准（严格遵守“只做看得到的”）：
{tier_rules}

执行步骤：
1. **建档与对齐**：{scaffold_note}
   - 坐标原点落在建筑轮廓形心 `z = 0`，对齐 `local.json` 与 LARIAC6 实测楼高（`attributes.json`），零手猜尺寸。
2. **编写独立立面插件**：编写独立模块 `Tools/blender/{slug}_facade.py`（导出 `def build_asset(mesh, asset):`，由 `Tools/blender/make_building.py` 自动发现调用，不改动其他楼或共享路由）：
   - 所有分层构件沿法向至少错开 2 cm（零共面 Z-fighting），右手系外法线，窗玻璃显式写入米制 `mesh.uv_faces` 以对齐 `M_Arch_InteriorRoomGrid`，`nanite: true`；
   - 复用共享砖墙贴图约定（米制 UV，`1.60 m` 砖贴图瓦片对应 UE `UVTile = 0.625`）。
3. **后台重建、导出与离线检查**：
   - 运行 `blender --background --python {meta['generator']} -- --manifest {meta['manifest_rel']}` 与 `Tools/blender/export_asset.py` 生成 `.blend` 与 `.fbx`；
   - 建议快速用 Blender Cycles 渲染 3–4 张离线预览图自查零共面黑块与立体字/贴图方向；
   - 若本楼已在 `blockout.json` 中注册，直接运行 `uv run --with "shapely>=2.1" python -X utf8 Tools/city/check_asset_clearance.py {meta['manifest_rel']} {local_json_rel} --ground-slice` 确认 `pass`（新楼未注册时先用 `local.json` 自核不压步道与邻楼，阶段 1.5 调度器重建白模后会执行正式净空门禁）；
   - 确认三角面数 ≤ `{tier['tri_limit']:,}`，绝不 git commit/push，通过 `finish` 返回结构化 Modeling JSON。
"""


def sync_landmarks_and_blockout(targets: list[dict], modeling_results: list[dict]) -> bool:
    """Phase 1.5 (Serial Coordinator): register new landmarks in landmarks.json and rebuild blk_equad if changed."""
    any_changed = False
    for item, res in zip(targets, modeling_results):
        aid = item["asset_id"]
        if res.get("manifest_path"):
            item["meta"] = resolve_manifest_info(aid, allow_missing=False)
        else:
            item["meta"] = resolve_manifest_info(aid, allow_missing=False)
        placement = res.get("placement")
        if placement and placement.get("anchor_xy") is not None and placement.get("heading_deg") is not None:
            ax, ay = placement["anchor_xy"]
            hdg = float(placement["heading_deg"])
            sc = float(placement.get("scale", 1.0))
            zm = float(placement.get("z_m", 0.0))
            changed, _ = evidence["register_landmark"](
                ROOT,
                DISTRICT,
                aid,
                item["meta"]["manifest_rel"],
                placement.get("replaces_buildings", []),
                [[ax, ay, hdg, sc, zm]],
                clearance_pads_local=placement.get("clearance_pads_local"),
                basis=placement.get("basis", "map"),
                evidence_note=placement.get("evidence", f"Registered by batch_landmarks Relay 1 for {aid}"),
            )
            any_changed = any_changed or changed

    if any_changed and DISTRICT == "equad":
        blender = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation/Blender 5.3/blender.exe"
        cmds = [
            ["uv", "run", "--with", "shapely", "--with", "mapbox-earcut", "--with", "matplotlib",
             "python", str(ROOT / "Tools/city/build_equad_blockout.py")],
            [str(blender), "--background", "--python", str(ROOT / "Tools/blender/make_blockout.py"),
             "--", "--manifest", "Art/Source/blockout/blk_equad/asset.json"],
            [str(blender), "--background", "--python", str(ROOT / "Tools/blender/export_asset.py"),
             "--", "--manifest", "Art/Source/blockout/blk_equad/asset.json"],
        ]
        for cmd in cmds:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.returncode:
                raise RuntimeError(f"Blockout sync failed ({cmd[0]}): {proc.stdout} {proc.stderr}")
    return any_changed


def verify_modeling_deterministically(item: dict, modeling: dict):
    aid = item["asset_id"]
    meta = item["meta"]
    tier = item["tier"]
    if modeling["asset_id"] != aid:
        raise ValueError(f"Expected modeling output for {aid}")
    manifest = json.loads(meta["manifest_path"].read_text(encoding="utf-8"))
    tri_count = (manifest.get("source", {}).get("mesh_statistics") or {}).get("triangles")
    if tri_count is not None and int(tri_count) > tier["tri_limit"]:
        raise ValueError(f"{aid} ({tier['tier']}) exceeds triangle budget: {tri_count} > {tier['tri_limit']}")
    checker = ROOT / "Tools/city/check_asset_clearance.py"
    proc = subprocess.run(
        ["uv", "run", "--with", "shapely>=2.1", "python", "-X", "utf8", str(checker),
         str(meta["manifest_path"]), str(ROOT / f"Data/City/build/{DISTRICT}/local.json"), "--ground-slice"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if proc.returncode:
        raise RuntimeError(f"Clearance failed for {aid}: {proc.stdout} {proc.stderr}")
    fbx = (ROOT / modeling["fbx_path"]).resolve(strict=True)
    if fbx != (ROOT / manifest["export"]["file"]).resolve() or fbx.stat().st_size < 10_000:
        raise ValueError(f"Unexpected FBX for {aid}: {fbx}")


def verify_lookdev_deterministically(item, lookdev, run_id):
    manifest = json.loads(item["meta"]["manifest_path"].read_text(encoding="utf-8"))
    tier = item["tier"]
    evidence["validate"](
        ROOT, manifest, DISTRICT, run_id, lookdev,
        expected_views=tier["expected_views"],
        presets=tier["presets"],
    )


def make_lookdev_prompt(item: dict, modeling: dict, *, refresh_blockout: bool = False) -> str:
    aid = item["asset_id"]
    slug = re.sub(r"^(lm_|str_)", "", aid)
    meta = item["meta"]
    tier = item["tier"]
    presets_str = ", ".join(f"`{p}`" for p in tier["presets"])
    n_views = tier["expected_views"]

    blk_step = (
        "0. **刷新白模**：阶段 1.5 已更新 `blk_equad` 以扣除本批次新楼原位，请先在已打开的 UE 5.9 编辑器中跑一次 `import_asset.py`（`Art/Source/blockout/blk_equad/asset.json`）与 `setup_equad_level.py`，避免老白模与新楼重影穿模。\n"
        if refresh_blockout
        else ""
    )

    tier_lookdev_focus = {
        "P0": (
            f"P0 核心环广场标准（{n_views} 个不同机位 × {presets_str}）：需覆盖广场远/中/近景、入口门厅 1.6 m 平视与高空俯视；"
            "重点打磨实拍砖缝/预制混凝土/遮阳百叶/透明门厅与克制的校园蓝调/雨夜照明。"
        ),
        "P1": (
            f"P1 中景标准（{n_views} 个 eQuad 广场视线机位 × {presets_str}）：全部机位从 eQuad 广场内部或周边主要通道取景，专注可见北/东北立面与屋顶天际线质感，不给不可见背面加多余灯光。"
        ),
        "P2": (
            f"P2 背景天际线标准（{n_views} 个 eQuad 广场远眺/透过柱廊视线机位 × {presets_str}）：只精修从广场望过去的体量色值、共享砖/灰泥与克制室内窗光（`Occupancy ≤ 0.25`），严禁加装高成本外墙洗墙射灯或商业灯箱。"
        ),
    }[tier["tier"]]

    return f"""第 2 棒 — USC eQuad 地面层氛围与加州昼夜光影导演（全新上下文，当前独占 UE 5.9 单写入者，MCP 端口 `8010`）：{aid}（{item['name']}｜{tier['tier']}）

第 1 棒 `landmark-modeling` 已完成主体硬壳与净空过关：
- `asset_category`: `{modeling['asset_category']}`
- `manifest`: `{meta['manifest_rel']}`
- `facade_module`: `{modeling['facade_module']}`
- `fbx_path`: `{modeling['fbx_path']}`
- `clearance_summary`: {modeling['clearance_summary']}
- `openings_and_slots`: {modeling['openings_and_slots']}
- `modeling_summary`: {modeling['summary']}

请先完整阅读：
- `.agents/skills/street-level-lookdev/SKILL.md` 及 `references/ue5-lumen-checklist.md`、`references/review-contract.md`
- USC eQuad 唯一标准技术样板：`Tools/unreal/setup_biegler_hall_lookdev.py` 与共享纹理生成器 `Tools/unreal/make_usc_arch_textures.py`
- 调研与参考图：`Data/City/raw/research/equad_2026-11/`、`Data/City/views/equad/views.json`、`E:\\USCViterbiData\\refs\\{DISTRICT}\\`

硬性约束（严禁碰 `done` 建筑、严禁触碰 `E:\\HangzhouDelivery` 或杭州 8000 端口、严禁新开无头 UE、严禁 git commit/push、严禁修改队列文件）：
{blk_step}1. **《视觉身份立意卡》（`identity_brief`）**：对照本楼实拍图提炼专属材质谱、主色调、入口反差与克制的南加州大学夜景重心——**严禁套用任何商业街橱窗、霓虹招牌、屋顶灯带或酒店式炫光模板**。
2. **优先复用 USC 共享校园材质与 PBR 贴图库**：
   - 母材库 `/Game/USC/Materials/Arch/`（`M_Arch_TexturedPBR`、`M_Arch_PBRSurface`、`M_Arch_InteriorRoomGrid`、`M_Arch_GlassClean`、`M_Arch_FixtureGlow`）；
   - 共享砖墙贴图优先复用 `/Game/USC/Materials/Arch/SharedTextures/T_USC_{{SoldierBrick,RunningBrick,RomanBrick}}_*`（平铺砖务必 `clamp=False` + `TA_WRAP` + `never_stream=True`；`1.60 m` 瓦片配 `UVTileU=UVTileV=0.625`），在 `shared_textures` 中列出复用清单；如需新校园共用材质，扩展 `Tools/unreal/make_usc_arch_textures.py` 并通过 `lookdev_utils.ensure_texture_synced()` 同步。
   - 窗玻璃采用 `M_Arch_InteriorRoomGrid`（`MullionWidth=0.0`，`Occupancy × NightRoomNits ≤ 8.0`），全槽零假 `WashNits`。
3. **编写幂等脚本 `Tools/unreal/setup_{slug}_lookdev.py`**：
   - 通过 `Tools/unreal/arch_lighting.py` 部署真实 MegaLights 灯光（外墙洗墙/壁灯务必 `night_only=True` 绑定 `M_WF_NightWashFunction` 确保晴午 0% 误亮；严禁 `NarrowComplex_IES` 洋葱圈）；
   - 重导 FBX（传递本次 `run_id` 给 `import_asset.py` 的 `review_run`）并运行 `setup_street_props.py` 刷新摆放、透明分件与碰撞。
4. **分层实机验收与视觉自检**：
   - {tier_lookdev_focus}
   - 运行 `Tools/unreal/check_walk_surface.py`（eQuad 24 点步行闭环地面支撑 + 1.6 m 人眼净空扫描，48/48 全过）；
   - 调用 `Tools/unreal/capture_landmark_review.py`（传入 `presets={tier['presets']!r}`, `expected_views={n_views}`, `review_run=<run_id>`, `district={DISTRICT!r}`），亲自逐格打开并放大审查全部拼图与实拍对照，有瑕必改并重跑。
5. **洁净收尾**：确认已恢复 `clear_afternoon`、`TimeSlice 1`、`RadianceCache 1`、停 PIE、保存全部包并核实 `dirty_packages == 0`，通过 `finish` 返回 LookDev 检查点 JSON（包含 `walk_surface_pass` 与所有本档预设拼图路径）。
"""


def make_critic_prompt(item: dict, lookdev: dict) -> str:
    aid = item["asset_id"]
    tier = item["tier"]
    sheets_lines = [f"- 白昼拼图（`clear_afternoon`）：`{lookdev['day_sheet']}`"]
    if lookdev.get("dusk_sheet"):
        sheets_lines.append(f"- 蓝调黄昏拼图（`dusk` 17:48 PST）：`{lookdev['dusk_sheet']}`")
    sheets_lines.append(f"- 收敛雨夜拼图（`rain_night` 21:30 PST）：`{lookdev['night_sheet']}`")
    sheets_block = "\n".join(sheets_lines)
    return f"""第 3 棒 — USC eQuad 独立视觉审图（Critic）：{aid}（{item['name']}｜{tier['tier']}）

你是一名挑剔的建筑可视化与游戏美术总监，从未参与建模与打光。请先读 `.agents/skills/street-level-lookdev/SKILL.md`（一楼一气质哲学与 6 条红线），结合本楼《视觉身份立意卡》：
> {lookdev['identity_brief']}

亲自打开并逐格放大审查以下实机拼图：
{sheets_block}

重点严查（结合 {tier['tier']} 视线等级，不过度要求背景楼做背面细部）：
1. 是否忠于 USC Viterbi eQuad 真实建筑气质，并与周边已建成的校园砖/灰泥/混凝土材质协调统一？
2. 白昼图：外墙/壁灯是否 0 误亮？清玻璃后门厅/柱廊是否干净通透无穿帮？砖缝/百叶/立体字是否清晰无拉伸与摩尔纹？
3. 黄昏/雨夜图：光影是否克制自然（符合加州大学校园夜间氛围，无商业霓虹/洋葱圈/过曝溢白/二值棋盘格）？湿地面反光与阴影是否自然？

只看图说话，绝不姑息硬伤。通过 `finish` 返回结构化 Critic 判定。
"""


def record_batch_timelog(asset_ids: list[str], elapsed_min: int):
    """Optionally append wall-clock batch duration to Docs/timelog.csv via Tools/timelog.py."""
    if not RECORD_TIMELOG or elapsed_min < 1:
        return
    note = f"batch_landmarks ({DISTRICT}): {', '.join(asset_ids)}"
    subprocess.run(
        ["python", str(ROOT / "Tools/timelog.py"), "add", "--who", "agent", "--kind", "ai",
         "--minutes", str(elapsed_min), "--phase", "building", "--note", note],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


with evidence["batch_lock"](ROOT):
    batch_t0 = time.monotonic()
    phase("Select Landmarks")
    targets = parse_queue_todos(QUEUE_PATH, COUNT, EXPLICIT_IDS)
    if not targets:
        log("No eligible `todo` landmarks found in queue.")
        print("No landmarks to process.")
    else:
        log(f"Selected {len(targets)} asset(s) in district={DISTRICT}: "
            f"{[(t['asset_id'], t['tier']['tier']) for t in targets]}")

        phase("Relay 1 — landmark-modeling (Offline Tiered Shell)")
        if PARALLEL_OFFLINE and len(targets) > 1:
            log("Running Relay 1 (`landmark-modeling`) in parallel (zero UE access, isolated modules)...")
            modeling_results = await parallel(
                targets,
                lambda item: agent(
                    make_modeling_prompt(item),
                    schema=MODELING_SCHEMA,
                    role=f"Relay 1 Modeling ({item['tier']['tier']}): {item['asset_id']}",
                    type_name="self",
                    model=MODELING_MODEL,
                ),
            )
        else:
            log("Running Relay 1 (`landmark-modeling`) serially...")
            modeling_results = await pipeline(
                targets,
                lambda item: agent(
                    make_modeling_prompt(item),
                    schema=MODELING_SCHEMA,
                    role=f"Relay 1 Modeling ({item['tier']['tier']}): {item['asset_id']}",
                    type_name="self",
                    model=MODELING_MODEL,
                ),
            )

        if len(modeling_results) != len(targets):
            raise RuntimeError("Missing modeling results; refusing to start UE work")

        phase("Phase 1.5 — Sync Landmarks & Blockout + Deterministic Clearance")
        blockout_rebuilt = sync_landmarks_and_blockout(targets, modeling_results)
        log(f"[Phase 1.5] blockout_rebuilt={blockout_rebuilt}")
        for item, res in zip(targets, modeling_results):
            log(f"[Relay 1] {res['asset_id']} ({res['asset_category']} / {item['tier']['tier']}): "
                f"agent_clearance={res['clearance_pass']} ({res['clearance_summary']})")
            if not res["clearance_pass"]:
                raise RuntimeError(f"Relay 1 failed clearance gate for {res['asset_id']}: {res['clearance_summary']}")
            verify_modeling_deterministically(item, res)
            log(f"[Relay 1] {res['asset_id']}: deterministic clearance + FBX + tri-budget check PASSED")

        phase("Relay 2 (& Optional 3) — street-level-lookdev (Serial UE Port 8010)")
        ue_blockout_pending = [blockout_rebuilt]

        async def run_lookdev_and_critic(pair):
            item, modeling = pair
            aid = item["asset_id"]
            tier = item["tier"]
            asset_t0 = time.monotonic()
            director = agent(
                role=f"Relay 2 LookDev ({tier['tier']}): {aid}",
                type_name="self",
                model=LOOKDEV_MODEL,
            )
            try:
                evidence["update_row"](QUEUE_PATH, item, item["status"], "in_progress")
                prompt = make_lookdev_prompt(item, modeling, refresh_blockout=ue_blockout_pending[0])
                for attempt in range(MAX_REWORK + 1):
                    run_id = uuid.uuid4().hex
                    instructions = (
                        f"本轮 run_id={run_id}。用 runpy.run_path(import_script)['main']("
                        f"manifest_path={item['meta']['manifest_rel']!r}, review_run={run_id!r}) 重导。"
                        f"调用 capture_sheets(..., asset_id={aid!r}, presets={tier['presets']!r}, "
                        f"expected_views={tier['expected_views']}, review_run={run_id!r}, district={DISTRICT!r})，"
                        f"传入本楼 {tier['expected_views']} 个不同 eQuad 视线机位并返回本轮实际拼图路径。调度器负责队列。"
                    )
                    lookdev = await director(prompt + "\n" + instructions, schema=LOOKDEV_SCHEMA)
                    try:
                        verify_lookdev_deterministically(item, lookdev, run_id)
                        verify_modeling_deterministically(item, modeling)
                    except (OSError, ValueError, TypeError, KeyError, SyntaxError, RuntimeError) as exc:
                        evidence["save_json"](evidence["review_dir"](ROOT, aid, run_id) / "rejection.json",
                                              {"asset_id": aid, "run_id": run_id, "verification_error": str(exc)})
                        if attempt == MAX_REWORK:
                            raise RuntimeError(f"{aid} failed verification: {exc}") from exc
                        prompt = f"修复验收失败的原因后重新导入、抓拍：{exc}"
                        continue
                    critic = None
                    if ENABLE_CRITIC:
                        critic = await agent(make_critic_prompt(item, lookdev), schema=CRITIC_SCHEMA,
                                             role=f"Relay 3 Critic ({tier['tier']}): {aid}", type_name="self", model=CRITIC_MODEL)
                        if not critic["approved"] or critic["failed_red_lines"]:
                            evidence["save_json"](evidence["review_dir"](ROOT, aid, run_id) / "rejection.json",
                                                  {"asset_id": aid, "run_id": run_id, "critic": critic})
                            if attempt == MAX_REWORK:
                                raise RuntimeError(f"{aid} rejected by critic: {critic}")
                            prompt = f"修复以下审图问题并重新验收：{critic['issues']} {critic['must_fix_actions']}"
                            continue
                    sheet_list = [lookdev["day_sheet"]]
                    if lookdev.get("dusk_sheet"):
                        sheet_list.append(lookdev["dusk_sheet"])
                    sheet_list.append(lookdev["night_sheet"])
                    evidence["update_row"](QUEUE_PATH, item, "in_progress", "needs_review", {
                        6: modeling["clearance_summary"], 7: lookdev["changes_summary"],
                        8: f"`{modeling['facade_module']}` + `{lookdev['material_script']}`",
                        9: " + ".join(sheet_list),
                    })
                    ue_blockout_pending[0] = False
                    break
                return {
                    "asset_id": aid,
                    "name": item["name"],
                    "tier": tier["tier"],
                    "elapsed_min": round((time.monotonic() - asset_t0) / 60.0, 2),
                    "modeling": modeling,
                    "lookdev": lookdev,
                    "critic": critic,
                }
            finally:
                del director

        final_results = await pipeline(list(zip(targets, modeling_results)), run_lookdev_and_critic)

        phase("Summary")
        total_min = max(1, round((time.monotonic() - batch_t0) / 60.0))
        record_batch_timelog([r["asset_id"] for r in final_results], total_min)
        print(json.dumps({"district": DISTRICT, "elapsed_min": total_min, "results": final_results},
                         ensure_ascii=False, indent=2))
        for r in final_results:
            ld = r["lookdev"]
            cr = r["critic"] or {}
            log(
                f"DONE {r['asset_id']} ({r['name']} | {r['tier']} | {r['elapsed_min']} min): "
                f"clearance={ld['clearance_pass']}, walk_surface={ld['walk_surface_pass']}, "
                f"dirty={ld['dirty_packages']}, critic_approved={cr.get('approved')} | "
                f"day={ld['day_sheet']} | dusk={ld.get('dusk_sheet')} | night={ld['night_sheet']}"
            )
