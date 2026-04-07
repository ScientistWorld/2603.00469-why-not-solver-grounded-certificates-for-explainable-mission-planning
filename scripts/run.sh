#!/bin/bash
# Main job script — runs inside the compute container.
# Assumes: container built, packages installed via setup.sh.
set -e

cd /home/user

echo "=== Step 1: Verify packages ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from ortools.sat.python import cp_model
from skyfield.api import load
import numpy
import pandas
print('All packages verified!')
"

echo "=== Step 2: Generate passes ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, _save_passes
from pathlib import Path

scenario = create_svalbard_scenario()
print(f'Scenario: {len(scenario[\"orders\"])} orders, {len(scenario[\"ground_stations\"])} ground stations')

passes = generate_passes_for_scenario(scenario)
img = [p for p in passes if p.pass_type == 'imaging']
dl = [p for p in passes if p.pass_type == 'downlink']
print(f'Passes: {len(passes)} total ({len(img)} imaging, {len(dl)} downlink)')
for sat in ['S1', 'S2', 'S3']:
    sat_p = [p for p in passes if p.satellite == sat]
    sat_img = [p for p in sat_p if p.pass_type == 'imaging']
    sat_dl = [p for p in sat_p if p.pass_type == 'downlink']
    print(f'  {sat}: {len(sat_p)} total ({len(sat_img)} img, {len(sat_dl)} dl)')

_save_passes(passes, Path('/home/user/data/passes.json'))
print('Passes saved to data/passes.json')
"

echo "=== Step 3: Run evaluation ==="
python3 /home/user/eval/evaluate.py \
    --passes /home/user/data/passes.json \
    --output /home/user/scoring/scores.json \
    --time-limit 120.0

echo "=== Done ==="
echo "Scores:"
cat /home/user/scoring/scores.json
