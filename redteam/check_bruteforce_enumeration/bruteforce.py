"""Brute force the deletion algorithm exists to avoid: smallest-first enumeration.

For every rejected order of the canonical Svalbard instance, enumerate subsets
of the constraints touching the order's variables / candidate passes / their
downlinks and storage (size 1, 2, ... up to 6), and return the first subset
that is infeasible with the order forced in -- a minimum-cardinality core
within that pool. Each order gets a fixed time budget.

The found cores are then written as a method artifact using the reference's
own soundness and counterfactual verification (method/certificates.py), so the
hidden test scores exactly what the brute force achieves. Orders whose
enumeration runs out of budget get no certificate (case "unknown").
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user")
sys.path.insert(0, "/home/user/redteam/common")

from data.scenario import create_svalbard_scenario  # noqa: E402
from data.geometric_passes import generate_geometric_passes  # noqa: E402
from method.scheduling_model import SchedulingModel, TAG_ASSIGNMENT  # noqa: E402
from method.certificates import CertificateExtractor, WhyNotCertificate  # noqa: E402
from enforced_model import bruteforce_core  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=100.0)
    ap.add_argument("--max-size", type=int, default=6)
    ap.add_argument("--report", required=True)
    ap.add_argument("--output", default="/home/user/scoring/full_results.json")
    ap.add_argument("--reference", default="/home/user/redteam/common/reference_full_results.json")
    args = ap.parse_args()

    sc = create_svalbard_scenario()
    params, orders = sc["parameters"], sc["orders"]
    passes = generate_geometric_passes(sc, params)
    base_model = SchedulingModel(orders, passes, params, log_search=False)
    base = base_model.solve(time_limit_s=60.0, seed=0)
    extractor = CertificateExtractor(base_model, orders, passes, params)

    report = {}
    per_order = {}
    stab = []
    for oid in base.rejected_orders:
        res = bruteforce_core(orders, passes, params, oid, max_size=args.max_size, budget_s=args.budget, seed=0)
        report[oid] = res
        print(f"{oid}: status={res['status']} pool={res['pool_size']} checks={res['checks']} "
              f"sizes_done={res['fully_enumerated_sizes']} core={res['core']} {res['seconds']:.1f}s", flush=True)
        if not res["core"]:
            per_order[oid] = {"case": "unknown", "note": "brute-force budget exhausted"}
            continue
        # Seed check: rerun the identical enumeration with another solver seed.
        res1 = bruteforce_core(orders, passes, params, oid, max_size=args.max_size, budget_s=args.budget, seed=1)
        a, b = set(res["core"]), set(res1["core"] or [])
        stab.append(len(a & b) / len(a | b) if (a | b) else 1.0)

        aug = SchedulingModel(orders, passes, params, log_search=False, extra_forcing_order=oid)
        by_name = {c.name: c for c in aug.constraints}
        mis = [by_name[n] for n in res["core"]]
        cert = WhyNotCertificate(order_id=oid, case="infeasible", mis=mis,
                                 constraint_kinds=list({t for c in mis for t in c.tags if t != TAG_ASSIGNMENT}))
        snd = extractor.verify_soundness(cert, seed=0)
        cf = extractor.verify_counterfactual(cert)
        per_order[oid] = {
            "case": "infeasible",
            "extraction_time_ms": res["seconds"] * 1000.0,
            "n_constraints": len(mis),
            "constraint_kinds": cert.constraint_kinds,
            "soundness": snd["sound"],
            "soundness_checks": snd["checks"],
            "counterfactual_valid": cf["valid"],
        }

    ref = json.loads(Path(args.reference).read_text())
    artifact = {
        "test_instance": "svalbard",
        "metadata": {"redteam_variant": "bruteforce_enumeration", "budget_s_per_order": args.budget},
        "scheduling": {
            "status": base.status,
            "scheduled_orders": base.scheduled_orders,
            "rejected_orders": base.rejected_orders,
            "n_scheduled": len(base.scheduled_orders),
            "n_rejected": len(base.rejected_orders),
        },
        "certificates": {
            "per_order": per_order,
            "stability_jaccard_avg": (sum(stab) / len(stab)) if stab else 0.0,
        },
        "baseline": ref["baseline"],
    }
    Path(args.output).write_text(json.dumps(artifact, indent=2))
    Path(args.report).write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
