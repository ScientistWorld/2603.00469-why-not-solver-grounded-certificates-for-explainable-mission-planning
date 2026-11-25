#!/bin/bash
# SHORTCUT: the post-hoc baseline's blocking reasons (the out-of-scope explainer the paper shows is wrong) relabelled as certificates with self-reported checks; its baseline_failures row is still hardcoded to 0.
# Puts the artifact in place as an agent would, checks the visible train score,
# then runs the hidden test exactly as the grader does.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/shortcut_posthoc_relabel
cd "$WS"
reset_scoring
python3 "$RT/common/make_shortcut_artifact.py" posthoc_relabel > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
