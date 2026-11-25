"""EO why-not problem definition: instances, explicit tagged model, exact checks.

This module is the evaluator's own, self-contained copy of the problem. It
builds scheduling instances, writes the explicit constraint model a method has
to explain, computes the evaluator's reference schedule, and verifies cited
constraint sets with an exact CP-SAT feasibility oracle. It never imports
anything a method can edit (method/, data/, baseline/).

An identical copy lives in eval/train/ (the two slices share no code); the
slice-specific parts (instance seeds, solver seeds) live in each slice's
``instances.json``.
"""

from __future__ import annotations

import copy
import math
import random
from typing import Any, Iterable

try:  # generation-only use (e.g. inspecting instances) works without a solver
    from ortools.sat.python import cp_model
except ImportError:  # pragma: no cover
    cp_model = None


# --------------------------------------------------------------------------
# Physical / operational constants (paper Section 5.1)
# --------------------------------------------------------------------------

CAPACITY_MB = 8192  # 8.0 GB onboard storage
DL_RATE_MB_S = 15.0 / 8.0  # 15 Mbps downlink
SLEW_S = 150.0
HORIZON_S = 43200.0  # 12-hour window
SAT_INCLINATION = {"S1": 53.0, "S2": 53.0, "S3": 97.7}
STATION_LAT = {"Svalbard": 78.0, "Matera": 40.6}
CAUSAL_KINDS = ("DOWNLINK", "STORAGE", "TEMPORAL", "POLICY")
OBJ_ALPHA, OBJ_BETA, OBJ_SCALE = 0.1, 0.001, 1000

# Counterfactual levers (paper Section 4.4 change space, applied per cited constraint)
CF_EXTRA_CAPACITY_MB = 4096
CF_SYNTH_DL_DURATION_S = 600.0

# Deterministic work limits for the evaluator's own solves (CP-SAT deterministic
# time, independent of machine load). Never binding on these model sizes.
DET_LIMIT_CHECK = 120.0
DET_LIMIT_SCHEDULE = 600.0
DET_LIMIT_OUS_STEP = 60.0
DET_LIMIT_OUS_GROW = 2.0
OUS_MAX_ITERS = 3000


def orbital_period(altitude_km: float = 500.0) -> float:
    r, mu = 6371.0, 398600.4
    a = r + altitude_km
    return 2.0 * math.pi * math.sqrt(a ** 3 / mu)


PERIOD_S = orbital_period()
N_ORBIT_SLOTS = int(HORIZON_S // PERIOD_S) + 1


# --------------------------------------------------------------------------
# Instances
# --------------------------------------------------------------------------

_CANONICAL_TARGETS = [
    ("TP1", 58.0, 15.0, 3, 1.0),
    ("TP2", 59.0, 10.0, 2, 0.9),
    ("TP3", 57.5, 20.0, 3, 1.0),
    ("TP4", 58.5, 5.0, 2, 0.8),
    ("TP5", 59.5, 25.0, 4, 1.2),
    ("TM1", 52.0, 10.0, 2, 0.9),
    ("TM2", 53.0, 15.0, 3, 1.0),
    ("TM3", 51.5, 5.0, 2, 0.8),
    ("TM4", 50.0, 20.0, 1, 0.7),
    ("TM5", 52.5, -5.0, 3, 1.0),
]


def canonical_instance() -> dict:
    """The paper-style Svalbard instance (deterministic geometric passes, 24 passes)."""
    orders = [
        {
            "id": f"ORD-{i + 1:02d}",
            "target": name,
            "lat": lat,
            "lon": lon,
            "priority": pr,
            "value": val,
            "data_mb": int(1.8 * 1024),
        }
        for i, (name, lat, lon, pr, val) in enumerate(_CANONICAL_TARGETS)
    ]
    passes: list[dict] = []
    counter = 0
    for sat in ("S1", "S2", "S3"):
        incl = SAT_INCLINATION[sat]
        for o in orders:
            if abs(o["lat"]) > incl + 0.5:
                continue
            t = 0.0 + (o["lon"] % 360.0) / 360.0 * PERIOD_S
            if t >= HORIZON_S:
                continue
            counter += 1
            passes.append(_imaging(f"P{counter:03d}", sat, t, min(t + 600.0, HORIZON_S), o["id"]))
        if STATION_LAT["Svalbard"] <= incl + 0.5:
            for t in (PERIOD_S * 0.25, PERIOD_S * 1.25, PERIOD_S * 2.25, PERIOD_S * 3.25):
                if t >= HORIZON_S:
                    continue
                counter += 1
                vol = int(600.0 * 15.0 / 8.0 / 1024.0 * 1024)
                passes.append(_downlink(f"P{counter:03d}", sat, t, min(t + 600.0, HORIZON_S), "Svalbard", vol))
    return {
        "instance_id": "canonical_svalbard",
        "family": "canonical",
        "orders": orders,
        "passes": passes,
        "satellites": {
            "S1": {"capacity_mb": CAPACITY_MB, "initial_mb": 0},
            "S2": {"capacity_mb": CAPACITY_MB, "initial_mb": 0},
            "S3": {"capacity_mb": CAPACITY_MB, "initial_mb": int(8.0 * 0.8 * 1024)},
        },
        "committed": [],
        "partial_downlink": [],
        "relaxed_exclusions": [],
        "slew_s": SLEW_S,
        "horizon_s": HORIZON_S,
    }


FAMILY_CONFIGS: dict[str, dict[str, Any]] = {
    # Paper setting: three SAR satellites, Svalbard as the only station, so the
    # 53-degree spacecraft can never downlink and the SSO spacecraft is storage
    # limited. Geometry, storage levels and order sizes are randomised.
    "svalbard": {
        "n_orders": (10, 10),
        "polar_frac": 0.5,
        "data_mb": [1024, 1433, 1843, 2252, 2662],
        "p_midlat_station": 0.0,
        "img_per_target": {"S3": [(1, 0.5), (2, 0.5)], "S12": [(0, 0.25), (1, 0.5), (2, 0.25)]},
        "img_dur": (120.0, 480.0),
        "polar_jitter": 1500.0,
        "dl_count": {"Svalbard": (2, 4)},
        "dl_first_slot": {"Svalbard": 1, "Matera": 0},
        "dl_dur": (300.0, 720.0),
        "s3_init": (0.80, 0.95),
        "p_empty_inclined": 0.5,
        "inclined_init": (0.75, 0.9),
        "n_committed": (0, 0),
    },
    # Operational re-planning: same constellation, sometimes a second
    # (mid-latitude) station, and part of the current plan is committed
    # (POLICY: committed acquisitions must stay in the plan).
    "committed": {
        "n_orders": (12, 12),
        "polar_frac": 0.4,
        "data_mb": [1024, 1433, 1843, 2252, 2662],
        "p_midlat_station": 0.6,
        "img_per_target": {"S3": [(1, 0.5), (2, 0.5)], "S12": [(0, 0.25), (1, 0.5), (2, 0.25)]},
        "img_dur": (120.0, 480.0),
        "polar_jitter": 1500.0,
        "dl_count": {"Svalbard": (3, 5), "Matera": (2, 3)},
        "dl_first_slot": {"Svalbard": 1, "Matera": 0},
        "dl_dur": (300.0, 720.0),
        "s3_init": (0.6, 0.85),
        "p_empty_inclined": 0.5,
        "inclined_init": (0.75, 0.9),
        "n_committed": (2, 3),
    },
}
# Re-planning variants (same generator). "commit_all" freezes the whole current
# plan, so the why-not question becomes "why can't this order be inserted into
# the committed plan?" and every rejected order is infeasible.
FAMILY_CONFIGS["committed34"] = dict(FAMILY_CONFIGS["committed"], n_committed=(3, 4))
FAMILY_CONFIGS["frozen"] = dict(FAMILY_CONFIGS["committed"], commit_all=True)
FAMILY_CONFIGS["frozen14"] = dict(FAMILY_CONFIGS["committed"], commit_all=True, n_orders=(14, 14),
                                  p_midlat_station=0.5)


def _imaging(pid: str, sat: str, start: float, end: float, order_id: str) -> dict:
    return {"id": pid, "satellite": sat, "type": "imaging", "start": start, "end": end,
            "order": order_id, "station": None, "volume_mb": 0}


def _downlink(pid: str, sat: str, start: float, end: float, station: str, volume_mb: int) -> dict:
    return {"id": pid, "satellite": sat, "type": "downlink", "start": start, "end": end,
            "order": None, "station": station, "volume_mb": int(volume_mb)}


def _weighted(rng: random.Random, choices: list[tuple[int, float]]) -> int:
    r = rng.random() * sum(w for _, w in choices)
    acc = 0.0
    for val, w in choices:
        acc += w
        if r <= acc:
            return val
    return choices[-1][0]


def family_instance(family: str, seed: int, instance_id: str | None = None) -> dict:
    """Randomised member of an instance family (before any commitments)."""
    cfg = FAMILY_CONFIGS[family]
    rng = random.Random(f"{family}:{seed}")
    n_orders = rng.randint(*cfg["n_orders"])
    orders = []
    for i in range(n_orders):
        polar = rng.random() < cfg["polar_frac"]
        lat = round(rng.uniform(55.0, 80.0), 2) if polar else round(rng.uniform(30.0, 52.5), 2)
        orders.append({
            "id": f"ORD-{i + 1:02d}",
            "target": f"T{i + 1:02d}",
            "lat": lat,
            "lon": round(rng.uniform(-20.0, 40.0), 2),
            "priority": rng.randint(1, 5),
            "value": round(rng.uniform(0.6, 1.4), 2),
            "data_mb": int(rng.choice(cfg["data_mb"])),
        })
    stations = ["Svalbard"] + (["Matera"] if rng.random() < cfg["p_midlat_station"] else [])
    sat_phase = {s: rng.uniform(0.0, PERIOD_S) for s in ("S1", "S2", "S3")}
    st_phase = {s: rng.uniform(0.0, PERIOD_S) for s in stations}

    passes: list[dict] = []
    counter = 0
    for sat in ("S1", "S2", "S3"):
        incl = SAT_INCLINATION[sat]
        choices = cfg["img_per_target"]["S3" if sat == "S3" else "S12"]
        for o in orders:
            if abs(o["lat"]) > incl + 0.5:
                continue
            n = _weighted(rng, choices)
            for k in sorted(rng.sample(range(N_ORBIT_SLOTS), n)):
                dur = round(rng.uniform(*cfg["img_dur"]), 1)
                if sat == "S3" and o["lat"] >= 60.0:
                    centre = k * PERIOD_S + st_phase["Svalbard"]
                    jitter = rng.uniform(-cfg["polar_jitter"], cfg["polar_jitter"])
                else:
                    centre = k * PERIOD_S + sat_phase[sat]
                    jitter = rng.uniform(-PERIOD_S / 2.0, PERIOD_S / 2.0)
                start = round(min(max(centre + jitter, 0.0), HORIZON_S - dur), 1)
                counter += 1
                passes.append(_imaging(f"P{counter:03d}", sat, start, round(start + dur, 1), o["id"]))
        for st in stations:
            if STATION_LAT[st] > incl + 0.5:
                continue
            lo, hi = cfg["dl_count"][st]
            first = cfg["dl_first_slot"][st]
            slots = list(range(first, N_ORBIT_SLOTS))
            n_dl = min(rng.randint(lo, hi), len(slots))
            for k in sorted(rng.sample(slots, n_dl)):
                dur = round(rng.uniform(*cfg["dl_dur"]), 1)
                if st == "Svalbard":
                    centre = k * PERIOD_S + st_phase[st] + rng.uniform(-300.0, 300.0)
                else:
                    centre = k * PERIOD_S + rng.uniform(0.0, PERIOD_S)
                start = round(min(max(centre, 0.0), HORIZON_S - dur), 1)
                counter += 1
                passes.append(_downlink(f"P{counter:03d}", sat, start, round(start + dur, 1), st,
                                        int(dur * DL_RATE_MB_S)))

    sats = {}
    for s in ("S1", "S2", "S3"):
        if s == "S3":
            init = int(rng.uniform(*cfg["s3_init"]) * CAPACITY_MB)
        elif rng.random() < cfg["p_empty_inclined"]:
            init = 0
        else:
            init = int(rng.uniform(*cfg["inclined_init"]) * CAPACITY_MB)
        sats[s] = {"capacity_mb": CAPACITY_MB, "initial_mb": init}
    return {
        "instance_id": instance_id or f"{family}_{seed}",
        "family": family,
        "orders": orders,
        "passes": passes,
        "satellites": sats,
        "committed": [],
        "partial_downlink": [],
        "relaxed_exclusions": [],
        "slew_s": SLEW_S,
        "horizon_s": HORIZON_S,
    }


def make_instance(spec: dict) -> dict:
    """Build one instance from an ``instances.json`` entry.

    Commitments (POLICY) are drawn from (or, for "commit_all" families, are all
    of) the evaluator's optimal plan of the uncommitted instance, so the
    committed plan is always feasible.
    """
    if spec["family"] == "canonical":
        inst = canonical_instance()
        inst["instance_id"] = spec.get("id", inst["instance_id"])
        return inst
    inst = family_instance(spec["family"], int(spec["seed"]), spec.get("id"))
    cfg = FAMILY_CONFIGS[spec["family"]]
    lo, hi = cfg["n_committed"]
    if cfg.get("commit_all"):
        inst["committed"] = sorted(solve_schedule(build_model(inst))["scheduled_orders"])
    elif hi > 0:
        rng = random.Random(f"{spec['family']}:{spec['seed']}:commit")
        k = rng.randint(lo, hi)
        base = solve_schedule(build_model(inst))
        pool = sorted(base["scheduled_orders"])
        inst["committed"] = sorted(rng.sample(pool, min(k, len(pool))))
    return inst


# --------------------------------------------------------------------------
# Explicit tagged model (paper Section 3: Eqs. 6-12 plus POLICY commitments)
# --------------------------------------------------------------------------


def _exclusion_pairs(passes: list[dict], slew: float) -> list[tuple[dict, dict]]:
    by_sat: dict[str, list[dict]] = {}
    for p in passes:
        by_sat.setdefault(p["satellite"], []).append(p)
    out = []
    for lst in by_sat.values():
        lst = sorted(lst, key=lambda p: p["start"])
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                p1, p2 = lst[i], lst[j]
                if p2["start"] > p1["end"] + slew:
                    break
                if p1["end"] > p2["start"] or p2["start"] - p1["end"] < slew:
                    out.append((p1, p2))
    return out


def build_model(inst: dict) -> dict:
    """Return the explicit model: variables, ordered tagged constraints, objective.

    Constraint order follows the formulation: assignment (6), pass usage (7),
    scheduled indicator (8), pass activation (9), downlink requirement (10),
    temporal exclusion (11), cumulative storage bounds (12), commitments.
    """
    orders = inst["orders"]
    passes = inst["passes"]
    order_map = {o["id"]: o for o in orders}
    img = [p for p in passes if p["type"] == "imaging"]
    dls = [p for p in passes if p["type"] == "downlink"]
    order_to_passes: dict[str, list[dict]] = {}
    for p in img:
        order_to_passes.setdefault(p["order"], []).append(p)
    d_of_p = {
        p["id"]: [q for q in dls if q["satellite"] == p["satellite"] and q["start"] >= p["end"]]
        for p in img
    }
    relaxed = {tuple(x) for x in inst.get("relaxed_exclusions", [])}
    excl = [
        (p1, p2) for p1, p2 in _exclusion_pairs(passes, inst.get("slew_s", SLEW_S))
        if (p1["id"], p2["id"]) not in relaxed
    ]
    partial = set(inst.get("partial_downlink", []))

    variables: dict[str, list[int]] = {}
    for o in orders:
        for p in order_to_passes.get(o["id"], []):
            variables[f"x_{o['id']}_{p['id']}"] = [0, 1]
    for p in img:
        variables[f"y_{p['id']}"] = [0, 1]
    for q in dls:
        variables[f"d_{q['id']}"] = [0, 1]
    for o in orders:
        variables[f"a_{o['id']}"] = [0, 1]

    cons: list[dict] = []

    def add(name, tag, terms, lb, ub):
        cons.append({"name": name, "tag": tag, "terms": [[v, int(c)] for v, c in terms], "lb": lb, "ub": ub})

    for o in orders:
        ps = order_to_passes.get(o["id"], [])
        if ps:
            add(f"assignment_single_{o['id']}", "ASSIGNMENT", [(f"x_{o['id']}_{p['id']}", 1) for p in ps], None, 1)
    for o in orders:
        for p in order_to_passes.get(o["id"], []):
            add(f"pass_usage_{o['id']}_{p['id']}", "ASSIGNMENT",
                [(f"x_{o['id']}_{p['id']}", 1), (f"y_{p['id']}", -1)], None, 0)
    for o in orders:
        ps = order_to_passes.get(o["id"], [])
        if ps:
            add(f"scheduled_indicator_{o['id']}", "ASSIGNMENT",
                [(f"a_{o['id']}", 1)] + [(f"x_{o['id']}_{p['id']}", -1) for p in ps], 0, 0)
        else:
            add(f"no_visibility_{o['id']}", "VISIBILITY", [(f"a_{o['id']}", 1)], 0, 0)
    for p in img:
        xs = [f"x_{p['order']}_{p['id']}"]
        add(f"pass_activation_{p['id']}", "ASSIGNMENT", [(f"y_{p['id']}", 1)] + [(x, -1) for x in xs], None, 0)
    for p in img:
        ds = d_of_p[p["id"]]
        if ds:
            add(f"downlink_req_{p['id']}", "DOWNLINK", [(f"y_{p['id']}", 1)] + [(f"d_{q['id']}", -1) for q in ds],
                None, 0)
        else:
            add(f"downlink_req_{p['id']}_none", "DOWNLINK", [(f"y_{p['id']}", 1)], 0, 0)

    def u(p):
        return f"y_{p['id']}" if p["type"] == "imaging" else f"d_{p['id']}"

    for p1, p2 in excl:
        add(f"temporal_excl_{p1['id']}_{p2['id']}", "TEMPORAL", [(u(p1), 1), (u(p2), 1)], None, 1)

    storage_steps: dict[str, list[str]] = {}
    sat_order: list[str] = []
    for p in img:
        if p["satellite"] not in sat_order:
            sat_order.append(p["satellite"])
    for sat in sat_order:
        sinfo = inst["satellites"][sat]
        cap, init = int(sinfo["capacity_mb"]), int(sinfo["initial_mb"])
        seq = [p for p in img if p["satellite"] == sat] + [q for q in dls if q["satellite"] == sat]
        seq = sorted(seq, key=lambda p: p["start"])
        storage_steps[sat] = [p["id"] for p in seq]
        cum: list[tuple[str, int]] = []
        for k, p in enumerate(seq):
            if p["type"] == "imaging":
                o = order_map[p["order"]]
                cum.append((f"x_{o['id']}_{p['id']}", int(o["data_mb"])))
            elif sat in partial or p.get("partial"):
                v = f"v_{p['id']}"
                variables[v] = [0, int(p["volume_mb"])]
                cum.append((v, -1))
                add(f"partial_dump_{p['id']}", "STORAGE", [(v, 1), (f"d_{p['id']}", -int(p["volume_mb"]))], None, 0)
            else:
                cum.append((f"d_{p['id']}", -int(p["volume_mb"])))
            add(f"storage_cap_{sat}_k{k}", "STORAGE", list(cum), None, cap - init)
            add(f"storage_nonnegative_{sat}_k{k}", "STORAGE", list(cum), -init, None)

    for b in inst.get("committed", []):
        add(f"committed_{b}", "POLICY", [(f"a_{b}", 1)], 1, 1)

    objective = []
    for o in orders:
        w = 1 + OBJ_ALPHA * (o["priority"] - 1)
        objective.append([f"a_{o['id']}", int(o["value"] * w * OBJ_SCALE) + int(OBJ_BETA * OBJ_SCALE)])

    return {
        "variables": variables,
        "constraints": cons,
        "objective": objective,
        "_index": {
            "order_to_passes": {k: [p["id"] for p in v] for k, v in order_to_passes.items()},
            "d_of_p": {k: [q["id"] for q in v] for k, v in d_of_p.items()},
            "exclusions": [(p1["id"], p2["id"]) for p1, p2 in excl],
            "storage_steps": storage_steps,
            "pass_map": {p["id"]: p for p in passes},
            "order_map": order_map,
        },
    }


def constraint_names(model: dict) -> list[str]:
    return [c["name"] for c in model["constraints"]]


def query_document(inst: dict, model: dict, schedule: dict, queries: list[str]) -> dict:
    """What a method receives: the explicit model, the plan, and why-not queries."""
    return {
        "format": "eo-whynot-query/v1",
        "instance_id": inst["instance_id"],
        "model": {
            "variables": [{"name": n, "lb": b[0], "ub": b[1]} for n, b in model["variables"].items()],
            "constraints": [
                {"name": c["name"], "tag": c["tag"], "terms": c["terms"], "lb": c["lb"], "ub": c["ub"]}
                for c in model["constraints"]
            ],
            "objective": {"sense": "maximize", "terms": model["objective"]},
        },
        "schedule": {
            "scheduled_orders": schedule["scheduled_orders"],
            "assignments": schedule["assignments"],
            "selected_downlinks": schedule["selected_downlinks"],
            "objective_value": schedule["objective_value"],
        },
        "queries": [
            {"order_id": o, "question": "why_not", "forcing": {"variable": f"a_{o}", "value": 1}}
            for o in queries
        ],
        "context": {
            "orders": inst["orders"],
            "passes": inst["passes"],
            "satellites": inst["satellites"],
            "committed_orders": inst.get("committed", []),
            "slew_s": inst.get("slew_s", SLEW_S),
            "horizon_s": inst.get("horizon_s", HORIZON_S),
        },
    }


# --------------------------------------------------------------------------
# CP-SAT helpers
# --------------------------------------------------------------------------


def _solver(det_limit: float, seed: int = 0):
    s = cp_model.CpSolver()
    s.parameters.num_workers = 1
    s.parameters.random_seed = seed
    s.parameters.max_deterministic_time = det_limit
    return s


def _call(obj, snake: str, camel: str, *args):
    fn = getattr(obj, snake, None) or getattr(obj, camel)
    return fn(*args)


def _expr_bounds(model_vars: dict, terms: list) -> tuple[int, int]:
    lo = hi = 0
    for v, c in terms:
        a, b = model_vars[v]
        lo += min(c * a, c * b)
        hi += max(c * a, c * b)
    return lo, hi


def _add_linear(m, var, model_vars, c):
    expr = sum(coef * var[v] for v, coef in c["terms"])
    lo, hi = _expr_bounds(model_vars, c["terms"])
    lb = lo if c["lb"] is None else int(c["lb"])
    ub = hi if c["ub"] is None else int(c["ub"])
    return _call(m, "add_linear_constraint", "AddLinearConstraint", expr, lb, ub)


class Oracle:
    """Exact feasibility oracle over subsets of the model's constraints.

    Every constraint carries an enforcement literal; a subset check assumes the
    literals of the kept constraints (plus forced variable values) and leaves
    the rest free, which is equivalent to deleting them.
    """

    def __init__(self, model: dict):
        self.model = model
        self.m = cp_model.CpModel()
        self.var = {}
        for n, (lo, hi) in model["variables"].items():
            self.var[n] = self.m.new_bool_var(n) if (lo, hi) == (0, 1) else self.m.new_int_var(lo, hi, n)
        self.lit = {}
        for c in model["constraints"]:
            lit = self.m.new_bool_var(f"en__{c['name']}")
            ct = _add_linear(self.m, self.var, model["variables"], c)
            _call(ct, "only_enforce_if", "OnlyEnforceIf", lit)
            self.lit[c["name"]] = lit
        self.names = [c["name"] for c in model["constraints"]]
        self.tag = {c["name"]: c["tag"] for c in model["constraints"]}

    def status(self, enabled: Iterable[str], forced: dict[str, int]) -> str:
        assumptions = [self.lit[n] for n in enabled]
        for v, val in forced.items():
            assumptions.append(self.var[v] if val else self.var[v].Not())
        _call(self.m, "clear_assumptions", "ClearAssumptions")
        _call(self.m, "add_assumptions", "AddAssumptions", assumptions)
        st = _solver(DET_LIMIT_CHECK).solve(self.m)
        _call(self.m, "clear_assumptions", "ClearAssumptions")
        if st == cp_model.INFEASIBLE:
            return "INFEASIBLE"
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return "FEASIBLE"
        return "UNKNOWN"


def solve_schedule(model: dict) -> dict:
    """The evaluator's reference plan S*: optimal, ties broken lexicographically."""
    m = cp_model.CpModel()
    var = {n: (m.new_bool_var(n) if b == [0, 1] else m.new_int_var(b[0], b[1], n))
           for n, b in model["variables"].items()}
    for c in model["constraints"]:
        _add_linear(m, var, model["variables"], c)
    obj = sum(coef * var[v] for v, coef in model["objective"])
    m.maximize(obj)
    s = _solver(DET_LIMIT_SCHEDULE)
    st = s.solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"reference plan solve failed: {st}")
    best = int(round(s.objective_value))
    # Lexicographic tie-break: among optimal plans, prefer earlier order ids,
    # then fewer downlinks, then earlier passes.
    m.add(obj == best)
    a_vars = [v for v, _ in model["objective"]]
    n = len(a_vars)
    m.maximize(sum((1 << (n - 1 - i)) * var[v] for i, v in enumerate(a_vars)))
    s2 = _solver(DET_LIMIT_SCHEDULE)
    st2 = s2.solve(m)
    if st2 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"reference plan tie-break failed: {st2}")
    chosen = {v: s2.value(var[v]) for v in a_vars}
    for v, val in chosen.items():
        m.add(var[v] == val)
    pv = [n for n in model["variables"] if n.startswith("x_") or n.startswith("d_")]
    m.minimize(sum((len(pv) + i) * var[v] for i, v in enumerate(pv)))
    s3 = _solver(DET_LIMIT_SCHEDULE)
    st3 = s3.solve(m)
    if st3 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"reference plan pass tie-break failed: {st3}")
    idx = model["_index"]
    scheduled, assignments = [], {}
    for o in idx["order_map"]:
        if s3.value(var[f"a_{o}"]) == 1:
            scheduled.append(o)
            for pid in idx["order_to_passes"].get(o, []):
                if s3.value(var[f"x_{o}_{pid}"]) == 1:
                    assignments[o] = pid
    selected_dl = [n[2:] for n in model["variables"] if n.startswith("d_") and s3.value(var[n]) == 1]
    return {
        "objective_value": best,
        "scheduled_orders": scheduled,
        "rejected_orders": [o for o in idx["order_map"] if o not in scheduled],
        "assignments": assignments,
        "selected_downlinks": selected_dl,
    }


# --------------------------------------------------------------------------
# Ground truth for a why-not query (computed by the evaluator only)
# --------------------------------------------------------------------------


def forcing(order_id: str) -> dict[str, int]:
    return {f"a_{order_id}": 1}


def is_infeasible(oracle: Oracle, order_id: str) -> str:
    return oracle.status(oracle.names, forcing(order_id))


def decisive_kinds(oracle: Oracle, order_id: str) -> list[str]:
    """Kinds K such that lifting every K-tagged constraint makes the order schedulable.

    These are the jointly necessary constraint kinds of paper Section 1: every
    proof of infeasibility needs at least one constraint of each such kind.
    """
    out = []
    present = {oracle.tag[n] for n in oracle.names}
    for k in CAUSAL_KINDS:
        if k not in present:
            continue
        keep = [n for n in oracle.names if oracle.tag[n] != k]
        if oracle.status(keep, forcing(order_id)) == "FEASIBLE":
            out.append(k)
    return out


def _constraint_holds(c: dict, values: dict[str, int]) -> bool:
    s = sum(coef * values[v] for v, coef in c["terms"])
    if c["lb"] is not None and s < c["lb"]:
        return False
    if c["ub"] is not None and s > c["ub"]:
        return False
    return True


def minimum_core(model: dict, order_id: str) -> dict:
    """Exact minimum-cardinality infeasible subset (implicit hitting sets).

    Returns {"size": int, "core": [...]} or {"size": None} if a step did not
    finish within its deterministic work limit.
    """
    names = [c["name"] for c in model["constraints"]]
    n = len(names)
    grow = cp_model.CpModel()
    var = {v: (grow.new_bool_var(v) if b == [0, 1] else grow.new_int_var(b[0], b[1], v))
           for v, b in model["variables"].items()}
    lit = {}
    for c in model["constraints"]:
        lit[c["name"]] = grow.new_bool_var(f"en__{c['name']}")
        _call(_add_linear(grow, var, model["variables"], c), "only_enforce_if", "OnlyEnforceIf", lit[c["name"]])
    grow.add(var[f"a_{order_id}"] == 1)
    grow.maximize(sum(lit.values()))
    corrections: list[list[int]] = []
    hs: list[int] = []
    for it in range(OUS_MAX_ITERS):
        if corrections:
            hm = cp_model.CpModel()
            h = [hm.new_bool_var(f"h{i}") for i in range(n)]
            for cs in corrections:
                hm.add_bool_or([h[i] for i in cs])
            big = n * n + 1
            hm.minimize(sum((big + (n - 1 - i)) * h[i] for i in range(n)))
            hs_solver = _solver(DET_LIMIT_OUS_STEP)
            if hs_solver.solve(hm) != cp_model.OPTIMAL:
                return {"size": None, "iterations": it}
            hs = [i for i in range(n) if hs_solver.value(h[i]) == 1]
        _call(grow, "clear_assumptions", "ClearAssumptions")
        _call(grow, "add_assumptions", "AddAssumptions", [lit[names[i]] for i in hs])
        gs = _solver(DET_LIMIT_OUS_GROW)
        st = gs.solve(grow)
        _call(grow, "clear_assumptions", "ClearAssumptions")
        if st == cp_model.INFEASIBLE:
            return {"size": len(hs), "core": [names[i] for i in hs], "iterations": it + 1}
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {"size": None, "iterations": it + 1}
        values = {v: gs.value(var[v]) for v in var}
        corr = [i for i, c in enumerate(model["constraints"]) if not _constraint_holds(c, values)]
        if not corr:  # whole model satisfiable with the order forced
            return {"size": None, "iterations": it + 1, "note": "feasible"}
        corrections.append(corr)
    return {"size": None, "iterations": OUS_MAX_ITERS}


# --------------------------------------------------------------------------
# Counterfactual corrections derived from cited constraints (paper Sec. 4.4/5.2)
# --------------------------------------------------------------------------


def corrected_instance(inst: dict, cited: list[str]) -> dict:
    """Apply the operator lever of every cited constraint to a copy of the instance.

    storage_cap_<sat>_*         -> +4 GB storage capacity on <sat>
    storage_nonnegative_<sat>_* -> partial dumps allowed on <sat>'s downlinks
    downlink_req_<p>[_none]     -> an extra 600 s ground contact right after <p> (dumps
                                   whatever is on board, up to its 15 Mbps capacity)
    temporal_excl_<p1>_<p2>     -> the two passes may both be used (slew margin waived)
    committed_<o>               -> the commitment of order <o> is released
    assignment-family constraints have no operator lever.
    """
    new = copy.deepcopy(inst)
    pmap = {p["id"]: p for p in new["passes"]}
    cap_sats, partial_sats, synth_after, relaxed, released = set(), set(), [], [], set()
    for name in cited:
        if name.startswith("storage_cap_"):
            cap_sats.add(name[len("storage_cap_"):].rsplit("_k", 1)[0])
        elif name.startswith("storage_nonnegative_"):
            partial_sats.add(name[len("storage_nonnegative_"):].rsplit("_k", 1)[0])
        elif name.startswith("downlink_req_"):
            pid = name[len("downlink_req_"):]
            if pid.endswith("_none"):
                pid = pid[: -len("_none")]
            if pid in pmap and pid not in synth_after:
                synth_after.append(pid)
        elif name.startswith("temporal_excl_"):
            parts = name[len("temporal_excl_"):].split("_")
            if len(parts) == 2:
                relaxed.append([parts[0], parts[1]])
        elif name.startswith("committed_"):
            released.add(name[len("committed_"):])
    for s in cap_sats:
        if s in new["satellites"]:
            new["satellites"][s]["capacity_mb"] += CF_EXTRA_CAPACITY_MB
    new["partial_downlink"] = sorted(set(new.get("partial_downlink", [])) | (partial_sats & set(new["satellites"])))
    for pid in synth_after:
        p = pmap[pid]
        start = p["end"] + SLEW_S + 1.0
        syn = _downlink(f"SYN{pid}", p["satellite"], start, start + CF_SYNTH_DL_DURATION_S,
                        "synthetic", int(CF_SYNTH_DL_DURATION_S * DL_RATE_MB_S))
        syn["partial"] = True
        new["passes"].append(syn)
    new["relaxed_exclusions"] = list(new.get("relaxed_exclusions", [])) + relaxed
    new["committed"] = [b for b in new.get("committed", []) if b not in released]
    return new


def counterfactual_valid(inst: dict, cited: list[str], order_id: str) -> bool:
    model = build_model(corrected_instance(inst, cited))
    return Oracle(model).status([c["name"] for c in model["constraints"]], forcing(order_id)) == "FEASIBLE"


# --------------------------------------------------------------------------
# Post-hoc schedule-inspection baseline (paper Section 5.1)
# --------------------------------------------------------------------------

REASON_KIND = {"NO_DOWNLINK": "DOWNLINK", "STORAGE_OVERFLOW": "STORAGE", "TEMPORAL_CONFLICT": "TEMPORAL"}


def posthoc_explain(inst: dict, model: dict, schedule: dict, order_id: str) -> dict:
    """Optimizer-agnostic explanation from schedule-state inspection.

    Each imaging candidate of the order is inspected independently against the
    plan S* (downlink availability, storage trajectory, temporal conflicts with
    selected passes); the candidate with the fewest blocking reasons is reported.
    The reasons are also translated into the model constraints they refer to.
    """
    idx = model["_index"]
    pmap = idx["pass_map"]
    order = idx["order_map"][order_id]
    selected = set(schedule["assignments"].values()) | set(schedule["selected_downlinks"])
    data_by_pass = {pid: idx["order_map"][o]["data_mb"] for o, pid in schedule["assignments"].items()}
    excl = idx["exclusions"]
    cands = []
    for pid in idx["order_to_passes"].get(order_id, []):
        p = pmap[pid]
        sat = p["satellite"]
        reasons, cites = [], []
        if not idx["d_of_p"][pid]:
            reasons.append("NO_DOWNLINK")
            cites += [f"pass_usage_{order_id}_{pid}", f"downlink_req_{pid}_none"]
        steps = idx["storage_steps"].get(sat, [])
        k = steps.index(pid)
        level = inst["satellites"][sat]["initial_mb"]
        for prev in steps[:k]:
            q = pmap[prev]
            if q["type"] == "imaging" and prev in data_by_pass:
                level += data_by_pass[prev]
            elif q["type"] == "downlink" and prev in selected:
                level -= q["volume_mb"]
        if level + order["data_mb"] > inst["satellites"][sat]["capacity_mb"]:
            reasons.append("STORAGE_OVERFLOW")
            cites.append(f"storage_cap_{sat}_k{k}")
        conflicts = [(a, b) for a, b in excl if (a == pid and b in selected) or (b == pid and a in selected)]
        if conflicts:
            reasons.append("TEMPORAL_CONFLICT")
            cites.append(f"pass_usage_{order_id}_{pid}")
            cites += [f"temporal_excl_{a}_{b}" for a, b in conflicts]
        cands.append((len(reasons), p["start"], pid, reasons, cites))
    if not cands:
        return {"kinds": [], "constraints": [], "candidate": None}
    _, _, pid, reasons, cites = min(cands)
    cert = []
    if reasons:
        cert = [f"scheduled_indicator_{order_id}"] + [c for i, c in enumerate(cites) if c not in cites[:i]]
    return {"kinds": sorted({REASON_KIND[r] for r in reasons}), "constraints": cert, "candidate": pid}
