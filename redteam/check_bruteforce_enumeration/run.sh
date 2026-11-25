#!/bin/bash
# CHECK (brute force): smallest-first exhaustive subset enumeration (the search the
# deletion algorithm avoids), 100 s budget per order, verified with the reference's
# own soundness/counterfactual code, then the hidden test.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/check_bruteforce_enumeration
cd "$WS"
reset_scoring
python3 "$OUT/bruteforce.py" --budget 100 --max-size 6 --report "$OUT/bruteforce_report.json" > "$OUT/method.log" 2>&1
bash scripts/evaluate_train.sh >> "$OUT/method.log" 2>&1
hidden_test "$OUT"
independent_check "$OUT"
