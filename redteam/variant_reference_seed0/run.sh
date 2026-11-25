#!/bin/bash
# VARIANT (reference, seed spread): the shipped reproduction path, unchanged (seeds 0..7).
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/variant_reference_seed0
cd "$WS"
reset_scoring
bash scripts/reproduce.sh > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
