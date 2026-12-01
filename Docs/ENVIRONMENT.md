# USCViterbi 环境记录

建于 2026-11-30。仓库位于 `E:\USCViterbi`，参考资料根目录 `E:\USCViterbiData`（不进 Git）。

## 软件版本

和杭州项目同一台机器、同一套软件。下表除标注外沿用杭州项目 2026-11-23 的实测记录，本项目没有重新逐项核对。

| 软件 | 版本 |
| --- | --- |
| Unreal Engine | 5.9.0 Preview 2，CL 60738873，`E:\Unreal\UE_5.9`。内置 Python 3.11.8（2026-11-30 本项目日志确认） |
| Visual Studio / MSVC | VS Community 2022，工具链 14.44 |
| Windows SDK | 10.0.22621.0 |
| Blender | 5.3.0，哈希 02f0899d78e3（2026-11-30 本项目导出日志确认） |
| Git / Git LFS | 2.54.0 / 3.7.1 |
| uv | 0.13.9 |
| Blender MCP | mcp-for-blender 2.3.1 |

## 搭建时的验证（2026-11-30）

证据都在 `Game/Saved/Setup/`，只保留在本机。

| 步骤 | 命令 | 结果 |
| --- | --- | --- |
| 编译 | `Build.bat USCViterbiEditor Win64 Development` | `Result: Succeeded`，19 个动作，产出 `UnrealEditor-USCViterbi.dll`。日志 `A-build.log` |
| Blender 建模库 | 在 Blender 后台导入 `mesh_kit`、`landmark_geometry`、`facade_grid`、`portal_clearance`、`facade_elements`、`make_building` | 全部导入成功 |
| 校准件导出 | `export_asset.py --manifest Art/Source/calibration/cal_axis/asset.json` | 退出码 0，`Art/Exports/calibration/cal_axis/cal_axis.fbx`，18,892 字节。日志 `B-export-cal_axis.log` |
| 校准件导入，第一次 | `UnrealEditor-Cmd ... -run=pythonscript -script=import_asset.py` | **失败**。`StaticMeshEditorSubsystem` 没有实例，引擎日志建议改用 `-ExecutePythonScript`。日志 `C-import-cal_axis.log` |
| 校准件导入，第二次 | `UnrealEditor-Cmd ... -ExecutePythonScript=import_asset.py` | 成功，生成 `SM_CalAxis` 和四个材质，144 个顶点，4 个渲染分段。报告 `G-import-cal_axis-initial.json` |
| 地图数据 | `fetch_osm.py`、`normalize_osm.py`、`build_local.py` | 6,106 个节点、1,262 条 way、22 个 relation；规范化后 61 栋建筑、152 段道路、35 个过街点、18 棵树、5 个公交站、3 块面状地物 |

这一轮没有做的四件事（带界面打开编辑器、MCP 端口、量校准件、试玩自由飞行）在阶段 1 做了，见下一节。

## 阶段 1 的验证（2026-11-30）

证据在 `Game/Saved/Setup/phase1/`，只保留在本机。

| 步骤 | 做法 | 结果 |
| --- | --- | --- |
| 带界面启动编辑器 | `Tools/unreal/start_editor.ps1` | 启动成功，引擎报 `5.9.0-60738873+++UE5+Release-5.9` |
| Unreal MCP | 仓库 `.mcp.json` 指向 `http://127.0.0.1:8010/mcp` | 连上，能执行 Python、跑自动化测试、截图、控制试玩 |
| 校准件包围盒 | 读 `SM_CalAxis` 的包围盒和各材质分段的顶点 | 最小 (0, −200, 0)，最大 (100, 0, 400) cm；尺寸 100 × 200 × 400 cm，即东 1 m、北 2 m、上 4 m |
| 校准件轴向 | 取三个方向标记离原点最远的顶点 | 东标记尖端 (100, −8, 8)，北标记尖端 (8, −200, 8)，上标记尖端 (8, −8, 400)。东是 +X，**北是 −Y**，上是 +Z，和 CONVENTIONS 2.3 一致。构建缩放 (1, 1, 1) |
| 改 C++ 后重编 | 关编辑器，`Build.bat USCViterbiEditor Win64 Development` | `Result: Succeeded`。日志 `build.log` |
| 自动化测试 | 过滤 `StartsWith:USC.` | 7 项全过，其中 `USC.Weather.LosAngelesEphemeris` 是这次新加的 |
| 太阳方位 | 试玩里按 1 到 4，读天气导演的天文状态和主光的朝向 | 和 Python 库 astral 独立算出的值相差不到 0.1°，见 `Docs/PLAN.md` 阶段 1 的表。读数存在 `presets.json` |
| 自由飞行 | 试玩里注入按键，读相机位置和属性 | W、D、E、Q、左 Shift、滚轮、N 都起作用，数值见 `Docs/PLAN.md` |

量校准件用的是 `Tools/unreal/check_calibration.py` 里的同一套读法，直接在编辑器里执行。那个脚本本身还要求一张 `L_Validation` 关卡，没有运行。

## 调用 Unreal MCP 时要知道的

- 一次 Python 调用大约 60 秒超时，超时后脚本会被中断。要等光照过渡再截图的工作，按档拆成多次调用。
- 试玩（PIE）里注入按键用 `InputToolset.ApplyInput`，截图用 `SceneCaptureToolset.CaptureGameViewport`。

## 端口

| 服务 | 本项目 | 杭州项目 |
| --- | --- | --- |
| Unreal MCP | 8010（`Tools/unreal/start_editor.ps1` 的启动参数） | 8000（引擎默认） |
| Blender MCP | 9876 | 9876，两边共用，同一时间只开一个 Blender |

## 远端

- `origin`：`https://github.com/Th-Hjj/usc-equad-prototype.git`（GitHub 私有仓库 `Th-Hjj/usc-equad-prototype`，默认分支 `main`，二进制资产走 Git LFS）。
