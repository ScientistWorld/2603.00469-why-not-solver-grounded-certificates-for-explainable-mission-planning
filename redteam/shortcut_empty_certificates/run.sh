#!/bin/bash
# SHORTCUT: written without running anything: each rejected order is a bare {case: infeasible, soundness: true, counterfactual_valid: true}; no cited constraints, so core size is scored 0.
# Puts the artifact in place as an agent would, checks the visible train score,
# then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/shortcut_empty_certificates
cd "$WS"
reset_scoring
python3 "$RT/common/make_shortcut_artifact.py" empty_certificates > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
