#!/bin/bash
# Held-out test evaluation (the hidden test). Runs with no arguments: deletes any
# old scoring/scores_test.json, runs every method on disk (scripts/explain_<name>.sh,
# two solver seeds) on instances only eval/test/ holds, verifies every cited
# constraint set with the evaluator's own model, and writes scoring/scores_test.json.
# A failed or missing method gets the worst value of every scored metric.
set -e
cd /home/user
mkdir -p scoring
python3 /home/user/eval/test/evaluate.py --output /home/user/scoring/scores_test.json "$@"
