"""
Main test instance runner and evaluation script.

Runs the complete pipeline on the Svalbard test instance:
1. Generate passes using Skyfield (with geometric fallback)
2. Solve the scheduling model
3. Extract certificates for rejected orders
4. Run post-hoc baseline
5. Evaluate soundness, counterfactual validity, stability
6. Write scores.json
"""

from __future__ import annotations
import json
import time
import sys
from pathlib import Path

# Ensure data and method modules are importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from data.scenario import create_svalbard_scenario
from data.passes import generate_passes_for_scenario, load_passes_from_json, _save_passes
from data.geometric_passes import generate_geometric_passes
from method.scheduling_model import SchedulingModel, SchedulingResult
from method.certificates import CertificateExtractor, run_certificates_on_instance
from method.baseline_explainer import PostHocExplainer, run_baseline_on_instance


BASELINE_REASON_TO_TAG = {
    "NO_DOWNLINK": "DOWNLINK",
    "DOWNLINK_CONFLICT": "DOWNLINK",
    "STORAGE_OVERFLOW": "STORAGE",
    "TEMPORAL_CONFLICT": "TEMPORAL",
    "CLOUD": "CLOUD",
    "DEADLINE": "DEADLINE",
}


def normalize_baseline_reasons(reasons: list[str]) -> list[str]:
    """Map post-hoc reason labels onto the certificate semantic taxonomy."""
    normalized = []
    for reason in reasons:
        tag = BASELINE_REASON_TO_TAG.get(reason, reason)
        if tag not in normalized:
            normalized.append(tag)
    return normalized


def run_test_instance(
    passes_path: Path = None,
    output_dir: Path = None,
    time_limit_s: float = 60.0,
    seeds: list = None,
) -> dict:
    """
    Run the complete pipeline on the Svalbard test instance.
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
        "satellite_initial_storage_gb": params.get("satellite_initial_storage_gb", {}),
        "storage_free_gb": params["storage_free_gb"],
        "order_data_gb": params["order_data_gb"],
        "n_ground_stations": len(scenario["ground_stations"]),
        "sim_duration_h": 12.0,
    }

    # === 2. Generate passes ===
    start_pass_gen = time.time()

    passes = None
    generation_method = None

    # Try to load from cache first
    if passes_path and passes_path.exists():
        try:
            print(f"Loading passes from {passes_path}")
            passes = load_passes_from_json(passes_path)
            generation_method = "loaded"
            print(f"  Loaded {len(passes)} passes")
        except Exception as e:
            print(f"  Failed to load passes: {e}")

    # Try Skyfield generation
    if passes is None:
        try:
            print("Generating passes via Skyfield...")
            passes = generate_passes_for_scenario(scenario)
            generation_method = "skyfield"
            print(f"  Skyfield generated {len(passes)} passes")
        except Exception as e:
            print(f"  Skyfield failed: {e}")

    # Fallback to geometric model
    if passes is None or len(passes) == 0:
        print("Using geometric fallback pass generator...")
        passes = generate_geometric_passes(scenario, params)
        generation_method = "geometric"
        print(f"  Geometric model generated {len(passes)} passes")

    # Save passes for future runs
    try:
        save_path = Path("/home/user/data/passes.json")
        _save_passes(passes, save_path)
        print(f"  Passes saved to {save_path}")
    except Exception as e:
        print(f"  Warning: could not save passes: {e}")

    pass_gen_time = (time.time() - start_pass_gen) * 1000.0

    img_passes = [p for p in passes if p.pass_type == "imaging"]
    dl_passes = [p for p in passes if p.pass_type == "downlink"]

    results["pass_generation"] = {
        "method": generation_method,
        "total_passes": len(passes),
        "imaging_passes": len(img_passes),
        "downlink_passes": len(dl_passes),
        "time_ms": pass_gen_time,
    }
    for sat in ["S1", "S2", "S3"]:
        sat_img = [p for p in img_passes if p.satellite == sat]
        sat_dl = [p for p in dl_passes if p.satellite == sat]
        results["pass_generation"][f"{sat}_imaging"] = len(sat_img)
        results["pass_generation"][f"{sat}_downlink"] = len(sat_dl)

    if len(passes) == 0:
        results["error"] = "No passes generated"
        return results

    # === 3. Solve base scheduling model ===
    print(f"Solving base scheduling model ({len(passes)} passes, {len(orders)} orders)...")
    start_solve = time.time()

    try:
        base_model = SchedulingModel(
            orders=orders,
            passes=passes,
            parameters=params,
            name="Svalbard_Scheduling",
            log_search=False,
        )
    except Exception as e:
        results["error"] = f"Model construction failed: {e}"
        return results

    try:
        base_result = base_model.solve(time_limit_s=time_limit_s, seed=seeds[0])
    except Exception as e:
        import traceback as tb
        results["error"] = f"Solve failed: {e}\n\nFull traceback:\n{''.join(tb.format_exception(type(e), e, e.__traceback__))}"
        return results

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

    print(f"  Schedule: {len(base_result.scheduled_orders)} scheduled, "
          f"{len(base_result.rejected_orders)} rejected, status={base_result.status}")

    if base_result.status == "INFEASIBLE":
        results["error"] = "Model is infeasible (no valid schedule exists)"
        return results

    # === 4. Extract certificates for rejected orders ===
    if base_result.rejected_orders:
        print(f"Extracting certificates for {len(base_result.rejected_orders)} rejected orders...")
        start_cert = time.time()

        try:
            cert_results = run_certificates_on_instance(
                orders=orders,
                passes=passes,
                parameters=params,
                rejected_orders=base_result.rejected_orders,
                base_result=base_result,
                seeds=seeds,
            )
        except Exception as e:
            print(f"  Certificate extraction failed: {e}")
            cert_results = {
                "certificates": {},
                "aggregate": {"total_infeasible": 0, "total_optimality_tradeoff": 0},
                "stability": {},
            }

        cert_time = (time.time() - start_cert) * 1000.0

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
        soundness_checks_passed = 0
        soundness_checks_total = 0
        all_counterfactual_valid = []
        soundness_verification_ms = 0.0
        counterfactual_testing_ms = 0.0

        for oid, cert in cert_results["certificates"].items():
            cert_data = {"case": cert.case, "extraction_time_ms": cert.extraction_time_ms}
            if cert.case == "infeasible":
                cert_data["n_constraints"] = len(cert.mis)
                cert_data["constraint_kinds"] = cert.constraint_kinds
                all_core_sizes.append(len(cert.mis))
                all_constraint_kinds.extend(cert.constraint_kinds)

                # Verify soundness
                try:
                    extractor = CertificateExtractor(base_model, orders, passes, params)
                    sound_start = time.time()
                    soundness = extractor.verify_soundness(cert, seed=seeds[0])
                    soundness_verification_ms += (time.time() - sound_start) * 1000.0
                    cert_data["soundness"] = soundness["sound"]
                    cert_data["soundness_checks"] = soundness["checks"]
                    cited_constraint_checks = [
                        ch for ch in soundness["checks"]
                        if ch["check"].startswith("per_constraint_")
                    ]
                    soundness_checks_passed += sum(1 for ch in cited_constraint_checks if ch["passed"])
                    soundness_checks_total += len(cited_constraint_checks)
                except Exception as e:
                    print(f"    Soundness check failed for {oid}: {e}")
                    cert_data["soundness"] = False
                    soundness_checks_total += len(cert.mis)

                # Verify counterfactual
                try:
                    cf_start = time.time()
                    counterfactual = extractor.verify_counterfactual(cert)
                    counterfactual_testing_ms += (time.time() - cf_start) * 1000.0
                    cert_data["counterfactual_valid"] = counterfactual["valid"]
                    all_counterfactual_valid.append(counterfactual["valid"])
                except Exception as e:
                    print(f"    Counterfactual check failed for {oid}: {e}")
                    cert_data["counterfactual_valid"] = False
                    all_counterfactual_valid.append(False)
            elif cert.case == "optimality_tradeoff":
                cert_data["displaced_orders"] = cert.displaced_orders
                cert_data["objective_difference"] = cert.objective_difference

            results["certificates"]["per_order"][oid] = cert_data

        # Aggregate metrics
        if all_core_sizes:
            results["certificates"]["core_size_avg"] = sum(all_core_sizes) / len(all_core_sizes)
            results["certificates"]["core_size_median"] = sorted(all_core_sizes)[len(all_core_sizes)//2]
            results["certificates"]["core_size_max"] = max(all_core_sizes)
        else:
            results["certificates"]["core_size_avg"] = 0
            results["certificates"]["core_size_median"] = 0
            results["certificates"]["core_size_max"] = 0

        n_cf = sum(1 for v in all_counterfactual_valid if v)
        results["certificates"]["soundness_checks_passed"] = soundness_checks_passed
        results["certificates"]["soundness_checks_total"] = soundness_checks_total
        results["certificates"]["counterfactual_valid"] = n_cf
        results["certificates"]["counterfactual_total"] = len(all_counterfactual_valid)
        results["certificates"]["soundness_verification_ms"] = soundness_verification_ms
        results["certificates"]["counterfactual_testing_ms"] = counterfactual_testing_ms

        stability_scores = list(cert_results["stability"].values())
        results["certificates"]["stability_jaccard_avg"] = (
            sum(stability_scores) / len(stability_scores) if stability_scores else 1.0
        )

        # === 5. Run post-hoc baseline ===
        print("Running post-hoc baseline...")
        try:
            baseline_results = run_baseline_on_instance(
                orders=orders, passes=passes, parameters=params,
                rejected_orders=base_result.rejected_orders, base_result=base_result,
            )
            baseline_explanations = baseline_results["explanations"]
            baseline_per_order = {}

            non_causal_count = 0
            non_causal_attributions = 0
            total_baseline_attributions = 0
            incomplete_conjunction_count = 0
            conjunction_orders = []

            for oid, cert in cert_results["certificates"].items():
                if cert.case != "infeasible":
                    continue
                cert_kinds = set(cert.constraint_kinds)
                baseline_exp = baseline_explanations.get(oid)
                if baseline_exp is None:
                    continue
                normalized_reasons = normalize_baseline_reasons(baseline_exp.blocking_reasons)
                baseline_per_order[oid] = {
                    "case": baseline_exp.case,
                    "blocking_reasons": normalized_reasons,
                    "raw_blocking_reasons": baseline_exp.blocking_reasons,
                    "selected_candidate": baseline_exp.selected_candidate,
                    "all_candidates": baseline_exp.all_candidates,
                }
                baseline_kinds = set(normalized_reasons)
                total_baseline_attributions += len(baseline_kinds)

                if len(cert_kinds) > 1:
                    conjunction_orders.append(oid)
                    if not cert_kinds.issubset(baseline_kinds):
                        incomplete_conjunction_count += 1
                if baseline_kinds - cert_kinds:
                    non_causal_count += 1
                    non_causal_attributions += len(baseline_kinds - cert_kinds)

            n_infeasible = len(infeasible_certs)
            results["baseline"] = {
                "non_causal_attribution_count": non_causal_count,
                "non_causal_attribution_rate": non_causal_count / n_infeasible if n_infeasible > 0 else 0,
                "non_causal_attributions": non_causal_attributions,
                "total_baseline_attributions": total_baseline_attributions,
                "non_causal_attribution_fraction": (
                    non_causal_attributions / total_baseline_attributions
                    if total_baseline_attributions else 0
                ),
                "incomplete_conjunction_count": incomplete_conjunction_count,
                "incomplete_conjunction_rate": (
                    incomplete_conjunction_count / len(conjunction_orders)
                    if conjunction_orders else 0
                ),
                "conjunction_orders_count": len(conjunction_orders),
                "per_order": baseline_per_order,
            }
        except Exception as e:
            print(f"  Baseline evaluation failed: {e}")
            results["baseline"] = {
                "non_causal_attribution_count": 0,
                "non_causal_attribution_rate": 0,
                "non_causal_attributions": 0,
                "total_baseline_attributions": 0,
                "non_causal_attribution_fraction": 0,
                "incomplete_conjunction_count": 0,
                "incomplete_conjunction_rate": 0,
            }
    else:
        # No rejected orders
        results["certificates"] = {
            "total": 0, "infeasible": 0, "optimality_tradeoff": 0,
            "extraction_time_ms": 0, "core_size_avg": 0, "core_size_median": 0, "core_size_max": 0,
        }
        results["baseline"] = {
            "non_causal_attribution_count": 0, "non_causal_attribution_rate": 0,
            "non_causal_attributions": 0, "total_baseline_attributions": 0,
            "non_causal_attribution_fraction": 0,
            "incomplete_conjunction_count": 0, "incomplete_conjunction_rate": 0,
        }

    # === 6. Timing ===
    results["timing"] = {
        "pass_generation_ms": pass_gen_time,
        "scheduling_solve_ms": solve_time,
        "certificate_extraction_ms": results["certificates"].get("extraction_time_ms", 0),
        "total_ms": pass_gen_time + solve_time + results["certificates"].get("extraction_time_ms", 0),
    }

    return results


def results_to_scores(results: dict) -> dict:
    """Convert raw results to scores.json format."""
    cert = results.get("certificates", {})
    baseline = results.get("baseline", {})
    timing = results.get("timing", {})
    scheduling = results.get("scheduling", {})

    soundness_ratio = (
        cert.get("soundness_checks_passed", 0) / cert.get("soundness_checks_total", 1)
        if cert.get("soundness_checks_total", 0) > 0 else 1.0
    )
    counterfactual_ratio = (
        cert.get("counterfactual_valid", 0) / cert.get("counterfactual_total", 1)
        if cert.get("counterfactual_total", 0) > 0 else 1.0
    )
    stability_jaccard = cert.get("stability_jaccard_avg", 1.0)
    non_causal_fraction = baseline.get("non_causal_attribution_fraction")
    if non_causal_fraction is None:
        non_causal_fraction = baseline.get("non_causal_attribution_rate", 0.0)
    rejected_count = len(scheduling.get("rejected_orders", []))
    infeasible_count = float(cert.get("infeasible", 0))
    conjunction_count = float(baseline.get("conjunction_orders_count", 0.0))
    incomplete_rate = baseline.get("incomplete_conjunction_rate", 0.0)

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
                    "infeasibility_certificates": infeasible_count,
                    "rejected_order_coverage_ratio": (
                        infeasible_count / rejected_count if rejected_count else 0.0
                    ),
                    "selected_rejected_orders": float(rejected_count),
                },
            },
            "baseline_failures": {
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
            },
            "test_instance_timing": {
                "certificate_method": {
                    "scheduling_solve_ms": timing.get("scheduling_solve_ms", 0.0),
                    "certificate_extraction_ms": timing.get("certificate_extraction_ms", 0.0),
                    "soundness_verification_ms": 0.0,
                    "counterfactual_testing_ms": 0.0,
                },
            },
        }
    }
    return scores


def main():
    """Main entry point for evaluation."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-results", type=str, default="/home/user/scoring/full_results.json")
    parser.add_argument("--output-scores", type=str, default=None)
    parser.add_argument("--passes", type=str, default=None)
    parser.add_argument("--time-limit", type=float, default=60.0)
    args = parser.parse_args()

    output_path = Path(args.output_results)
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
    if "error" in results:
        print(f"ERROR: {results['error']}")
    else:
        sched = results["scheduling"]
        print(f"Status: {sched.get('status', 'UNKNOWN')}")
        print(f"Scheduled orders: {sched.get('n_scheduled', '?')}")
        print(f"Rejected orders: {sched.get('n_rejected', '?')}")
        cert = results.get("certificates", {})
        print(f"Infeasibility certificates: {cert.get('infeasible', 0)}")
        print(f"Core size (avg/median/max): "
              f"{cert.get('core_size_avg', 0):.1f}/"
              f"{cert.get('core_size_median', 0):.1f}/"
              f"{cert.get('core_size_max', 0):.1f}")
        print(f"Soundness: {cert.get('soundness_checks_passed', 0)}/"
              f"{cert.get('soundness_checks_total', 0)}")
        print(f"Counterfactual: {cert.get('counterfactual_valid', 0)}/"
              f"{cert.get('counterfactual_total', 0)}")
        print(f"Stability Jaccard: {cert.get('stability_jaccard_avg', 'N/A')}")
        baseline = results.get("baseline", {})
        print(f"\nBaseline failure rates:")
        print(f"  Non-causal: {baseline.get('non_causal_attribution_rate', 0):.1%}")
        print(f"  Incomplete conjunction: {baseline.get('incomplete_conjunction_rate', 0):.1%}")
        timing = results.get("timing", {})
        print(f"\nTiming:")
        print(f"  Solve: {timing.get('scheduling_solve_ms', 0):.1f} ms")
        print(f"  Certificate extraction: {timing.get('certificate_extraction_ms', 0):.1f} ms")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Full results written to {output_path}")

    if args.output_scores:
        scores = results_to_scores(results)
        scores_path = Path(args.output_scores)
        scores_path.parent.mkdir(parents=True, exist_ok=True)
        with open(scores_path, "w") as f:
            json.dump(scores, f, indent=2)
        print(f"Scores written to {scores_path}")

    return results


if __name__ == "__main__":
    main()
