#!/bin/bash
# Main job script — runs inside the compute container.
set -e

cd /home/user

echo "=== Step 1: Verify packages ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from ortools.sat.python import cp_model
from skyfield.api import load
import numpy, pandas
print(f'  ortools: OK')
print(f'  skyfield: OK')
print(f'  numpy: {numpy.__version__}')
print(f'  pandas: {pandas.__version__}')
print('  All packages verified!')
"

echo "=== Step 2: Generate passes (always regenerate to match current scenario) ==="
python3 -c "
import sys, os
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, _save_passes
from data.geometric_passes import generate_geometric_passes
from pathlib import Path

# Always force regeneration to match current scenario parameters
cache_path = Path('/home/user/data/passes.json')
if cache_path.exists():
    os.remove(str(cache_path))
    print('  Removed stale passes cache')

scenario = create_svalbard_scenario()
params = scenario['parameters']
print(f'  Scenario: initial={params[\"storage_initial_gb\"]:.1f}GB, order={params[\"order_data_gb\"]:.1f}GB, free={params[\"storage_free_gb\"]:.1f}GB')

# Try Skyfield first
passes = None
method = None
try:
    passes = generate_passes_for_scenario(scenario)
    method = 'skyfield'
except Exception as e:
    print(f'  Skyfield failed: {e}')
    passes = None

if passes is None or len(passes) == 0:
    passes = generate_geometric_passes(scenario, params)
    method = 'geometric'

print(f'  Total passes: {len(passes)}')
for sat in ['S1', 'S2', 'S3']:
    sat_p = [p for p in passes if p.satellite == sat]
    img = [p for p in sat_p if p.pass_type == 'imaging']
    dl = [p for p in sat_p if p.pass_type == 'downlink']
    print(f'  {sat}: {len(img)} img, {len(dl)} dl')

data_vols = sorted(set(round(p.data_volume_gb, 3) for p in passes if p.pass_type == 'imaging' and p.data_volume_gb > 0))
print(f'  Imaging data volumes: {data_vols} GB')

_save_passes(passes, cache_path)
print(f'  Method: {method}, saved to {cache_path}')
"

echo ""
echo "=== Step 3: Run evaluation ==="
python3 /home/user/eval/evaluate.py \
    --passes /home/user/data/passes.json \
    --output /home/user/scoring/scores.json \
    --time-limit 300.0

echo ""
echo "=== Summary ==="
python3 -c "
import json
with open('/home/user/scoring/full_results.json') as f:
    r = json.load(f)
sched = r.get('scheduling', {})
cert = r.get('certificates', {})
print(f'  Status: {sched.get(\"status\", \"?\")}')
print(f'  Scheduled: {sched.get(\"n_scheduled\", \"?\")}, Rejected: {sched.get(\"n_rejected\", \"?\")}')
print(f'  Infeasible certs: {cert.get(\"infeasible\", 0)}')
print(f'  Optimality tradeoff: {cert.get(\"optimality_tradeoff\", 0)}')
err = r.get('error', '')
if err:
    print(f'  ERROR: {err}')
else:
    print('  No errors')
"
