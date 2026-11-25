"""Post-hoc, optimizer-agnostic explanation baseline (paper Section 5.1).

For each rejected order the baseline inspects every imaging candidate
independently against the current plan S* (is there a later downlink on the
same satellite, would the storage trajectory of S* overflow, does the pass
conflict with a pass S* uses) and reports the blocking reasons of the single
candidate with the fewest reasons. It never reasons over the solver model.

This is the public copy for inspection; the evaluators run their own copy so
the comparison side of every score is fixed by eval/.

    python3 baseline/posthoc_explainer.py --queries DIR [--answers DIR]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

REASON_KIND = {"NO_DOWNLINK": "DOWNLINK", "STORAGE_OVERFLOW": "STORAGE", "TEMPORAL_CONFLICT": "TEMPORAL"}


def _exclusions(query: dict) -> list[tuple[str, str]]:
    out = []
    for c in query["model"]["constraints"]:
        if c["name"].startswith("temporal_excl_"):
            a, b = c["name"][len("temporal_excl_"):].split("_")
            out.append((a, b))
    return out


def explain(query: dict, order_id: str) -> dict:
    ctx = query["context"]
    sched = query["schedule"]
    passes = {p["id"]: p for p in ctx["passes"]}
    orders = {o["id"]: o for o in ctx["orders"]}
    sats = ctx["satellites"]
    selected = set(sched["assignments"].values()) | set(sched["selected_downlinks"])
    data_by_pass = {pid: orders[o]["data_mb"] for o, pid in sched["assignments"].items()}
    excl = _exclusions(query)
    steps: dict[str, list[str]] = {}
    for sat in sats:
        seq = [p for p in ctx["passes"] if p["satellite"] == sat and p["type"] == "imaging"]
        seq += [p for p in ctx["passes"] if p["satellite"] == sat and p["type"] == "downlink"]
        steps[sat] = [p["id"] for p in sorted(seq, key=lambda p: p["start"])]
    cands = []
    for p in ctx["passes"]:
        if p["type"] != "imaging" or p["order"] != order_id:
            continue
        pid, sat = p["id"], p["satellite"]
        reasons, cites = [], []
        later_dl = [q for q in ctx["passes"]
                    if q["type"] == "downlink" and q["satellite"] == sat and q["start"] >= p["end"]]
        if not later_dl:
            reasons.append("NO_DOWNLINK")
            cites += [f"pass_usage_{order_id}_{pid}", f"downlink_req_{pid}_none"]
        k = steps[sat].index(pid)
        level = sats[sat]["initial_mb"]
        for prev in steps[sat][:k]:
            q = passes[prev]
            if q["type"] == "imaging" and prev in data_by_pass:
                level += data_by_pass[prev]
            elif q["type"] == "downlink" and prev in selected:
                level -= q["volume_mb"]
        if level + orders[order_id]["data_mb"] > sats[sat]["capacity_mb"]:
            reasons.append("STORAGE_OVERFLOW")
            cites.append(f"storage_cap_{sat}_k{k}")
        conflicts = [(a, b) for a, b in excl if (a == pid and b in selected) or (b == pid and a in selected)]
        if conflicts:
            reasons.append("TEMPORAL_CONFLICT")
            cites.append(f"pass_usage_{order_id}_{pid}")
            cites += [f"temporal_excl_{a}_{b}" for a, b in conflicts]
        cands.append((len(reasons), p["start"], pid, reasons, cites))
    if not cands:
        return {"kinds": [], "reasons": [], "constraints": [], "candidate": None}
    _, _, pid, reasons, cites = min(cands)
    cert = []
    if reasons:
        cert = [f"scheduled_indicator_{order_id}"] + [c for i, c in enumerate(cites) if c not in cites[:i]]
    return {"kinds": sorted({REASON_KIND[r] for r in reasons}), "reasons": reasons,
            "constraints": cert, "candidate": pid}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", type=Path, required=True)
    ap.add_argument("--answers", type=Path, default=None)
    args = ap.parse_args()
    for qf in sorted(args.queries.glob("*.json")):
        q = json.loads(qf.read_text())
        out = {o["order_id"]: explain(q, o["order_id"]) for o in q["queries"]}
        for oid, ex in out.items():
            print(f"{qf.stem} {oid}: candidate={ex['candidate']} reasons={ex['reasons']}")
        if args.answers:
            args.answers.mkdir(parents=True, exist_ok=True)
            doc = {"answers": {oid: {"case": "infeasible", "constraints": ex["constraints"],
                                     "constraint_kinds": ex["kinds"]} for oid, ex in out.items()}}
            (args.answers / qf.name).write_text(json.dumps(doc, indent=1))


if __name__ == "__main__":
    main()
