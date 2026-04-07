#!/bin/bash
# Evaluation script — the standard way to evaluate work in this environment.
#
# Self-contained: runs code in eval/ to produce scoring/scores.json.
# Can be called from run.sh or independently.
#
# OUTPUT CONTRACT: writes scoring/scores.json with results per experiment
# matching the structure of scoring/reference.json.

set -e

cd /home/user

mkdir -p scoring data

# Run the evaluation pipeline
python3 /home/user/eval/evaluate.py \
    --passes /home/user/data/passes.json \
    --output /home/user/scoring/scores.json \
    --time-limit 120.0
