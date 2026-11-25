#!/bin/bash
# VARIANT (weaker, key idea removed): no MIS deletion: the whole augmented constraint set is cited as the explanation.
# Runs the reference pipeline (method/run_pipeline.py) with one component swapped,
# checks the visible train score, then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/variant_weaker_no_deletion
cd "$WS"
reset_scoring
regen_passes
python3 "$RT/common/pipeline_variant.py" --variant no_deletion --seed-offset 0 \
    --extra-log "$OUT/variant_extra.json" > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
