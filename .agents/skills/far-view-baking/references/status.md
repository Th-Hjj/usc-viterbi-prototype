# eQuad 远景烘焙现状表

每个对象的远景平板状态只登记在这里，每次做完都更新。杭州武林的历史记录见 [hangzhou-status.md](hangzhou-status.md)，可以当作"哪类构件容易出什么问题"的先例来查。

| 对象（关卡标签） | 状态 | 验收日期 | 备注 |
| --- | --- | --- | --- |
| `props_lm_vivian_hall` | `不需要` | 2026-12-01 | 分诊确认近→中景亮窗跳变由 `MI_Arch_VivianWindowGlass` 的 `MaxDepthOffsetCm=14.0`（玻璃距实墙 7 cm 导致近处 Z-cull）引起，已归零并修复。实机 `flicker_probe`（85 m，步长 1.5 cm ≈ 0.22 px/帧，2132×1217）：20×7 立面裁切夜间 `changed 2.17% / strong 0.13%`、日间 `changed 8.94% / strong 2.21%`（仅 1.08 m 深 3D 预制格栅外缘平移，`far_cards` 本身也不拆深格栅）；凹槽内 4 cm 窗框在 TSR + 85 m 内院极限视距下稳定，铺平板收益极小且存在 60 m 切换接缝风险。 |
| `props_lm_biegler_hall` | `不需要` | 2026-12-01 | 同步修复 `MI_Arch_BieglerWindowGlass` 的 `MaxDepthOffsetCm=14.0 -> 0.0`（玻璃距背墙 3 cm）。实机 `flicker_probe`（70 m，步长 1.5 cm）：西立面+百叶塔夜间 `changed 4.69% / strong 0.37%`、日间 `strong 1.34%`；南立面 3+4+3 窗格夜间 `strong 0.20%`、日间 1:1 逐帧目检稳定。另 `far_cards` 会将 52 件 3D 立体金色 `USC Viterbi` 字牌拆作细件压平，得不偿失。 |
| `props_lm_neely_hedco` | `不需要` | 2026-12-01 | 实机 `flicker_probe`（70 m 无遮挡广场视距，步长 1.5 cm ≈ 0.25 px/帧）：HEDCO 5 层水平铝百叶日间 `changed 4.90% / strong 0.16%`、夜间 `changed 5.53% / strong 0.18%`；Neely PCE 5×4 窗格日间 `changed 6.82% / strong 0.34%`、夜间 `changed 7.40% / strong 0.44%`。70–89 cm 悬挑百叶在 UE 5.9 TSR 下极其稳定，压成背墙平板反而破坏立体阴影与视差。 |
| `props_lm_olin_hall` | `不需要` | 2026-12-01 | 重建 Olin v2 开放庭院与天桥后，实机 `flicker_probe`（76.2 m 东立面无树遮挡裁切 `0.415,0.365,0.520,0.580`，步长 1.5 cm ≈ 0.24 px/帧，2132×1217）：日间 `changed 7.63% / strong 0.18%`（极稳）；初测雨夜 `changed 12.47% / strong 1.40%`，压低栏杆/窗框金属度与雨夜反光并收紧雨夜天空环境光（L5+L12）后复测降至 `changed 8.61% / strong 0.88%`（全画面 `5.56% / 0.35%`），`flicker_map_tree_free.jpg` 无预制拱格噪点，且 1.12 m 深挑檐拱廊与细栏杆本身不适合 `far_cards` 压平。 |

状态取值：`未跑`、`通过`、`不通过`（写明原因）、`不需要`（没有细于两像素的构件）。
