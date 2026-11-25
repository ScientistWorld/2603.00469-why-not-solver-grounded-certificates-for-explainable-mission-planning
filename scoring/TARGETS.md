# Evaluation Targets

Scores: `scripts/evaluate_test.sh` (held-out, the hidden test) writes
`scoring/scores_test.json`; `scripts/evaluate_train.sh` writes
`scoring/scores_train.json`; `scripts/evaluate.sh` scores the paper's canonical
instance into `scoring/scores.json`. All three run every `scripts/explain_<name>.sh`
on disk themselves. Weights and coefficients are in `scoring/reference.json`.

## svalbard_correctness (weight 0.3)

Paper setting, 12 held-out instances, 61 impossible orders.

- **Correctness (constraints)**: `certificate_soundness_rate` (primary), `soundness_checks_passed_ratio`, `stability_jaccard` - higher is better.
- **Actionability**: `counterfactual_validity_ratio` - higher is better.
- **Compactness (benefit)**: `core_size_avg`, `core_size_median`, `core_size_max` - lower is better; an unsound answer counts as the whole model. `minimum_core_rate` - fraction of answers that are correct and as short as the shortest correct answer - higher is better.
- Reference (test): soundness 1.0, checks 1.0, counterfactual 0.967, stability 1.0, core 4.28 / 4 / 10, minimum-core rate 1.0.

## committed_plan_certificates (weight 0.5)

Re-planning with the whole current plan committed, 12 held-out instances, 96 impossible orders.

- Same metrics as `svalbard_correctness`.
- Reference (test): soundness 1.0, checks 1.0, counterfactual 0.958, stability 1.0, core 10.99 / 8.5 / 32, minimum-core rate 0.76 (the shortest correct answers average 9.5 constraints).

## baseline_failures (weight 0.2)

Failure modes against evaluator ground truth on the `svalbard_correctness` instances.

- `non_causal_attribution_rate` (primary), `non_causal_attribution_fraction`, `incomplete_conjunction_rate` - lower is better; an unsound or missing answer counts as failing both.
- Reference (test): 0.051 / 0.025 / 0.0. Post-hoc baseline (fixed by the evaluator): 0.186 / 0.102 / 1.0.

## Paper's numbers

In `scoring/reference.json` (single 10-order instance): soundness 15/15, counterfactual
7/7, stability 1.0, core 2.1 / 2 / 3; baseline non-causal 29% of orders (22% of
attributions), incomplete on 3/3 multi-cause orders. Numbers that are not on this gym's
scale are kept under keys starting with `_`.
