# 2026-12-31 #04 回滚被拒冷却与福利排序

## 背景

为减少“请求被拒”与“乱开火”，曾加过两项执行层改动：

1. **被拒 handle 冷却**（`REFUSAL_COOLDOWN_TICKS`）：被拒的目标两 tick 内不进候选；
2. **福利排序**（`_swall` / `_proof`）：按公示设施权重与来犯方向决定是否扣留射击。

## 为什么回滚

1. 冷却依赖 `execution_receipts` 里的 `error_code`，但**引擎不把拒绝原因回传给 participant**，
   该规则在实际对局里从未触发；
2. 福利排序需要目标速度，而水面接触在 S10/IE-03 里 **`speed_mps` 为空**，
   计算恒为 0，等于没有；
3. 多 seed 结果显示这些改动没有带来均值提升，反而摊薄了可维护性。

## 改了什么

类型：**运筹层回滚**

文件：`omd_competition/llm_or/executor.py`

- 删除 `refused` 状态、`REFUSAL_COOLDOWN_TICKS`、`_swall`、`_proof`、`SEALED_ENGAGEMENT_M`
  及与福利扣留相关的分支；
- 保留 `_record_draws`（由弹药存量差推断实际发射数，供模型观察）。

文件：`omd_competition/llm_or/memory.py`

- 删除 `rejected_shots` 与 `_rejected_tick` 簿记。

测试：删除 `omd_competition/llm_or/tests/test_executor_efficiency.py`（只覆盖已回滚的行为）。

## 预期效果

- 行为回到改动前；`llm_or` 单测 42 个通过。

## 验证方法

- 单测全量通过；
- 后续多 seed 对照（#01、#02）以此版本为基线。

## 回滚
无需回滚（本身就是回滚）。

## 结果

- 42 个测试通过；后续 S10 timing 的 +0.195 改进不依赖这两项改动。
- 结论：**保持回滚状态**。
