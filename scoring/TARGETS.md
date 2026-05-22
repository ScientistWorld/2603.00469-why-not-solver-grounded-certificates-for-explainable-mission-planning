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

- **Metric**: `non_causal_attribution_rate` (lower is better)
- **Constraint metric**: `incomplete_conjunction_rate` (lower is better)
- **How to run**: `scripts/reproduce.sh`

## Constraint: test_instance_timing

Tracks computational overhead on the Svalbard evaluation instance without using
hardware-dependent wall-clock speed as the main success criterion.

- **Metric**: `certificate_extraction_ms` (lower is better, interpreted only as a rough practicality check)
- **Additional metrics**: `scheduling_solve_ms`, `soundness_verification_ms`, and `counterfactual_testing_ms` (lower is better)
- **How to run**: `scripts/reproduce.sh`
