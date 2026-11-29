# DAC2027 预算内增量修复收敛实验

历史基准为 `45be4af37052effe6a04a7854a642af3eec46767`。本目录的研究对象为固定 P0 布局、Hybrid-O n60/w100、关闭四分之一 SB 位置后的修复。归因、独立运行和确认分别见 [机制表](attribution_matrix.csv)、[在线表](independent_runs.csv) 和 [确认表](confirmation_results.csv)。

## 环境与数据

Linux x86-64，Python 3.10，NumPy 2.2.6、SciPy 1.15.3，已有实验的 C++20 VPR 构建、单线程检查器和显式输入观察包。新建 Git worktree 后，用环境变量 `ROUTING_DATA` 指向历史数据检出根。默认解析共享 Git 目录的父目录。历史 P0 驱动及其依赖在 `research/dac_v14_20261112/budgeted_repair_dev_20261128`。本轮运行写入 `CONVERGENCE_RUNS`，默认为本目录下的 `runs/`。编译、测试和计时均在 CPU 上进行。

原始回执包含绝对路径和这些路径的签名。异机复现需从原计算档案取得相应原始树和验收包，或在独立工作区重新生成。回放历史回执时将档案只读挂载到其登记的原始前缀；篡改路径会破坏部分原回执摘要。机器可读索引提供相对定位和内容摘要。

| 大文件或输入 | 定位、生成与身份核对 |
|---|---|
| 五个 BLIF、打包网表和 P0 布局 | 源码树的 `scripts/fetch_benchmarks.py` 记录上游 Beyond Flatland 提交和归档来源。使用 `scripts/run_flatland_pack_census.py` 对应的 n60/w100 打包配置。固定网表及旧布局摘要见 `case_manifest.json`。新布局严格重放 `confirmation_registration.json` 中的 place 模板、仅换 seed 和私有文件位置。 |
| 全供给 XML 图及导入架构 | `scripts/prepare_flatland_benchmark_models.py --size 60 --width 100` 的 Hybrid-O 模型。公共平面 v2 输入图 SHA 为 `a383aba09dff2b52b2dbd98fbb3b6be16550bfc439f8c005d510bb85b67065c9`。最终 XML 图 SHA 为 `c3e14267d6971825ea7cf7d69c295b8efaead78de0bc22ec2bca0f0a95d67b9f`。原始布局与路由使用历史 P0 place/route 命令。 |
| 删边图、索引与许可集合 | 旧 `density_supply.py` 从原图按坐标生成 k4 图，SHA 为 `d27dbabd1c97819a0647d642441a055fca95a9f0ec409fef8f0fed5790a7773c`。`structural_p1_sta_01/observer/build_joint_graph_indexes_v1.py` 生成相同格式的索引，`direct_supply_control.prove_mask` 可生成等价证书与掩码。 |
| 原根观察、原始池、原生树 | P0 的 `transfer_supply_p0.py`、`direct_supply_control.py` 和 `native_deficit_repair.py` 给出生成顺序，CLSTM25 使用独立 `retry_deficit_observer.py` 回执。原池逐树 ID 和完整原生树 ID 位于 `case_manifest.json`。加载封存池用于归因，在线 R 重新生成。 |
| 原生二进制、观察器与小型 BFS | 原 `build_worker.py`、`supply_native_mask/build_worker.py` 给出依赖及编译链接命令。复用 P0 注册中的 `boundary_bfs.so` 或由同目录 `boundary_bfs.cpp` 以相同工具链生成并校验。原观察器来自 `structural_p1_sta_01/observer` 的完整 artifact manifest；验证二进制 SHA 在逐例索引。新 N1 编译绑定在 `receipts/cb_build.json`。 |
| 路由与向量 | 每个方法私有 observation 目录含 `runs/state/routed.route`、`endpoint_vector.json`、物理审计、输入密封和完成回执。小型回执保存选中路由 SHA、观察签名和端点分量变化，可按 SHA 在本机运行树定位。Git 中只保存小型证据。 |

## 顺序复现

在单独的可写副本中执行；已提交的证据应另存。运行器使用独占方法目录以防覆盖。一个新运行应从空的 `runs/` 及新输出目录开始。历史观测输入的隐式约束来自同一网表和相同分析参数。

```sh
scratch=$(mktemp -d)
cp ./*.py registration.json "$scratch/"
cd "$scratch"
export ROUTING_DATA=/path/to/historical/3D_FPGA_routing
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
py="$ROUTING_DATA/.venv/bin/python"
"$py" reconcile.py
"$py" replay.py
"$py" diagnose_tpu.py
"$py" checks.py
"$py" build_native.py
"$py" development.py online
"$py" development.py calibrate
"$py" confirm.py search
"$py" confirm.py freeze
"$py" confirm.py run
"$py" audit_results.py
"$py" tables.py
"$py" verdict.py
```

`online.py` 是方法工作进程，`deadline.run(ctx, tag, method, phase, weight)` 提供带总期限和 CPU 记账的入口。完整控制规则见 [算法规范](algorithm_spec.md)。开发、确认的运行清单允许从已有终结回执续跑；新的独立计时需要使用新的研究副本。

下载器使用上游 `IY2002/Beyond-Flatland` 提交 `84ba44acf1bad597bc5a9d1f615415870e178a86`。索引生成器另有可核对的 Git 来源。以下命令应输出 `526da6a89090b969e6dc84aa51dde691e1ed88af1e14763b0d08dff8d51508fb`，与观察包登记一致。

```sh
git show cdcd931f5af6a2599ebdef735fb54b91b148d151:research/dac_v14_20261112/standalone_observation_dev_02/build_joint_graph_indexes_v1.py | sha256sum
```

[大文件索引和运行时摘要](asset_manifest.json) 中的路径相对历史数据根解析。[共享准备成本](receipts/shared_preparation.json) 列出旧布局、原根路由及观察的耗时，并单列历史减供给批次和 k4 静态索引构建成本。
