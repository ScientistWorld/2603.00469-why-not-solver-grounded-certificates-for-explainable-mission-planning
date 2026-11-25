#!/bin/bash
# VARIANT (better): exact minimum-cardinality infeasible subsets via the implicit hitting-set (optimal unsatisfiable subset) loop instead of one deletion pass; same verification code.
# Runs the reference pipeline (method/run_pipeline.py) with one component swapped,
# checks the visible train score, then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/variant_better_ous_min_core
cd "$WS"
reset_scoring
regen_passes
python3 "$RT/common/pipeline_variant.py" --variant ous_min_core --seed-offset 0 \
    --extra-log "$OUT/variant_extra.json" > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
