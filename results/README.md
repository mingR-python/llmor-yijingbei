# results/

本地实验结果。**先读 [RESULTS.md](RESULTS.md)** —— 那里有汇总表和结论；本文件只是目录说明。

| 路径 | 内容 | 结论 |
| --- | --- | --- |
| [RESULTS.md](RESULTS.md) | 全部实验的汇总与结论 | — |
| [experiments/multiseed-summary.md](experiments/multiseed-summary.md) | base vs preflight，IE-01/IE-03 各 3 seed | preflight 在 IE-01 上均值与稳定性双升；IE-03 无法判定 |
| [experiments/opening-summary.md](experiments/opening-summary.md) | base vs opening | 未证明有效 |
| [experiments/timing-summary.md](experiments/timing-summary.md) | base vs timing | IE-S10 分数显著提升但任务仍未完成 |
| [experiments/multiseed-plan.md](experiments/multiseed-plan.md) | 多 seed 对照的原始计划 | — |
| [llmor-posture/20261230-guides.md](llmor-posture/20261230-guides.md) | 五场景单 seed 引导局 | 单 seed，仅供重放 |
| [llmor-posture/early-summary.md](llmor-posture/early-summary.md) | 姿态 A/B 重放（早期） | 样本不足，无差异 |
| [llmor-posture/smoke-summary.md](llmor-posture/smoke-summary.md) | 姿态 A/B 冒烟 | 同上 |
| [v12/NIGHT-REPORT.md](v12/NIGHT-REPORT.md) | V1.2 复盘 | 标签错误导致学习噪声 |
| [v12/ENGINE-PATCH-REVERT.md](v12/ENGINE-PATCH-REVERT.md) | 引擎本地补丁及回滚方法 | 发布分支已回滚 |
| [v13/V13-RESULTS-LOG.md](v13/V13-RESULTS-LOG.md) | V1.3 完整日志 | 未完成冻结评估；发现速度/射程结构性限制 |
| [archive/v1-rl-ie01-multiseed-report.md](archive/v1-rl-ie01-multiseed-report.md) | V1-RL 五 seed 过程记录 | 0/5 完成，均值 0.3925 |

## 没有上传的东西

`local-results/` 下的原始轨迹（`trace.jsonl.gz`、`strategy/decisions.jsonl.gz`、`replay/`）合计约 4 GB，
按 `.gitignore` 留在本地。需要复现某一局时，用相同场景和 seed 重跑即可，引擎对同 seed 是确定性的
（LLM 决策的时间/内容偏移除外，见各摘要的“读法”一节）。
