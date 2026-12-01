# 任务说明：武林片区参考资料搜集（交给 Codex / GPT 执行）

发出方：Claude（技术负责人）。日期：2026-11-23。
开始前先读 `Docs/CONVENTIONS.md` 第 2.1、4 节，以及 `Data/City/normalized/wulin/attributes.json`。

## 背景

武林片区白模已经从 OpenStreetMap 生成（关卡 `L_Wulin_Blockout`，平面图 `Data/City/build/wulin/blockout_plan.png`）。平面位置来自地图，可信度是米级。但**所有路宽、路沿高度和几乎所有建筑高度都是占位值**（`basis: inferred`）。你的任务是用公开资料把这些占位值换成有依据的数值。

Claude 一侧的网页搜索只能查到零散结果，中文地图、街景、房产和规划网站查不动，所以这件事交给你。

## 只允许改的文件

- `Data/City/normalized/wulin/attributes.json`：改写数值、`basis`、`evidence`、`source`。
- `Data/City/raw/research/wulin_2026-11/` 下新增文件：调研笔记和来源记录。

不要改脚本、不要改 GeoJSON、不要改 `id_registry.json` 和 `names.json`，不要打开 Unreal 或 Blender，不要提交。

## 要查的内容（按优先级）

1. **展览西路横断面**（实体 `road.wulin.zhanlan-w-rd.s01`–`s05`）：机动车道数、车行道总宽、有无独立非机动车道及其宽度、人行道宽度、有无隔离栏。
2. **杭州剧院**：它与 OSM 里标名"浙江文化大厦"的轮廓（`bld.wulin.zhejiang-culture-bldg`，东西约 114 m、南北约 74 m）是什么关系；剧院建筑高度或层数；东立面主入口的位置（大致在立面的哪一段）、门前台阶级数。
3. **建筑高度**：`attributes.json` 的 `buildings` 里已有的 5 项要核实；另外补上杭州大厦 A/B/C/D 座、杭州中心、国大城市广场、浙江展览馆、浙江大酒店、杭州大酒店、银泰百货、浙江省科协大楼、浙江电信大楼。查不到高度时给层数，按商业 4.5 m/层、办公 3.8 m/层、住宅 3.0 m/层换算，并在 `evidence` 里写明是换算值。
4. **体育场路、延安路、环城北路在武林广场段的横断面**：车道数、有无公交专用道、非机动车道宽度。
5. **武林广场西公交站**：站台形式（港湾式还是直线式）、站台长度。

## 可以用的来源和限制

- 可以用：政府规划公示和批前公示、道路整治工程的新闻报道、建筑的百科词条和官网、CTBUH、房产网站的楼盘参数、公开发布的照片和视频。
- 街景和卫星图（百度、高德、腾讯）**只能看、只能量**，不能把截图、瓦片或矢量数据存进仓库。用它们量出的数值记为 `basis: photo`，在 `evidence` 里写明"在某服务的街景/卫星图上目测或量取"和日期。
- 中文地图服务的坐标是 GCJ-02 或 BD-09，**不要把它们的经纬度写进任何文件**。本任务只需要尺寸，不需要位置。
- 互相矛盾的来源都记下来，取哪个要写理由。查不到就写查不到，保留原来的占位值，不要编。

## 每一项怎么记

`attributes.json` 里按实体 ID 写。道路写在 `roads` 下，可用字段是 `carriageway_m` 和 `sidewalk_m`（每侧）；建筑写在 `buildings` 下，用 `height_m`。每项都带：

```json
"road.wulin.zhanlan-w-rd.s01": {
  "carriageway_m": 9.0,
  "sidewalk_m": 3.5,
  "basis": "photo",
  "evidence": "一句话说明怎么得到的，含日期",
  "source": "网址，或 raw/research 下的笔记文件名"
}
```

`basis` 只用约定里的四个值：`surveyed`、`photo`、`map`、`inferred`。

在 `Data/City/raw/research/wulin_2026-11/` 里放一份 `notes.md`（逐项列出查到了什么、来自哪里、访问日期）和一份 `source.json`（提供方列表、获取日期、许可说明；`source_crs` 写 `"none"`，因为不含坐标）。

## 完成标准

- 上面 5 类里每一项要么有带依据的数值，要么在 `notes.md` 里写明"未查到"和查过哪些地方。
- `attributes.json` 仍是合法的严格 JSON。从仓库根运行下面的命令不报错：

```powershell
uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_blockout.py wulin
```

- 收尾时说明改了哪些条目、哪些没查到、哪些数值你自己也不太确定。

重新生成 Blender 源文件、导入 Unreal、刷新关卡由 Claude 或用户指定的写入者来做，不在本任务内。
