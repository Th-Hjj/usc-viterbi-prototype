# 从杭州武林项目迁移了什么

2026-11-30，从 `E:\HangzhouDelivery`（提交 `560e327`）迁入。杭州仓库没有被改动。

这份记录本身也是项目要证明的东西：工作流换一个地点，哪些原样能用，哪些要改，哪些带不走。

## 1. 分三类

### 原样可用（已在新仓库里跑通）

| 内容 | 位置 | 怎么验证的 |
| --- | --- | --- |
| C++ 模块编译 | `Game/Source/USCViterbi/` | `Build.bat` 通过 |
| 地图数据获取、规范化、转本地坐标、出平面图 | `Tools/city/fetch_osm.py`、`normalize_osm.py`、`build_local.py` | 在 eQuad 数据上运行，产出 `plan.png` |
| Blender 建模库和立面网格 | `Tools/blender/mesh_kit.py`、`landmark_geometry.py`、`facade_grid.py`、`facade_elements.py`、`portal_clearance.py` | 在 Blender 5.3 里导入成功 |
| Blender 导出 | `Tools/blender/export_asset.py` | 校准件导出 FBX |
| Unreal 导入 | `Tools/unreal/import_asset.py` | 校准件无界面导入，生成资产；包围盒 100 × 200 × 400 cm，北在 −Y（2026-11-30 在编辑器里量） |
| 编辑器启动和 Unreal MCP | `Tools/unreal/start_editor.ps1`、`.mcp.json` | 带界面启动，MCP 在 8010 端口连上 |
| 天气导演、真实日月 | `USCWeatherDirector`、`USCCelestialEphemeris` | 四档的太阳方位和独立算出的值相差不到 0.1°；`USC.Weather.*` 六项测试通过。改了：参数集路径；新加一项用洛杉矶基准值的测试 `USC.Weather.LosAngelesEphemeris` |
| 天气预设 | `Tools/unreal/weather_presets.json` | 试玩里数字键 1 到 4 切档。改了：杭州五档换成洛杉矶四档，去掉雨档和雨丝密度；新加 `site` 一节（经纬度和时区） |
| 天气装置 | `Tools/unreal/setup_weather.py` | 在 `L_EQuad` 里运行两次，结果都是 9 个天空装置。改了：天文函数名（原来调的 `compute_hangzhou_celestial_state` 已不存在）；把 `site` 写进导演；没有白模数据时跳过路灯等局部灯；喷泉灯的位置原来写死成武林喷泉的一圈，改成从数据读 |
| 天气材质 | `Tools/unreal/build_weather_materials.py`、`weather_shader_contract.py` | 生成三个参数集、天空材质、两个白模母材，都能编译。改了：参数集改名改路径；遮雨贴图变成可选，没有时材质走不采样贴图的分支；删掉电动车材质；没有白模清单时跳过材质实例；补上导演每帧写的两个参数 |
| 建筑母材 | `Tools/unreal/build_arch_materials.py` | `/Game/USC/Materials/Arch/` 下六个母材都能编译。改了：一处已废弃的接口调用。没有挂到模型上看过 |
| 自由飞行相机 | `AUSCFlyPawn`、`AUSCGameMode`（本项目新写） | 试玩里按键全部起作用，鼠标没试 |

### 迁入但还没在这里运行过

只做了改名（`HZD` → `USC`、`wulin` → `equad`）和语法、模块引用检查。第一次用时当作未验证对待。

| 内容 | 位置 | 预计要改什么 |
| --- | --- | --- |
| 局部灯的生成 | `setup_weather.py` 里路灯、广场灯、树下补光、喷泉灯那一段 | 要等白模数据 `blockout.json`；灯的间距、高度、颜色是杭州街道的 |
| 夜间灯光 | `Tools/unreal/arch_lighting.py`、`lookdev_utils.py` | 应该不用改 |
| 白模生成器 | `Tools/city/blockout/`、`build_blockout.py`、`check_blockout.py`、`Tools/blender/make_blockout.py`、`Tools/unreal/setup_blockout_level.py` | 建筑体量部分可用；地面是按中国城市道路断面写的，步行广场要重写 |
| 摆放、截图、对照、回归 | `setup_street_props.py`、`capture_views.py`、`capture_landmark_review.py`、`capture_regression_views.py`、`Tools/make_comparison.py`、`Tools/compare_regression_views.py` | 机位和验收天气档要按本项目登记；脚本里的 `rain_night`、`overcast_rain` 两个档名已经不存在，要换成 `night` |
| 远景平板 | `Tools/unreal/far_cards.py`、`far_card_shots.py`、`Tools/far_card_atlas.py` | 可能用不上 |
| PBR 标定审计 | `Tools/unreal/audit_pbr_calibration.py`、`check_calibration.py`、`Docs/lookdev/pbr-calibration-contract.md` | 审计里有一条读浙江大酒店脚本的检查，要去掉 |
| 植被 | `Tools/unreal/build_pve_vegetation.py`、`USCDynamicWindTreeActor` | 树种是杭州的，要换 |
| 批量工作流 | `Tools/workflows/batch_landmarks.py` | 提示词里写的是杭州的队列和检查 |
| 三份 Skill | `.agents/skills/` | 每份开头加了"本项目怎么用"，正文未改 |

### 只留作例子（不能直接运行）

`Tools/reference/hangzhou/` 里是武林专用的脚本，原样保留，没有改名：各栋楼的立面模块和图集、喷泉、广场种植和家具、雨和积水的生成脚本、各项验证脚本、照片对位工具。写新东西时拿来看结构和写法。说明见该目录的 `README.md`。

`Docs/reference/hangzhou/` 里是三份长文和四份任务书：返工教训、画面稳定性的调查、技术流水线评审，以及参考收集和建模任务书的写法。

### 没有迁

- 电动车物理、车轮水花和它们的测试。本项目只有自由飞行相机。
- 武林的全部内容资产、关卡和数据。
- 中国规范的道路断面数值、街道设施套件、居民楼类型。
- 燃尽图。本项目的计划是 `Docs/PLAN.md`。

## 2. 迁移时改了什么

- **命名**：模块 `HangzhouDelivery` → `USCViterbi`，类前缀 `HZD` → `USC`，控制台命令 `hzd.` → `usc.`，内容路径 `/Game/HZD/` → `/Game/USC/`，片区 `wulin` → `equad`，关卡 `L_Wulin_Blockout` → `L_EQuad`。
- **建模库改了文件名**：`wulin_mesh` → `mesh_kit`，`wulin_landmark_geometry` → `landmark_geometry`，`wulin_facade` → `facade_grid`，`wulin_portal_clearance` → `portal_clearance`。
- **建筑生成入口重写**：杭州的入口经过一个带各栋楼分支的共享文件。这里换成 `Tools/blender/make_building.py`，只按资产 ID 找这栋楼自己的模块，找不到就报错。两个共享构件函数（竖肋、首层玻璃开间）抽到了 `facade_elements.py`。
- **位置**：投影 EPSG:4549 → EPSG:26945，原点换到 eQuad；天气导演默认经纬度 34.0205°N、118.2890°W，时区 −8。
- **相机**：新写 `AUSCFlyPawn` 和 `AUSCGameMode`，替掉电动车。
- **Unreal MCP 端口**：8000 → 8010，由 `Tools/unreal/start_editor.ps1` 在启动参数里指定。
- **地图规范化补了四样**（杭州数据里没遇到）：带内院的建筑（OSM 里是 relation，Olin Hall 就是）、楼高和层数字段、草坪和喷泉这类面状地物、单棵的树。
- **关卡搭建脚本**：新写 `Tools/unreal/setup_equad_level.py`，建 `L_EQuad` 并放临时地面、校准件和起始点。杭州对应的是白模关卡脚本，这里白模还没有。
- **无界面运行脚本的参数**：改用 `-ExecutePythonScript`。杭州文档里的 `-run=pythonscript` 在这里会导入失败。

## 3. 带过来的经验

写进了 `AGENTS.md` 和各 Skill 开头，出处在 `Docs/reference/hangzhou/`：

- 第一件资产就按最终标准做。杭州前四栋地标早于标准，后来全部返工。
- 规则立面先定网格，构件位置都从同一张网格取，避免跨段错位。
- 宁可简化，不留拼接瑕疵。
- 粗糙度和金属度不随相机距离变化。
- 渲染比例固定 100%。杭州远处闪烁的最大单一原因是试玩窗口自动降到 67.5%。
- 闪烁类问题先在用户说的位置复现并和原模型对照，再动手。
- 每一帧都在画面里的东西（树、地面）不排到最后。
- 计划只有一份。
- 关卡内容只从数据生成，重跑结果一致。

## 4. 旧账

- ~~生产代码引用的材质参数集路径仍是 `/Game/USC/Experiments/PuddleNDC/`。~~ 2026-11-30 还掉了：参数集现在是 `/Game/USC/Weather/MPC_WindRain`，C++ 四个文件和脚本六个文件一起改的。
- 雨和积水的 C++ 代码随天气导演一起迁来。本项目不做雨，遮雨贴图不生成，代码留着没有东西驱动。
- `CONVENTIONS.md` 提到过的 `Tools/check_assets.py` 在杭州项目里就不存在，这里也没有。
