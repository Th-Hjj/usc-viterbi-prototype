# USCViterbi 核心约定

> 这是项目唯一的核心约定文件。`AGENTS.md`、`CLAUDE.md` 和 Unreal MCP 的项目 Instructions 只引用本文件，不复制其内容。
> 状态：v0.1，2026-11-30。沿用杭州武林项目的约定，改了坐标投影、原点、命名前缀，删掉了玩法和扫描两节。
> 修改本文件需要用户确认；修改时同步更新文末的变更记录。

## 1. 目录与职责

| 目录 | 放什么 | 进 Git 吗 |
|---|---|---|
| `Game/` | Unreal 工程：`.uproject`、`Source/`、`Config/`、`Content/` | 是（二进制走 LFS；`Binaries/ Intermediate/ Saved/ DerivedDataCache/` 忽略） |
| `Art/Source/` | 可编辑源文件：`.blend`、每个资产的 `asset.json` | 是（LFS） |
| `Art/Exports/` | 从源文件导出、供 Unreal 导入的 FBX 与贴图 | **否**，可由脚本重新导出 |
| `Data/City/` | 地图原始资料、规范化数据、人工修正、机位登记、来源记录 | 是（文本） |
| `Tools/` | `city/`、`blender/`、`unreal/` 的自动化与检查脚本；`reference/hangzhou/` 是杭州项目的只读例子 | 是 |
| `Docs/` | 项目定义、计划、约定、环境记录、迁移记录、耗时记录 | 是 |
| `.agents/skills/` | 三份 Skill | 是 |

参考照片放在仓库外的 `E:\USCViterbiData\refs\equad\`（环境变量 `USC_DATA_ROOT` 指向 `E:\USCViterbiData`）。路径用不含空格的纯 ASCII。

不为还没有内容的职责建空目录。

## 2. 坐标、单位、朝向

### 2.1 地理基准

- **规范经纬度**：WGS-84（EPSG:4326）。文本数据一律写成 `[经度, 纬度]`，十进制度，保留 7 位小数。
- **来源坐标系必须记录**，写在每份原始资料的来源记录里（`source_crs`）。
- **精度优先级**：现场实测 > 照片推算 > 地图数据 > 推断。本项目没有现场实测。
- **平面投影**：EPSG:26945（NAD83 / California zone 5，兰勃特等角圆锥，单位米）。
  - 选它的原因：洛杉矶在这个分带的标准纬线附近，eQuad 处的长度变形约十万分之一，坐标北与真北夹角约 0.17°（2026-11-30 用 pyproj 实算）。UTM 11N 在这里夹角约 0.7°。
  - NAD83 与 WGS-84 的差异是米级以内，本项目视为相同。
- **项目北** = EPSG:26945 的坐标北。所有工具共用这一个北向。

### 2.2 项目原点

- 原点是 EPSG:26945 下的一个纯数字坐标，记录在 `Data/City/origin.json`：

```json
{ "crs": "EPSG:26945", "easting_m": 1973344.436, "northing_m": 557753.681, "up_m": 0.0,
  "chosen_near": "USC Epstein Family Engineering Plaza (eQuad) 中央草坪的形心", "frozen_on": "2026-11-30" }
```

- 取值规则：OpenStreetMap 里广场中央那块草坪（way 1061519462）各顶点经纬度的平均值，投影后保留到毫米。
- `z = 0` 是广场地面。没有实测高程，`up_m` 记 0.0。
- **原点是这组数字，不是草坪本身**。以后发现草坪位置有偏差，给草坪一个非零坐标，不移动原点。
- **冻结后不再修改。**
- 本地坐标：`x = 东向 − easting_m`，`y = 北向 − northing_m`，`z = 高程 − up_m`，单位米。

### 2.3 各工具的轴向映射

| 语义 | 数据（本地坐标） | Blender | Unreal |
|---|---|---|---|
| 东 | +x | +X | +X |
| 北 | +y | +Y | **−Y** |
| 上 | +z | +Z | +Z |
| 单位 | 米 | 米（Unit Scale 1.0） | 厘米 |
| 手性 | 右手 | 右手 | 左手 |

- 换算：`Unreal(X, Y, Z) = (100·x, −100·y, 100·z)`。
- Blender 5.3 的 FBX 预设 static_mesh_meters 使用米、Unit Scale 1.0，只导出清单指定集合内的网格。开启 apply_unit_scale，apply_scale_options 取 FBX_SCALE_UNITS，axis_forward 取 -Z，axis_up 取 Y，mesh_smooth_type 取 FACE。关闭 add_leaf_bones 和 bake_anim。
- UE 5.9 的 Interchange 开启 convert_scene、convert_scene_unit 和 bake_meshes，关闭 force_front_x_axis，导入平移和旋转为零，import_offset_uniform_scale 为 1.0。
- 这套设置在杭州项目里用校准件实测过。本项目里校准件已能导出和导入，但导入后的包围盒和轴向还没有重新量，见 2.6。

### 2.4 高程

- `z` 是相对项目基准面的高度。台阶、坡道、花池的高度必须带 `basis` 字段说明依据（见第 4 节）。

### 2.5 朝向

- 数据里用罗盘角 `heading_deg`：正北为 0°，顺时针增加，正东为 90°。
- 资产与实体的**本地 +X 是正面**。`heading_deg` 表示本地 +X 指向哪里。
- 换算：`Unreal Yaw = heading_deg − 90`；Blender 绕 Z 旋转角 = `90 − heading_deg`（度）。

### 2.6 校准件

`Art/Source/calibration/cal_axis/` 是一个不对称的校准模型：东 1 m、北 2 m、上 4 m，带东、北、上三个方向标记。任何导出预设、导入设置或工具版本变化之后，都要重新走一遍"导出 → 导入 → 在 Unreal 里量包围盒和轴向"。结果不对就不能使用新设置。

## 3. 稳定 ID

### 3.1 实体 ID（世界里某个位置上的东西）

- 格式：`类型.片区.名称[.部位]`，小写 ASCII、数字和连字符。片区是 `equad`。例：
  - `bld.equad.olin-hall`（建筑）
  - `ent.equad.olin-hall.south`（入口）
  - `road.equad.bloom-walk.s01`（路段）
  - `area.equad.grass-001`（面状地物）
  - `prop.equad.tree-003`（树）
- 类型：`road`、`xing`、`bld`、`ent`、`stop`、`prop`、`area`、`brg`。需要时再加。
- 规则：
  - 由人或 agent 在 `Data/City/normalized/` 里赋值一次，之后不改、不复用。登记在 `id_registry.json`。
  - **不能**从数组下标、生成顺序或"第几栋"派生。
  - 改名用 `aliases` 字段保留旧名。
  - 上游编号（OSM 的 way、relation、node id）放在 `source_refs` 里，不当主键。

### 3.2 生成实例的键

程序化批量摆放的物件不逐个赋 ID。需要引用其中某一个时，用"父实体 ID + 确定性键"，键来自输入数据里稳定的量（里程、格子坐标），不来自生成顺序。

### 3.3 资产 ID（可复用的模型包）

- 格式：前缀加蛇形命名。`lm_`（建筑立面与体量）、`prop_`（可重复摆放的设施：桌椅、灯、垃圾桶）、`veg_`（植被；同一树种的不同形态用 `_a`、`_b` 结尾）、`str_`（独一份的构筑物：喷泉、连廊、雨棚）、`cal_`、`blk_`（由数据生成的白模）。例：`lm_olin_hall`、`str_equad_fountain`、`veg_palm_a`。
- 分组目录：`Art/Source/` 下按 `landmarks`、`street`、`vegetation`、`structures`、`blockout`、`calibration` 分；Unreal 内容路径用同名分组。
- Unreal 资产名：`SM_` 加帕斯卡命名，例如 `SM_LM_OlinHall`。
- 实体引用资产，不反过来。

## 4. 数据分层

| 层 | 位置 | 内容 | 谁写 |
|---|---|---|---|
| 原始 | `Data/City/raw/` | 取回来的地图摘录、调研笔记，加来源记录 | 只增不改 |
| 规范化 | `Data/City/normalized/` | 统一坐标系、带稳定 ID 的道路、建筑轮廓、面状地物、摆放数据 | 脚本生成，或人工录入 |
| 人工覆盖 | `Data/City/overrides/` | 按稳定 ID 记录的位置修正、锁定、删除标记 | 人工 |
| 机位 | `Data/City/views/` | 同机位对比用的相机位置和对应的参考照片链接 | 人工 |
| 构建产物 | `Data/City/build/` | 合并后的本地坐标文件和平面图 | 脚本，不进 Git |

- 几何用 GeoJSON（WGS-84 经纬度），属性里至少有 `id`、`basis`、`source_refs`。
- `basis` 取值：`surveyed`（现场实测）、`photo`（照片推算）、`map`（地图数据）、`inferred`（推断）。`inferred` 必须附一句说明。
- 每份原始资料旁边放一个来源记录：提供方或网址、获取日期、许可、`source_crs`、做过的处理。

## 5. 资产清单

每个资产一个文件夹：`Art/Source/<分组>/<asset_id>/`，里面有 `<asset_id>.blend` 和 `asset.json`。`asset.json` 用严格 JSON。

| 字段 | 含义 |
|---|---|
| `asset_id`、`kind`、`title`、`status` | 标识；`status` 为 `blockout`、`wip`、`approved` |
| `source` | `.blend` 文件名、导出用的集合名、生成脚本与参数 |
| `provenance[]` | 每条依据：类型（照片、地图、外部资产、推断）、出处、许可、日期、备注 |
| `dimensions_m` | 长宽高，加 `basis` 和证据说明 |
| `origin` | 原点规则，例如"底面中心落地"，加备注 |
| `front_axis` | 正面朝向，默认 `+X` |
| `material_slots[]` | 槽序号、槽名、对应的 Unreal 材质路径 |
| `export` | 格式、预设名、输出文件、LOD 策略、碰撞策略 |
| `ue` | 目标内容路径、资产名、是否启用 Nanite。混用不透明主体和真透明窗片时，用 `split_translucency` 列出实际透明槽名 |
| `entity_ids[]` | 可选。对应的实体 ID |

- 外部资产必须在 `provenance` 里写清来源与许可。来源不明的资产不进仓库。
- 参考照片只当参考看，不直接用作贴图。

## 6. Unreal 内的结构

### 6.1 Actor

- C++ 基类 `AUSCEntityActor`：根组件在 C++ 构造函数里创建，并持有 `EntityId`；视觉网格是挂在根下的可替换组件；碰撞是独立组件。
- 关卡启用 One File Per Actor。

### 6.2 C++、蓝图、Python 的分工

| 用什么 | 做什么 |
|---|---|
| C++ | 基类与数据类型、天气与日月、相机 |
| 蓝图 | 内容装配、关卡内的轻量粘合逻辑 |
| Python 与命令行 | 导入、重导入、校验、批量生成等编辑器流水线 |

### 6.3 内容路径

`/Game/USC/` 下分 `Maps/`、`Assets/<分组>/<asset_id>/`、`Materials/`、`Weather/`。流水线生成、打开关卡需要的资产**进 Git**。`/Game/Developers/` 是个人草稿，不进 Git。

## 7. 存储、Git 与 LFS

- 走 LFS：`.uasset`、`.umap`、`.blend`、`.fbx`、`.glb`、图片、音视频、压缩包。文本格式不走 LFS。
- 不进 Git：Unreal 的 `Binaries/ Intermediate/ Saved/ DerivedDataCache/`（`Saved/Logs` 里有登录凭据片段，任何情况下都不提交）、`Art/Exports/`、`Data/City/build/`、`.blend1` 备份、参考照片。
- 不能忽略：`Game/Content/` 下的所有资产（含 `__ExternalActors__/`、`__ExternalObjects__/`）、仓库根的 `.mcp.json` 与 `.codex/config.toml`。

## 8. 多 agent 协作

- **单写入者**：同一个 `.blend`、同一个 `.uasset` 或 `.umap`、同一个运行中的编辑器，同一时间只由一个 agent 写入。每个任务开头由用户指定谁是 Unreal 写入者、谁是 Blender 写入者。
- **可以并行的工作**：调研、`Docs/` 与 `Data/` 的文本、`Tools/` 脚本、离线的 Blender 建模（各写各的 `.blend`）。
- **不在 git worktree 里做 Unreal 二进制工作。**
- **先脚本后交互**：会重复的修改写成 `Tools/` 里可复跑的脚本，再执行。
- **重开关卡前释放引用**：编辑器 Python 脚本在重开或切换关卡之前，必须丢掉对旧关卡里 Actor、组件和包的所有引用，重开后重新查询。
- **关卡内容只从数据来**：谁都不在编辑器里直接摆放、移动或删除 Actor。
- **试玩（PIE）运行时不要查资产或关卡状态**，先停 PIE 再查。
- **提交**：agent 不主动提交和推送，由用户要求时执行。提交信息和 PR 描述里不带任何 AI 署名。
- **收尾**：每个任务结束时说明改了哪些文件、怎么验证的、哪些没验证，并记一行耗时。

## 9. 设计参照

- **拿不准怎么设计时，先找参照，再动手。** 表现真实地点时，优先用那个地点本身的照片和资料。
- 不凭印象或默认值去做一个没见过参照的设计。引擎和工具的默认结果不算参照。
- 幅度拿不准时按小的做，再对照参照图比。
- 记录：把用了什么参照、从中得出什么结论写在产物旁边（数据文件的说明字段、资产清单的 `provenance`）。参照图本体不进仓库，只记链接或数据根下的路径。

## 变更记录

- 2026-11-30：v0.1。从杭州武林项目的约定改写。投影改为 EPSG:26945，原点定在 eQuad 中央草坪并冻结，命名前缀改为 `USC`，片区为 `equad`；删去玩法数据、PCG 和扫描数据三节。
