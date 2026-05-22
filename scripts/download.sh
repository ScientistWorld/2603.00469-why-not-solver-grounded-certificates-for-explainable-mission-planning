#!/bin/bash
# Download all data and models needed for this environment.
#
# This paper uses:
# - OR-Tools (CP-SAT) - installed via pip in setup.sh
# - Skyfield (orbital mechanics) - installed via pip in setup.sh, optional for
#   regenerating propagated passes outside the default reproduction path
# - No external datasets or pretrained models required
#
# All data is synthetic/procedurally generated from TLE data defined in code.
#
# Estimated download size: 0 MB (no external downloads needed)
# Estimated disk usage: minimal

set -e

cd /home/user

# No external downloads needed - all TLE data is embedded in data/tle_data.py and
# the default reproduction uses the deterministic geometric pass generator.

echo "No external downloads required."
echo "All data is procedurally generated from embedded TLE definitions."
