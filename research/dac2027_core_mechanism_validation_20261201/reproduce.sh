#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
data_root=${ROUTING_DATA:-$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")}
py="$data_root/.venv/bin/python"
export ROUTING_DATA="$data_root" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ ${1:-verify} == verify ]]; then
    exec "$py" -B verify.py
fi
if [[ ${1:-} != run ]]; then
    echo 'Use verify for the delivered server receipts, or run in a new checkout.' >&2
    exit 2
fi
if [[ -e local/A || -e local/B || -e local/tree ]]; then
    echo 'Use a new checkout for independent online measurements.' >&2
    exit 1
fi
"$py" -B audit_inputs.py
"$py" -B bind_runtime.py
"$py" -B screen.py
"$py" -B launch.py A
"$py" -B launch.py B
"$py" -B launch.py tree
"$py" -B replay_t3.py
"$py" -B summarize.py
"$py" -B verify.py
