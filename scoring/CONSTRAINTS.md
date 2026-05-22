# Scientist Constraints

## Problem Instance

The Svalbard evaluation instance must remain the same family of integrated EO
scheduling problem: three satellites, one polar ground station, ten imaging
orders, a 12-hour horizon, coupled imaging/downlink decisions, temporal
exclusions, and onboard storage limits.

## Model Semantics

The scheduler must keep the same decision-variable semantics: order-to-imaging
assignment, imaging-pass selection, downlink-pass selection, and order scheduled
status. Improvements may change implementation details, but the evaluated
artifacts must still support the same explanation queries and metric checks.

## Evaluation Artifacts

Methods must write their outputs to `scoring/full_results.json` using the same
high-level fields consumed by `scripts/evaluate.sh`. The evaluator must not be
modified to import the submitted method or to recompute certificates itself.

## Data

No external satellite scheduling benchmarks or additional hand-labeled
explanation data may be introduced for the scored Svalbard experiments. Passes
may be regenerated from the provided procedural generators, but the structural
asymmetry of the instance must be preserved.

## Compliance Checklist

- [ ] The Svalbard problem family and 10-order evaluation scope are unchanged
- [ ] Imaging, downlink, temporal, and storage constraints are all active
- [ ] Explanations are scored from method artifacts, not regenerated in `eval/`
- [ ] No external scheduling instances or explanation labels are used for scored metrics
