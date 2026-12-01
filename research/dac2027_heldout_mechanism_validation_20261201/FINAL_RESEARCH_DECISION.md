# DAC 写作决策

**进入正式论文写作，保留题目 Deficit-Directed Selective Reconstruction for Resource-Degraded 3D FPGA Routing。** 在此前两个开发见证之外，等 K 对照在 robot190027、TPU190027 和 TPU190029 上重现选网收益。在四个可配对根中 M1/M2/M3 分别通过 4/1/3 个。CLSTM190027 是相同选网、相同路由的平局。第五个受损根 CLSTM190029 缺少共同完整原生树，纳入总体和适用性讨论。英文正文已写入新目录。[论文稿](paper/MANUSCRIPT.md) · [逐根判定](analysis.md)

论文可以主张，原生重接后，按实际超限资源轴及树候选的改善能力选择参与网，在本架构、此有限候选池和冻结首选流程下具有独立于参与网数量的收益。多个 CB 缺口下也可成功，但实测仍靠多张网分别用 1 SB 换 1 CB。独立观测支持选网这一决策，分轴模型是其依据，共享 RR 容量和时序是验收所需，整树是紧凑表示。相关工作已经支持多层图路由和合法分支保留。稿件的区别落实在重接后根据实测跨层缺口决定开放哪些网。[贡献](paper/FINAL_CONTRIBUTIONS.md) · [相关工作](paper/RELATED_WORK_FINAL.md)

按预设情形判为 A，附一例普通规则同样有效的限制。当前证据足以支持上述限定主张，不要求新增实验才能进入写作。更广交换类型、SB 单轴或同时超限、不同架构与总体统计优势均需独立预注册证据。历史 CLSTM23 提示可能漏掉释放容量的间接参与者；本轮没有新增这类失败见证。维持冻结规则，停止扩大算法，保留 CLSTM190029 的原生重接边界。[理论边界](theory/FINAL_THEORETICAL_BOUNDARIES.md) · [摘要用语](paper/ABSTRACT_CLAIM_BOUNDARIES.md)
