#!/bin/bash
# Run the post-hoc baseline explanation method.
#
# The baseline is the optimizer-agnostic explanation pattern that evaluates
# each imaging candidate independently.

set -e

cd /home/user

echo "Running post-hoc baseline explanation..."

python3 -c "
import sys
sys.path.insert(0, '/home/user')
import json
from data.scenario import create_svalbard_scenario
from data.geometric_passes import generate_geometric_passes
from method.scheduling_model import SchedulingModel
from baseline.posthoc_explainer import run_baseline_on_instance

scenario = create_svalbard_scenario()
params = scenario['parameters']
orders = scenario['orders']
passes = generate_geometric_passes(scenario, params)

# Solve base model
base_model = SchedulingModel(orders, passes, params, log_search=False)
base_result = base_model.solve(seed=42)

# Run baseline
results = run_baseline_on_instance(
    orders=orders,
    passes=passes,
    parameters=params,
    rejected_orders=base_result.rejected_orders,
    base_result=base_result,
)

print('Baseline explanations:')
for oid, exp in results['explanations'].items():
    print(f'  {oid}: {exp.blocking_reasons}')
"
