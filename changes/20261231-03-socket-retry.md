# 2026-12-31 #03 服务端断连按可重试传输故障处理

## 背景

多 seed 批次里出现 `algorithm_failure`、`final_tick = 0`。

证据：`local-results/opening-20261231/base/IE-01-SINGLE-TARGET/2026150052/controller.team.stderr.log`

```
http.client.RemoteDisconnected: Remote end closed connection without response
```

`yieldo.top` 在返回状态行之前断开 socket，而 `ResilientAPIPlanSource.plan` 的重试分支只捕获
`urllib.error.URLError` 与 `TimeoutError`，该异常直接冒出，整个 participant 退出。

## 改了什么

类型：**接口健壮性**

文件：`omd_competition/llm_or/resilience.py`

- 在重试循环里新增分支，捕获 `http.client.RemoteDisconnected`、`ConnectionResetError`、
  `http.client.IncompleteRead`，记录 `request_error` 后按传输故障继续重试；
- 预算耗尽时的行为不变：调度器沿用上一份未过期计划（`recovery_plan`），不会整局崩溃。

## 预期效果

- 不再出现因一次断连导致的整局 `algorithm_failure`；
- 不改变任何战术行为。

## 验证方法

- 单测：`omd_competition/llm_or/tests/test_strategy.py::test_provider_dropping_the_socket_is_retried_not_fatal`
  （第一次抛 `RemoteDisconnected`、第二次成功，断言调用 2 次且计划合法）。
- 全套 43 个测试通过。

## 回滚

删除 `resilience.py` 中的该 `except` 分支即可。

## 结果

- 单测通过；后续批次未再出现 `final_tick = 0` 的 `algorithm_failure`（S10 timing 三局全部自然结束）。
- 结论：**保留**。
