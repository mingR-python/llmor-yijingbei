# 本地实验结果汇总

> 本目录所有数字都是**本机仿真的本地结果**，使用本 fork 的引擎与 LLM-OR 代码。
> 它们**不是正式赛成绩**，也不代表官方评分口径。看结论时请把“同 seed、多局、看极差”作为前提。

引擎基线：上游 `7151075cd61d047b7a528d47d562cb4dd841d527`。本 fork 对引擎只做过一个本地补丁
（Taichi 离线缓存加 PID 后缀，必要时可切 CUDA），见 [v12/ENGINE-PATCH-REVERT.md](v12/ENGINE-PATCH-REVERT.md)；
该补丁已在发布分支中回滚，发布代码的引擎文件与上游 sha256 一致。

## 一、LLM-OR 改动对照（多 seed 配对）

同场景、同 seed 配对，每版本三局。**极差大于版本差时不能下结论。**

| 场景 | 版本 | utility（三 seed） | 均值 | 极差 | 任务成功 |
| --- | --- | --- | ---: | ---: | ---: |
| IE-01-SINGLE-TARGET | base | 0.8280 / 0.8230 / 0.8741 | 0.8417 | 0.0512 | 3/3 |
| IE-01-SINGLE-TARGET | preflight | 0.8815 / 0.8746 / 0.8727 | **0.8763** | **0.0087** | 3/3 |
| IE-03-SURFACE-RAID | base | 0.6000 / 0.5298 / 0.7947 | 0.6415 | 0.2649 | 1/3 |
| IE-03-SURFACE-RAID | preflight | 0.2942 / 0.7084 / 0.7048 | 0.5691 | 0.4141 | 0/3 |

**结论**：预检（flight preflight）在 IE-01 上均值提升且离散度大幅下降（极差 0.0512 → 0.0087），成功保持 3/3，
这是本目录里唯一“均值与稳定性同时变好”的改动。IE-03 上均值下降，且极差大于版本差 —— **不能判定变差，但也未证明变好**。
细节：[experiments/multiseed-summary.md](experiments/multiseed-summary.md)

| 场景 | 版本 | 均值 | 极差 | 任务成功 |
| --- | --- | ---: | ---: | ---: |
| IE-01-SINGLE-TARGET | base / opening | 0.5870 / 0.5020 | 0.8806 / 0.6277 | 2/3 / 1/3 |
| IE-03-SURFACE-RAID | base / opening | 0.6219 / 0.6278 | 0.1608 / 0.2738 | 0/3 / 1/3 |
| IE-01-SINGLE-TARGET | base / timing | 0.8804 / 0.8804 | 0.0019 / 0.0019 | 3/3 / 3/3 |
| IE-S10-TWO-AXIS | base / timing | 0.2523 / **0.4474** | 0.0851 / **0.0118** | 0/3 / 0/3 |

**结论**：opening 未证明有效（IE-01 均值下降）。timing 在 IE-01 上无变化（已稳定，天花板），
在 IE-S10 上均值 0.2523 → 0.4474 且极差缩小 7 倍，但**任务成功仍为 0/3** —— 只是分数更高，不是任务完成。
细节：[opening](experiments/opening-summary.md) · [timing](experiments/timing-summary.md)

## 二、LLM-OR 引导局（单 seed）

五场景各一局，见 [llmor-posture/20261230-guides.md](llmor-posture/20261230-guides.md)：
IE-01 0.8798 成功、IE-02 0.8695 成功、IE-03 0.7105、IE-05 0.1987、IE-S10 0.4589。

## 三、姿态选择实验（V1 → V1.3）

这一支是“LLM 给目标、规则执行器做动作，中间只让学习模块选高层姿态（garrison / forward / conserve）”。
发布代码中保留其学习模块（`omd_competition/llm_or/posture_agent.py`、`llm_or/v1*_agent.py`）供离线 A/B，
不再有独立运行入口。

| 阶段 | 结论 | 证据 |
| --- | --- | --- |
| V1 / V1.1 表格 Q | 冻结评估与 adaptive 接近，未超越 | [v1-rl-ie01-multiseed-report.md](archive/v1-rl-ie01-multiseed-report.md) |
| V1.2 | 失败：标签是随机姿态倾向，与执行动作无关，学习到的是噪声 | [v12/NIGHT-REPORT.md](v12/NIGHT-REPORT.md) |
| V1.3 | 标签改为引擎真实 utility，重新跑三阶段探索 | [v13/V13-RESULTS-LOG.md](v13/V13-RESULTS-LOG.md) |
| 姿态 A/B（重放同一 LLM 计划） | 早期望与 smoke 局：v1.2 与 base 无差异；样本不足，不足以判定 | [llmor-posture/early-summary.md](llmor-posture/early-summary.md) · [smoke](llmor-posture/smoke-summary.md) |

**结论**：姿态学习这一支在本机数据上**没有证明优于 LLM-OR 基线**。根因（V1.2）是标签构造错误而非样本量不足；
V1.3 修正了标签，但**结论级验证仍未完成** —— 冻结评估与“可切换”对照还在待办里（见日志末尾）。
保留代码是因为它现在是 LLM-OR 的离线对照工具，而不是参赛策略。

V1.3 日志里更值得注意的是与姿态无关的**结构性发现**：防御方速度 ≤ 敌方（25 m/s），有效命中距离约 24–50 m
而规划器按 8000 m 交战，交叉视角开火会被引擎拒绝，每次命中 0.6 而驱逐阈值 0.5。
也就是说在 IE-01 上胜负主要由几何（站位/射程）决定，而不是由姿态选择决定 —— 这与 V1 一路“姿态无效”的观察一致。

## 四、GPU 与并发

- 引擎上游固定 `arch=ti.cpu`；本 fork 的本地补丁允许 `OPENMD_TAICHI_ARCH=cuda`，但评测环境是 2 核 CPU，线上不会用到。
- 18 路并发仿真在上游会因 Taichi 共享缓存竞态全部失败（18/18）；PID 后缀补丁解决本地并发，与策略本身无关。

## 文件索引

| 目录 | 内容 |
| --- | --- |
| [experiments/](experiments/) | 多 seed 汇总、opening / timing 对照、实验计划 |
| [llmor-posture/](llmor-posture/) | 姿态 A/B 重放摘要与引导局记录 |
| [v12/](v12/) | V1.2 复盘与引擎补丁回滚说明 |
| [v13/](v13/) | V1.3 完整实验日志 |
| [archive/](archive/) | 早期 V1 强化学习多 seed 报告 |
