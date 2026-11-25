> Superseded: these notes describe the earlier artifact-based split (odd/even halves of one instance).
> The current train/test design is described in `HARDENING.md` and `briefing/evaluation.md`.

# Train/Test Evaluation Design Notes

## Checked

- Confirmed `scripts/evaluate_train.sh` calls `eval/train/evaluate.py` and writes `scoring/scores_train.json`.
- Confirmed `scripts/evaluate_test.sh` calls `eval/test/evaluate.py` and writes `scoring/scores_test.json`.
- Confirmed both slice evaluators discover method artifacts from `scoring/full_results*.json` or `scoring/method_outputs/*.json` instead of hardcoding a method name.
- Confirmed the evaluators read method-produced artifacts and do not import from `method/` or regenerate the scheduling/certificate algorithm.
- Checked for train/test cross-imports; none are present.
- Confirmed no `scoring/scores_train.json` or `scoring/scores_test.json` stubs are present.
- Ran source-level validation only: `bash -n` on both slice scripts, JSON syntax validation for `scoring/reference.json`, and Python syntax compilation for the two slice evaluators.

## Changed

- Fixed an omission shortcut in both slice evaluators. The previous split was derived from `certificates.per_order`, so a future method could omit difficult rejected orders and be scored only on the emitted subset. The train/test split now anchors to `scheduling.rejected_orders`, falling back to `certificates.per_order` only for older artifacts that lack scheduler metadata.
- Added `rejected_order_coverage_ratio` to `svalbard_correctness` with a nonzero positive coefficient. This rewards methods that emit certificates for all scheduler-rejected orders in the slice and makes omission visible in both train and held-out test scores.
- Added `selected_rejected_orders` as a zero-coefficient context metric so future runners can see each slice denominator.
- Added the required `description` fields to all metric entries in `scoring/reference.json`.
- Reweighted experiments from `0.7/0.3` to `0.8/0.2`, putting more emphasis on artifact-level certificate correctness and coverage because `baseline_failures` is less informative when artifacts do not expose per-order baseline outputs.
- Reduced duplicate compactness pressure slightly by lowering the median core-size coefficient; average and max core size still penalize bloated explanations.

## Runtime Concerns For Next Iteration

- The held-out split is still small: the current Svalbard artifact has nine rejected orders, so train/test coverage will be based on five and four orders. The split is now harder to game by omission, but variance remains high.
- `baseline_failures` can only become per-slice when method artifacts include `baseline.per_order`. The existing artifact does not, so those baseline metrics fall back to global values and are weaker anti-shortcut signals than the certificate metrics.
- Soundness and counterfactual rates are still averaged over emitted infeasibility certificates. The new coverage metric penalizes missing certificates, but runners should watch for methods that emit malformed certificates with enough fields to count as covered while avoiding meaningful checks.

## First Runtime Pass

- Job `63885058-cb0` completed successfully on CPU and wrote both `scoring/scores_train.json` and `scoring/scores_test.json`.
- Both files cover the same experiments as `scoring/scores.json`, with matching method identifier sets and no null metric values.
- The split is not byte-identical: Svalbard compactness differs between train and test (`core_size_avg` 3.6 vs 4.0, `core_size_median` 2.0 vs 4.0), while soundness, counterfactual validity, stability, and rejected-order coverage remain at 1.0 on both slices.
- The saturated 1.0 values are retained as constraint checks for the certificate method; future improvements should primarily move compactness downward without lowering correctness, stability, or coverage.
- `baseline_failures` uses global fallback rates when per-order baseline outputs are unavailable, but the ranked burden metric is normalized over each slice's selected rejected orders so train and test still exercise different denominators.

## Validation Fix

- `python3 validate.py` rejected the first split because both primary metrics were saturated or global across train and test.
- `svalbard_correctness.primary_metric` is now `core_size_avg`, so the ranked train/test signal rewards more compact certificates while soundness, counterfactual validity, stability, and coverage remain scored constraints.
- `baseline_failures.primary_metric` is now `missed_conjunction_burden`, a per-slice burden over selected rejected orders. This preserves the incomplete-conjunction failure signal while avoiding the global fallback rate that made train and test identical.
- After regenerating `scoring/scores_train.json` and `scoring/scores_test.json`, `python3 validate.py` passes.
