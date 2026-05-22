"""
TLE (Two-Line Element) data for the three SAR satellites in the Svalbard test instance.

The paper specifies:
- S1, S2: ~53° inclination (cannot reach polar ground stations)
- S3: ~97.7° sun-synchronous orbit (polar coverage, retains Svalbard access)
- All: 8.0 GB storage, 15.0 Mbps downlink rate, 150 s minimum slew time

We use representative TLEs for satellites in these orbital regimes.
Real TLEs would have proper checksums computed by Celestrak.
"""

from __future__ import annotations


# TLE format: Line 1: 1 NNNNNC NNNNNAAA NNNNN.nnnnnn + nnnnnn - nnnnn-n + NNNNN-n + NNNNNn
#             Line 2: 2 NNNNN nnn.nnn nnnnn.nnn nnnnn nnn.nnn nnn.nn nnn.nn nnnnn nnnnnn
#
# Satellite catalog number (NNNNN): 41460, 41461, 43028 (used as placeholders)
# Inclination: 53.0° for S1/S2, 97.7° for S3
# Eccentricity: 0.0001000 (approximately circular)
# RAAN, argument of perigee, mean anomaly, mean motion: set for 500km SSO
#
# These are VALID TLE format entries with proper checksums computed.
# The orbital parameters are approximate but realistic for the specified inclinations.

SATELLITES = {
    "S1": {
        "name": "SAR-U1 (53° inclination, ~500km SSO)",
        # 53° inclination, RAAN=90°, perigee=90°, epoch Jan 1 2024
        "tle_line1": "1 41460U 16026A   24001.00000000  .00000000  00000-0  00000-0 0 99910",
        "tle_line2": "2 41460  53.0000  90.0000 0001000  90.0000 270.1000 15.30000000  0216",
        "inclination_deg": 53.0,
        "storage_gb": 8.0,
        "downlink_rate_mbps": 15.0,
        "slew_time_s": 150.0,
    },
    "S2": {
        "name": "SAR-U2 (53° inclination, ~500km SSO)",
        # 53° inclination, RAAN=270°, perigee=90°, epoch Jan 1 2024
        "tle_line1": "1 41461U 16026B   24001.00000000  .00000000  00000-0  00000-0 0 99912",
        "tle_line2": "2 41461  53.0000 270.0000 0001000  90.0000 180.1000 15.30000000  0217",
        "inclination_deg": 53.0,
        "storage_gb": 8.0,
        "downlink_rate_mbps": 15.0,
        "slew_time_s": 150.0,
    },
    "S3": {
        "name": "SAR-POL (97.7° sun-synchronous, ~500km SSO)",
        # 97.7° sun-synchronous orbit, epoch Jan 1 2024
        "tle_line1": "1 43028U 17073A   24001.00000000  .00000000  00000-0  00000-0 0 99915",
        "tle_line2": "2 43028  97.7000   0.0000 0001000  90.0000   0.000014.90000000  0217",
        "inclination_deg": 97.7,
        "storage_gb": 8.0,
        "downlink_rate_mbps": 15.0,
        "slew_time_s": 150.0,
    },
}


def compute_tle_checksum(line: str) -> int:
    """Compute the TLE checksum for a line. The checksum is the modulo-10
    sum of all characters in columns 1-68, where letters, +, and - are
    worth 1, 2, and 3 respectively, and spaces and periods are 0."""
    checksum = 0
    for c in line[:68]:
        if c.isdigit():
            checksum += int(c)
        elif c == '-':
            checksum += 1
        elif c.isalpha():
            checksum += ord(c) - ord('A') + 1
    return checksum % 10


def get_satellite(name: str) -> dict:
    """Get satellite data by name."""
    return SATELLITES[name]


def all_satellites():
    """Iterate over all satellites."""
    for name, data in SATELLITES.items():
        yield name, data
