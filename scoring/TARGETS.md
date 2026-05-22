# Evaluation Targets

## Primary: svalbard_correctness

Tests whether explanations for rejected Svalbard-instance orders are faithful,
compact, actionable, and stable.

- **Metric**: `soundness_checks_passed_ratio` (higher is better)
- **Constraint metrics**: `core_size_avg`, `core_size_median`, and `core_size_max` (lower is better; explanations should remain compact)
- **Additional metrics**: `counterfactual_validity_ratio`, `stability_jaccard`, and `infeasibility_certificates` (higher is better)
- **How to run**: `scripts/reproduce.sh`, or run a method that writes `scoring/full_results.json` and then call `scripts/evaluate.sh`

## Constraint: baseline_failures

Tests whether the certificate-producing system avoids the failure modes exhibited
by an optimizer-agnostic schedule-state explainer on the same rejected orders.

- **Metric**: `incomplete_conjunction_rate` (lower is better)
- **Additional metric**: `non_causal_attribution_rate` (lower is better; tracked as a secondary failure mode because it is sensitive to the scaled instance's candidate mix)
- **How to run**: `scripts/reproduce.sh`
