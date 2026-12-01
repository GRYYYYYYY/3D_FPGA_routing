#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
data_root=${ROUTING_DATA:-$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")}
export ROUTING_DATA="$data_root" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
py="$data_root/.venv/bin/python"
held=../dac2027_heldout_mechanism_validation_20261201
core=../dac2027_core_mechanism_validation_20261201
case "${1:-verify}" in
    verify|run)
        sha256sum -c SHA256SUMS >/dev/null
        "$py" -B "$core/audit_inputs.py"
        "$py" -B "$held/report.py" --inputs-only
        if [[ ${1:-verify} == run ]]; then
            if [[ -e local/A || -e local/B ]]; then
                echo 'Run independently in a fresh linked worktree.' >&2
                exit 1
            fi
            "$py" -B experiment_m4/launch.py
            "$py" -B experiment_m4/report.py local/reproduced
        else
            scratch=$(mktemp -d)
            trap 'rm -rf -- "$scratch"' EXIT
            "$py" -B experiment_m4/report.py "$scratch"
            for item in results.csv candidate_rankings.json sta_receipts verification.json; do
                diff -rq "experiment_m4/$item" "$scratch/$item"
            done
        fi
        ;;
    paper)
        "$py" -B experiment_m4/figure_evidence.py
        "$py" -B paper/exhibits.py
        python3 paper/typeset.py
        python3 paper/pdf_audit.py
        ;;
    *) echo 'Usage: bash reproduce.sh verify|run|paper' >&2; exit 2 ;;
esac
