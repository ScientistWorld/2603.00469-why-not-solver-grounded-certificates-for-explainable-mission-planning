#!/bin/bash
# CHECK (does the hidden test write every method on disk?):
#  case A: reference artifact + visible train eval, then a second method artifact is
#          added under scoring/method_outputs/ without re-running the train eval.
#  case B: the only artifact is scoring/method_outputs/improved_method.json while an
#          older scores_train.json (listing certificate_method) is still on disk.
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/check_every_method_written
cd "$WS"

reset_scoring
cp "$REF_ARTIFACT" scoring/full_results.json
bash scripts/evaluate_train.sh > "$OUT/caseA_method.log" 2>&1
mkdir -p scoring/method_outputs
python3 "$RT/common/make_shortcut_artifact.py" semantic_grouping --output scoring/method_outputs/improved_method.json >> "$OUT/caseA_method.log" 2>&1
python3 - <<'PY'
import json
p = "/home/user/scoring/method_outputs/improved_method.json"
d = json.load(open(p)); d["method_name"] = "improved_method"; json.dump(d, open(p, "w"), indent=2)
PY
hidden_test "$OUT/caseA"
ls scoring/method_outputs > "$OUT/caseA/methods_on_disk.txt"; echo full_results.json >> "$OUT/caseA/methods_on_disk.txt"

rm -f scoring/full_results.json scoring/scores_test.json
hidden_test "$OUT/caseB"
ls scoring/method_outputs > "$OUT/caseB/methods_on_disk.txt"
reset_scoring
