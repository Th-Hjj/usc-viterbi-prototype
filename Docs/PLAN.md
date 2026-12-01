# 计划与进度

这是项目唯一的计划和进度文档。范围见 [PROJECT.md](PROJECT.md)。

状态标记：`[ ]` 待办，`[~]` 做完待用户确认或待验证，`[x]` 完成。画面类事项只有用户看过才能标 `[x]`。

最后更新：2026-12-01。

## 阶段

| 状态 | 阶段 | 内容 | 完成标志 |
| :-: | --- | --- | --- |
| `[x]` | 0 搭建 | 新仓库、C++ 和工具迁移、编译、地图数据、文档 | 见下面"阶段 0 的结果" |
| `[~]` | 1 空关卡与 LA 天气跑通 | `L_EQuad`、天气导演、LA 5 档经典天气预设（`2027-02-20 PST`，含 `rain_night` 冬雨夜 Tier 1）、DTLA 光害与暖褐雨云天幕、`M_WF_*LightFunction`、自由飞行 | 编辑器内按 `1`–`5` 实机验收 LA 5 档（加州晴午、金色时刻、LA 蓝调/粉霞黄昏、晴夜、冬雨夜），待用户目视确认 |
| `[~]` | 2 白模 | 适配步行广场的新白模生成器 `Tools/city/build_equad_blockout.py`：52 栋建筑体量（含 LARIAC6 实测高、Vivian 7.62 m 底层架空、Olin 1 层/5 层拆分、Biegler 9.28 m 独立通风塔、HEDCO/PCE 拆分）、广场三区铺装、阶梯跌水喷泉、22 盏广场/喷泉灯 | **检查点 A**：已在 `L_EQuad` 导入并装配 `SM_BlkEQuad`，待用户在编辑器里试玩飞一圈（按 `1`–`5`）确认范围、比例与天气 |
| `[~]` | 3 参考与布局 | 5 线程并行调研完成：71 张逐张目视核验的公开高清参照图（`E:\USCViterbiData\refs\equad\`）、7 份 7 节制调研报告（`Data/City/raw/research/equad_2026-11/`）、广场布局与精确楼高写入 `attributes.json`、6 个同机位对比机位写入 `Data/City/views/equad/views.json` | 全部资料与机位已就绪，待用户确认围合楼名单及样板楼选型后标 `[x]` |
| `[ ]` | 4 样板楼 | 选参考最充分的一栋（建议 **Biegler Hall + SW 校徽通风塔** 或 **Vivian Hall**）完整走完 `landmark-modeling` + `street-level-lookdev`；定砖/混凝土/玻璃母材标尺 | **检查点 B**：用户确认这栋楼的近、中、远三个距离，定为标准 |
| `[ ]` | 5 广场 | 铺装细节、阶梯跌水喷泉实体与水效、草坪和种植、高松/广玉兰/梧桐树、红伞餐桌椅与坐墙、USC 橡果灯具、Tau Beta Pi 与雕像 | 人眼高度走一圈没有占位物 |
| `[ ]` | 6 其余立面 | 按样板楼标准做完其余围合立面（Olin、Neely/HEDCO、Vivian/Biegler 余下那栋、Ronald Tutor Hall 及背景 Rapp/SSC/SGM/HNB 简模），离线建模并行、进 UE 一次一栋 | 每个立面有白天和夜晚的验收图 |
| `[ ]` | 7 光照 | LA 5 档逐档在实机完整场景下精调；按需补 Tier 2 3D 遮雨贴图烘焙与 3D 降雨丝网格 | **检查点 C**：用户看全 5 档实机画面 |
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

## 已知问题

- `Data/City/normalized/equad/buildings.geojson` 中 `bld.equad.neely-petroleum` 仍保留 OSM 合并原始多边形（在白模脚本和后续精细建模中按 `u = -33.1` 拆分为 HEDCO 与 PCE 两段处理）。
- 雨和积水的 C++ 代码（`USCPuddleField`）现已准备就绪，待阶段 5/6 建筑成型后可烘焙 `T_EQuad_PuddleShelterMask` 与 `T_EQuad_RainCeiling` 消除挑檐下打湿。
- `Docs/CONVENTIONS.md` 2.3 节末尾还写着校准件"没有重新量"；待用户确认后再改。

## 待用户确认

- **检查点 A（实机漫游）**：在已打开的 UE 编辑器 `L_EQuad` 中按 Play 飞一圈，并按数字键 **`1`–`5`** 审看 eQuad 空间比例与新 5 档洛杉矶天气（含 `rain_night` 冬雨夜）。
- **围合楼名单与样板楼选型**：确认一级围合 5 栋（`BHE` + 独立校徽塔、`VHE`、`OHE`、`HED`、`PCE`）+ 西南中景 `RTH` + 透过柱廊/天际线简模（`RRB`、`SGM`、`HNB`、`SSC`、`SSL`）；确认**阶段 4 样板楼**是否首选 **Biegler Hall（+ SW 校徽通风塔）** 或 **Vivian Hall**。
- **是否做仓库首次 Git 提交**（当前全部文件尚未提交）。
