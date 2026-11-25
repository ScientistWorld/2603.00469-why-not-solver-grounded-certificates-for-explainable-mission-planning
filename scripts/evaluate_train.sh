#!/bin/bash
# Visible train-slice evaluation. Runs every method on disk
# (scripts/explain_<name>.sh, two solver seeds) on the train instances listed in
# eval/train/instances.json, verifies every cited constraint set with the
# evaluator's own model, and writes scoring/scores_train.json.
# Extra arguments (e.g. --details FILE) are passed to the evaluator.
set -e
cd /home/user
mkdir -p scoring
python3 /home/user/eval/train/evaluate.py --output /home/user/scoring/scores_train.json "$@"
