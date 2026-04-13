#!/bin/bash
# Main job script — runs inside the compute container.
set -e

cd /home/user

echo "=== Step 1: Verify packages ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
try:
    from ortools.sat.python import cp_model
    print('  ortools: OK')
except Exception as e:
    print(f'  ortools: FAILED - {e}')
    sys.exit(1)

try:
    from skyfield.api import load
    print('  skyfield: OK')
except Exception as e:
    print(f'  skyfield: FAILED - {e}')
    sys.exit(1)

try:
    import numpy
    print('  numpy: OK')
except Exception as e:
    print(f'  numpy: FAILED - {e}')
    sys.exit(1)

try:
    import pandas
    print('  pandas: OK')
except Exception as e:
    print(f'  pandas: FAILED - {e}')
    sys.exit(1)

print('All packages verified!')
"

echo "=== Step 2: Test data imports ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.tle_data import SATELLITES
from data.geometric_passes import generate_geometric_passes
scenario = create_svalbard_scenario()
print(f'  Scenario: {len(scenario[\"orders\"])} orders, {len(SATELLITES)} satellites')
print('  All data imports OK!')
"

echo "=== Step 3: Test CP-SAT model ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from ortools.sat.python import cp_model

# Test basic CP-SAT functionality
m = cp_model.CpModel()
x = m.new_bool_var('x')
y = m.new_bool_var('y')
m.add(x + y <= 1)
m.maximize(x + 2*y)

solver = cp_model.CpSolver()
status = solver.solve(m)
print(f'  Basic CP-SAT test: status={status}, x={solver.value(x)}, y={solver.value(y)}')
print('  CP-SAT OK!')
" 2>&1 | head -50

echo "=== Step 3b: Diagnose CP-SAT model construction ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.passes import load_passes_from_json
from pathlib import Path
from ortools.sat.python import cp_model

print('  Creating scenario...')
scenario = create_svalbard_scenario()
params = scenario['parameters']
orders = scenario['orders']
print(f'  Orders: {len(orders)}')

print('  Loading passes...')
passes = load_passes_from_json(Path('/home/user/data/passes.json'))
print(f'  Passes: {len(passes)}')

# Build a minimal model
print('  Building minimal model...')
from method.scheduling_model import SchedulingModel
m = SchedulingModel(orders, passes, params, name='Diag', log_search=False)
print(f'  Model has {len(m.constraints)} constraints')

# Try to solve it
print('  Attempting solve...')
from ortools.sat.python import cp_model as cp
solver = cp.CpSolver()
solver.parameters.random_seed = 42
try:
    status = solver.solve(m.cp_model)
    print(f'  Status: {status}')
    print(f'  OPTIMAL={cp.OPTIMAL}, FEASIBLE={cp.FEASIBLE}, INFEASIBLE={cp.INFEASIBLE}')
except Exception as e:
    import traceback
    print(f'  SOLVE EXCEPTION: {e}')
    traceback.print_exc()
" 2>&1

echo "=== Step 4: Generate passes ==="
python3 -c "
import sys
sys.path.insert(0, '/home/user')
from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, _save_passes
from data.geometric_passes import generate_geometric_passes
from pathlib import Path
import traceback

scenario = create_svalbard_scenario()
params = scenario['parameters']

# Try Skyfield first
passes = None
method = None
try:
    passes = generate_passes_for_scenario(scenario)
    method = 'skyfield'
    print(f'Skyfield generated {len(passes)} passes')
except Exception as e:
    print(f'Skyfield failed: {e}')
    traceback.print_exc()

# Fallback to geometric
if passes is None or len(passes) == 0:
    print('Trying geometric fallback...')
    passes = generate_geometric_passes(scenario, params)
    method = 'geometric'
    print(f'Geometric generated {len(passes)} passes')

img = [p for p in passes if p.pass_type == 'imaging']
dl = [p for p in passes if p.pass_type == 'downlink']
print(f'Total: {len(passes)} passes ({len(img)} imaging, {len(dl)} downlink)')
for sat in ['S1', 'S2', 'S3']:
    sat_p = [p for p in passes if p.satellite == sat]
    print(f'  {sat}: {len(sat_p)} total ({len([p for p in sat_p if p.pass_type==\"imaging\"])} img, {len([p for p in sat_p if p.pass_type==\"downlink\"])} dl)')

_save_passes(passes, Path('/home/user/data/passes.json'))
print(f'Method used: {method}')
"

echo "=== Step 5: Run evaluation ==="
python3 /home/user/eval/evaluate.py \
    --passes /home/user/data/passes.json \
    --output /home/user/scoring/scores.json \
    --time-limit 300.0 2>&1 | tee /home/user/logs/run_log.txt

echo ""
echo "=== Results ==="
cat /home/user/scoring/scores.json
echo ""
echo "=== Full Error (if any) ==="
python3 -c "
import json
with open('/home/user/scoring/full_results.json') as f:
    data = json.load(f)
err = data.get('error', '')
print(err[:2000] if err else 'No error')
"
