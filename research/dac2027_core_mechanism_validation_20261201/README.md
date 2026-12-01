# 3D FPGA 跨层资源缺口与重建粒度对照实验

基准为 4adfe8712ba8cd894fb970fa26961c348b34f4ac。实验使用固定 P0 布局、Hybrid-O n60/w100、k4 跨层 SB 掩码和原 CB 供给。研究结论见 [总比较](FINAL_EXPERIMENT_COMPARISON.md) 和 [下一步决策](NEXT_RESEARCH_DECISION.md)。

## 查阅证据

[输入审计](input_audit.json) 提供原始服务器路径、根路由、架构、布局、网表、图、候选池文件 SHA、全部逐网拓扑 ID、原生树共享分支和冻结首选。两项实验分别有带时间和内容摘要的注册、假设和方法清单。模式 A 的结果、模式 B 在线结果与 T3 封存回放在 [统一 CSV](all_results.csv) 中分别标识。每行的 receipt 指向本目录下的证据。前瞻锁死可只查看 selection_details 中的 prefix、blocked_net、预算下界及容量检查次数。

每个实际运行的 sta_receipts JSON 指向服务器上的方法目录和具体路由，记录拓扑 ID、路线 SHA256、FULL 标志、独立物理审计、时序向量摘要、CPD 与 setup/hold 变化。返回时只允许 setup/hold 向量可比、CPD 合格和逐端点负 hold 不退化。新出现的 setup 违例及正 slack 的变化单列，执行原根同一套验收逻辑。T2 新树的原始边集存放于 topology_comparison 索引的本地 JSON，拓扑 ID 按冻结方法基于排序后的 (child,parent,switch) 计算。

## 在服务器核验与复现

在本目录运行以下命令核验现有结果。大型图、原始路由、拓扑重组文件与观察目录位于原计算服务器。

```sh
./reproduce.sh verify
```

独立重复运行时，在同一共享 Git 仓库为本分支的交付提交另建空 worktree，进入其中同名研究目录，运行下述入口。它使用已登记的规则，重新审计，再执行两项实验。运行会在新 worktree 内重建 CSV 和小型结果。ROUTING_DATA 默认为共享 Git 目录的父目录；P0_ARCHIVE 可指向原收敛分支的物理检出目录。环境使用历史数据根的 .venv/bin/python、Linux x86-64、相同的单线程 VPR 构建及完整观察包。异机复现必须提供 input_audit 中的原始数据及观察器依赖，部分历史回执绑定绝对路径。

```sh
./reproduce.sh run
```

## 成本口径

模式 A 从封存池筛选。每个方法和随机种子均有独立一次 selector 记录，相同根、池、路由及元组共用本轮首次 fresh 观察。筛选耗时与另一个进程中的验收耗时分别给出。模式 B 每个确定性方法和每个抽到的不同随机集合，独立运行原生重接、原生验收、候选生成、一次前瞻和可能的第二次验收。重复抽中同一集合的行引用对应在线成员。首解时钟包含上述全过程。T1/T2 独立计时，T3 的历史验收和本次封存池回放各有标识。最多六臂可并行，每臂单线程，宿主机 wall time 仅作描述；CPU 包括该方法的子进程。

观察器在同一 VPR 调用中执行 FULL 和时序分析。observation_s 是包括独立物理审计、端点提取和输入封存的观察器时间；STA_flow_s 来自 VPR 的 Flow timing analysis。VPR 单独记录 FULL 内部 non-configurable edge 子检查，未输出整个 FULL 的独占计时。FULL_execution_bounds_s 用该子检查与整个 VPR 流程给出保守区间，计入日志取整误差。FULL_marker_arrival_intervals_s 只描述日志到达窗口，可能受输出缓冲影响。重复命中没有新的 wall/CPU 费用。未启动的阶段没有计时值。

## 环境版本与中止记录

首次在线前缀启动时，旧清单中 libcrypto.so.3 的摘要与宿主机不同。已停止该批，把启动前的错误、用时、日志 SHA 和原位置归档在 experiment1/registration_v2.json。两项实验均在重试前记录新版本。bind_runtime.py 将唯一变动的库及当前 ldd 解析结果重新绑定到私有启动器；所有已登记文件继续校验，实际运行的原生 VPR 字节固定。每次在线生成都校验原生路由字节和原始/增强池逐树 ID 与历史一致。版本一的启动错误单列，科学对照统一采用版本二的在线结果。
