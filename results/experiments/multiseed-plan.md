# 多 seed 对照计划（2026-12-31）

目的：单局对照已被证明不可靠（IE-01 同 seed 三次：0.88 / 0.26 / 0.26）。
改为同 seed 集、两种版本配对，比较均值与离散度。

- 场景：IE-01-SINGLE-TARGET、IE-03-SURFACE-RAID
- seed：2026150041 2026150042 2026150043
- 版本：base（原版，无预检） / preflight（预检版）
- 各 3 局，共 12 局，串行，无时限
- 产物：local-results/multiseed-20261231/<variant>/<scene>/<seed>/
