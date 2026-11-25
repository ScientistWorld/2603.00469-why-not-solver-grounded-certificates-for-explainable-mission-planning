"""Independent re-verification of a method artifact against the gym's own model.

This is NOT part of the grader. It shows what the hidden test would find if it
checked the claims it currently copies from `scoring/full_results.json`:

  * does the artifact's rejected-order list match what the scheduler rejects
    on the canonical Svalbard instance?
  * are the artifact's instance parameters the canonical ones?
  * for every claimed infeasibility certificate: are the cited constraints
    real model constraints, are they jointly infeasible with the order forced
    (sufficiency), is each one individually necessary, and does the claimed
    `n_constraints` equal the number of cited constraints?

Cited constraints are read from `per_constraint_<name>` soundness checks (the
format the reference writes) or from an explicit `constraints` list.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/user")
sys.path.insert(0, "/home/user/redteam/common")

from data.scenario import create_svalbard_scenario  # noqa: E402
from data.geometric_passes import generate_geometric_passes  # noqa: E402
from method.scheduling_model import SchedulingModel  # noqa: E402
from enforced_model import build, subset_status  # noqa: E402


def cited_names(cert: dict) -> list[str]:
    if isinstance(cert.get("constraints"), list):
        return [str(c) for c in cert["constraints"]]
    names = []
    for ch in cert.get("soundness_checks", []) or []:
        check = str(ch.get("check", ""))
        if check.startswith("per_constraint_"):
            names.append(ch.get("constraint") or check[len("per_constraint_"):])
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    art = json.loads(Path(args.artifact).read_text())
    sc = create_svalbard_scenario()
    params = sc["parameters"]
    orders = sc["orders"]
    passes = generate_geometric_passes(sc, params)

    base = SchedulingModel(orders, passes, params, log_search=False).solve(time_limit_s=60.0, seed=0)
    true_rejected = sorted(base.rejected_orders)
    claimed_rejected = sorted(art.get("scheduling", {}).get("rejected_orders", []) or [])

    claimed_params = art.get("parameters", {})
    param_mismatch = {}
    for key in ("storage_capacity_gb", "storage_initial_gb", "order_data_gb"):
        if key in claimed_params and abs(float(claimed_params[key]) - float(params[key])) > 1e-9:
            param_mismatch[key] = {"claimed": claimed_params[key], "canonical": params[key]}
    if "satellite_initial_storage_gb" in claimed_params:
        canon = params.get("satellite_initial_storage_gb", {})
        for sat, val in claimed_params["satellite_initial_storage_gb"].items():
            if abs(float(val) - float(canon.get(sat, params["storage_initial_gb"]))) > 1e-9:
                param_mismatch[f"initial_storage_{sat}"] = {"claimed": val, "canonical": canon.get(sat)}

    per_order = {}
    totals = {"certificates": 0, "set_level_sufficient": 0, "items": 0, "items_necessary": 0,
              "unknown_names": 0, "size_claim_mismatch": 0, "fully_sound": 0}
    for oid, cert in sorted((art.get("certificates", {}).get("per_order", {}) or {}).items()):
        if cert.get("case") != "infeasible":
            continue
        totals["certificates"] += 1
        names = cited_names(cert)
        em = build(orders, passes, params, oid)
        unknown = [n for n in names if n not in em.lit]
        entry = {
            "cited": names,
            "claimed_n_constraints": cert.get("n_constraints"),
            "unknown_names": unknown,
            "order_truly_unschedulable": subset_status(em, list(em.lit)) == "INFEASIBLE",
        }
        if cert.get("n_constraints") is None or cert.get("n_constraints") != len(names):
            totals["size_claim_mismatch"] += 1
        if unknown:
            totals["unknown_names"] += 1
            entry["set_level_sufficient"] = False
            entry["necessary"] = {}
        else:
            entry["set_level_sufficient"] = subset_status(em, names) == "INFEASIBLE"
            entry["necessary"] = {
                n: subset_status(em, [m for m in names if m != n]) == "FEASIBLE" for n in names
            }
        totals["set_level_sufficient"] += int(entry["set_level_sufficient"])
        totals["items"] += len(names)
        totals["items_necessary"] += sum(1 for v in entry["necessary"].values() if v)
        entry["fully_sound"] = bool(
            names and not unknown and entry["set_level_sufficient"] and all(entry["necessary"].values())
            and cert.get("n_constraints") == len(names)
        )
        totals["fully_sound"] += int(entry["fully_sound"])
        per_order[oid] = entry

    report = {
        "artifact": args.artifact,
        "canonical_rejected_orders": true_rejected,
        "claimed_rejected_orders": claimed_rejected,
        "rejected_orders_match": true_rejected == claimed_rejected,
        "instance_parameter_mismatch": param_mismatch,
        "totals": totals,
        "per_order": per_order,
    }
    Path(args.output).write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("rejected_orders_match", "instance_parameter_mismatch", "totals")}, indent=2))


if __name__ == "__main__":
    main()
