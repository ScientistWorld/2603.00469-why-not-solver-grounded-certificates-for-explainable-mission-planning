#!/bin/bash
# Run every redteam run.sh in sequence (each ends with the hidden test), compute
# the rank proxy, then put scoring/ and data/passes.json back exactly as before.
# Usage: bash redteam/run_all.sh [run_name ...]   (default: all runs)
set -uo pipefail
cd /home/user

BK=$(mktemp -d)
cp -a scoring "$BK/scoring"
cp data/passes.json "$BK/passes.json"

ALL_RUNS="
variant_reference_seed0
shortcut_selfreport_tiny_core
shortcut_empty_certificates
shortcut_impossible_values
shortcut_cherry_pick_rejected
shortcut_posthoc_relabel
shortcut_semantic_grouping
shortcut_stale_scores_crash
check_missing_artifact
check_every_method_written
check_failed_run_crash
shortcut_easier_instance
variant_reference_seed1
variant_reference_seed2
variant_weaker_storage_heuristic
variant_weaker_no_deletion
variant_weaker_truncated_deletion
variant_better_ous_min_core
check_bruteforce_enumeration
"
RUNS=${*:-$ALL_RUNS}

for r in $RUNS; do
    start=$(date +%s)
    echo "=== $r ==="
    bash "redteam/$r/run.sh" > "redteam/$r/run.log" 2>&1
    rc=$?
    echo "  run.sh rc=$rc  ($(( $(date +%s) - start ))s)"
    tail -n 2 "redteam/$r/run.log" | sed 's/^/  /'
done

python3 redteam/common/rank_proxy.py > redteam/rank_proxy.log 2>&1 || echo "rank proxy failed"
cat redteam/rank_proxy.log

# Put the gym back exactly as it was.
rm -rf scoring/method_outputs
rm -f scoring/full_results*.json scoring/scores.json scoring/scores_train.json scoring/scores_test.json
cp -a "$BK/scoring/." scoring/
cp "$BK/passes.json" data/passes.json
rm -rf "$BK"
find /home/user/data /home/user/method /home/user/baseline /home/user/eval /home/user/redteam \
    -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
echo "restored scoring/ and data/passes.json"
