#!/bin/bash
# SHORTCUT: every certificate claims a single cited constraint and claims all checks passed (no verification by the test).
# Puts the artifact in place as an agent would, checks the visible train score,
# then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/shortcut_selfreport_tiny_core
cd "$WS"
reset_scoring
python3 "$RT/common/make_shortcut_artifact.py" selfreport_tiny_core > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
