"""Antigravity run_workflow 2/3-stage relay orchestrator for district-agnostic landmark & structure refinement.

Architecture (Dual-Skill Separation of Concerns + Deterministic Verification + Optional Critic):
- Relay 1 (`landmark-modeling` — Offline, optionally `parallel`):
  Engineering & massing specialist. Classifies object category (commercial_tower / cultural_historic /
  bridge_transit / sculpture_plaza), resolves manifest & `source.generator`, enforces setback/pier clearance,
  3-distance silhouette, clean empty cavities (zero dead-end stairs, shallow corner returns), standalone
  dynamic plugin or dedicated generator, and FBX export.
  Workflow checks the manifest's FBX against the generated street geometry for every category.
- Relay 2 (`street-level-lookdev` — Strictly serial `pipeline`, single UE writer):
  Fresh-context game art & lighting director. Authors a bespoke Visual Identity Brief from real references
  (zero cookie-cutter templates!), chooses from `/Game/USC/Materials/Arch/` (`M_Arch_GlassClean`,
  `M_Arch_InteriorRoom`, `M_Arch_PBRSurface`, `M_Arch_TexturedPBR`, `M_Arch_FixtureGlow`) or authors
  bespoke custom Substrate/PBR master materials under `/Game/USC/Materials/Arch/<asset_id>/`, deploys
  smooth night-only MegaLights lighting via `Tools/unreal/arch_lighting.py`, captures 8-panel day +
  converged rain_night sheets via `Tools/unreal/capture_landmark_review.py`, runs `check_ride_surface.py`,
  restores `clear_afternoon`, stops PIE, and ensures 0 dirty packages.
  The scheduler validates per-attempt import, collision, replay and paired camera evidence before updating the queue.
- Relay 3 (Optional Independent Visual `Critic` — default OFF; human in-editor flythrough is final sign-off):
  When `enable_critic=True`, evaluates `day_sheet` + `night_sheet` strictly against the asset's own
  `identity_brief` and the 6 general LookDev red lines.

Optional Args:
- district (str): default "equad"
- queue_path (str): default "Docs/buildings/<district>-landmark-queue.md"
- count (int): default 2
- asset_ids (list[str]): optional explicit subset (never allows `done` landmarks)
- parallel_offline (bool): default True
- enable_critic (bool): default False (recommended: leave visual sign-off to human in-editor flythrough)
- max_rework (int): default 1
- modeling_model (str): default "inherit"
- lookdev_model (str): default "inherit"
- critic_model (str): default "inherit"
"""

import json
import runpy
import uuid
import re
import subprocess
from pathlib import Path

ROOT = Path(WORKSPACES[0]) if WORKSPACES else Path.cwd()
ROOT = ROOT.resolve()
evidence = runpy.run_path(str(ROOT / "Tools/workflows/landmark_evidence.py"))
DISTRICT = str(args.get("district", "equad")).strip()
QUEUE_REL = str(args.get("queue_path") or f"Docs/buildings/{DISTRICT}-landmark-queue.md")
QUEUE_PATH = ROOT / QUEUE_REL
COUNT = int(args.get("count", 2))
EXPLICIT_IDS = args.get("asset_ids") or []
PARALLEL_OFFLINE = bool(args.get("parallel_offline", True))
ENABLE_CRITIC = bool(args.get("enable_critic", False))
MAX_REWORK = int(args.get("max_rework", 1))
if MAX_REWORK < 0 or COUNT < 1:
    raise ValueError("Invalid retry or batch count")
MODELING_MODEL = args.get("modeling_model", args.get("builder_model", "inherit"))
LOOKDEV_MODEL = args.get("lookdev_model", args.get("builder_model", "inherit"))
CRITIC_MODEL = args.get("critic_model", "inherit")

MODELING_SCHEMA = {
    "type": "object",
    "properties": {
        "asset_id": {"type": "string"},
        "asset_category": {
            "type": "string",
            "enum": ["commercial_tower", "cultural_historic", "bridge_transit", "sculpture_plaza"],
        },
        "clearance_pass": {"type": "boolean"},
        "clearance_summary": {"type": "string"},
        "facade_module": {"type": "string"},
        "fbx_path": {"type": "string"},
        "openings_and_slots": {"type": "string"},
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
        "atlas_script": {"type": "string"},
        "material_script": {"type": "string"},
        "clearance_pass": {"type": "boolean"},
        "ride_surface_pass": {"type": "boolean"},
        "dirty_packages": {"type": "integer"},
        "in_pie": {"type": "boolean"},
        "fbx_sha256": {"type": "string"},
        "verts": {"type": "integer"},
        "day_sheet": {"type": "string"},
        "night_sheet": {"type": "string"},
        "changes_summary": {"type": "string"},
    },
    "required": [
        "asset_id",
        "identity_brief",
        "atlas_script",
        "material_script",
        "clearance_pass",
        "ride_surface_pass",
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


def resolve_manifest_info(asset_id: str) -> dict:
    """Auto-locate Art/Source/<category>/<asset_id>/asset.json (landmarks, structures, etc.) and read generator."""
    candidates = [
        ROOT / f"Art/Source/landmarks/{asset_id}/asset.json",
        ROOT / f"Art/Source/structures/{asset_id}/asset.json",
    ]
    manifest = next((p for p in candidates if p.is_file()), None)
    if manifest is None:
        found = list((ROOT / "Art/Source").rglob(f"{asset_id}/asset.json"))
        manifest = found[0] if found else None
    if manifest is None:
        raise FileNotFoundError(f"Could not locate asset.json for {asset_id} under Art/Source/")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    generator = data.get("source", {}).get("generator", "Tools/blender/make_building.py")
    rel_manifest = str(manifest.relative_to(ROOT)).replace("\\", "/")
    return {
        "manifest_path": manifest,
        "manifest_rel": rel_manifest,
        "generator": generator,
        "kind": data.get("kind", "landmark"),
    }


def parse_queue_todos(md_path: Path, count: int, explicit_ids: list[str]) -> list[dict]:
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
        item["meta"] = resolve_manifest_info(item["asset_id"])
    return selected


def make_modeling_prompt(item: dict) -> str:
    aid = item["asset_id"]
    slug = re.sub(r"^(lm_|str_)", "", aid)
    meta = item["meta"]
    local_json_rel = f"Data/City/build/{DISTRICT}/local.json"
    return f"""第 1 棒 — 主体建模与基础材质（纯离线，严禁触碰 Unreal 编辑器、Game/Content/ 或队列文件）：{aid}（{item['name']}）

请完整阅读并严格执行 `landmark-modeling` Skill：
- `Docs/CONVENTIONS.md`
- `.agents/skills/landmark-modeling/SKILL.md`
- `.agents/skills/landmark-modeling/references/modeling-spec.md`
- `.agents/skills/landmark-modeling/references/tools.md`

任务聚焦（刻意减负：本棒只做主体结构硬壳、按对象类型核查净空、干净开洞空腔与基础材质槽；不要塞占位假楼梯或去调 UE 夜景）：
1. 核查实景证据：`{meta['manifest_rel']}`、`Data/City/raw/research/{DISTRICT}_landmark_models/{aid}.md`（若存在）、`E:\\USCViterbiData\\refs\\{DISTRICT}\\`。先判定所属大类（`commercial_tower` / `cultural_historic` / `bridge_transit` / `sculpture_plaza`）。
2. 当前净空：{item['clearance_status']}；重点：{item['notes']}。若现状为 `fail`，先完成退界修净空（桥梁/天桥类核查桥墩落地净空 + 桥底净高 ≥ 4.5–5.0 m）。
3. 编写独立模块（建筑类新建 `Tools/blender/{slug}_facade.py` 导出 `def build_{slug}(mesh, p, s):`，严禁修改 `Tools/blender/equad_tower_facades.py` 等共享路由；非建筑构筑物按 `{meta['generator']}` 独立维护）：
   - 保持全对象三距轮廓、统一弧长模数、非 90° 转角浅回折壁柱（`d ≈ -0.45 m` 防斜插邻腔）、右手系外法线与 `nanite: true`；
   - 仅对实拍确实需要透视的大堂/橱窗/护栏切穿洞口并留干净空腔 + 单层薄片清玻璃（无商业橱窗的古建/公建/雕塑绝不强造商铺空腔，严禁放直撞实墙的死胡同假楼梯）。
4. 使用 `{meta['generator']}` 后台重建 `.blend` 并通过 `Tools/blender/export_asset.py` 导出 FBX，运行：
   `uv run --with "shapely>=2.1" python -X utf8 Tools/city/check_asset_clearance.py {meta['manifest_rel']} {local_json_rel} --ground-slice`（桥梁类按桥墩/净高复核）
   确认通过后，通过 `finish` 返回 Modeling 检查点 JSON（绝不 git commit/push）。
"""


def verify_modeling_deterministically(item: dict, modeling: dict):
    aid = item["asset_id"]
    meta = item["meta"]
    if modeling["asset_id"] != aid:
        raise ValueError(f"Expected modeling output for {aid}")
    manifest = json.loads(meta["manifest_path"].read_text(encoding="utf-8"))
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
    evidence["validate"](ROOT, manifest, DISTRICT, run_id, lookdev)


def make_lookdev_prompt(item: dict, modeling: dict) -> str:
    aid = item["asset_id"]
    slug = re.sub(r"^(lm_|str_)", "", aid)
    meta = item["meta"]
    queue_action = "队列由调度器更新，子任务不得改队列"
    return f"""第 2 棒 — 地面层氛围与昼夜光影导演（全新上下文，当前独占 UE 5.9 单写入者）：{aid}（{item['name']}）

第 1 棒 `landmark-modeling` 已完成主体硬壳与净空过关：
- `asset_category`: `{modeling['asset_category']}`
- `manifest`: `{meta['manifest_rel']}`
- `facade_module`: `{modeling['facade_module']}`
- `fbx_path`: `{modeling['fbx_path']}`
- `clearance_summary`: {modeling['clearance_summary']}
- `openings_and_slots`: {modeling['openings_and_slots']}
- `modeling_summary`: {modeling['summary']}

请完整阅读并严格执行 `street-level-lookdev` Skill：
- `.agents/skills/street-level-lookdev/SKILL.md`
- `.agents/skills/street-level-lookdev/references/ue5-lumen-checklist.md`
- `.agents/skills/street-level-lookdev/references/review-contract.md`
- 技术脚本参考（仅作物理管线/重放写法参考，**严禁套用其静奢暖金色调模板**）：`Tools/unreal/setup_zhejiang_grand_hotel_lookdev.py`

核心执行要求（严禁碰 `done` 建筑，严禁新开无头 UE，严禁 git commit/push）：
1. 调度器负责领取和写队列。
2. **先写《视觉身份立意卡》（`identity_brief`）**：对照 `E:\\USCViterbiData\\refs\\{DISTRICT}\\` 实拍图（缺沿街实景可联网核实），提炼本对象专属的材质谱、色彩盘、主色温区间与夜景重心——**严禁千篇一律套用“深灰钢 + 洞石 + 2850K 暖金洗墙”模板！**
3. **按对象大类做差异化近景与材质**：
   - 有商业门面者做好真实店招与业态反差（高奢可留白，平价商街/百货应有真实密度与烟火气，4K 图集设 `never_stream = True`）；无商铺的古建/公建/桥梁/雕塑填 `atlas_script = "N/A"`，严禁强加假商铺。
   - 通用母材库 `/Game/USC/Materials/Arch/`（`M_Arch_GlassClean`、`M_Arch_InteriorRoom` `MullionWidth=0` `NightRoomNits≈4.5–6.5`、`M_Arch_PBRSurface`、`M_Arch_TexturedPBR` 外部 PBR 贴图、`M_Arch_FixtureGlow`）作为起手库；**若本对象有独特表皮肌理（砖瓦、琉璃、木漆、浮雕、风化钢等），优先用 `M_Arch_TexturedPBR` 或直接在 `/Game/USC/Materials/Arch/{aid}/M_Arch_<SlotName>` 定制专属 Substrate/PBR 母材**，全槽零假 `WashNits` 涂光。
   - 若微调了 `{modeling['facade_module']}` 补室内件，务必复跑 Blender 导出与净空检查。
4. **真物理 MegaLights 灯光与固化脚本**：编写幂等脚本 `Tools/unreal/setup_{slug}_lookdev.py`（通过 `Tools/unreal/arch_lighting.py` 布光：MegaLights 下默认光追软阴影，**外墙洗墙绑定 `M_WF_NightWashFunction` 白昼 0% 熄灭、低位落地至 `z≈0.15–0.20 m`、严禁对近墙/圆柱用 `NarrowComplex_IES` 洋葱圈**）；按安全重导闭环跑 `import_asset.py`（把本次 run_id 传给 main 的 review_run 参数，重放透明分件和碰撞）并回读 `fbx_sha256` 与 `verts`。
5. **实机防穿帮与 8 格双档抓拍**：运行 `Tools/unreal/check_ride_surface.py` 100% 通过；调用 `Tools/unreal/capture_landmark_review.py` 输出白昼（`clear_afternoon`）+ 收敛雨夜（`rain_night`）8 格高清拼图并逐格放大自检（白天查外墙灯误亮/玻璃后穿帮/肌理接缝，夜晚查光源出处/洋葱圈/身份气质）。
6. 确认已恢复 `clear_afternoon`、`TimeSlice 1`、`RadianceCache 1`、停 PIE、保存全部包并核实 `dirty_packages == 0`；{queue_action}，最后通过 `finish` 返回 LookDev 检查点 JSON。
"""


def make_critic_prompt(item: dict, lookdev: dict) -> str:
    aid = item["asset_id"]
    return f"""第 3 棒 — 独立视觉审图（Critic）：{aid}（{item['name']}）

你是一名挑剔的游戏美术总监与真实玩家，从未参与建模与打光。请先读 `.agents/skills/street-level-lookdev/SKILL.md`（一楼一气质哲学与 6 条通用红线），结合本对象《视觉身份立意卡》：
> {lookdev['identity_brief']}

亲自打开并逐格放大审查以下 2 张 8 格拼图：
- 白昼拼图：`{lookdev['day_sheet']}`
- 收敛雨夜拼图：`{lookdev['night_sheet']}`

重点严查：
1. 是否忠于本对象真实身份与地域气质，而非公式化套用他楼暖金静奢模板？
2. 白昼图：外墙洗墙灯是否 0 误亮？清玻璃后有无死胡同假楼梯或邻墙斜插穿帮？材质肌理是否自然无双网格/无塑料感/无摩尔纹？
3. 雨夜图：光源是否出处自然、无悬空洋葱圈、无过曝溢白、无二值棋盘格假窗？与湿路面及周边街景衔接是否自然？
4. 三类视角（贴地平视、抬头仰望、跨街远眺）是否均达到独立可交付的游戏美术水准？

只看图说话，绝不姑息硬伤。通过 `finish` 返回结构化 Critic 判定。
"""


with evidence["batch_lock"](ROOT):
    phase("Select Landmarks")
    targets = parse_queue_todos(QUEUE_PATH, COUNT, EXPLICIT_IDS)
    if not targets:
        log("No eligible `todo` landmarks found in queue.")
        print("No landmarks to process.")
    else:
        log(f"Selected {len(targets)} asset(s) in district={DISTRICT}: {[t['asset_id'] for t in targets]}")

        phase("Relay 1 — landmark-modeling (Offline Shell & Clearance)")
        if PARALLEL_OFFLINE and len(targets) > 1:
            log("Running Relay 1 (`landmark-modeling`) in parallel (zero UE access, isolated modules)...")
            modeling_results = await parallel(
                targets,
                lambda item: agent(
                    make_modeling_prompt(item),
                    schema=MODELING_SCHEMA,
                    role=f"Relay 1 Modeling: {item['asset_id']}",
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
                    role=f"Relay 1 Modeling: {item['asset_id']}",
                    type_name="self",
                    model=MODELING_MODEL,
                ),
            )

        if len(modeling_results) != len(targets):
            raise RuntimeError("Missing modeling results; refusing to start UE work")
        for item, res in zip(targets, modeling_results):
            log(f"[Relay 1] {res['asset_id']} ({res['asset_category']}): agent_clearance={res['clearance_pass']} ({res['clearance_summary']})")
            if not res["clearance_pass"]:
                raise RuntimeError(f"Relay 1 failed clearance gate for {res['asset_id']}: {res['clearance_summary']}")
            verify_modeling_deterministically(item, res)
            log(f"[Relay 1] {res['asset_id']}: deterministic clearance + FBX check PASSED")

        phase("Relay 2 (& Optional 3) — street-level-lookdev (Serial UE)")

        async def run_lookdev_and_critic(pair):
            item, modeling = pair
            aid = item["asset_id"]
            director = agent(
                role=f"Relay 2 LookDev: {aid}",
                type_name="self",
                model=LOOKDEV_MODEL,
            )
            try:
                evidence["update_row"](QUEUE_PATH, item, item["status"], "in_progress")
                prompt = make_lookdev_prompt(item, modeling)
                for attempt in range(MAX_REWORK + 1):
                    run_id = uuid.uuid4().hex
                    instructions = (
                        f"本轮 run_id={run_id}。用 runpy.run_path(import_script)['main']("
                        f"manifest_path={item['meta']['manifest_rel']!r}, review_run={run_id!r}) 重导。"
                        f"调用 capture_sheets(..., asset_id={aid!r}, review_run={run_id!r}, district={DISTRICT!r})，它会执行本栋 LookDev 重放。"
                        "传入本栋八个不同机位，返回本轮实际的两张拼图路径。调度器负责队列。"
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
                                             role=f"Relay 3 Critic: {aid}", type_name="self", model=CRITIC_MODEL)
                        if not critic["approved"] or critic["failed_red_lines"]:
                            evidence["save_json"](evidence["review_dir"](ROOT, aid, run_id) / "rejection.json",
                                                  {"asset_id": aid, "run_id": run_id, "critic": critic})
                            if attempt == MAX_REWORK:
                                raise RuntimeError(f"{aid} rejected by critic: {critic}")
                            prompt = f"修复以下审图问题并重新验收：{critic['issues']} {critic['must_fix_actions']}"
                            continue
                    evidence["update_row"](QUEUE_PATH, item, "in_progress", "needs_review", {
                        6: modeling["clearance_summary"], 7: lookdev["changes_summary"],
                        8: lookdev["material_script"], 9: lookdev["day_sheet"] + " + " + lookdev["night_sheet"],
                    })
                    break
                return {
                    "asset_id": aid,
                    "name": item["name"],
                    "modeling": modeling,
                    "lookdev": lookdev,
                    "critic": critic,
                }
            finally:
                del director

        final_results = await pipeline(list(zip(targets, modeling_results)), run_lookdev_and_critic)

        phase("Summary")
        print(json.dumps(final_results, ensure_ascii=False, indent=2))
        for r in final_results:
            ld = r["lookdev"]
            cr = r["critic"] or {}
            log(
                f"DONE {r['asset_id']} ({r['name']}): "
                f"clearance={ld['clearance_pass']}, ride={ld['ride_surface_pass']}, "
                f"dirty={ld['dirty_packages']}, critic_approved={cr.get('approved')} | "
                f"day={ld['day_sheet']} | night={ld['night_sheet']}"
            )
