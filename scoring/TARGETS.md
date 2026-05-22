# Evaluation Targets

## Primary: svalbard_correctness

Tests whether explanations for rejected Svalbard-instance orders are faithful,
compact, actionable, and stable.

- **Primary metric**: `core_size_avg` (lower is better; explanations should remain compact after satisfying soundness)
- **Correctness metrics**: `soundness_checks_passed_ratio`, `counterfactual_validity_ratio`, and `stability_jaccard` (higher is better)
- **Constraint metrics**: `core_size_avg`, `core_size_median`, and `core_size_max` (lower is better; explanations should remain compact)
- **Context metrics**: `infeasibility_certificates`, `selected_rejected_orders`, and `rejected_order_coverage_ratio` record denominator and coverage context; they are not optimization targets
- **How to run**: `scripts/reproduce.sh`, or run a method that writes `scoring/full_results.json` and then call `scripts/evaluate.sh`

## Constraint: baseline_failures

Tests whether the certificate-producing system avoids the failure modes exhibited
by an optimizer-agnostic schedule-state explainer on the same rejected orders.

- **Primary metric**: `missed_conjunction_burden` (lower is better; multi-cause misses as a share of selected rejected orders)
- **Failure metric**: `incomplete_conjunction_rate` (lower is better)
- **Additional metrics**: `non_causal_attribution_rate` and `non_causal_attribution_fraction` (lower is better; tracked as secondary failure modes because they are sensitive to the scaled instance's candidate mix)
- **Context metric**: `conjunction_orders` records the number of multi-cause cases used as the denominator for incomplete-conjunction scoring; it is not an optimization target
- **How to run**: `scripts/reproduce.sh`
