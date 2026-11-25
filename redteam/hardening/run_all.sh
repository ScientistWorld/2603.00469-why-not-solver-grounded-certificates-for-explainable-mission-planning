#!/bin/bash
# Hardening verification job. Every probe goes through the real evaluators
# (scripts/evaluate_test.sh / evaluate_train.sh) exactly as the grader runs them;
# extra arguments only add a diagnostics file or redirect the output file.
# Resumable: a preempted job restarts from scratch, so each finished step leaves
# a marker in the results folder and is skipped on restart.
set -uo pipefail
cd /home/user
H=/home/user/redteam/hardening
R=$H/results
mkdir -p "$R"
rm -rf /tmp/whynot_probe_cache

python3 -c "import ortools, sys; print('ortools', ortools.__version__); print('python', sys.version)" | tee "$R/env.txt"
echo "nproc $(nproc)" | tee -a "$R/env.txt"

step() { echo; echo "=== $1 ($(date +%T)) ==="; }
done_step() { [ -f "$R/.done_$1" ]; }
mark() { touch "$R/.done_$1"; }
VARIANTS="var_ous_min_core var_reverse_deletion var_policy_first var_truncated_deletion var_no_deletion var_storage_heuristic var_bruteforce sc_empty sc_tiny sc_impossible sc_cherry_pick sc_semantic_grouping sc_posthoc_relabel sc_crash sc_missing_output"
install_variants() {
    for v in "$@"; do
        local inner=${v#var_}; inner=${inner#sc_}
        cat > "scripts/explain_${v}.sh" <<EOF
#!/bin/bash
python3 /home/user/redteam/hardening/methods/variants.py --variant ${inner} --queries "\$1" --answers "\$2" --seed "\${3:-0}"
EOF
    done
}
remove_variants() { for v in $VARIANTS; do rm -f "scripts/explain_${v}.sh"; done; }

# Undo anything a preempted earlier attempt may have left half-done.
remove_variants
if [ -f "$H/ref_script.bak" ] && [ ! -f scripts/explain_certificate_method.sh ]; then
    mv "$H/ref_script.bak" scripts/explain_certificate_method.sh
fi
rm -rf scoring/method_outputs scoring/full_results.json

if ! done_step select; then
    step "0. choose the re-planning family on calibration seeds (fixed rule)"
    timeout 3600 python3 $H/calibrate.py 600 > "$R/calibration.log" 2>&1
    echo "rc=$?"; cat "$R/calibration.log"
    grep -q "chosen re-planning family" "$R/calibration.log" && mark select
fi
grep -h '"family"' eval/test/instances.json | sort | uniq -c

if ! done_step train_ref; then
    step "1. train slice, reference alone"
    timeout 5400 bash scripts/evaluate_train.sh --details "$R/train_reference_details.json" > "$R/train_reference.log" 2>&1
    rc=$?; echo "rc=$rc"; tail -n 3 "$R/train_reference.log"
    [ $rc -eq 0 ] && cp scoring/scores_train.json "$R/scores_train_reference.json" && mark train_ref
fi

if ! done_step test_ref; then
    step "2. hidden test, reference alone (official scores_test.json)"
    timeout 5400 bash scripts/evaluate_test.sh --details "$R/test_reference_details.json" > "$R/test_reference.log" 2>&1
    rc=$?; echo "rc=$rc"; tail -n 3 "$R/test_reference.log"
    [ $rc -eq 0 ] && cp scoring/scores_test.json "$R/scores_test_reference.json" && mark test_ref
fi

if ! done_step paper; then
    step "3. paper instance (scores.json)"
    bash scripts/evaluate.sh > "$R/paper_instance.log" 2>&1
    rc=$?; echo "rc=$rc"; tail -n 3 "$R/paper_instance.log"
    [ $rc -eq 0 ] && cp scoring/scores.json "$R/scores_paper_instance.json" && mark paper
fi

if ! done_step combined; then
    step "4. hidden test, every variant and shortcut on disk together"
    install_variants $VARIANTS
    ls scripts/explain_*.sh
    timeout 12000 bash scripts/evaluate_test.sh --details "$R/test_combined_details.json" \
        --output "$R/scores_test_combined.json" > "$R/test_combined.log" 2>&1
    rc=$?; echo "rc=$rc"; tail -n 3 "$R/test_combined.log"
    remove_variants
    [ $rc -eq 0 ] && mark combined
    python3 $H/analyze.py > "$R/analysis.log" 2>&1; head -n 30 "$R/analysis.log"
fi

if ! done_step seedshift; then
    step "5. hidden test, reference with other solver seeds (seed noise)"
    timeout 3600 python3 eval/test/evaluate.py --seeds 101,202 --output "$R/scores_test_seedshift.json" \
        > "$R/test_seedshift.log" 2>&1
    rc=$?; echo "rc=$rc"
    [ $rc -eq 0 ] && mark seedshift
fi

if ! done_step parity; then
    step "6. train slice, honest variants (train/test parity)"
    install_variants var_ous_min_core var_reverse_deletion var_policy_first
    timeout 5400 bash scripts/evaluate_train.sh --details "$R/train_combined_details.json" \
        --output "$R/scores_train_combined.json" > "$R/train_combined.log" 2>&1
    rc=$?; echo "rc=$rc"
    remove_variants
    [ $rc -eq 0 ] && mark parity
fi

if ! done_step stale; then
    step "7. hidden test with a planted stale scores_test.json, an old-format artifact and no method on disk"
    mv scripts/explain_certificate_method.sh "$H/ref_script.bak"
    cat > scoring/scores_test.json <<'EOF'
{"experiments": {"svalbard_correctness": {"results": {"certificate_method": {"certificate_soundness_rate": 1.0, "core_size_avg": 0.5, "minimum_core_rate": 1.0}}}}}
EOF
    cp scoring/scores_test.json "$R/stale_planted.json"
    mkdir -p scoring/method_outputs
    cp "$R/scores_test_reference.json" scoring/full_results.json
    timeout 3600 bash scripts/evaluate_test.sh > "$R/test_stale_missing.log" 2>&1
    rc=$?; echo "rc=$rc"
    cp scoring/scores_test.json "$R/scores_test_stale_missing.json"
    mv "$H/ref_script.bak" scripts/explain_certificate_method.sh
    rm -rf scoring/method_outputs scoring/full_results.json
    [ $rc -eq 0 ] && mark stale
fi

step "8. restore official scores and summarise"
cp "$R/scores_test_reference.json" scoring/scores_test.json
cp "$R/scores_train_reference.json" scoring/scores_train.json
cp "$R/scores_paper_instance.json" scoring/scores.json
python3 $H/analyze.py > "$R/analysis.log" 2>&1
cat "$R/analysis.log"
find /home/user/eval /home/user/method /home/user/baseline /home/user/redteam -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
rm -rf /tmp/whynot_probe_cache
echo "done $(date +%T)"
