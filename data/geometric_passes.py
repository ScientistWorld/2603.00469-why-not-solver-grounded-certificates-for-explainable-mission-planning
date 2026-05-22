"""
Fallback geometric pass generator for when Skyfield is unavailable or produces no passes.

This implements a simplified orbital geometry model to generate imaging and
downlink passes deterministically based on orbital mechanics.
"""

from __future__ import annotations
import math
from data.scenario import (
    GroundStation, Target, Pass, Order,
    PASS_IMAGING, PASS_DOWNLINK,
    SIM_START_S, SIM_END_S
)
from data.tle_data import SATELLITES


def orbital_period(altitude_km: float = 500.0) -> float:
    """
    Compute orbital period from altitude using Kepler's third law.
    For a circular orbit at altitude h km above Earth's surface (R=6371 km),
    T = 2*pi*sqrt((R+h)^3 / mu) where mu = 398600.4 km^3/s^2
    Returns period in seconds.
    """
    R = 6371.0  # Earth radius in km
    mu = 398600.4  # Earth's gravitational parameter km^3/s^2
    a = R + altitude_km  # semi-major axis in km
    T = 2 * math.pi * math.sqrt(a**3 / mu)
    return T  # seconds


def max_latency_visible(inclination_deg: float) -> float:
    """
    Maximum latitude that a satellite at given inclination can observe.
    For a circular orbit, max latitude = inclination angle.
    """
    return abs(inclination_deg)


def can_reach_ground_station(inclination_deg: float, station_lat_deg: float) -> bool:
    """
    Check if a satellite at given inclination can geometrically reach a ground station.
    A satellite can see a ground station if the station's latitude is <= inclination.
    """
    return abs(station_lat_deg) <= abs(inclination_deg) + 0.5  # small tolerance


def generate_geometric_passes(scenario: dict, parameters: dict) -> list[Pass]:
    """
    Generate passes using a geometric model.

    For each satellite at inclination i:
    - Satellite can see targets up to latitude i
    - Satellite can reach ground stations up to latitude i
    - Passes are generated at regular intervals based on orbital period

    This produces deterministic pass times without needing orbital propagation.
    """
    passes = []
    pass_counter = 0

    sim_start = parameters.get("sim_start_s", SIM_START_S)
    sim_end = parameters.get("sim_end_s", SIM_END_S)
    slew_time = parameters.get("slew_time_s", 150.0)
    altitude_km = 500.0  # approximate altitude for all satellites

    period = orbital_period(altitude_km)  # ~5700 seconds for 500km orbit

    ground_stations = scenario.get("ground_stations", [])
    orders = scenario.get("orders", [])

    sparse = parameters.get("sparse_passes", True)

    for sat_name, sat_data in SATELLITES.items():
        incl = sat_data["inclination_deg"]
        storage_gb = sat_data["storage_gb"]

        # --- Imaging passes ---
        for order in orders:
            target = order.target
            lat = target.lat_deg

            # Check if satellite can see this target
            if abs(lat) > incl + 0.5:
                continue  # outside visibility range

            offset = (target.lon_deg % 360.0) / 360.0 * period
            pass_times = [sim_start + offset]
            if not sparse:
                pass_times = []
                t = sim_start + offset
                while t < sim_end:
                    pass_times.append(t)
                    t += period

            for t in pass_times:
                if t >= sim_end:
                    continue
                duration = 600.0
                end_t = min(t + duration, sim_end)
                if end_t <= sim_start:
                    continue

                pass_counter += 1
                p = Pass(
                    id=f"P{pass_counter:03d}",
                    satellite=sat_name,
                    pass_type=PASS_IMAGING,
                    start_time=t,
                    end_time=end_t,
                    duration_s=end_t - t,
                    target=target,
                    ground_station=None,
                    cloud_cover=0.0,
                    elevation_deg=45.0,
                    data_volume_gb=order.data_gb,
                    available=True,
                    tags=["VISIBILITY"],
                )
                passes.append(p)

        # --- Downlink passes ---
        for gs in ground_stations:
            if not can_reach_ground_station(incl, gs.lat_deg):
                continue  # satellite cannot reach this ground station

            if sparse:
                contact_times = [period * 0.25, period * 1.25, period * 2.25, period * 3.25]
            else:
                contact_times = []
                t = sim_start + period * 0.25
                while t < sim_end:
                    contact_times.append(t)
                    t += period * 0.5

            for t in contact_times:
                if t >= sim_end:
                    continue
                duration = 600.0
                pass_counter += 1
                tx_volume = duration * 15.0 / 8.0 / 1024.0
                p = Pass(
                    id=f"P{pass_counter:03d}",
                    satellite=sat_name,
                    pass_type=PASS_DOWNLINK,
                    start_time=t,
                    end_time=min(t + duration, sim_end),
                    duration_s=min(duration, sim_end - t),
                    target=None,
                    ground_station=gs,
                    cloud_cover=0.0,
                    elevation_deg=45.0,
                    data_volume_gb=tx_volume,
                    available=True,
                    tags=["DOWNLINK"],
                )
                passes.append(p)

    return passes
