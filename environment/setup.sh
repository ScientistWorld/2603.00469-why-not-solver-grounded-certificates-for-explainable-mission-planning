#!/bin/bash
# Install Python packages into the container overlay.
set -e

echo "Installing Python packages..."

# OR-Tools (CP-SAT constraint programming solver)
# Skyfield (orbital mechanics, SGP4 propagation)
# numpy (numerical computation)
# pandas (data analysis)

# Try uv first, fall back to pip
if command -v uv &> /dev/null; then
    echo "Using uv for package installation..."
    uv pip install --system ortools skyfield numpy pandas || \
    uv pip install --system --break-system-packages ortools skyfield numpy pandas
else
    echo "Using pip for package installation..."
    pip install ortools skyfield numpy pandas || \
    pip install --break-system-packages ortools skyfield numpy pandas
fi

echo "Package installation complete."
python3 -c "import ortools; import skyfield; import numpy; import pandas; print('All packages imported successfully')"
