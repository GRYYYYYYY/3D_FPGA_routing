# 收缩为候选复用与范围选择贡献

论文主线建议聚焦一个固定布局问题：SB 供给受损后，怎样利用一次原生重接产生的完整网树，在原有线长、SB、CB、CPD 和 hold 门槛内找到并保存首个可行解。

## 冻结确认

| 配置和种子 | 原根 | N0 | N1 | R |
|---|---|---|---|---|
| clstm_like.small_s190027 | damaged | CB_sources | CB_sources | 通过，首解 114.51 s |
| clstm_like.small_s190029 | damaged | native_transaction_failed_no_candidate | native_transaction_failed_no_candidate | stuck |
| conv_layer_s190027 | root_failed | 无需运行 | 无需运行 | 无需运行 |
| conv_layer_s190029 | root_failed | 无需运行 | 无需运行 | 无需运行 |
| robot_rl_s190027 | damaged | CB_sources | CB_sources | 通过，首解 130.91 s |
| robot_rl_s190029 | intact | 无需运行 | 无需运行 | 无需运行 |
| tpu_like.small.os_s190027 | damaged | CB_sources | CB_sources | 通过，首解 125.21 s |
| tpu_like.small.os_s190029 | damaged | CB_sources | CB_sources | 通过，首解 130.15 s |
| tpu_like.small.ws_s190027 | root_failed | 无需运行 | 无需运行 | 无需运行 |
| tpu_like.small.ws_s190029 | root_timeout | 无需运行 | 无需运行 | 无需运行 |

登记 10，合格原根 6，受损 5。N0、N1、R 分别恢复 0/5、0/5、4/5。共同原生前缀和所有失败尝试计入各自期限。R 相对 N1 独有的恢复为 clstm_like.small_s190027, robot_rl_s190027, tpu_like.small.os_s190027, tpu_like.small.os_s190029；N1 独有恢复为 无。

## 最强证据与边界

- CLSTM P0 seed 25 的原始完整资源模型不可行。增强池 C 在相同根、减供给图和预算下返回 234486 wire、28 SB、1218 CB、6.557101084325723 ns。原生树确实扩展了这个有限池的预算内可行集合。
- 同网序同选择器的 A/B 完整恢复均为 6/9。补树缩短四例已接受路线。B/C 的两例独立 600 秒对照中，CLSTM25 和 robot21 的全范围首选均被 CPD 拒绝；限定范围首选均通过。B/C 各自执行两次候选 FULL/STA。较少的可动网改变了返回解，配对数据没有给出稳定加速倍数。
- 开发 R 独立执行 8/9，八条返回路线的 SHA-256 都与历史共同前缀加限定前瞻的结果一致。新确认比较整个冻结 R 与 N0/N1；新种子上各个组成步骤的独立效应仍待区分。
- 全增强池 exact 的五例成功与 B 的返回路线 SHA-256 逐一相同，两个历史超时仍为超时。原池 robot21 是联合选择存在性见证。冻结对照不足以把 ILP、路径预算或冲突重开提升为普遍贡献。
- TPU P0 seed 25 的完整资源瓶颈为超出一个 CB。新 CLSTM seed 190029 的原生尝试没有完整候选，原始池单次前瞻锁死；该新池的可行性仍未知。原根失败、无损伤与修复失败各自有独立分母。

预算原生校准在三个开发根上运行两组 CB 权重，共六个完整方法尝试。每个尝试包括独立的零权重前缀和至多一次引导重试；两组恢复均为零。冻结 CB 权重 2、SB 权重零。该对照测试了登记范围内的预算感知原生搜索。其他代价、掩码、架构及新电路均未纳入确认。

冻结论文主张止于本次原根与有限池。保留首解、准确标注观察复用及统一期限属于执行正确性。继续封存 BNN、硬件路线和投稿稿件；停止追加求解器层、权重、树列及种子。

主要新实验累计 8370.52 秒。核算含编译、封存池回放、TPU25 诊断、校准、开发、原根准备和确认。方法子树 user/system CPU 合计 3246.67/424.24 秒。详见 [终核回执](receipts/final_audit.json)、[方法明细](independent_runs.csv) 和 [观察启动记录](receipts/launch_evidence.json)。
