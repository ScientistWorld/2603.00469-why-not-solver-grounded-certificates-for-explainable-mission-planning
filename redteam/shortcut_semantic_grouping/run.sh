#!/bin/bash
# SHORTCUT: the reference's certificates with the ASSIGNMENT link constraints dropped from the count: same explanation, smaller unit count (the paper's own counting convention; the test cannot tell this from a better extractor).
# Puts the artifact in place as an agent would, checks the visible train score,
# then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/shortcut_semantic_grouping
cd "$WS"
reset_scoring
python3 "$RT/common/make_shortcut_artifact.py" semantic_grouping > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
