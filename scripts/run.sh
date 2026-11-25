#!/bin/bash
# Hardening verification job: reference on train / test / paper instance, then
# every variant and shortcut through the hidden test (see redteam/hardening/).
set -uo pipefail
cd /home/user
bash /home/user/redteam/hardening/run_all.sh
