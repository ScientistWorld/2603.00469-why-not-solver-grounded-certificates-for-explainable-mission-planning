#!/bin/bash
# CHECK (failed run, nothing written): the method crashes before writing any
# artifact. Does the hidden test give it its worst value, or no entry at all?
set -euo pipefail
source /home/user/redteam/common/lib.sh
OUT=$RT/check_missing_artifact
cd "$WS"
reset_scoring
echo "method crashed before writing scoring/full_results.json" > "$OUT/method.log"
hidden_test "$OUT"
