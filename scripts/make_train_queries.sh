#!/bin/bash
# Write the visible train query files (the exact inputs a method receives) to a
# directory, for developing a method:  bash scripts/make_train_queries.sh [DIR]
set -e
cd /home/user
OUT=${1:-/home/user/tmp/train_queries}
python3 /home/user/eval/train/evaluate.py --dump-queries "$OUT"
