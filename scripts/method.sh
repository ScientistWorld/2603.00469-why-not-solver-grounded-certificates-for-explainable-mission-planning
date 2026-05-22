#!/bin/bash
# Run the paper's certificate-based method.
#
# This script generates passes and runs the certificate extraction pipeline.

set -e

cd /home/user

echo "Running certificate-based explanation method..."

# Generate deterministic Svalbard passes for the method run. This avoids any
# runtime network dependency from Skyfield on compute nodes.
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.geometric_passes import generate_geometric_passes
from data.passes import _save_passes
from pathlib import Path

scenario = create_svalbard_scenario()
passes = generate_geometric_passes(scenario, scenario['parameters'])
_save_passes(passes, Path('/home/user/data/passes.json'))
print(f'Generated {len(passes)} passes')
"

# Run the paper's method and write artifacts, then score those artifacts.
python3 /home/user/method/run_pipeline.py \
    --passes /home/user/data/passes.json \
    --output-results /home/user/scoring/full_results.json \
    --time-limit 300.0

bash scripts/evaluate.sh
