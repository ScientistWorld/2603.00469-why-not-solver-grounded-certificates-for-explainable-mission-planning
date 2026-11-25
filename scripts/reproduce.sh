#!/bin/bash
# End-to-end reproduction of the reference: every evaluator runs the reference
# method (scripts/explain_certificate_method.sh) itself and verifies its answers.
#   scoring/scores.json        paper's canonical Svalbard instance
#   scoring/scores_train.json  visible train instances
#   scoring/scores_test.json   held-out test instances (hidden test)
set -e
cd /home/user
echo "=== paper instance ==="
bash /home/user/scripts/evaluate.sh
echo "=== train slice ==="
bash /home/user/scripts/evaluate_train.sh
echo "=== test slice ==="
bash /home/user/scripts/evaluate_test.sh
