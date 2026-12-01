# USC Epstein Family Engineering Plaza (eQuad) — 空间布局与视觉参照调研

- **调研日期**：2026-11-30
- **坐标系基准**：项目本地坐标（`EPSG:26945`，原点 `(0, 0)` = OSM `way/1061519462` 中央草坪形心，WGS-84 `[-118.2885959, 34.0203044]`；`+x` 正东、`+y` 正北、`+z` 向上，单位米；`heading_deg` 正北 0° 顺时针递增）。
- **参照图目录**：`E:\USCViterbiData\refs\equad\plaza\`（共 15 张已逐张目视核验的公开高清实景照，均不进仓库）。
- **来源记录**：同目录 [source_plaza.json](source_plaza.json)。
- **历史名称说明**：广场原名 **Archimedes Plaza**（约 2013–2014 年前后经 Daniel J. Epstein 家族捐赠翻新并更名为 **Epstein Family Engineering Plaza**，校内俗称 **E-Quad / eQuad**，USC 官方地图简称 **Epstein Family Plaza**）。

---

## 1. 广场轴网与总体空间结构

对照 `Data/City/build/equad/local.json`、`plan.png` 与 Esri World Imagery（Zoom 19–20 航拍）核实，eQuad 及周边 Viterbi 教学楼群遵循一套顺时针偏转约 **28°** 的校园正交轴网（`basis: map`）：

- **主轴（西北西 → 东南东，WNW → ESE）**：`heading_deg ≈ 118.1°`（以 `area.equad.grass-001` 北边 `[-20.246, 19.359] → [9.440, 3.489]` 实算为 `118.13°`）。自西向东串联：Olin Hall 东翼 → 跌水喷泉 → 中央草坪 → Tau Beta Pi 铜标 → Vivian Hall 底层架空柱廊。
- **副轴（南南西 → 北北东，SSW → NNE）**：`heading_deg ≈ 27.1°–28.1°`（草坪西边 `[-26.767, 6.610] → [-20.246, 19.359]` 实算为 `27.09°`）。平行于 Olin Hall 东立面、Biegler Hall 西标志砖墙、以及 Vivian Hall 西立面。

广场并非单一草坪，而是由 **三个连续户外空间带** 自西北向东南递进构成（总东西跨度约 75 m，南北最宽约 60 m，`basis: photo` + 航拍量测）：

1. **西北混凝土伞座露台（NW Concrete Entry & Umbrella Terrace）**：`x ∈ [-56, -20], y ∈ [+34, +65]`（约 34 m × 24 m），紧邻 Downey Way 人行横道、Olin Hall 东翼与 Biegler Hall 西标志砖墙。
2. **中西部红砖喷泉广场（West-Central Brick Fountain Plaza）**：`x ∈ [-55, -20], y ∈ [+6, +36]`，以 ~10.5 m × 10.5 m 阶梯跌水喷泉为核心，四周为红砖铺装、深灰石材带、矮混凝土坐墙花池与红伞餐桌。
3. **东南部中央草坪（Central Lawn）**：`x ∈ [-27, +11], y ∈ [-9, +19]`（约 38.7 m × 14.3 m，面积 536 m²），南北两侧为齐平混凝土步道与高大乔木，东端以圆弧收口正对 Vivian Hall 底层架空台阶。

---

## 2. 广场边界与周边建筑核实（含 OSM 缺口与分栋纠正）

### 2.1 解决 `plan.png` 西北“空缺”的结论

`plan.png` 上位于 **Olin Hall（东缘 `x ≈ -50.8`）**、**Biegler Hall（西缘 `x ≈ -18.4`）**、**Neely/HEDCO（北缘 `y ≈ +8.8`）** 与 **Downey Way（北侧）** 之间的空白区域 **并不是漏画的建筑**（`basis: photo` + Esri Zoom 20 航拍 + USC Concept3D 地图核实）。该区域就是 **Epstein Family Engineering Plaza 的核心硬质铺装区**——北半部为带红伞露台的浅灰混凝土广场（直接衔接 Downey Way），南半部为红砖铺装的阶梯跌水喷泉广场（`x ≈ -40.5, y ≈ +23.0`）。

### 2.2 广场直接围合建筑名单（一级可见，须完整建模外立面）

对照 USC 官方地图 API（`maps.usc.edu` / Concept3D Map 1928）与实景照片，围合 eQuad 的实际是 **5 栋独立命名的建筑**（OSM 把南侧 2 栋合成了 1 个多边形）：

| 方位 | 官方 USC 名称与缩写 | OSM ID / 现状差异 | 本地中心 `(x, y)` (m) | 层数/高度 | 朝广场立面视觉特征（`basis: photo`） |
|---|---|---|---|---|---|
| **北 / 东北** | **Biegler Hall of Engineering (`BHE`)**<br>（920 Downey Way） | `bld.equad.biegler-hall`<br>OSM 误拼为 `"Beigler"` | `(3.9, 26.9)`<br>Concept3D `(6.9, 28.0)` | 4 层（`basis: map`） | **西端标志立面**：整面红褐色竖向砌缝面砖墙嵌金属立体字 `USC / Viterbi / School of Engineering` 及右下 `EPSTEIN FAMILY / ENGINEERING PLAZA`，下有白色栏杆下沉采光井与侧向室外金属楼梯；旁立独立红砖+白灰粉刷百叶机械塔（顶部四面嵌铜质 USC 校徽）。**南立面（朝草坪）**：1940 年 Streamline Moderne 风格，白灰粉刷墙体配横向多格钢/铝窗与底层深色门廊。 |
| **东** | **Vivian Hall of Engineering (`VHE`)**<br>（3651 Watt Way） | `bld.equad.vivian-hall` | `(29.7, -20.8)`<br>Concept3D `(31.5, -18.0)` | 8 层，37.9 m（`basis: map`） | William L. Pereira 1965 年中世纪现代主义代表作。**西立面（主视轴终点）**：底层为高大白色切角方柱架空柱廊（pilotis），横梁嵌字 `3651 USC Viterbi School of Engineering`，柱廊通透可直望 Watt Way；上部 7 层为规则的白色混凝土纵横深挑遮阳格栅（brise-soleil egg-crate），内凹深灰窗框；南北两端夹以高耸红砖实墙核心筒与圆柱体烟囱/楼梯间。 |
| **南（东段）** | **Jerry and Nancy Neely Petroleum and Chemical Engineering Building (`PCE`)**<br>（921 Bloom Walk） | OSM 与 `HED` 合并在 `bld.equad.neely-petroleum` 内 | 东段约 `x ∈ [-38, +4.8], y ∈ [-38.9, -4]`<br>Concept3D `(-18.4, -21.9)` | 3 层，16.9 m（`basis: map`） | 浅米白色灰泥/混凝土立面，横向长条工业多格窗带，屋面平齐；北立面面向中央草坪南步道，大部分被浓密南洋杉/松树与广玉兰遮挡。与西侧 `HED` 之间以 2–3 层高架封闭连廊相连（`x ≈ -40..-33, y ≈ -16..-8`）。 |
| **南（西段）** | **HEDCO Chemical Engineering Building (`HED`)**<br>（铭牌：`THE HEDCO FOUNDATION BUILDING`） | **OSM 缺失独立实体**（并入 `bld.equad.neely-petroleum` 西块） | 西段约 `x ∈ [-62.6, -37], y ∈ [-18, +9]`<br>Concept3D `(-50.1, -4.9)` | 3 层，~15–17 m（`basis: photo`） | 方形体量，四角为厚实红砖竖向壁柱，中间为浅米白水平楼层带与深色长条窗，窗外覆水平拉丝铝合金遮阳百叶；西/西南角绿地前立有迁置来的不锈钢雕塑 *The Graduates*（Pascal '82）。 |
| **西** | **Olin Hall of Engineering (`OHE`)**<br>（3650 McClintock Ave） | `bld.equad.olin-hall` | `(-83.0, 44.2)`<br>Concept3D `(-83.1, 42.4)` | 5 层（`basis: map`） | William L. Pereira 1962–1963 年设计，双翼 U/H 形平面。**东立面（朝西北露台与喷泉广场）**：5 层白色混凝土竖向折板遮阳肋网格+深色通高窗，南端为大面红褐色实砖山墙；两翼间南侧为低矮红砖报告厅体量，经一条架空白色实体护栏+不锈钢扶手的 **ADA 混凝土斜坡桥** 跨过下沉绿庭接入东入口。 |

### 2.3 广场外围二级可见建筑（镜头穿过通道/树隙可望见，需体量与主立面色块）

| 方位 | 官方名称与缩写 | 本地中心 `(x, y)` (m) | 可见镜头与外观特征 |
|---|---|---|---|
| **北偏西（跨 Downey Way）** | **Seeley G. Mudd Building (`SGM`)** | `(-37.8, 127.3)`，高 51.1 m | 在喷泉处朝北西北看非常显眼（见 `equad_fountain_01.jpg` 左上）：高大体量，米白横带配红砖端塔。 |
| **东北（跨 Downey Way / Lot 2）** | **Hedco Neurosciences Building (`HNB`)** | `(66.8, 49.2)`，高 26.3 m | 在西北露台正视 Biegler 西墙时于其左侧树后露出（见 `equad_nw_terrace_01.jpg`、`equad_dusk_biegler_02.jpg`）：独特阶梯状红褐色竖肋砖塔。 |
| **东（透过 Vivian 柱廊）** | **Rapp Engineering Building (`RRB`)** / **Loker Hydrocarbon Research Institute (`LHI`)** / **Alumni Plaza** | RRB `(102.3, -39.4)`；LHI `(61.1, -64.9)` | 沿中央草坪中轴穿过 Vivian Hall 底层柱廊可隐约见红砖建筑与绿树（见 `equad_lawn_vivian_01.jpg`）。 |
| **西南（跨步道/Bloom Walk）** | **Ronald Tutor Hall (`RTH`)**、**Seaver Science Center (`SSC`)**、**Science & Engineering Library (`SSL`)** | RTH `(-126.2, -23.6)`；SSC `(-60.9, -56.9)`；SSL `(-16.0, -78.0)` | 从 Olin 与 HEDCO 之间向西南望可见 RTH 浅红砖+米色石材条带角部；穿过 PCE 与 VHE 东南通道向南可见 SSL。 |

> **排除易混淆建筑**：**Hughes Aircraft Electrical Engineering Center (`EEB`)** 位于西南远端 `(-134, -64)`（RTH 以南）、**Kaprielian Hall (`KAP`)** 位于西北远处 `(-240, +235)`、**Stauffer Hall / Stauffer Science Lecture Hall (`SLH`)** 位于东南远处 `(+95..157, -85)`，三者均不在 eQuad 围合边界内，广场人眼视角基本不可见。

---

## 3. 广场内部构筑物与要素详查

### 3.1 中央草坪（Central Lawn）

- **位置与尺度**：`area.equad.grass-001`，西端平直（约 `x = -23.5, y = +13.0`），东端为圆弧/半圆形收口（至 `x ≈ +11.1, y ≈ +0.3`），全长约 **38.7 m**、宽 **14.3 m**、面积约 **536 m²**（`basis: map`）。注：对照 Esri 航拍与 OSM 存在约 1–2 m 视差/微偏，建图时以 OSM 平面轴线为准微调对齐。
- **地形与收边**：整体 **平坦**（无阶梯草坡，仅微幅排水坡度，`basis: photo` 见 `equad_lawn_vivian_01.jpg`、`equad_dusk_plaza_01.jpg`）。草坪四周以 **齐平浅灰现浇混凝土镶边/步道** 围合，无高凸路缘石；南北两条直线混凝土步道宽约 2.5–3.0 m，外侧夹窄条矮灌木绿篱与高大乔木树池。

### 3.2 标志性跌水喷泉（Stepped Cascading Fountain）

- **历史与名称辨析（关键核实）**：USC 官方地图（Concept3D）对 Epstein Family Plaza 的文字简介沿用了旧文案 `"features The Graduates (or Pascal) fountain"`。经核对 2007 年历史照片与 2014–2025 年实景照，原立于旧水池中的不锈钢双人雕塑 ***The Graduates***（雕塑家 **Pascal** 1982 年作，裙摆刻有 `Pascal '82`）在广场翻新时已**迁至 HEDCO 建筑西南角绿地**（见 `equad_hedco_graduates_01.jpg`）；而广场中央新建了现存的 **现代阶梯跌水方池喷泉**。
- **位置与尺寸**：中心约 **`x = -40.5 m, y = +23.0 m`**，正方形外框 **~10.5 m × 10.5 m**，严格对齐 `118.1° / 28.1°` 广场轴网（`basis: photo` + Esri Zoom 20 航拍量测）。
- **几何与水效**（见 `equad_fountain_01.jpg`、`equad_overview_01.jpg`、`equad_overview_03.jpg`）：
  - **外收水池**：齐平红砖地面，周边为宽约 25–30 cm、高出地面仅 ~15–20 cm 的浅灰光滑混凝土矮池沿。
  - **内部叠水体块**：非对称错落咬合的多级悬挑方形/矩形现浇混凝土托盘（类似赖特流水别墅式现代层叠构图）：上方有 **两座主涌泉方台**（高度约 0.9–1.0 m，各自排布多排竖直白色泡沫涌泉喷头，水柱高约 0.5–0.7 m），水流越过方台边缘形成薄水帘跌落至 **3–4 级交错低平台**，再二次跌落至底部浅水池。
  - **材质质感**：浅暖灰现浇混凝土，长期浸水立面与底板呈黄褐/墨绿湿润苔痕包浆（lookdev 关键细节，不可做成纯白干水泥）；水体清澈带细密白沫水花。
  - **夜间照明**：现有下载照未拍到喷泉入夜后水下灯开启画面（`unresolved`，见第 6 节），待决定是否做暖白低强度水下洗光。

### 3.3 雕塑与纪念物

1. **Tau Beta Pi "Bent" 工程荣誉学会铜标**（见 `equad_lawn_vivian_01.jpg`）：位于中央草坪东端中轴线上（约 `x = +12 m, y = -5 m`），正对 Vivian Hall 底层柱廊中央宽台阶。构造：浅米灰方形石基座（前嵌小铜牌）+ 黑色梯形花岗岩台座 + 顶立青铜色 Tau Beta Pi 构架标志（总高约 1.6–1.8 m，`basis: photo`）。
2. **Neil Armstrong 8 英尺青铜全身像**（见 `equad_armstrong_statue_01.jpg`）：雕塑家 **Jon Hair** 作，2013 年 8 月揭幕，纪念 USC 航天工程硕士校友尼尔·阿姆斯特朗；青铜人物身着阿波罗宇航服怀抱头盔，立于低矮方形浅灰混凝土基座（前嵌黑底金字铜牌），基座四周簇拥红色四季海棠与条纹观赏草。HMDB/Wikipedia 记录坐标 `34.02015°N, -118.288567°W`（地址 3651 Watt Way，换算本地约 `x = +2.7 m, y = -17.1 m`，即中央草坪东南侧、PCE 东端与 Vivian Hall 西南角交界绿地附近；精确到米级的位置建议后续若镜头带到再复核）。
3. ***The Graduates* 不锈钢雕塑（Pascal '82）**（见 `equad_hedco_graduates_01.jpg`）：两位着学位服人物并立于弯曲的 C 形深色金属弧座上，总高约 5–6 m，现立于 **HEDCO (`HED`) 西南角转角绿地**（约 `x = -58 m, y = -10 m`，紧邻通向广场的西侧步道）。

### 3.4 铺装分区、台阶与坡道

- **西北露台铺装**（`equad_nw_terrace_01.jpg`、`equad_dusk_biegler_02.jpg`）：大块浅灰建筑混凝土切缝网格，嵌以 **宽约 0.5–0.7 m 的深炭灰/深棕灰砖石线性分割带**，顺应 `118° / 28°` 轴网延伸至 Biegler 西墙脚下。
- **喷泉广场铺装**（`equad_overview_02.jpg`、`equad_overview_03.jpg`）：暖红褐色 **陶土烧结砖（顺砖/错缝铺法，running-bond terracotta brick pavers）** 为主底面，穿插 **深炭灰混凝土/石材条带** 勾勒主要人行通道与几何分块；西北露台与红砖广场之间呈直线清晰拼缝（见 `equad_dusk_plaza_01.jpg`）。
- **中央草坪及东端柱廊铺装**：浅灰现浇混凝土直步道；Vivian Hall 西柱廊前有 **2–3 级宽阔浅灰混凝土台阶** 抬升至柱廊地面（`z ≈ +0.45 m`，`basis: photo`），柱廊内为浅灰混凝土配红砖边框带（`equad_vivian_pilotis_01.jpg`）。
- **Olin Hall 东侧 ADA 斜坡桥**（`equad_olin_east_01.jpg`）：自喷泉广场西缘斜向抬升跨过下沉绿庭进入 Olin Hall 入口，浅灰混凝土桥面 + 两侧白色实心混凝土矮护栏 + 不锈钢双管扶手 + 蓝色无障碍标牌。
- **Biegler Hall 西墙下沉井与楼梯**（`equad_dusk_biegler_02.jpg`、`equad_nw_terrace_01.jpg`）：标志砖墙底部正前有长方形下沉采光井，围以 **米白色水平三横杆金属管栏杆**；其南侧紧贴百叶塔后有室外金属直跑楼梯上通二层。

### 3.5 植被与南加州典型树种（`basis: photo`）

| 类别 | 辨识树种 / 形态 | 在广场中的分布 | 视觉建模要点 |
|---|---|---|---|
| **高耸针叶乔木** | **加那利海枣松 / 意大利石松 / 阿勒颇松**（*Pinus canariensis* / *Pinus halepensis*） | Biegler 西南角紧贴立面 1 株极高孤松（远超 4 层楼顶，约 22–26 m）；Vivian 西北侧与 PCE 背后成簇高松（25–30 m）；Olin 南庭一株展枝老松 | 细直红褐树干、下部枝叶稀疏高耸、上部深绿团簇针叶，是广场天际线最具辨识度的轮廓元素之一。 |
| **常绿阔叶荫树** | **广玉兰**（*Magnolia grandiflora*） | 沿中央草坪南北两侧步道（Biegler 南侧与 PCE 北侧）成排种植，冠幅浓密达 10–14 m | 叶片厚实深绿有蜡质高光，背呈铁锈褐，投下浓郁厚重树影。 |
| **落叶/浅皮乔木** | **悬铃木 / 伦敦梧桐**（*Platanus × acerifolia*）及观赏乔木（*Lagerstroemia* / *Bauhinia* / *Cupaniopsis* 庭院小乔木） | Biegler 南入口步道边可见浅灰白斑驳树干的悬铃木；喷泉四周花池内点缀中小型常绿/落叶观赏树（高 4–6 m） | 浅色斑驳树皮在深色广玉兰群落中形成明显明度层次。 |
| **棕榈** | **加州/墨西哥华盛顿扇叶棕**（*Washingtonia robusta*） | Olin Hall 南侧庭院及周边远景零星可见（广场主中心无成排棕榈） | 细长光干、高冠扇叶，作局部点景即可，勿在草坪中乱摆。 |
| **灌木与地被** | 修剪规整的 **常绿矮绿篱**（女贞/黄杨/车轮梅类）、**黄花扶桑**（*Hibiscus*，西北露台花池）、**条纹观赏草/细叶芒/新西兰麻**（*Dianella* / *Pennisetum*）、红色四季海棠（雕像基座） | 喷泉周围矮混凝土坐墙花池、西北露台分格花池、圆形混凝土大花盆内 | 高度多控制在 0.5–0.9 m，边缘修剪整齐，保持广场视线通透。 |

### 3.6 户外家具、灯具、标识与校园设施（`basis: photo`）

- **遮阳伞（广场第一视觉色块）**：**USC 绯红色（Cardinal Red，实拍饱和亮红至深绯红，约 `#C41230`–`#9E1B32`）八角形市场遮阳伞**，深黑金属立杆与伞骨，伞径约 2.7–3.0 m。西北露台排布约 **8–10 把**，喷泉周围红砖区与草坪西端排布约 **4–6 把**（合计约 12–16 把，`basis: photo` + 航拍计数）。
- **户外餐桌椅**：方形桌面（暖棕木纹/塑木台面，约 0.9–1.0 m 见方）+ 黑色方形中柱底座；配 4 把 **深褐/黑色编藤树脂扶手椅**（细黑铝腿、镂空编织靠背与座面）。
- **长凳与坐墙**：
  - 喷泉广场花池周边：**悬挑式浅灰预制混凝土一体坐墙**（座面宽约 45 cm、高约 45 cm，底部微收形成阴影缝，见 `equad_overview_02.jpg`、`equad_overview_03.jpg`）。
  - Vivian Hall 柱廊下及 Biegler 南侧：**黑色金属板条无靠背长凳**（见 `equad_vivian_pilotis_01.jpg`）。
- **花盆**：**大号浅米灰碗形收口混凝土花盆**（口径约 1.1–1.2 m、高约 0.65 m，下收弧形盆身，见 `equad_overview_02.jpg`、`equad_plaza_planters_01.jpg`、`equad_vivian_pilotis_01.jpg`）。
- **灯具与夜间氛围**（见 `equad_dusk_plaza_01.jpg`、`equad_dusk_biegler_02.jpg`）：
  1. **经典 USC 黑色竖纹铸铁橡果灯柱**：高约 3.5–4.0 m，顶部乳白磨砂玻璃橡果灯罩，夜晚发 **温暖琥珀/暖白光（~2700–3000K）**，沿喷泉周边及草坪南北步道成排布置。
  2. **现代方形玻璃头矮柱灯**：高约 2.8–3.2 m，黑色方柱配顶部四周透光方灯头，见于 Biegler 西北侧临 Downey Way 边缘。
  3. **建筑外墙洗光**：Biegler 西白墙两侧装矩形上下洗墙壁灯，下沉采光井内暖光向上漫射照亮砖墙底部；Vivian 柱廊顶板嵌网格状暖白筒灯。
- **垃圾/回收箱与杂项设施**：
  - 黑色竖栅圆柱形或双联方形金属垃圾/回收桶（见 `equad_dusk_plaza_01.jpg`、`equad_plaza_planters_01.jpg`；Concept3D 登记 `Multistream Waste Bin: Epstein Family Plaza` 位于 `(-29.0, 12.8)`）。
  - 经典深棕/黑铸铁凹槽防撞柱（bollard，见 `equad_hedco_graduates_01.jpg`）。
  - 红砖花池内设有拉丝不锈钢方形竖栅庭院矮柱（推测为广场广播音响/配电百叶柱，高约 1.1 m，见 `equad_overview_02.jpg`）。
  - 自行车停放架集中于 Vivian Hall 东/柱廊边（Concept3D `(49.1, -21.9)`）及 Olin/HEDCO 外围通道。
- **核心标识系统**：
  - **Biegler 西砖墙主标识**：金色/香槟金立体衬线字 `USC` / `Viterbi` + 细体 `School of Engineering`；右下角立体字 `EPSTEIN FAMILY` / `ENGINEERING PLAZA`（见 `equad_biegler_west_01.jpg`）。
  - **Biegler 百叶塔校徽**：顶部红砖段东西南北面镶嵌深铜色圆形 **USC 校徽浮雕圆章**。
  - **Vivian 柱廊横梁**：深灰无衬线字 `3651   USC Viterbi School of Engineering`（见 `equad_vivian_pilotis_01.jpg`）。
  - **灯杆竖幅**：绯红底色双面竖幅，金字 `USC` + 白字 `Viterbi` / `School of Engineering`（见 `equad_hedco_graduates_01.jpg`）。

---

## 4. 已下载并目视核验的参照照片清单

全部 15 张已存放于 `E:\USCViterbiData\refs\equad\plaza\`，均通过 `read_file` 逐张确认画面清晰、无水印且为 USC Epstein Family Engineering Plaza 实景：

| 文件名 | 分辨率 | 光照/时段 | 画面内容与用途 |
|---|---|---|---|
| `equad_overview_01.jpg` | 1920×1080 | 晴天午后 | 经典全景：红砖区、红伞餐桌、阶梯跌水喷泉、Biegler 标志砖墙与百叶塔、高松、Vivian 东立面 |
| `equad_overview_02.jpg` | 1200×800 | 晴天上午/正午 | 广角西向东：红砖+炭灰带、悬挑混凝土坐墙花池、碗形花盆、不锈钢百叶柱、Biegler+喷泉+Vivian+PCE |
| `equad_overview_03.jpg` | 1920×1280 | 晴天午后 | 高清西南向东北：红砖铺装、坐墙、红伞桌椅全貌、喷泉叠水细部、Biegler 西南立面 |
| `equad_axis_east_01.jpg` | 1200×600 | 晴天多云 | 正中轴东望：喷泉→中央草坪→Vivian Hall 对称透视，两侧 Biegler 与 PCE 夹景 |
| `equad_fountain_01.jpg` | 1200×600 | 晴天 | 喷泉近景（向北西北望）：阶梯水盘叠落、多排白沫涌泉、西北红伞露台、SGM 背景、Biegler 百叶塔 |
| `equad_lawn_vivian_01.jpg` | 1024×683 | 晴天 | 中央草坪正中轴东望：平直草坪、齐平混凝土步道、广玉兰、Tau Beta Pi 铜标、Vivian 台阶与柱廊 |
| `equad_nw_terrace_01.jpg` | 1200×600 | 晴天/薄云 | 西北混凝土露台正视 Biegler 西墙：混凝土+炭灰条带、一排红伞、室外梯、左后 HNB 砖塔 |
| `equad_plaza_planters_01.jpg` | 1500×750 | 晴天 | 露台与红砖接缝处东望：黄花扶桑、碗形花盆观赏草、双联垃圾桶、橡果灯柱、Biegler+Vivian |
| `equad_dusk_plaza_01.jpg` | 1024×683 | 黄昏蓝调 | **黄昏/夜景 LookDev 关键参照**：混凝土-红砖接缝、暖色灯柱、草坪北步道、亮灯 Biegler 与 Vivian 柱廊 |
| `equad_dusk_biegler_02.jpg` | 1200×800 | 黄昏蓝调 | 无遮挡正视 Biegler 西墙夜景：壁灯、采光井栏杆泛光、方形矮灯柱、地面混凝土条带 |
| `equad_biegler_west_01.jpg` | 3332×2665 | 晴天强光 | 超高清特写（CC BY-SA 4.0）：Biegler 竖砖肌理、立体铭文细节、USC 铜徽、绿篱与黄花扶桑 |
| `equad_olin_east_01.jpg` | 1200×800 | 多云 | 西边界 Olin Hall 东立面：白色混凝土遮阳格栅、红砖山墙、ADA 斜坡桥与右侧露出的广场红伞 |
| `equad_vivian_pilotis_01.jpg` | 683×1024 | 阴/多云 | Vivian Hall 底层柱廊细部：切角方柱、顶板筒灯、`3651` 铭文、黑色无靠背长凳、大花盆、西望广场 |
| `equad_hedco_graduates_01.jpg` | 1200×600 | 多云 | 西南角 HEDCO 建筑（红砖+铝百叶）、右侧白色 PCE、*The Graduates* 不锈钢雕塑、Viterbi 红灯杆旗、铸铁防撞柱 |
| `equad_armstrong_statue_01.jpg` | 683×1024 | 柔和日光 | 8 英尺 Neil Armstrong 青铜像与基座铜牌、四季海棠、背景松树与矮混凝土花池 |

---

## 5. 推荐的 6 个同机位对比候选机位（`Data/City/views` 草案）

以下 6 个候选机位均直接绑定上述已核验实景照，覆盖白天/黄昏、全景/喷泉/草坪/露台/西边界，满足 `Docs/PROJECT.md` 至少 5 个同机位对比图的交付要求（本地坐标与 `heading_deg` 均基于航拍与照片反推，`basis: photo`；人眼高度默认 `z = 1.6 m`；`UE Yaw = heading_deg - 90`）：

| 候选机位 ID | 对应实景参照 | 相机本地位置 `(x, y, z)` (m) | 朝向 `heading_deg`（UE Yaw） | 俯仰 / 建议焦距 | 验收核心看点 |
|---|---|---|---|---|---|
| **`view.equad.hero-fountain-east`** | `equad_overview_01.jpg`（及 `equad_overview_03.jpg`） | `(-51.5, 16.5, 1.5)` | `68°`（UE Yaw `-22°`） | `+4°` / 35 mm | **主宣传同机位**：红砖前景、红伞与编藤椅、阶梯跌水喷泉、Biegler 标志砖墙+百叶塔、高松、Vivian 右侧格栅立面。 |
| **`view.equad.west-axis-overview`** | `equad_overview_02.jpg`（及 `equad_axis_east_01.jpg`） | `(-57.0, 31.5, 1.6)` | `116°`（UE Yaw `+26°`） | `+2°` / 28 mm | **全广场中轴透视**：红砖+炭灰带、悬挑坐墙花池、碗形花盆、喷泉、Biegler（左）、Vivian（中）、HEDCO/PCE（右）空间关系。 |
| **`view.equad.fountain-closeup-nnw`** | `equad_fountain_01.jpg` | `(-36.5, 13.0, 1.5)` | `335°`（UE Yaw `+245°`） | `+2°` / 35 mm | **喷泉专项验收**：叠水方台比例与白沫涌泉、西北红伞露台、绿篱、灯柱、Biegler 百叶塔与远处 SGM 背景。 |
| **`view.equad.central-lawn-vivian`** | `equad_lawn_vivian_01.jpg` | `(-22.0, 12.5, 1.6)` | `118°`（UE Yaw `+28°`） | `+5°` / 32 mm | **中央草坪与 Vivian 立面验收**：草坪平整度、双侧混凝土步道与广玉兰树冠夹景、Tau Beta Pi 铜标、Vivian 8 层格栅与底层柱廊通透度。 |
| **`view.equad.nw-terrace-dusk`** | `equad_dusk_plaza_01.jpg`（日间可用 `equad_nw_terrace_01.jpg`） | `(-35.5, 43.0, 1.6)` | `122°`（UE Yaw `+32°`） | `+4°` / 28 mm | **黄昏/夜景与西北露台验收**：混凝土-炭灰条带与红砖接缝、Biegler 砖墙洗光与下沉井栏杆、草坪北步道暖色橡果灯柱、Vivian 柱廊筒灯。 |
| **`view.equad.olin-ramp-west`** | `equad_olin_east_01.jpg` | `(-56.0, 26.5, 1.6)` | `282°`（UE Yaw `+192°`） | `+6°` / 24 mm | **西边界回望验收**：Olin Hall 东立面白色竖肋网格、红砖山墙、ADA 斜坡桥与下沉绿地，验证漫游转身向西无空白占位。 |

---

## 6. 尚未核实的缺口与待定项

1. **由东向西回望照片缺失**：15 张公开照以西→东、西南→东北为主；仅 `equad_vivian_pilotis_01.jpg` 右侧与 `equad_olin_east_01.jpg` 拍到部分西望视角，暂未找到站在 Vivian Hall 台阶正中向西俯瞰整片中央草坪与喷泉的高清公开照（`PCE` 北立面与 `BHE` 南立面中段在浓密树冠下细节也主要靠局部照与航拍补全）。
2. **喷泉夜间水下照明状态**：两张黄昏照均未带入喷泉水池，喷泉晚间是否常亮水下暖白泛光灯未核实（`inferred`：建议在 LookDev 阶段先按克制的低强度暖白池底洗光试做，对照审美判断）。
3. **Neil Armstrong 雕像的精确米级落点**：已确认其位于 Epstein Family Plaza（3651 Watt Way，HMDB 坐标换算约 `(+2.7, -17.1)`，在 PCE 东端与 Vivian 西南角绿地一带），但尚缺同时拍到雕像与相邻建筑全貌的广角照来锁定其精确朝向与 ±2 m 坐标。
4. **局部高程 `z` 实测值**：无现场高程实测数据；Olin 东侧下沉庭院深度、Biegler 西下沉采光井深度、Vivian 柱廊前 2–3 级台阶总高（约 `+0.45 m`）均为照片推算（`basis: photo`）。
5. **景观设计单位归属**：公开资料未明确披露 2013–2014 年 Epstein Family Engineering Plaza 翻新工程的外部景观事务所名称（建筑群主体为 William L. Pereira 1960s 规划，Biegler 原楼为 1940 年建），不影响三维还原但在此如实记明。
