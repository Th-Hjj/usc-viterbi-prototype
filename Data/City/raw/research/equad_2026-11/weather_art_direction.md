# USC Viterbi eQuad 天气美术指导、展示方案与雨夜技术审计

> **日期**：2026-11-30  
> **适用范围**：`L_EQuad`（USC Epstein Family Engineering Plaza，34.0205°N, 118.2890°W）  
> **参考照片库**：`E:\USCViterbiData\refs\equad\weather\`（共 10 张公开许可实拍图，已逐张目视核验；来源与 SHA-256 见同目录 `source_weather.json`）  
> **现状诊断**：阶段 1 的四档光照仅把太阳/月亮天文位置换成了洛杉矶（2026-10-25 PDT），而 `SkyAtmosphere`、`ExponentialHeightFog`、`VolumetricCloud`、`PostProcess` 调色及天空穹顶夜光色全部直接沿用杭州武林项目（`Tools/unreal/weather_presets.json` 第 3 行自注"都还没有对照洛杉矶的照片调过"），导致空场地阶段 1 截图（`Game/Saved/Setup/phase1/`）呈现明显的江南湿润灰蓝雾感、低层厚积云和偏青灰的黄昏。

---

## 一、核心结论与推荐展示组合（Executive Recommendation）

### 1.1 为什么强烈推荐 **方案 A：5 档洛杉矶经典天气（数字键 `1`–`5`）**

针对 USC 奖学金技术展示与个人作品集视频，推荐采用 **4 档地道南加干态天气 + 1 档洛杉矶冬雨夜（`rain_night`）**，共 5 档：

| 按键 | 档名（ID） | 中文名 | 建议时刻（2027-02-20 PST） | 太阳方位 / 高度 | 展示角色与情绪价值 |
| :-: | --- | --- | :-: | :-: | --- |
| **`1`** | `clear_afternoon` | 加州晴朗午后 | `14:15` | `220.03° / +35.89°` | **写实标尺 & 同机位白昼基准**：高纯度南加钴蓝天、干爽锐利硬影、暖红陶砖与米白混凝土高反差，对齐 Biegler / Vivian 实拍 |
| **`2`** | `golden_hour` | 洛杉矶金色时刻 | `17:12` | `253.42° / +5.27°` | **空间戏剧光**：WSW 低阳正好穿过 Olin Hall 与 Neely 之间的开口，斜扫草坪、喷泉水雾与 Vivian/Biegler 红砖立面，暖阳配冷蓝天光阴影 |
| **`3`** | `dusk` | 粉色棉花糖黄昏 | `17:54` | `259.35° / -3.34°` | **洛杉矶最具辨识度名片（Cotton Candy Sky）**：桃金地平线 → 玫粉/薰衣草云底 → 靛蓝天顶，同时校园橡果灯与工程实验室暖窗起亮，满月自正东升起 |
| **`4`** | `night` | 南加晴夜 | `20:30` | `281.93° / -35.44°` | **静谧校园夜景**：干爽深蓝靛天顶 + 东北方向 DTLA 暖琥珀光污染穹顶 + 满月（`Az 102.7° / Alt 31.5°`）越过 Vivian Hall + 2800K 暖灯与平静喷泉倒影 |
| **`5`** | `rain_night` | 洛杉矶冬雨夜 | `21:30` | `293.73° / -47.27°` | **引擎技术杀手锏（Showstopper）**：LA 冬季（1–2 月）典型夜雨，暖灰褐云层反光 + UE 5.9 **Substrate 双层积水/Voronoi 雨滴涟漪 + Lumen 光追湿面反射 + 玻璃雨痕 + MegaLights 软影**；同时与迁入脚本（`capture_landmark_review.py` 等）中的 `rain_night` 档名 100% 兼容 |

### 1.2 与方案 B（仅 4 档）的对比取舍

| 维度 | 方案 A（5 档：`1`–`4` 干态 + `5` 雨夜） | 方案 B1（4 档：用 `rain_night` 替换 `night`） | 方案 B2（4 档：全干态，不做雨） |
| --- | --- | --- | --- |
| **C++ 改动量** | **0 行**（`AUSCWeatherDirector` 原生支持 `1`–`9` 键） | 0 行 | 0 行 |
| **是否满足 `PROJECT.md` §6** | **超集满足**（1–4 保留全部四档，5 为加分项） | 缺少晴夜，需改 `PROJECT.md` | 满足，但浪费已迁移的雨/积水技术栈 |
| **展示视频与评委观感** | 完整起承转合：明媚南加 → 黄金斜阳 → 粉色棉花糖 → 静谧月夜 → 电影感冬雨夜高潮 | 失去南加标志性的清朗星月校园夜 | 少了最具视觉冲击力的湿砖/水洼/雨痕实时渲染高光 |
| **额外工程耗时** | **Tier 1（湿面+水洼涟漪+玻璃雨痕）：15–20 分钟**；**Tier 2（+遮雨图+3D 降雨丝）：+45–75 分钟** | 同左 | 仅干态调参约 20–30 分钟 |

> **关键策略**：`rain_night` 天然支持**分两步落地**（无工期风险）：
> - **Tier 1（立即生效，15–20 分钟）**：仅改 JSON 预设 + 10 行天空云顶反光补丁，**零新增资产**，立刻激活全场景已编译好的 Substrate 积水、Voronoi 涟漪、砖石打湿变深与玻璃竖向雨痕；效果直接对标 USC 校园雨夜实拍 `09_usc_campus_rainy_night.jpg`（雨后/小雨夜地面拉丝倒影）。
> - **Tier 2（阶段 5/6 建筑与雨棚就位后按需追加，45–75 分钟）**：用现成 C++ `UUSCPuddleFieldLibrary` 一键烘焙 `T_EQuad_PuddleShelterMask` + `T_EQuad_RainCeiling`（实跑 ~5 秒），并从 `Tools/reference/hangzhou/` 移植 3 层相机包裹 3D 液态玻璃雨丝网格（剥离杭州电瓶车代码）。

---

## 二、洛杉矶 / USC vs 杭州的大气物理与视觉差异研究

### 2.1 实测气候基线对比（NOAA 1991–2020 vs 中国气象局 1991–2020）

| 气象指标 | 洛杉矶市中心 / USC 站（NOAA 1991–2020） | 杭州（CMA 1991–2020） | 对 UE 5.9 渲染参数的直接含义 |
| --- | --- | --- | --- |
| **气候类型** | 地中海 / 半干旱过渡（`Csb`/`Csa`） | 亚热带季风湿润（`Cfa`） | LA 空气水汽含量与近地消光远低于杭州 |
| **年日照率** | **73%**（2 月 72%，10 月 73%，7–8 月 83–84%） | **~36%**（2 月 31%，10 月 40%，6 月 28%） | LA 晴日为杭州的 **2 倍**，必须呈现出“通透暴晒感” |
| **年降水量 / 降水日** | **362 mm（14.25 in） / 34.1 天** | **~1,435 mm / ~146 天** | LA 全年降水 **81% 集中在 11–3 月** |
| **冬季雨季峰值** | **2 月 3.64 in（92.5 mm，6.3 天）**；1 月 3.29 in；12 月 2.48 in（对比 10 月仅 0.58 in） | 6 月梅雨峰值 258.2 mm，全年高湿（RH 70–79%） | **2 月既是 LA 最湿润的雨季月份，也是雨后极清澈“棉花糖日落”高发季** |
| **边界层气溶胶 / 云型** | 干爽低雾；午后近海微弱逆温暖霾只在远景；秋冬常见高空冰晶卷云/高积云（4.5–7 km） | 高湿吸湿性气溶胶，低层常驻灰蓝雾与 2 km 蓬松积云 | 必须大幅下调 `MieScattering` 与 `FogDensity`，提高 `FogStartDistance` 与云底高度 |

### 2.2 USC eQuad 的四大不可替代视觉基因（逐张对照实拍核验）

1. **高饱和钴蓝天 + 干爽锐利硬影（Clear LA Afternoon）**
   - 对照实拍 `01_usc_biegler_hall_clear_afternoon.jpg`（正是 eQuad 北侧的 **Biegler Hall + Epstein Family Engineering Plaza 铭牌**）与 `02_usc_vivian_hall_clear_day.jpg`（正是 eQuad 东侧的 **Vivian Hall**）：
   - 天顶呈现极纯净的电光钴蓝，几乎看不到杭州式灰白水汽；Biegler 侧翼米白混凝土上的建筑阴影边界如刀切般锐利，暗部承接冷蓝天光，而受光面的南加红陶砖、金色校徽字与绿色灌木显得极其明艳通透。
   - **当前阶段 1 截图（`1-clear_afternoon-sw.png`）的问题**：沿用杭州 `mie_scattering_scale=0.0065`、`fog.density=0.008`（18 m 起雾）、`sky_light_intensity=1.12` 与 `2.2 km` 厚积云，把天洗成了灰白色，地面也发灰发平。

2. **暖金斜阳 × 冷蓝阴影 × 庭院穿隙光（LA Golden Hour）**
   - 对照实拍 `03_usc_campus_golden_afternoon.jpg`（USC 校园红砖步道午后低阳）与 `04_la_sunset_coral_clouds.jpg`（LA 11 月真实未修图日落云底）：
   - 干燥大气下，低角度阳光（`5°–7°`）把 USC 红陶砖和树干染成滚烫金橙，同时没有厚雾散射冲淡暗部，阴影里依然保有极强的冷蓝色温反差。
   - **阶段 1 截图（`2-golden_hour-sw.png`）的问题**：杭州 `mie=0.0155` + `fog.density=0.010` 造成大片混浊米黄雾墙，且 `lens_flare_intensity=0.12` 产生了明显的绿色六边形镜头鬼影。

3. **标志性“粉色棉花糖黄昏”（LA Cotton Candy Dusk）**
   - 气象物理成因：秋冬（10–2 月）太平洋锋面过境冲刷掉盆地尘霾，干燥洁净空气强化瑞利散射（短波蓝紫）与低太阳米氏/透射（长波红橙）在高空薄卷云/高积云（4–7 km）底面的叠加，形成 **金桃红地平线 → 珊瑚玫粉 → 薰衣草紫 → 深钴蓝天顶** 的经典渐变（实拍 `05_la_cotton_candy_sunset_glass.jpg` 与 `06_la_twilight_belt_of_venus.jpg`）。
   - **阶段 1 截图（`3-dusk-sw.png`）的问题**：杭州黄昏把 `sky_luminance_factor` 设为 `[0.38, 0.80, 1.00]`（红通道被砍掉 62%！），配合 `fog.density=0.016`、`fog.inscattering=[0.18, 0.24, 0.34]` 和 `color_saturation=0.92`，把洛杉矶最迷人的粉色黄昏压成了阴沉的江南铁青色雾天。

4. **不对称 DTLA 城市光穹 + 暖琥珀校园灯 + 冬季暖褐雨夜（Clear Night & Winter Rainy Night）**
   - 对照实拍 `07_la_dusk_dtla_skyglow.jpg`（距 eQuad 东北仅 3.5 km 的 Downtown LA 天际线）、`08_usc_campus_clear_night.jpg`（USC VKC 塔与水池晴夜）与 **`09_usc_campus_rainy_night.jpg`（USC 校园真实雨夜！）**、`10_la_rainy_night_sidewalk_reflections.jpg`（DTLA 雨夜湿混凝土地面）：
   - **晴夜**：天顶深靛蓝偏黑，但**东北方向（DTLA，方位约 `35°–45°`）**存在明显的暖琥珀-玫瑰色城市光害穹顶，西南太平洋方向更暗；校园内以 **2700K–3000K** 经典深铜橡果柱灯照亮树冠底部与建筑拱廊，水面拉出垂直暖金光柱。
   - **冬雨夜（核心发现）**：从 `09_usc_campus_rainy_night.jpg` 实拍可见，洛杉矶雨夜的云层绝非死黑，也非杭州那种冷青色，而是**被整个洛杉矶盆地 Bortle-9 城市灯光向上照亮的暖灰褐/暖烟 taupe 低云顶**！校园橡果柱灯在细雨薄雾中自带柔和暖晕，湿润的铺装表面将每盏暖灯拉伸成金色倒影光带，树冠暗剪影勾勒出极强的电影纵深感。

### 2.3 eQuad 空间朝向与日期选择分析（为什么建议从 `2026-10-25 PDT` 切到 `2027-02-20 PST`）

根据 `Data/City/build/equad/local.json` 实算，USC 校园路网相对真北顺时针旋转约 **30°**，围合 eQuad 原点 `(0, 0)` 的主要建筑方位区间如下：
- **Biegler Hall（北偏东）**：长立面朝 **SSW（~210°）** 直面广场。
- **Vivian Hall（东偏南，`Az 58°–181°`）**：长立面朝 **WNW（~300°）** 直面广场。
- **Neely Petroleum Engineering（南偏西，`Az 170°–280°`）**：低矮体量位于南侧，其北偏西与 Olin Hall（`Az 270°–322°`）之间在 **WSW（~250°–265°）** 形成天然开阔通道！

对比两个满月候选日期的天文几何与气象合理性（已由项目同源 Meeus 星历算法精确校验）：

| 候选日期 / 时区 | 午后晴天 Sun Az/Alt | 金色时刻 Sun Az/Alt | 黄昏 Sun Az/Alt & 满月 | 晴夜满月 Az/Alt (照亮) | 气候真实性 & 工程契合度 |
| --- | --- | --- | --- | --- | --- |
| `2026-10-25`（PDT, `UTC-7`，现用） | `14:30`: `215.0° / 36.5°` | `17:30`: `250.3° / 6.7°` | `18:19`: `257.2° / -3.2°`（月高 `7.0°`） | `21:00`: `96.7° / 39.3°` (`99.8%`) | WSW 日落穿隙角度好；但 10 月 LA 几乎不下雨（0.58 in），且时区 `-7` 与 C++ 默认 `-8` 不一致 |
| **`2027-02-20`（PST, `UTC-8`，推荐）** | **`14:15`: `220.0° / 35.9°`** | **`17:12`: `253.4° / 5.3°`** | **`17:54`: `259.4° / -3.3°`（满月 `100%` 刚在正东 `Az 80.2° / Alt +1.1°` 升起！）** | **`20:30`: `102.7° / 31.5°` (`99.9%`)** | **五全其美**：① 2 月是 LA 全年最湿润月份（3.64 in），冬雨夜+雨后极清澈棉花糖日落同季成立；② 午后 `220°` 对 Biegler（`210°` 朝向）形成更立体 3/4 侧光；③ 日落 `253°–259°` 更精准穿过 Olin–Neely 开口直照 Vivian 与喷泉；④ 全年 PST `UTC-8` 对齐 C++ `TimezoneOffsetHours = -8.0f` 默认值；⑤ 不影响 `USC.Weather.LosAngelesEphemeris` 单元测试（该测试传固定参数） |

---

## 三、仓库天气与雨景管线技术审计（Codebase Technical Audit）

### 3.1 预设数量与快捷键绑定（`AUSCFlyPawn` / `AUSCWeatherDirector`）

- **`AUSCFlyPawn`**（`Game/Source/USCViterbi/USCFlyPawn.h/.cpp`）：不拦截数字键，仅处理滚轮调速、`N` 穿墙、`LeftShift` 加速及继承自 `ADefaultPawn` 的 WASD/EQ 飞行；注释明确写明数字键、`T`、`[` `]` 归 `AUSCWeatherDirector`。
- **`AUSCWeatherDirector::Tick()`**（`Game/Source/USCViterbi/USCWeatherDirector.cpp:881–891`）：
  - 原生硬编码了 `NumberKeys[] = { One, Two, Three, Four, Five, Six, Seven, Eight, Nine }`，自动遍历 `Presets.Num()` 绑定数字键 `1`–`9` 并调用 `SetWeather(Presets[Index].Name)`（默认 5 秒平滑插值，支持中途无缝切档）。
- **`setup_weather.py`**（第 569 行）：自动把 `weather_presets.json` 中 `presets` 字典的全部条目按顺序写入 `director.presets`。
- **结论**：**支持 5 档（`1`–`5` 键）无需任何 C++ 改动或重编译**，仅需修改 `Tools/unreal/weather_presets.json` 并重跑 `setup_weather.py` 即可生效。
- **兼容性红利**：仓库中大量迁入脚本仍写着 `rain_night`（`capture_landmark_review.py`、`capture_regression_views.py`、`far_card_shots.py`、`flicker_probe.py`、`Tools/workflows/landmark_evidence.py`、`audit_pbr_calibration.py` 以及三份 `.agents/skills/`）。把第 5 档命名为 **`rain_night`** 可直接恢复整套 LookDev/回归验证管线的开箱兼容性！

### 3.2 湿面 / 积水 / 降雨能力现状盘点（已就绪 vs 缺口）

#### A. 已编译且**开箱即用**的能力（只需在 JSON 填入 `wetness > 0` / `rain_intensity > 0` 即刻生效）

| 模块 / 资产 | 路径 | 当前状态与实测能力 |
| --- | --- | --- |
| **UE 5.9 渲染管线配置** | `Game/Config/DefaultEngine.ini` | 已开启 `r.Substrate=True`（2 closures/pixel 双层积水）、`r.Lumen.HardwareRayTracing=True` + Hit Lighting（湿面精准光追反射）、`r.MegaLights.EnableForProject=True`（百盏局部灯软光追阴影）、`r.EyeAdaptation.CachedLightingPreExposure=7`（覆盖 EV 14 晴日到 EV 3–4.6 雨夜） |
| **天气参数集 & 天文材质** | `/Game/USC/Materials/MPC_Weather`、`/Game/USC/Weather/MPC_WindRain`、`MPC_Celestial`、`M_USC_CelestialSky` | 已全部生成并保存；`AUSCWeatherDirector` 每帧更新 `Wetness`、`RainIntensity`、`RainStreakDensity`、`NightLights`、`NightEmissiveScale`、`InstantWind`、`WetnessWind`、`CameraVelocity`、`RainAdvectionOffset`、`DripClock` |
| **双层 Substrate 地面母材** | `/Game/USC/Materials/Blockout/M_BlkSurface`（及 `MI_TempGround`） | **已完整编译！** 内置 7 类城市地面微结构 + 湿态变暗/降糙 + 砖缝蓄水 + **Substrate 顶层水膜（IOR 1.333, F0=0.022）** + **3×3 Voronoi 动态雨滴涟漪** + 风致毛细波纹 + Toksvig 远景抗闪烁。无遮雨贴图时走 `build_weather_materials.py:1442–1446` 的程序化 2 倍频噪声水洼分支，**零新增资产即可立即出湿砖与动态涟漪** |
| **建筑主母材库（6 套）** | `/Game/USC/Materials/Arch/M_Arch_{PBRSurface, TexturedPBR, GlassClean, InteriorRoom, InteriorRoomGrid, FixtureGlow}` | **已全部编译并通过 `weather_shader_contract.py` 接入 `MPC_Weather`！** 走无贴图开阔天空分支（`OPEN_SKY_RAIN_EXPOSURE_HLSL`）：墙面自动湿态变暗（`×0.65–0.68`）降糙（`×0.44`）、棚底法线自动防湿（`N.z < -0.22` 保持干燥）、清玻璃与视差窗内置 **风调制的动态竖向雨痕法线（25 m 外自动平滑归零防闪烁）**、`M_Arch_FixtureGlow` 原生支持 `RainNits` |
| **白模建筑母材** | `/Game/USC/Materials/Blockout/M_BlkBuilding` | 已编译并接入 `CAL-02` 湿墙变暗 + 玻璃降糙 + 3D 视差夜窗自发光 |
| **C++ 遮雨与水洼烘焙器** | `Game/Source/USCViterbi/USCPuddleField.h/.cpp` | 已完整编译并注册蓝图/Python 接口：`BakePuddleAndShelterMask()`（5 射线斜雨遮蔽）与 `BakeRainCeilingAndEavesDrips()`（1024×1024 3D 屋顶高度图 + 屋檐滴水点提取） |
| **道具/构筑物天气统一脚本** | `Tools/unreal/setup_unified_weather_response.py` | 已改名至 `/Game/USC/`，阶段 5 道具/植被到位后可直接运行 |

#### B. 当前被关闭或尚未生成的组件（明确缺口与处理方式）

| 缺口项 | 现状 | 何时需要 | 处理方式与工作量 |
| --- | --- | --- | --- |
| **1. 降雨粒子/雨丝网格** | `/Game/USC/Weather/` 下尚未导入。**注意：杭州雨景并非使用 Niagara**（`setup_puddle_splash.py` 的 Niagara 仅用于电瓶车水花，本项目已删），而是使用 Blender 生成的 **3 层相机包裹 3D 液态玻璃雨丝网格**（`SM_RainField_Close/Street/Vista` 共 36,000 根离散丝）+ `SM_RainGroundSplashes` + `M_RainFilament_Glass` | **仅 Tier 2 需要**（Tier 1 靠地面涟漪+玻璃雨痕+湿面反射即可成立） | 从 `Tools/reference/hangzhou/blender/make_rain_meshes.py` 与 `unreal/setup_rain_fx.py` 精简移植（删去电瓶车与杭州灯具滴水，只保留 3 层雨丝 + 地面微溅 + 可选屋檐滴水），约 **35–60 分钟** |
| **2. 3D 遮雨与水洼贴图** (`T_EQuad_PuddleShelterMask`, `T_EQuad_RainCeiling`) | 尚未烘焙；因此各材质目前走开阔天空分支，雨棚/挑檐下会同样打湿 | **阶段 5/6 建筑与雨棚就位后再烘**（空场平面无遮挡物可烘） | 调一次 `UUSCPuddleFieldLibrary::BakePuddleAndShelterMask` + `BakeRainCeilingAndEavesDrips`（约 5 秒 C++ 烘焙）→ 转 PNG 导入 UE → 重跑 `build_weather_materials.py` & `build_arch_materials.py`，全场景材质**自动切入 3D 遮雨分支**，约 **10–15 分钟** |
| **3. 夜间光函数材质** (`M_WF_NightWashFunction`, `M_WF_InteriorLightFunction`) | `/Game/USC/Materials/EQuadDetail/` 下尚未创建。**高优先度阻断项**：`arch_lighting.py:64–77` 对两者做硬校验，缺失直接抛 `RuntimeError`！晴夜与雨夜的所有建筑实灯都依赖它们 | **阶段 4 样板楼布灯前必做**（晴夜与雨夜共用） | 在 `build_weather_materials.py` 或新脚本里补 ~60 行构建器生成这两张简单 MPC LightFunction 材质（`NightWashFunction = smoothstep(0.05, 0.85, NightLights) * NightEmissiveScale`；`InteriorLightFunction` 按白昼/夜档缩放），约 **10 分钟** |
| **4. 广场本地灯具（校园橡果柱灯/喷泉灯）** | `setup_weather.py` 在缺少 `blockout.json` 时跳过局部灯；且硬编码颜色仍为杭州钠灯（`setup_weather.py:54–56`） | **阶段 5 广场设施** | 将 USC 橡果灯位置写入广场布局数据，把色温调为南加校园 **2800K–3000K** 暖金（对照 `08_usc_campus_clear_night.jpg`） |
| **5. 天空穹顶定向 DTLA 光害 + 雨云顶反光** | `M_USC_CelestialSky`（`build_weather_materials.py:1126–1133`）目前是各向同性杭州 CBD 灰粉光穹，且 `RainInt > 0.69` 时归零 | **阶段 1 复调 / 阶段 7** | 在 `CELESTIAL_SKY_CODE` 里加 12 行 HLSL：晴夜加 NE 方位（`(+0.60, -0.80)`）DTLA 暖琥珀光穹波瓣；雨夜加 `(1 - clearMask) * nightMask` 暖灰褐云顶反光，约 **10 分钟**（无需重编译 C++） |
| **6. 动态时间流逝曲线 (`T` / `[` `]`)** | `USCWeatherDirector.cpp:1409–1448` (`ApplyDynamicCelestialLighting`) 仍硬编码杭州湿润 Mie/Fog 数值 | **可选（仅当需用 `T` 录延时摄影时）** | 将 C++ 内的 `MieScale`、`ClearDensity`、`ClearFogIn` 改为 LA 干爽曲线并编译编辑器，约 **15 分钟**（纯按键切 `1`–`5` 预设不经过此函数） |

### 3.3 工程投入估算汇总

| 实施路径 | 具体步骤 | 预计耗时 | 产出效果 |
| --- | --- | :-: | --- |
| **Step 1：LA 5 档天气 + Tier 1 湿面雨夜（推荐立刻/阶段 1 尾声先做）** | ① 更新 `weather_presets.json` 为下节 5 档 LA 数值（`2027-02-20 PST`）；② `setup_weather.py` 调高云层（`4.8 km / 2.2 km`）与 LA `SkyAtmosphere` 地表反照率/米氏分布；③ `build_weather_materials.py` 升级 `M_USC_CelestialSky`（NE DTLA 光害 + 雨夜暖褐云顶）并补建 2 个 `M_WF_*LightFunction`；④ 重跑脚本并抓拍 5 档验证 | **25–35 分钟** | 彻底告别杭州灰雾感；5 档完整跑通（含加州钴蓝晴日、LA 金色时刻、粉色棉花糖黄昏、DTLA 光害满月晴夜、Substrate 水洼涟漪冬雨夜） |
| **Step 2：Tier 2 完整雨丝与 3D 遮雨（阶段 5/6 建筑与雨棚就位后做）** | ① C++ 烘焙 `T_EQuad_PuddleShelterMask` + `T_EQuad_RainCeiling` 并重编译天气/建筑母材；② 精简移植 `make_rain_meshes.py`（3 层雨丝+地面微溅）+ `setup_rain_fx.py`；③ 调校雨丝与 eQuad 橡果灯雾晕融合 | **45–75 分钟** | 建筑挑檐/连廊下真实干爽过渡 + 36,000 根 3D 液态玻璃雨丝穿过校园暖灯光锥 + 广场水洼微溅 |
| **Step 3（可选）：`T` 键 24 小时动态延时同步 LA 曲线** | 更新 `USCWeatherDirector.cpp:1409–1448` 并编译 | **15 分钟** | 录一镜到底 24 小时太阳轨迹延时同样保持 LA 干爽通透感 |

---

## 四、UE 5.9 物理参数改动建议（杭州现值 → 洛杉矶目标值）

### 4.1 全局装置级调优（`Tools/unreal/setup_weather.py` & `build_weather_materials.py`）

| 装置 / 材质 | 参数 | 杭州沿用现值 | 洛杉矶 / USC 目标值 | 物理与视觉依据 |
| --- | --- | --- | --- | --- |
| `weather_sky_atmosphere` | `ground_albedo` | `(92, 88, 85)` | **`(118, 102, 86)`** | 南加浅米色混凝土 + 红陶砖地表反照率更暖更高 |
| `weather_sky_atmosphere` | `mie_exponential_distribution` | `1.5` km | **`1.1`** km | 更薄的沿海逆温气溶胶层，高空天顶迅速转为深钴蓝 |
| `weather_sky_atmosphere` | `mie_anisotropy` | `0.80` | **`0.76`** | 保持低阳柔和光晕而不过度向前冲白 |
| `weather_clouds` | `layer_bottom_altitude` / `layer_height` | `2.2` km / `5.5` km | **`4.8` km / `2.2` km** | 把杭州低矮蓬松积云改为 LA 标志性中高空薄高积云/卷云，专为棉花糖日落充当“粉橙画布” |
| `weather_fog` | `volumetric_fog_scattering_distribution` | `0.62` | **`0.55`** | 减少晴日/晴夜过度夸张的灯下雾锥，保留雨夜温柔光晕 |
| `M_USC_CelestialSky` | `nightZenith` / `nightHorizon` | 均匀 `(0.06,0.09,0.16)` / `(0.46,0.42,0.44)` | 天顶 `(0.035,0.055,0.12)`；NE 方向（DTLA, `float2(0.60,-0.80)`）地平线 `(0.58,0.40,0.28)`，SW 太平洋方向 `(0.22,0.21,0.28)`；雨夜加 `(1-clearMask)*nightMask` 暖褐云顶 `(0.26,0.22,0.19)` | 还原实拍 `07_la_dusk_dtla_skyglow.jpg` 的方向性 DTLA 光害与 `09_usc_campus_rainy_night.jpg` 的暖褐雨云天幕 |

### 4.2 五档预设逐项参数对照表（`Tools/unreal/weather_presets.json`）

> 基准地点：`site = { latitude_deg: 34.0205, longitude_deg: -118.289, timezone_offset_hours: -8.0 }`，基准日期：`2027-02-20`（PST，100% 满月，LA 雨季峰值月）。  
> `NightEmissiveScale` 严格遵守 `AUSCWeatherDirector::EvaluateNightEmissiveScale(EV) = clamp(2^((EV - 6.4) * 0.85), 0.30, 1.0)`。

| 参数 | `1: clear_afternoon`（现 → **LA**） | `2: golden_hour`（现 → **LA**） | `3: dusk`（现 → **LA 棉花糖**） | `4: night`（现 → **LA 晴夜**） | `5: rain_night`（**新增 LA 冬雨夜**） |
| --- | --- | --- | --- | --- | --- |
| `local_hour` (PST) | `14.5` (PDT) → **`14.25`** (`14:15`) | `17.5` (PDT) → **`17.20`** (`17:12`) | `18.4` (PDT) → **`17.90`** (`17:54`) | `21.0` (PDT) → **`20.50`** (`20:30`) | **`21.50`** (`21:30`) |
| 太阳方位 / 高度 | `215.0°/36.5°` → **`220.0°/35.9°`** | `250.3°/6.7°` → **`253.4°/5.3°`** | `257.9°/-4.2°` → **`259.4°/-3.3°`** | `280.1°/-36.4°` → **`281.9°/-35.4°`** | `293.7°/-47.3°`（主光切为云顶漫反射 `Az 200° / Alt 62°`） |
| `key_light.lux` | `100000` → **`105000`** | `100000` → **`95000`** | `100000`（`direct: false`） | `100000`（`direct: false`） | **`0.38`**（`direct: true`, `atmosphere_sun_light: false`） |
| `key_light.color` | `[1, 0.985, 0.96]` → **`[1, 0.975, 0.935]`** | `[1, 0.985, 0.96]` → **`[1, 0.94, 0.86]`** | `[1, 0.985, 0.96]` → **`[1, 0.95, 0.90]`** | `[1, 0.985, 0.96]` | **`[0.88, 0.84, 0.80]`**（暖灰褐云顶漫射） |
| `source_angle_deg` | `0.55` → **`0.53`** | `0.80` → **`0.65`** | `0.80` | `0.80` | **`24.0`**（极柔阴雨天顶影） |
| `volumetric_scattering` | `0.22` → **`0.08`** | `0.14` → **`0.16`** | `0.0` | `0.0` | **`0.10`** |
| `sky_light_intensity` | `1.12` → **`0.90`** | `1.10` → **`0.88`** | `0.95` → **`0.90`** | `0.95` → **`0.85`** | **`0.88`** |
| `lower_hemisphere_color` | `[0.052,0.050,0.048]` → **`[0.062,0.050,0.040]`** | `[0.050,0.042,0.034]` → **`[0.068,0.046,0.032]`** | `[0.048,0.036,0.026]` → **`[0.058,0.042,0.036]`** | `[0.040,0.034,0.028]` → **`[0.048,0.038,0.026]`** | **`[0.055, 0.042, 0.028]`** |
| `mie_scattering_scale` | `0.0065` → **`0.0034`** | `0.0155` → **`0.0085`** | `0.0075` → **`0.0062`** | `0.0065` → **`0.0038`** | **`0.0045`** |
| `rayleigh_scattering_scale` | `0.0331` → **`0.0355`** | `0.0331` → **`0.0365`** | `0.0331` → **`0.0380`** | `0.0331` → **`0.0355`** | **`0.0331`** |
| `sky_luminance_factor` | `[1,1,1]` → **`[0.92, 0.98, 1.12]`** | `[1,0.98,1]` → **`[1.06, 0.94, 1.08]`** | `[0.38,0.80,1.00]` → **`[1.28, 0.84, 1.18]`** | `[1, 1, 1]` | **`[1.0, 1.0, 1.0]`** |
| `fog.density` | `0.008` → **`0.0022`** | `0.010` → **`0.0036`** | `0.016` → **`0.0052`** | `0.012` → **`0.0045`** | **`0.0095`** |
| `fog.height_falloff` | `0.11` → **`0.22`** | `0.11` → **`0.18`** | `0.09` → **`0.15`** | `0.09` → **`0.15`** | **`0.048`** |
| `fog.start_distance_cm` | `1800` → **`7500`** | `1400` → **`4500`** | `1500` → **`3500`** | `1500` → **`3000`** | **`600`** |
| `fog.max_opacity` | `0.85` → **`0.45`** | `0.88` → **`0.55`** | `0.88` → **`0.60`** | `0.85` → **`0.55`** | **`0.82`** |
| `fog.extinction_scale` | `0.29` → **`0.10`** | `0.39` → **`0.18`** | `0.325` → **`0.18`** | `0.30` → **`0.18`** | **`0.34`** |
| `fog.albedo` | `[0.95,0.94,0.92]` → **`[1.0,0.96,0.90]`** | `[1.0,0.95,0.88]` → **`[1.0,0.90,0.84]`** | `[0.88,0.93,1.0]` → **`[1.0,0.86,0.92]`** | `[0.92,0.93,0.96]` → **`[0.98,0.93,0.88]`** | **`[0.96, 0.92, 0.88]`** |
| `fog.inscattering` | `[0, 0, 0]` | `[0, 0, 0]` | `[0.18,0.24,0.34]` → **`[0.24, 0.16, 0.28]`** | `[0.06,0.07,0.10]` → **`[0.085, 0.072, 0.082]`** | **`[0.48, 0.41, 0.35]`**（暖褐云雾光） |
| `clouds` | `true`（高空薄絮云） | `true`（珊瑚高云） | `true`（棉花糖高云） | `false` | `false`（阴雨云顶由雾+天空穹顶呈现） |
| `moon_visibility` | `1.0` | `1.0` | `1.0` | `1.0` | **`0.0`** |
| `exposure_ev100` | `13.1` → **`13.3`** *(注1)* | `11.2` → **`11.4`** | `6.5` → **`6.8`** | `5.2` → **`5.2`** | **`4.6`** |
| `grade.white_temp` | `6250` → **`6500`** | `6150` → **`6700`** | `6350` → **`6500`** | `6250` → **`6050`** | **`5900`** |
| `grade.bloom_intensity` | `0.45` → **`0.38`** | `0.68` → **`0.58`** | `0.72` → **`0.68`** | `0.70` → **`0.65`** | **`0.74`** |
| `grade.lens_flare_intensity` | `0.0` | `0.12` → **`0.0`** *(去绿鬼影)* | `0.0` | `0.0` | **`0.0`** |
| `grade.color_saturation` | `1.04` → **`1.06`** | `1.06` → **`1.10`** | `0.92` → **`1.10`** | `0.98` → **`1.02`** | **`1.04`** |
| `grade.color_contrast` | `1.03` → **`1.06`** | `1.04` → **`1.06`** | `1.04` → **`1.05`** | `1.04` → **`1.06`** | **`1.07`** |
| `grade.color_gain_shadows` | `[1,1,1]` → **`[0.97,0.99,1.04]`** | `[0.99,1,1.01]` → **`[0.96,0.98,1.05]`** | `[0.98,0.99,1.02]` → **`[0.98,0.97,1.05]`** | `[0.98,0.99,1.02]` → **`[0.97,0.99,1.04]`** | **`[0.96, 0.98, 1.03]`** |
| `grade.color_gain_highlights` | `[1.03,1,0.96]` → **`[1.04,1,0.95]`** | `[1.05,1,0.93]` → **`[1.07,0.99,0.90]`** | `[1.04,0.99,0.93]` → **`[1.06,0.98,0.94]`** | `[1.04,0.99,0.93]` → **`[1.05,0.99,0.92]`** | **`[1.06, 0.99, 0.91]`** |
| `wetness` / `rain_intensity` | `0.0` / `0.0` | `0.0` / `0.0` | `0.0` / `0.0` | `0.0` / `0.0` | **`0.95` / `0.55`** *(注2)* |
| `rain_streak_density` | `0.0` | `0.0` | `0.0` | `0.0` | **`0.65`** |
| `night_lights` / `night_emissive_scale` | `0.0` / `1.0` | `0.0` / `1.0` | `1.0` / `1.0` | `1.0` / `0.49` | **`1.0` / `0.35`** |
| `wind` (from_az / speed / gust) | `255° / 3.2 / 0.4`（午后海风） | `255° / 2.6 / 0.35` | `260° / 1.8 / 0.3` | `45° / 1.2 / 0.25`（夜间陆风） | **`175° / 5.5 / 1.0`**（LA 冬雨南风） |
| 局部灯（街/广场/树冠/喷泉 lm） | `0` | `0` | `12000 / 6500 / 3800 / 8500` (`haze 0.40`) | `15500 / 8500 / 4500 / 9500` (`haze 0.45`) | **`17500 / 9500 / 5200 / 10500` (`haze 0.85`)** |

> - **注 1（`EV100 = 13.3` vs 13.1）**：若后续启用 `audit_pbr_calibration.py`，同步将合同中的 `clear_afternoon` 曝光基准更新为 `13.3`（或保留 `13.1` 并将 `key_light.lux` 维持 `92000`），避免浅色米白混凝土高光发白。
> - **注 2（`rain_intensity` 双模式）**：若想要**正在下着清爽冬雨**（雨滴涟漪活跃 + 玻璃雨痕明显 + Tier 2 雨丝飘落），取 `rain_intensity = 0.55`；若想要**刚停雨的镜面夜**（水面更静、倒影如镜、极轻微零星涟漪），仅需把 `rain_intensity` 调为 `0.12–0.18` 即可。

---

## 五、已验证公开参考照片清单（`E:\USCViterbiData\refs\equad\weather\`）

全部 10 张照片均已下载并逐张目视核验，构成了 5 档天气的 `5 × 2` 视觉标尺（详细链接、作者、许可与 SHA-256 见 `source_weather.json`）：

| 编号与文件名 | 对应预设 | 地点与画面内容 | 提取的关键调光线索 |
| --- | --- | --- | --- |
| `01_usc_biegler_hall_clear_afternoon.jpg` | `1: clear_afternoon` | **USC Biegler Hall & Epstein Family Engineering Plaza 铭牌**（eQuad 北立面本体！） | 极深纯净南加钴蓝天、零雾霾、锐利斜影切割米白混凝土、温暖高饱和红陶砖与金字 |
| `02_usc_vivian_hall_clear_day.jpg` | `1: clear_afternoon` | **USC Vivian Hall**（eQuad 东立面本体！） | 稀薄高空云丝、红砖+浅灰混凝土格栅反差、USC 经典深铜色橡果球灯柱造型 |
| `03_usc_campus_golden_afternoon.jpg` | `2: golden_hour` | **USC 校园红砖步道（Trousdale / Bovard 一带）** | 低角度炽热金橙直射光 vs 步道大面积冷蓝天光阴影的极致冷暖对比 |
| `04_la_sunset_coral_clouds.jpg` | `2: golden_hour` | **洛杉矶 11 月真实日落（未修图）** | 地平线熔金光芒照亮中高空云底形成温暖珊瑚橙-淡粉过渡 |
| `05_la_cotton_candy_sunset_glass.jpg` | `3: dusk` | **洛杉矶 Sunset Blvd 棉花糖日落与玻璃幕墙** | 熔金→珊瑚→玫粉经典 LA 天色，以及现代玻璃立面反射晚霞 + 暖色室内灯光同框 |
| `06_la_twilight_belt_of_venus.jpg` | `3: dusk` | **从 Griffith 天文台望向 DTLA 与 USC 方向的黄昏** | 无云 LA 经典“维纳斯带”粉紫-薰衣草-靛蓝天空渐变 + 盆地暖色城市灯火 |
| `07_la_dusk_dtla_skyglow.jpg` | `4: night` | **Downtown LA 蓝调入夜与城市光穹**（eQuad 东北 3.5 km） | 低云与大气被 DTLA 暖琥珀-玫红灯光从下照亮，解释 NE 方向不对称夜空光害 |
| `08_usc_campus_clear_night.jpg` | `4: night` | **USC 校园晴夜（VKC 地球仪塔与倒影池）** | 深靛黑晴夜天幕、2700K–3000K 校园暖灯照亮树冠底部、平静水池垂直金色光柱 |
| `09_usc_campus_rainy_night.jpg` | `5: rain_night` | **USC 校园真实雨夜（望向 VKC 塔）** | **核心标尺**：暖灰褐（taupe）云顶城市反光、校园橡果灯柔雾晕、湿润步道金色拉丝倒影 |
| `10_la_rainy_night_sidewalk_reflections.jpg` | `5: rain_night` | **DTLA 宽幅雨夜湿混凝土地面**（距 USC 约 3 km） | 近人眼尺度混凝土板缝湿润光泽、浅积水镜面反射与干湿粗糙度过渡标尺 |

---

## 六、待确认与下一步建议

1. **请用户拍板预设阵容**：确认采用 **5 档（`1`–`4` LA 干态 + `5` LA 冬雨夜 `rain_night`）**，以及是否将日期从 `2026-10-25 PDT` 统一切换至 **`2027-02-20 PST`**（LA 雨季峰值 + 100% 满月 + Olin–Neely 穿隙日落）。
2. **建议实施顺序**（遵循 `AGENTS.md` 最小试验原则）：
   - **立即可做（~30 分钟）**：应用 LA 5 档参数到 `weather_presets.json` + 微调 `setup_weather.py` 云高/大气 + 升级 `M_USC_CelestialSky` + 补建 `M_WF_NightWashFunction`/`M_WF_InteriorLightFunction`，在阶段 2 白模出炉后立刻看 5 档效果（特别是 `dusk` 棉花糖与 `rain_night` 湿面水洼）。
   - **阶段 5/6 广场与建筑成型后（~60 分钟）**：一键烘焙 `T_EQuad_PuddleShelterMask` + `T_EQuad_RainCeiling`，并决定 `rain_night` 保持优雅的“雨后/小雨涟漪夜（Tier 1）”还是追加 3D 液态玻璃雨丝（Tier 2）。
