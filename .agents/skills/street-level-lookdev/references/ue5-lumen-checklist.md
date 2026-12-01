# UE 5.9 与 Lumen HWRT 实时渲染与下一代建筑材质避坑清单

本清单汇总本项目精细地标与城市构筑物在 UE 5.9 + Lumen Hardware Ray Tracing（Hit Lighting）下的现代 PBR 材质标准与高频渲染避坑规则。

## 0. 下一代 UE 5.9 次世代架构（MegaLights + Substrate + Nanite + 3D 视差窗）

本项目 `DefaultEngine.ini` 已全面启用 **UE 5.9 MegaLights**（`r.MegaLights.EnableForProject=True` + 前层透明高质量直接光）、**Substrate Adaptive GBuffer（2 closures/pixel）**、**RoughDiffuse** 与 **Nanite + VSM 对齐**。

重建脚本：`Tools/unreal/build_arch_materials.py`（通用次世代母材起手库）、`Tools/unreal/build_weather_materials.py`（全城 Substrate 湿路面 `M_BlkSurface` + 3D 视差背景楼 `M_BlkBuilding`）、`Tools/unreal/arch_lighting.py`（MegaLights 平滑物理灯光助手）。以下 5 个通用母材作为**基础起手库**覆盖常见建筑部位；**遇到具有独特材质语言的地标（如历史青砖灰瓦、琉璃瓦、彩绘木构、苏式水刷石浮雕、风化钢桥、大剧院金球、穿孔铝板）时，优先用 `M_Arch_TexturedPBR` 接入实拍/定制 PBR 贴图，或直接在 `/Game/USC/Materials/Arch/<asset_id>/M_Arch_<SlotName>` 定制专属 Substrate/PBR 母材**，绝不强行全城套用同一种程序化噪点！**严禁**再在已有 3D 窗框上叠用旧母材 `M_LmGlass`/`M_LmShopfront` 或给大面外墙涂 `WashNits` 假画光（旧 `M_Lm*` 仅作早期已验收地标的历史兼容）：

| 母材路径 | 适用部位 | 核心特性与关键参数 |
| --- | --- | --- |
| `/Game/USC/Materials/Arch/M_Arch_GlassClean` | 首层透明橱窗、主入口玻璃盒、餐饮盒、天桥护栏 | **原生 Substrate `SubstrateSlabBSDF` + `SubstrateWeight`（Schlick Fresnel 覆盖率权重，绝不可裸连 SlabBSDF + `MP_OPACITY` 否则 UE 5.9 Substrate 下会发黑不透！）** + 雨夜流痕波纹法线；零程序化画线 |
| `/Game/USC/Materials/Arch/M_Arch_InteriorRoom` | 中高层酒店客房、写字楼、裙房不可进入幕墙 | **世界空间真 3D 视差 Ray-Box 室内映射 + Pixel Depth Offset (`MaxDepthOffsetCm 16`) + 雨夜流痕法线**，默认 `MullionWidth = 0.0` 不与 3D 框打架；**`EV100=4.6` 雨夜实测标定：`NightRoomNits ≈ 4.5–6.5`**（客房 `~6.0`、端脊 `~3.5`、裙房大堂 `~5.8`；严禁设 `18–24` 以免 Lumen Surface Cache 向邻楼溢出白色 GI！） |
| `/Game/USC/Materials/Arch/M_Arch_PBRSurface` | 现代通用石材、拉丝阳极金属、深钢、清水混凝土 | **零假 `WashNits` 涂光**；内置平滑多频微肌理 Albedo + 粗糙度变化 + 切线法线凹凸（`SurfaceType`: `0=石材, 1=拉丝金属, 2=混凝土`），配合项目级 `RoughDiffuse` 真实承接日光与夜间实光 |
| `/Game/USC/Materials/Arch/M_Arch_TexturedPBR` | **历史砖瓦、木构、浮雕石刻、老街瓷砖、风化钢桥、定制花纹表皮** | **外部 PBR 贴图四件套（`BaseColorMap` + `NormalMap` + `ORMMap[R=AO, G=Rough, B=Metal]` + `UVTileU/V`）+ `MPC_Weather` 雨天湿润变暗与高光联动**，零假涂光，打破纯程序化表面千篇一律 |
| `/Game/USC/Materials/Arch/M_Arch_FixtureGlow` | 仅用于真正发光的灯槽、灯盘、灯笼、挑底光带、灯箱 | 自动联动 `MPC_Weather`（`DayNits / NightNits / RainNits` + 柔和灯罩边缘衰减），驱动 Lumen GI 照亮周围真 PBR 墙面（雨夜实测室内灯槽 `RainNits ≈ 20–24`、塔身立柱灯带 `~35`） |
| `/Game/USC/Materials/Arch/<asset_id>/M_Arch_<SlotName>` | **独特地标专属定制 Substrate/PBR 母材（按需自由创建）** | 如琉璃瓦双层清漆 Substrate、釉陶、金属水景、穿孔幕墙、特殊做旧木漆等；`import_asset.py` 与 `setup_street_props.py` 均原生自动识别与重导保护 |

**配套 MegaLights 真实物理 IES 洗墙灯光（`Tools/unreal/arch_lighting.py`）**：
- `clear_arch_lights(asset_id)`：安全幂等清除本栋灯光（按 `USC.ArchLight.<asset_id>` 标签隔离）；
- `add_ies_wall_washer(...)`：**严禁在近墙或圆柱上使用 `NarrowComplex_IES`**（高频同心环会在光滑石材/圆柱上打出诡异“洋葱圈”波纹且让光斑像凭空浮在半空！）；默认 `narrow_wash` 为平滑无环单瓣聚光（`source_radius=16–18 cm`），或配合 `90Degree_IES` / `180Degree_IES` 平滑光域网；外墙洗墙默认绑定 **`M_WF_NightWashFunction`**（白昼自动 0% 熄灭、夜晚点亮），且地埋上洗灯应贴地放在 **`z ≈ 0.15–0.20 m`**，让洗墙渐变自然从地面升起；
- `add_canopy_downlight_row(...)`：用平滑 `90Degree_IES` / `180Degree_IES` 在酒店落客雨棚/骑楼下打出优雅暖光池（同样默认 `night_only=True`）；
- `add_lobby_interior_fill(...)`：在透明玻璃大堂/商铺内布柔和 `RectLight`（默认绑定 `M_WF_InteriorLightFunction`）；
- **MegaLights 阴影法则**：当 `r.MegaLights.EnableForProject=True` 时，上述本地灯自动开启 `allow_mega_lights=True` + `MegaLightsShadowMethod.RAY_TRACING` + `cast_shadows=True`（带真实柔和光追接触阴影且零 VSM 队列压力，仅主太阳/月光 `DirectionalLight` 走 VSM）；对紧贴竖向装饰压条/浅凹槽的近距地埋洗墙灯可设 `cast_shadows=False` 防止压条斜切光锥，并收紧 `attenuation_m`（`8–22 m`）维持采样精度。

## 1. 透明玻璃“真通透”四要素与曲面表皮光学质控（适用于各类建筑、场馆与桥梁）

- **问题现象**：① 使用双面半透材质（如 `M_LmClearGlass`、`TLM_SURFACE_PER_PIXEL_LIGHTING`）的橱窗、旋转门、天桥/露台玻璃护栏、观景罩做成带厚度的 6 面闭合盒子时，前后两层半透面会在 Lumen 反射与重折射中剧烈互相干扰，产生满屏雪花噪点与乳白雾感；② 现实中应清透的玻璃界面（商场/展馆/影院门厅、商铺橱窗、天桥玻璃栏板、观景幕墙）错配为不透明暗玻璃、高雾度浑浊材质，或玻璃投射阴影挡黑内景、背后缺乏光照，导致白天发死、夜晚发黑发灰完全不通透；③ 非透明的金属/石材/球形曲面表皮（如大剧院金球、钢桥箱梁）法线平滑组或粗糙度失真，出现多边形棱角或塑料感。
- **正确做法**：
  - **透明玻璃界面（四要素缺一不可）**：
    1. **单层薄片清透材质与实测基准**：所有需看穿的透明玻璃（入口、橱窗、玻璃门、雨棚玻璃、天桥/露台玻璃护栏）均使用**单层薄片（Single-Sheet Quad）**，参考本项目杭州中心实测标定：`M_LmClearGlass` 取 `Roughness ≈ 0.04–0.05`、`GlassOpacity ≈ 0.10–0.15`，不建 6 面封闭厚度；玻璃边缘收口改由独立不透明金属/石材压框表达；
    2. **彻底清除内部遮挡与阴影挡光**：移除横切通高大堂的原始楼板和封死透明盒体的壳层内墙，并验证透明玻璃片不会通过不合理阴影遮挡（`CastShadow`）把后方室内或对侧景物闷死；
    3. **真实空间进深与高完成度内构**：建筑门厅与橱窗须保留真实 `2.4–7.5 m` 进深与柱廊/夹层/展陈/楼板层次，且隔窗清晰可见的结构件（扶梯、楼梯、服务台）须具真实工程厚度与收口；天桥玻璃护栏确保桥面与对侧街景清晰贯通；
    4. **克制而饱满的室内 GI 照明**：凡需要隔着玻璃看见内部的空间，优先用 2800–3000K 天花灯槽与橱窗灯箱驱动 Lumen GI 柔和照亮整个室内（见第 3 节黄金配比），确保夜晚既温暖通透又绝不泛白过曝。
  - **非透明特色表皮（曲面/球体/桥梁/石材）**：
    - 曲面与球形建筑（如球形影院、穹顶）保证足够分段与平滑法线、按实拍做真实接缝凹槽/嵌板纹理，匹配金属/阳极氧化/釉面/石材的真实高光宽度与粗糙度范围，避免低模棱角与廉价均匀反光。

## 2. 暗区与骑楼阴影禁 `<4 cm` 高金属细条

- **问题现象**：在深退骑楼、门廊阴影下放置 2–3 cm 宽的高金属度/低粗糙度收边条（如 `Metallic > 0.7`、`Roughness < 0.3`），会在像素边缘触发 Lumen 镜面飞点（fireflies）闪烁。
- **正确做法**：
  - 首层骑楼、雨棚底、橱窗框内的装饰金属优先调为低噪缎面（建议 `Metallic 0.25–0.40`、`Roughness 0.40–0.48`）；
  - 阴影内收口构件断面不小于 `4–6 cm`，避免 1–3 cm 亚像素高光细丝；
  - 建筑底部地面/骑楼石材保持哑光（`Roughness 0.50–0.60`），室内墙面保持高漫反射哑光（`Roughness 0.70–0.80`）以稳定 Lumen GI。

## 3. 各类地标昼夜双档灯光、表皮泛光与 VSM 灯光卫生（按对象身份精准打光）

- **核心风险**：① 晴天（`EV100 ≈ 13.5`）与雨夜（`EV100 ≈ 3–6`）曝光差超 200 倍；改建模或新增槽位时漏设夜景参数，或不分地标类型乱贴几根孤立硬灯条却让主体建筑、悬挑挑底、桥下空间或异形表皮整片黑死；② 滥放大量开启 `CastShadows` 的点光/面光补亮建筑，触发视口黄色告警 `[VSM] Non-Nanite Marking Job Queue overflow`。
- **按地标类型匹配夜景策略（7 类核查项，以杭州中心三层明暗实测为基准）**：
  1. **三层明暗层次基准（真材质接真光，旧 `WashNits` 仅作历史兼容）**：新楼外墙采用 `M_Arch_PBRSurface`（`Emissive = 0`）配合 `arch_lighting.py` 的 MegaLights IES 实光洗亮；室内与门厅靠 2800–3000K `M_Arch_FixtureGlow`（`RainNits ≈ 10–15 / NightNits ≈ 25–35`）+ 柔和 `add_lobby_interior_fill` 驱动 Lumen GI 自然漫射；仅维护早期 `M_Lm*` 历史资产时沿用旧三层 `WashNits` 配比（外墙 `0.4–0.8`、内墙 `2.0–3.0`）；
  2. **防雨夜发灰发平与酒店/地标身份辨识**：雨夜截图前必须验证曝光已收敛到深沉夜色（天空暗沉、建筑暖光从暗环境中跃出），绝不允许出现整屏灰白发亮像阴天、却把酒店大堂与主楼显得灰暗无力的假夜景；五星酒店须重点点亮落客挑檐 IES 星点/暖金洗光、高透温暖大堂与挺拔塔身洗墙；
  3. **悬挑挑底、架空门厅、桥下与封闭通道防过曝（`*InteriorGlow`）**：用 `M_Arch_FixtureGlow` 照亮大悬挑挑底、架空格栅吊顶与桥底廊道；**地铁口/地下通道/车库口等半封闭空间严禁同时叠加无衰减 `M_WF_MetroLightFunction` 强灯光与通用 `280 nits` 顶板**（雨夜必过曝冲白台阶墙缝），应使用独立发光槽（`DayNits ≈ 420 / NightNits ≈ 18 / RainNits ≈ 8.5`）并将通道补光灯切至 `M_WF_InteriorLightFunction` 实现雨夜自动柔和降功率；
  4. **特色表皮泛光与构筑物轮廓照明（球形影院/大剧院、历史公建、桥梁天桥、塔冠）**：按实拍还原该地标真实夜景语言——球壳/柱廊/桥塔优先用 `M_Arch_PBRSurface` + 真实 IES 洗墙光，护栏与挑底用 `M_Arch_FixtureGlow` 线光勾勒，保留高级明暗节奏对比；
  5. **镂空立体字标（`M_*SignCutout`）**：`BaseColor` 乘数保持高白（`~0.94`，禁压暗发灰），`DayNits ≈ 1600–1900`、`NightNits ≈ 50–70`，按实拍优先无黑箱浮贴；
  6. **4K/2K 精品图集、`never_stream = True` 与禁廉价重复货架贴图**：`RGB` 存 sRGB 实景门头、极简高端陈列/艺术海报或导视标识、`Alpha` 控发光遮罩（哑光背板 `0`、暖亮内景/展示窗 `110–180`、发光字面 `220–255`），同步以 `Alpha` 控制 `Roughness`；**严禁用低质感重复彩色方格货架贴图敷衍沿街商铺**，室内优先用极简几何体量 + 暖光洗墙 + 局部精致画框营造氛围；所有近景品牌图集与导视纹理导入 UE 后必须设 `never_stream = True`，放置带字 3D 面片严格锁死 `w_3d / h_3d == tile_aspect(tile)` 并先目视检查 RGB/Alpha 预览；
  7. **Nanite 与透明分件**。含真半透明材质的地标设置 `ue.split_translucency` 为真实透明材质槽名数组（例如 `["GroundClearGlass"]`，采用本栋清单中的实际槽名），并记录分件设置于 `asset.json`，以同一稳定 ID 管理不透明主体和普通透明网格。分件后核对主体实际渲染路径、玻璃透视以及地标碰撞。
  8. **夜间亮度按"预算"分配，不设统一上限（用户 2026-12-01）**：远看太亮的不是某一处灯，而是大面积的亮窗。每栋楼的个性靠"把亮度花在哪里"体现，不靠比别人更亮。三条规则：
     - **大面积要暗，小面积才能亮。** 一个发光槽的 `LitShare × LightNits`（亮窗比例乘亮度，即整面的平均亮度）不超过 `8`；整面常亮的面（`LitShare ≥ 0.8`，如大堂、媒体墙）按面积算，`LightNits` 不超过 `12`。可以"少数窗很亮"（`0.10 × 60`），也可以"多数窗微亮"（`0.60 × 12`），不能"多数窗都很亮"。
     - **每栋楼只有一个"主角"。** 从塔冠、灯带、店招、入口挑檐、媒体立面里选一处作为这栋楼夜里的识别点，它可以用到 `60–120`，但发光面积不超过所在立面的约 `2%`。其余发光件是配角，`20–40`。
     - **差异用色温、节奏和位置做。** 暖白对冷白、连续灯带对点阵、亮在顶上对亮在腰线、亮窗密对疏，这些都不占亮度预算。写 LookDev 脚本时先写一句"这栋楼夜里凭什么被认出来"，再分配数值。
     现有地标里超出预算的：杭州大酒店（`0.89 × 89`）、坤和中心（`0.96 × 58`）、杭州剧院（`0.38 × 65`）、浙江大酒店（`0.65 × 38`）、杭州大厦 A 座（`0.55 × 42`）、国大（`0.34 × 42`）、杭州中心（`0.88 × 16`）、恒隆（`0.24 × 52`）。各自返工或下一次动到 LookDev 时按本条重配，不要只把数字统一砍一刀。
  9. **室内房间材质只用在放得下房间的墙上（2026-12-01）**：`M_Arch_InteriorRoom` 在玻璃后面画假房间，按世界坐标划分。墙面至少要有一间房宽、平直或缓弯才用它。小体量和急弯的面（浙江大酒店转角那根直径 5 米多、40 个窄面拼成的圆筒）每个面各画各的房间，看上去像玻璃碎片互相穿插，这类面改用 `M_Arch_PBRSurface` 的深色玻璃面。墙面的贴图坐标来自 `FacadeGrid` 时用 `M_Arch_InteriorRoomGrid`，并让 `RoomWidth`、`RoomHeight` 等于网格的开间和层高，亮窗才会正好夹在两根肋和两条楼层带之间。
- **雨夜收敛抓拍与防日光缓存残留**：统一调用 `Tools/unreal/capture_landmark_review.py`——脚本已内置 `TimeSlice 0`、**1 帧 `r.LumenScene.SurfaceCache.Reset 1` + `r.Lumen.ScreenProbeGather.RadianceCache 0` 硬刷新**、`DirectLighting/Radiosity.UpdateFactor = 1` 极速收敛（杜绝从 `100,000 lux` 白天瞬移到 `0.45 lux` 雨夜时湿地面出现蓝色日光缓存斑块），并在 `finally` 中自动恢复全部引擎默认 CVar 与 `clear_afternoon`；UE 内置 Python 缺 Pillow 时自动调用 `uv run --with pillow` 拼图。

## 4. 右手系外法线、零 Z-fighting 与禁伪视差着色器

- **右手系外法线**：`slab / _glass_pane / _sign_quad / ring_shell` 均要求右手系 `out = (u.y, -u.x, 0)`（俯视 CCW）。禁传左手系 `(east, north)` 导致整片翻面；轴对齐构件统一用 `_box(x0, x1, y0, y1, z0, z1)` 保证外法线。
- **零共面 Z-fighting 与柱脚落地**：新增贴面/颊墙/内衬不得与原始 `slice0` 重合在 `0.000 m`（要么在实体壳跳过该边，要么错开 `≥4–8 cm`）；广场地坪上的立柱与门框下插至 `z = 0.0`。
- **禁用错向伪视差**：通用玻璃材质禁在 UV 上叠加无房间盒求交的 `CameraVector` 平移（会随视角反向漂移与接缝断层）；未精修底商用锁定窗格渐变 + 菲涅尔反射，精修旗舰首层一律用单层清玻璃 + 真实 3D 室内进深。

## 5. Interchange 重导、Glow 槽与洞口裁切隐坑

- **重导闭环顺序与生效校验**：当网格已挂载运行时组件覆材（如 `MI_Glow_*` / `MI_WF_*Glow`）时，重导 FBX 应严格按序执行：
  1. 先检测并停止 PIE（`is_in_play_in_editor()`），必要时执行 `unreal.SystemLibrary.collect_garbage()` 避免 Interchange 竞态报 `Mesh was not built`；
  2. 批处理用 `runpy.run_path(import_script)["main"](manifest_path=manifest, review_run=run_id)`。核对本次 FBX 哈希、LOD0 顶点数和有效分段。
  3. 运行本栋幂等 LookDev 脚本（如 `setup_<slug>_lookdev.py`）绑定全部 Next-Gen 材质实例与 MegaLights IES 灯光，并核实全部槽位非空；
  4. 验证最终摆放组件的墙面命中与已登记通道，独立核查地面骑行面；位置改变时重放摆放。
- **洞口裁切保护**：生成器若对某个大开口配置了 `mesh.portals` 裁切体积，在洞口内部新建后退幕墙、顶棚或栏板时须临时清空/恢复 `mesh.portals`（`try/finally`），避免新几何被静默裁空导致材质槽缺失。
- **收尾三查**：重导完成后保存全部脏包，确认 `get_dirty_content_packages()` 与 `get_dirty_map_packages()` 均为空，并运行骑行面碰撞校验（`Tools/reference/hangzhou/unreal/check_ride_surface.py`）确认无穿帮或路沿碰撞回归。
