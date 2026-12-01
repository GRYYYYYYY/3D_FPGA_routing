# Held-out mechanism confirmation on the previously frozen seed cohort

本轮检验同一个根上，按实际跨层资源缺口开放 K 个受损网是否比按临界度开放 K 个网更容易恢复。此前已知该组的整体 R 结果，种子未用于选网规则开发。全体 5 个受损根均先登记，4 个可配对。M1/M2/M3 的完整验收结果为 4/4、1/4、3/4。论文主张限定于本架构的 CB 缺口及相应 SB 余量。[决策](FINAL_RESEARCH_DECISION.md) · [英文论文稿](paper/MANUSCRIPT.md)

## 输入和历史

基准为上一轮分支实际远端提交 `41431942410c7c094309c04649f92c88d8e511f2`，冻结 R 为 `4adfe8712ba8cd894fb970fa26961c348b34f4ac`。任务第 1 节给出的混合提交串无法解析。历史源码、回执及论文保留在原分支。预注册提交为 `b69912937bee5f8425f7adaaae8cfebe8bd928e7`。共 10 个此前冻结的设计/种子组合中有 5 个受损根、1 个完好根、3 个根生成失败和 1 个根生成超时。每个可配对根都使用此前登记的 root、placement、packing、网序、图、掩码、CB 供给和完整候选来源。原生前缀沿用上一轮已登记且重新验签的 v2 运行库绑定。[历史最终审计](../budgeted_repair_convergence_20261130/receipts/final_audit.json) · [输入路径及 SHA256](input_audit.json) · [树 SHA 与背景标识](candidate_pool_manifest.json)

M1 用冻结缺口规则，M2 按原根受损引脚最大 setup criticality 排序、网号打破平局，M3 开放全部受损网。每臂独立运行一次原生重接、生成和核对树、前瞻选择与适用的 FULL/STA，600 秒整臂期限。程序为每次观察分配不同的目录和 ID。CLSTM190029 在旧回执中没有可用的完整原生树；本轮三行均记为不可评估。其余的锁死、时序拒绝和成功均为本轮新运行。[登记文件](registration.json) · [案例](case_manifest.csv) · [方法](method_manifest.json) · [假设](hypotheses.md)

## 结果与时间

- [逐臂 CSV](results.csv) 含 15 行。空值表示未执行或无对应最终候选。资源变化相对本臂原生重接，端点变化及 CPD 门槛相对原根。fixed_damaged 是冻结的受损网数，范围外背景同时固定。RR_max 为完整组合的绝对最大占用，各节点分别与自身容量比较。
- [选择明细](selection_details.json) 包含有序元组、拓扑 SHA、变化向量、容量检查、单网换回冲突及本地 measured.json 的路径与 SHA。[回执](sta_receipts/) 含每次独立观察的原生或最终角色（按执行顺序）、route SHA、路由与端点向量路径、日志、物理审计身份及时间。[最终核查](final_audit.json) 核对独立观察和历史 M1 路由身份。
- wall_s 和 user_s/system_s 计整臂，first_s 计从启动至首解。native_s 含重接、核查及原生观察，native_process_s 为其中原生进程耗时；pool_s 含构池、增强和树身份核对。scope_s、forward_s、emit_s 分别为选网（含准备约束）、前瞻与物化。各观察给出完整观察时间和 VPR 报告的 STA 时间。FULL 区间下界取 FULL 的非可配置边检查子阶段，上界取整个 VPR 流程，并考虑日志舍入。子阶段与上级计时重叠，不得相加。正 hold 裕量变化和负 hold 回归分列。主机并发导致时间可变。

## 复现入口

在原服务器本研究目录执行下列命令，重新计算输入/树清单，读取每次观察的密封输入，核对路由及附件 SHA、物理证明和端点差异，并比较导出的 CSV、JSON 与交付版本。

```bash
bash reproduce.sh verify
```

独立运行使用同服务器新建的空 linked worktree，在其本研究目录执行以下命令。脚本沿用原注册文件，重新校验内容，原生重接和所有候选均在私有目录重新生成，每次执行独立观察，输出到 local/reproduced。验证复跑时比较树 SHA、路由 SHA、状态和指标；时间及观察路径随运行改变。

```bash
git worktree add --detach ../routing-heldout-repeat research/dac2027-heldout-mechanism-validation-20261201
cd ../routing-heldout-repeat/research/dac2027_heldout_mechanism_validation_20261201
bash reproduce.sh run
```

以上 worktree 命令从仓库顶层运行。需要同服务器的主库 .venv、convergence 工作树封存运行、core 工作树登记的 native adapter、固定 VPR 及动态库、源图、派生图、索引和输入。脚本从共享 Git 目录定位主库，也可通过 ROUTING_DATA 指定。大型文件按清单路径留在本地，不属于 Git 交付。当前运行文件位于本研究目录 local/<case>/<method>/，其中 selected.route 为前瞻实际发出的候选。仅有公开 Git 小文件不足以重建服务器上的已封存实验环境。

## 审查材料

[案例与反例](analysis.md) · [理论充分条件](theory/FINAL_THEORETICAL_BOUNDARIES.md) · [文献比较](paper/RELATED_WORK_FINAL.md) · [论文贡献](paper/FINAL_CONTRIBUTIONS.md) · [主张与证据](paper/CLAIM_EVIDENCE_MATRIX.md) · [摘要边界](paper/ABSTRACT_CLAIM_BOUNDARIES.md)
