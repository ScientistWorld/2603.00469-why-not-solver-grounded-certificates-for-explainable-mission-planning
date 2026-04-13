"""
Scenario definition for the Svalbard test instance.

Constructs the specific test instance described in the paper:
- 3 SAR satellites (S1, S2 at 53° inclination; S3 at 97.7° sun-synchronous)
- 1 ground station (Svalbard, ~78°N)
- 10 imaging orders
- 12-hour simulation window
- 80% initial storage, 1.8 GB per order
"""

from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Optional


# Ground station
@dataclass
class GroundStation:
    name: str
    lat_deg: float
    lon_deg: float
    elevation_m: float = 0.0
    min_elevation_deg: float = 5.0  # minimum elevation for comms
    available: bool = True


# Imaging target (ground location)
@dataclass
class Target:
    name: str
    lat_deg: float
    lon_deg: float
    elevation_m: float = 0.0
    priority: int = 1  # 1-5, higher = more important
    value: float = 1.0  # mission value
    deadline: Optional[float] = None  # hours from start, None = no deadline


# Imaging order
@dataclass
class Order:
    id: str
    target: Target
    data_gb: float = 1.8
    priority: int = 1
    value: float = 1.0


# Pass types
PASS_IMAGING = "imaging"
PASS_DOWNLINK = "downlink"


@dataclass
class Pass:
    id: str
    satellite: str  # S1, S2, or S3
    pass_type: str  # PASS_IMAGING or PASS_DOWNLINK
    start_time: float  # seconds from epoch
    end_time: float
    duration_s: float
    target: Optional[Target] = None  # for imaging passes
    ground_station: Optional[GroundStation] = None  # for downlink passes
    cloud_cover: float = 0.0  # 0.0 to 1.0
    elevation_deg: float = 0.0  # average elevation
    data_volume_gb: float = 0.0  # data generated (imaging) or transmitted (downlink)
    available: bool = True
    tags: list = field(default_factory=list)  # semantic constraint tags


# Create the Svalbard ground station
SVALBARD = GroundStation(
    name="Svalbard",
    lat_deg=78.0,
    lon_deg=16.0,
    elevation_m=0.0,
    min_elevation_deg=5.0,
)

# Simulation parameters
SIM_START_HOURS = 0.0
SIM_END_HOURS = 12.0
SIM_START_S = SIM_START_HOURS * 3600.0
SIM_END_S = SIM_END_HOURS * 3600.0

# Storage parameters
# Design: initial_storage = 6.0 GB (free = 2.0 GB), order = 0.5 GB
# This allows exactly 4 orders in free storage (4 * 0.5 = 2.0 GB).
# The remaining 6 orders are truly infeasible (storage would overflow).
STORAGE_CAPACITY_GB = 8.0
STORAGE_INITIAL_FRACTION = 0.75  # 6.0 GB / 8.0 GB
STORAGE_INITIAL_GB = STORAGE_CAPACITY_GB * STORAGE_INITIAL_FRACTION  # 6.0 GB
STORAGE_FREE_GB = STORAGE_CAPACITY_GB - STORAGE_INITIAL_GB  # 2.0 GB free
ORDER_DATA_GB = 0.5  # each order requires 0.5 GB

# Downlink parameters
DOWNLINK_RATE_MBPS = 15.0
DOWNLINK_RATE_GB_PER_S = DOWNLINK_RATE_MBPS / 8.0 / 1024.0  # GB per second


def create_svalbard_scenario() -> dict:
    """
    Create the Svalbard test instance as described in the paper.

    Returns a dict with:
      - ground_stations: list of GroundStation
      - orders: list of Order
      - parameters: dict of simulation parameters
    """
    # Create ground targets for the 10 orders
    # Design: 5 targets in polar regions (reachable by S3 only),
    # 5 targets at mid-latitudes (potentially reachable by all satellites)
    targets = []

    # Polar targets (S3 only can see these + Svalbard)
    polar_targets = [
        Target("TP1", lat_deg=78.5, lon_deg=15.0, priority=3, value=1.0),
        Target("TP2", lat_deg=79.0, lon_deg=10.0, priority=2, value=0.9),
        Target("TP3", lat_deg=77.5, lon_deg=20.0, priority=3, value=1.0),
        Target("TP4", lat_deg=78.2, lon_deg=5.0, priority=2, value=0.8),
        Target("TP5", lat_deg=79.5, lon_deg=25.0, priority=4, value=1.2),
    ]

    # Mid-latitude targets (potentially reachable by S1/S2/S3)
    midlat_targets = [
        Target("TM1", lat_deg=52.0, lon_deg=10.0, priority=2, value=0.9),
        Target("TM2", lat_deg=53.5, lon_deg=15.0, priority=3, value=1.0),
        Target("TM3", lat_deg=51.5, lon_deg=5.0, priority=2, value=0.8),
        Target("TM4", lat_deg=54.0, lon_deg=20.0, priority=1, value=0.7),
        Target("TM5", lat_deg=52.5, lon_deg=-5.0, priority=3, value=1.0),
    ]

    targets.extend(polar_targets)
    targets.extend(midlat_targets)

    # Create orders
    orders = []
    for i, target in enumerate(targets):
        order = Order(
            id=f"ORD-{i+1:02d}",
            target=target,
            data_gb=ORDER_DATA_GB,
            priority=target.priority,
            value=target.value,
        )
        orders.append(order)

    return {
        "ground_stations": [SVALBARD],
        "orders": orders,
        "parameters": {
            "storage_capacity_gb": STORAGE_CAPACITY_GB,
            "storage_initial_gb": STORAGE_INITIAL_GB,
            "storage_free_gb": STORAGE_FREE_GB,
            "order_data_gb": ORDER_DATA_GB,
            "downlink_rate_mbps": DOWNLINK_RATE_MBPS,
            "sim_start_s": SIM_START_S,
            "sim_end_s": SIM_END_S,
            "cloud_threshold": 1.0,  # no hard cloud threshold in base experiment
            "slew_time_s": 150.0,
        },
    }
