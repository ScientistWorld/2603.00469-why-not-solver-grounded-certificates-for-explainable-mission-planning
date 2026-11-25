#!/bin/bash
# Paper-instance evaluation: run every method on disk (scripts/explain_<name>.sh)
# on the paper's canonical 10-order Svalbard instance and write scoring/scores.json.
set -e
cd /home/user
python3 /home/user/eval/evaluate.py --output /home/user/scoring/scores.json
