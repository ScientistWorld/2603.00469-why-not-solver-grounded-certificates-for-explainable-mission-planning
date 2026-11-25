"""Command-line entry point of the reference method.

    python3 method/explain.py --queries DIR --answers DIR [--seed S]

Reads every query file ``DIR/<instance>.json`` and writes ``<answers>/<instance>.json``
with one why-not answer per queried order.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from method.certificates import explain_query  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", type=Path, required=True)
    ap.add_argument("--answers", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    args.answers.mkdir(parents=True, exist_ok=True)
    for qf in sorted(args.queries.glob("*.json")):
        t0 = time.time()
        query = json.loads(qf.read_text())
        out = explain_query(query, seed=args.seed)
        (args.answers / qf.name).write_text(json.dumps(out, indent=1))
        n_inf = sum(1 for a in out["answers"].values() if a.get("case") == "infeasible")
        sizes = [len(a["constraints"]) for a in out["answers"].values() if a.get("case") == "infeasible"]
        print(f"{qf.stem}: {len(out['answers'])} queries, {n_inf} infeasible, core sizes {sizes} "
              f"({time.time() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
