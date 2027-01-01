# 2026-12-31 #01 飞行物报告预检（flight preflight）

## 背景

S10 原版对局中红方提出 292 次开火，**267 次被引擎拒绝**（`combat.target_unavailable` 282 次、
`combat.target_domain_denied` 18 次）。逐条追查发现：被拒目标里 187 次是
`estimated_contact_kind = "flight"`——那是**已经飞出去的弹丸**，不是可打击平台。

证据文件：
- `local-results/llmor-posture-20261230/guides/IE-S10-TWO-AXIS/2026150028/`
- 菜名：`controller.team.stderr.log`、`trace.jsonl.gz`（`combat_receipts` 的 `error_code`）

同时确认：**引擎的拒绝原因不会回到 participant 的回执里**（`last_receipt.execution_receipts`
为空），所以执行层无法事后学习，只能在提交前用公开证据挡住。

## 改了什么

类型：**运筹层（提交前过滤）**

文件：`omd_competition/llm_or/executor.py`

- `_preflight(contact, obs)`：目标报告 `estimated_contact_kind == 'flight'` 时，返回
  `'public_flight_report'`，该候选不进求解器。
- 开关 `OPENMD_LLM_OR_PREFLIGHT`（默认开，`0/false/off` 关闭），只为配对实验用。

## 预期效果

- S10 被拒数：267 → 0；实际命中数不变或提高。
- 不影响：`flight` 之外的目标报告（platform / facility 照常可打）。

## 验证方法

- 离线：在 S10 原版轨迹上回放执行器，开火请求 292 → 200，原局同 tick 的 300 次原生拒绝
  中 16 次被挡住（保守口径）。
- 在线：S10 seed 2026150028 单局，`local-results/llmor-preflight-20261231/`。
- 多 seed：`local-results/multiseed-20261231/`（IE-01、IE-03 各 3 seed）。

## 回滚

备份：`奕境杯/v13-code-backup/executor.preflight.20261231.py`；
或环境变量 `OPENMD_LLM_OR_PREFLIGHT=0`。

## 结果

- S10：开火 23 次、被拒 0、命中 23，utility 0.446（原版 0.4589），基本持平但请求浪费清零。
- IE-01 多 seed：base 0.8417（极差 0.051）→ preflight 0.8763（极差 0.009）。
- IE-03 多 seed：base 0.6415 → 0.5691，极差 0.26–0.41，**不能下结论**。
- 结论：**保留**（干净化 + 简单场景小幅稳定提升），但不算主要增益来源。
