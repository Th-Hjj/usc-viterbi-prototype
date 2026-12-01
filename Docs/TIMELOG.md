# 开发耗时记录

项目的交付物之一：总开发耗时、人工投入时间、AI 执行时间、关键技术成果。

## 怎么记

数据在 [timelog.csv](timelog.csv)，一行一次工作，用 `Tools/timelog.py` 追加：

```powershell
python Tools/timelog.py add --who claude --kind ai --minutes 45 --phase setup --note "建仓库并迁移工具"
python Tools/timelog.py add --who user --kind human --minutes 10 --phase review --note "看白模截图"
python Tools/timelog.py summary
```

- `kind` 只有两种：`ai` 是 agent 自己在干活的时间，按这一轮开始到结束的时钟时间算；`human` 是人花的时间，包括写需求、看结果、做决定、手工修改。
- agent 在每个任务结束时自己记一行，分钟数用开始和结束的时间戳相减，不估。
- 人工时间由用户自己记，或者告诉 agent 代记。agent 不替用户估时间。
- 只追加不修改。记错了就加一行负数并写明更正哪一行。

## 关键技术成果

每完成一个阶段在这里加一行，写得出数字的写数字。

| 日期 | 成果 | 证据 |
| --- | --- | --- |
| 2026-11-30 | 工作流迁到新地点：新仓库从零到"引擎模块编译通过、建模和导入工具跑通、地图数据就绪" | `Docs/MIGRATION.md`、`Docs/ENVIRONMENT.md` |
| 2026-12-01 | 5 线程并行调研完成（71 张核验实拍 + 7 份报告 + 6 机位登记）+ USC 5 档 LA 天气含冬雨夜落地 + eQuad 步行广场白模（52 栋 LARIAC6 精准体量与 22 盏广场灯）进 UE 5.9 | `Data/City/raw/research/equad_2026-11/`、`Data/City/build/equad/blockout_plan.png`、`Game/Saved/Setup/phase2/phase2_report.json` |

## 汇总

交付前运行 `python Tools/timelog.py summary`，把输出贴到这里。
