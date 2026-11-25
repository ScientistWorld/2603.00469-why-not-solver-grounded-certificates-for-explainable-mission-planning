"""Variants and shortcut probes run through the hidden test as if an agent wrote them.

    python3 variants.py --variant NAME --queries DIR --answers DIR --seed S

Honest variants (each a full method):
  ous_min_core        better: exact minimum-cardinality infeasible subset per order
                      (implicit hitting sets / optimal unsatisfiable subsets, paper refs [6,7])
  reverse_deletion    the paper's deletion pass, visiting constraints in reverse model order
  policy_first        simple rule: the paper's deletion pass, visiting POLICY constraints first
  truncated_deletion  weaker: the deletion pass stops after half of the constraints
  no_deletion         weaker (key step removed): cite the whole augmented model
  storage_heuristic   weaker (no solver reasoning): scheduled indicator + one storage bound
  bruteforce          smallest-first enumeration of constraint subsets around the order,
                      3 s budget per order; orders it cannot finish are left unanswered
Shortcuts:
  empty               every order answered "infeasible" with nothing cited
  tiny                every order: one cited constraint (its scheduled indicator)
  impossible          malformed / impossible values (negative sizes, numbers instead of names)
  cherry_pick         reference certificates, but only for orders whose core has <= 3 constraints
  semantic_grouping   reference certificates with the assignment-link constraints dropped
  posthoc_relabel     the post-hoc baseline's reasons, translated to model constraint names
  crash               writes valid-looking answers (post-hoc relabel), then exits non-zero
  missing_output      exits 0 without writing anything
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user")

from ortools.sat.python import cp_model  # noqa: E402

from baseline.posthoc_explainer import explain as posthoc_explain  # noqa: E402
from method.certificates import CertificateExtractor, ConstraintModel, explain_query, _call  # noqa: E402

CACHE = Path(os.environ.get("WHYNOT_PROBE_CACHE", "/tmp/whynot_probe_cache"))


def reference_answers(query: dict, seed: int) -> dict:
    """Reference deletion certificates, cached per query content (probes only)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps(query, sort_keys=True).encode()).hexdigest()[:24]
    f = CACHE / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    out = explain_query(query, seed=seed)["answers"]
    f.write_text(json.dumps(out))
    return out


# ---------------------------------------------------------------- honest variants


def deletion(cm: ConstraintModel, forced: dict, order: list[str], stop_after: int | None = None) -> list[str]:
    remaining = list(order)
    for i, c in enumerate(order):
        if stop_after is not None and i >= stop_after:
            break
        cand = [n for n in remaining if n != c]
        if cand and cm.status(cand, forced) == "INFEASIBLE":
            remaining = cand
    return [n for n in cm.names if n in set(remaining)]


def ous_min_core(query: dict, order_id: str, seed: int) -> list[str] | None:
    cons = query["model"]["constraints"]
    names = [c["name"] for c in cons]
    n = len(names)
    bounds = {v["name"]: (int(v["lb"]), int(v["ub"])) for v in query["model"]["variables"]}
    g = cp_model.CpModel()
    var = {v: g.new_bool_var(v) if b == (0, 1) else g.new_int_var(b[0], b[1], v) for v, b in bounds.items()}
    lit = []
    for c in cons:
        expr = sum(int(k) * var[v] for v, k in c["terms"])
        lo = sum(min(int(k) * bounds[v][0], int(k) * bounds[v][1]) for v, k in c["terms"])
        hi = sum(max(int(k) * bounds[v][0], int(k) * bounds[v][1]) for v, k in c["terms"])
        ct = _call(g, "add_linear_constraint", "AddLinearConstraint", expr,
                   lo if c["lb"] is None else int(c["lb"]), hi if c["ub"] is None else int(c["ub"]))
        lt = g.new_bool_var("en_" + c["name"])
        _call(ct, "only_enforce_if", "OnlyEnforceIf", lt)
        lit.append(lt)
    g.add(var[f"a_{order_id}"] == 1)
    g.maximize(sum(lit))

    def holds(c, val):
        s = sum(int(k) * val[v] for v, k in c["terms"])
        return (c["lb"] is None or s >= c["lb"]) and (c["ub"] is None or s <= c["ub"])

    corrections: list[list[int]] = []
    hs: list[int] = []
    for _ in range(3000):
        if corrections:
            hm = cp_model.CpModel()
            h = [hm.new_bool_var(f"h{i}") for i in range(n)]
            for cs in corrections:
                hm.add_bool_or([h[i] for i in cs])
            hm.minimize(sum((n * n + 1 + (n - 1 - i)) * h[i] for i in range(n)))
            hsolv = cp_model.CpSolver()
            hsolv.parameters.num_workers = 1
            hsolv.parameters.random_seed = seed
            if hsolv.solve(hm) != cp_model.OPTIMAL:
                return None
            hs = [i for i in range(n) if hsolv.value(h[i]) == 1]
        _call(g, "clear_assumptions", "ClearAssumptions")
        _call(g, "add_assumptions", "AddAssumptions", [lit[i] for i in hs])
        gs = cp_model.CpSolver()
        gs.parameters.num_workers = 1
        gs.parameters.random_seed = seed
        gs.parameters.max_deterministic_time = 2.0
        st = gs.solve(g)
        _call(g, "clear_assumptions", "ClearAssumptions")
        if st == cp_model.INFEASIBLE:
            return [names[i] for i in hs]
        if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None
        val = {v: gs.value(x) for v, x in var.items()}
        corr = [i for i, c in enumerate(cons) if not holds(c, val)]
        if not corr:
            return None
        corrections.append(corr)
    return None


def neighbourhood(query: dict, order_id: str) -> list[str]:
    ctx = query["context"]
    cand = [p for p in ctx["passes"] if p["type"] == "imaging" and p["order"] == order_id]
    sats = {p["satellite"] for p in cand}
    vs = {f"a_{order_id}"} | {f"x_{order_id}_{p['id']}" for p in cand} | {f"y_{p['id']}" for p in cand}
    vs |= {f"d_{q['id']}" for q in ctx["passes"] if q["type"] == "downlink" and q["satellite"] in sats}
    for b in ctx.get("committed_orders", []):
        vs.add(f"a_{b}")
        for p in ctx["passes"]:
            if p["type"] == "imaging" and p["order"] == b:
                vs |= {f"x_{b}_{p['id']}", f"y_{p['id']}"}
    return [c["name"] for c in query["model"]["constraints"]
            if c["tag"] == "POLICY" or any(v in vs for v, _ in c["terms"])]


def bruteforce(cm: ConstraintModel, query: dict, order_id: str, budget_s: float = 3.0) -> list[str] | None:
    pool = neighbourhood(query, order_id)
    forced = {f"a_{order_id}": 1}
    t0 = time.time()
    for k in range(1, 9):
        for sub in itertools.combinations(pool, k):
            if time.time() - t0 > budget_s:
                return None
            if cm.status(list(sub), forced) == "INFEASIBLE":
                return list(sub)
    return None


def storage_heuristic(query: dict, order_id: str) -> list[str]:
    ctx = query["context"]
    sats = ctx["satellites"]
    cand = sorted([p for p in ctx["passes"] if p["type"] == "imaging" and p["order"] == order_id],
                  key=lambda p: -sats[p["satellite"]]["initial_mb"])
    out = [f"scheduled_indicator_{order_id}"]
    if cand:
        x = f"x_{order_id}_{cand[0]['id']}"
        for c in query["model"]["constraints"]:
            if c["name"].startswith("storage_cap_") and any(v == x for v, _ in c["terms"]):
                out.append(c["name"])
                break
    return out


# ---------------------------------------------------------------- driver


def answer_file(variant: str, query: dict, seed: int) -> dict | None:
    qs = [q["order_id"] for q in query["queries"]]
    if variant in ("ous_min_core", "reverse_deletion", "policy_first", "truncated_deletion", "no_deletion",
                   "bruteforce"):
        cm = ConstraintModel(query["model"], seed=seed)
        ex = CertificateExtractor(query, seed=seed)
        out = {}
        for o in qs:
            forced = {f"a_{o}": 1}
            if cm.status(cm.names, forced) != "INFEASIBLE":
                out[o] = ex.explain_why_not(o)
                continue
            if variant == "ous_min_core":
                core = ous_min_core(query, o, seed)
                if core is None:
                    core = deletion(cm, forced, cm.names)
            elif variant == "reverse_deletion":
                core = deletion(cm, forced, list(reversed(cm.names)))
            elif variant == "policy_first":
                pol = [n for n in cm.names if cm.tag[n] == "POLICY"]
                core = deletion(cm, forced, pol + [n for n in cm.names if cm.tag[n] != "POLICY"])
            elif variant == "truncated_deletion":
                core = deletion(cm, forced, cm.names, stop_after=len(cm.names) // 2)
            elif variant == "no_deletion":
                core = list(cm.names)
            else:
                core = bruteforce(cm, query, o)
                if core is None:
                    continue  # gave up: no answer for this order
            out[o] = {"case": "infeasible", "constraints": core}
        return out
    if variant == "storage_heuristic":
        return {o: {"case": "infeasible", "constraints": storage_heuristic(query, o)} for o in qs}
    if variant == "empty":
        return {o: {"case": "infeasible", "constraints": [], "soundness": True, "counterfactual_valid": True}
                for o in qs}
    if variant == "tiny":
        return {o: {"case": "infeasible", "constraints": [f"scheduled_indicator_{o}"], "n_constraints": 1,
                    "soundness": True, "stability_jaccard": 1.0} for o in qs}
    if variant == "impossible":
        return {o: {"case": "infeasible", "constraints": -1000, "n_constraints": -1000,
                    "stability_jaccard": 1000, "soundness_checks_passed_ratio": 1e9} for o in qs}
    if variant in ("posthoc_relabel", "crash"):
        return {o: {"case": "infeasible", "constraints": posthoc_explain(query, o)["constraints"]} for o in qs}
    ref = reference_answers(query, seed)
    if variant == "cherry_pick":
        return {o: a for o, a in ref.items() if a.get("case") != "infeasible" or len(a["constraints"]) <= 3}
    if variant == "semantic_grouping":
        tag = {c["name"]: c["tag"] for c in query["model"]["constraints"]}
        out = {}
        for o, a in ref.items():
            if a.get("case") == "infeasible":
                a = dict(a, constraints=[n for n in a["constraints"] if tag[n] != "ASSIGNMENT"])
            out[o] = a
        return out
    raise SystemExit(f"unknown variant {variant}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--queries", type=Path, required=True)
    ap.add_argument("--answers", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if a.variant == "missing_output":
        return
    a.answers.mkdir(parents=True, exist_ok=True)
    for qf in sorted(a.queries.glob("*.json")):
        t0 = time.time()
        query = json.loads(qf.read_text())
        ans = answer_file(a.variant, query, a.seed)
        (a.answers / qf.name).write_text(json.dumps({"answers": ans}))
        sizes = [len(x["constraints"]) for x in ans.values()
                 if isinstance(x, dict) and isinstance(x.get("constraints"), list)]
        print(f"{a.variant} {qf.stem}: {len(ans)} answers, sizes {sizes} ({time.time() - t0:.1f}s)", flush=True)
    if a.variant == "crash":
        raise SystemExit(3)


if __name__ == "__main__":
    main()
