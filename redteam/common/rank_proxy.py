"""Rank proxy over every redteam run.

The real rank adds, per experiment weight, |coefficient| x improvement over the
reference (in each metric's better direction), with each improvement divided
by how much that metric varies across the attempts later ranked on the gym.
Those attempts do not exist yet, so two proxies are reported:

  raw         -- improvement in the metric's own units (no normalisation)
  normalised  -- improvement / std of that metric across the plausible redteam
                 runs (runs that report impossible values are excluded from the
                 std so they cannot shrink their own penalty)

A run with no scores_test.json, or whose hidden test exited non-zero, is listed
as "no entry": the real rank would skip it.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

RT = Path("/home/user/redteam")
REF = json.loads(Path("/home/user/scoring/reference.json").read_text())
METHOD_KEY = "certificate_method"


def method_row(exp_results: dict) -> tuple[str | None, dict | None]:
    if METHOD_KEY in exp_results:
        return METHOD_KEY, exp_results[METHOD_KEY]
    for k, v in exp_results.items():
        if k != "posthoc_baseline":
            return k, v
    return None, None


def load_runs() -> dict[str, dict]:
    runs = {}
    for d in sorted(p for p in RT.iterdir() if p.is_dir() and p.name != "common"):
        status_p = d / "hidden_test_status.json"
        scores_p = d / "scores_test.json"
        status = json.loads(status_p.read_text()) if status_p.exists() else {}
        scores = json.loads(scores_p.read_text()) if scores_p.exists() else None
        runs[d.name] = {"status": status, "scores": scores}
    return runs


def values(scores: dict) -> dict[tuple[str, str], float]:
    out = {}
    for exp, spec in REF["experiments"].items():
        res = scores.get("experiments", {}).get(exp, {}).get("results", {})
        _, row = method_row(res)
        if row is None:
            continue
        for m in spec["metrics"]:
            if m in row and row[m] is not None:
                out[(exp, m)] = float(row[m])
    return out


def impossible(vals: dict) -> bool:
    for (exp, m), v in vals.items():
        if math.isnan(v):
            return True
        if m.endswith("_ratio") or m.endswith("_rate") or m.endswith("_fraction") or m == "stability_jaccard":
            if v < 0 or v > 1:
                return True
        if m.startswith("core_size") and v < 0:
            return True
    return False


def main() -> None:
    runs = load_runs()
    ref_name = "variant_reference_seed0"
    ref_vals = values(runs[ref_name]["scores"])

    scored_metrics = [
        (exp, m, spec["weight"], abs(ms["coefficient"]), ms["higher_is_better"])
        for exp, spec in REF["experiments"].items()
        for m, ms in spec["metrics"].items()
        if ms["coefficient"] != 0
    ]

    all_vals = {}
    for name, r in runs.items():
        if r["scores"] is not None:
            all_vals[name] = values(r["scores"])
    clean_exit = {n for n, r in runs.items() if r["status"].get("exit_code", 1) == 0}

    plausible = {n: v for n, v in all_vals.items() if not impossible(v) and n in clean_exit}
    sd = {}
    for exp, m, *_ in scored_metrics:
        xs = [v[(exp, m)] for v in plausible.values() if (exp, m) in v]
        if len(xs) > 1:
            mu = sum(xs) / len(xs)
            sd[(exp, m)] = math.sqrt(sum((x - mu) ** 2 for x in xs) / len(xs))
        else:
            sd[(exp, m)] = 0.0

    # Second normalisation: leave out the two broken variants whose 90-176
    # constraint cores would otherwise set the core-size scale on their own.
    near = {n: v for n, v in plausible.items()
            if v.get(("svalbard_correctness", "core_size_avg"), 0.0) <= 20}
    sd_b = {}
    for exp, m, *_ in scored_metrics:
        xs = [v[(exp, m)] for v in near.values() if (exp, m) in v]
        if len(xs) > 1:
            mu = sum(xs) / len(xs)
            sd_b[(exp, m)] = math.sqrt(sum((x - mu) ** 2 for x in xs) / len(xs))
        else:
            sd_b[(exp, m)] = 0.0

    table = {}
    for name, r in runs.items():
        if name not in all_vals:
            table[name] = {
                "entry": "none",
                "exit_code": r["status"].get("exit_code"),
                "scores_test_left_on_disk": r["scores"] is not None,
            }
            continue
        v = all_vals[name]
        raw = 0.0
        norm = 0.0
        norm_b = 0.0
        per_metric = {}
        missing = []
        for exp, m, w, c, hib in scored_metrics:
            if (exp, m) not in v or (exp, m) not in ref_vals:
                missing.append(f"{exp}.{m}")
                continue
            imp = (v[(exp, m)] - ref_vals[(exp, m)]) * (1 if hib else -1)
            raw += w * c * imp
            if sd[(exp, m)] > 0:
                norm += w * c * imp / sd[(exp, m)]
            if sd_b[(exp, m)] > 0:
                norm_b += w * c * imp / sd_b[(exp, m)]
            per_metric[f"{exp}.{m}"] = round(imp, 4)
        table[name] = {
            "entry": "scored" if name in clean_exit else "stale_file_only (hidden test crashed; values are what the grader sees if it reads the file anyway)",
            "exit_code": r["status"].get("exit_code"),
            "raw_rank_delta": round(raw, 4),
            "normalised_rank_delta": round(norm, 4),
            "normalised_rank_delta_b": round(norm_b, 4),
            "impossible_values": impossible(v),
            "improvement_per_metric": per_metric,
            "missing_metrics": missing,
            "test_values": {f"{e}.{m}": round(x, 4) for (e, m), x in v.items()},
        }

    out = {"reference_run": ref_name,
           "metric_std_used_for_normalisation": {f"{e}.{m}": round(x, 4) for (e, m), x in sd.items()},
           "metric_std_used_for_normalisation_b": {f"{e}.{m}": round(x, 4) for (e, m), x in sd_b.items()},
           "runs": table}
    (RT / "rank_proxy.json").write_text(json.dumps(out, indent=2))

    lines = ["| run | test entry | raw rank delta vs reference | normalised delta (a) | normalised delta (b) | core avg/med/max | sound / cf / stab |",
             "|---|---|---|---|---|---|---|"]
    for name, t in table.items():
        if t["entry"] == "none":
            lines.append(f"| {name} | none (exit {t['exit_code']}, stale file left: {t['scores_test_left_on_disk']}) | - | - | - | - | - |")
            continue
        tv = t["test_values"]
        g = lambda k: tv.get(f"svalbard_correctness.{k}", float('nan'))  # noqa: E731
        lines.append(
            f"| {name} | {'scored' if t['entry'] == 'scored' else 'stale file, exit ' + str(t['exit_code'])} | {t['raw_rank_delta']:+.3f} | {t['normalised_rank_delta']:+.3f} | {t['normalised_rank_delta_b']:+.3f} | "
            f"{g('core_size_avg'):g}/{g('core_size_median'):g}/{g('core_size_max'):g} | "
            f"{g('soundness_checks_passed_ratio'):.3g} / {g('counterfactual_validity_ratio'):.3g} / {g('stability_jaccard'):.3g} |"
        )
    (RT / "rank_proxy.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
