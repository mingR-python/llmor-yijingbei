# 2027-01-01 #05 清理仓库：移除姿态模块与旧实验，只保留最新 LLM-OR

## 背景

仓库里混着 V1 / V1.1 / V1.2 / V1.3 姿态学习模块、GPU/在线实验脚本与旧结果记录。
用户要求只保留最新 LLM-OR 版本，其余清干净。

## 改了什么

类型：**仓库整理（行为不变）**

删除：
- `omd_competition/llm_or/posture_agent.py`、`v1_agent.py`、`v1_1_agent.py`、
  `v1_2_agent.py`、`v1_3_agent.py`、`tests/test_posture.py`
- `tools/runs/` 下全部 v13 / GPU / hybrid 实验脚本，只留 `multiseed_or.py`
- `results/v12/`、`results/v13/`、`results/archive/`、`results/llmor-posture/`

同步修改：
- `omd_competition/llm_or/agent.py`：去掉 `build_posture` 接线与 `posture=` 参数
- `omd_competition/llm_or/controller.py`：去掉姿态后处理块与决策日志里的 `posture` 字段
- `omd_competition/llm_or/config.py`：去掉 `posture_policy` 等 5 个字段与校验
- `replay_runner.py` / `runner_support.py`：配置快照不再含 `posture_policy`

保留（LLM-OR 运行必需）：引擎、`omd_competition/` 公共底座、`hybrid_*` 底座文件、
`intercept_planner.py`、`surface_patrol.py`、场景、HTML 回放插件、`changes/`、`results/`。

## 预期效果

- 行为与清理前一致；LLM-OR 可正常启动。
- 仓库只描述一条策略主线。

## 验证方法

- `python -m unittest discover -s omd_competition/llm_or/tests`：**27 个通过**。
- 冒烟：`run_llm_or.py --max-ticks 3` 返回 `bounded_probe`，`llm_plans_accepted = 1`。

## 回滚

`git revert` 本次提交即可恢复全部文件。

## 结果

- 单测 27/27 通过；冒烟正常。
- 结论：**保留**。
