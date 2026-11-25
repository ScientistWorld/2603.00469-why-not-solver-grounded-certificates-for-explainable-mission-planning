#!/bin/bash
# Run the public copy of the post-hoc schedule-inspection baseline on the visible
# train queries and print its blocking reasons. The scored baseline rows are
# produced by the evaluators' own copy.
set -e
cd /home/user
Q=/home/user/tmp/train_queries
bash /home/user/scripts/make_train_queries.sh "$Q"
python3 /home/user/baseline/posthoc_explainer.py --queries "$Q" --answers /home/user/tmp/baseline_answers
