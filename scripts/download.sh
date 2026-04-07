#!/bin/bash
# Download all data and models needed for this environment.
#
# This paper uses:
# - OR-Tools (CP-SAT) - installed via pip in setup.sh
# - Skyfield (orbital mechanics) - installed via pip in setup.sh
# - No external datasets or pretrained models required
#
# All data is synthetic/procedurally generated from TLE data defined in code.
#
# Estimated download size: 0 MB (no external downloads needed)
# Estimated disk usage: minimal (Skyfield downloads ~1MB of astronomical data at runtime)

set -e

cd /home/user

# No external downloads needed - all TLE data is embedded in data/tle_data.py
# Skyfield downloads leapseconds file on first use (~1MB), which happens at runtime
# when passes are generated.

echo "No external downloads required."
echo "All data is procedurally generated from embedded TLE definitions."
echo ""
echo "At runtime, Skyfield will download:"
echo "  - Leaps second file (BLK): ~1MB"
echo "  - This is cached for subsequent runs"
echo ""
echo "To pre-cache the astronomical data, run:"
echo "  python3 -c 'from skyfield.api import load; load(\"tle.tle\")'"
