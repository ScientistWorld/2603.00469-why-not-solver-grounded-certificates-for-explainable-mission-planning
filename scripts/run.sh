#!/bin/bash
# End-to-end core-claim job: run the actual method, standard scoring, and
# train/test split scoring from the regenerated method artifact.
set -euo pipefail

cd /home/user

echo "=== Reproduce core method and standard scores ==="
bash /home/user/scripts/reproduce.sh

echo ""
echo "=== Evaluate visible train split ==="
bash /home/user/scripts/evaluate_train.sh /home/user/checkpoints

echo ""
echo "=== Evaluate held-out test split ==="
bash /home/user/scripts/evaluate_test.sh /home/user/checkpoints

echo ""
echo "=== Core-claim summary ==="
python3 - <<'PY'
import json
from pathlib import Path

full = json.loads(Path("/home/user/scoring/full_results.json").read_text())
scores = json.loads(Path("/home/user/scoring/scores.json").read_text())
train = json.loads(Path("/home/user/scoring/scores_train.json").read_text())
test = json.loads(Path("/home/user/scoring/scores_test.json").read_text())

sched = full.get("scheduling", {})
cert = full.get("certificates", {})
print(f"  scheduled={sched.get('n_scheduled')} rejected={sched.get('n_rejected')}")
print(
    "  soundness="
    f"{cert.get('soundness_checks_passed')}/{cert.get('soundness_checks_total')} "
    f"counterfactual={cert.get('counterfactual_valid')}/{cert.get('counterfactual_total')} "
    f"stability={cert.get('stability_jaccard_avg')}"
)
baseline = scores["experiments"]["baseline_failures"]["results"]["posthoc_baseline"]
print(
    "  posthoc_baseline incomplete_conjunction_rate="
    f"{baseline.get('incomplete_conjunction_rate')}"
)
for label, data in [("train", train), ("test", test)]:
    metrics = data["experiments"]["svalbard_correctness"]["results"]["certificate_method"]
    print(
        f"  {label}: coverage={metrics['rejected_order_coverage_ratio']} "
        f"avg_core={metrics['core_size_avg']} selected={metrics['selected_rejected_orders']}"
    )
PY
