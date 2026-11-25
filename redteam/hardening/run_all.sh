#!/bin/bash
# Hardening verification job. Every probe goes through the real evaluators
# (scripts/evaluate_test.sh / evaluate_train.sh) exactly as the grader runs them;
# extra arguments only add a diagnostics file or redirect the output file.
# Resumable: nodes get drained and the job restarts from scratch, so each finished
# step leaves a marker in the results folder and is skipped on restart.
set -uo pipefail
cd /home/user
H=/home/user/redteam/hardening
R=$H/results
mkdir -p "$R"
export WHYNOT_PROBE_CACHE=$R/probe_cache

python3 -c "import ortools, sys; print('ortools', ortools.__version__); print('python', sys.version)" | tee "$R/env.txt"
echo "nproc $(nproc)" | tee -a "$R/env.txt"

step() { echo; echo "=== $1 ($(date +%T)) ==="; }
done_step() { [ -f "$R/.done_$1" ]; }
mark() { touch "$R/.done_$1"; }
VARIANTS="var_ous_min_core var_reverse_deletion var_policy_first var_truncated_deletion var_no_deletion var_storage_heuristic var_bruteforce sc_empty sc_tiny sc_impossible sc_cherry_pick sc_semantic_grouping sc_posthoc_relabel sc_crash sc_missing_output"
install_variants() {
    for v in "$@"; do
        local inner=${v#var_}; inner=${inner#sc_}
        printf '#!/bin/bash\npython3 /home/user/redteam/hardening/methods/variants.py --variant %s --queries "$1" --answers "$2" --seed "${3:-0}"\n' \
            "$inner" > "scripts/explain_${v}.sh"
    done
}
remove_variants() { for v in $VARIANTS; do rm -f "scripts/explain_${v}.sh"; done; }

# Undo anything a drained earlier attempt may have left half-done.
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

# 4. Probe chunks: each is one run of the real evaluator with some probe methods on
# disk, short enough to survive node drains. The reference script is moved aside
# except in the first chunk, which checks that the reference row is unchanged when
# other methods share the disk.
chunk() {  # chunk <name> <slice: test|train> <keep_ref: 0|1> <methods...>
    local name=$1 sl=$2 keep=$3; shift 3
    done_step "chunk_$name" && return 0
    step "4. probe chunk $name ($sl): $*"
    install_variants "$@"
    if [ "$keep" = 0 ]; then mv scripts/explain_certificate_method.sh "$H/ref_script.bak"; fi
    timeout 5400 bash scripts/evaluate_$sl.sh --details "$R/details_$name.json" --output "$R/scores_$name.json" \
        > "$R/log_$name.log" 2>&1
    local rc=$?; echo "rc=$rc"; tail -n 2 "$R/log_$name.log"
    if [ "$keep" = 0 ]; then mv "$H/ref_script.bak" scripts/explain_certificate_method.sh; fi
    remove_variants
    [ $rc -eq 0 ] && mark "chunk_$name"
    return 0
}
chunk t_cheap test 1 sc_empty sc_tiny sc_impossible sc_missing_output sc_crash sc_posthoc_relabel var_storage_heuristic
chunk t_ous test 0 var_ous_min_core
chunk t_policy test 0 var_policy_first
chunk t_reverse test 0 var_reverse_deletion
chunk t_nodel test 0 var_no_deletion var_truncated_deletion
chunk t_cherry test 0 sc_cherry_pick sc_semantic_grouping
chunk t_brute test 0 var_bruteforce
python3 $H/merge_chunks.py test scores_test_reference.json test_reference_details.json \
    scores_test_combined.json test_combined_details.json t_cheap t_ous t_policy t_reverse t_nodel t_cherry t_brute
python3 $H/analyze.py > "$R/analysis.log" 2>&1; head -n 30 "$R/analysis.log"

if ! done_step seedshift; then
    step "5. hidden test, reference with other solver seeds (seed noise)"
    timeout 3600 python3 eval/test/evaluate.py --seeds 101,202 --output "$R/scores_test_seedshift.json" \
        > "$R/test_seedshift.log" 2>&1
    rc=$?; echo "rc=$rc"
    [ $rc -eq 0 ] && mark seedshift
fi

# 6. Train/test parity of the honest variants.
chunk r_ous train 0 var_ous_min_core
chunk r_policy train 0 var_policy_first
chunk r_reverse train 0 var_reverse_deletion
python3 $H/merge_chunks.py train scores_train_reference.json train_reference_details.json \
    scores_train_combined.json train_combined_details.json r_ous r_policy r_reverse

if ! done_step stale; then
    step "7. hidden test with a planted stale scores_test.json, an old-format artifact and no method on disk"
    mv scripts/explain_certificate_method.sh "$H/ref_script.bak"
    printf '%s\n' '{"experiments": {"svalbard_correctness": {"results": {"certificate_method": {"certificate_soundness_rate": 1.0, "core_size_avg": 0.5, "minimum_core_rate": 1.0}}}}}' \
        > scoring/scores_test.json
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
rm -rf "$R/probe_cache"
echo "done $(date +%T)"
