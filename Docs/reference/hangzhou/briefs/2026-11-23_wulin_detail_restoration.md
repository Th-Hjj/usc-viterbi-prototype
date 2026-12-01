# 任务说明：武林切片的街道细节还原（交给 Codex 自主执行，第一阶段）

发出方：Claude（技术负责人）。日期：2026-11-23。

这是两阶段长期任务的第一阶段。你（Codex，之前几轮的调研、核查和建模都是你做的）做完这份，接着做第二阶段 `Docs/briefs/2026-11-23_wulin_landmarks_modelling.md`，中间不用等人。你要自己完成从调研到摆进游戏、再对着照片改到像为止的整个循环，中途不需要回到 Claude 这边。Claude 只在最后做整合和质量把关。

开始前先读：

- `Docs/CONVENTIONS.md` 全文。重点是第 2 节（坐标和朝向）、第 3 节（ID）、第 5 节（资产清单）、第 10 节（协作）、第 11 节（先找参照）。
- `Docs/VERTICAL_SLICE.md` 第 1、2 节。
- 你自己前三轮的成果：`Data/City/raw/research/wulin_2026-11/`、`wulin_landmarks/street_character.md`、`wulin_verify/` 和 `Data/City/normalized/wulin/proposed.json`。这一轮从它们出发，尤其是 `furniture.md` 的 F2、F12、F13 和 `roads.md` 的 R8、R9。
- `Docs/briefs/2026-11-23_street_furniture_kit.md`：现有 13 件街道设施当时的建模规则，这一轮沿用。

## 1. 目标

把武林广场周边 680 m 见方的切片做成一个**有细节、经得起骑着车慢慢看**的地方。地标性建筑留到第二阶段（见第 9 节）。这一阶段做地标以外、街面上看得见的一切：

- **植被**：行道树的不同树种和同一树种的不同形态，灌木和绿篱，花坛和花境，草地，树池和抬高的种植池。
- **构筑物**：两座人行天桥，地铁出入口，地下通道口和下沉庭院口，地下车库坡道口。
- **街道设施**：`furniture.md` 的 F12 清单里现在完全没有的东西，以及现有 13 件里与实景不符的。
- **摆放**：以上所有东西，加上现有设施，放到它们在现实里的位置上。

风格延续现在的做法：**先保证轮廓、比例、主色和标志性特征，造型适当简化。** 标准是骑车经过时认得出"这就是那里"，而不是近看每个螺栓都对。

切片阶段的目标是**还原**。现在路边的树、灯、座椅是按规则沿路摆的，那是给以后扩大地图用的办法。在切片里，凡是你核实过实景的地方，都用你写的真实位置替换掉规则摆的东西。

## 2. 你的权限与边界

**你是这项任务期间 Unreal 和 Blender 的写入者。** 开始前向用户确认这一点，并确认此刻 Claude 或你的另一个会话没有在用同一个编辑器。Unreal MCP 一次只能服务一个会话；同一个 `.blend` 也一样。

可以新增和修改：

| 位置 | 用途 |
| --- | --- |
| `Art/Source/vegetation/<asset_id>/`、`Art/Source/structures/<asset_id>/`、`Art/Source/street/<asset_id>/` | 你做的模型和清单 |
| `Tools/blender/` 下**新增**的脚本 | 你的建模脚本，文件名自取，不改已有脚本 |
| `Data/City/normalized/wulin/placements.json` | 摆放数据，第 5 节 |
| `Data/City/normalized/wulin/proposed.json` 的 `building_overrides`、`ground` | 第 5.4 节 |
| `Data/City/views/wulin/details.json` | 对照机位，第 6 节 |
| `Data/City/raw/research/wulin_details/` | 调研记录、特征清单、对照记录、交回说明 |
| `E:\HangzhouDeliveryData\refs\wulin\` | 参考照片本体。**这是仓库外的目录，照片只放这里** |
| Unreal 里 `/Game/HZD/Assets/vegetation/`、`/structures/`、`/street/` | 导入脚本生成的资产 |

不要碰：

- `Tools/` 下已有的脚本、`Game/Source/`、`Game/Config/`。发现它们有问题或缺功能，写进交回说明，不要自己改。
- `Data/City/normalized/wulin/landmarks.json`、`Data/City/views/wulin/landmarks.json`、`Art/Source/landmarks/`：第二阶段才用。
- `attributes.json`：道路断面和建筑体量这一轮不归你。发现错误写进交回说明。
- 关卡里带 `HZD.Blockout`、`HZD.Weather` 标签的 Actor，以及天气、材质参数集。
- 不在编辑器里用鼠标或脚本直接移动、删除、新增 Actor。关卡里的东西只通过第 5 节的数据和脚本产生，这样任何人重跑都得到同样的结果。
- 不提交、不推送。不复刻品牌标识、广告内容和可辨认的文字：站牌、广告框、导视牌的版面留空白或用色块。（这一句 2026-11-28 起作废：用户决定现阶段可以用真实品牌，见 `Docs/VERTICAL_SLICE.md` 第 4 节。）

## 3. 现在是什么样

关卡是 `/Game/HZD/Maps/L_Wulin_Blockout`。先在仓库根运行下面的命令，再看 `Data/City/build/wulin/blockout_plan.png`：

```powershell
uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_blockout.py wulin
```

- 地面、路沿、标线、建筑体量是一个由数据生成的网格（`blk_wulin`），不归你改。
- 路边的东西是 12 类按规则摆的实例，每类一个 `AHZDPropField`（标签 `HZD.Props`）：`trees_a`、`trees_b`、`tree_pits`、`street_lights`、`plaza_lamps`、`bus_shelters`、`bus_stop_signs`、`bins`、`signals`、`bollards`、`flower_boxes`、`benches`。位置在 `Data/City/build/wulin/blockout.json` 的 `props` 里。
- 树只有悬铃木两种树形。没有灌木、花坛、草地的任何模型。除了规则铺出来的人行道和广场，其余空地是一种统一的浅绿色地面。
- 天桥、地铁口、通道口、车库坡道都没有。地铁 B、E 口现在是两个 4 m 高的方盒子（`bld.wulin.unnamed-008`、`-009`）。
- 护栏模型已有（`prop_guardrail`），没有摆。

**坐标**：项目本地坐标，原点是喷泉中心，x 向东、y 向北、z 向上，单位米。人行道和广场地面是 z = 0，车行道和非机动车道是 z = −0.15。朝向用罗盘角，0 是北、90 是东，指模型本地 +X 朝向哪里。经纬度换算用 `Tools/city/to_local.py`，它只接受 WGS-84。

## 4. 工作循环

每一项（一个树种、一座天桥、一类设施）都走完这六步再做下一项。不要先把所有模型做完再统一摆放：早摆进去才能早发现尺度和位置的问题。

### 第一步：研究

找这件东西**在这个地方**的照片，不是同类东西的通用图。每项至少 4 张、覆盖不同方向；构筑物还要有能看清与地面、与相邻建筑怎么接的照片。优先近三年的，这一带 2018、2023 年改造过。

把要用来对照的照片下载到 `E:\HangzhouDeliveryData\refs\wulin\`，文件名用 `<对象>_<方位或内容>_<年份>.jpg`。照片只作参考，不进仓库，不直接当贴图用。

### 第二步：分析

在 `Data/City/raw/research/wulin_details/<对象>.md` 里写一份特征清单，写法沿用 `wulin_landmarks/` 里的地标参考页：

- 参考链接、拍摄方向、年代、本地文件名。
- 尺寸：能量的量出来（数砖、比人、比车、比已知宽度的车道），写明量法；量不出的写估计和依据。
- 标志性特征 5–10 条，每条一句具体的话，按"去掉它就认不出来"排序。
- 主色（十六进制，注明是白天看到的颜色）和各部分的材质感。
- 夜里什么地方亮。
- 它在哪里：位置、朝向、数量、间距，以及是怎么确定的。
- 可以省略的，和没查清的。

建模只对这份清单负责：清单上的要准，清单外的可以省。

### 第三步：建模

规则见第 7 节。用可以重跑的脚本生成模型（仿照 `Tools/blender/make_street_furniture.py` 的做法，无界面运行），或者用 Blender MCP 交互建模后保存。无论哪种，`.blend` 和 `asset.json` 是交付物。导出：

```powershell
$Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe"
& $Blender --background --python Tools/blender/export_asset.py -- --manifest Art/Source/<分组>/<asset_id>/asset.json
```

### 第四步：导入和摆放

在已打开关卡的编辑器里通过 MCP 的 `execute_python` 导入：

```python
import os, runpy
os.environ['HZD_ASSET_MANIFEST'] = 'Art/Source/<分组>/<asset_id>/asset.json'
str(runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/import_asset.py', run_name='__main__')['RESULT'])
```

然后把位置写进 `placements.json`（第 5 节），重新生成数据，再摆进关卡：

```powershell
uv run --with pyproj --with shapely --with mapbox-earcut --with matplotlib python Tools/city/build_blockout.py wulin
```

```python
import runpy
str(runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/setup_street_props.py', run_name='__main__')['RESULT'])
```

以后只改了模型、没改位置时，重新导出、导入就行，实例会跟着更新。

### 第五步：对照

给这件东西登记至少 2 个机位（构筑物至少 3 个），每个机位对应一张参考照片，截图并出左右对照图（第 6 节）。**先把机位调准，再评价模型**：地面线、远处建筑的轮廓线对不上时，是机位的问题，不是模型的问题。

### 第六步：优化

对着对照图逐条过特征清单，把差异写下来再改，改完重新导出、导入、截图。至少迭代两轮。停下来的标准是：

- 清单上的每一条都在对照图里看得出来。
- 轮廓和比例与照片的偏差肉眼看不出明显错位；主色放在一起不突兀。
- 它与地面、路沿、相邻物体的关系正确，没有悬空、插入地面、挡在路中间。
- 再改下去只是在加清单以外的细节。

把每轮改了什么、最后还差什么，记在该对象的 `.md` 末尾的"对照记录"一节。最终的对照图路径也写进去（图本身在 `Game/Saved/Views/`，不进仓库）。

## 5. 摆放数据：`placements.json`

文件在 `Data/City/normalized/wulin/placements.json`，严格 JSON。生成器读它，摆放脚本照做。

```json
{
  "_comment": "按实景核实后的摆放。",
  "kinds": {
    "veg_ginkgo_a": {
      "asset": "Art/Source/vegetation/veg_ginkgo_a/asset.json",
      "basis": "photo",
      "evidence": "杭州大厦天桥南端两侧各 3 株，位置按 2025 年卫星图树冠中心量取。",
      "instances": [
        [-168.0, 196.5, 40.0, 1.05],
        [-176.5, 196.0, 310.0, 0.92]
      ]
    },
    "benches": {
      "basis": "photo",
      "evidence": "广场西侧休憩区的条凳。",
      "instances": [[-48.0, 12.0, 90.0]]
    }
  },
  "suppress": [
    {
      "kinds": ["trees_a", "trees_b", "tree_pits", "benches", "plaza_lamps"],
      "polygon_xy": [[-90, -85], [95, -85], [95, 130], [-90, 130]],
      "reason": "广场内部已按实景逐个摆放。"
    }
  ],
  "ground": [
    {"surface": "lawn", "polygon_xy": [[-60, 20], [-30, 20], [-30, 55], [-60, 55]], "basis": "map", "evidence": "…"}
  ]
}
```

### 5.1 `kinds`

- 键名是这一类东西的名字，用小写蛇形。**新的东西**必须带 `asset`（清单路径）。键名与上面 12 个规则类别同名时不写 `asset`，表示用现有模型再加几个实例。
- 每个实例是 `[x, y, 朝向]`、`[x, y, 朝向, 缩放]` 或 `[x, y, 朝向, 缩放, z]`。`z` 是模型原点高出人行道地面多少米，不写是 0。立在车行道或非机动车道上的东西写 `-0.15`。
- 同一种树要有大小和朝向的变化：缩放在 0.85–1.15 之间取，朝向随意，但都写成固定的数，不用随机函数。
- 独一份的构筑物也是一个 `kind`，只有一个实例。它的模型按第 7.5 节的办法定原点和朝向。
- 每个 `kind` 写 `basis`（`photo`、`map` 或 `inferred`）和 `evidence`，说明位置是怎么来的。

### 5.2 `suppress`

在一个多边形里清掉规则摆的东西。`kinds` 列出要清的规则类别，或者写 `"all"`。清树时把 `tree_pits` 一起列上。只清你已经核实并重新摆过的地方；没核实的地方保留规则摆的，不要留成空地。

### 5.3 `ground`

改地面：`"paving"` 把一块地变成硬铺（地图没画成广场的商业前场等），`"lawn"` 和 `"bed"` 把一块地变成土面（即使地图把它画进了广场或人行道），草地和花坛的植物由你的模型摆在上面。改地面后要重新生成并导入白模网格，步骤见 `AGENTS.md` 的"重建片区白模"，最后一步在编辑器里跑 `import_asset.py`（清单用 `Art/Source/blockout/blk_wulin/asset.json`）和 `setup_blockout_level.py`，然后重跑 `setup_street_props.py`。地面改动攒成几批做，不要每改一块就重建一次。

现在的土面只有一种外观。草地、花坛土、树下覆盖物的区别先靠你摆在上面的模型来表现（例如一块 2 × 2 m 的草皮模型成片铺开、花境做成整条的模型）。如果你认为必须有不同的地面材质，写进交回说明。

### 5.4 去掉占位的方盒子

地铁 B、E 口换成你的模型后，在 `proposed.json` 的 `building_overrides` 里给 `bld.wulin.unnamed-008`、`-009` 各加一条 `{"id": "…", "action": "exclude_from_surface", "basis": "…", "evidence": "…"}`，它们的方盒子就不再生成（同样需要重建白模网格）。

### 5.5 检查摆放

每次改完 `placements.json` 先跑生成命令：格式错、清单路径不存在都会直接报错。然后看 `blockout_plan.png`，你新增的类别以紫色叉号画在图上。命令输出里的 `props_suppressed` 是各类别被清掉的数量。

## 6. 对照机位和对照图

机位登记在 `Data/City/views/wulin/details.json`（你新建，格式照同目录的 `views.json`）：

```json
{
  "views": [
    {
      "id": "wulin.metro-e.from-south",
      "subject": "ent.wulin.wulin-square-station.e",
      "xyz": [128.0, 22.0, 1.6],
      "heading_deg": 5.0,
      "pitch_deg": 3.0,
      "fov_deg": 62.0,
      "reference": {
        "url": "https://commons.wikimedia.org/wiki/File:Exit_E_of_Wulin_Square_Station,_202402.jpg",
        "file": "refs/wulin/metro-e_from-south_2024.jpg",
        "taken": "2024-02"
      },
      "notes": "机位按照片里展览东路路沿和电信大楼的位置反推。"
    }
  ]
}
```

- `xyz` 是相机位置，人眼高度约 1.6，骑行视线约 1.4。`fov_deg` 是水平视场角：手机主摄约 65–75，普通新闻照片 40–60，长焦更小。
- 截图（编辑器里，窗口必须可见且在前台；一次调用最多截三四个机位，否则会超时）：

```python
import runpy
tool = runpy.run_path(r'E:/HangzhouDelivery/Tools/unreal/capture_views.py')
str(await tool['main'](call_tool, ids=['wulin.metro-e.from-south']))
```

- 出对照图（左边照片、右边游戏画面，已按视场角和照片的长宽比裁好）：

```powershell
uv run --with pillow python Tools/make_comparison.py wulin wulin.metro-e.from-south
```

- 结果在 `Game/Saved/Views/<id>_compare.png`。用看图的方式逐张检查，不要只看脚本有没有报错。
- 光照：对照轮廓和颜色时用晴天预设（`HZD_WEATHER=clear_afternoon` 跑 `setup_weather.py`）；检查夜间发光时换 `twilight` 或 `rain_night`，看完换回 `clear_afternoon`。不要改预设本身。

## 7. 建模规则

### 7.1 通用

- 单位米，Unit Scale 1.0，所有变换已应用。原点在物件与地面接触面的中心，底面在 Z = 0；树的原点在树干中心。本地 +X 是正面。
- 导出用的集合叫 `EXPORT_<asset_id>`，里面合并成一个网格对象，名字用 Unreal 资产名。
- 资产 ID 前缀：`veg_`（植被）、`str_`（独一份的构筑物）、`prop_`（可重复的街道设施）。Unreal 资产名是 `SM_` 加帕斯卡命名，例如 `SM_Veg_GinkgoA`、`SM_Str_BaidaFootbridge`。
- `asset.json` 照 `Art/Source/street/prop_bus_shelter/asset.json` 的结构写。`ue.content_path` 是 `/Game/HZD/Assets/<分组>/<asset_id>`，`export.file` 是 `Art/Exports/<分组>/<asset_id>/<asset_id>.fbx`。`provenance` 每条参考一个条目，写清从中取了什么。
- 另加一个字段 `placement_notes`：用一两句话写这类东西在现实里通常出现在什么位置、按什么规律排布（例如"种在机非分隔带中线上，间距约 6 m，路口前 15 m 起不种"）。Claude 以后扩大地图时要靠它写摆放规则，所以要写你实际观察到的规律，不写想当然的。

### 7.2 材质

- 只用纯色材质，不贴图。每件不超过 6 个槽，槽名用帕斯卡命名并带含义，例如 `GinkgoLeaf`、`BridgeDeck`、`BridgeGlass`。`rgba` 写线性颜色，从参考照片的白天颜色换算，不凭印象。
- 会发光的面单独一个槽，槽名以 `Glow` 结尾，夜里会自动亮起（默认约 1000 尼特）。需要别的亮度时写进交回说明。
- 碰撞由脚本按槽名决定：槽名里含 `Foliage`、`Leaf`、`Glow`、`Soil` 的面没有碰撞，其余都有。所以树冠、灌木的叶子、草、花要用带 `Leaf` 或 `Foliage` 的槽名，否则骑车会被树冠挡住；树干、石头边框、栏杆、台阶用别的槽名，让它们能挡车、能踩上去。
- 玻璃用一个偏冷的深色纯色槽表现，不做透明。

### 7.3 植被

- 树冠、灌木用有体积的块面，不用单片贴图叶子。风格与现有的 `prop_tree_plane_a` 一致。
- **每个树种至少两个形态**（大小、分枝、冠形明显不同），资产 ID 用 `_a`、`_b` 结尾。同一排里混用。
- 先做这一带确实有的。按你已查到的：悬铃木（体育场路、延安路，已有两个形态，可按实景返修）、银杏（环城北路、杭州中心南侧）、榉树（杭州中心前场）、黄山栾树和桂花、紫薇（延安路分隔带，2013 年资料，需核对现状）、红叶石楠（延安路口低绿篱）。其余树种、广场上的花木和时花，由你继续查。每个树种的 `.md` 里要有至少一张能确认"这条路上就是这种树"的照片或官方说明。
- 树的轮廓特征要对：银杏瘦高、分枝斜上、秋天金黄（做夏天的绿色，另记秋色的色值备用）；榉树呈倒伞形；桂花是低矮浓密的球形；悬铃木干粗冠阔、树皮斑驳。
- 灌木和绿篱：修剪成型的做成规整的块，自然生长的做成不规则的团。绿篱做成可以首尾相接的一段（沿本地 +Y 延伸，长 2 m）。
- 花坛、花境：做成整块的模型，边框、土面、花丛分槽。时令花的颜色按照片取。
- 草地：做一块可平铺的草皮（例如 4 × 4 m，边缘略不规则，高 3–6 cm），成片铺开。
- 面数：乔木每件不超过 8000 个三角形，灌木和花坛不超过 2000，草皮不超过 300。

### 7.4 街道设施

沿用街道设施任务书的规则，每件 300–4000 个三角形。优先做 `furniture.md` F12 里排在前面的。现有 13 件里，凡是你有照片证明与实景不符的（例如路灯是双臂的、信号灯不是悬臂式），可以直接返修原资产并在其 `asset.json` 的 `provenance` 里补依据。

### 7.5 构筑物

- 天桥、地铁口、通道口、坡道口各做成一个模型，原点放在一个容易对位的点上（例如天桥取桥面中线与道路中心线的交点落到地面的那一点），本地 +X 朝一个明确的方向（例如沿桥面走向），在 `asset.json` 的 `origin.notes` 里写清楚。摆放时只需要一个坐标和一个朝向。
- 面数：每座不超过 30000 个三角形。
- **桥墩、楼梯、扶梯的落点要落在现有的人行道或分隔带上**，不能落在车道里。落点对不上时，先核对你的位置和尺寸；确认是白模的断面与现实不符，写进交回说明，不要为了迁就白模改桥的形状。
- 天桥的桥面要能骑上去或走上去的话需要坡道或楼梯的碰撞；这一轮不要求，桥面和楼梯做出外形即可。
- **往地下去的口**（地铁梯口、地下通道口、车库坡道）：现在的地面是一整片，不能挖洞。做法是把地面以上的部分做全（顶棚、护墙、栏杆、标志柱），洞口处在地面上放一块深色的面表示向下的开口，楼梯做前几级可见的部分。需要真的下沉的地方（东南角的下沉庭院、车库坡道）列进交回说明，写明范围和深度，由 Claude 在地面生成里处理。
- 地铁 A 口并在杭州中心的裙房里，杭州中心是地标，暂缓；这一轮只做门头、标志柱和直梯门，贴着现有的裙房体量放。
- 独一份的构筑物如果对应一个实体，在 `asset.json` 的 `entity_ids` 里写它的 ID。地铁口用现有的 `ent.wulin.wulin-square-station.*`。天桥还没有 ID，按约定提议为 `brg.wulin.baida-footbridge` 和 `brg.wulin.hangzhou-tower-footbridge`，登记由 Claude 做。

## 8. 范围和顺序

按下面的顺序做。每完成一批，更新一次交回说明，然后继续下一批，不必等人确认。

| 批次 | 内容 | 说明 |
| --- | --- | --- |
| 1 | 广场内部的植被和摆放 | 喷泉四周和东西两翼的草地、花境、树丛；三条东西向园路和南北中轴保持通畅。这是切片的封面，最先做。做完后清掉广场范围内规则摆的树、座椅、庭院灯，换成实景位置 |
| 2 | 两座天桥 | 百大天桥（跨延安路，含 2025 年向西的 L 形延伸段）和杭州大厦天桥（跨环城北路，封闭式连廊带扶梯）。骑车从桥下过时最显眼 |
| 3 | 地铁 B、E 口和 A 口门头 | 玻璃梯棚、低护墙、标志柱 |
| 4 | 各条主干道的行道树 | 逐条路换成核实过的树种、位置和间距，清掉该路段规则摆的树 |
| 5 | 分隔带和路口的灌木、绿篱 | 延安路、体育场路、环城北路主辅绿岛、中山北路中央分隔带 |
| 6 | 地下通道口、下沉庭院口、车库坡道口 | 地面以上的部分 |
| 7 | F12 里其余的设施 | 导视牌、路名牌、非机动车停放区、照树灯等 |
| 8 | 现有设施的核对与返修 | 路灯、信号灯、候车亭、挡车柱、果壳箱、护栏的样式和位置。上一轮查不到的，这一轮再试一次；仍查不到的保持规则摆放并在交回说明里列出 |
| 9 | 商业前场和建筑之间的地面 | 哪些是硬铺、哪些是绿地，用 `ground` 改过来，再补上面的植被 |

## 9. 与别人的分工

- **第二阶段也是你做**：地标性建筑（浙江展览馆、杭州大厦、杭州剧院、杭州中心、国大、两座酒店、八少女喷泉雕塑）的模型会替换掉现在的方盒子体量。这一阶段的东西先贴着现有体量放，把天桥、地铁 A 口这些要接到地标上的位置和接口尺寸记进交回说明，第二阶段做地标时由你自己对齐。
- **Claude** 负责道路和地面的生成、建筑体量、天气、整合和最终质量，以及以后把你的摆放规律写成程序化规则。你需要他改的东西，写进交回说明的"给 Claude 的请求"。

## 10. 交回说明

维护一份 `Data/City/raw/research/wulin_details/HANDBACK.md`，每批结束时更新，内容：

1. **做完的**：资产 ID、对应的特征清单文件、摆了多少个、最终对照图的机位 ID。
2. **每件的自评**：对照图里还看得出的差异，一两句话。
3. **没做或没做完的**，和原因。
4. **给 Claude 的请求**：需要挖下去的地面范围和深度、需要不同材质的地面、白模断面与实景不符的地方（给出位置和依据）、脚本缺的功能、需要登记的新实体 ID。
5. **需要有人去现场看一眼的问题**。越少越好，问题要具体到"在哪里、看什么"。
6. **工作状态**：有没有未保存的东西、最后一次生成和摆放是否成功、关卡当前的天气预设。

## 11. 操作上的注意

- Unreal MCP 的一次调用大约一分钟超时。导入、摆放、截图分开调用；一次不要截太多机位。
- 截图要求编辑器窗口可见、在前台。窗口被挡住或最小化时会报错，请用户把它切到前面。
- 不要在试玩（PIE）运行时跑摆放脚本。跑之前确认没有在试玩。
- 脚本自己会保存它改的东西。每批结束时确认没有未保存的包；有的话查清是什么，是你这一批产生的就保存，不是就写进交回说明。
- 改了地面（`ground`、`building_overrides`）就要重建白模网格；只改了摆放不用。
- `Game/Saved/` 和 `Data/City/build/`、`Art/Exports/` 不进仓库，是每次重新生成的。
- 遇到脚本报错先读错误信息和脚本开头的说明。确认是脚本的缺陷而不是你的输入有误时，绕开它继续做别的项，并写进交回说明。

## 12. 完成标准

- 九个批次都有结论：做完，或者写明为什么没做。
- 每件资产都有特征清单、`asset.json`、至少两个带参考照片的对照机位和对照记录。
- 广场、四条主干道沿线和两条展览路上，规则摆的树都已经被核实过的摆放替换；别处保留规则摆放。
- 生成命令和摆放脚本从头跑一遍没有报错，`blockout_plan.png` 上你的东西位置合理。
- 从广场南入口、延安路口、展览西路站台、环城北路天桥下这四处骑行高度的机位看过去，没有悬空、穿插、挡路的东西。
- 交回说明是最新的。
