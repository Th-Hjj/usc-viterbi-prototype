# USCViterbi

USC Viterbi 工程学院 eQuad 广场的实时还原。范围和目标见 `Docs/PROJECT.md`，进度和下一步只在 `Docs/PLAN.md` 维护。
修改资产、关卡、数据或坐标前，先读 `Docs/CONVENTIONS.md`。本机版本与验收记录见 `Docs/ENVIRONMENT.md`。
本项目固定使用 `E:\Unreal\UE_5.9` 的 UE 5.9 Preview 2（CL 60738873）。

这个仓库的工具、Skill 和约定迁自杭州武林项目（`E:\HangzhouDelivery`）。哪些原样可用、哪些还没在这里跑过、哪些只留作例子，见 `Docs/MIGRATION.md`。**不要改动 `E:\HangzhouDelivery` 里的任何文件。**

## 怎么工作

- **赶工项目，每一步要短。** 先用几分钟能出结果的最小试验，让用户看画面判断；不做小时级的后台实测。给试验设时间上限，到点没结果就停下汇报。
- **小决定自己拍板，连续推进。** 范围和顺序有疑问时按 `Docs/PROJECT.md` 定，定完写进 `Docs/PLAN.md`。
- **只做看得到的。** 楼只做从广场里看得到的立面；镜头和漫游路线到不了的地方不建细部。
- **拿不准先找参照。** 画面以现实为准，对照这个地点自己的照片。用户不到现场拍照，参照全部来自网上公开资料，放在 `E:\USCViterbiData\refs\equad\`，仓库里只记链接。
- **第一件就按最终标准做。** 样板楼定下标准后再铺开，避免早期资产整批返工。
- **完成要有证据。** 画面类的事项只有用户看过才算完成；工程类的事项要有一条会失败的检查。没验证的如实写"没验证"。
- **记耗时。** 每个任务结束时用 `python Tools/timelog.py add ...` 记一行（用法见文件开头），分钟数按开始和结束的时间戳算。这是项目的交付物之一。

## 使用编辑器

- 由用户指定 Unreal 和 Blender 的写入者。同一编辑器、同一份 `.umap`、`.uasset` 或 `.blend` 同时只允许一名写入者。
- 启动编辑器用 `.\Tools\unreal\start_editor.ps1`。它把本项目的 Unreal MCP 开在 **8010** 端口，和杭州项目的 8000 分开，两个项目的 agent 不会写错编辑器。
- 使用 Blender MCP 时从仓库根运行 `.\Tools\blender\start_blender.ps1`，保持 Blender 窗口开启。Blender MCP 的端口两个项目共用，同一时间只开一个。
- 关卡内容只从数据来：位置写进数据文件，由脚本生成，不在编辑器里手摆。

## PowerShell 命令

在仓库根编译编辑器目标。

```powershell
$UE = 'E:\Unreal\UE_5.9'
$Project = (Resolve-Path '.\Game\USCViterbi.uproject').Path
& "$UE\Engine\Build\BatchFiles\Build.bat" USCViterbiEditor Win64 Development "-Project=$Project" -WaitMutex
```

改了头文件或 `UPROPERTY`、`UFUNCTION` 之后，要先关掉编辑器再编译，再重新打开；编辑器开着时编译会因 DLL 被占用而失败。关编辑器前先确认自己是 Unreal 写入者。

无界面运行一个编辑器脚本（以导入校准件为例）。先用 `Tools/blender/export_asset.py` 导出 FBX，关闭本项目的编辑器，再在同一 PowerShell 会话中运行：

```powershell
$Script = (Resolve-Path '.\Tools\unreal\import_asset.py').Path
& "$UE\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $Project -AgentMode -unattended -nosplash -nopause -RenderOffScreen "-ExecutePythonScript=$Script"
```

要用 `-ExecutePythonScript`。杭州项目文档里的 `-run=pythonscript` 在这里会让 `StaticMeshEditorSubsystem` 取不到实例，导入失败（2026-11-30 实测）。

重建关卡的材质、临时地面和天气装置：编辑器开着时，经 Unreal MCP 的 `execute_python` 用 `runpy.run_path` 依次运行 `Tools/unreal/` 下的 `build_weather_materials.py`、`build_arch_materials.py`、`setup_equad_level.py`、`setup_weather.py`，结果在各自的 `RESULT` 里。四档光照的数值和日期、时区都在 `Tools/unreal/weather_presets.json`。

从地图数据重建本地坐标和平面图：

```powershell
python Tools/city/normalize_osm.py equad equad_2026-11-30
uv run --with pyproj --with matplotlib python Tools/city/build_local.py equad
```

平面图在 `Data/City/build/equad/plan.png`。新增有名字的道路或建筑时，先在 `Data/City/normalized/equad/names.json` 里给它一个 ID 片段。

单栋楼的建模和导出：

```powershell
$Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe"
& $Blender --background --python Tools/blender/make_building.py -- --manifest Art/Source/landmarks/<asset_id>/asset.json
& $Blender --background --python Tools/blender/export_asset.py -- --manifest Art/Source/landmarks/<asset_id>/asset.json
```

每栋楼一个独立模块 `Tools/blender/<slug>_facade.py`，规则立面的构件位置从 `Tools/blender/facade_grid.py` 的 `FacadeGrid` 取。

## 自由飞行

试玩时默认是自由飞行相机（`AUSCFlyPawn`）：WASD 和鼠标飞行，E/Q 升降，滚轮调速度，左 Shift 加速，N 切换穿墙。数字键切天气预设，T 开关时间流逝，`[` `]` 前后拨一小时。

## Skill

建模和画面工作按三份 Skill 做，每份开头都有一节"本项目怎么用"：

- [建筑与构筑物主体建模](.agents/skills/landmark-modeling/SKILL.md)
- [地面层氛围与昼夜光影](.agents/skills/street-level-lookdev/SKILL.md)，在独立上下文里接手上一份的产物
- [远景烘焙](.agents/skills/far-view-baking/SKILL.md)，只在确认有细线闪烁时用

Skill 只有 `.agents/skills` 一份。Claude Code 读的 `.claude/skills` 是指向它的目录联接，新克隆后运行一次 `.\Tools\setup_links.ps1`。

## MCP 配置

MCP 服务在三处各登记一份，改地址或版本时一起改：`.mcp.json`（Claude Code）、`.codex/config.toml`（Codex）、`opencode.jsonc`（OpenCode）。Gemini / Antigravity 用本机全局的 `~/.gemini/config/mcp_config.json`，那里登记的是杭州项目的 8000 端口，要在这个项目里用时先改成 8010。

## 提交

只有用户明确要求时才提交或推送。禁止提交 `Game/Saved/`。一次提交只包含一件事。提交信息和 PR 描述都不带 AI 署名。
