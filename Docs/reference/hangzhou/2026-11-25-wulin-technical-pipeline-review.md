# 武林街景技术管线审查与 UE 5.9 技术选型

2026-11-25 · 《杭州送外卖》· UE 5.9 Preview 2，CL 60738873

## 四项修复后的实测

- **验收工作流。** 每次尝试都绑定资产、FBX 哈希、LOD0、LookDev 重放、碰撞和两组相同机位。错楼、旧图、重复机位、跨天气复用画面、零顶点、过期 FBX、净空未过和终轮审图拒绝均会被拦下。浙江大酒店本轮 16 张原始 PNG 和两张拼图的哈希已与实际文件核对。批处理状态分支用模拟代理回归，导入、重放、截图与碰撞在真实编辑器执行。[工作流](../../Tools/workflows/batch_landmarks.py) · [回归](../../Tools/workflows/test_landmark_review.py) · [酒店收据](../../Game/Saved/Setup/landmark_reviews/lm_zhejiang_grand_hotel/690f004d0cb6427fbc46e84f62e5c90f/review.json)
- **Nanite 和清玻璃。** 杭州剧院、国大、杭州中心和浙江大酒店沿用原有地标 ID。64 个有效材质槽在首次拆分后与原件逐一匹配。保存、重开关卡后，逐栋隔离主体抓取深度，开启 Nanite 均有主体像素，关闭均为零。酒店最终首层版本共有 76,758 个三角形，其中透明窗片占 82 个。[四栋重开记录](../../Game/Saved/Setup/render-parts-reopened.json) · [酒店最终分件](../../Game/Saved/Setup/hotel-clearance-final-render.json)
- **净空和碰撞。** 交付 FBX 与生成路面的实测发现浙江大酒店沿延安路占用人行道 27.6322 m²。局部退界后重叠为零，最小间隙 0.0410 m。入口控制区的 2,053 个面和 6 m 以上的 23,558 个面逐面吻合。杭州中心 A 口的下行台阶已按室内楼梯处理，门后 43.7369 m² 地表分类已重建，骑行面 6,547/6,547 通过。八少女喷泉的池体与生成步道重叠 84.5633 m²，当前检查结果为失败。[净空实现](../../Tools/city/check_asset_clearance.py) · [首层几何核对](../../Game/Saved/Setup/hotel-clearance-geometry-diff.json) · [喷泉的阻断记录](../../Data/City/build/wulin/landmark_clearance/lm_wulin_fountain.json)
- **实拍配准。** 通用抓拍和比图按实际视口、横滚与标定主点还原画幅。两次晴天复拍的酒店入口视口参数与裁框完全相同，8 个控制点的 FBX 命中一致。相对原片标注的平均重投影残差为 5.75 px，裁框取整对本次投影的最大影响为 0.61 px。修前与修后图里，前景粗柱均比原片多遮住一部分门厅。恒隆的旧截图顶部缺失，实机复拍已补齐。[入口三栏对照](../../Game/Saved/Setup/registered-photo-replay/hotel-entry-original-before-after.png) · [控制点](../../Game/Saved/Setup/registered-photo-replay/entrance-projection.json) · [恒隆对照](../../Game/Saved/Setup/registered-photo-replay/before/wulin.hanglung-north.street-wall_compare.png)

重开关卡后的地标碰撞查询共 47/47 通过，国大 8 条、杭州中心 24 条、剧院 7 条、浙江大酒店 8 条。百大天桥 61/61 通过。杭州大厦天桥 108/117 通过，4.5 m 车道净高通过，9 条扫掠在登记的 1.2 m 人行通道内碰到两岸既有行道树。该桥保留失败状态。[六处世界碰撞记录](../../Game/Saved/Setup/reopened-landmark-world-collision.json)

以下为修复前的审查记录。

**建议保留地图数据 → Blender → Unreal 的主线，以及主体建模、地面层 LookDev 分工。下次批量做楼前，先修验收工作流、半透明玻璃的渲染路径和重导后的碰撞。** 玩家骑过一排店面时，最值得追加投入的是近景行道树、路缘积水与车轮水花，以及移动中稳定的招牌和灯光。切片以地标辨识度、还原度和骑行体验为准，帧时间可用于定位某次画面变化，本阶段没有帧率交付指标。[切片目标](../VERTICAL_SLICE.md#L8)

## 已落地的能力

- 项目配置启用 DX12/SM6、Lumen 硬件光追、前层半透明反射、虚拟阴影贴图（VSM）、MegaLights 和双闭合项的自适应 Substrate GBuffer。本机日志记录了 RTX 5080 和相关配置载入。浙江大酒店当前 FBX 的 SHA-256 与引擎重导报告吻合，报告列出全部 17 个材质槽。上层窗有视差室内，近景橱窗有单层清玻璃和实体陈列，夜间洗墙和室内灯分别控制。这套分层值得沿用。[渲染配置](../../Game/Config/DefaultEngine.ini#L19) · [建筑母材](../../Tools/unreal/build_arch_materials.py#L242) · [酒店导入记录](../../Game/Saved/Setup/G-import-lm_zhejiang_grand_hotel-reimport.json)
- 武林已经有带横坡的路面生成器、五档天气、前后轮接地查询和固定实景机位。现存地面碰撞报告为 **6,547/6,547**，含路沿、坡道、非机动车道和标线。93 份资产清单中有 84 份设置 `ue.nanite=true`，其中 11 份是地标。这个数字统计的是源清单，组件实际选择的渲染路径需要另行核实。[路面横坡](../../Tools/city/blockout/surface.py#L66) · [车轮探测](../../Game/Source/HangzhouDelivery/HZDScooterPawn.cpp#L548) · [碰撞报告](../../Game/Saved/Setup/R-ride-surface.json) · [地标队列](../buildings/wulin-landmark-queue.md#L25)

## 下次批处理前修复

### 1. 工作流能接受别栋楼的旧证据，独立审图拒绝后也能放行

我离线调用了仓库里实际的校验函数。目标填杭州中心，昼图、夜图都指向浙江大酒店同一张白天图，材质脚本也填酒店的，FBX 哈希填全零、顶点数填 0。函数返回空错误列表。原因是它只看拼图文件大小、固定位置的全区骑行报告和 Python 语法，未比对本栋的导入记录。导入报告会写真实哈希，但当前不写顶点数。另用模拟审图者连续返回拒绝，跑到返工上限后，工作流正常返回，并请求写入 `needs_review`。默认关闭独立审图时，子任务会在调度器复核前自行更新队列。[磁盘校验](../../Tools/workflows/batch_landmarks.py#L245) · [导入报告字段](../../Tools/unreal/import_asset.py#L190) · [队列写入提示](../../Tools/workflows/batch_landmarks.py#L284) · [拒绝分支](../../Tools/workflows/batch_landmarks.py#L430)

**改法。** 让导入器回读资产路径、FBX 哈希、顶点和有效分段，让抓拍器写入本次运行标识、片区、资产、天气、机位 ID 和图像摘要。调度器交叉比对，确认两套天气各有八个指定视角，完成后由它统一改队列。拒绝或缺证据时保留原因供返工。显式输入同一 ID 两次，当前还会选中它两次并进入默认并行建模。分派前去重，跨批次领取同一资产时核对已有领取者，沿用项目的单写入者约定。[选择资产](../../Tools/workflows/batch_landmarks.py#L177) · [并行建模入口](../../Tools/workflows/batch_landmarks.py#L348)

### 2. 半透明槽能使整栋建筑退出 Nanite 渲染

建模 Skill 把含透明槽的自动兼容写成通则。在项目实际使用的引擎中，Nanite 半透明支持是默认关闭的启动项。编辑器日志点名杭州剧院、国大、杭州中心和浙江大酒店，在换上酒店的新 `MI_Arch_ZhejiangClearGlass` 后也记录了警告。按本机引擎的材质审查和实例组件创建逻辑，一个不兼容的槽可使整个实例组件使用普通网格代理。酒店脚本回读的是资产上的 Nanite 开关。关掉玻璃分段投影能改变投影行为，不能单独证明主体仍在走 Nanite。日志还记录过全场 VSM 队列溢出，目前无法把它单独归因给某栋楼。[建模 Skill](../../.agents/skills/landmark-modeling/SKILL.md#L31) · [酒店升级后日志](../../Game/Saved/Logs/HangzhouDelivery.log#L3328) · [VSM 日志](../../Game/Saved/Logs/HangzhouDelivery.log#L21820) · [酒店回读](../../Tools/unreal/setup_zhejiang_grand_hotel_lookdev.py#L464) · [Epic 对两种透明路径的说明](https://dev.epicgames.com/documentation/unreal-engine/adaptive-voxelbased-order-independent-transparency-in-unreal-engine)

**改法。** 在下一栋待做建筑上，让不透明主体和透明窗片成为两个可独立渲染的网格组件，沿用同一个地标 ID。用 Nanite 可视化确认墙体、窗框和大面积幕墙主体的实际路径，再从骑手高度检查透视、反射、接缝和碰撞。当前导入器给所有 Nanite 资产设置 100% fallback。骑行面和关键门槛可继续保留原精度，纯装饰件后续再按光追轮廓和碰撞需求决定。第一轮先保持相同几何和画质，便于判断差异来自哪一项。[导入设置](../../Tools/unreal/import_asset.py#L160) · [Epic Nanite 技术细节](https://dev.epicgames.com/documentation/unreal-engine/nanite-technical-details)

### 3. 楼的净空和碰撞需要自己的检查

工作流调用首层净空检查时只传 `local.json`，检查器会使用按道路类别估计的宽度。我对同一批轮廓分别按默认参数及加 `--blockout` 复算。坤和中心到 `service-008` 的人行道余量分别是 **−1.510 m 和 −0.010 m**。杭州中心到 `service-020` 分别是 **+0.339 m 和 +1.839 m**。两种模式覆盖的道路线也不同，武林分别是 77 条与 31 条。现有实现还跳过桥梁/交通口的程序化净空校验，八少女喷泉清单按雕塑默认命令会因缺少建筑式 `anchor + parts` 而报错。[工作流调用](../../Tools/workflows/batch_landmarks.py#L222) · [宽度与道路筛选](../../.agents/skills/landmark-modeling/scripts/check_footprint_clearance.py#L137) · [喷泉生成器读取的测绘输入](../../Tools/blender/make_wulin_fountain.py#L167)

另一个风险在 UE 重导。导入器关闭全部 LOD0 分段碰撞，街道摆放脚本负责重新配置。LookDev Skill 把后一步列为按需执行。即使楼墙漏碰撞、门口出现空气墙，6,547 个地面采样也可以全绿，因为射线只查询 `blk_wulin` 的网格组件。[关闭分段碰撞](../../Tools/unreal/import_asset.py#L170) · [恢复碰撞](../../Tools/unreal/setup_street_props.py#L166) · [地面射线的对象](../../Tools/unreal/check_ride_surface.py#L44) · [重导顺序](../../.agents/skills/street-level-lookdev/SKILL.md#L61)

**改法。** 建筑用最终生成的路缘和人行道边界判断，缺数据的路单列估算依据。保持现有地面回归，并在每次重导后按资产恢复碰撞，用世界查询证明实墙会挡、登记的通道可穿、桥下或梯道能通过。桥墩支座和桥底分别测平面净距与高度，喷泉直接读取盆体测绘边界。武林收尾工具已有门洞世界射线与桥端多高度探针，适合提取后参数化。[现成的门洞与桥端检查](../../Tools/unreal/wulin_finish/validate.py#L83)

## 成像、重放与两份 Skill

| 问题 | 工作区证据 | 建议 |
| --- | --- | --- |
| 照片对比会把构图偏差算到建筑上 | 通用抓拍把横滚角固定为 0，出对照图时居中裁切。198 个登记机位中，29 个的光心在至少一个轴上偏离画面中心超过 5%。浙江大酒店斜看入口的纵向光心为 0.73085，与居中裁切相差约 23% 图高。[通用抓拍](../../Tools/unreal/capture_views.py#L48) · [裁切代码](../../Tools/make_comparison.py#L28) · [入口登记](../../Data/City/views/wulin/landmarks.json#L1090) | 把武林专用脚本已有的横滚、视场角和偏心裁切提升为共享实现。用同一张入口原片及控制点复验，然后再判断雨棚高度和入口比例。[已有实现](../../Tools/unreal/wulin_finish/cameras.py#L33) |
| 定点拼图无法证明运动中的观感，最终改动与整套图也可能不同版 | 酒店全楼八格图标为 v3，第二格还能看到旧楼梯。后来四格补图能看到新柜台，但其中一格大部分被柱面挡住。抓拍器只要求至少一个机位，固定次数抓图后即标记收敛。已有实验记录了不同天气来路产生的亮度差，日志里也有缓存开关在同一帧号下切回的情况。[全楼八格](../../Game/Saved/Setup/O-zhejiang-grand-hotel-rework-verified.jpg) · [局部终版四格](../../Game/Saved/Setup/O-zhejiang-lights-fix-night-verified.jpg) · [抓拍器](../../Tools/unreal/capture_landmark_review.py#L223) · [收敛实验](../../Data/City/raw/research/wulin_landmark_models/viewport_lighting_convergence.md#L15) | 终版绑定同一资产、图集与灯光版本。等待真实引擎帧推进，用阴面和路面固定区域的中位亮度判断收敛。另留一段按正常游戏设置骑过橱窗、转弯并切天气的短录像，查看细窗框、夜灯倒影与店招是否闪动或拖影。 |
| 同一块石材的凹凸响应可能随镜头方向改变 | 共用建筑母材把屏幕水平、垂直方向的 `ddx/ddy` 直接写成切线空间法线，缺少坐标基变换。酒店七个石材或金属槽的 `NormalStrength` 均非零。代码能确认坐标问题，运动中的可见程度仍待实机对照。[母材](../../Tools/unreal/build_arch_materials.py#L503) · [酒店实例](../../Tools/unreal/setup_zhejiang_grand_hotel_lookdev.py#L263) | 按 UV 计算高度梯度，或结合表面位置导数构造同坐标系的扰动法线。固定同一面墙与照明，转动镜头时比较世界空间法线及细纹走向。[Mikkelsen 的表面梯度研究](https://jcgt.org/published/0009/03/04/paper.pdf) |
| 只重跑酒店 LookDev 时，改过的招牌 PNG 可能仍显示旧图 | 该入口仅在 UE 纹理尚不存在时导入 PNG。专用招牌脚本才会替换已有纹理。灯光助手在缺少夜间洗墙函数时还会静默改用白天也发亮的室内函数。[图集入口](../../Tools/unreal/setup_zhejiang_grand_hotel_lookdev.py#L105) · [已有的重新导入](../../Tools/unreal/build_zhejiang_grand_hotel_sign_material.py#L67) · [灯光回退](../../Tools/unreal/arch_lighting.py#L91) | 让统一入口根据 PNG 内容变化重导，再绑定最终材质。夜间专用函数缺失时回报具体资产。昼夜重放记录图集摘要与实际灯光函数。 |

**两个 Skill 的文字建议。** `landmark-modeling` 保留实景证据、三距轮廓、开洞和确定性导出，把不同对象要检查的落地轮廓、通行体积和材质角色写清。`street-level-lookdev` 保留各建筑独立的视觉身份、人工终审和昼夜观察，把酒店的 0.45 m 转角回折、灯具安装高度、100% fallback 和图集常驻等参数标明适用条件。举例来说，招牌交付标准可以写成“从街角骑到店前，文字可读且无明显跳变”，再根据 mip 驻留证据选择性使用 `never_stream`。队列仍以“四格”定义待审，Skill 已要求昼夜各八格，两处应引用同一份验收契约。[建模条款](../../.agents/skills/landmark-modeling/SKILL.md#L28) · [LookDev 条款](../../.agents/skills/street-level-lookdev/SKILL.md#L46) · [队列定义](../buildings/wulin-landmark-queue.md#L13) · [Epic 纹理流送诊断](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-metrics-in-unreal-engine)

## 优先试验的技术

| 优先顺序 | 技术与适用范围 | 最小可见试验与采用条件 |
| --- | --- | --- |
| 1 · 骑行雨景 | **由道路几何决定积水，用 Niagara Data Channels 接车轮水花。** 当前水洼位置由世界 XY 两层噪声决定，Substrate 按遮罩横向混合湿地与积水。生成器已有横坡和到路缘的距离，前后轮也有接地探测。可离线烘一张积水与遮雨遮罩，材质、车轮查询共用，再由 Niagara 读取位置、速度和水深。湿路薄膜、明显积水分别调法线。[现有水洼代码](../../Tools/unreal/build_weather_materials.py#L93) · [Substrate 混合](../../Tools/unreal/build_weather_materials.py#L400) · [Epic Niagara Data Channels](https://dev.epicgames.com/documentation/unreal-engine/niagara-data-channels-overview) · [Lagarde 的湿表面研究](https://seblagarde.wordpress.com/2013/04/14/water-drop-3b-physically-based-wet-surfaces/) | 一段路取路拱、路缘低处和雨棚下三点。相同雨量下应看出三处差异，车轮只在实际积水处打出明显水花，反射位置与水花能对上。 |
| 2 · 骑手近景 | **Procedural Vegetation Editor、Nanite Foliage 与 UE 5.9 Dynamic Wind。** 酒店日景里街树贴着首层店面，树冠为整块多面体，树种与枝叶层次难辨。PVE 能生成分枝，Nanite Foliage 支持复用枝叶及远处体素表示，Dynamic Wind 可提供成片风场和局部响应。三个方向都带实验性质。[街树现状](../../Game/Saved/Setup/O-zhejiang-grand-hotel-rework-verified.jpg) · [Epic PVE](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine?application_version=5.9) · [Nanite Foliage](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage) · [5.9 Dynamic Wind](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes) | 先做一棵国大路或体育场路悬铃木，保留现有树种、位置和碰撞。固定机位及骑过树下时，看近处叶簇、树冠透光、远景轮廓和树后店招。通过样板后再扩到一个树种。 |
| 3 · 玻璃专项 | **UE 5.9 实验性 AVBOIT，自适应体素顺序无关透明。** 适合处理斜看时橱窗、栏板和雨粒重叠造成的前后顺序跳变。它与 Nanite 半透明是独立选项，材料也要满足合成要求。[Epic AVBOIT](https://dev.epicgames.com/documentation/unreal-engine/adaptive-voxelbased-order-independent-transparency-in-unreal-engine) | 主体与玻璃拆分后，以常规透明作基线，只在测试场景切换 AVBOIT。沿同一路径斜穿视线，比较重叠次序、肤色或招牌透色、玻璃反射与雨粒。出现可重复的画质收益后再决定项目默认值。 |
| 4 · 现在即可用于诊断 | **MegaLights 灯光复杂度视图和 TSR 时域可视化。** MegaLights 已在项目中启用。影响同一像素的灯太多时，降噪可能带来模糊或拖尾。Epic 提供逐像素查看影响灯具、光线去向的工具，适合判断玻璃倒影、密集筒灯和小字发糊的来源。[Epic MegaLights](https://dev.epicgames.com/documentation/en-us/unreal-engine/megalights-in-unreal-engine) · [Epic TSR](https://dev.epicgames.com/documentation/unreal-engine/temporal-super-resolution-in-unreal-engine?lang=en-US) | 在雨夜骑过一条底商街，定位闪动像素对应的灯具与遮挡，再调整单盏灯的照射范围。使用相同天气、曝光和骑行路径回放，保留原有夜景氛围。 |
| 5 · 下一片区再评估 | **Epic City Sample PCG 的 Shape Grammar。** 官方样例用建筑与道路语法组合模块。杭州项目可把授权改动的普通街段分成连续开间、店门、柱和收口，输入既有街边线、门洞位置与稳定 ID。武林已有 PCG 保存、重开和固定种子的验证基础。[Epic City Sample PCG](https://dev.epicgames.com/documentation/unreal-engine/city-sample-pcg-for-unreal-engine?lang=en-US) · [Shape Grammar](https://dev.epicgames.com/documentation/unreal-engine/using-shape-grammar-with-pcg-in-unreal-engine) · [项目 PCG 验证记录](../ENVIRONMENT.md#L87) | 选一段普通底商，改一次模块、手调一次入口，再重生成。门口朝向、已登记的修正与地标留空都应保住。这样才值得用来扩大地图。 |

## 建议的落地顺序

1. **先修纯离线环节。** 让错楼图、重复视角、零顶点、过期哈希、终轮拒绝及重复资产 ID 都能被识别。同一轮以权威道路边界重算下一个任务的退界。
2. **让下一个未验收对象充当完整样板。** 按队列是杭州大酒店及银泰百货。现有数据报告的小打枝巷人行道侵入约 1.16 m，先核对边界，之后做主体与玻璃分件、碰撞重放、同版昼夜图和一段正常骑行录像。浙江大酒店现存证据用于对照。[下一个待做对象](../buildings/wulin-landmark-queue.md#L33)
3. **让画面决定下一项投入。** 在同一路线上依次加入积水与一棵样板树，单项开关作对照。优先保留从车座高度就能辨认、换片区也能重建的做法。

本次审查依据是当前工作区、已安装引擎源码、既有编辑器日志和成图，以及离线执行的净空与工作流逻辑。碰撞和截图来自现存引擎记录。本次没有新采 PIE、打包版本或 GPU 帧数据，各技术试验的实际画质收益仍待按上述机位验证。
