# 任务说明：武林切片的地标建筑建模与打磨（交给 Codex 自主执行，第二阶段）

发出方：Claude（技术负责人）。日期：2026-11-23。

这是两阶段长期任务的第二阶段，接在 `Docs/briefs/2026-11-23_wulin_detail_restoration.md` 之后做。开始前读你自己第一阶段的交回说明 `Data/City/raw/research/wulin_details/HANDBACK.md`。你要自己逐个完成地标的建模、上材质、摆进游戏、对着真实照片的构图反复比对和修改，直到游戏画面与照片对得上。中途不需要回到 Claude 这边；Claude 在最后做整合和质量把关。

开始前先读：

- `Docs/CONVENTIONS.md` 全文。重点是第 2 节（坐标和朝向）、第 5 节（资产清单）、第 10 节（协作）、第 11 节（先找参照）。
- `Docs/VERTICAL_SLICE.md` 第 1、2、4 节。
- `Data/City/raw/research/wulin_landmarks/` 里每个地标的参考页（你之前写的：参考链接、体量、标志性特征、主色、夜景、未查清的地方），以及 `Data/City/raw/research/wulin_verify/buildings.md`（后来对塔楼位置和高度的核查）。它们是你的起点，不是终点：照片不够、特征不够具体时自己继续查。
- `Tools/unreal/build_weather_materials.py`：现在的建筑和地面材质是怎么做的、怎么接天气参数。你要做的材质库照它的写法。

## 1. 目标

把切片里的地标从"轮廓拉伸出来的方盒子"换成**认得出来的建筑**。优先级从高到低：

1. **轮廓和体量**：从广场上、从四条主干道上看过去，天际线和各段的比例是对的。
2. **标志性特征**：参考页"标志性特征"清单上的每一条都做出来。
3. **材质**：每个部位用的是什么材料，在游戏画面里要读得出来。玻璃像玻璃、石材像石材、金属肋像金属肋，白天和夜里都成立。这一条和前两条同样重要，不能留到最后草草带过。
4. 清单以外的细节可以省。

风格与现有资产一致：造型适当简化，不追求逐个构件还原；但地标是切片的主角，简化的尺度比街道设施细得多。

## 2. 你的权限与边界

**你是这项任务期间 Unreal 和 Blender 的写入者。** 从第一阶段接着做时写入权不变；单独开始时先向用户确认这一点。确认此刻 Claude 或你的另一个会话没有在用同一个编辑器。Unreal MCP 一次只能服务一个会话。

可以新增和修改：

| 位置 | 用途 |
| --- | --- |
| `Art/Source/landmarks/<asset_id>/` | 模型和清单，每个地标一个文件夹 |
| `Tools/blender/` 下**新增**的脚本 | 你的建模脚本，不改已有脚本 |
| `Tools/unreal/build_landmark_materials.py`、`Tools/unreal/apply_landmark_materials.py` | 你新写的两个脚本，第 6 节 |
| `Data/City/normalized/wulin/landmarks.json` | 地标的摆放，第 5 节 |
| `Data/City/views/wulin/landmarks.json` | 对照机位，第 7 节 |
| `Data/City/raw/research/wulin_landmark_models/` | 你补充的调研、对照记录、交回说明 |
| `E:\HangzhouDeliveryData\refs\wulin\` | 参考照片本体。**仓库外的目录，照片只放这里** |
| Unreal 里 `/Game/HZD/Assets/landmarks/`、`/Game/HZD/Materials/Landmark/` | 导入的网格和你的材质库 |

不要碰：

- `Tools/` 下已有的脚本、`Game/Source/`、`Game/Config/`。发现问题或缺功能写进交回说明。
- `attributes.json`、`proposed.json`。高度或体量数据有错，写进交回说明。
- 第一阶段的成果（`placements.json`、`Data/City/views/wulin/details.json`、`Art/Source/street/`、`vegetation/`、`structures/`）只在需要和地标接合时改，例如挪开穿进新建筑的树、把天桥端头对到门洞上。改了就在交回说明里列出来。
- 关卡里带 `HZD.Blockout`、`HZD.Weather` 标签的 Actor，天气预设，`MPC_Weather`，现有材质 `M_BlkSurface`、`M_BlkBuilding`、`M_PropGlow`。
- 不在编辑器里直接移动、删除、新增 Actor。关卡里的东西只通过第 5 节的数据和脚本产生。
- 不提交、不推送。不复刻品牌标识、店招文字、广告和大屏内容：招牌做成空白的发光面或色块，大屏做成均匀的发光面。（这一句 2026-11-28 起作废：用户决定现阶段可以用真实品牌，见 `Docs/VERTICAL_SLICE.md` 第 4 节。）
- 照片只作参考，不当贴图用。不使用来源不明的外部模型。

## 3. 地标名单与顺序

按这个顺序做，一个做到第 8 节的停止标准再做下一个。

| 顺序 | 实体 ID | 名称 | 资产 ID | 要点 |
| --- | --- | --- | --- | --- |
| 1 | `prop.wulin.eight-maidens-fountain` | 八少女雕塑与音乐喷泉 | `lm_wulin_fountain` | 地图原点，切片封面的中心。雕塑、基座、水池边沿、喷头布局 |
| 2 | `bld.wulin.zhejiang-exhibition-hall` | 浙江展览馆 | `lm_zhejiang_exhibition_hall` | 封面的背景。柱廊、中央和两翼的体量、屋顶轮廓 |
| 3 | `bld.wulin.hangzhou-tower-a`、`-b` | 杭州大厦 A 座、B 座 | `lm_hangzhou_tower_a`、`lm_hangzhou_tower_b` | 广场西侧的整面街景。裙房店面的大色块、A 座板楼、AB 之间的连廊 |
| 4 | `bld.wulin.zhejiang-culture-bldg`、`bld.wulin.ruihao-center-hotel`、`bld.wulin.hangzhou-theatre-ticket-office` | 杭州剧院一侧 | `lm_hangzhou_theatre` | 朝广场的大屋檐、宽台阶、背后的高楼 |
| 5 | `bld.wulin.guoda-city-plaza` | 国大城市广场 | `lm_guoda_city_plaza` | 圆角高塔、抱角的大屏、竖肋 |
| 6 | `bld.wulin.hangzhou-center` | 杭州中心 | `lm_hangzhou_center` | 双塔、香槟色竖肋的裙房、悬挑的盒子 |
| 7 | `bld.wulin.hangzhou-grand-hotel` | 杭州大酒店 | `lm_hangzhou_grand_hotel` | 板楼、西端的圆筒和顶上的圆盘 |
| 8 | `bld.wulin.zhejiang-grand-hotel` | 浙江大酒店 | `lm_zhejiang_grand_hotel` | 微弧的塔身、竖向条带、突出的端脊 |
| 9 | `bld.wulin.unnamed-013`（含 `-010`、`-014`） | 杭州恒隆广场北区 | `lm_hanglung_north` | 两座塔加裙房。没有参考页，自己调研，写一份 |
| 10 | `bld.wulin.kunhe-center`、`bld.wulin.hangzhou-tower-c` | 坤和中心与杭州大厦 C 座 | `lm_kunhe_center` | 环城北路北侧的天际线。没有参考页，自己调研 |

名单以外、但从广场上看得见的高楼（省科协大楼、电信大楼、出版集团大楼）不在这一轮。

一个地标包含几栋相连或不可分的楼时（剧院一侧、恒隆北区），做成一个资产。A 座和 B 座分成两个资产，连廊归 A 座。

## 4. 每个地标的工作循环

### 第一步：研究

读参考页，打开里面的每个链接。然后补充：

- **每个要对照的方向至少一张清晰的照片**：正面、两个斜侧、远景，以及一张夜景或蓝调时刻的。优先建成或改造之后的、近三年的。
- **能定尺寸的资料**：设计方或业主公布的平立面、总平面、层数、高度；没有图纸时用照片里已知尺寸的东西来量（车道宽 3.25 m、楼层数、人的身高）。
- **材质的近照**：每种主要材料至少一张能看清质感的照片（幕墙分格、石材拼缝、金属肋的截面、玻璃的反射程度）。

把要用来对照的照片下载到 `E:\HangzhouDeliveryData\refs\wulin\`，文件名用 `<资产 ID>_<方位>_<年份>.jpg`。

在 `Data/City/raw/research/wulin_landmark_models/<资产 ID>.md` 里写下你的建模依据：

- 用了哪些照片（链接、本地文件名、方向、年代）。
- **分段尺寸表**：每一段体量（裙房、塔身、顶部、雨棚、台阶……）的长宽高、在平面上的位置，以及每个数是怎么来的。与 `attributes.json` 里的高度不一致时写明你取哪个、为什么。
- **特征清单**：从参考页的清单出发，补到你认为够用为止。每条一句具体的话。
- **材质表**：每个部位是什么材料，颜色（十六进制，注明是白天、阴天还是晴天看到的），光泽程度，分格或拼缝的尺寸，夜里是否发光。
- 没查清的地方。

### 第二步：体量就位

先只做各段的大体量（十几个盒子的程度），导入、摆进关卡，从广场和街上的几个机位看：位置、朝向、高度、与相邻建筑和道路的关系对不对。塔楼在轮廓里的位置，现有数据有 10–15 m 的不确定度，这一步就是用来把它定准的。**这一步不过关不要往下做细节。**

### 第三步：登记机位并对准

给这个地标登记至少 4 个机位（第 7 节），每个对应一张参考照片，其中至少一个是夜景或蓝调时刻。用大体量和周围的道路、建筑把机位对准：地面线、路沿、相邻建筑的边线与照片重合后，机位才算定下来。之后不再动机位，只改模型。

### 第四步：造型

按特征清单做几何。原则见第 6.1 节。每做完一组特征就导入、截图、对照一次。

### 第五步：材质

按材质表给每个槽配材质（第 6 节）。晴天、阴雨、蓝调、雨夜四种天气下各看一遍。

### 第六步：对照和修改

出对照图，逐个机位、逐条清单检查。把差异写下来，改，再出图。**每个地标至少完整迭代三轮**（体量一轮、造型一轮、材质一轮是最低限度），每轮的对照图都要自己看过。停止标准见第 8 节。

### 第七步：记录

在该地标的 `.md` 末尾写"对照记录"：每轮发现了什么差异、改了什么；最后还剩哪些差异、为什么不再改。更新交回说明。

## 5. 摆进关卡：`landmarks.json`

文件在 `Data/City/normalized/wulin/landmarks.json`，严格 JSON：

```json
{
  "_comment": "地标模型的摆放。",
  "kinds": {
    "lm_zhejiang_exhibition_hall": {
      "asset": "Art/Source/landmarks/lm_zhejiang_exhibition_hall/asset.json",
      "replaces_buildings": ["bld.wulin.zhejiang-exhibition-hall"],
      "instances": [[-7.0, 165.0, 90.0]],
      "basis": "map",
      "evidence": "原点取轮廓外包矩形的中心，轴向与项目坐标一致。"
    },
    "lm_wulin_fountain": {
      "asset": "Art/Source/landmarks/lm_wulin_fountain/asset.json",
      "replaces_fountain_placeholder": true,
      "instances": [[0.0, 0.0, 90.0]]
    }
  }
}
```

- `replaces_buildings` 里的建筑不再生成方盒子体量。`replaces_fountain_placeholder` 去掉现在喷泉处的占位喷柱和石墩；水面仍由白模提供（水面在 z = −0.1，池的轮廓见下）。
- 每个实例是 `[x, y, 朝向]`，可以再加缩放和高度，一般不需要。

**建模坐标**：地标直接在项目坐标的方向上建模，Blender 的 +X 是东、+Y 是北、+Z 是上，单位米。原点取一个你选定的锚点（例如轮廓外包矩形的中心，落在 z = 0），把锚点的项目坐标写进 `asset.json` 的 `origin.notes` 和这里的实例。这样实例的朝向固定写 `90.0`，模型就落在正确的方向上。

**轮廓从哪里来**：`Data/City/build/wulin/local.json` 的 `layers.buildings` 里有每栋楼的轮廓 `xy`（项目本地坐标，米），`layers.areas` 里有水池和广场。先运行生成命令得到这个文件。把轮廓减去锚点坐标后导入 Blender 作为底图。轮廓来自地图，局部可能不准；与卫星图或总平面明显不符时以后者为准，在 `.md` 里写明。

**地面**：人行道和广场是 z = 0，车行道是 z = −0.15。地标的台阶、基座、雨棚柱落在 z = 0 上。地标需要的室外台阶、平台属于地标模型。被替换的建筑轮廓底下，地面仍然是一整片，不用你补。

改完 `landmarks.json` 后的流程：

```powershell
uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_blockout.py wulin
```

`replaces_buildings` 有变化时（某个地标第一次摆进去），白模网格要重建：按 `AGENTS.md` 的"重建片区白模"跑 Blender 的两条命令，再在编辑器里跑 `import_asset.py`（清单用 `Art/Source/blockout/blk_wulin/asset.json`）和 `setup_blockout_level.py`。之后每次只需要：

```python
import os, runpy
os.environ['HZD_ASSET_MANIFEST'] = 'Art/Source/landmarks/<asset_id>/asset.json'
str(runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/import_asset.py', run_name='__main__')['RESULT'])
```

```python
import runpy
str(runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/setup_street_props.py', run_name='__main__')['RESULT'])
```

`setup_street_props.py` 会把 `landmarks.json` 里的每个 `kind` 摆成一个实例，并给它设好碰撞（槽名含 `Glow`、`Leaf`、`Foliage`、`Soil` 的面没有碰撞，其余按网格本身碰撞）。导入之后再跑你的 `apply_landmark_materials.py`。

## 6. 造型与材质

### 6.1 几何

- 导出集合叫 `EXPORT_<asset_id>`，合并成一个网格对象，名字用 Unreal 资产名（`SM_LM_` 加帕斯卡命名）。所有变换已应用。
- `asset.json` 照 `Art/Source/street/prop_bus_shelter/asset.json` 的结构写：`kind` 写 `"landmark"`，`status` 写 `"wip"`，`export.file` 是 `Art/Exports/landmarks/<asset_id>/<asset_id>.fbx`，`ue.content_path` 是 `/Game/HZD/Assets/landmarks/<asset_id>`，`entity_ids` 列出它对应的实体。导出用 `Tools/blender/export_asset.py`（用法见 `AGENTS.md`）。
- 面数：每个地标 3 万到 20 万个三角形。喷泉和雕塑合计不超过 15 万。
- **什么用几何做**：凡是影响轮廓、会投下看得见的阴影、或者从斜侧看有明显进深的东西。柱廊的柱子、出挑的屋檐和雨棚、竖肋和遮阳片、退台、深凹的窗洞、阳台、转角的圆弧、顶部的设备围挡和天线、室外大台阶。
- **什么用材质做**：平面内的分格。平整幕墙上的窗框线、石材的拼缝、层间的细线。这些交给材质里的程序化图案（第 6.3 节），不要为它们切几何。
- 圆弧面的分段要够：国大的圆角、杭州大酒店的圆筒，从街上看不能有明显的折线。
- 法线：硬边和光滑组要对，平面上不要有渐变的假高光；圆弧面要平滑。
- 每个部位按材料分槽。一个地标最多 12 个槽。槽名用帕斯卡命名并带含义：`HallStoneWall`、`HallColumn`、`TowerGlass`、`TowerFin`、`PodiumShopfront`、`RoofPlant`。
- **雕塑**：八个人物要认得出各自的姿态和朝向、整体的环形布局和高低关系，手持物做出来。人物做成简化但比例正确的形体，每个 1500–4000 个三角形，不做面部细节和衣纹。基座、水池边沿、喷头的位置按照片做。喷水先用几何做成成组的水柱和弧线（单独的槽 `FountainJet`），以后 Claude 会换成粒子。

### 6.2 材质库

现在导入脚本只会给每个槽生成一个纯色材质，这不够表现材料。你来建立一套地标用的材质，写成可重跑的脚本 `Tools/unreal/build_landmark_materials.py`，产物放在 `/Game/HZD/Materials/Landmark/`。写法照 `build_weather_materials.py`（用 `MaterialEditingLibrary` 建节点，复杂逻辑写在 Custom 节点里），并且**必须接同一个 `MPC_Weather`**：

- `Wetness`（0–1）：湿的时候朝上的面和接近地面的墙脚变暗、变亮滑。
- `NightLights`（0 到约 1.5）：夜间亮灯的强度。白天是 0。

至少做这几个母材质，每个都通过材质实例的参数来用：

| 母材质 | 用在哪 | 需要的参数 |
| --- | --- | --- |
| `M_LmSolid` | 石材、混凝土、涂料、金属板、屋面 | 底色、粗糙度、金属度；程序化拼缝（两个方向的间距、缝宽、缝的加深程度，可关）；大尺度的轻微明度变化（让大墙面不是死平的一块色）；湿润响应 |
| `M_LmGlass` | 幕墙和大面积玻璃。不透明，靠低粗糙度和反射表现 | 玻璃色、粗糙度；窗框线（横竖间距、线宽、线色）；层间不透明带（位置、高度、颜色）；夜间随机亮起的房间（每格独立、亮灯比例、灯色、亮度，由 `NightLights` 驱动）；相邻玻璃板之间轻微的反射角度差（幕墙看起来不是一面镜子） |
| `M_LmMetal` | 竖肋、格栅、金属包边、雕塑 | 底色、粗糙度、金属度、各向异性或拉丝方向（可选） |
| `M_LmShopfront` | 裙房底层的店面 | 玻璃和框的比例、室内的暖色亮度（白天弱、夜里强）、店招带的位置和颜色 |
| `M_LmWater` | 需要时用于喷泉水柱以外的水面附件 | 可以不做，现有水面由白模提供 |

发光的招牌、大屏、轮廓灯不需要新材质：把它们做成独立的槽，槽名以 `Glow` 结尾，摆放脚本会自动给它们配夜间发光的材质，颜色取清单里该槽的 `rgba`。默认亮度约 1000 尼特、只在夜里亮；大屏这类白天也亮、或者亮度要不同的，在交回说明里列出槽名和要求。

材质里的图案用程序化方法（数学函数、世界坐标或 UV）或引擎自带的噪声贴图。不使用照片贴图。

需要 UV 的图案（按楼层和开间排的窗格）要求模型有合理的 UV：每个立面展成矩形，U 沿水平、V 沿竖直，**1 个 UV 单位对应 1 米**，这样材质参数可以直接填实际尺寸。

### 6.3 把材质配到槽上

`asset.json` 的每个 `material_slots` 条目除了现有字段，再写一个 `look`：

```json
{
  "slot": 2,
  "name": "TowerGlass",
  "ue_material": "/Game/HZD/Assets/landmarks/lm_guoda_city_plaza/TowerGlass",
  "rgba": [0.18, 0.26, 0.32, 1.0],
  "look": {
    "parent": "M_LmGlass",
    "params": {"GlassColor": [0.18, 0.26, 0.32], "Roughness": 0.12, "MullionSpacingU": 1.5, "MullionSpacingV": 4.2, "LitShare": 0.25},
    "evidence": "gmp 近照：竖向细肋约 1.5 m 一道，几层一组的水平深带。"
  }
}
```

`Tools/unreal/apply_landmark_materials.py`（你写）读清单：对每个带 `look` 的槽，在 `ue_material` 的路径上创建或更新一个以 `look.parent` 为母材质的材质实例，填参数，赋给网格的对应槽，保存。重新导入模型后再跑一次它。两个脚本都要能反复运行且结果一致，开头写清用法。

**每个参数值都要有依据**：颜色从照片取并换算成线性值，分格尺寸从照片或图纸量。`evidence` 里写一句来源。不留默认值凑数。

### 6.4 颜色和画面

- 颜色以现实为准，不做风格化。同一种材料在晴天和阴天的照片里颜色不同，取阴天或背阴面的照片作底色，再到游戏的晴天预设下看它受光后是否接近晴天的照片。
- 大面积的墙不能是一块没有变化的纯色：用拼缝、轻微的明度变化、几何上的进深让它有尺度感。
- 玻璃幕墙是这一带天际线的主体。检查它在晴天是否反射天空、在蓝调时刻是否显出亮灯的房间、在雨夜是否不至于全黑。
- 夜里什么地方亮，按参考页"夜景"一节和夜景照片做。亮灯的窗、店面、招牌、轮廓灯分开控制。

## 7. 对照机位和对照图

机位登记在 `Data/City/views/wulin/landmarks.json`（你新建，格式照同目录的 `views.json`）：

```json
{
  "views": [
    {
      "id": "wulin.exhibition-hall.from-plaza-south",
      "subject": "bld.wulin.zhejiang-exhibition-hall",
      "xyz": [2.0, -60.0, 1.6],
      "heading_deg": 0.0,
      "pitch_deg": 4.0,
      "fov_deg": 58.0,
      "weather": "clear_afternoon",
      "reference": {"url": "https://…", "file": "refs/wulin/lm_zhejiang_exhibition_hall_south_2023.jpg", "taken": "2023"},
      "notes": "机位按照片里喷泉水池边沿和展览馆两端的位置反推。"
    }
  ]
}
```

- `xyz` 是相机在项目本地坐标里的位置（米），`heading_deg` 是罗盘朝向，`pitch_deg` 向上为正，`fov_deg` 是水平视场角。`weather` 记下这个机位应该在哪套天气预设下看（脚本不读它，供你和 Claude 对照时用）。
- **反推机位的办法**：先在平面图上根据照片里能认出的两三个物体的遮挡和夹角估出位置；再用视场角让两个已知点在画面里的水平距离与照片一致；最后微调高度和俯仰让地平线重合。航拍和高楼上拍的照片，高度按周围建筑估。记下你是按什么定的。
- 每个地标至少 4 个机位：一个从广场或最常见的街道视角，两个斜侧，一个夜景或蓝调。封面机位"从广场南侧看喷泉、雕塑和展览馆"是 `views.json` 里已有的 `wulin.plaza.from-south`，喷泉和展览馆两个地标都要过它；给它配一张参考照片时在你的文件里另登记一个 ID，不改 `views.json`。
- 切换天气（编辑器里）：

```python
import os, runpy
os.environ['HZD_WEATHER'] = 'twilight'
str(runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/setup_weather.py', run_name='__main__')['RESULT'])
```

预设有 `clear_afternoon`、`golden_hour`、`twilight`、`overcast_rain`、`rain_night`。只切换，不改预设的内容。每次工作结束时换回 `clear_afternoon`。

- 截图（编辑器窗口必须可见、在前台；一次调用最多三四个机位）：

```python
import runpy
tool = runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/capture_views.py')
str(await tool['main'](call_tool, ids=['wulin.exhibition-hall.from-plaza-south']))
```

切换天气后的第一次截图，把 `warm_up` 调到 60（`tool['main'](call_tool, ids=[…], warm_up=60)`），否则天空光还停在上一套天气。

- 出对照图（左边照片、右边游戏画面，已按视场角和照片长宽比裁好）：

```powershell
uv run --with pillow python Tools/make_comparison.py wulin wulin.exhibition-hall.from-plaza-south
```

结果在 `Game/Saved/Views/<id>_compare.png`。**每一张都要打开看**，逐条对照特征清单和材质表，不要只确认脚本跑通。

## 8. 什么时候算做完一个地标

- 每个机位的对照图里，建筑的轮廓线与照片重合到肉眼看不出明显错位：各段的高度、宽度、退进、顶部收头。
- 特征清单上的每一条都能在至少一张对照图里指出来。
- 材质表上的每种材料，在对照图里与照片里对应部位的明暗关系、冷暖、光泽程度一致；把对照图缩小到邮票大小，左右两边的色块分布相近。
- 夜景或蓝调的机位里，亮的地方和暗的地方与照片一致。
- 从骑行高度绕着它走一圈（在建筑四周各放一个临时机位截图看），没有破面、闪烁的重叠面、悬空的构件、插进地面或邻楼的部分，底层与人行道的交接是干净的。
- 至少迭代过三轮，对照记录写了。
- 再改下去只是在加清单以外的东西。

做不到的条目不要硬凑：写进对照记录和交回说明，说明卡在哪里（没有照片、白模的道路位置与实景不符、材质库缺某种效果）。

## 9. 与别人的分工

- **街道细节是你在第一阶段做的**：植被、天桥、地铁口、地下通道口、街道设施和它们的摆放。地铁 A 口的门头贴在杭州中心的裙房上，杭州大厦天桥接在 B 座和 C 座上，百大天桥接在国大上：这些连接处按照片把建筑一侧的接口（门洞、连廊口）做出来，由你自己对齐两边，并用对照机位确认。
- **Claude** 负责道路和地面、建筑体量数据、天气、整合和最终质量。你需要他改的东西写进交回说明。

## 10. 交回说明

维护一份 `Data/City/raw/research/wulin_landmark_models/HANDBACK.md`，每做完一个地标更新一次：

1. **做完的地标**：资产 ID、三角形数、槽数、机位 ID、最终对照图的文件名。
2. **每个地标的自评**：对照图里还看得出的差异，按轮廓、特征、材质、夜景四项各写一两句。
3. **没做或没做完的**，和原因。
4. **给 Claude 的请求**：数据里需要改的高度或轮廓（给出依据）、白模的道路或地面与实景不符之处、需要特别亮度或白天也亮的 `Glow` 槽、材质或脚本上需要 Claude 支持的功能。
5. **材质库的现状**：有哪些母材质和参数，哪些效果想做而没做成。
6. **工作状态**：有没有未保存的东西、最后一次导入和摆放是否成功、关卡当前的天气预设。

## 11. 操作上的注意

- Unreal MCP 的一次调用大约一分钟超时。导入、摆放、配材质、截图分开调用。
- 截图要求编辑器窗口可见、在前台，被挡住或最小化时会报错，请用户把它切到前面。
- 不要在试玩（PIE）运行时跑导入和摆放脚本。
- 脚本自己会保存它改的东西。每个地标结束时确认没有未保存的包。
- `Game/Saved/`、`Data/City/build/`、`Art/Exports/` 不进仓库。
- 会重复做的操作写成 `Tools/` 下的脚本再执行；MCP 的交互调用用于观察和调试。
- 遇到已有脚本报错，先读错误信息和脚本开头的说明。确认是脚本的缺陷时绕开它继续做别的，并写进交回说明。

## 12. 完成标准

- 名单上的十项都有结论：达到第 8 节的标准，或者写明差在哪里、为什么。
- 每个地标有 `.blend`、`asset.json`（含每个槽的 `look` 和依据）、建模依据和对照记录、至少 4 个带参考照片的机位。
- `build_landmark_materials.py` 和 `apply_landmark_materials.py` 能从头重跑；生成命令、导入、摆放从头跑一遍没有报错。
- 封面机位在晴天和蓝调两套天气下各有一张你认为可以拿出去给人看的对照图。
- 交回说明是最新的，关卡停在 `clear_afternoon`。
