# 三棒接力交付与独立审图契约（USC eQuad：Modeling → Blockout Sync → LookDev → Critic）

本契约定义 USC Viterbi eQuad 校园地标与广场构筑物在 **第 1 棒（`landmark-modeling` 离线分级建模）**、**阶段 1.5（调度器串行登记 `landmarks.json` 与同步 `blk_equad`）**、**第 2 棒（`street-level-lookdev` 加州校园材质与光影导演）** 以及 **第 3 棒（可选独立视觉 `Critic`）** 的标准交付字段。

---

## 0. USC eQuad 分级验收基准（落实“只做看得到的”）

| 优先级 | 典型对象 | 三角面预算 | 机位数 | 默认核验气候档 | 透明门厅/分件 |
| :---: | :--- | :---: | :---: | :--- | :--- |
| **P0** | Biegler、Vivian、Olin、HEDCO & PCE | ≤ 200,000 | 8 | `clear_afternoon` + `dusk` + `rain_night` | 仅对实拍透明入口/柱廊切空腔 + `split_translucency` |
| **P1** | Ronald Tutor Hall（西南中景） | ≤ 80,000 | 6（广场视线） | `clear_afternoon` + `rain_night` | 仅在可见北/东北面有需要时使用 |
| **P2** | Rapp、SGM、HNB、SSC、SSL（背景天际线） | ≤ 25,000 | 4（广场远眺视线） | `clear_afternoon` + `rain_night` | **禁止**切透明门厅，只做可见立面简模 |

---

## 1. 第 1 棒：`landmark-modeling` 交付检查点（纯离线，不触碰 UE）

| 字段 | 类型 | 通过条件 |
| --- | --- | --- |
| `asset_id` | `string` | 目标资产 ID（如 `lm_biegler_hall`、`lm_vivian_hall`） |
| `asset_category` | `string` | USC 对象大类：`academic_hero` / `academic_midground` / `academic_background` / `plaza_structure` |
| `manifest_path` | `string` | 清单路径（新建或更新的 `Art/Source/landmarks/<asset_id>/asset.json`） |
| `clearance_pass` | `boolean` | 落地净空与相邻建筑净空通过（阶段 1.5 调度器重建白模后强制复核 `--ground-slice`） |
| `clearance_summary` | `string` | 实测最近步道、车行道与相邻建筑净空摘要 |
| `facade_module` | `string` | 独立插件路径 `Tools/blender/<slug>_facade.py`（导出 `build_asset(mesh, asset)`） |
| `fbx_path` | `string` | 导出的最新 FBX 路径（`Art/Exports/.../*.fbx`） |
| `openings_and_slots` | `string` | 透明开洞空腔（P0/P1 若有）与材质槽清单 |
| `placement` | `object` | 可选：供调度器写入 `landmarks.json` 的 `replaces_buildings`、`anchor_xy`、`heading_deg` 与 `clearance_pads_local` |
| `summary` | `string` | 轮廓、结构对齐与模数/形态基线要点 |

---

批次中的队列状态与 `landmarks.json` 登记均由调度器维护。每次返工使用新的 `run_id`。正式抓拍先执行本栋可直接运行的 `Tools/unreal/setup_<slug>_lookdev.py`。导入、GPU Nanite 分件、碰撞、步行闭环及对应档位拼图的记录位于 `Game/Saved/Setup/landmark_reviews/<asset_id>/<run_id>/`。

## 2. 第 2 棒：`street-level-lookdev` 交付检查点（独占 UE 5.9 单写入者，MCP 端口 `8010`）

| 字段 | 类型 | 通过条件 |
| --- | --- | --- |
| `asset_id` | `string` | 目标资产 ID |
| `identity_brief` | `string` | 本楼专属《视觉身份立意卡》（实拍色板、材质谱、主色温与克制校园夜景重心） |
| `shared_textures` | `array<string>` | 复用的 `/Game/USC/Materials/Arch/SharedTextures/` 校园共享 PBR 纹理清单 |
| `atlas_script` | `string` | 可选：新增或扩展的纹理脚本（如 `Tools/unreal/make_usc_arch_textures.py`），未新增填 `"N/A"` |
| `material_script` | `string` | 幂等 UE LookDev 脚本路径 `Tools/unreal/setup_<slug>_lookdev.py`（以 `setup_biegler_hall_lookdev.py` 为样板） |
| `clearance_pass` | `boolean` | 必须为 `true` |
| `walk_surface_pass` | `boolean` | `Tools/unreal/check_walk_surface.py` 100% 通过（48/48 样本，0 failed） |
| `dirty_packages` | `integer` | `dirty_content + dirty_maps` 总数必须为 `0` |
| `in_pie` | `boolean` | 必须为 `false`（已停止 PIE） |
| `fbx_sha256` | `string` | `import_asset.py` 回读的最新 FBX 哈希 |
| `verts` | `integer` | 引擎静态网格 LOD0 实测顶点数 |
| `day_sheet` | `string` | `capture_landmark_review.py` 输出的 `clear_afternoon.jpg` 绝对路径 |
| `dusk_sheet` | `string` | 当本档预设包含 `dusk`（P0 默认包含）时的 `dusk.jpg` 绝对路径 |
| `night_sheet` | `string` | `capture_landmark_review.py` 输出的 `rain_night.jpg` 绝对路径 |
| `changes_summary` | `string` | 材质、共享贴图复用、MegaLights 灯光与昼夜实机检查摘要 |

---

## 3. 第 3 棒：独立视觉审图契约（Critic Review，默认关闭由人工实机终审，按需开启）

审图者以**全新独立上下文**逐格审查本档全部拼图，结合 `identity_brief`、`P0/P1/P2` 视线层级与 `street-level-lookdev` 的 **6 条通用红线** 输出结构化判定：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `approved` | `boolean` | 仅当零一票否决硬伤、材质与 USC 校园协调且昼夜氛围克制自然时为 `true` |
| `failed_red_lines` | `array<string>` | 命中的红线编号与名称（通过时为空数组） |
| `issues` | `array<string>` | 按拼图格号定位的具体问题 |
| `must_fix_actions` | `array<string>` | 可直接交给 LookDev Agent 执行的定点返工指令 |
