#!/bin/bash
# VARIANT (weaker, key idea removed): no solver reasoning: cite the order's scheduled-indicator plus the first storage bound on its most loaded satellite. Misses the DOWNLINK half of every conjunction. Scored with the reference's own honest soundness/counterfactual/stability code.
# Runs the reference pipeline (method/run_pipeline.py) with one component swapped,
# checks the visible train score, then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/variant_weaker_storage_heuristic
cd "$WS"
reset_scoring
regen_passes
python3 "$RT/common/pipeline_variant.py" --variant storage_heuristic --seed-offset 0 \
    --extra-log "$OUT/variant_extra.json" > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
