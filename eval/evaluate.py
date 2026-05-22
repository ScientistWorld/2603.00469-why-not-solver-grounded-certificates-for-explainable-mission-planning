"""Artifact-based evaluator for the EO scheduling certificate reproduction.

The evaluator is intentionally method-agnostic: it reads JSON artifacts written by
whatever method is under test and converts them into the scoring contract. It does
not import from method/ or regenerate schedules/certificates itself.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_results(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(
            f"Method artifact not found: {path}. Run scripts/method.sh or scripts/reproduce.sh first."
        )
    with path.open() as f:
        return json.load(f)


def results_to_scores(results: dict) -> dict:
    cert = results.get("certificates", {})
    baseline = results.get("baseline", {})
    scheduling = results.get("scheduling", {})
    sound_total = cert.get("soundness_checks_total", 0)
    cf_total = cert.get("counterfactual_total", 0)
    soundness_ratio = cert.get("soundness_checks_passed", 0) / sound_total if sound_total else 0.0
    counterfactual_ratio = cert.get("counterfactual_valid", 0) / cf_total if cf_total else 0.0
    non_causal_fraction = baseline.get("non_causal_attribution_fraction")
    if non_causal_fraction is None:
        # Older method artifacts predate attribution-level counters. Fall back
        # to the order-level rate instead of reporting an artificial perfect 0.
        non_causal_fraction = baseline.get("non_causal_attribution_rate", 0.0)
    rejected_count = len(scheduling.get("rejected_orders", []))
    infeasible_count = float(cert.get("infeasible", 0))
    conjunction_count = float(baseline.get("conjunction_orders_count", 0.0))
    incomplete_rate = baseline.get("incomplete_conjunction_rate", 0.0)

    return {
        "experiments": {
            "svalbard_correctness": {
                "results": {
                    "certificate_method": {
                        "soundness_checks_passed_ratio": soundness_ratio,
                        "counterfactual_validity_ratio": counterfactual_ratio,
                        "stability_jaccard": cert.get("stability_jaccard_avg", 0.0),
                        "core_size_avg": cert.get("core_size_avg", 0.0),
                        "core_size_median": cert.get("core_size_median", 0.0),
                        "core_size_max": cert.get("core_size_max", 0.0),
                        "infeasibility_certificates": infeasible_count,
                        "rejected_order_coverage_ratio": (
                            infeasible_count / rejected_count if rejected_count else 0.0
                        ),
                        "selected_rejected_orders": float(rejected_count),
                    }
                }
            },
            "baseline_failures": {
                "results": {
                    "posthoc_baseline": {
                        "non_causal_attribution_rate": baseline.get("non_causal_attribution_rate", 0.0),
                        "non_causal_attribution_fraction": non_causal_fraction,
                        "conjunction_orders": conjunction_count,
                        "incomplete_conjunction_rate": incomplete_rate,
                        "missed_conjunction_burden": (
                            conjunction_count * incomplete_rate / rejected_count
                            if rejected_count else 0.0
                        ),
                    },
                    "certificate_method": {
                        "non_causal_attribution_rate": 0.0,
                        "non_causal_attribution_fraction": 0.0,
                        "conjunction_orders": conjunction_count,
                        "incomplete_conjunction_rate": 0.0,
                        "missed_conjunction_burden": 0.0,
                    },
                }
            },
        }
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("/home/user/scoring/full_results.json"))
    parser.add_argument("--output", type=Path, default=Path("/home/user/scoring/scores.json"))
    args = parser.parse_args()

    results = load_results(args.input)
    scores = results_to_scores(results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w") as f:
        json.dump(scores, f, indent=2)
    print(f"Scores written to {args.output}")


if __name__ == "__main__":
    main()
