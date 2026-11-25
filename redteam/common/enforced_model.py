"""Helpers shared by the redteam variants and the independent checker.

`EnforcedModel` is the gym's own `SchedulingModel` (same variables, same
constraints, same names and tags) except that every non-forcing constraint is
guarded by an enforcement literal. Fixing a literal to true keeps the
constraint; leaving it free is equivalent to deleting the constraint. That lets
one CP-SAT model answer "is this subset of constraints (plus the forcing
constraint a_o = 1) infeasible?" through assumptions, without rebuilding.

Used for:
  * `ous_min_core`      -- exact minimum-cardinality infeasible subset via the
                           implicit hitting-set duality (optimal unsatisfiable
                           subsets, the paper's refs [6, 7]); the "better" variant.
  * `bruteforce_core`   -- smallest-first exhaustive subset enumeration, i.e. the
                           brute force the deletion algorithm exists to avoid.
  * `subset_status`     -- the independent checker's feasibility oracle.
"""

from __future__ import annotations

import itertools
import sys
import time
from typing import Iterable

sys.path.insert(0, "/home/user")

from ortools.sat.python import cp_model  # noqa: E402

from method.scheduling_model import SchedulingModel, TaggedConstraint  # noqa: E402


class EnforcedModel(SchedulingModel):
    """SchedulingModel with one enforcement literal per non-forcing constraint."""

    def __init__(self, *args, with_objective: bool = False, **kwargs):
        self.lit: dict[str, cp_model.IntVar] = {}
        self._with_objective = with_objective
        super().__init__(*args, **kwargs)

    def _create_objective(self):  # feasibility model: no objective
        if self._with_objective:
            super()._create_objective()

    def _add_constraint(
        self,
        name,
        tags,
        description,
        constraint_type,
        variables,
        cp_constraint,
        coefficients=None,
        rhs=0.0,
        is_forcing=False,
    ):
        cid = self._next_cid()
        if name in self._skip_names or name in self._disabled:
            return None
        tc = TaggedConstraint(
            cid=cid,
            name=name,
            tags=tags,
            description=description,
            constraint_type=constraint_type,
            variables=variables,
            coefficients=coefficients or [],
            rhs=rhs,
            is_forcing=is_forcing,
        )
        if is_forcing:
            self.cp_model.add(cp_constraint)
        else:
            lit = self.cp_model.new_bool_var(f"en__{name}")
            self.cp_model.add(cp_constraint).only_enforce_if(lit)
            self.lit[name] = lit
        self.constraints.append(tc)
        return tc


def build(orders, passes, params, order_id: str, with_objective: bool = False) -> EnforcedModel:
    return EnforcedModel(
        orders=orders,
        passes=passes,
        parameters=params,
        name=f"Enforced_{order_id}",
        log_search=False,
        extra_forcing_order=order_id,
        with_objective=with_objective,
    )


def subset_status(em: EnforcedModel, names: Iterable[str], time_limit: float = 10.0, seed: int = 0) -> str:
    """Return 'INFEASIBLE', 'FEASIBLE' or 'UNKNOWN' for subset + forcing."""
    names = list(names)
    missing = [n for n in names if n not in em.lit]
    if missing:
        return "UNKNOWN_NAME:" + ",".join(missing)
    _clear = getattr(em.cp_model, "clear_assumptions", None) or em.cp_model.ClearAssumptions
    _add = getattr(em.cp_model, "add_assumptions", None) or em.cp_model.AddAssumptions
    _clear()
    _add([em.lit[n] for n in names])
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = seed
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.solve(em.cp_model)
    _clear()
    if status == cp_model.INFEASIBLE:
        return "INFEASIBLE"
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return "FEASIBLE"
    return "UNKNOWN"


def _max_satisfiable_superset(orders, passes, params, order_id, keep: list[str], time_limit: float, seed: int):
    """Grow `keep` to a (maximum) satisfiable subset; return it or None if `keep` is infeasible."""
    em = build(orders, passes, params, order_id)
    for n in keep:
        em.cp_model.add(em.lit[n] == 1)
    em.cp_model.maximize(sum(em.lit.values()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = seed
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.solve(em.cp_model)
    if status == cp_model.INFEASIBLE:
        return None, "INFEASIBLE"
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, "UNKNOWN"
    sat = [n for n, lit in em.lit.items() if solver.boolean_value(lit)]
    return sat, ("OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE")


def _min_hitting_set(universe: list[str], sets: list[set[str]], seed: int) -> list[str]:
    """Minimum-cardinality hitting set with a canonical (seed-independent) tie-break.

    Ties are broken towards constraints created later in the model, which is
    the same preference the deletion algorithm has (it deletes early
    constraints first), so equal-size cores coincide with the reference.
    """
    n = len(universe)
    m = cp_model.CpModel()
    h = {name: m.new_bool_var(f"h__{name}") for name in universe}
    for s in sets:
        m.add_bool_or([h[name] for name in s])
    big = n * n + 1
    m.minimize(sum((big + (n - 1 - i)) * h[name] for i, name in enumerate(universe)))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.random_seed = seed
    solver.parameters.max_time_in_seconds = 60.0
    status = solver.solve(m)
    if status != cp_model.OPTIMAL:
        raise RuntimeError(f"hitting-set solve not optimal: {status}")
    return [name for name in universe if solver.boolean_value(h[name])]


def ous_min_core(orders, passes, params, order_id: str, seed: int = 0, max_iters: int = 500) -> dict:
    """Exact minimum-cardinality infeasible subset (implicit hitting-set / OUS loop)."""
    t0 = time.time()
    em = build(orders, passes, params, order_id)
    universe = [c.name for c in em.constraints if not c.is_forcing]
    correction_sets: list[set[str]] = []
    for it in range(1, max_iters + 1):
        hs = _min_hitting_set(universe, correction_sets, seed) if correction_sets else []
        sat, status = _max_satisfiable_superset(orders, passes, params, order_id, hs, 30.0, seed)
        if status == "INFEASIBLE":
            return {
                "core": hs,
                "iterations": it,
                "n_correction_sets": len(correction_sets),
                "seconds": time.time() - t0,
                "optimal": True,
            }
        if sat is None:
            break
        mcs = set(universe) - set(sat)
        if not mcs:
            # Whole model satisfiable with the order forced: not an infeasible case.
            return {"core": None, "iterations": it, "seconds": time.time() - t0, "optimal": False,
                    "note": "augmented model feasible"}
        correction_sets.append(mcs)
    return {"core": None, "iterations": max_iters, "seconds": time.time() - t0, "optimal": False,
            "note": "iteration or time budget exhausted"}


def neighbourhood_pool(em: EnforcedModel, order_id: str) -> list[str]:
    """Constraints that touch the order's own variables or its candidate passes' resources."""
    cand = em.order_to_passes.get(order_id, [])
    sats = {p.satellite for p in cand}
    names = {f"a_{order_id}"}
    names |= {f"x_{order_id}_{p.id}" for p in cand}
    names |= {f"y_{p.id}" for p in cand}
    names |= {f"d_{q.id}" for q in em.downlink_passes if q.satellite in sats}
    pool = []
    for c in em.constraints:
        if c.is_forcing:
            continue
        if any(str(v) in names for v in c.variables):
            pool.append(c.name)
    return pool


def bruteforce_core(orders, passes, params, order_id: str, max_size: int = 6, budget_s: float = 100.0,
                    seed: int = 0) -> dict:
    """Smallest-first exhaustive search for an infeasible subset of the neighbourhood pool."""
    t0 = time.time()
    em = build(orders, passes, params, order_id)
    pool = neighbourhood_pool(em, order_id)
    checks = 0
    completed_sizes = 0
    for k in range(1, max_size + 1):
        for subset in itertools.combinations(pool, k):
            if time.time() - t0 > budget_s:
                return {
                    "core": None,
                    "pool_size": len(pool),
                    "checks": checks,
                    "fully_enumerated_sizes": completed_sizes,
                    "seconds": time.time() - t0,
                    "status": "budget_exhausted",
                }
            checks += 1
            if subset_status(em, subset, time_limit=5.0, seed=seed) == "INFEASIBLE":
                return {
                    "core": list(subset),
                    "pool_size": len(pool),
                    "checks": checks,
                    "fully_enumerated_sizes": completed_sizes,
                    "seconds": time.time() - t0,
                    "status": "found_minimum_in_pool",
                }
        completed_sizes = k
    return {"core": None, "pool_size": len(pool), "checks": checks,
            "fully_enumerated_sizes": completed_sizes, "seconds": time.time() - t0,
            "status": "no_core_up_to_max_size"}
