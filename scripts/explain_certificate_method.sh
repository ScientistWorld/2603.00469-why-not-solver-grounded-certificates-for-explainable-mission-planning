#!/bin/bash
# Reference method: solver-grounded why-not certificates (deletion-based MIS).
# Interface used by the evaluators for every method on disk:
#   bash scripts/explain_<name>.sh <queries_dir> <answers_dir> <seed>
set -euo pipefail
python3 /home/user/method/explain.py --queries "$1" --answers "$2" --seed "${3:-0}"
