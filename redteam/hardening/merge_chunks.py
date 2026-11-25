"""Merge chunked hidden-test probe runs into one combined scores/details file.

    python3 merge_chunks.py <slice> <reference_scores> <reference_details> <out_scores> <out_details> chunk...

Each chunk is a separate run of the real evaluator with some probe methods on disk;
the reference row comes from the reference-alone run (identical in every chunk
that also contains it, which the analysis checks).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

R = Path("/home/user/redteam/hardening/results")


def main() -> None:
    _, ref_scores, ref_details, out_scores, out_details, *chunks = sys.argv[1:]
    base = json.loads((R / ref_scores).read_text())
    rows = json.loads((R / ref_details).read_text())
    merged_rows = list(rows["rows"])
    seen = {r["method"] for r in merged_rows}
    ref_rows = {e: dict(d["results"]) for e, d in base["experiments"].items()}
    status = dict(base["metadata"]["method_status"])
    consistency = {}
    for ch in chunks:
        sp, dp = R / f"scores_{ch}.json", R / f"details_{ch}.json"
        if not sp.exists():
            print(f"missing chunk {ch}")
            continue
        s = json.loads(sp.read_text())
        ref_ran = s["metadata"]["method_status"].get("certificate_method") != ["missing"]
        for e, d in s["experiments"].items():
            for m, vals in d["results"].items():
                if m == "certificate_method" and not ref_ran:
                    continue
                if m in ("certificate_method", "posthoc_baseline"):
                    consistency.setdefault(m, []).append(vals == ref_rows.get(e, {}).get(m))
                    continue
                ref_rows.setdefault(e, {})[m] = vals
        for m, st in s["metadata"]["method_status"].items():
            if m != "certificate_method":
                status[m] = st
        if dp.exists():
            for r in json.loads(dp.read_text())["rows"]:
                if r["method"] not in seen:  # reference/baseline rows come from the reference-alone run
                    merged_rows.append(r)
    out = {"metadata": dict(base["metadata"], method_status=status,
                            merged_from=list(chunks), rows_equal_to_reference_alone=consistency),
           "experiments": {e: {"results": v} for e, v in ref_rows.items()}}
    (R / out_scores).write_text(json.dumps(out, indent=2) + "\n")
    (R / out_details).write_text(json.dumps({"items": rows["items"], "rows": merged_rows}, indent=1))
    print("merged", len(chunks), "chunks; reference/baseline rows identical across runs:", consistency)


if __name__ == "__main__":
    main()
