# 《杭州送外卖》全场景 PBR 物理标定规范与自动审计契约（CAL-01）

> **状态**：`active`（2026-11-26）  
> **对应待办**：[wulin-world-burndown.md](../wulin-world-burndown.md) `CAL-01`（3 pt · P0 · S1）与 `CAL-03`（2 pt · P1 · S1）  
> **机器可读契约**：[pbr_calibration_contract.json](../../Data/LookDev/pbr_calibration_contract.json)  
> **自动化审计脚本**：[audit_pbr_calibration.py](../../Tools/unreal/audit_pbr_calibration.py)  
> **中性光照标定参考套件**：[setup_lookdev_calibration_rig.py](../../Tools/unreal/setup_lookdev_calibration_rig.py)

---

## 一、核心目标：让世间万物活在同一个物理世界里

地标建筑、杭州老小区居民楼、普通办公楼、沥青与石板路面、街道设施、以及 PVE 悬铃木花草，必须遵守**同一套物理反照率、粗糙度、自发光物理尼特与天气响应接口**。如此才能做到：

1. 在中性晴天（`clear_afternoon`）下，任何两类资产同框对比时相对明暗、对比度与饱和度浑然一体，不出现“塑料绿植被”、“死黑吸光体”、“荧光假白墙”；
2. 切换到 `golden_hour`、`twilight`、`overcast_rain`、`rain_night` 或未来任意新天气时，所有物体自动协同响应，**无需逐栋逐物手动重调**。

---

## 二、物理曝光与光照标尺（与 `weather_presets.json` 严格对齐）

本项目采用 UE 5.9 物理光照 + 固定 `EV100` 曝光（禁用自动曝光漂移）。在 `S=100, K=12.5` 标定下，18% 中灰表面对应的屏幕中间灰亮度为 $L_{18\%} \approx 0.125 \times 2^{\text{EV100}}$：

| 天气预设 | 角色 | `EV100` | 18% 中灰基准亮度 | `Wetness` | `NightLights` | `NightEmissiveScale` |
| --- | --- | :-: | :-: | :-: | :-: | :-: |
| **`clear_afternoon`** | **LookDev 基准标尺（杭州 14:30）** | `13.1` | **~1097 cd/m²** | `0.0` | `0.0` | `1.00` |
| `golden_hour` | 低斜暖阳检验（杭州 17:18） | `11.2` | ~294 cd/m² | `0.0` | `0.0` | `1.00` |
| `overcast_rain` | 漫反射阴雨湿度检验（杭州 13:30） | `10.6` | ~194 cd/m² | `1.0` | `0.0` | `1.00` |
| `twilight` | 蓝调时刻夜灯起亮基准（杭州 18:08） | `6.5` | **~11.3 cd/m²** | `0.0` | `1.0` | `1.00` |
| **`rain_night`** | **雨夜极限动态范围标尺（杭州 22:00）** | `4.6` | **~3.04 cd/m²** | `1.0` | `1.0` | **`0.35`** |

> **关键推论**：
> - `clear_afternoon`（`955 nits` 中灰）与 `rain_night`（`3.04 nits` 中灰）横跨 **8.3 档曝光（~314 倍亮度差）**。
> - 因此：**白天可见的 LED 媒体屏 / 背光门头** 需要 `1000–2900 nits` 才能抗衡 100,000 lux 阳光；而**同一块招牌在雨夜** 必须通过 `MPC_Weather.NightLights` + `NightEmissiveScale (0.34)` 降至 **`8–45 nits` 实效亮度**（约中灰的 3–15 倍），既能驱动 Lumen 暖色倒影又绝不爆白或触发 TSR 拖影。

---

## 三、全场景 7 大类 PBR 物理安全区间（Linear Space）

> 线性亮度定义：$Y = 0.2126\,R + 0.7152\,G + 0.0722\,B$。所有规则同步配置在 [pbr_calibration_contract.json](../../Data/LookDev/pbr_calibration_contract.json) 并由自动审计脚本强制核查。

| 资产类别 | 适用母材 | 线性亮度 $Y$ 安全区间 | HSV 饱和度上限 | 干态 Roughness | Metallic | 自发光规则 |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| **1. 建筑不透明非金属**（石材/真石漆/砖瓦/混凝土） | `M_Arch_PBRSurface` / `M_Arch_TexturedPBR` | **`0.025 – 0.72`**（常规浅墙 `0.18–0.58`） | `≤ 0.75` | `0.18 – 0.96` | `≤ 0.08` | **强制 `0`**（严禁假墙洗墙自发光） |
| **2. 建筑金属 / 烤漆铝框** | `M_Arch_PBRSurface` (`SurfaceType=1`) | **`0.030 – 0.90`** | `≤ 0.78` | `0.12 – 0.68` | `0.25 – 1.0` | **强制 `0`** |
| **3. 建筑玻璃**（清玻璃 / 视差窗） | `M_Arch_GlassClean` / `M_Arch_InteriorRoom` | 视差玻璃底色 `0.012 – 0.22` | — | `0.02 – 0.10` | `0 / 0.08` | 视差室内 `NightRoomNits ∈ [1.5, 9.0]`；`MullionWidth == 0` |
| **4. 道路沥青 / 铺装 / 标线** | `M_BlkSurface` (`MI_Blk*`) | 沥青 `0.025–0.18`；石板 `0.08–0.60`；标线 `0.30–0.85` | 沥青 `≤ 0.25`；石板 `≤ 0.35` | 沥青 `0.70–0.95`；石板 `0.45–0.96` | `0.0` | 仅发光斑马线允许受控夜光 |
| **5. 街道设施**（灯杆/护栏/候车亭/座椅/标识） | `M_Arch_*` / `MI_WF_*` / `M_PropGlow` | **`0.020 – 0.78`** | `≤ 0.85` | `0.15 – 0.95` | 按材质 | 灯头/站牌走 `M_PropGlow`，受 `NightLights` 控制 |
| **6. 植被**（树皮/叶片/花瓣/土壤） | `MI_PVE_*` / `M_PVE_FlowerBlossom` | 树皮 Tint `≤ 0.88`（成品 `0.05–0.45`）；叶片 `0.03–0.62`；花瓣 `≤ 0.78` | 树皮 `≤ 0.48`；叶 `≤ 0.72`；花 `≤ 0.92` | 树皮 `≥ 0.75`；叶 `0.42–0.65` | `0.0` | **强制 `0`** |
| **7. 物理灯具与媒体屏** | `M_Arch_FixtureGlow` / `M_GuodaSignAtlas` / `M_CenterSignCutout` / `M_WF_Screen` | — | 避免纯通道死饱和 | `0.25 – 0.45` | `0.0` | 常规灯槽/招牌雨夜实效 **`≤ 48 nits`**；纯夜灯槽白昼 **`DayNits == 0`**；媒体屏白昼 `≤ 3200 nits`、雨夜实效 `≤ 45 nits` |

### 3.1 新旧材质分层口径（防止误报与漏检）

- **Active 生产新标准（强制 0 违规）**：`/Game/HZD/Materials/Arch/**`、`/Game/HZD/Materials/Blockout/**`、`/Game/HZD/Materials/Props/**`、`/Game/HZD/Assets/vegetation/PVE_Shared/**`、以及已升级新标准的 `WulinDetail/MI_WF_Zhejiang*` 等。任何违规记为 **`active_errors`**，阻断验收。
- **Legacy 历史遗留跟踪（`legacy_backlog`）**：仍挂在旧 `M_Lm*`（`M_LmSolid`、`M_LmGlass` 等）上的 4 栋旧地标（恒隆、国大、剧院、杭州中心）及 5 栋待精修地标，统一归入 `legacy_backlog` 清单，随 S4–S6 `LM-R1..R4` / `LM-06..10` 逐栋清零。

---

## 四、中性光照色卡与标定球参考套件（ColorChecker + Calibration Spheres）

`Tools/unreal/setup_lookdev_calibration_rig.py` 提供标准的物理摄影级 LookDev 校准套件（带 `HZD.LookDevRig` 标签，可随时一键摆放/清除，不污染正式地图）：

1. **4 颗参考球**（直径 `0.40 m`，高度 `z = 1.45 m` 骑手眼高）：
   - **4% 炭黑漫反射球**（`Linear 0.04, Roughness 0.85`）：核验暗部层次是否死黑压塌；
   - **18% 中灰漫反射球**（`Linear 0.18, Roughness 0.85`）：核验 `clear_afternoon` 曝光基准与白平衡；
   - **72% 漫反射白球**（`Linear 0.72, Roughness 0.85`）：核验高光肩部是否爆白截断；
   - **100% 镜面铬球**（`Linear 0.92, Metallic 1.0, Roughness 0.02`）：核验天空大气、Lumen 反射与建筑环境反射是否自然一致。
2. **标准 24 色 Macbeth ColorChecker 色卡**（`1.20 m × 0.80 m`，精确 sRGB → Linear 换算，无外部贴图压缩误差，用于核对色偏与后期分级克制度）。

---

## 五、CAL-03 LookDev 工具链硬规则（防漂移、防旧图、防白昼偷亮灯）

1. **零屏幕空间法线漂移（`build_arch_materials.py`）**：`M_Arch_PBRSurface` 彻底废弃屏幕空间 `ddx(micro)/ddy(micro)` 直写切线法线，改为 **精确解析 UV 空间偏导（`dmicro_duv + djoint_duv`）映射至 DirectX 切线空间 `(-dh/du, +dh/dv, 1)`**，镜头任意旋转、俯仰、滚转与缩放时石材微凹凸与板缝倒角 100% 稳定。
2. **PNG 内容哈希自动重导（`lookdev_utils.py`）**：所有 `setup_*_lookdev.py` 统一调用 `ensure_texture_synced()`，比对磁盘 PNG 的 SHA-256 与 UE 资产元数据标签 `HZD.SourcePngSha256`（辅以本地缓存），PNG 只要修改即自动重导并写入重放回执，杜绝误用旧图集。
3. **夜间洗墙函数缺失硬报错（`arch_lighting.py`）**：`resolve_light_function(night_only=True)` 强制要求 `/Game/HZD/Materials/WulinDetail/M_WF_NightWashFunction` 存在且加载成功，缺失直接抛出 `RuntimeError`，彻底禁止静默回退到白天也亮的 `M_WF_InteriorLightFunction`；并在重放回执中记录全部实灯绑定的实际 LightFunction。

---

## 六、CAL-02 全资产统一天气响应契约（`MPC_Weather` + 3D `RainExposure` + 统一风场）

> **核心实现**：[weather_shader_contract.py](../../Tools/unreal/weather_shader_contract.py)、[setup_unified_weather_response.py](../../Tools/unreal/setup_unified_weather_response.py)、[setup_street_props.py](../../Tools/unreal/setup_street_props.py) 与 [build_pve_vegetation.py](../../Tools/unreal/build_pve_vegetation.py)

全场景每一类渲染表面必须遵循以下 4 条硬规则（由 `audit_pbr_calibration.py` 全关卡实时门禁强制校验）：

1. **零裸奔与零外部插件母材依赖**：关卡内严禁残留 `/InterchangeAssets/Materials/FBXLegacyPhongSurfaceMaterial`（`0` 槽）或插件只读母材 `/ProceduralVegetationEditor/.../MA_Foliage_Trees`（`0` 槽）。街道设施与过渡期静态树/绿篱统一走 `/Game/HZD/Materials/Props/M_Prop_WeatherSurface` 与 `M_Prop_WeatherFoliage`；PVE 植被统一走 `/Game/HZD/Assets/vegetation/PVE_Shared/Materials/M_PVE_WeatherFoliage` 与 `M_PVE_FlowerBlossom`。
2. **100% 接入 `MPC_Weather` 四通道**：所有非标定/非车辆世界母材（建筑 `M_Arch_*`、白模 `M_Blk*`、构筑物 `M_StructureOpaque`/`M_StructureGlazing`、细化 `M_WF_*`、街道道具 `M_Prop_*`、PVE 植被 `M_PVE_*`）均接入 `Wetness` / `RainIntensity` / `NightLights` / `NightEmissiveScale`，确保切换任意极端参数时无干哑孤岛、无白昼夜灯漏光。
3. **3D 高度感知 `RainExposure` + 棚底防湿 + 迎风打湿**：通过 `weather_shader_contract.add_unified_weather_exposure_node()` 统一采样 `T_Wulin_RainCeiling`（`R=botZ, G=topZ, A=hasRoof`）与 `T_Wulin_PuddleShelterMask`（`G=DirectDropImpact, B=SurfaceWetFactor, A=FineMistReach`）及 `MPC_PuddleExperiment.InstantWind`：
   - 向下棚底/桥底/门廊天花（`N.z < -0.18`）强制保持干爽；
   - 公交亭顶面与天桥上层走道高于 `topZ` 自动淋湿，亭内座椅/地铁口盖顶内台阶低于 `botZ` 保持干爽（仅边缘受 `FineMistReach` 柔化）；
   - 立面与玻璃按 `InstantWind.xy` 迎风/背风差异化打湿并驱动雨丝流痕。
4. **单一风源全植被同步**：`AHZDWeatherDirector` 统一驱动 PVE `DynamicWindSubsystem`、雨丝/滴水及 `MPC_PuddleExperiment.InstantWind`，`M_Prop_WeatherFoliage` 同步采样 `InstantWind.xy` 驱动过渡期街边树冠与绿篱同向摆动（按 `ObjectPositionWS` 区分树干根部与树冠高度并做逐树相位去同步），消除风动脱节。

### 6.1 光雨互动、受雨滴珠与远景时间稳定性硬规则（PUD-07 / WTH-02）

为杜绝雨夜灯下炸白、远景建筑锯齿爬行、树冠光追黑闪与移动载具阴影拖尾，全项目新增以下 5 条强约束：

1. **禁止使用 2D 圆筒雨幕，半透水体必须具备点光源近场 $1/d^2$ 软膝保护**：
   - 降雨体统一采用与 `RainAdvectionOffset`（子周期 `12,000 cm`）严格整除的三层 3D 离散雨丝场（`M_RainFilament_Glass`），配合亚像素感知通量守恒（屏幕宽度锁定 `~1.8–2.0 px` 高斯截面，严禁叠加周期 `cos` 珠化函数）。
   - 半透雨丝与路灯檐珠必须走 `TLM_SURFACE_PER_PIXEL_LIGHTING` + 低镜面（`Specular ≤ 0.08`），并在距离路灯灯头（`Z ≈ 6.35 m / 11.35 m`）近场做反照率软膝压制，把灯头柔光交给 `StartDistance=0, g=0.62` 的微湿体积雾晕自然衔接，杜绝灯罩下方出现生硬亮白锥顶。
2. **受雨滴珠必须按汇水尺度差异化设计，严禁照搬长檐水帘**：
   - 建筑屋檐/人行天桥（大汇水面）：使用落地连续水滴线（`M_RainEavesDrip`）；
   - 路灯灯罩/广场球灯/信号灯遮光帽/果壳箱（小汇水弧面）：仅允许顶面微溅水花 + **`30–85 cm` 半空雾化消散的间歇短程受光液珠**（`M_StreetFixtureRain`），且跨距高斯截面须保证从 `1.45 m` 车座仰视仍具 `~2 px` 可读宽度；
   - 移动电瓶车与外卖箱：挂点必须集中在箱角/把端等真实汇水转角并采用非对称间歇触发（消除梳齿排列感），在世界空间按 `(0, 0, -1)` 重力与 `-ForwardWS * SpeedMps` 气动滑流耦合变形（静止垂滴、加速后掠）。
3. **程序化立面分格与远景法线/视差深度（Distance AA）硬门禁**：
   - 任何立面窗格、层间带或格栅严禁使用裸 `step()` 硬切，必须用 `fwidth` 屏幕导数 `smoothstep` 盒滤波并在亚像素距离向平均覆盖率过渡；
   - 建筑玻璃的动态高频雨痕法线、`PanelTilt` 扭曲以及视差室内的 `PixelDepthOffset`（`PDO`），**必须在 `25–35 m` 以外平滑衰减至 `0`**，同时叠加基于法线导数的 Toksvig 远景粗糙度下限抬升（`0.03 → 0.24`），彻底消灭远景幕墙 Z-fighting 黑斑与亮线闪烁。
4. **全局 TSR / Lumen / HWRT 抗闪烁底线（严禁为修局部问题回退）**：
   - 禁止关闭 `r.TSR.ShadingRejection.Flickering=1` 与 `r.TSR.Resurrection=1`；
   - `r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated` 保持 `≥ 8`（防止暗部与树冠 HWRT GI 黑点沸腾）；
   - 城市尺度关卡必须开启 `r.LumenScene.FarField=1` 且 `r.RayTracing.Culling.Radius ≥ 80000`（`800 m`），防止 `300 m` 外高楼与行道树掉出光追 TLAS 引发远景黑闪。
5. **高速移动载具的 Lumen GI / DFAO 隔离**：
   - 所有挂在主角电瓶车（及未来动态车辆）上的网格组件保留直接阴影（`bCastShadow=true`），但必须强制设置 `bAffectDynamicIndirectLighting=false`、`bAffectDistanceFieldLighting=false`、`bVisibleInRayTracing=false`，从根源上消除背阴路面上的多帧 GI 暗影拖尾。

---

## 七、常用执行命令

```powershell
# 1. 离线契约、源码不变式与全部 93 资产清单预检（无需打开 UE）
python Tools/unreal/audit_pbr_calibration.py --offline
```

在已打开项目的 Unreal 编辑器（Python / MCP `execute_python`）中：

```python
# 2. 一键同步全部 CAL-02 统一天气母材（Arch / BlkBuilding / Structure / WF / PVE / Props）
import runpy
res = runpy.run_path(r"E:\HangzhouDelivery\Tools\unreal\setup_unified_weather_response.py", run_name="__main__")["RESULT"]

# 3. 全资产 + 全关卡实机 PBR & CAL-02 天气审计（输出 Game/Saved/Setup/pbr_calibration_audit.json）
audit = runpy.run_path(r"E:\HangzhouDelivery\Tools\unreal\audit_pbr_calibration.py", run_name="__main__")["RESULT"]

# 4. 生成/清除中性光照色卡与标定球参考套件
rig = runpy.run_path(r"E:\HangzhouDelivery\Tools\unreal\setup_lookdev_calibration_rig.py")
rig["spawn_rig"](anchor_xy=(-18.0, -252.0), heading_deg=90.0)  # 摆放
rig["clear_rig"]()                                            # 验收后清除
```
