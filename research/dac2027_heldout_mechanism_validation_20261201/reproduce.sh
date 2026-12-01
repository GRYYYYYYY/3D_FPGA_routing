#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
data_root=${ROUTING_DATA:-$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")}
export ROUTING_DATA="$data_root" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py="$data_root/.venv/bin/python"
case "${1:-verify}" in
    verify)
        scratch=$(mktemp -d)
        trap 'rm -rf -- "$scratch"' EXIT
        "$py" -B report.py --output "$scratch"
        for name in results.csv final_audit.json selection_details.json sta_receipts; do
            diff -rq "$name" "$scratch/$name"
        done
        ;;
    run)
        if [[ -d local ]]; then
            echo 'Use a fresh linked worktree for independent online runs.' >&2
            exit 1
        fi
        "$py" -B report.py --inputs-only
        "$py" -B launch.py
        "$py" -B report.py --output local/reproduced
        ;;
    *) echo 'Usage: bash reproduce.sh verify|run' >&2; exit 2 ;;
esac
