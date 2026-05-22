#!/bin/bash
# Train/test evaluation job for the existing final method artifact.
set -euo pipefail

cd /home/user

echo "=== Evaluate visible train split ==="
bash /home/user/scripts/evaluate_train.sh /home/user/checkpoints

echo ""
echo "=== Evaluate held-out test split ==="
bash /home/user/scripts/evaluate_test.sh /home/user/checkpoints

echo ""
echo "=== Score files ==="
python3 - <<'PY'
import json
from pathlib import Path

for name in ["scores_train.json", "scores_test.json"]:
    path = Path("/home/user/scoring") / name
    data = json.loads(path.read_text())
    experiments = data.get("experiments", {})
    metric_count = 0
    for exp in experiments.values():
        for metrics in exp.get("results", {}).values():
            metric_count += sum(isinstance(v, (int, float)) for v in metrics.values())
    print(f"  {name}: {len(experiments)} experiments, {metric_count} numeric metric values")
PY
