"""Solver-grounded why-not certificates (paper Section 4.2).

Works on the explicit, semantically tagged scheduling model handed over in a
query file (see briefing/evaluation.md for the format).

* Case 1 -- the augmented model M_a (model plus a_a = 1) is infeasible: the
  certificate is a minimal infeasible subset (MIS) computed with the paper's
  deletion-based algorithm. Every constraint of M_a is visited once, in model
  order; it is removed for good if the remaining constraints plus the forcing
  constraint stay infeasible, and kept otherwise.
* Case 2 -- M_a is feasible but a was not selected: a contrastive certificate,
  the orders of S* displaced by the optimal schedule with a forced, pruned to
  the necessary displacements, plus the objective difference.

Subset feasibility checks are exact CP-SAT solves (single worker, no time
limit), so certificates do not depend on machine load or solver seed.
"""

from __future__ import annotations

from typing import Iterable

from ortools.sat.python import cp_model

TAG_ASSIGNMENT = "ASSIGNMENT"


def _call(obj, snake: str, camel: str, *args):
    fn = getattr(obj, snake, None) or getattr(obj, camel)
    return fn(*args)


class ConstraintModel:
    """CP-SAT view of the explicit model with one enforcement literal per constraint."""

    def __init__(self, model_json: dict, seed: int = 0, with_objective: bool = False):
        self.seed = seed
        self.m = cp_model.CpModel()
        self.bounds = {v["name"]: (int(v["lb"]), int(v["ub"])) for v in model_json["variables"]}
        self.var = {}
        for name, (lo, hi) in self.bounds.items():
            self.var[name] = self.m.new_bool_var(name) if (lo, hi) == (0, 1) else self.m.new_int_var(lo, hi, name)
        self.constraints = model_json["constraints"]
        self.names = [c["name"] for c in self.constraints]
        self.tag = {c["name"]: c["tag"] for c in self.constraints}
        self.lit = {}
        for c in self.constraints:
            expr = sum(int(coef) * self.var[v] for v, coef in c["terms"])
            lo = sum(min(int(coef) * self.bounds[v][0], int(coef) * self.bounds[v][1]) for v, coef in c["terms"])
            hi = sum(max(int(coef) * self.bounds[v][0], int(coef) * self.bounds[v][1]) for v, coef in c["terms"])
            lb = lo if c["lb"] is None else int(c["lb"])
            ub = hi if c["ub"] is None else int(c["ub"])
            ct = _call(self.m, "add_linear_constraint", "AddLinearConstraint", expr, lb, ub)
            lit = self.m.new_bool_var(f"en__{c['name']}")
            _call(ct, "only_enforce_if", "OnlyEnforceIf", lit)
            self.lit[c["name"]] = lit
        self.objective = None
        if with_objective:
            terms = model_json.get("objective", {}).get("terms", [])
            self.objective = sum(int(coef) * self.var[v] for v, coef in terms)
            self.m.maximize(self.objective)

    def _solver(self) -> cp_model.CpSolver:
        s = cp_model.CpSolver()
        s.parameters.num_workers = 1
        s.parameters.random_seed = self.seed
        return s

    def _assume(self, enabled: Iterable[str], forced: dict[str, int]) -> None:
        assumptions = [self.lit[n] for n in enabled]
        for v, val in forced.items():
            assumptions.append(self.var[v] if val else self.var[v].Not())
        _call(self.m, "clear_assumptions", "ClearAssumptions")
        _call(self.m, "add_assumptions", "AddAssumptions", assumptions)

    def status(self, enabled: Iterable[str], forced: dict[str, int]) -> str:
        """'INFEASIBLE' / 'FEASIBLE' for the kept constraints plus forced values."""
        self._assume(enabled, forced)
        st = self._solver().solve(self.m)
        _call(self.m, "clear_assumptions", "ClearAssumptions")
        if st == cp_model.INFEASIBLE:
            return "INFEASIBLE"
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return "FEASIBLE"
        return "UNKNOWN"

    def optimize(self, forced: dict[str, int]) -> tuple[str, float | None, dict[str, int]]:
        """Optimal schedule with all constraints and the forced values (needs with_objective)."""
        self._assume(self.names, forced)
        s = self._solver()
        st = s.solve(self.m)
        _call(self.m, "clear_assumptions", "ClearAssumptions")
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return ("INFEASIBLE" if st == cp_model.INFEASIBLE else "UNKNOWN"), None, {}
        values = {n: int(s.value(v)) for n, v in self.var.items() if n.startswith("a_")}
        return "OPTIMAL", float(s.objective_value), values


class CertificateExtractor:
    """Why-not certificates for the rejected orders of one query file."""

    def __init__(self, query: dict, seed: int = 0):
        self.query = query
        self.seed = seed
        self.feas = ConstraintModel(query["model"], seed=seed)
        self._opt = None
        self.schedule = query.get("schedule", {})

    @property
    def opt(self) -> ConstraintModel:
        if self._opt is None:
            self._opt = ConstraintModel(self.query["model"], seed=self.seed, with_objective=True)
        return self._opt

    def explain_why_not(self, order_id: str) -> dict:
        forced = {f"a_{order_id}": 1}
        st = self.feas.status(self.feas.names, forced)
        if st == "INFEASIBLE":
            mis = self._extract_mis(forced)
            kinds = sorted({self.feas.tag[n] for n in mis} - {TAG_ASSIGNMENT})
            return {"case": "infeasible", "constraints": mis, "constraint_kinds": kinds}
        if st == "FEASIBLE":
            return self._contrastive(order_id)
        return {"case": "unknown"}

    def _extract_mis(self, forced: dict[str, int]) -> list[str]:
        """Deletion-based MIS (paper Section 4.2): one pass over M_a in model order."""
        remaining = list(self.feas.names)
        for c in list(self.feas.names):
            candidate = [n for n in remaining if n != c]
            if not candidate:
                continue
            if self.feas.status(candidate, forced) == "INFEASIBLE":
                remaining = candidate  # c is redundant for this infeasibility
        return remaining

    def _contrastive(self, order_id: str) -> dict:
        """Displaced orders of S* when a is forced in, pruned to the necessary ones."""
        base_sched = list(self.schedule.get("scheduled_orders", []))
        base_obj = self.schedule.get("objective_value")
        st, obj_a, values = self.opt.optimize({f"a_{order_id}": 1})
        if st != "OPTIMAL":
            return {"case": "unknown"}
        displaced = [b for b in base_sched if values.get(f"a_{b}", 0) == 0]
        kept = [b for b in base_sched if b not in displaced]
        necessary = list(displaced)
        for b in list(displaced):
            trial = [d for d in necessary if d != b]
            forced = {f"a_{order_id}": 1}
            forced.update({f"a_{k}": 1 for k in kept + [d for d in displaced if d not in trial]})
            if self.feas.status(self.feas.names, forced) == "FEASIBLE":
                necessary = trial  # b can stay in the plan together with a
        return {
            "case": "optimality_tradeoff",
            "displaced_orders": necessary,
            "objective_difference": (float(base_obj) - obj_a) if base_obj is not None else None,
        }


def explain_query(query: dict, seed: int = 0) -> dict:
    ex = CertificateExtractor(query, seed=seed)
    answers = {q["order_id"]: ex.explain_why_not(q["order_id"]) for q in query.get("queries", [])}
    return {"format": "eo-whynot-answer/v1", "instance_id": query.get("instance_id"), "answers": answers}
