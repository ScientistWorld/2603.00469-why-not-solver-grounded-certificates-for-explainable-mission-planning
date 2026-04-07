#!/bin/bash
# Run the paper's certificate-based method.
#
# This script generates passes and runs the certificate extraction pipeline.

set -e

cd /home/user

echo "Running certificate-based explanation method..."

# Generate passes
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, _save_passes
from pathlib import Path

scenario = create_svalbard_scenario()
passes = generate_passes_for_scenario(scenario)
_save_passes(passes, Path('/home/user/data/passes.json'))
print(f'Generated {len(passes)} passes')
"

# Run method evaluation
bash scripts/evaluate.sh
