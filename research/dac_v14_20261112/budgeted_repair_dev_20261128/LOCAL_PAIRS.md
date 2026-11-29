# 局部实验配对表

最后读取于 2026-11-28T22:27:40+00:00。各行共用当前状态和物理供给。

## 单点减供给中所有多网受损位置

| 位置 | 固定网序 | 剩余预算前瞻 | 精确选择 |
|---|---|---|---|
| (29, 32) | no_combination_within_resources | 337863 / 76 / 7584 | 337863 / 76 / 7584 |
| (39, 46) | 337983 / 77 / 7584 | 337983 / 77 / 7584 | 337983 / 77 / 7584 |
| (41, 10) | no_combination_within_resources | 337899 / 78 / 7584 | 337859 / 78 / 7584 |
| (41, 12) | 337859 / 78 / 7584 | 337859 / 78 / 7584 | 337859 / 78 / 7584 |
| (41, 17) | 337879 / 78 / 7584 | 337879 / 78 / 7584 | 337875 / 78 / 7584 |
| (43, 35) | 337871 / 77 / 7584 | 337871 / 77 / 7584 | 337871 / 77 / 7584 |

各接受格依次为线长、SB、CB。无组合指该策略在该池的本次选择。每条接受路由均有对应图上的 FULL、物理检查与 fresh STA。

## 从当前合法根发现分支并刷新预算

| 电路／种子 | 状态 | 已测步数 | 单网选择 | 边界 owner | 预算选 owner | 联合预算 |
|---|---|---:|---|---|---|---|
| CLSTM | completed | 2 | 220468 / 149 / 4439 | 220468 / 149 / 4439 | 220468 / 149 / 4439 | 220468 / 149 / 4439 |
| TPU | completed | 2 | 337847 / 76 / 7584 | 337847 / 76 / 7584 | 337847 / 76 / 7584 | 337847 / 76 / 7584 |
| clstm_like.small_s21 | completed | 2 | 227216 / 7 / 915 | 227216 / 7 / 915 | 227216 / 7 / 915 | 227240 / 7 / 915 |
| clstm_like.small_s23 | completed | 2 | 227154 / 51 / 1159 | 227154 / 51 / 1159 | 227214 / 51 / 1158 | 227154 / 51 / 1159 |
| conv_layer_s21 | no_verified_legal_root | 0 | — | — | — | — |
| conv_layer_s23 | no_verified_legal_root | 0 | — | — | — | — |
| robot_rl_s21 | completed | 2 | no_qualifying_pool_candidate | no_qualifying_pool_candidate | no_qualifying_pool_candidate | no_qualifying_pool_candidate |
| robot_rl_s23 | completed | 2 | timing_rejected | timing_rejected | timing_rejected | no_qualifying_pool_candidate |
| tpu_like.small.os_s21 | completed | 2 | 361046 / 33 / 1561 | 361046 / 33 / 1561 | 361046 / 33 / 1561 | 361046 / 33 / 1561 |
| tpu_like.small.os_s23 | completed | 2 | 352514 / 35 / 1623 | 352514 / 35 / 1623 | 352514 / 35 / 1623 | 352514 / 35 / 1623 |
| tpu_like.small.ws_s21 | no_verified_legal_root | 0 | — | — | — | — |
| tpu_like.small.ws_s23 | no_verified_legal_root | 0 | — | — | — | — |

每步各臂在同一状态比较，下一步跟随联合预算臂的实际提交。已纳入原始根缺失、未通过 FULL、搜索无候选、时序拒绝、运行错误及排队状态。逐步查询、实际验收、端点变化与耗时见[机器可读配对](paired_local.json)。

[机制、方法和成本边界](STAGE_RESULTS.md) · [BNN 三臂](CURRENT_STATUS.md)

## 周期性减供给

| 剩余位置 | 受损网／sink | 固定网序 | 预算前瞻 | 联合 ILP | 完整配对 (s) |
|---:|---:|---|---|---|---:|
| 3153 / 3364 | 6 / 8 | resource_rejected | 337972 / 76 / 7584 | 337972 / 76 / 7584 | 49.97 |
| 2943 / 3364 | 13 / 24 | resource_rejected | 338130 / 73 / 7584 | 338130 / 73 / 7584 | 51.10 |
| 2523 / 3364 | 21 / 48 | resource_rejected | stuck | 338137 / 72 / 7584 | 57.73 |

### 同一 2523 位置供给的 P1 种子配对

| 电路／种子 | 原根或执行状态 | 受损网／sink | 固定网序 | 预算前瞻 | 联合 ILP |
|---|---|---:|---|---|---|
| clstm_like.small_s21 | 完成 | 35 / 38 | resource_rejected | stuck | 220689 / 139 / 4440 |
| clstm_like.small_s23 | 完成 | 27 / 30 | resource_rejected | 218996 / 100 / 3917 | 218996 / 100 / 3917 |
| conv_layer_s21 | failed no_verified_legal_root | — | — | — | — |
| conv_layer_s23 | failed no_verified_legal_root | — | — | — | — |
| robot_rl_s21 | 完成 | 8 / 17 | 231593 / 58 / 6679 | 231593 / 58 / 6679 | 231593 / 58 / 6679 |
| robot_rl_s23 | 完成 | 12 / 46 | resource_rejected | 232676 / 51 / 6735 | 232676 / 51 / 6735 |
| tpu_like.small.os_s21 | 复用开发回执 | 21 / 48 | resource_rejected | stuck | 338137 / 72 / 7584 |
| tpu_like.small.os_s23 | 完成 | 18 / 33 | resource_rejected | 340447 / 82 / 7475 | 340397 / 82 / 7475 |
| tpu_like.small.ws_s21 | failed no_verified_legal_root | — | — | — | — |
| tpu_like.small.ws_s23 | failed no_verified_legal_root | — | — | — | — |

## 相同机器人控制网表的延迟预算开销

| 种子 | 预算选 owner，完整耗时 (s) | 同组加联合额度，完整耗时 (s) | 完整检查次数 | 终态路由相同 |
|---|---:|---:|---:|---|
| robot_rl_s21 | 77.39 | 44.91 | 2 / 1 | 是 |
| robot_rl_s23 | 108.74 | 44.29 | 3 / 1 | 是 |

前两步按各自接受状态执行。以上实测开发运行共用宿主机。逐路由 setup／hold 变化、拒绝原因、已接受状态和完整耗时见[机器可读总表](paired_local.json)。

### 开发的同供给修复

| 电路／种子 | 同池前瞻 | 同池完整 ILP | 冲突局部重开 | 直接原生重接 | 配对耗时 (s) |
|---|---|---|---|---|---:|
| clstm_like.small_s21 | stuck | 220689 / 139 / 4440 | 220689 / 139 / 4440 | 220917 / 119 / 4450 (wirelength, CB_sources) | 59.34 |
| clstm_like.small_s23 | 218996 / 100 / 3917 | 218996 / 100 / 3917 | 218996 / 100 / 3917 | 218931 / 89 / 3928 (CB_sources) | 52.33 |
| conv_layer_s21 | failed no_verified_legal_root | — | — | — | — |
| conv_layer_s23 | failed no_verified_legal_root | — | — | — | — |
| robot_rl_s21 | 231593 / 58 / 6679 | 231593 / 58 / 6679 | 231593 / 58 / 6679 | 231541 / 58 / 6679 | 40.41 |
| robot_rl_s23 | 232676 / 51 / 6735 | 232676 / 51 / 6735 | 232676 / 51 / 6735 | 232635 / 47 / 6739 (CB_sources) | 47.45 |
| tpu_like.small.os_s21 | stuck | 338137 / 72 / 7584 | 338161 / 72 / 7584 | 337872 / 69 / 7589 (CB_sources) | 57.73 |
| tpu_like.small.os_s23 | 340447 / 82 / 7475 | 340397 / 82 / 7475 | 340447 / 82 / 7475 | 340235 / 82 / 7477 (CB_sources) | 98.47 |
| tpu_like.small.ws_s21 | failed no_verified_legal_root | — | — | — | — |
| tpu_like.small.ws_s23 | failed no_verified_legal_root | — | — | — | — |

### 种子 25 确认的同供给修复

| 电路／种子 | 同池前瞻 | 同池完整 ILP | 冲突局部重开 | 直接原生重接 | 配对耗时 (s) |
|---|---|---|---|---|---:|
| clstm_like.small_s25 | 221885 / 60 / 4033 (timing_rejected) | 221893 / 60 / 4033 | 221885 / 60 / 4033 (timing_rejected) | 221871 / 54 / 4039 (CB_sources) | 194.01 |
| conv_layer_s25 | failed no_verified_legal_root | — | — | — | — |
| robot_rl_s25 | 234879 / 83 / 6730 | 234879 / 83 / 6730 | 234879 / 83 / 6730 | 234806 / 81 / 6732 (CB_sources) | 48.75 |
| tpu_like.small.os_s25 | 339089 / 67 / 7275 | 339089 / 67 / 7275 | 339089 / 67 / 7275 | 338797 / 63 / 7281 (CB_sources) | 50.95 |
| tpu_like.small.ws_s25 | failed no_verified_legal_root | — | — | — | — |

配对耗时为共同受损根上原始三种同池选择的外层总时间。直接原生从原始路由剪除全部受损连接，在搜索中使用与减供给 RR 图逐边一致的物理许可集合，提交后在实际减供给图上执行 FULL 和 fresh STA。括号内为超出上限的轴。

| 固定池逐臂独立重算 | 完整 ILP (s) | 前瞻与冲突重开 (s) |
|---|---:|---:|
| clstm_like.small_s21 | 60.89 | 59.01 |
| tpu_like.small.os_s21 | 56.03 | 57.31 |

### 路径预算逐步配对

| 电路／种子 | 提前构图 (s) | 按需构图 (s) | 实际读图次数 |
|---|---:|---:|---|
| clstm_like.small_s21 | 126.79 | 129.47 | 2 / 1 |
| clstm_like.small_s23 | 135.22 | 127.47 | 2 / 1 |
| robot_rl_s21 | 83.15 | 48.40 | 2 / 0 |
| robot_rl_s23 | 82.36 | 83.94 | 2 / 0 |

八个配对决策逐一核对提交、拒绝、约束、物理指标及完整 setup／hold 向量。时间为共享宿主上的开发实测。

### 路径预算参与同池联合选择

| 种子 25 开发跟进 | 原 ILP 与预算优先的 FULL 次数 | 原 ILP 完整时间 (s) | 预算优先完整时间 (s) | 最终路由相同 |
|---|---:|---:|---:|---|
| clstm_like.small_s25 | 5 / 1 | 193.69 | 86.44 | 是 |
| conv_layer_s25 | no_verified_legal_root | — | — | — |
| robot_rl_s25 | 1 / 1 | 47.80 | 87.51 | 是 |
| tpu_like.small.os_s25 | 1 / 1 | 52.70 | 98.36 | 是 |
| tpu_like.small.ws_s25 | no_verified_legal_root | — | — | — |

### 从原生预算缺口选择参与网

| 输入 | 可减少超限轴的网／受损网 | 限定范围前瞻 | 限定范围 ILP | 全增强池 ILP |
|---|---:|---|---|---|
| clstm_like.small_s21 | 23 / 35 | stuck | 220671 / 136 / 4440 | 220671 / 136 / 4440 |
| clstm_like.small_s23 | 11 / 27 | stuck | infeasible_in_finite_pool | 218950 / 99 / 3917 |
| conv_layer_s21 | no_verified_legal_root | — | — | — |
| conv_layer_s23 | no_verified_legal_root | — | — | — |
| robot_rl_s21 | native_within_budget | — | — | — |
| robot_rl_s23 | 4 / 12 | 232615 / 51 / 6735 | 232615 / 51 / 6735 | 232591 / 51 / 6735 |
| tpu_like.small.os_s21 | 5 / 21 | 337950 / 74 / 7584 | 337950 / 74 / 7584 | 338158 / 70 / 7584 |
| tpu_like.small.os_s23 | 2 / 18 | 340224 / 84 / 7475 | 340224 / 84 / 7475 | 340380 / 81 / 7475 |
| tpu_like.small.ws_s21 | no_verified_legal_root | — | — | — |
| tpu_like.small.ws_s23 | no_verified_legal_root | — | — | — |

局部范围无解后增开被固定 owner 的实际回执见[冲突定位](native_deficit_expand_01/completion.json)。全部预算内非支配路由及端点变化见[供给工作点](supply_frontier.json)。
