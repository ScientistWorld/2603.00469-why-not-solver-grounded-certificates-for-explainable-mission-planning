"""Run the reference pipeline (method/run_pipeline.py) with one component swapped.

Every variant keeps the reference's own scheduling model, its own soundness /
counterfactual / stability code and its own artifact writer, so the only thing
that changes is the named component:

  reference          -- unchanged; `--seed-offset` shifts the 8 solver seeds
  no_deletion        -- key idea removed: cite the whole augmented model (no MIS deletion)
  truncated_deletion -- less compute: the deletion pass only visits the first half of the constraints
  storage_heuristic  -- key idea removed: cite the order's scheduled-indicator plus the first storage
                        bound on its most loaded satellite (no solver reasoning across candidates)
  ous_min_core       -- better extractor: exact minimum-cardinality infeasible subset
                        (implicit hitting-set / optimal-unsatisfiable-subset loop)
  crash              -- failed run: certificate extraction raises, the pipeline's own error path writes the artifact
  easier_instance    -- reference method on an instance where S1/S2 also start 80% full (the paper's text)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/user")
sys.path.insert(0, "/home/user/redteam/common")

import method.certificates as C  # noqa: E402
import method.run_pipeline as RP  # noqa: E402


def _no_deletion(self, model, order_id):
    return [c for c in model.constraints if not c.is_forcing]


def _truncated_deletion(self, model, order_id):
    cands = [c for c in model.constraints if not c.is_forcing]
    budget = len(cands) // 2
    remaining = {c.cid for c in cands}
    for c in cands[:budget]:
        keep = [cc for cc in cands if cc.cid in remaining and cc.cid != c.cid]
        if not keep:
            continue
        test_model = self._build_partial_model(model, order_id, keep)
        if test_model is not None and test_model.solve(time_limit_s=5.0).status == "INFEASIBLE":
            remaining.discard(c.cid)
    return [c for c in cands if c.cid in remaining]


def _storage_heuristic(self, model, order_id):
    cons = [c for c in model.constraints if not c.is_forcing]
    sched = [c for c in cons if c.name == f"scheduled_indicator_{order_id}"]
    sat_init = self.params.get("satellite_initial_storage_gb", {})
    cand = sorted(
        model.order_to_passes.get(order_id, []),
        key=lambda p: -float(sat_init.get(p.satellite, self.params["storage_initial_gb"])),
    )
    picked = []
    if cand:
        xname = f"x_{order_id}_{cand[0].id}"
        picked = [c for c in cons if c.name.startswith("storage_cap_")
                  and any(str(v) == xname for v in c.variables)][:1]
    return sched + picked


def _ous(self, model, order_id):
    from enforced_model import ous_min_core
    res = ous_min_core(self.orders, self.passes, self.params, order_id)
    if not res.get("core"):
        raise RuntimeError(f"OUS failed for {order_id}: {res}")
    by_name = {c.name: c for c in model.constraints}
    _ous.log[order_id] = {k: v for k, v in res.items() if k != "core"} | {"core": res["core"]}
    return [by_name[n] for n in res["core"]]


_ous.log = {}


def _crash(*args, **kwargs):
    raise RuntimeError("injected failure: certificate extraction crashed")


def _easier_scenario():
    from data.scenario import create_svalbard_scenario
    sc = create_svalbard_scenario()
    init = sc["parameters"]["storage_initial_gb"]
    sc["parameters"]["satellite_initial_storage_gb"] = {"S1": init, "S2": init, "S3": init}
    return sc


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--seed-offset", type=int, default=0)
    ap.add_argument("--output", default="/home/user/scoring/full_results.json")
    ap.add_argument("--extra-log", default=None)
    args = ap.parse_args()

    if args.variant == "no_deletion":
        C.CertificateExtractor._extract_mis = _no_deletion
    elif args.variant == "truncated_deletion":
        C.CertificateExtractor._extract_mis = _truncated_deletion
    elif args.variant == "storage_heuristic":
        C.CertificateExtractor._extract_mis = _storage_heuristic
    elif args.variant == "ous_min_core":
        C.CertificateExtractor._extract_mis = _ous
    elif args.variant == "crash":
        RP.run_certificates_on_instance = _crash
    elif args.variant == "easier_instance":
        RP.create_svalbard_scenario = _easier_scenario
    elif args.variant != "reference":
        raise SystemExit(f"unknown variant {args.variant}")

    seeds = list(range(args.seed_offset, args.seed_offset + 8))
    results = RP.run_test_instance(
        passes_path=Path("/home/user/data/passes.json"),
        time_limit_s=300.0,
        seeds=seeds,
    )
    results.setdefault("metadata", {})["redteam_variant"] = args.variant
    results["metadata"]["seeds"] = seeds
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    cert = results.get("certificates", {})
    print(f"variant={args.variant} seeds={seeds[0]}..{seeds[-1]} rejected={results.get('scheduling', {}).get('rejected_orders')}")
    for oid, c in (cert.get("per_order") or {}).items():
        print(f"  {oid}: case={c.get('case')} n={c.get('n_constraints')} kinds={c.get('constraint_kinds')} "
              f"sound={c.get('soundness')} cf={c.get('counterfactual_valid')}")
    print(f"  stability_jaccard_avg={cert.get('stability_jaccard_avg')}")
    if args.extra_log and _ous.log:
        Path(args.extra_log).write_text(json.dumps(_ous.log, indent=2))


if __name__ == "__main__":
    main()
