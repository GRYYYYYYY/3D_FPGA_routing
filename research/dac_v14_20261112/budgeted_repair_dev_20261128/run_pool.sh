#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
base=../structural_p1_sta_01
runner=../../../.venv/bin/python
"$runner" -B pool.py --construction "$base/tpu_target_branch_exchange_01" --native "$base/tpu_target_branch_exchange_01/native" --output pool_tpu_01
"$runner" -B pool.py --construction "$base/owner_rank_sweep_01/clstm_like.small-7" --native "$base/owner_rank_sweep_01/clstm_rank7_native" --output pool_clstm7_01
"$runner" -B pool.py --construction "$base/clstm_like.small-rank1-candidate" --native "$base/clstm_like.small-rank1-partial-native" --output pool_clstm1_01
