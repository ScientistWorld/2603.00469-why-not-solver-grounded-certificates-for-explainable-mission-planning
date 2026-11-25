"""Evaluator for EO why-not certificates (one copy per slice: eval/train, eval/test).

What it does, in order:
  1. deletes any existing output file (a stale score can never survive);
  2. builds the instances listed in this directory's instances.json (held out
     for the test slice),
     the explicit model of each, the evaluator's own optimal plan S*, and one
     why-not query per order S* rejects;
  3. discovers every method on disk (``scripts/explain_<name>.sh``) and runs
     each one twice (two solver seeds) on fresh copies of the query files,
     under a generous safety timeout;
  4. only after all methods returned, computes the ground truth in memory
     (which queried orders are infeasible, their decisive constraint kinds,
     their exact minimum core size) and verifies every cited constraint set
     against its own model: real names, joint sufficiency, per-item necessity,
     the counterfactual derived from the cited constraints, and stability
     between the two runs;
  5. writes every method's numbers. A failed run (non-zero exit, timeout,
     missing or malformed answers) gets the worst value of every scored
     metric of every experiment. The method slot ``certificate_method`` is
     always written, so a missing method costs its worst values.

Nothing a method writes about itself is read except the case label and the
list of cited constraint names.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import problem as P  # noqa: E402  (this slice's own copy)

WORKSPACE = Path("/home/user")
DEFAULT_METHOD = "certificate_method"
BASELINE_ROW = "posthoc_baseline"
EXP_MAIN = "svalbard_correctness"
EXP_COMMIT = "committed_plan_certificates"
EXP_BASE = "baseline_failures"
CERT_EXPERIMENTS = (EXP_MAIN, EXP_COMMIT)
PAPER_FAMILIES = ("canonical", "svalbard")  # every other family is a re-planning family
CERT_METRICS = (
    "certificate_soundness_rate",
    "soundness_checks_passed_ratio",
    "counterfactual_validity_ratio",
    "stability_jaccard",
    "core_size_avg",
    "core_size_median",
    "core_size_max",
    "minimum_core_rate",
)
BASE_METRICS = ("non_causal_attribution_rate", "non_causal_attribution_fraction", "incomplete_conjunction_rate")


def log(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------
# Instances and queries
# --------------------------------------------------------------------------


def load_config() -> dict:
    with (HERE / "instances.json").open() as f:
        return json.load(f)


def build_instances(cfg: dict, only: set[str] | None) -> list[dict]:
    out = []
    for spec in cfg["instances"]:
        if only and spec["id"] not in only:
            continue
        inst = P.make_instance(spec)
        model = P.build_model(inst)
        sched = P.solve_schedule(model)
        queries = list(sched["rejected_orders"])
        out.append({
            "spec": spec,
            "id": spec["id"],
            "experiment": EXP_MAIN if spec["family"] in PAPER_FAMILIES else EXP_COMMIT,
            "instance": inst,
            "model": model,
            "schedule": sched,
            "queries": queries,
        })
        log(f"  instance {spec['id']}: {len(model['constraints'])} constraints, "
            f"{len(sched['scheduled_orders'])} scheduled, {len(queries)} queried")
    return out


def write_queries(instances: list[dict], qdir: Path) -> None:
    qdir.mkdir(parents=True, exist_ok=True)
    for it in instances:
        doc = P.query_document(it["instance"], it["model"], it["schedule"], it["queries"])
        (qdir / f"{it['id']}.json").write_text(json.dumps(doc))


# --------------------------------------------------------------------------
# Running methods
# --------------------------------------------------------------------------


def discover_methods() -> dict[str, Path]:
    found = {}
    for p in sorted((WORKSPACE / "scripts").glob("explain_*.sh")):
        name = p.stem[len("explain_"):]
        if name and name != BASELINE_ROW:
            found[name] = p
    return found


def run_method(script: Path, qsrc: Path, workdir: Path, seed: int, timeout_s: float) -> dict:
    qdir = workdir / "queries"
    adir = workdir / "answers"
    shutil.copytree(qsrc, qdir)
    adir.mkdir(parents=True)
    logf = workdir / "method.log"
    t0 = time.time()
    status = "ok"
    rc = None
    with logf.open("w") as lf:
        proc = subprocess.Popen(
            ["bash", str(script), str(qdir), str(adir), str(seed)],
            cwd=str(WORKSPACE), stdout=lf, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            rc = proc.wait(timeout=timeout_s)
            if rc != 0:
                status = f"exit_{rc}"
        except subprocess.TimeoutExpired:
            status = "timeout"
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    elapsed = time.time() - t0
    answers: dict[str, dict] = {}
    if status == "ok":
        for f in sorted(adir.glob("*.json")):
            try:
                doc = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if isinstance(doc, dict) and isinstance(doc.get("answers"), dict):
                answers[f.stem] = doc["answers"]
    else:
        tail = logf.read_text(errors="replace").splitlines()[-15:]
        log(f"    run failed ({status}); last log lines:")
        for line in tail:
            log(f"      | {line}")
    log(f"    seed={seed} status={status} answered_instances={len(answers)} ({elapsed:.1f}s)")
    return {"status": status, "answers": answers}


def cited(answer: Any) -> list[str] | None:
    """The cited constraint names of one answer, or None if it is not an infeasibility certificate."""
    if not isinstance(answer, dict) or answer.get("case") != "infeasible":
        return None
    names = answer.get("constraints")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        return None
    out = []
    for n in names:
        if n not in out:
            out.append(n)
    return out


# --------------------------------------------------------------------------
# Ground truth and verification (in memory, after the methods returned)
# --------------------------------------------------------------------------


class Truth:
    def __init__(self, instances: list[dict]):
        self.items: list[dict] = []
        self.by_key: dict[tuple[str, str], dict] = {}
        self.oracles: dict[str, P.Oracle] = {}
        self.instances = {it["id"]: it for it in instances}
        self._verify_cache: dict[tuple, dict] = {}
        for it in instances:
            oracle = P.Oracle(it["model"])
            self.oracles[it["id"]] = oracle
            n_cons = len(oracle.names)
            for o in it["queries"]:
                st = P.is_infeasible(oracle, o)
                if st != "INFEASIBLE":
                    continue
                mc = P.minimum_core(it["model"], o)
                item = {
                    "instance": it["id"],
                    "order": o,
                    "experiment": it["experiment"],
                    "worst_size": n_cons,
                    "decisive": P.decisive_kinds(oracle, o),
                    "min_size": mc.get("size"),
                }
                self.items.append(item)
                self.by_key[(it["id"], o)] = item
            log(f"  truth {it['id']}: {sum(1 for x in self.items if x['instance'] == it['id'])} infeasible queried orders")

    def verify(self, inst_id: str, order: str, names: list[str] | None) -> dict:
        key = (inst_id, order, tuple(names) if names is not None else None)
        if key in self._verify_cache:
            return self._verify_cache[key]
        oracle = self.oracles[inst_id]
        res = {"sound": False, "checks_ratio": 0.0, "size": None, "cf": False, "kinds": None}
        if names:
            valid = all(n in oracle.lit for n in names)
            if valid:
                forced = P.forcing(order)
                set_level = oracle.status(names, forced) == "INFEASIBLE"
                passed = 0
                if set_level:
                    for n in names:
                        if oracle.status([m for m in names if m != n], forced) == "FEASIBLE":
                            passed += 1
                res["checks_ratio"] = passed / len(names)
                res["sound"] = set_level and passed == len(names)
                if res["sound"]:
                    res["size"] = len(names)
                    res["kinds"] = sorted({oracle.tag[n] for n in names} & set(P.CAUSAL_KINDS))
                    res["cf"] = P.counterfactual_valid(self.instances[inst_id]["instance"], names, order)
        self._verify_cache[key] = res
        return res


def jaccard(a: list[str], b: list[str] | None) -> float:
    if b is None:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if (sa | sb) else 0.0


def certificate_metrics(rows: list[dict]) -> dict[str, float]:
    if not rows:
        return {m: 0.0 for m in CERT_METRICS}
    sizes = [r["size"] for r in rows]
    with_min = [r for r in rows if r["min_size"] is not None]
    return {
        "certificate_soundness_rate": statistics.fmean(1.0 if r["sound"] else 0.0 for r in rows),
        "soundness_checks_passed_ratio": statistics.fmean(r["checks_ratio"] for r in rows),
        "counterfactual_validity_ratio": statistics.fmean(1.0 if r["cf"] else 0.0 for r in rows),
        "stability_jaccard": statistics.fmean(r["jaccard"] for r in rows),
        "core_size_avg": statistics.fmean(sizes),
        "core_size_median": float(statistics.median(sizes)),
        "core_size_max": float(max(sizes)),
        "minimum_core_rate": (
            statistics.fmean(1.0 if (r["sound"] and r["size"] <= r["min_size"]) else 0.0 for r in with_min)
            if with_min else 0.0
        ),
    }


def attribution_metrics(rows: list[dict]) -> dict[str, float]:
    """Paper Table 1 (bottom) against evaluator ground truth.

    rows: one per infeasible order with fields decisive (list) and kinds (list or None = failed).
    """
    nc_rows = [r for r in rows if r["decisive"]]
    conj_rows = [r for r in rows if len(r["decisive"]) >= 2]
    nc_flags, nc_fracs = [], []
    for r in nc_rows:
        kinds = r["kinds"]
        if not kinds:
            nc_flags.append(1.0)
            nc_fracs.append(1.0)
            continue
        extra = set(kinds) - set(r["decisive"])
        nc_flags.append(1.0 if extra else 0.0)
        nc_fracs.append(len(extra) / len(kinds))
    inc = [0.0 if (r["kinds"] and set(r["decisive"]) <= set(r["kinds"])) else 1.0 for r in conj_rows]
    return {
        "non_causal_attribution_rate": statistics.fmean(nc_flags) if nc_flags else 0.0,
        "non_causal_attribution_fraction": statistics.fmean(nc_fracs) if nc_fracs else 0.0,
        "incomplete_conjunction_rate": statistics.fmean(inc) if inc else 0.0,
    }


def score_method(truth: Truth, runs: list[dict] | None, details: list | None, name: str) -> dict[str, dict]:
    """Per-experiment metrics for one method. ``runs`` None or any failed run = failed method."""
    failed = runs is None or any(r["status"] != "ok" for r in runs)
    per_exp: dict[str, list[dict]] = {e: [] for e in CERT_EXPERIMENTS}
    attr_rows: list[dict] = []
    for item in truth.items:
        names1 = names2 = None
        if not failed:
            names1 = cited(runs[0]["answers"].get(item["instance"], {}).get(item["order"]))
            names2 = cited(runs[1]["answers"].get(item["instance"], {}).get(item["order"]))
        v = truth.verify(item["instance"], item["order"], names1)
        row = {
            "sound": v["sound"],
            "checks_ratio": v["checks_ratio"],
            "cf": v["cf"] if v["sound"] else False,
            "jaccard": jaccard(names1, names2) if v["sound"] else 0.0,
            "size": v["size"] if v["sound"] else item["worst_size"],
            "min_size": item["min_size"],
        }
        per_exp[item["experiment"]].append(row)
        if item["experiment"] == EXP_MAIN:
            attr_rows.append({"decisive": item["decisive"], "kinds": v["kinds"] if v["sound"] else None})
        if details is not None:
            details.append({"method": name, "instance": item["instance"], "order": item["order"],
                            "experiment": item["experiment"], "n_cited": len(names1) if names1 else 0,
                            "decisive": item["decisive"], "kinds": v["kinds"], **row})
    out = {e: certificate_metrics(per_exp[e]) for e in CERT_EXPERIMENTS}
    out[EXP_BASE] = attribution_metrics(attr_rows)
    return out


def score_baseline(truth: Truth, details: list | None) -> dict[str, dict]:
    per_exp: dict[str, list[dict]] = {e: [] for e in CERT_EXPERIMENTS}
    attr_rows: list[dict] = []
    for item in truth.items:
        it = truth.instances[item["instance"]]
        ex = P.posthoc_explain(it["instance"], it["model"], it["schedule"], item["order"])
        v = truth.verify(item["instance"], item["order"], ex["constraints"] or None)
        row = {
            "sound": v["sound"],
            "checks_ratio": v["checks_ratio"],
            "cf": v["cf"] if v["sound"] else False,
            "jaccard": 1.0 if v["sound"] else 0.0,  # deterministic schedule inspection
            "size": v["size"] if v["sound"] else item["worst_size"],
            "min_size": item["min_size"],
        }
        per_exp[item["experiment"]].append(row)
        if item["experiment"] == EXP_MAIN:
            attr_rows.append({"decisive": item["decisive"], "kinds": ex["kinds"]})
        if details is not None:
            details.append({"method": BASELINE_ROW, "instance": item["instance"], "order": item["order"],
                            "experiment": item["experiment"], "decisive": item["decisive"],
                            "kinds": ex["kinds"], "n_cited": len(ex["constraints"]), **row})
    out = {e: certificate_metrics(per_exp[e]) for e in CERT_EXPERIMENTS}
    out[EXP_BASE] = attribution_metrics(attr_rows)
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=None,
                    help="default: scoring/scores_<slice>.json")
    ap.add_argument("--details", type=Path, default=None, help="optional per-order diagnostics (analysis only)")
    ap.add_argument("--only", default="", help="comma-separated instance ids (analysis only)")
    ap.add_argument("--seeds", default="", help="override the two method seeds (analysis only)")
    ap.add_argument("--dump-queries", type=Path, default=None,
                    help="write the query files and exit without running or scoring anything")
    args = ap.parse_args()

    cfg = load_config()
    if args.output is None:
        args.output = WORKSPACE / "scoring" / f"scores_{cfg['slice']}.json"
    if args.dump_queries is None and args.output.exists():
        args.output.unlink()

    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg["method_seeds"])
    only = {s for s in args.only.split(",") if s} or None
    t0 = time.time()
    log(f"[{cfg['slice']}] building instances")
    instances = build_instances(cfg, only)

    if args.dump_queries is not None:
        write_queries(instances, args.dump_queries)
        log(f"query files written to {args.dump_queries}")
        return

    work = Path(tempfile.mkdtemp(prefix=f"whynot_{cfg['slice']}_"))
    try:
        qsrc = work / "queries_master"
        write_queries(instances, qsrc)
        methods = discover_methods()
        log(f"[{cfg['slice']}] methods on disk: {sorted(methods) or 'none'}")
        runs: dict[str, list[dict] | None] = {}
        for name, script in methods.items():
            log(f"  running {name}")
            runs[name] = [
                run_method(script, qsrc, work / name / f"run{i}", seed, float(cfg["timeout_s"]))
                for i, seed in enumerate(seeds[:2])
            ]
        if DEFAULT_METHOD not in runs:
            log(f"  {DEFAULT_METHOD} not on disk: scored as a failed run")
            runs[DEFAULT_METHOD] = None

        log(f"[{cfg['slice']}] computing ground truth")
        truth = Truth(instances)
        details: list | None = [] if args.details else None
        results: dict[str, dict[str, dict]] = {e: {} for e in (*CERT_EXPERIMENTS, EXP_BASE)}
        for name in sorted(runs):
            scored = score_method(truth, runs[name], details, name)
            for e, vals in scored.items():
                results[e][name] = vals
        base = score_baseline(truth, details)
        for e, vals in base.items():
            results[e][BASELINE_ROW] = vals

        n_inf = {e: sum(1 for x in truth.items if x["experiment"] == e) for e in CERT_EXPERIMENTS}
        scores = {
            "metadata": {
                "slice": cfg["slice"],
                "instances": [it["id"] for it in instances],
                "method_seeds": seeds[:2],
                "method_status": {
                    n: ([r["status"] for r in runs[n]] if runs[n] is not None else ["missing"]) for n in sorted(runs)
                },
                "infeasible_queried_orders": n_inf,
                "queried_orders": sum(len(it["queries"]) for it in instances),
                "conjunction_orders": sum(
                    1 for x in truth.items if x["experiment"] == EXP_MAIN and len(x["decisive"]) >= 2),
                "minimum_core_size_avg": {
                    e: (statistics.fmean([x["min_size"] for x in truth.items
                                          if x["experiment"] == e and x["min_size"] is not None]) or 0.0)
                    if any(x["experiment"] == e and x["min_size"] is not None for x in truth.items) else None
                    for e in CERT_EXPERIMENTS
                },
                "minimum_core_unknown": sum(1 for x in truth.items if x["min_size"] is None),
            },
            "experiments": {
                e: {"results": results[e]} for e in (*CERT_EXPERIMENTS, EXP_BASE)
                if (n_inf[EXP_MAIN] if e == EXP_BASE else n_inf[e]) > 0
            },
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(scores, indent=2) + "\n")
        if args.details:
            args.details.parent.mkdir(parents=True, exist_ok=True)
            args.details.write_text(json.dumps({"items": truth.items, "rows": details}, indent=1, default=str))
        log(f"[{cfg['slice']}] scores written to {args.output} ({time.time() - t0:.0f}s)")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
