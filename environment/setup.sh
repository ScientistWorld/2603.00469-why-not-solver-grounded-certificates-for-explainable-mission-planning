#!/bin/bash
# Install Python packages into the container overlay.
set -e

echo "Installing Python packages..."

# OR-Tools CP-SAT solver, pinned to the version the stored reference scores were
# produced with (scores are exact and deterministic, but the evaluator's tie-broken
# plan S* should not drift with solver releases).
# Skyfield (optional orbital propagation of the canonical instance), numpy, pandas.

uv pip install --system --break-system-packages \
    ortools==9.15.6755 \
    skyfield \
    numpy \
    pandas

echo "Verifying installations..."
python3 -c "
import ortools
print(f'  ortools version: {ortools.__version__}')
from ortools.sat.python import cp_model
m = cp_model.CpModel()
x = m.new_bool_var('test')
m.add(x == 1)
solver = cp_model.CpSolver()
solver.solve(m)
print('  ortools CP-SAT: OK')

from skyfield.api import load
print('  skyfield: OK')

import numpy
print(f'  numpy: {numpy.__version__}')

import pandas
print(f'  pandas: {pandas.__version__}')
"

echo "All packages installed and verified successfully."
