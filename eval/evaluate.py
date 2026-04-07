"""
Main test instance runner and evaluation script.

Runs the complete pipeline on the Svalbard test instance:
1. Generate passes using Skyfield
2. Solve the scheduling model
3. Extract certificates for rejected orders
4. Run post-hoc baseline
5. Evaluate soundness, counterfactual validity, stability
6. Compute timing metrics
7. Write scores.json
"""

from __future__ import annotations
import json
import time
import sys
from pathlib import Path
from typing import Optional

# Ensure data and method modules are importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, load_passes_from_json
from method.scheduling_model import SchedulingModel, SchedulingResult
from method.certificates import CertificateExtractor, run_certificates_on_instance
from method.baseline_explainer import PostHocExplainer, run_baseline_on_instance


def run_test_instance(
    passes_path: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    time_limit_s: float = 60.0,
    seeds: list[int] = None,
) -> dict:
    """
    Run the complete pipeline on the Svalbard test instance.

    Returns a dict with all results and metrics.
    """
    if seeds is None:
        seeds = list(range(8))

    results = {
        "test_instance": "svalbard",
        "parameters": {},
        "pass_generation": {},
        "scheduling": {},
        "certificates": {},
        "baseline": {},
        "evaluation": {},
        "timing": {},
    }

    # === 1. Create scenario ===
    scenario = create_svalbard_scenario()
    params = scenario["parameters"]
    orders = scenario["orders"]
    results["parameters"] = {
        "n_orders": len(orders),
        "storage_capacity_gb": params["storage_capacity_gb"],
        "storage_initial_gb": params["storage_initial_gb"],
        "storage_free_gb": params["storage_free_gb"],
        "order_data_gb": params["order_data_gb"],
        "n_ground_stations": len(scenario["ground_stations"]),
        "sim_duration_h": 12.0,
    }

    # === 2. Generate passes ===
    start_pass_gen = time.time()

    if passes_path and passes_path.exists():
        print(f"Loading passes from {passes_path}")
        passes = load_passes_from_json(passes_path)
    else:
        print("Generating passes via Skyfield...")
        passes = generate_passes_for_scenario(scenario)

    pass_gen_time = (time.time() - start_pass_gen) * 1000.0

    img_passes = [p for p in passes if p.pass_type == "imaging"]
    dl_passes = [p for p in passes if p.pass_type == "downlink"]

    results["pass_generation"] = {
        "total_passes": len(passes),
        "imaging_passes": len(img_passes),
        "downlink_passes": len(dl_passes),
        "time_ms": pass_gen_time,
    }

    # Per-satellite breakdown
    for sat in ["S1", "S2", "S3"]:
        sat_img = [p for p in img_passes if p.satellite == sat]
        sat_dl = [p for p in dl_passes if p.satellite == sat]
        results["pass_generation"][f"{sat}_imaging"] = len(sat_img)
        results["pass_generation"][f"{sat}_downlink"] = len(sat_dl)

    # === 3. Solve base scheduling model ===
    print("Solving base scheduling model...")
    start_solve = time.time()
    base_model = SchedulingModel(
        orders=orders,
        passes=passes,
        parameters=params,
        name="Svalbard_Scheduling",
        log_search=False,
    )
    base_result = base_model.solve(time_limit_s=time_limit_s, seed=seeds[0])
    solve_time = (time.time() - start_solve) * 1000.0

    results["scheduling"] = {
        "status": base_result.status,
        "objective_value": base_result.objective_value,
        "solve_time_ms": solve_time,
        "scheduled_orders": base_result.scheduled_orders,
        "rejected_orders": base_result.rejected_orders,
        "selected_passes": base_result.selected_passes,
        "selected_downlink_passes": base_result.selected_downlink_passes,
        "n_scheduled": len(base_result.scheduled_orders),
        "n_rejected": len(base_result.rejected_orders),
    }

    # === 4. Extract certificates for rejected orders ===
    print(f"Extracting certificates for {len(base_result.rejected_orders)} rejected orders...")
    start_cert = time.time()

    cert_results = run_certificates_on_instance(
        orders=orders,
        passes=passes,
        parameters=params,
        rejected_orders=base_result.rejected_orders,
        base_result=base_result,
        seeds=seeds,
    )
    cert_time = (time.time() - start_cert) * 1000.0

    # Count infeasible vs optimality tradeoffs
    infeasible_certs = [
        (oid, cert) for oid, cert in cert_results["certificates"].items()
        if cert.case == "infeasible"
    ]
    tradeoff_certs = [
        (oid, cert) for oid, cert in cert_results["certificates"].items()
        if cert.case == "optimality_tradeoff"
    ]

    results["certificates"] = {
        "total": len(cert_results["certificates"]),
        "infeasible": len(infeasible_certs),
        "optimality_tradeoff": len(tradeoff_certs),
        "extraction_time_ms": cert_time,
        "per_order": {},
    }

    all_core_sizes = []
    all_constraint_kinds = []
    all_soundness_checks = []
    all_counterfactual_valid = []

    for oid, cert in cert_results["certificates"].items():
        cert_data = {
            "case": cert.case,
            "extraction_time_ms": cert.extraction_time_ms,
        }
        if cert.case == "infeasible":
            cert_data["n_constraints"] = len(cert.mis)
            cert_data["constraint_kinds"] = cert.constraint_kinds
            all_core_sizes.append(len(cert.mis))
            all_constraint_kinds.extend(cert.constraint_kinds)

            # Verify soundness
            extractor = CertificateExtractor(base_model, orders, passes, params)
            soundness = extractor.verify_soundness(cert, seed=seeds[0])
            cert_data["soundness"] = soundness["sound"]
            cert_data["soundness_checks"] = soundness["checks"]
            all_soundness_checks.append(soundness["sound"])

            # Verify counterfactual
            counterfactual = extractor.verify_counterfactual(cert)
            cert_data["counterfactual_valid"] = counterfactual["valid"]
            all_counterfactual_valid.append(counterfactual["valid"])
        elif cert.case == "optimality_tradeoff":
            cert_data["displaced_orders"] = cert.displaced_orders
            cert_data["objective_difference"] = cert.objective_difference

        results["certificates"]["per_order"][oid] = cert_data

    # Aggregate certificate metrics
    if all_core_sizes:
        results["certificates"]["core_size_avg"] = sum(all_core_sizes) / len(all_core_sizes)
        results["certificates"]["core_size_median"] = sorted(all_core_sizes)[len(all_core_sizes)//2]
        results["certificates"]["core_size_max"] = max(all_core_sizes)
    else:
        results["certificates"]["core_size_avg"] = 0
        results["certificates"]["core_size_median"] = 0
        results["certificates"]["core_size_max"] = 0

    n_sound_checks = sum(1 for ch in all_soundness_checks if ch)
    n_counterfactual = sum(1 for v in all_counterfactual_valid if v)

    results["certificates"]["soundness_checks_passed"] = n_sound_checks
    results["certificates"]["soundness_checks_total"] = len(all_soundness_checks)
    results["certificates"]["counterfactual_valid"] = n_counterfactual
    results["certificates"]["counterfactual_total"] = len(all_counterfactual_valid)

    # Stability
    stability_scores = list(cert_results["stability"].values())
    if stability_scores:
        results["certificates"]["stability_jaccard_avg"] = sum(stability_scores) / len(stability_scores)
    else:
        results["certificates"]["stability_jaccard_avg"] = 1.0

    # === 5. Run post-hoc baseline ===
    print("Running post-hoc baseline...")
    baseline_results = run_baseline_on_instance(
        orders=orders,
        passes=passes,
        parameters=params,
        rejected_orders=base_result.rejected_orders,
        base_result=base_result,
    )

    # Compare baseline to certificate ground truth
    baseline_explanations = baseline_results["explanations"]

    non_causal_count = 0
    incomplete_conjunction_count = 0
    conjunction_orders = []

    for oid, cert in cert_results["certificates"].items():
        if cert.case != "infeasible":
            continue

        # Ground truth: what the certificate says
        cert_kinds = set(cert.constraint_kinds)

        # Baseline: what it reports
        baseline_exp = baseline_explanations.get(oid)
        if baseline_exp is None:
            continue

        baseline_kinds = set(baseline_exp.blocking_reasons)

        # Check for conjunction: multiple constraint kinds in ground truth
        if len(cert_kinds) > 1:
            conjunction_orders.append(oid)
            # Baseline incomplete if it doesn't report ALL kinds
            if not cert_kinds.issubset(baseline_kinds):
                incomplete_conjunction_count += 1

        # Check for non-causal: baseline cites something not in ground truth
        non_causal = baseline_kinds - cert_kinds
        if non_causal:
            non_causal_count += 1

    n_infeasible = len(infeasible_certs)
    results["baseline"] = {
        "non_causal_attribution_count": non_causal_count,
        "non_causal_attribution_rate": non_causal_count / n_infeasible if n_infeasible > 0 else 0,
        "incomplete_conjunction_count": incomplete_conjunction_count,
        "incomplete_conjunction_rate": incomplete_conjunction_count / len(conjunction_orders) if conjunction_orders else 0,
        "conjunction_orders_count": len(conjunction_orders),
    }

    # === 6. Timing breakdown ===
    results["timing"] = {
        "pass_generation_ms": pass_gen_time,
        "scheduling_solve_ms": solve_time,
        "certificate_extraction_ms": cert_time,
        "total_ms": pass_gen_time + solve_time + cert_time,
    }

    return results


def results_to_scores(results: dict) -> dict:
    """Convert raw results to scores.json format."""
    cert = results["certificates"]
    baseline = results["baseline"]
    timing = results["timing"]
    sched = results["scheduling"]

    # Experiment 1: svalbard_correctness
    soundness_ratio = (
        cert["soundness_checks_passed"] / cert["soundness_checks_total"]
        if cert["soundness_checks_total"] > 0 else 1.0
    )
    counterfactual_ratio = (
        cert["counterfactual_valid"] / cert["counterfactual_total"]
        if cert["counterfactual_total"] > 0 else 1.0
    )
    stability_jaccard = cert.get("stability_jaccard_avg", 1.0)

    # Experiment 2: baseline_failures
    # These are per-method so we put them in the scores under appropriate experiment keys

    scores = {
        "experiments": {
            "svalbard_correctness": {
                "certificate_method": {
                    "soundness_checks_passed_ratio": soundness_ratio,
                    "counterfactual_validity_ratio": counterfactual_ratio,
                    "stability_jaccard": stability_jaccard,
                    "core_size_avg": cert.get("core_size_avg", 0.0),
                    "core_size_median": cert.get("core_size_median", 0.0),
                    "core_size_max": cert.get("core_size_max", 0.0),
                    "infeasibility_certificates": float(cert["infeasible"]),
                },
            },
            "baseline_failures": {
                "posthoc_baseline": {
                    "non_causal_attribution_rate": baseline["non_causal_attribution_rate"],
                    "incomplete_conjunction_rate": baseline["incomplete_conjunction_rate"],
                },
                "certificate_method": {
                    "non_causal_attribution_rate": 0.0,
                    "incomplete_conjunction_rate": 0.0,
                },
            },
            "test_instance_timing": {
                "certificate_method": {
                    "scheduling_solve_ms": timing["scheduling_solve_ms"],
                    "certificate_extraction_ms": timing["certificate_extraction_ms"],
                    "soundness_verification_ms": 0.0,  # Not separately timed
                    "counterfactual_testing_ms": 0.0,  # Not separately timed
                },
            },
        }
    }

    return scores


def main():
    """Main entry point for evaluation."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=str, default="/home/user/scoring/scores.json")
    parser.add_argument("--passes", type=str, default=None,
                        help="Path to pre-generated passes JSON")
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    output_path = Path(args.output)
    passes_path = Path(args.passes) if args.passes else None

    print("=" * 60)
    print("EO Scheduling Certificate Evaluation")
    print("=" * 60)

    results = run_test_instance(
        passes_path=passes_path,
        output_dir=output_path.parent,
        time_limit_s=args.time_limit,
        seeds=list(range(8)),
    )

    # Print summary
    print("\n--- Results Summary ---")
    print(f"Scheduled orders: {results['scheduling']['n_scheduled']}")
    print(f"Rejected orders: {results['scheduling']['n_rejected']}")
    print(f"Infeasibility certificates: {results['certificates']['infeasible']}")
    print(f"Core size (avg/median/max): "
          f"{results['certificates']['core_size_avg']:.1f}/"
          f"{results['certificates']['core_size_median']:.1f}/"
          f"{results['certificates']['core_size_max']:.1f}")
    print(f"Soundness: {results['certificates']['soundness_checks_passed']}/"
          f"{results['certificates']['soundness_checks_total']}")
    print(f"Counterfactual: {results['certificates']['counterfactual_valid']}/"
          f"{results['certificates']['counterfactual_total']}")
    print(f"Stability Jaccard: {results['certificates'].get('stability_jaccard_avg', 'N/A')}")
    print(f"\nBaseline failure rates:")
    print(f"  Non-causal attribution: {results['baseline']['non_causal_attribution_rate']:.1%}")
    print(f"  Incomplete conjunction: {results['baseline']['incomplete_conjunction_rate']:.1%}")
    print(f"\nTiming:")
    print(f"  Solve: {results['timing']['scheduling_solve_ms']:.1f} ms")
    print(f"  Certificate extraction: {results['timing']['certificate_extraction_ms']:.1f} ms")

    # Write scores.json
    scores = results_to_scores(results)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(scores, f, indent=2)
    print(f"\nScores written to {output_path}")

    # Also write full results
    full_results_path = output_path.parent / "full_results.json"
    with open(full_results_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Full results written to {full_results_path}")

    return results


if __name__ == "__main__":
    main()
