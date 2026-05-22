#!/bin/bash
# Held-out test-slice evaluation entry point.
#
# OUTPUT CONTRACT: reads the same pre-generated method artifacts as the train
# slice and writes scoring/scores_test.json. When scores_train.json exists, this
# scores the exact same method keys on the held-out eval/test/ code path.

set -e

cd /home/user

mkdir -p scoring

python3 /home/user/eval/test/evaluate.py \
    --input-root /home/user/scoring \
    --train-scores /home/user/scoring/scores_train.json \
    --output /home/user/scoring/scores_test.json
