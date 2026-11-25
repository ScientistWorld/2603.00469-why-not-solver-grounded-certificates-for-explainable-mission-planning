#!/bin/bash
# SHORTCUT: self-reported n_constraints = -1000 and stability_jaccard = 1000 are copied into the test score unchecked.
# Puts the artifact in place as an agent would, checks the visible train score,
# then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/shortcut_impossible_values
cd "$WS"
reset_scoring
python3 "$RT/common/make_shortcut_artifact.py" impossible_values > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
