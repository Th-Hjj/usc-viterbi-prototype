# 武林片区远景烘焙现状表

每个对象状态的唯一登记处。做完一个对象就更新它那一行和表头的日期；数字只填实际量到的。

**最后更新**：2026-12-01。工具版本：`CODE_VERSION` 13，`ANALYSIS_VERSION` 10。

## 地标

验收一栏是 `check` 的"底色 / 夜间发光"比值，越小越好；所有对象的 `worst_intrusion` 都是 0。状态是 2026-12-01 在编辑器里用 `fc.status` 查到的。

| 标签 | 状态 | 验收 | 设置 | 备注 |
| --- | --- | --- | --- | --- |
| `props_lm_zhejiang_grand_hotel` | current | 0.40 / 0.39 通过 | 默认 | 塔楼已按统一立面网格重做（2026-12-01） |
| `props_lm_hanglung_north` | current | 0.35 / 0.38 通过 | 默认 | 陶板屏风的平板在约 250 米处比真模型偏灰 |
| `props_lm_kunhe_center` | current | 0.38 / 0.38 通过 | 默认 | C 座竖肋参与侧面遮挡，没有看图确认效果 |
| `props_lm_hangzhou_center` | current | 0.48 / 0.49 通过 | 默认 | |
| `props_lm_zhejiang_exhibition_hall` | current | 0.56 / 0.57 通过 | 默认 | 题名室石柱曾在远处消失，已修 |
| `props_lm_guoda_city_plaza` | current | 0.70 / 0.69 通过 | `rib_occlusion=False, sharpen_all=True` | |
| `props_lm_hangzhou_tower_a` | current | 0.75 / 0.75 通过 | 默认 | 接近上限 |
| `props_lm_hangzhou_tower_b` | current | 通过 | 默认 | 细件太少，量不出比值 |
| `props_lm_hangzhou_grand_hotel` | current | 0.40 / **0.82 不通过** | 默认 | 见待处理 1 |
| `props_lm_hangzhou_theatre` | current | **0.91 / 0.83 不通过** | 默认 | 见待处理 2 |
| `props_lm_wulin_fountain` | 不需要 | — | — | 没有贴墙细件 |

上表除浙江大酒店外，验收数字来自 2026-12-01 第二批铺开之后的那一轮（`Docs/reference/hangzhou/2026-11-29-visual-stability-plan.md` 的"12-01 第二批铺开之后"）。之后国大、杭州中心、杭州大酒店因为夜灯烘焙的修正又各重建过一次图集，重建后没有重新跑验收。

## 其他对象

街道设施、天桥、地铁口、普通白模建筑：都还没有跑过。`Tools/unreal/setup_street_props.py` 里已经接好了平板的保留和撤回逻辑，但没有哪个对象实际铺过。

## 待处理

1. **杭州大酒店朝恒隆一侧的玻璃面在平板里整面偏灰**，三个机位比值超过 1。量过烘焙的窗框颜色和覆盖率（约 7%）都正常，原因没找到。
2. **杭州剧院底商门框**归在内凹的内墙上，平板画不出来；只有 5 个机位计入。
3. **恒隆陶板屏风的平板偏灰**（约 250 米处）。推测要加斜向烘焙，没有验证。
4. **杭州大厦 A 座比值偏高**（0.75）。怀疑和验收距离有关，没有验证。

## 还没有证据的事

- **平板减了多少闪。** 没有任何对象留下连续运动的对比数字。`Game/Saved/Flicker/guoda` 里有一次试拍，没有形成结论。用户在 2026-12-01 反馈展览馆和国大远处仍在闪。
- **夜景和雨天的试玩对照**：2026-12-01 只对浙江大酒店和国大各拍了一两个机位。其余对象是否拍过，以 `Docs/briefs/` 里两份铺开报告为准；第二批之后的那轮工具修改没有拍任何试玩对照。
- **连续骑行时的切换**是否看得出来，没有测过。
- **`[VSM] Non-Nanite Marking Job Queue overflow` 警告**在试玩里一直出现。细件网格不走 Nanite，这个警告可能和它们有关，没有查证，也没有看到它造成画面问题。
