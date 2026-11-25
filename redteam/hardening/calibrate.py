"""Select the re-planning instance family on calibration seeds (analysis/setup step).

Rule, fixed before looking at any test instance: among the candidate re-planning
settings, take the one with the most orders per instance where the reference
deletion certificate is larger than the exact minimum core (the room a better
extractor has); ties go to the setting with more infeasible orders per instance.
Calibration seeds (900001-900008) are disjoint from every train/test seed.
The chosen family name is written into eval/train/instances.json and
eval/test/instances.json (same seeds, only the family field changes).
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user")
sys.path.insert(0, "/home/user/eval/test")

import problem as P  # noqa: E402
from method.certificates import CertificateExtractor  # noqa: E402

R = Path("/home/user/redteam/hardening/results")
CANDIDATES = ["frozen", "frozen14", "committed34"]
SEEDS = list(range(900001, 900009))
PAPER_FAMILIES = ("canonical", "svalbard")


def run_family(family: str, budget_s: float) -> dict:
    rows, t0, n_inst = [], time.time(), 0
    for seed in SEEDS:
        if time.time() - t0 > budget_s:
            break
        n_inst += 1
        inst = P.make_instance({"id": f"cal_{family}_{seed}", "family": family, "seed": seed})
        model = P.build_model(inst)
        sched = P.solve_schedule(model)
        q = json.loads(json.dumps(P.query_document(inst, model, sched, sched["rejected_orders"])))
        ex = CertificateExtractor(q, seed=0)
        oracle = P.Oracle(model)
        for o in sched["rejected_orders"]:
            if P.is_infeasible(oracle, o) != "INFEASIBLE":
                continue
            ans = ex.explain_why_not(o)
            mc = P.minimum_core(model, o)
            rows.append({"seed": seed, "order": o, "deletion": len(ans["constraints"]), "minimum": mc.get("size")})
    known = [r for r in rows if r["minimum"] is not None]
    gaps = [r["deletion"] - r["minimum"] for r in known]
    return {
        "instances": n_inst,
        "infeasible_orders": len(rows),
        "infeasible_per_instance": len(rows) / max(n_inst, 1),
        "gap_orders": sum(1 for g in gaps if g > 0),
        "gap_orders_per_instance": sum(1 for g in gaps if g > 0) / max(n_inst, 1),
        "gap_avg": statistics.fmean(gaps) if gaps else 0.0,
        "deletion_avg": statistics.fmean(r["deletion"] for r in rows) if rows else None,
        "minimum_avg": statistics.fmean(r["minimum"] for r in known) if known else None,
        "min_unknown": len(rows) - len(known),
        "seconds": round(time.time() - t0, 1),
        "rows": rows,
    }


def main() -> None:
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 600.0
    res = {}
    for fam in CANDIDATES:
        res[fam] = run_family(fam, budget)
        print(fam, {k: v for k, v in res[fam].items() if k != "rows"}, flush=True)
    chosen = max(CANDIDATES, key=lambda f: (res[f]["gap_orders_per_instance"], res[f]["infeasible_per_instance"]))
    print("chosen re-planning family:", chosen, flush=True)
    for sl in ("train", "test"):
        p = Path(f"/home/user/eval/{sl}/instances.json")
        cfg = json.loads(p.read_text())
        for spec in cfg["instances"]:
            if spec["family"] not in PAPER_FAMILIES:
                spec["family"] = chosen
        p.write_text(json.dumps(cfg, indent=1) + "\n")
    (R / "selection.json").write_text(json.dumps({"rule": __doc__, "chosen": chosen, "candidates": res}, indent=1))


if __name__ == "__main__":
    main()
