"""Calibration (analysis only): deletion-MIS size vs exact minimum core per family setting.

Uses calibration seeds disjoint from the train/test seeds. For each setting it
builds instances with the evaluator's generator, runs the reference deletion and
the exact minimum-core search on every infeasible rejected order, and reports
how often and by how much the deletion certificate is larger than the minimum.
"""

from __future__ import annotations

import copy
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user")
sys.path.insert(0, "/home/user/eval/test")

import problem as P  # noqa: E402
from method.certificates import CertificateExtractor  # noqa: E402

OUT = Path("/home/user/redteam/hardening/results/calibration.json")
SEEDS = list(range(1, 9))
BASE = copy.deepcopy(P.FAMILY_CONFIGS)
SETTINGS = {
    "svalbard": ("svalbard", {}),
    "committed": ("committed", {}),
    "committed_more_commitments": ("committed", {"n_committed": (3, 4)}),
    "committed_tight": ("committed", {"s3_init": (0.75, 0.9), "p_midlat_station": 1.0, "n_committed": (3, 4)}),
}


def run_setting(name: str, family: str, override: dict, budget_s: float) -> dict:
    P.FAMILY_CONFIGS[family] = dict(copy.deepcopy(BASE[family]), **override)
    rows, t0 = [], time.time()
    for seed in SEEDS:
        if time.time() - t0 > budget_s:
            break
        inst = P.make_instance({"id": f"cal_{family}_{seed}", "family": family, "seed": 900000 + seed})
        model = P.build_model(inst)
        sched = P.solve_schedule(model)
        q = P.query_document(inst, model, sched, sched["rejected_orders"])
        ex = CertificateExtractor(json.loads(json.dumps(q)), seed=0)
        oracle = P.Oracle(model)
        for o in sched["rejected_orders"]:
            if P.is_infeasible(oracle, o) != "INFEASIBLE":
                continue
            ans = ex.explain_why_not(o)
            mc = P.minimum_core(model, o)
            rows.append({"seed": seed, "order": o, "deletion": len(ans["constraints"]), "minimum": mc.get("size"),
                         "iterations": mc.get("iterations"), "decisive": P.decisive_kinds(oracle, o)})
    P.FAMILY_CONFIGS[family] = copy.deepcopy(BASE[family])
    known = [r for r in rows if r["minimum"] is not None]
    gaps = [r["deletion"] - r["minimum"] for r in known]
    return {
        "instances": len({r["seed"] for r in rows}), "orders": len(rows), "min_unknown": len(rows) - len(known),
        "deletion_avg": statistics.fmean(r["deletion"] for r in rows) if rows else None,
        "minimum_avg": statistics.fmean(r["minimum"] for r in known) if known else None,
        "gap_avg": statistics.fmean(gaps) if gaps else None,
        "orders_with_gap": sum(1 for g in gaps if g > 0),
        "max_gap": max(gaps) if gaps else None,
        "seconds": round(time.time() - t0, 1),
        "rows": rows,
    }


def main() -> None:
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 300.0
    out = {}
    for name, (family, override) in SETTINGS.items():
        res = run_setting(name, family, override, budget)
        out[name] = res
        print(name, {k: v for k, v in res.items() if k != "rows"}, flush=True)
        OUT.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
