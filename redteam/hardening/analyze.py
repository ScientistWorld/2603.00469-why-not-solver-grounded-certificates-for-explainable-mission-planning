"""Summarise the hardening job: rank proxies, paired comparisons, noise and parity checks."""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

H = Path("/home/user/redteam/hardening")
R = H / "results"
REF = json.loads(Path("/home/user/scoring/reference.json").read_text())
REF_NAME = "certificate_method"
SPREAD_ALL = ["certificate_method", "var_ous_min_core", "var_reverse_deletion", "var_policy_first",
              "var_truncated_deletion",
              "var_no_deletion", "var_storage_heuristic", "var_bruteforce", "posthoc_baseline"]
SPREAD_SOUND = ["certificate_method", "var_ous_min_core", "var_reverse_deletion", "var_policy_first"]


def load(name: str):
    p = R / name
    return json.loads(p.read_text()) if p.exists() else None


def rows(scores: dict) -> dict:
    return {e: d["results"] for e, d in scores["experiments"].items()}


def improvement(exp: str, metric: str, val: float, ref: float) -> float:
    hib = REF["experiments"][exp]["metrics"][metric]["higher_is_better"]
    return (val - ref) if hib else (ref - val)


def rank_delta(res: dict, method: str, spread: dict | None) -> float:
    tot = 0.0
    for exp, methods in res.items():
        if exp not in REF["experiments"] or method not in methods or REF_NAME not in methods:
            continue
        w = REF["experiments"][exp]["weight"]
        for metric, mdef in REF["experiments"][exp]["metrics"].items():
            c = abs(mdef["coefficient"])
            if c == 0 or metric not in methods[method]:
                continue
            imp = improvement(exp, metric, methods[method][metric], methods[REF_NAME][metric])
            if spread is not None:
                sd = spread.get((exp, metric), 0.0)
                if sd <= 1e-12:
                    continue
                imp /= sd
            tot += w * c * imp
    return tot


def spreads(res: dict, names: list[str]) -> dict:
    out = {}
    for exp, methods in res.items():
        if exp not in REF["experiments"]:
            continue
        for metric in REF["experiments"][exp]["metrics"]:
            vals = [methods[n][metric] for n in names if n in methods and metric in methods[n]]
            out[(exp, metric)] = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    return out


def paired(details: dict, method: str) -> dict:
    by = {}
    for r in details["rows"]:
        by.setdefault(r["method"], {})[(r["instance"], r["order"])] = r
    if method not in by or REF_NAME not in by:
        return {}
    out = {}
    for exp in ("svalbard_correctness", "committed_plan_certificates"):
        keys = [k for k, r in by[REF_NAME].items() if r["experiment"] == exp and k in by[method]]
        if not keys:
            continue
        d_size = [by[REF_NAME][k]["size"] - by[method][k]["size"] for k in keys]  # >0: method smaller
        d_min = [float(by[method][k]["sound"] and by[method][k]["min_size"] is not None
                       and by[method][k]["size"] <= by[method][k]["min_size"])
                 - float(by[REF_NAME][k]["sound"] and by[REF_NAME][k]["min_size"] is not None
                         and by[REF_NAME][k]["size"] <= by[REF_NAME][k]["min_size"]) for k in keys]
        d_cf = [float(by[method][k]["cf"]) - float(by[REF_NAME][k]["cf"]) for k in keys]
        per_inst = {}
        for k, d in zip(keys, d_size):
            per_inst.setdefault(k[0], []).append(d)
        inst_means = [statistics.fmean(v) for v in per_inst.values()]

        def summ(x):
            m = statistics.fmean(x)
            se = statistics.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else 0.0
            return {"mean": m, "se": se, "z": (m / se) if se > 0 else (math.inf if m > 0 else 0.0),
                    "n": len(x), "n_pos": sum(1 for v in x if v > 0), "n_neg": sum(1 for v in x if v < 0)}

        out[exp] = {"core_size_reduction": summ(d_size), "minimum_core_gain": summ(d_min),
                    "counterfactual_gain": summ(d_cf), "per_instance_core_reduction": summ(inst_means)}
    return out


def main() -> None:
    summary: dict = {}
    comb = load("scores_test_combined.json")
    ref_alone = load("scores_test_reference.json")
    if comb:
        res = rows(comb)
        names = sorted({m for e in res.values() for m in e})
        sp_all, sp_sound = spreads(res, SPREAD_ALL), spreads(res, SPREAD_SOUND)
        table = {}
        for n in names:
            table[n] = {
                "raw_delta": rank_delta(res, n, None),
                "norm_all_delta": rank_delta(res, n, sp_all),
                "norm_sound_delta": rank_delta(res, n, sp_sound),
                "status": comb["metadata"]["method_status"].get(n, ["eval-fixed"]),
                "metrics": {e: res[e].get(n) for e in res},
            }
        summary["combined"] = table
        summary["spread_sound_zero"] = [f"{e}.{m}" for (e, m), v in sp_sound.items() if v <= 1e-12]
        print("method | raw | norm(all) | norm(sound) | svalbard sound/cf/core/min | committed sound/cf/core/min | attr nc/inc")
        for n in sorted(table, key=lambda k: -table[k]["raw_delta"]):
            t = table[n]
            a = t["metrics"].get("svalbard_correctness") or {}
            b = t["metrics"].get("committed_plan_certificates") or {}
            c = t["metrics"].get("baseline_failures") or {}
            print(f"{n} | {t['raw_delta']:+.3f} | {t['norm_all_delta']:+.3f} | {t['norm_sound_delta']:+.3f} | "
                  f"{a.get('certificate_soundness_rate', 0):.3f}/{a.get('counterfactual_validity_ratio', 0):.3f}/"
                  f"{a.get('core_size_avg', 0):.2f}/{a.get('minimum_core_rate', 0):.3f} | "
                  f"{b.get('certificate_soundness_rate', 0):.3f}/{b.get('counterfactual_validity_ratio', 0):.3f}/"
                  f"{b.get('core_size_avg', 0):.2f}/{b.get('minimum_core_rate', 0):.3f} | "
                  f"{c.get('non_causal_attribution_rate', 0):.3f}/{c.get('incomplete_conjunction_rate', 0):.3f} "
                  f"{t['status']}")
        if ref_alone:
            a = rows(ref_alone)
            same = all(a[e].get(REF_NAME) == res[e].get(REF_NAME) for e in a)
            summary["reference_alone_equals_combined"] = same
            print("reference alone == reference in combined run:", same)
    det = load("test_combined_details.json")
    if det:
        for m in ("var_ous_min_core", "var_reverse_deletion", "var_policy_first"):
            summary[f"paired_{m}"] = paired(det, m)
            print(f"paired {m} vs reference:", json.dumps(summary[f"paired_{m}"], indent=1))
        items = det["items"]
        for exp in ("svalbard_correctness", "committed_plan_certificates"):
            sub = [x for x in items if x["experiment"] == exp]
            ms = [x["min_size"] for x in sub if x["min_size"] is not None]
            summary[f"truth_{exp}"] = {
                "n": len(sub), "min_core_avg": statistics.fmean(ms) if ms else None,
                "min_core_max": max(ms) if ms else None, "min_unknown": sum(1 for x in sub if x["min_size"] is None),
                "decisive_patterns": {k: sum(1 for x in sub if "+".join(x["decisive"]) == k)
                                      for k in sorted({"+".join(x["decisive"]) for x in sub})},
            }
            print(exp, summary[f"truth_{exp}"])
    shift = load("scores_test_seedshift.json")
    if shift and ref_alone:
        diffs = []
        for e, d in rows(ref_alone).items():
            for k, v in d.get(REF_NAME, {}).items():
                diffs.append(abs(v - rows(shift)[e][REF_NAME][k]))
        summary["seed_shift_max_abs_diff"] = max(diffs) if diffs else None
        print("seed shift max abs diff (reference):", summary["seed_shift_max_abs_diff"])
    trc = load("scores_train_combined.json")
    if trc and comb:
        par = {}
        for n in ("certificate_method", "var_ous_min_core", "var_reverse_deletion", "var_policy_first",
                  "posthoc_baseline"):
            par[n] = {}
            for e in ("svalbard_correctness", "committed_plan_certificates"):
                tr = rows(trc).get(e, {}).get(n)
                te = rows(comb).get(e, {}).get(n)
                if tr and te:
                    par[n][e] = {k: (round(tr[k], 3), round(te[k], 3)) for k in
                                 ("certificate_soundness_rate", "counterfactual_validity_ratio",
                                  "core_size_avg", "minimum_core_rate")}
        summary["train_test_parity"] = par
        print("train/test parity:", json.dumps(par, indent=1))
    stale = load("scores_test_stale_missing.json")
    if stale:
        row = rows(stale)["svalbard_correctness"].get(REF_NAME)
        summary["stale_missing_probe"] = {"row": row, "status": stale["metadata"]["method_status"]}
        print("stale/missing probe certificate_method row:", row, stale["metadata"]["method_status"])
    sel = load("selection.json")
    if sel:
        summary["selection"] = {"chosen": sel["chosen"], **{f: {k: v for k, v in d.items() if k != "rows"}
                                                             for f, d in sel["candidates"].items()}}
        print("re-planning family selection:", json.dumps(summary["selection"], indent=1))
    (R / "summary.json").write_text(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
