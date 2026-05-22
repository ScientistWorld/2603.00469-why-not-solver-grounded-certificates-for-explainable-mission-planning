"""
Pass generation using Skyfield orbital propagation.

Generates imaging and downlink passes for the Svalbard test instance by:
1. Loading TLE data for each satellite
2. Propagating positions over the simulation window
3. Identifying visibility windows for targets and ground stations
4. Building pass objects with timing and metadata
"""

from __future__ import annotations
import math
import json
from pathlib import Path
from typing import Optional
from datetime import timedelta

from data.tle_data import SATELLITES
from data.scenario import (
    GroundStation, Target, Pass,
    PASS_IMAGING, PASS_DOWNLINK,
    SIM_START_S, SIM_END_S
)


TS = None


def get_timescale():
    """Lazily load Skyfield's time scale only when orbital propagation is used."""
    global TS
    if TS is None:
        from skyfield.api import load
        TS = load.timescale()
    return TS


def create_satellite(name: str, data: dict):
    """Create a Skyfield EarthSatellite from TLE data."""
    from skyfield.api import EarthSatellite
    return EarthSatellite(data["tle_line1"], data["tle_line2"], data["name"], get_timescale())


def generate_visibility_windows(
    sat: EarthSatellite,
    lat_deg: float,
    lon_deg: float,
    start_s: float,
    end_s: float,
    min_elevation_deg: float = 5.0,
    dt_step_s: float = 10.0,
    min_duration_s: float = 30.0
) -> list[tuple[float, float, float]]:
    """
    Find time intervals when a satellite is visible to a ground location.

    Returns list of (start_s, end_s, avg_elevation_deg) tuples.
    Visibility: satellite elevation >= min_elevation_deg.

    All times are relative to the simulation epoch (seconds).
    """
    import math
    import numpy as np

    from skyfield.api import Topos
    ground = Topos(latitude_degrees=lat_deg, longitude_degrees=lon_deg)
    epoch = sat.epoch  # This is a Skyfield Time object

    # Use TT floating-point to avoid skyfield Time += mutation bug.
    # Iterate by incrementing TT float, create fresh Time object each step.
    tt_current = epoch.tt + start_s / 86400.0
    tt_end = epoch.tt + end_s / 86400.0
    tt_step = dt_step_s / 86400.0

    def compute_elevation(sat_pos_xyz, ground_xyz):
        """Elevation from ground station to satellite."""
        ground_normal = ground_xyz / np.linalg.norm(ground_xyz)
        sg = sat_pos_xyz - ground_xyz
        sg_norm = np.linalg.norm(sg)
        if sg_norm < 1e-12:
            return -90.0
        sg_unit = sg / sg_norm
        dot = np.clip(np.dot(sg_unit, ground_normal), -1.0, 1.0)
        return math.asin(dot) * 180.0 / math.pi

    visible_windows = []
    current_start_tt = None
    elevation_sum = 0.0
    elevation_count = 0

    tt = tt_current
    while tt < tt_end:
        try:
            t = get_timescale().tt_jd(tt)
            sat_xyz = sat.at(t).xyz.au
            ground_xyz = ground.at(t).xyz.au
            elevation = compute_elevation(sat_xyz, ground_xyz)

            if elevation >= min_elevation_deg:
                if current_start_tt is None:
                    current_start_tt = tt
                elevation_sum += elevation
                elevation_count += 1
            else:
                if current_start_tt is not None:
                    duration = tt - current_start_tt
                    if duration >= min_duration_s / 86400.0:
                        avg_elev = elevation_sum / elevation_count if elevation_count > 0 else 0.0
                        start_rel = (current_start_tt - epoch.tt) * 86400.0
                        end_rel = (tt - epoch.tt) * 86400.0
                        visible_windows.append((start_rel, end_rel, avg_elev))
                    current_start_tt = None
                    elevation_sum = 0.0
                    elevation_count = 0
        except Exception:
            pass

        tt += tt_step

    # Close any open window at end
    if current_start_tt is not None:
        duration = tt_end - current_start_tt
        if duration >= min_duration_s / 86400.0:
            avg_elev = elevation_sum / elevation_count if elevation_count > 0 else 0.0
            start_rel = (current_start_tt - epoch.tt) * 86400.0
            end_rel = (tt_end - epoch.tt) * 86400.0
            visible_windows.append((start_rel, end_rel, avg_elev))

    return visible_windows


def generate_passes_for_scenario(
    scenario: dict,
    cloud_forecast: Optional[dict] = None,
    output_path: Optional[Path] = None
) -> list[Pass]:
    """
    Generate all imaging and downlink passes for a scenario.

    Args:
        scenario: dict from create_svalbard_scenario()
        cloud_forecast: optional dict of pass_id -> cloud_cover (0-1)
        output_path: optional path to save passes JSON

    Returns:
        List of Pass objects
    """
    passes = []
    pass_counter = 0

    # Create Skyfield satellites
    skyfield_sats = {}
    for sat_name, sat_data in SATELLITES.items():
        skyfield_sats[sat_name] = create_satellite(sat_name, sat_data)

    # Generate imaging passes
    for sat_name, sat in skyfield_sats.items():
        for order in scenario["orders"]:
            target = order.target
            visible_windows = generate_visibility_windows(
                sat,
                target.lat_deg,
                target.lon_deg,
                SIM_START_S,
                SIM_END_S,
                min_elevation_deg=5.0,
                dt_step_s=10.0,
                min_duration_s=30.0
            )

            for start_s, end_s, avg_elev in visible_windows:
                pass_counter += 1
                duration = end_s - start_s

                # Data volume = full order data (orders are atomic, once scheduled the full data is acquired)
                data_gb = order.data_gb if duration > 60 else 0.0

                p = Pass(
                    id=f"P{pass_counter:03d}",
                    satellite=sat_name,
                    pass_type=PASS_IMAGING,
                    start_time=start_s,
                    end_time=end_s,
                    duration_s=duration,
                    target=target,
                    ground_station=None,
                    cloud_cover=0.0,
                    elevation_deg=avg_elev,
                    data_volume_gb=data_gb,
                    available=True,
                    tags=["VISIBILITY"],
                )
                passes.append(p)

    # Generate downlink passes
    for sat_name, sat in skyfield_sats.items():
        for gs in scenario["ground_stations"]:
            visible_windows = generate_visibility_windows(
                sat,
                gs.lat_deg,
                gs.lon_deg,
                SIM_START_S,
                SIM_END_S,
                min_elevation_deg=gs.min_elevation_deg,
                dt_step_s=10.0,
                min_duration_s=30.0
            )

            for start_s, end_s, avg_elev in visible_windows:
                pass_counter += 1
                duration = end_s - start_s

                # Data that can be transmitted during this downlink pass
                # Uses the scenario's downlink rate
                rate_gb_s = 15.0 / 8.0 / 1024.0  # GB/s
                data_gb = duration * rate_gb_s

                p = Pass(
                    id=f"P{pass_counter:03d}",
                    satellite=sat_name,
                    pass_type=PASS_DOWNLINK,
                    start_time=start_s,
                    end_time=end_s,
                    duration_s=duration,
                    target=None,
                    ground_station=gs,
                    cloud_cover=0.0,
                    elevation_deg=avg_elev,
                    data_volume_gb=data_gb,
                    available=True,
                    tags=["DOWNLINK"],
                )
                passes.append(p)

    if output_path:
        _save_passes(passes, output_path)

    return passes


def _save_passes(passes: list[Pass], path: Path) -> None:
    """Serialize passes to JSON."""
    data = []
    for p in passes:
        data.append({
            "id": p.id,
            "satellite": p.satellite,
            "pass_type": p.pass_type,
            "start_time": p.start_time,
            "end_time": p.end_time,
            "duration_s": p.duration_s,
            "target": p.target.name if p.target else None,
            "ground_station": p.ground_station.name if p.ground_station else None,
            "cloud_cover": p.cloud_cover,
            "elevation_deg": p.elevation_deg,
            "data_volume_gb": p.data_volume_gb,
            "available": p.available,
            "tags": list(p.tags),
        })
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def load_passes_from_json(path: Path) -> list[Pass]:
    """Load passes from a JSON file."""
    with open(path) as f:
        data = json.load(f)

    passes = []
    for d in data:
        target = None
        gs = None
        if d.get("target"):
            target = Target(name=d["target"], lat_deg=0, lon_deg=0)
        if d.get("ground_station"):
            gs = GroundStation(name=d["ground_station"], lat_deg=78, lon_deg=16)

        p = Pass(
            id=d["id"],
            satellite=d["satellite"],
            pass_type=d["pass_type"],
            start_time=d["start_time"],
            end_time=d["end_time"],
            duration_s=d["duration_s"],
            target=target,
            ground_station=gs,
            cloud_cover=d.get("cloud_cover", 0.0),
            elevation_deg=d.get("elevation_deg", 0.0),
            data_volume_gb=d.get("data_volume_gb", 0.0),
            available=d.get("available", True),
            tags=d.get("tags", []),
        )
        passes.append(p)
    return passes


def get_downlink_passes_for_satellite(passes: list[Pass], satellite: str) -> list[Pass]:
    """Get all downlink passes for a satellite."""
    return [p for p in passes if p.pass_type == PASS_DOWNLINK and p.satellite == satellite]


def get_imaging_passes_for_satellite(passes: list[Pass], satellite: str) -> list[Pass]:
    """Get all imaging passes for a satellite."""
    return [p for p in passes if p.pass_type == PASS_IMAGING and p.satellite == satellite]


def get_downlink_passes_after(passes: list[Pass], imaging_pass: Pass) -> list[Pass]:
    """Get all downlink passes for the same satellite that start after the imaging pass ends."""
    return [
        p for p in passes
        if p.pass_type == PASS_DOWNLINK
        and p.satellite == imaging_pass.satellite
        and p.start_time >= imaging_pass.end_time
    ]


def get_temporal_exclusion_pairs(passes: list[Pass], min_slew_s: float = 150.0) -> list[tuple[Pass, Pass]]:
    """
    Find pairs of passes that cannot both be selected due to temporal overlap or slew constraints.

    Two passes on the same satellite conflict if:
    1. They overlap in time
    2. The gap between them is less than min_slew_s
    """
    # Group passes by satellite
    sat_passes: dict[str, list[Pass]] = {}
    for p in passes:
        sat_passes.setdefault(p.satellite, []).append(p)

    exclusions = []
    for sat, sat_pass_list in sat_passes.items():
        # Sort by start time
        sat_pass_list.sort(key=lambda p: p.start_time)

        for i in range(len(sat_pass_list)):
            for j in range(i + 1, len(sat_pass_list)):
                p1 = sat_pass_list[i]
                p2 = sat_pass_list[j]

                # If p2 starts after p1 ends + slew time, no more conflicts for p1
                if p2.start_time > p1.end_time + min_slew_s:
                    break

                # Check overlap
                if p1.end_time > p2.start_time:
                    exclusions.append((p1, p2))
                # Check slew constraint
                elif p2.start_time - p1.end_time < min_slew_s:
                    exclusions.append((p1, p2))

    return exclusions
