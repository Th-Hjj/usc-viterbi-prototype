---
name: landmark-modeling
description: 根据网上公开照片、地图数据与项目坐标，为 USC eQuad 项目制作或审查建筑外立面与广场构筑物（教学楼立面与体量、喷泉、连廊、雨棚、台阶与花池等）的主体几何、结构比例、立面网格、基础物理材质与零穿模骨架。负责上游离线建模与 FBX 导出，完成后交由 `street-level-lookdev` 做地面层氛围与昼夜光影。方法沿用自杭州武林项目。
---

# 地标主体建模与基础材质（Landmark Modeling）

## 本项目（USC eQuad）怎么用这份 Skill

这份 Skill 从杭州武林项目原样迁来，正文里的杭州建筑是例子，方法照用。下面几条是本项目的差别，和正文冲突时以这里为准。

- **对象。** eQuad 周围的楼只做从广场里看得到的立面和必要体量，背面和看不到的侧面收成平整的实墙即可，不建看不到的细部。对象大类里主要用 A（教学楼）和 D（喷泉、广场构筑物）。
- **入口脚本。** `Tools/blender/make_building.py` 读清单并调用这栋楼自己的 `Tools/blender/<slug>_facade.py`。共享件在 `facade_grid.py`、`facade_elements.py`、`landmark_geometry.py`、`mesh_kit.py`。没有杭州那种共享路由文件。
- **净空。** 这里没有车行道和骑行面。第 1 条门禁改成：落地部分不压住广场步道和相邻建筑的轮廓，仍用 `Tools/city/check_asset_clearance.py` 对 `Data/City/build/equad/local.json` 检查。这个检查还没有在 eQuad 的数据上跑过，第一次用时先确认它读得懂。
- **参考图。** 用户不到现场拍照，全部用网上公开的照片，放在 `E:\USCViterbiData\refs\equad\`，仓库里只记链接和读出的特征。
- **杭州的例子在哪。** `Tools/reference/hangzhou/blender/` 里是杭州各栋楼的模块，只读、不能直接运行（它们引用的是改名前的模块名）。浙江大酒店（`zhejiang_grand_hotel_facade.py`）是按现行标准做的那一栋，写新楼时照它的结构。返工教训在 `Docs/reference/hangzhou/wulin-lessons.md`。
- **第一栋就按最终标准做。** 杭州前四栋早于标准，后来全部返工。


## 职责边界（为什么拆成独立 Skill）

本 Skill 专注**理性工程建模（左脑任务）**：把一栋建筑或城市构筑物的**三距轮廓比例、道路红线退界净空、立面模数对齐、曲面与悬挑承托、基础物理材质、首层开洞与进深空腔、零穿模拓扑**一次做到 100 分。

> **刻意减负与清晰的接力边界**：本阶段**不要**分心去画精细的商铺内部货架/海报/家具陈列、不要塞占位假楼梯或去调 UE 雨夜氛围灯光！那些工作全部交由下游全新上下文的 **`street-level-lookdev`** 专项完成。本阶段只需把对象的**准确建筑/构筑物结构骨架、门廊/雨棚/桥跨/屋顶、实墙开洞、退进进深空腔（`2.4–7.5 m`，保持干净空腔墙/顶/地与浅转角收口，不塞占位假楼梯）、单层透明玻璃面与清晰材质槽划分**建干净、建精准，输出零硬伤的结构硬壳。

---

## 按对象类型分流的 4 条通用建模硬门禁（全杭州全类型适用）

本 Skill 适用于《杭州送外卖》**任意片区（武林、西湖、钱江新城、河坊街、运河等）**与**任意城市地标/构筑物**。所有对象均须支撑三类观察视角（`0–8 m` 贴地、`8–60 m` 仰望、`60–300 m` 远眺），并按对象大类执行对应硬门禁：

| 对象大类 | 典型实例 | 第 1 条净空门禁如何执行 | 第 3 条开洞/内构门禁如何执行 |
| --- | --- | --- | --- |
| **A. 商业 / 酒店 / 办公 / 综合体** | 国大、杭州中心、浙江大酒店、银泰 | `check_asset_clearance.py ... --ground-slice` 全首层轮廓 `pass`（0 违例） | 切穿需透视的大堂与沿街商业洞口，留干净空腔 + 单层透明玻璃占位，**禁塞无二层开口的假楼梯** |
| **B. 文化 / 历史古建 / 公建场馆** | 浙江展览馆、杭州大剧院、河坊街古建、雷峰塔 | 同上，核查台阶/台基/围廊落地投影不切入车行道与人行道 | 按实拍建飞檐/斗拱/柱廊/球壳/门洞与真实进深；无商业橱窗者**绝不强造商铺空腔** |
| **C. 桥梁 / 人行天桥 / 高架 / 交通口** | 钱塘江大桥、百大天桥、高架桥、地铁口 | **只核查桥墩、梯道与落地支座的地面投影净空**，不把跨路桥身误判违例；同步核查**桥底通行净高（车行道 ≥ 4.5–5.0 m、人行道 ≥ 2.6 m）** | 玻璃护栏用单层薄片，桥面/梯道通行截面畅通无横穿杆件 |
| **D. 雕塑 / 喷泉 / 广场 / 景观构筑物** | 八少女喷泉、纪念碑、西湖亭台、牌坊 | 核查水池/基座落地边界不侵入道路与骑行主通道 | 注重剪影比例、曲面平滑法线与接地台基，不强套建筑窗格模数 |

交付前必须通过以下 **4 条一票否决硬门禁**（任一不通过即返修，不得交接给下游 LookDev）：
1. **红线净空 / 通行净高 100% 通过**：建筑/公建/雕塑类运行 `check_asset_clearance.py <manifest> Data/City/build/<district>/local.json --ground-slice` 必须 `pass`（0 违例）；桥梁/天桥类确保桥墩落地净空 `pass` 且桥底通行净高满足道路要求。
2. **跨段模数统一、抗摩尔纹与零穿模**：共面/接续段共享同一套全局弧长坐标 `s`、行高模数与标高基准，严禁跨层竖挺或横缝错位；中远景连续竖棱/格栅采用清晰断面避免斜向摩尔纹；非 90° 转角内凹洞口须满足 `x_safe ≤ L - d_recess / tan(θ)` 再留余量，**相邻边转角回折墩保持浅进深（`d ≈ -0.45 m`）并按邻边 `(s, d)` 坐标系核验不斜插进相邻透明门厅内腔**；严禁任何板片斜穿墙体、悬空柱脚或共面 Z-fighting：**两个构件相接或相叠时，朝向相同的面不得落在同一标高或同一平面上，其中一个必须让出至少 2 cm**（例：吊顶底面 `12.66`，伸进吊顶下方的横梁底面就写 `12.64`，不要两个都写 `12.66`）。写每个 `_box` / `slab` 时，凡是和相邻构件共用同一个标高或进深数值的，逐个确认它们朝同一方向的面在平面上不重叠；重叠的面近看是锯齿黑块，镜头一动就闪（恒隆入口吊顶，2026-12-01）。**宁可简化，不留瑕疵**：一处细节（格栅收边、转角拼接、构件端头）如果做不到接口严丝合缝、互不穿插，就删掉它或合并成一个更简单的整块，不要留下断开的接口、露出的缝或互相重叠的小件；用户明确要求过"宁愿简化一些也不要有这种问题"。
   **规则立面先定网格表，再放构件。** 竖肋、窗框、楼层带、灯条、成排的窗，位置一律从同一张 `FacadeGrid`（`Tools/blender/facade_grid.py`）取：`grid.lines()` 给开间线，`grid.floors()` 给楼层线，`solid(..., grid=grid)` 让墙面的贴图坐标也跟着这张表走。不要让每种构件各自用"墙长除以间距再取整"去排，那样肋、玻璃分格、楼层带和亮窗各有各的间距，只会碰巧对上（浙江大酒店塔楼改前：14 段墙的肋间距从 2.75 到 4.2 米，楼层带比玻璃里的层间带高 1.18 米；2026-12-01）。测绘得到的零散位置（比如逐条量出的灯条）吸附到最近的网格线上，整齐比那点位置精度重要。写法照 `Tools/reference/hangzhou/blender/zhejiang_grand_hotel_facade.py` 的塔楼一段。0–8 m 的地面层商铺有自己的节奏，不纳入。
3. **透明洞口贯通、内构合乎建筑逻辑且右手系外法线正确**：凡实拍中需透视的大堂、橱窗、餐饮盒、天桥玻璃护栏，必须切穿原始楼板与内挡墙，保留真实进深与单层薄片透明玻璃（禁 6 面双层玻璃盒）；**在原生 Substrate 高透清玻璃（`M_Arch_GlassClean`）下 1F 室内一览无余，本阶段只留干净结构空腔，严禁放置“直撞实墙/无二层开口的假死胡同楼梯”等穿帮占位件**；所有挤出/贴面确保右手系外法线不翻面。
4. **独立脚本模块 + Nanite 资产配置 + 可重建 FBX 交付**：建筑类新建独立 `Tools/blender/<slug>_facade.py`（由 `asset.json` 的 `source.generator` 自动发现，**严禁修改 `Tools/reference/hangzhou/blender/wulin_tower_facades.py` 等共享路由文件**）；异形构筑物/古建/桥梁/雕塑可使用独立生成器并在 `asset.json` 的 `source.generator` 明确登记；在 `asset.json` 中保持 `"nanite": true`。含真半透明槽的资产还须设置 `ue.split_translucency` 为真实透明材质槽名数组（例如 `["GroundClearGlass"]`，采用本栋清单中的实际槽名），并记录分件设置于 `asset.json`，为不透明主体和透明面提供可独立绑定的材质槽；完成 `.blend` 重建与 FBX 导出，核实文件非空且材质槽与 `asset.json` 一致。

---

## 执行步骤（离线建模闭环，完全不触碰 UE 编辑器）

1. **读约定、定类型、锁证据。** 读 `Docs/CONVENTIONS.md`、`Art/Source/<category>/<asset_id>/asset.json`、对应调研记录与实拍参考图（`E:\USCViterbiData\refs\<district>\`）。先判定所属大类（A/B/C/D），写下玩家凭什么一眼认出这座地标（外轮廓、负空间、屋顶/桥跨/塔冠与不可替代特征）。
2. **先查红线与锁体量。** 按对象大类核查红线净空或桥墩/净高；若为 `fail`，先收齐退界并核对上下体量承托（除实拍明确悬挑或桥跨外禁止悬空或无据错台），落地柱脚/基座下插至 `z = 0.0`。
3. **建独立模块与基础材质槽。** 按[建模与结构规范](references/modeling-spec.md)实现主体几何、统一模数、屋顶/塔冠/飞檐/曲面/桥跨与干净开洞空腔；按本对象真实材质谱划分清晰材质槽；**发光件按夜间角色分槽**——大面积的亮窗/室内、配角灯带与店招、这栋楼唯一的"主角"识别点（塔冠、主灯带、主店招等）各用独立材质槽，不要合进同一个槽，下游才能按[亮度预算](../street-level-lookdev/references/ue5-lumen-checklist.md)分别给值，让每栋楼靠"亮在哪里"而不是"比别人亮"来区分（不强套其他建筑的槽名，可自由命名如 `*GlazedTile`、`*CarvedStone`、`*WeatheredSteel`、`*TimberLattice` 及下游发光/招牌槽）。
4. **离线导出与确定性门禁校验。** 按 `asset.json` 中登记的 `source.generator` 后台重建 `.blend` 并导出 FBX（以下以片区建筑生成器为例，独立构筑物替换为对应的 `source.generator`）：
   ```powershell
   $Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe"
   & $Blender --background --python <source.generator> -- --manifest Art/Source/<category>/<asset_id>/asset.json
   & $Blender --background --python Tools/blender/export_asset.py -- --manifest Art/Source/<category>/<asset_id>/asset.json
   uv run --with "shapely>=2.1" python -X utf8 Tools/city/check_asset_clearance.py Art/Source/<category>/<asset_id>/asset.json Data/City/build/<district>/local.json --ground-slice
   ```
   确认退出码为 `0`、FBX 非空、三距体量与开洞结构清晰后，即可交接给下游 **`street-level-lookdev`** 开展风格契合本对象的地面层细节与昼夜光影 LookDev。

详见[建模与结构规范](references/modeling-spec.md)与[离线校验与插件工具](references/tools.md)；交接字段见 `../street-level-lookdev/references/review-contract.md`。
