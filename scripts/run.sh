#!/bin/bash
# End-to-end reproduction of the reference (CPU only): every evaluator runs the
# reference method itself and verifies its answers.
#   scoring/scores.json        paper's canonical Svalbard instance
#   scoring/scores_train.json  visible train instances
#   scoring/scores_test.json   held-out test instances (the hidden test)
# The hardening probes (variants and shortcuts through the hidden test) are in
# redteam/hardening/run_all.sh.
set -euo pipefail
cd /home/user
bash /home/user/scripts/reproduce.sh
