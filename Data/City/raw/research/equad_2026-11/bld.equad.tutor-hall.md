# `bld.equad.tutor-hall` — Ronald Tutor Hall (RTH) 及南/西南侧次级背景建筑（SSC、SSL）与 OSM 遗漏核查

> **核心可见性评估（决定建模优先级）**：
> 通过基于 `Data/City/build/equad/local.json` 与 **LA County LARIAC6 (2020) LiDAR 精确高度**（含 Olin Hall 东南 1 层报告厅仅 `5.90 m` 的关键修正）的 3D 视线计算，并经实地照片交叉验证：
> - **从 eQuad 中央草坪 `(0, 0)` 与东侧草坪 `(12, -5)`**：人眼高度 `z = 1.6 m` 下，Ronald Tutor Hall (`RTH`) 基本被 HEDCO/Neely (`16.9 m`) 遮挡。
> - **从 eQuad 西半区——阶梯喷泉区 `(-35, 18)`、西北红伞露台 `(-40, 35)` 及西南广场入口 `(-65, 5)`**：**Ronald Tutor Hall (`28.81 m`，5 层) 清晰可见！** 由于 Olin Hall 东南角报告厅仅高 `5.90 m`，RTH 上部 3–5 层与 5 根白色屋顶排风烟囱直接高出报告厅屋顶 **+13.8° ~ +14.2°**（视距约 `74 m`），同时顺着 HEDCO 与 Olin Hall 之间的 Bloom Walk 走廊可直视其东/东北立面（从西南口视距仅 `34.6 m`）。
> - **结论**：**Ronald Tutor Hall 必须保留为 eQuad 西南中景实模建筑**（重点做东北/东侧面向 Bloom Walk 与广场的立面、屋顶 5 根白色排风烟囱和东端阶梯状红砖角塔；西侧弧形 McClintock 街面若镜头不绕出广场可适度简化）。文末同时附上 **Frank R. Seaver Science Center (SSC)**、**Seaver Science Library (SSL)** 及 **西/西北/西南侧 OSM 遗漏与误差核查**。

---

## 1. 参考链接（Ronald Tutor Hall）

| 编号 | 角度与内容 | 网址 | 访问日期 | 大致拍摄年代 | 本地已校验照片（`E:\USCViterbiData\refs\equad\buildings\tutor_hall\`） |
|---|---|---|---|---|---|
| 1 | **北/东北斜侧（从 Olin Hall 上层直望 RTH 广场/Bloom Walk 朝向立面）**：画面右侧为 Olin Hall 奶白格栅，正前方清晰展示 RTH 面向 eQuad 方向的高层立面：左侧红砖+砂岩条带体量、中部通高玻璃楼梯竖槽、右侧悬挑砂岩框大玻璃体量及屋顶 5 根白色实验排风烟囱 | https://chems.usc.edu/wp-content/uploads/2017/02/RTH-exterior-1500x750.jpg | 2026-11-30 | 约 2016 | `rth_05_viterbi_rth_ext.jpg` |
| 2 | **北立面主入口正面（Bloom Walk 侧）**：设计方 AC Martin 官方摄影，高清展示挑高两层砂岩门框入口、红砖配砂岩基座水平红砖嵌条、`RONALD TUTOR HALL` 金属字，以及上方大幅悬挑的 3 层砂岩+灰石裙墙玻璃体量 | https://www.acmartin.com/portfolio/ronald-tutor-hall-usc （图 https://www.acmartin.com/sites/default/files/styles/lightboximage/public/TutorHallEng-USC-01.jpg ） | 2026-11-30 | 约 2005–2008 | `rth_10_acmartin_01.jpg` |
| 3 | **东南/南立面全景仰视（向西北看）**：完整展示 5 层立面分段（1 层基座与 2 层露台栏杆、2–4 层红砖成对深凹窗+水平砂岩腰线、5 层通长绿灰玻璃带与顶檐、东端阶梯退台红砖塔与竖向玻璃槽）；画面最右可见 Seaver Science Center | https://viterbiadmission.usc.edu/wp-content/uploads/2016/09/LY3J3896.jpg | 2026-11-30 | 约 2015 | `rth_03_viterbi_ly3j3896.jpg` |
| 4 | **南侧庭院斜侧（朝西看，Tutor Hall Café 室外院落）**：AC Martin 官方照，展示首层柱廊、二层砂岩栏板露台、红砖立面及南向步行院落灯柱 | https://www.acmartin.com/sites/default/files/styles/lightboximage/public/TutorHallEng-USC-02.jpg | 2026-11-30 | 约 2005–2008 | `rth_11_acmartin_02.jpg` |
| 5 | **南侧庭院与水景景石（朝东北看，右侧紧邻 Seaver Science Center）**：AC Martin 官方照，展示南立面咖啡外摆红伞、巨石造景水池及右侧高耸的 7 层 SSC 砖塔与挑檐 | https://www.acmartin.com/sites/default/files/styles/lightboximage/public/TutorHallEng-USC-05.jpg | 2026-11-30 | 约 2005–2008 | `rth_14_acmartin_05.jpg` |
| 6 | **西立面街景（McClintock Ave 向南望）**：左侧可见 RTH 标志性的**弧形西立面**（红砖与砂岩混凝土宽水平交替条带 + 大面弧形玻璃窗），远景为 Hughes EEB，右侧为 Andrus Gerontology Center | https://ise.usc.edu/wp-content/uploads/2017/03/31060660555_c8ee41794c_o.jpg | 2026-11-30 | 约 2016 | `rth_04_viterbi_ger_rth.jpg` |
| 7 | **西北转角与西入口近景（3710 McClintock Ave）**：总包方 Tutor Perini 官方照，清晰展示西北角砂岩混凝土基座（带细红砖水平嵌线）、`RONALD TUTOR HALL` 标识、`3710` 门牌、黑铸铁柱墩及右转弧形立面入口 | https://www.tutorperini.com/projects/education/usc-ronald-tutor-hall/ （图 https://www.tutorperini.com/media/4199/tutor-hall-17b.jpg ） | 2026-11-30 | 约 2005–2008 | `rth_16_tutorperini_17b.jpg` |
| 8 | **西南入口雨棚与弧形转角近景**：Tutor Perini 官方照，展示西南咖啡/庭院入口挑檐门廊、砂岩嵌红砖条带方柱及西侧弧面交接竖向玻璃槽 | https://www.tutorperini.com/media/4195/tsc-535-usc-tutor-hall-02b.jpg | 2026-11-30 | 约 2005–2008 | `rth_19_tutorperini_02b.jpg` |
| 9 | **北/东入口傍晚柔光近景（Bloom Walk 侧主入口与室内暖灯透出）**：USC Viterbi 官方 Flickr 照（Noe Montes），清晰展示双层挑高玻璃门厅内亮起的暖金色松果吊灯与木饰面内透光、`RONALD TUTOR HALL` 标识及砂岩嵌红砖条带细节 | https://www.flickr.com/photos/uscviterbi/31161405510/ （原图 https://live.staticflickr.com/416/31161405510_720a03688b_b.jpg ） | 2026-11-30 | 2016-12 | `rth_20_viterbi_flickr_bloomwalk_entry.jpg` |
| 10 | **南立面首层近景**：Tutor Perini 官方照，提供南侧首层柱廊、红砖色差纹理、砂岩现浇混凝土分缝与绿灰玻璃的近距参考 | https://www.tutorperini.com/media/4197/tsc-535-usc-tutor-hall-01b.jpg | 2026-11-30 | 约 2005–2008 | `rth_18_tutorperini_01b.jpg` |
| 11 | **夜景**：**未查到** Ronald Tutor Hall 单独的深夜外部实拍照片（`rth_20` 已实证北入口玻璃门厅的强暖金内透光；另在 USC Viterbi 2014 黄昏广场照 `flickr.com/photos/uscviterbi/25167148431/` 远景左边缘可见极小局部）。已检索 AC Martin、Tutor Perini、USC Viterbi 全院系媒体库、Wikimedia Commons、Openverse 与 Flickr。 | — | 2026-11-30 | — | 无 |

---

## 2. 体量（Ronald Tutor Hall）

对照 `Data/City/build/equad/plan.png` 与项目本地坐标（主轴沿方位角 `118.1°` 东南偏东—西北偏西，与 Bloom Walk 平行；形心 `(-126.9, -24.0)`，总占地 `1,811.3 m²`，总包框约 `56.04 m × 39.44 m`），由 **AC Martin Partners** 设计、**Tutor Perini** 承建（2003 动工，2005 竣工，建筑面积 103,000–116,000 GSF），地上 **5 层** + 地下 **1 层**，LA County LARIAC6 2020 LiDAR 实测总高 **`94.52 ft = 28.81 m`**（`basis: map`，OSM 标 `28.8 m`、`levels: 5`）：

1. **基座段（1 层，高约 `4.8–5.2 m`）**
   - 西北与北入口段为带细红砖水平嵌条的砂岩色现浇混凝土实墙基座，北立面设双层挑高玻璃主入口门厅；南立面为退凹式敞开柱廊与 Tutor Hall Café 落地窗，顶面外挑形成 2 层砂岩混凝土挑台与金属护栏（见 `rth_03`、`rth_18`）。
2. **中段主体（2–4 层，高约 `13–14 m`，累计至约 `19 m`）**
   - **北/东北翼（面向 Olin Hall 与 eQuad）**：偏西段大幅向外悬挑 3 层通高砂岩网格+大面积玻璃办公/实验盒体（见 `rth_05`、`rth_10`），东段退凹为红砖配砂岩水平腰线体量，两段之间以一条通高狭长玻璃楼梯间垂直切分。
   - **南翼（面向南侧庭院）**：连续红砖外墙，每层由宽砂岩混凝土腰线划分，每开间开成对深凹竖长窗（共约 5 组双窗开间）。
   - **西翼（沿 McClintock Ave）**：独特的 **外凸圆弧立面**（见 `plan.png` 西缘弧线顶点 `22–26` 及 `rth_04`、`rth_19`），由宽幅砂岩混凝土带与红砖带交替水平环绕，内嵌大幅弧形窗洞。
3. **顶层段与屋顶设备（5 层 + 屋顶机械屏障，约 `19–28.8 m`）**
   - 5 层整体退改为通长绿灰色高窗幕墙（上压厚重砂岩顶檐）；东端收为一座略高出主檐的 **阶梯状实心红砖角塔**（见 `rth_03` 右上）。屋顶居中围合有高位机械屏障墙，顶部露出 **一排 5 根醒目的浅灰白色圆锥/筒状实验室排风烟囱**（面向 eQuad 视角极为明显，见 `rth_05`）。

---

## 3. 标志性特征清单（Ronald Tutor Hall，按识别重要度排序）

1. **北立面（朝向 Bloom Walk 与 Olin Hall）悬挑的 3 层砂岩框大玻璃体量 + 中部竖向玻璃切割缝**：从 Olin Hall 和 eQuad 西侧望去，最先辨认出的是 RTH 北面二至四层整体悬挑出挑的浅砂岩网格玻璃体，其左侧以一条垂直通高玻璃槽衔接红砖体量（`rth_05`、`rth_10`）。
2. **屋顶高耸的“红砖+砂岩条带女儿墙屏障”与一排 5 根白色实验室排风烟囱**：从 eQuad 西部越过 Olin Hall 1 层报告厅远望，RTH 最顶部的红砖嵌砂岩条带高位机械屏墙以及上方整齐排列的 5 根白色排风筒是最强的天际线特征（`rth_05`）。
3. **东端两级阶梯退台的实心红砖角塔与紧邻窄玻璃缝**：面向西南广场通道的东端立面几乎无大窗，以温暖杂色红砖砌出高耸阶梯轮廓，并在砖墙水平饰以细砂岩线脚，角部配一条通高竖向采光玻璃窄窗（`rth_03`）。
4. **标志性的“杂色暖红砖 + 整体着色砂岩现浇混凝土”双主材语言**：全楼采用带微妙色差变化的 USC 校园暖红砖与整体着色的米黄色砂岩现浇混凝土（含细腻水平单皮红砖嵌线）交错分层，明显区别于周边 1960 年代 Pereira 的冷白混凝土风格。
5. **5 层通长绿灰玻璃顶层带**：全楼最上层（第 5 层）打破 2–4 层的红砖小窗节奏，以通长连续的浅绿灰色铝合金高窗收头，顶部压宽厚砂岩檐口（`rth_03`、`rth_11`）。
6. **南立面 2–4 层规整的“成对深凹竖窗”与 2 层连续砂岩挑台**：面向南侧庭院一侧，每层由水平砂岩腰线串联，2–4 层排列成对深凹暗绿框窗，下方为挑出的 2 层砂岩混凝土露台带及金属栏杆（`rth_03`、`rth_18`）。
7. **西立面沿 McClintock Ave 的大圆弧形“砂岩+红砖”水平条带塔体**：西面街景最具识别度的造型是柔和外凸的弧形立面与宽幅水平斑马条带（`rth_04`、`rth_19`）。
8. **北入口双层挑高玻璃门厅与金属立体 `RONALD TUTOR HALL` 标识**：北主入口由两根高大砂岩混凝土方柱夹持双层通高透明玻璃门厅，透出室内标志性的成串暖黄色吊灯（`rth_10`）。

---

## 4. 主色与材质（Ronald Tutor Hall，白天日光下）

| 部位 | 材质与质感 | 近似十六进制色值 | 备注 |
|---|---|---|---|
| **主体红砖墙** | 杂色暖红/砖红烧结面砖，含浅棕与暗红跳色，灰砂勾缝 | `#A45940` ~ `#B5674A` | 比 Olin 1 层砖更暖更亮，质感细腻 |
| **整体着色砂岩现浇混凝土** | 细腻清水混凝土，带暖砂岩/石灰石色调与规律分格模板缝 | `#CBB896` ~ `#D7C7A8` | 涵盖基座、腰线、门框、顶檐与北翼窗框 |
| **北翼悬挑体窗下石材/预制裙板** | 浅暖灰微纹理石材/预制板 | `#A6A5A8` ~ `#B4B3B2` | 见 `rth_05`、`rth_10` 玻璃窗下方的灰色矩形裙板 |
| **窗框与幕墙玻璃** | 浅灰/香槟灰哑光阳极氧化铝框 `#8D908C`；低辐射浅绿灰色玻璃 `#4D5E57` ~ `#627169` | 窗框 `#8D908C`，玻璃 `#4D5E57` | 日光下偏冷青绿反光，近看透光清晰 |
| **屋顶面与排风烟囱** | 屋面：浅灰白防水膜 `#CECEC6`；5 根实验室排风烟囱：哑光浅灰白 `#DCDEDB` | `#CECEC6` / `#DCDEDB` | 依据航拍与 `rth_05` |

---

## 5. 夜景

- **未查到 Ronald Tutor Hall 夜间外部实拍照片**。
- **基于日间结构与室内门厅照片的有限推断（`basis: inferred`）**：
  - 外立面无 LED 轮廓灯带与发光招牌（`RONALD TUTOR HALL` 为拉丝金属非自发光字）。
  - 夜间视觉亮点为 **北入口双层通高玻璃门厅内悬挂的一长列暖黄色松果形（PH Artichoke 风格）吊灯**（在 `rth_10` 白天玻璃反射中即可隐约见其排列），以及北翼 3 层悬挑大玻璃盒、中部竖向玻璃楼梯井与 5 层通长玻璃带的明亮室内透光；广场与庭院侧由密集的深古铜色 USC 灯柱提供暖白地面照明。

---

## 6. 可以省略的

- 混凝土基座墙面上的细微模板对拉螺栓孔与细小单皮红砖嵌条（中远景 `35–75 m` 仅以主色块/贴图法线表现即可）。
- 屋顶机械屏墙内侧被女儿墙完全遮挡的冷机、桥架与风管（仅保留外露的 5 根白色圆筒排风烟囱与屋顶屏墙轮廓）。
- 若漫游边界严格限定在 eQuad 内部，西侧 McClintock 弧形立面及南侧 Tutor Hall Café 庭院的景石、水池与桌椅可做极简体量或省略。

---

## 7. 不确定的地方

1. **东立面（直接面对 HEDCO 与 SSC 之间通道的一侧）缺少正对近照**：`rth_03` 拍到东立面斜侧，显示其大面积为无窗实心阶梯红砖墙配端角竖向玻璃条，但东侧一层低矮附房/卸货区的具体门洞细节未查到近照。
2. **夜景实拍缺失**：夜间北入口门厅与北悬挑玻璃体实际开灯比例无实拍对照。
3. **东端红砖塔顶与机械屏墙的精确高差**：LARIAC6 2020 仅提供整栋最大高程差 `28.81 m`，结合 `rth_03` 与 `rth_05` 估算 5 层主檐约 `23.5–24.5 m`、红砖阶梯角塔及屋顶屏墙约 `26.5–27.5 m`、排风烟囱顶约 `28.5–28.8 m`（`basis: photo/inferred`）。

---

## 附录 A：南/西南侧背景建筑（SSC & SSL）核查与可见性说明

### A.1 Frank R. Seaver Science Center (`bld.equad.seaver-science-center`, `SSC`, `920 Bloom Walk`)
- **基本档案**：1969 年建、1970 年落成，建筑师 **William L. Pereira & Associates**，现代主义风格，USC 历史街区贡献建筑（City of LA FEIR Appendix C-1 pp. 53–54, 167–169）。
- **体量与高度**：地上 **7 层**（下带地下室），平面矩形约 `60.22 m × 23.13 m`（主轴 `118.0°`），形心 `(-61.6, -56.4)`；LA County LARIAC6 2020 LiDAR 实测高 **`110.63 ft = 33.72 m`**（`basis: map`，OSM 标 `33.7 m`、`levels: 7`）。
- **从 eQuad 的可见性**：**从 eQuad 西北/西部（红伞露台、旧广场北侧及西南入口）可见！** 在 `pce_hed_10_flickr_equad.jpg` 中，SSC 高耸的 7 层主体与四角赤陶红砖电梯/楼梯塔、深挑水平奶白混凝土遮阳层板及屋顶百叶机械罩**直接高出 HEDCO/PCE 屋顶形成显著的南向背景天际线**；从西南入口 `(-65, 5)` 视距仅 `42 m`。从中央草坪 `(0, 0)` 基本被 PCE 挡住。
- **建筑关键特征（供背景体量建模）**：四隅通高无窗红砖塔（略高于主屋面）、每层强挑的白色华夫格（密肋空腔）水平混凝土檐板、满布金属悬窗与下固定窗、首层白色挑檐带 `FRANK R. SEAVER SCIENCE CENTER` 立体黑字与琥珀色发光天窗格（核查自 DPR-523 p.167 及 `rth_03`、`rth_14`、USC AME 外景照）。

### A.2 Seaver Science Library (`bld.equad.seaver-science-library`, `SSL`, `910 Bloom Walk`)
- **基本档案**：1969/1970 年建，同为 **William L. Pereira & Associates** 设计，与 SSC 共用 1 层玻璃门厅（DPR-523 pp. 54, 170–172）。
- **⚠️ 重大 OSM 高度数据纠错**：OSM 将 `SSL` 标为 `height: 33.7`（`levels: None`），**这是错误的**！原因是 LA County LARIAC 将 SSC 与 SSL 合并为单一多边形 `BLD_ID=473954829737` 并把 SSC 的 7 层高度（`110.63 ft = 33.72 m`）赋给了整个复合体。DPR-523 官方普查表（pp. 54, 170）明确记载 SSL 为 **地上 3 层**（十字形/阶梯矩形平面，约 `40.9 m × 36.1 m`），且在 2022 实拍照片 `pce_hed_05_viterbi_2022_pce_east_tower.jpg` 中直观验证 SSL 仅 3 层（估高约 **`14–16 m`**，`basis: photo/inferred`）。
- **从 eQuad 的可见性**：从 eQuad 中央草坪与西部喷泉完全被 Neely (`PCE`) 遮挡；**仅在东侧草坪边缘 `(12, -5)` 及东南侧 Vivian Hall 与 PCE 之间的狭窄过道 `(8, -28)` 朝南偏西方向可见**（视距约 `37–60 m`，实证见 `pce_hed_05`）。风格与 SSC 一致：粗壮红砖角墩 + 三层水平白色华夫格挑檐 + 通长玻璃窗带。

---

## 附录 B：eQuad 西/西北/西南侧 OSM 遗漏与数据差异审计

经逐一比对 `Data/City/build/equad/local.json`（OSM）、**LA County LARIAC6 (2020) LiDAR 建筑库**、**Esri 高清正射航拍** 及 **USC 官方 Concept3D 地图（map 1928）**：

1. **Olin Hall 与 Biegler Hall / HEDCO 之间无遗漏建筑**：`x ∈ [-50, -17], y ∈ [10, 60]` 为完全开敞的 **Epstein Family Engineering Plaza (eQuad) 西半区**（红伞露天桌椅平台、阶梯喷泉、花坛、人行道与乔木），不存在未绘出的咖啡馆、亭子或教学楼。Rapp Hall (`RRB`) 位于东侧 `(101.0, -39.6)`，Hughes EEB 位于西南外围 `(-134.4, -62.5)`，均不在该缺口内。
2. **OSM 遗漏的 1 处重要广场侧构筑物（需补入数据或随 Biegler Hall 建模）**：
   - **Biegler Hall 西端独立砖混通风/校徽塔**：紧贴 Biegler Hall 西山墙（`USC Viterbi` 招牌右侧），LA County LARIAC6 2020 独立登记为 `BLD_ID=202000140246`，本地坐标形心 **`(-19.9, 33.4)`**（`x ∈ [-23.0, -17.8], y ∈ [30.9, 35.7]`），占地 **`13.4 m²`**，实测高 **`30.45 ft = 9.28 m`**。外观为白色混凝土包角墩 + 深色水平金属百叶 + 顶部红砖檐口嵌金色 USC 圆形校徽，在 eQuad 西望/北望画面中极为醒目，但 **OSM 完全漏绘**。
3. **OSM 合并与高度属性错误汇总（建议后续记入 overrides/attributes）**：
   - `bld.equad.neely-petroleum`：OSM 仅命名 `Neely Petroleum Engineering (PCE)`，实际合并了 **1982 HEDCO (`HED`, 西北)** 与 **1958 Neely (`PCE`, 东南)** 两栋不同立面的建筑。
   - `bld.equad.olin-hall`：OSM 缺少 `height`（LARIAC6 实测 5 层主翼 **`22.59 m`**），且未区分东南/西北 1 层红砖翼楼仅高 **`5.90 m`**（`BLD_ID=473927829950`）以及中庭连廊高 `4.55 m`（`BLD_ID=473952830005`）。
   - `bld.equad.seaver-science-library`：OSM 错误继承了 SSC 的 `height: 33.7`，实际仅 **3 层（约 `14–16 m`）**。
   - 另顺带发现 `bld.equad.biegler-hall` 在 OSM 缺少 `height` 且拼写为 `Beigler`，LARIAC6 2020 实测高度为 **`55.55 ft = 16.93 m`**（`BLD_ID=474236829979`）。
