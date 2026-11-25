#!/bin/bash
# Run the reference method on the visible train queries (development helper).
# Scoring is done by scripts/evaluate_train.sh / evaluate_test.sh, which run the
# method themselves through scripts/explain_certificate_method.sh.
set -e
cd /home/user
Q=/home/user/tmp/train_queries
A=/home/user/tmp/train_answers
bash /home/user/scripts/make_train_queries.sh "$Q"
bash /home/user/scripts/explain_certificate_method.sh "$Q" "$A" 0
echo "answers written to $A"
