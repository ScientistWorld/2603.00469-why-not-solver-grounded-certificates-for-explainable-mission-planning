#!/bin/bash
# TEMPORARY (redteam audit job): runs every redteam/<name>/run.sh, each ending with
# the hidden test, then restores scoring/ and data/passes.json. Restored from git afterwards.
set -uo pipefail
cd /home/user
python3 -c "import ortools; print('ortools', ortools.__version__)"
bash /home/user/redteam/run_all.sh
