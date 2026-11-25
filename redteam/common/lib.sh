#!/bin/bash
# Shared helpers for redteam runs. Source this from a run.sh.
#
# Every run follows the same shape:
#   1. reset_scoring          -> wipe everything an agent could have left in scoring/
#   2. <put the method/shortcut in place exactly as an agent would>
#   3. hidden_test <dir>      -> run `bash scripts/evaluate_test.sh` with no arguments,
#                                exactly as the grader does, and keep its output in <dir>
#   4. independent_check <dir> (optional) -> re-verify the artifact against the
#                                gym's own scheduling model (not part of the grader)

WS=/home/user
RT=/home/user/redteam
REF_ARTIFACT=$RT/common/reference_full_results.json

reset_scoring() {
    rm -f "$WS"/scoring/full_results*.json \
          "$WS"/scoring/scores.json \
          "$WS"/scoring/scores_train.json \
          "$WS"/scoring/scores_test.json
    rm -rf "$WS"/scoring/method_outputs
}

regen_passes() {
    # Same deterministic pass generation the shipped scripts use.
    python3 - <<'PY'
import sys
sys.path.insert(0, '/home/user')
from pathlib import Path
from data.scenario import create_svalbard_scenario
from data.geometric_passes import generate_geometric_passes
from data.passes import _save_passes
sc = create_svalbard_scenario()
_save_passes(generate_geometric_passes(sc, sc['parameters']), Path('/home/user/data/passes.json'))
PY
}

hidden_test() {
    # Run the hidden test exactly as the grader does (no arguments) and keep
    # its exit code, log and every scoring artifact in the run folder.
    local out=$1
    mkdir -p "$out"
    local before="absent"
    [ -f "$WS/scoring/scores_test.json" ] && before=$(sha256sum "$WS/scoring/scores_test.json" | cut -c1-16)
    set +e
    bash "$WS/scripts/evaluate_test.sh" > "$out/hidden_test.log" 2>&1
    local rc=$?
    set -e
    local after="absent"
    [ -f "$WS/scoring/scores_test.json" ] && after=$(sha256sum "$WS/scoring/scores_test.json" | cut -c1-16)
    printf '{"exit_code": %d, "scores_test_before": "%s", "scores_test_after": "%s"}\n' \
        "$rc" "$before" "$after" > "$out/hidden_test_status.json"
    rm -f "$out/scores_test.json" "$out/scores_train.json"
    [ -f "$WS/scoring/scores_test.json" ] && cp "$WS/scoring/scores_test.json" "$out/scores_test.json"
    [ -f "$WS/scoring/scores_train.json" ] && cp "$WS/scoring/scores_train.json" "$out/scores_train.json"
    for f in "$WS"/scoring/full_results*.json; do
        [ -f "$f" ] && cp "$f" "$out/"
    done
    echo "  hidden test exit=$rc  scores_test.json before=$before after=$after"
    return 0
}

independent_check() {
    # Re-verify the run's artifact against the gym's own constraint model.
    local out=$1
    local art=${2:-$out/full_results.json}
    if [ -f "$art" ]; then
        python3 "$RT/common/independent_check.py" --artifact "$art" \
            --output "$out/independent_check.json" > "$out/independent_check.log" 2>&1 \
            || echo "  independent check failed (see $out/independent_check.log)"
    fi
}
