# 武林地标建筑制作复盘

新栋开工采用双 Skill 接力：先用[地标主体建模 Skill](../../.agents/skills/landmark-modeling/SKILL.md) 完成退界净空与主体硬壳，再开新上下文用[地面层氛围与光影 Skill](../../.agents/skills/street-level-lookdev/SKILL.md) 完成 0–8 m 地面层氛围与 UE 5.9 昼夜光影精修。这里保留经验来自哪栋楼、实际验证到了哪一步，以及在杭州工程中如何复跑。**制作完成度要落实到部位。** 用户指出的室内、外窗位置和错误凹槽都属于视觉返修项。某个槽已绑定、某条射线已贯通、某段竖肋已接齐，各自只能结清对应的技术问题。

## 从现有作品能确认什么

本表中的迭代结果来自各栋原始制作记录。此次重新执行的文件、投影、取色与几何检查列在文末。资产目录检查复核了 11 个地标的源件、导出、引擎包、材质数据和对照图文件。制作记录里的通过项保留其机位、时间和版本，用户的视觉返修意见单独追踪。 [文件检查程序](../../Data/City/raw/research/wulin_landmark_models/verify_delivery_files.py)

| 实际问题与证据 | 有效做法及原因 | 可迁移的范围与尚欠的证据 |
| --- | --- | --- |
| **展览馆题名楼的前后位置。** 正面把题名楼加宽、抬高后，下檐能贴合，上檐在西斜照仍被挡。将柱脚和主檐用于定相机，把上檐留出比较，三幅照片的上檐出现同向偏差。 [原幅控制与逐轮投影](../../Data/City/raw/research/wulin_landmark_models/hall_projection_qa.json) | 用斜视拆开前伸和抬高两种解释。记录显示题名楼相对初版前移约 4.1 m，屋顶再升约 0.9 m。前后两道檐和檐底在斜侧均可读。 [逐楼交回](../../Data/City/raw/research/wulin_landmark_models/HANDBACK.md) | 可移植到塔冠、挑檐与前后双塔。适用在控制点跨越进深时。展馆背部中央玻璃体量仍含平面推定。 |
| **剧院正面露出了本应被挑檐挡住的后楼。** 东南斜照、航拍、六个柱帽和采光顶可共同控制遮挡。 [剧院逐轮记录](../../Data/City/raw/research/wulin_landmark_models/lm_hangzhou_theatre.md) | 保留有依据的后楼高度，后退并收窄上段，再调整前唇。正面恢复遮挡关系，斜面仍能读两排柱。这里最值得投入的是挑檐、柱廊和两者之间的亮暗空隙。 | 适合检查剪影与负空间。屋顶设备型号和后部窗墙的细部仍缺近照。 |
| **国大裙房与塔楼竖肋曾在楼段交接处重新起算。** 后续版本以共享转角建立连续弧长坐标，三个高度段的几何竖肋和玻璃 UV 使用同一基准。 [实际生成函数](../../Tools/blender/wulin_tower_facades.py) · [结构返工与迭代记录](../briefs/2026-11-24_gemini_master_roadmap.md) | 同一立面在模型拆段后仍能延续窗格节奏。普通窗带可程序化，街角弧面、塔冠与北侧挑空单独还原。选择先修跨段错台比给每层堆更多线脚有效。 | 1.39 m 是国大本次采用的模数。即使上下段数值完全相接，也要拿原照片核窗列起点、窗台、异常跨、转角余量。四角回看只记录模型外观。 [该轮四视角](../../Game/Saved/Setup/O-guoda-flush-4angles.jpg) |
| **杭州中心南入口 030 曾是玻璃后的一面暖墙。** 025、030 与地面图共同辨认三根柱、两组旋转门和主檐，还排除了把东北酒店雨棚套到南门的误认。 [入口取证](../../Data/City/raw/research/wulin_landmark_models/center_facade_survey.md) · [门柱、门轴与局部剖面](../../Data/City/raw/research/wulin_details/center_south_office_030_photo_fit.json) | 先移除多余背板，做门、侧返、顶、内衬和可见接待台。门外两条视线能命中台身。按相同相机采样，右侧暖墙从首轮 133/128/111 到 176/171/155，实拍为 232/218/194。 [内景源与射线](../../Art/Source/blockout/wulin_detail_review/交付索引.md) · [收尾同机位](../../Game/Saved/Views/wulin_finish/final/wulin.center.south-entrance_compare.jpg) | 几何和局部明暗都有改善。正片中门头、高窗、玻璃反射、后厅光层仍有可见差异。把室内认可留给门外主视和移动斜视，深处工作区继续标推定。 |
| **恒隆北区有真实深度的釉陶单元。** 设计图给宽 900 mm、相邻行错 450 mm。施工照与街面仰照可读金属外壳、釉陶内返及后面的玻璃或百叶。 [单元宽度、开口比例与深度估计](../../Data/City/raw/research/wulin_landmark_models/lm_hanglung_north.md) | 有图纸与斜面支撑时为内返建几何，分别给外壳、釉面和后层试材。按行控制开口率，明暗变化由真实厚度和材质共同产生。 | 本案的陶侧壁 0.24–0.37 m 是照片估计区间。外观同样呈深色的线，可能只是层间板、拼缝或阴影。用户指出的错误凹槽须用该部位自己的斜视/剖面判读。 |
| **杭州大厦 B 的背光墙曾被误判为材质太亮。** 同一机位从晴天和雨夜进入蓝调，天空仅差约 5 级，墙面却可差 71 级。 [逐帧与固定区取样](../../Data/City/raw/research/wulin_landmark_models/viewport_lighting_convergence.md) | 等真实引擎帧推进，再查同一块墙和路面的 RGB 中位数，两条路径的最终墙面相差约 1 级。这时才有条件比较石材、端柱和店窗。 | 帧数与硬件、版本和场景有关。后续还要看窗后陈列、树冠遮挡和局部洗墙。17 张照片的 56 组立面色样提供取样方法，粗糙度只列为试材范围。 [取样口径](../../Data/City/raw/research/wulin_landmark_models/facade_materials.md) |
| **原始导入和几何验收有过假通过。** 国大剖切后有 8 槽却没有 LOD0 绘制分段。桥端有过装饰横穿主体开口的情形。 [引擎收尾](../../Data/City/raw/research/wulin_detail_ue/Unreal摆放与收尾.md) · [全截面校验及反例](../../Data/City/raw/research/wulin_landmark_models/portal_check.md) | 显式三角化、过滤退化面，在引擎重开后核非空绘制分段、尺寸与组件覆材。门洞查最终导出两端的几何、踏面、整个行走截面和侧边实墙。侧向控制能检出整栋楼偏移造成的“洞心全空”。 | 曾测到百大桥端与登记门槛约差 2 mm。这是两个模型间的装配量。现场尺寸、角色碰撞、行走手感分别取证。 |
| **UE 5.9 次世代升级与浙江大酒店示范（2026-11-25）。** ① 旧版 `M_LmGlass`/`M_LmShopfront` 在 3D 窗框上叠画程序化黑线与夜景二值棋盘格、墙面涂 `WashNits` 假光；② `M_Arch_GlassClean` 初版直连 `SubstrateSlabBSDF` 在 UE 5.9 Substrate 下默认 `Coverage=1.0` 导致清玻璃发黑；③ `WindowLightNits=24` 导致背景楼向邻楼溢出过量白色 Lumen GI；④ 白天切雨夜瞬移机位时 Lumen RadianceCache 残留蓝色日光斑块；⑤ 玻璃变真正高透后，KFC 内直撞实墙的假楼梯与国大路转角 `-2.5 m` 深壁柱斜插进 KFC 立刻暴露穿帮；⑥ 近墙/圆柱误用多圈 `NarrowComplex_IES` 且绑错白天常亮的 `M_WF_InteriorLightFunction`，在晴天石墙与圆石柱中段打出诡异“洋葱圈”悬空光斑并被压条斜切；⑦ Nanite 地标的半透玻璃槽默认投射阴影引发 VSM 非 Nanite 队列压力。 [Next-Gen 母材](../../Tools/unreal/build_arch_materials.py) · [物理灯光助手](../../Tools/unreal/arch_lighting.py) · [浙江大酒店 LookDev](../../Tools/unreal/setup_zhejiang_grand_hotel_lookdev.py) · [KFC 修复近景](../../Game/Saved/Setup/O-zhejiang-kfc-fix-night-verified.jpg) | ① 全项目开启 MegaLights + Adaptive Substrate (2 closures) + RoughDiffuse + 87 个不透明静态网格 Nanite（100% fallback 保碰撞）；② `M_Arch_GlassClean` 改用 `SubstrateSlabBSDF` + `SubstrateWeight`（Schlick Fresnel 覆盖率透明）；③ 3D 视差窗标定 `MullionWidth=0` 与 `NightRoomNits≈4.5–6.5`（背景楼 `4.2`）；④ `capture_landmark_review.py` 加入 1 帧 `SurfaceCache.Reset` + `RadianceCache` 硬刷新；⑤ 拆除 KFC 死胡同假楼梯改为真实点餐柜台+3 块背光菜单屏+暖铜吊灯，并把国大路转角墙收浅至 `-0.45 m` 消除斜墙互穿；⑥ `arch_lighting.py` 弃用近墙 `NarrowComplex_IES` 改为平滑无环单瓣光束（`source_radius=16–18 cm`）、外墙洗墙切 `M_WF_NightWashFunction`（白昼熄灭）且低位落地至 `z=0.16–0.18 m`；⑦ `import_asset.py` 原生兼容 `MI_Arch_*`/`MI_WF_*` 并自动关闭半透玻璃槽 `section_cast_shadow`。 | 全部规则已沉淀至 `landmark-modeling`、`street-level-lookdev`、`ue5-lumen-checklist.md`、`import_asset.py`、`setup_street_props.py`、`arch_lighting.py` 与 `capture_landmark_review.py`，后续所有地标可直接复跑受益。 |
| **光雨互动 v5、物体滴珠分化与远景抗闪烁根治（2026-11-28）。** ① 2D 同心圆筒雨幕在俯仰/路灯下必然暴露几何筒壁断层，且雨丝材质若留高镜面或在 `SpotLight` 灯头正下方不做 $1/d^2$ 软膝保护，会在灯罩顶点炸成生硬白条，而暗区若靠自发光硬提又会失去真实光影层次；② 把天桥 `4–8 m` 连续长檐水帘照搬到小体积物体会产生滑稽的“挂冰柱/梳齿”假象，且 `6.7 m` 高路灯灯罩若用 `< 4 mm` 纯物理细条在骑手视角（`< 0.7 px`）会被硬件光栅化丢片；③ 动态移动载具/占位骑手若参与 HWRT Lumen GI / DFAO / TLAS，会在背阴路面上拖出多帧黑影残迹；④ 关闭 `r.TSR.ShadingRejection.Flickering`、压低 Lumen 时间累积至 `3` 帧、`300 m` 默认光追裁剪半径叠加远景未衰减的 `step()` 窗格、`16 cm` `PixelDepthOffset` 与 `7 cm` 滚动雨痕法线，会在 `200–500 m` 塔楼与树冠上制造严重黑闪与锯齿爬行。 [3D 雨场与滴珠生成](../../Tools/blender/make_rain_meshes.py) · [光雨 v5 材质](../../Tools/unreal/setup_rain_fx.py) · [抗闪烁配置](../../Game/Config/DefaultEngine.ini) | ① 彻底废除 2D 雨筒，改为三层 `10/24/40 m` 无缝包裹的 36,000 根真 3D 离散液态玻璃雨丝（周期严格整除 `12,000 cm` 零跳变）+ `StartDistance=0, g=0.62` 江南微湿体积雾晕托底 + 灯头高度软膝防炸白 + 100% 局部光染色；② 按汇水面积独立设计受雨细节：电瓶车用转角非对称间歇弯月面液珠（`0 km/h` 垂滴 $\rightarrow$ `25 km/h` 沿 `-ForwardWS` 气动斜吹并染尾灯红光），路灯/信号灯/设施用 `30–85 cm` 半空雾化短程琥珀檐珠（配 `~2 px` 跨距高斯抗锯齿）；③ `AHZDScooterPawn` 保留直接阴影但强制关闭全车网格 `bAffectDynamicIndirectLighting` / `bAffectDistanceFieldLighting` / `bVisibleInRayTracing`；④ 恢复 TSR 抗闪烁与历史复活、Lumen `8` 帧累积、`800 m` HWRT 半径 + FarField，并将全系建筑母材的窗框 `step()` 升级为 `fwidth` 盒滤波，在 `25–35 m` 外平滑归零高频雨痕法线与 `PDO`，叠加 Toksvig 粗糙度抬升。 | 后续 `VEH-01` 换高精电瓶车模型时仅需更新 `make_rain_meshes.py` 顶部挂点表；新做任何居民楼/地标立面严禁写裸 `step()` 硬切分格或无距离衰减的 `PixelDepthOffset` / 高频动态法线，也绝不可为治局部重影而全局关掉 TSR 抗闪烁。 |

## 三张反馈图怎样返工

| 用户指出的问题 | 下一轮制作动作 | 送审时给什么 |
| --- | --- | --- |
| 图一，内部场景欠精细 | 在原片上标出透过每扇窗/门能看见的前、中、后层。把可辨认的大件、地面与顶面放到正确深度，去掉挡住视线的重复壳。依据目标玻璃实物试透视与反射，再照亮内部重点。 | 同机位局部和一处独立斜视，标明前后遮挡与第一可见实体。真实布局无法确定的部分画出范围。 |
| 图二，外窗位置有误 | 固定好外轮廓，在窗台、窗头和两侧立边上点选原幅像素。由柱网/楼板建立同一套站点和标高，逐排核首跨、末跨、特殊窗及转角，在实际网格上回读。 | 带实拍底图的窗列叠图、有符号偏差、修前/修后及未参与对位的边。重点核窗落在正确开间和楼层。 |
| 图三，出现错误凹槽 | 从疑点向两侧追踪边线，拿另一角度、另一光照或剖面找侧返、槽底与遮挡。确认是平面色带就移除错误深度，恢复实际分格。确认是开口才建真实截面，同时裁掉横穿它的装饰。 | 同机位实拍与游戏画面、垂直于槽口的截面、斜视图。记录支持其存在、消除或深度仍待定的证据。 |

三项是用户的视觉判断。表里的成因是返工时需要检验的候选。返工登记把每项绑定到资产、构件、原片位置和对应游戏帧，保留修前版本。

## 取舍示例　国大城市广场

若用这套方法重审国大，先在广场与街角两个方向画出圆角塔楼的连续外沿、塔与裙房实际齐平的面、屋顶内退体量及北侧挑空。以标准层平面、八层平面、B–B 剖面和竣工照片共同核对。再从三处选工时，以下是下一轮制作选择，整体视觉结果仍待实拍复验。 [建筑分段与图纸来源](../../Data/City/raw/research/wulin_landmark_models/lm_guoda_city_plaza.md)

| 优先部位 | 把工时花在哪里 | 哪些可以简化 |
| --- | --- | --- |
| 街角弧屏与上下贯通的窗肋 | 在街角仰视核弧面半径、屏的起止位置、两边露出的真实窗跨，按实际曲线走 UV 和实体肋。 | 已核准的普通跨共用窗模块。只有实拍中属于同一构造的楼段才共享分格或玻璃参数。 |
| 北侧挑空与可见内景 | 在广场主视确认洞口边界、前后遮挡和侧返，从斜面确认玻璃后可见的框架及楼板。独立审查通透、亮暗和进深。 | 对玩家看不见的深部室内保留简化体量，优先制作穿过玻璃仍能辨认的几个构件。 |
| 高处玻璃顶楼及塔冠 | 从远景核顶楼内退、冠顶外沿与机电核前后层次。在可看见钢架的机位试清玻璃与内部几榀结构形成的轮廓。 | 由目标像素大小决定次要杆件的几何密度。没有照片或图纸支持的设备内构列为推定。 |

## 本项目的落地入口

- **依据与资产。** 先读[坐标与资产约定](../CONVENTIONS.md)、[本机校准](../ENVIRONMENT.md)及[地标任务书](../briefs/2026-11-23_wulin_landmarks_modelling.md)。米制 ENU 到 UE 厘米为 (100x, −100y, 100z)。已经沿 ENU 建模的地标减去其锚点一次，实例朝向 90°。原图在 `HZD_DATA_ROOT/refs/wulin`，本切片的品牌、照片使用、四种验收天气、机位数及面数/槽数约束在任务书中。
- **制作与重放。** 逐件参照[测绘分段](../../Data/City/raw/research/wulin_landmark_models/massing_parts.json)、[源清单实例](../../Art/Source/landmarks/lm_guoda_city_plaza/asset.json)及[批量生成入口](../../Tools/blender/build_wulin_assets.py)。已有建筑可设 `HZD_LANDMARK_PASS=massing` 核体量，再用 `finish` 完成细化。新资产先检查生成器对 ID、部件与材质的分派，按实物新增适配。按[基础重建说明](../../Data/City/raw/research/wulin_landmark_models/从零重建与复核.md)从清单创建母材/同名实例、导入、再配材和摆放。对有独立收尾层的建筑，先核当前在场的网格路径，对照[收尾层安装与回读](../../Data/City/raw/research/wulin_detail_ue/Unreal摆放与收尾.md)，保留现行道路/地面版本及其他资产。编辑器写入按仓库单写者约定。
- **材质选择。** 取样与做法可查[逐槽材质与回读](../../Data/City/raw/research/wulin_landmark_models/ue59_material_pipeline.md)。例如国大玻璃顶楼采用清玻璃，内部屋架可见。远塔窗与早期街角屏使用了不同方案。两块屏幕曾因彩色贴图误以法线压缩导入而变蓝紫。保存后查到组件级绑定、sRGB 和压缩设置，再看实机。天气参数与 `Glow` 处理经历过改版，读取[当前母材脚本](../../Tools/unreal/build_landmark_materials.py)、[当前摆放脚本](../../Tools/unreal/setup_street_props.py)和[版本记录](../briefs/2026-11-24_gemini_master_roadmap.md)后再选材。
- **证据与覆盖率。** 基础重放档案记载 10 栋建筑加 1 个喷泉地标，59 个有实拍的地标登记、44 个骑行观察角。多资产可共用同一曝光。一次后续收尾回读包含 35 组网格、351 个实际组件槽，最终批 28 个有原片的机位，另拍 3 张同构图雨夜材质检查。各数字对应各轮，源清单仍在更新。收尾报告的登记路线 PIE 表为未运行，后来的结构专项另记载 10/10 车辆测试。签结哪栋的外观、哪个版本的行车线，要写具体镜头和测试范围。 [基础重放记录](../../Data/City/raw/research/wulin_landmark_models/从零重建与复核.md) · [收尾回读](../../Game/Saved/Setup/WulinFinish/audit_closeout.json) · [专项路线图](../briefs/2026-11-24_gemini_master_roadmap.md)

## 本次工具验证与推广边界

| 验证 | 结果及适用边界 |
| --- | --- |
| 用实际 017 机位重算 8 个点 | 与历史存档的八组投影逐坐标相符（差小于 0.006 px）。远座石留出点仍差约 124 px。工具能重现不确定性，不能从单照消除它。 [原始控制](../../Data/City/overrides/wulin/finish_photo_controls.json) |
| 用 030 原片和三轮截图重采样 | 六个实拍区和三轮共十八个渲染区逐通道与归档一致。右侧暖墙与中柱改善，台身下折面和室外铺地仍须逐块判断。 [原始采样](../../Game/Saved/Setup/WulinFinish/030_pixel_check.json) |
| 虚构直墙，Blender 5.3 后台读回 | 样段包围盒 16 × 0.6 × 8 m，246 个三角形。三个窗面均退 0.12 m，通门贯穿，盲槽深 0.35 m，其旁墙面保持齐平。两次 OBJ 字节一致，故意重叠的坏输入被拦下并保留上次成品。 [可复跑样段](../../.agents/skills/landmark-modeling/assets/frontage.json) |
| 实体截面与取景射线的反例 | 在样段门洞内插入一片偏离四条测试射线的薄三角面，净空体检出了它。将整面墙移走，洞心仍空，相邻实墙的必需命中失败。转动样段 37° 并平移后，正确的窗面退距和净空仍可复核。 [可复跑探针](../../.agents/skills/landmark-modeling/assets/frontage-probes.json) |
| 首次接手者演练 | 一个没有项目历史的 Agent 收到虚构剧场的尺寸与照片描述，自行生成了三跨不等宽上窗和贯通门洞，并从出件回读 0.18 m 退距。给定镜头裁掉了右窗和窗顶，主挑檐的独立点差 6.40 px，缺少判挑深的斜照。交付定为体量草案。进一步按工具说明回读闭门态玻璃、前台与后墙的可见顺序，并检出离散射线漏过的 10 mm 高压条。抽掉玻璃所查的是墙体预留洞，实际开门后的通行仍待实机。 |

跨城市的整栋无人生产、自动识别特色与自动选材尚待验证。第一项值得扩展的是将真实出件的窗边与截面联到同机位残差。第二项是批量输出候选材质在同一建筑部位的正视、斜视与夜景小样。分别用窗列错位、假凹槽、反射遮住内景这三类已知失败来考核。 [离线建模与校验工具](../../.agents/skills/landmark-modeling/references/tools.md)

## 细部按尺寸选表示（2026-11-30）

试玩窗口 2132 像素宽、视场角 82° 时，一个像素在 100 米处约 8 厘米，300 米处约 24 厘米。地标通常在 150 到 400 米处被看到。比一个像素还窄的真实几何在运动中会闪，抗锯齿只能缓解；Nanite 体素化和 HLOD 自动替身都试过，前者无效，后者会把细条和标识丢掉（记录见 `Docs/research/2026-11-29-visual-stability-plan.md` 第九节）。所以在建模时就按尺寸决定：

| 细部 | 例子 | 做法 |
|---|---|---|
| 决定轮廓的大构件，宽或深 30 厘米以上 | 悬挑、雨棚、柱、大翼片、弯曲的主肋 | 始终做真实几何 |
| 0–8 米地面层的所有细部 | 门框、橱窗竖梃、招牌、灯具 | 做真实几何，玩家会贴近看 |
| 8 米以上、窄于 10 厘米的线 | 幕墙竖梃、石材分缝、百叶 | 不做几何，画在材质里 |
| 8 米以上、10–30 厘米的密集细条 | 装饰竖肋、翅片 | 近处几何加远处贴图平板两套，由生成脚本自动产出；这个工具还没做，做之前先按"画在材质里"处理或接受闪烁 |

粗糙度和金属度不随相机距离变化；不要用"远处加粗糙度"去压高光闪烁，它在黄昏掠射光下会让墙面出斑块。

