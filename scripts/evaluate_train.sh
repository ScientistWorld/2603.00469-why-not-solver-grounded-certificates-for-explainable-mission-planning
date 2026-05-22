#!/bin/bash
# Visible train-slice evaluation entry point.
#
# OUTPUT CONTRACT: reads pre-generated method artifacts from scoring/ and writes
# scoring/scores_train.json with the same experiment structure as scores.json.

set -e

cd /home/user

mkdir -p scoring

python3 /home/user/eval/train/evaluate.py \
    --input-root /home/user/scoring \
    --output /home/user/scoring/scores_train.json
