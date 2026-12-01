# 三棒接力交付与独立审图契约（Modeling → LookDev → Critic）

本契约定义地标与城市构筑物在 **第 1 棒（`landmark-modeling` 主体建模）**、**第 2 棒（`street-level-lookdev` 地面层氛围与光影导演）** 以及 **第 3 棒（独立视觉 `Critic`）** 三个节点的标准交付字段。

---

## 1. 第 1 棒：`landmark-modeling` 交付检查点（纯离线，不触碰 UE）

| 字段 | 类型 | 通过条件 |
| --- | --- | --- |
| `asset_id` | `string` | 目标资产 ID（如 `lm_hangzhou_grand_hotel`、`str_baida_footbridge`） |
| `asset_category` | `string` | 对象大类：`commercial_tower` / `cultural_historic` / `bridge_transit` / `sculpture_plaza` |
| `clearance_pass` | `boolean` | 建筑/公建/雕塑类 `--ground-slice` 为 `true`；桥梁/天桥类桥墩落地净空 + 桥下通行净高（≥4.5–5.0 m）均通过 |
| `clearance_summary` | `string` | 实测最近道路净空/桥下净高与退界偏移摘要 |
| `facade_module` | `string` | 独立动态插件或独立生成器路径（未改共享路由文件） |
| `fbx_path` | `string` | 导出的最新 FBX 路径（`Art/Exports/.../*.fbx`） |
| `openings_and_slots` | `string` | 已切穿的透明开洞空腔（若有）、退界露地位置与留给 LookDev 的材质槽清单 |
| `summary` | `string` | 三距轮廓、结构对齐与模数/形态基线要点 |

---

批次中的队列状态由调度器维护。每次返工使用新的 run_id。正式抓拍先执行本栋可直接运行的 `setup_<slug>_lookdev.py`。导入、GPU 渲染路径、碰撞以及两组八机位的记录位于 `Game/Saved/Setup/landmark_reviews/<asset_id>/<run_id>/`。有实拍标定的入口或沿街立面，另用 `capture_views.py` 与 `make_comparison.py` 按登记机位的横滚、视场和偏心主点生成对照；涉及退界时，保存同天气、同机位的修前和修后画面。终轮审图拒绝须保留返工状态。

## 2. 第 2 棒：`street-level-lookdev` 交付检查点（独占 UE 单写入者）

| 字段 | 类型 | 通过条件 |
| --- | --- | --- |
| `asset_id` | `string` | 目标资产 ID |
| `identity_brief` | `string` | 本对象专属的《视觉身份立意卡》（实拍色板、材质谱、主色温区间、夜景重心与拒绝套用的他楼元素） |
| `atlas_script` | `string` | 4K/2K 精品图集或 PBR 纹理脚本路径；无商业店招/平面贴图的雕塑、古建、桥梁填 `"N/A"` |
| `material_script` | `string` | 幂等 UE LookDev 脚本路径（如 `Tools/unreal/setup_<slug>_lookdev.py`，含通用/定制材质与灯光部署） |
| `clearance_pass` | `boolean` | 必须为 `true`（若 LookDev 微调了首层几何须重新验证净空） |
| `ride_surface_pass` | `boolean` | `Tools/reference/hangzhou/unreal/check_ride_surface.py` 100% 通过（0 failed） |
| `dirty_packages` | `integer` | `dirty_content + dirty_maps` 总数必须为 `0` |
| `in_pie` | `boolean` | 必须为 `false`（已停止 PIE） |
| `fbx_sha256` | `string` | `import_asset.py` 回读的最新 FBX 哈希 |
| `verts` | `integer` | 引擎静态网格 LOD0 实测顶点数 |
| `day_sheet` | `string` | `capture_landmark_review.py` 输出的 8 格白昼（`clear_afternoon`）拼图绝对路径 |
| `night_sheet` | `string` | `capture_landmark_review.py` 输出的 8 格收敛雨夜（`rain_night`）拼图绝对路径 |
| `changes_summary` | `string` | 契合本对象身份的材质/纹理/灯光实现要点、反穿帮与昼夜检查结果 |

---

## 3. 第 3 棒：独立视觉审图契约（Critic Review，默认关闭由人工实机终审，按需开启）

审图者以**全新独立上下文**直接逐格放大审查 `day_sheet` 与 `night_sheet`，严格结合 `identity_brief` 与 `street-level-lookdev` 的 **6 条通用红线**（而非拿单一某栋楼当固定美学模板），输出结构化判定：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `approved` | `boolean` | 仅当零一票否决硬伤、地面层高级不雷同且昼夜氛围契合建筑身份时为 `true` |
| `failed_red_lines` | `array<string>` | 命中的红线编号与名称（通过时为空数组） |
| `issues` | `array<string>` | 按拼图格号定位的具体同质化/光影/材质/穿模问题 |
| `must_fix_actions` | `array<string>` | 可直接交给 LookDev Agent 执行的定点返工指令（严禁破坏已表现优秀的区域） |
