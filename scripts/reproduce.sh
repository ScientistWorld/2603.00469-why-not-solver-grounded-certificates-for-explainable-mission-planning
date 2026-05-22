#!/bin/bash
# End-to-end reproduction of the paper's results.
#
# Assumes:
#   - Container is built (environment/container.sif)
#   - Packages installed via setup.sh
#   - Working directory is /home/user
#
# This script:
#   1. Generates passes using Skyfield orbital propagation
#   2. Solves the scheduling model
#   3. Extracts certificates for rejected orders
#   4. Runs the post-hoc baseline
#   5. Evaluates correctness metrics
#   6. Writes scores to scoring/scores.json

set -e

cd /home/user

echo "============================================================"
echo "Reproducing: Why Not? Solver-Grounded Certificates"
echo "============================================================"

# Step 1: Generate passes
echo ""
echo "Step 1: Generating deterministic Svalbard passes..."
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
print(f'  Generated {len(passes)} total passes')
img = [p for p in passes if p.pass_type == 'imaging']
dl = [p for p in passes if p.pass_type == 'downlink']
print(f'  Imaging: {len(img)}, Downlink: {len(dl)}')
for sat in ['S1', 'S2', 'S3']:
    sat_passes = [p for p in passes if p.satellite == sat]
    print(f'  {sat}: {len(sat_passes)} passes')
"

# Step 2: Run method and evaluation
echo ""
echo "Step 2: Running certificate method..."
python3 /home/user/method/run_pipeline.py \
    --passes /home/user/data/passes.json \
    --output-results /home/user/scoring/full_results.json \
    --time-limit 300.0

echo ""
echo "Step 3: Scoring method artifacts..."
bash scripts/evaluate.sh

# Step 3: Display results
echo ""
echo "============================================================"
echo "Reproduction Complete"
echo "============================================================"
echo "Results written to: /home/user/scoring/scores.json"
echo "Full results: /home/user/scoring/full_results.json"
