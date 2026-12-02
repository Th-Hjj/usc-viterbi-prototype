# 计划与进度

这是项目唯一的计划和进度文档。范围见 [PROJECT.md](PROJECT.md)。

状态标记：`[ ]` 待办，`[~]` 做完待用户确认或待验证，`[x]` 完成。画面类事项只有用户看过才能标 `[x]`。

最后更新：2026-12-02。

## 阶段

| 状态 | 阶段 | 内容 | 完成标志 |
| :-: | --- | --- | --- |
| `[x]` | 0 搭建 | 新仓库、C++ 和工具迁移、编译、地图数据、文档 | 见下面"阶段 0 的结果" |
| `[x]` | 1 空关卡与 LA 天气跑通 | `L_EQuad`、天气导演、LA 5 档经典天气预设（`2027-02-20 PST`，含 `rain_night` 冬雨夜 Tier 1）、DTLA 光害与暖褐雨云天幕、`M_WF_*LightFunction`、自由飞行 | 用户实机 PIE 按 `1`–`5` 验收通过 |
| `[x]` | 2 白模 | 适配步行广场的新白模生成器 `Tools/city/build_equad_blockout.py`：52 栋建筑体量（含 LARIAC6 实测高、Vivian 7.62 m 底层架空、Olin 1 层/5 层拆分、Biegler 9.28 m 独立通风塔、HEDCO/PCE 拆分）、广场三区铺装、阶梯跌水喷泉、22 盏广场/喷泉灯 | **检查点 A** 通过（同步清除未加载 World Partition 残留 `temp_ground / temp_cal_axis`） |
| `[x]` | 3 参考与布局 | 5 线程并行调研完成：71 张逐张目视核验的公开高清参照图（`E:\USCViterbiData\refs\equad\`）、7 份 7 节制调研报告（`Data/City/raw/research/equad_2026-11/`）、广场布局与精确楼高写入 `attributes.json`、6 个同机位对比机位写入 `Data/City/views/equad/views.json` | 全部资料、围合楼队列与样板楼已确认 |
| `[x]` | 4 样板楼 | 已完成 **Biegler Hall (+ SW 独立校徽通风塔)** (`lm_biegler_hall`) 全流程 `landmark-modeling` + 独立上下文 `street-level-lookdev` 实机验证，并建立 USC 共享砖/灰泥/玻璃母材标尺及 USC 专属分级 `batch_landmarks` 工作流 | **检查点 B** 用户实机验收通过（含西墙线性洗墙/缎面金字/哑光湿砖与全场景零闪烁修复） |
| `[~]` | 5 广场 | V5 精简聚焦 4 栋核心围合建筑的垂直切片：贯通南北主步行道 **`Zone 1B`**（`u ∈ [-61.8, -55.6]`，切分 Zone 1A Olin 东露台与 Zone 1C Biegler 西北 `2×3` 红伞区）；**统一简化广场外围场景**（删除 Downey Way 北侧停车环路 `service-016`、外围建筑水泥垫板、多余灰砖人行道接缝与外围散树，核心块内统一刷面混凝土、外围仅留 3 条直达边界路与大片简洁绿地）；19 类 **87 件**数据驱动道具（`issues_count=0`）+ PVE Nanite 植被；喷泉水效、树冠防穿模/松树质感、道路与过街带材质及雕塑朝向已梳理进交接任务书转交 GPT Astra 6.2 接续 Polish | 人眼高度走一圈没有占位物 |
| `[~]` | 6 其余立面 | 聚焦并保留 **4 栋 P0 核心围合建筑**（`lm_biegler_hall`、`lm_vivian_hall`、`lm_neely_hedco`、`lm_olin_hall`），按用户决策从 `landmarks.json` 与关卡中彻底移除 6 栋外围建筑（Tutor / SSC / SSL / HEDCO Neuro / Rapp / Seeley Mudd）并保持 48+ 栋未精建建筑零占位盒；按 2026-10-20 官照放大提亮 Olin Hall SE 东砖墙 **`USC Stevens / School of Computing and Artificial Intelligence`** 3D 香槟金字；Olin Hall 东侧庭院/坡道空间重构已写入 GPT Astra 6.2 交接任务书 | 每个立面有白天和夜晚的验收图 |
| `[~]` | 7 光照 | 已在红队自审修复后的完整实机场景下完成 6 同机位 × **全部 5 档 LA 经典天气**（`clear_afternoon` / `golden_hour` / `dusk` / `night` / `rain_night`）30 视角总验收拼图（`Game/Saved/Setup/equad_final_showcase/`）：修复雨夜草坪镜面积水、C++ `USCWeatherDirector` 跨日夜切档 SkyLight/Lumen 瞬时收敛、金色时刻白灰泥过曝、蓝调黄昏色彩层次、Biegler 西墙 `USC Viterbi` 夜景主字补光、高层办公窗暖光与喷泉微雾/水下灯标定；待用户实机 PIE 按 `1`–`5` 终审 | **检查点 C**：用户看全 5 档实机画面 |
| `[ ]` | 8 交付 | ≥5 机位同机位对比图、展示视频、Windows 可玩版本、开发记录 | PROJECT.md 第 6 节全部满足 |

顺序上的考虑：树和地面每一帧都在画面里，不留到最后；第一栋楼定标准之前不铺开其余立面。

## 阶段 0 的结果（2026-11-30）

做了什么：

- 新仓库 `E:\USCViterbi`，Git 和 LFS 已初始化，还没有提交。
- UE 工程 `Game/USCViterbi.uproject`。C++ 模块从杭州项目迁来并改名（`HZD` → `USC`），去掉了电动车，新增自由飞行相机 `AUSCFlyPawn`。
- 工具和三份 Skill 迁来。通用的进了 `Tools/`，武林专用的原样放在 `Tools/reference/hangzhou/` 当例子。
- eQuad 一带的地图数据：61 栋建筑轮廓（其中 48 栋带楼高）、152 段道路和步道、18 棵树、3 块面状地物。原点定在广场中央草坪。
- 耗时记录工具 `Tools/timelog.py`。

验证过的：

| 检查 | 结果 | 证据（`Game/Saved/Setup/`，不进 Git） |
| --- | --- | --- |
| 编辑器目标编译 | 通过 | `A-build.log` |
| Blender 建模库在新仓库里能导入 | 通过 | 命令行输出 `BLENDER_IMPORT_OK` |
| 校准件从 Blender 导出 | 通过 | `B-export-cal_axis.log` |
| 校准件无界面导入 Unreal | 通过，生成 `/Game/USC/Assets/calibration/cal_axis/` | `G-import-cal_axis-initial.json` |
| 地图数据规范化并转本地坐标 | 通过 | `Data/City/build/equad/plan.png` |
| 全部迁入的 Python 脚本语法和模块引用 | 通过（86 个文件） | — |

当时没验证的（编辑器启动、8010 端口、校准件测量、自由飞行、天气和材质脚本这几项后来在阶段 1 验证了，从这里删掉了）：

- 灯光（`arch_lighting.py`）、远景平板、截图对照这些 Unreal 脚本只做了改名和语法检查，没有在新工程里运行过。
- 白模生成器（`Tools/city/blockout/`）是按中国城市道路断面写的，没有在 eQuad 数据上运行过，很可能要为步行广场重写地面部分。
- 离线渲染视频的做法没试过。
- 广场边界和围合它的楼的名单没有对照航拍核实。

## 阶段 1 的结果（2026-11-30）

状态 `[~]`：工程上的检查都过了，画面还没有人看过。

做了什么：

- 关卡 `/Game/USC/Maps/L_EQuad`，由 `Tools/unreal/setup_equad_level.py` 生成：一块 400 m 的临时铺装地面、原点处的校准件（4 m 高，用来看影子方向）、一个起始点。三个都带 `USC.Temp` 标签，白模来了就换掉。
- 天气预设改成洛杉矶四档，数字键 1 到 4：午后晴天 14:30、金色时刻 17:30、黄昏 18:24、夜晚 21:00。日期统一取 2026-10-25，这天在夏令时内，时区用 −7，写在 `weather_presets.json` 的 `site` 里，由 `setup_weather.py` 写进天气导演。这天接近满月。
- 雨的内容去掉了：预设里没有雨档，湿度和雨量恒为 0，两张遮雨贴图不生成，材质走不采样贴图的分支。
- 参数集从 `Experiments/PuddleNDC/MPC_PuddleExperiment` 改到 `/Game/USC/Weather/MPC_WindRain`，C++ 和脚本一起改了。
- 生成了天气用的三个参数集和天空材质、两个白模母材、`/Game/USC/Materials/Arch/` 下六个建筑母材。

验证过的：

| 检查 | 结果 |
| --- | --- |
| 编辑器带界面启动，MCP 在 8010 | 通过 |
| 校准件包围盒和轴向 | 100 × 200 × 400 cm，北在 −Y，数值见 `Docs/ENVIRONMENT.md` |
| 九个材质编译 | 全部有着色器指令数（编译失败时为 0，脚本会报错） |
| `USC.*` 自动化测试 | 7 项全过。新加的 `USC.Weather.LosAngelesEphemeris` 用独立算出的洛杉矶太阳位置做基准，容差 0.6° |
| `setup_weather.py` 重复运行 | 两次运行后都是 9 个天空装置，没有多出来的 |
| 试玩时相机和游戏模式 | `USCFlyPawn`、`USCGameMode` |
| 自由飞行按键 | W 一秒前进 4.8 m；加左 Shift 一秒前进约 20 m；D 平移；E 上升；滚轮上一格 4.5 → 5.6 m/s，下两格到 3.6 m/s；N 打开后按 Q 能穿过地面到 z = −4.6 m |
| 数字键切档 | 按 1、2、3、4 后导演报的档名依次是 `clear_afternoon`、`golden_hour`、`dusk`、`night` |
| 试玩日志 | 修掉一条每次试玩都出现的参数警告后，再试玩一次没有警告和错误 |

太阳方位（试玩里读的导演天文状态，主光朝向反推的值与它相同；参考值是 Python 库 astral 对同一经纬度和时刻算的）：

| 档 | 当地时间（UTC−7） | 引擎：方位 / 高度 | 参考：方位 / 高度 |
| --- | --- | --- | --- |
| 午后晴天 | 14:30 | 215.02° / 36.47° | 215.04° / 36.46° |
| 金色时刻 | 17:30 | 250.26° / 6.68° | 250.27° / 6.66° |
| 黄昏 | 18:24 | 257.89° / −4.22° | 257.90° / −4.15° |
| 夜晚 | 21:00 | 280.05° / −36.36° | 280.06° / −36.36° |

夜晚月亮在方位 96.7°、高度 39.3°，照亮比例 0.998。

截图在 `Game/Saved/Setup/phase1/`（不进 Git），每档两到三张：`ne` 从西南朝东北看校准件，`sw` 朝西南看太阳一侧，黄昏和夜晚多一张 `e` 朝东看月亮。读数在同目录的 `presets.json`。

没验证的：

- **画面没有人看过。** 四档的大气、雾、曝光、调色数值是杭州晴天三档原样拿来的，夜晚一档是新写的，都没有对照洛杉矶的照片。这是阶段 7 的事。
- **夜晚一档在空场地上几乎全黑。** 场景里还没有灯具，满月在 EV 5.2 的曝光下照不亮地面，天上也看不到星星。等广场灯具（阶段 5）和夜景灯光（阶段 7）做了再定曝光。
- 路灯、广场灯、喷泉灯的生成代码没有运行：它们要读白模数据 `blockout.json`，现在没有这个文件，脚本跳过了。
- 建筑母材只验证了能编译，没有挂到任何模型上看过。
- 鼠标转视角没有试（按键是注入的，鼠标没有注入）。T 键的时间流逝和 `[` `]` 拨时间没有试。
- 没有打包，只在编辑器的试玩里跑过。

## 阶段 1–3 并行推进结果（2026-12-01）

状态 `[~]`：全部工程检查、材质编译、FBX 导入与离线抓拍已通过，待用户在实机 UE 编辑器里漫游确认（检查点 A + 5 档 LA 天气）。

做了什么：

- **5 线程并行资料与核验（阶段 3）**：
  - 航拍与地图核验：解决了 `plan.png` 上 Olin Hall 与原点间“空白”的疑问——该区为 Epstein Plaza 西北混凝土红伞露台与红砖跌水喷泉广场；确认南侧 OSM `bld.equad.neely-petroleum` 实际合并了 1982 年 **HEDCO (`HED`)** 与 1958 年 **Neely (`PCE`)** 两栋楼；发现 OSM 漏绘 Biegler 西南角独立百叶校徽塔（LARIAC6 `BLD_ID=202000140246`，`9.28 m`），并纠正 `Seaver Science Library` 实为 3 层（~15 m，非 OSM 误标的 33.7 m）。
  - 核验收录 **71 张** 公开高清实拍图至 `E:\USCViterbiData\refs\equad\`（广场 15、天气 10、Biegler 9、Vivian 9、Olin 9、Neely/HEDCO 8、Tutor 10 + 1 张地图核验），并在 `Data/City/raw/research/equad_2026-11/` 产出 7 份结构化调研报告与 4 份 `source_*.json`。
  - 数据落盘：精确楼高、轴网和广场分区写入 `Data/City/normalized/equad/attributes.json`；6 个对位实拍的对比机位写入 `Data/City/views/equad/views.json`。
- **USC 5 档洛杉矶天气系统（阶段 1 升级，Tier 1）**：
  - 基准日期切至 **`2027-02-20 PST（UTC-8）`**（LA 降雨峰值月 + 100% 满月 + 对齐 C++ 默认时区）。
  - 零 C++ 改动落地 5 档（按键 `1`–`5`）：`1: clear_afternoon`（加州钴蓝晴午）、`2: golden_hour`（16:40 PST 越过 Olin 斜扫喷泉与 Vivian 柱廊）、`3: dusk`（洛杉矶蓝调/粉霞黄昏）、`4: night`（DTLA 东北光害穹顶 + 满月晴夜）、`5: rain_night`（洛杉矶冬雨夜，激活 Substrate 双层积水/Voronoi 涟漪与玻璃雨痕，同时恢复迁入脚本对 `rain_night` 档名的兼容）。
  - 升级 `M_USC_CelestialSky`（方向性 DTLA 光害 + 冬雨夜暖灰褐云顶反光），调整 `SkyAtmosphere`/`VolumetricCloud`（4.8 km 高云画布），并补建 `M_WF_NightWashFunction` 与 `M_WF_InteriorLightFunction`。
- **eQuad 步行广场白模（阶段 2）**：
  - 新写 `Tools/city/build_equad_blockout.py`，按 `118.13° / 28.13°` 校园轴网生成 440 m × 440 m 无缝白模（52 栋建筑、三区铺装、10.4 m 阶梯跌水喷泉、18 盏 USC 橡果广场灯与 4 盏喷泉灯），经 Blender 5.3 生成 `Art/Source/blockout/blk_equad/blk_equad.blend` 并导出 `blk_equad.fbx`，无界面导入 UE 5.9 生成 `/Game/USC/Assets/blockout/blk_equad/SM_BlkEQuad`（包围盒精确 `440.0 × 440.0 × 51.16 m`，9 材质槽），由 `setup_equad_level.py` 与 `setup_weather.py` 装配进 `L_EQuad`。

没验证的：

- 离线 `UnrealEditor-Cmd.exe -RenderOffScreen` 下的 `SceneCapture2D` 抓拍未运行实时 `SkyLight` 逐帧捕获（阴影偏纯黑）；真实 `SkyLight` + 硬件光追 Lumen 漫反射与 `1`–`5` 键实机观感需在带界面的 UE 编辑器中查看（已启动编辑器加载 `L_EQuad`）。
- 3D 降雨丝网格与 3D 遮雨贴图（`rain_night` Tier 2）留待阶段 5/6 建筑与雨棚成型后按需追加。

## 阶段 4 样板楼与 USC 专属批量工作流结果（2026-12-01）

状态 `[~]`：全部建模、净空、PBR 纹理、UE 5.9 实机导入/分件/碰撞/48 点步行扫查、白昼/蓝调黄昏/雨夜实机抓拍与工作流单测已通过，待用户目视验收（**检查点 B**）后再启动阶段 6 其余立面批量生产。

做了什么：

- **样板楼 `lm_biegler_hall`（Biegler Hall + SW 独立百叶校徽塔）**：
  - 登记于 `Data/City/normalized/equad/landmarks.json`（含数据驱动 `clearance_pads_local`），更新 `Tools/city/build_equad_blockout.py` 自动从 `blk_equad` 扣空替换建筑并导出步行广场净空；`blk_equad` 已在 UE 5.9 重导刷新。
  - **Relay 1 离线建模**（`Tools/blender/biegler_hall_facade.py` + `Art/Source/landmarks/lm_biegler_hall/asset.json`）：75,124 三角面（19 材质槽，精确包围盒 `52.59 × 20.93 × 16.93 m` 对齐 LARIAC6）；含西端竖砌红砖标志墙 + 3D 倒角香槟金 Georgia 衬线字（`USC / Viterbi / School of Engineering` 与 `EPSTEIN FAMILY / ENGINEERING PLAZA`）+ 三层开敞外廊与 4 杆白钢管护栏 + 西侧下沉采光井护栏 + 西南室外直跑梯；南立面 9 开间米白壁柱 + 暖米灰泥肚墙 + `3+4+3`×3 钢窗 + 中央 `BIEGLER HALL` 门廊（5 级台阶、胡桃木玻璃双开门、单层 `BieglerClearGlass` 透视可见暖光门厅）；北立面凹槽壁柱 + 罗马砖肚墙 + 920 门廊；东侧外廊与屋顶机房；西南独立 9.0 m 通风塔（两级退台白柱、34 片 3D 斜向百叶、顺砌红砖冠与基座、4 面青铜 USC 校徽圆章、白灰泥花池）。
  - **USC 共享程序化 PBR 纹理库**（`Tools/unreal/make_usc_arch_textures.py`）：生成并视觉校准 4 套共 12 张 PBR 贴图（`T_USC_SoldierBrick`、`T_USC_RunningBrick`、`T_USC_RomanBrick` 2048×2048 无缝 `1.60 m` 瓦片 `TA_WRAP` + `T_Biegler_USCSeal` 1024×1024 青铜浮雕校徽 `TA_CLAMP`），砖墙贴图沉淀至共享目录 `/Game/USC/Materials/Arch/SharedTextures/` 供 Vivian/Olin/HEDCO/Tutor 复用。
  - **Relay 2 独立上下文 UE 5.9 LookDev**（`Tools/unreal/setup_biegler_hall_lookdev.py`）：19 槽全部落地 `/Game/USC/Materials/Arch/` 母材体系（`M_Arch_TexturedPBR`、`M_Arch_PBRSurface`、`M_Arch_InteriorRoomGrid`、`M_Arch_GlassClean`、`M_Arch_FixtureGlow`，零假 `WashNits`）；部署 22 盏 MegaLights 建筑灯（20 盏 `M_WF_NightWashFunction` 确保晴午 0 误亮 + 2 盏 `M_WF_InteriorLightFunction`；经 2 轮实机审片迭代打磨香槟金拉丝反光、下沉井连续洗墙光、外廊暖光与塔基射灯）。
- **USC eQuad 专属 `batch_landmarks` 工作流重构**：
  - 彻底摆脱杭州商业街逻辑，面向 USC 校园按队列 `P0/P1/P2` 实现分级生产（P0 20 万面 / 8 机位 / `clear_afternoon + dusk + rain_night`；P1 8 万面 / 6 广场视线机位；P2 2.5 万面 / 4 广场视线机位且禁建透明门厅）。
  - 补齐**阶段 1.5（新楼零清单一键建档 → 调度器串行登记 `landmarks.json` → 自动重建 `blk_equad` → 确定性净空门禁）**；新建 `Docs/buildings/equad-landmark-queue.md`（10 栋楼队列，`lm_biegler_hall` 置 `needs_review`）、`Tools/unreal/check_walk_surface.py`（eQuad 24 点步行闭环 48 样本扫查）；扩展 `check_asset_clearance.py` 支持 `adjacent_buildings`；将 `ride_surface_pass` 升级为 `walk_surface_pass`，Prompt 锁定共享纹理库、`setup_biegler_hall_lookdev.py` 样板、UE MCP `8010` 端口与耗时统计对接 `Tools/timelog.py`。

验证过的：

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| 离线净空门禁（`check_asset_clearance.py --ground-slice`） | 通过（0 违例：车行道 `7.07 m`、步道 `0.05 m`、邻楼 `5.07 m`） | `Data/City/build/equad/landmark_clearance/lm_biegler_hall.json` |
| UE 5.9 Nanite 透明分件 & 实机碰撞探针 | 通过（`_Opaque 75120 tris`、`nanite_on=108 / nanite_off=0`、4/4 世界探针通过） | `Game/Saved/Setup/landmark_reviews/lm_biegler_hall/e4b19a7c2f084d65b8319c0a7e4f2d18/review.json` |
| eQuad 24 点步行闭环地面支撑与 1.6 m 人眼净空（`check_walk_surface.py`） | 通过（`48/48` 样本，`0 failed`） | `Game/Saved/Setup/R-walk-surface.json` & `review.json` |
| 实机 UE 5.9 多档验收拼图与收尾审计 | 通过（`0 dirty`、`in_pie=false`、`restored_preset=clear_afternoon`） | `Game/Saved/Setup/landmark_reviews/lm_biegler_hall/e4b19a7c2f084d65b8319c0a7e4f2d18/{clear_afternoon,dusk_hero,rain_night}.jpg` |
| `landmark_evidence.validate()` 实机回执校验 + `Tools/workflows` 全套单测 | 通过（5 组测试含 9 项故障注入、P0/P1/P2 分级、零清单建档全部 OK） | `Tools/workflows/test_landmark_review.py` |
| 数据驱动 `landmarks.json` 重建 `blockout.json` 一致性 | 比特级一致（SHA256 `46F288C7...`） | `Tools/city/build_equad_blockout.py` |

没验证的：

- **检查点 B 人工目视终审**：样板楼拼图与 UE 编辑器内按 `1`–`5` 自由飞行实机观感尚未经用户本人验收。
- **后续 9 栋楼真实批量运行**：`batch_landmarks.py` 已通过离线模拟单测与 Biegler 实机回执验证，但尚未在 Vivian/Olin 等剩余 9 栋上实际跑过批量生产（须等用户确认检查点 B 后启动）。
- `Tools/unreal/audit_pbr_calibration.py --offline` 所需的 `Data/LookDev/pbr_calibration_contract.json` 尚未在仓库创建（本轮对其脚本做了去杭州化适配与静态自检）。

## 已知问题

- `Data/City/normalized/equad/buildings.geojson` 中 `bld.equad.neely-petroleum` 仍保留 OSM 合并原始多边形（在白模脚本和后续精细建模中按 `u = -33.1` 拆分为 HEDCO 与 PCE 两段处理）。
- 雨和积水的 C++ 代码（`USCPuddleField`）现已准备就绪，待阶段 5/6 建筑成型后可烘焙 `T_EQuad_PuddleShelterMask` 与 `T_EQuad_RainCeiling` 消除挑檐下打湿。
- `Docs/CONVENTIONS.md` 2.3 节末尾还写着校准件"没有重新量"；待用户确认后再改。

## 待用户确认

- **检查点 B（样板楼视觉验收）**：请审看 `lm_biegler_hall` 的实机 8 机位白昼/雨夜与 4 机位黄昏蓝调拼图，并在当前已打开的 UE 5.9 编辑器（`L_EQuad`）里自由飞行（按 `1`–`5` 切换 LA 5 档天气）检查近、中、远距离质感；确认通过后即可启动阶段 6 其余立面批量生产（首推 `lm_vivian_hall` + `lm_olin_hall`）。
- **检查点 A（eQuad 范围与 5 档天气）**：一并确认白模范围、楼高比例与 LA 5 档气候基调。
- **是否做仓库首次 Git 提交**（当前全部文件均未提交）。
