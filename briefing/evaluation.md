# Evaluation

How success is measured. Describe only the metrics, targets, and evaluation procedure — do NOT describe the paper's method or how they achieved these results. Think of this as a general evaluation protocol for other scientists trying to solve the same problem, where they should not see this paper's solution.

## Metrics

### Intrinsic Correctness Metrics

1. **Soundness (set-level)**: For infeasibility explanations, the cited set of constraints must be jointly sufficient to prove infeasibility. Verified by checking that relaxing the cited set makes the augmented problem feasible.

2. **Soundness (per-constraint)**: Each individual constraint in the cited set must be necessary — removing it individually and re-solving must yield a feasible witness where that constraint is violated.

3. **Minimality**: The cited constraint set must be irreducible — no proper subset suffices. Verified by checking that removing any single constraint from the set makes feasibility restoration possible.

4. **Counterfactual Validity**: For each infeasibility explanation, derive a targeted correction from the constraint kinds (e.g., adding storage capacity when STORAGE is cited, adding downlink when DOWNLINK is cited), apply to a cloned instance, re-solve, and verify the previously rejected order becomes schedulable.

5. **Stability**: Re-running the scheduling instance with different solver random seeds must produce identical explanation sets. Measured via Jaccard similarity between explanation sets across seed pairs.

6. **Core Size**: Average, median, and maximum number of cited constraints per infeasibility explanation. Smaller cores are better — easier for operators to understand and act on.

### Baseline Comparison Metrics

7. **Non-causal Attribution Rate**: Fraction of orders where the explanation cites a constraint that is not actually necessary for the infeasibility proof.

8. **Incomplete Conjunction Rate**: Fraction of orders where multiple constraint kinds are jointly necessary but the explanation reports only a subset.

## Baselines and Targets

The primary baseline is an optimizer-agnostic post-hoc explanation layer that inspects schedule state (temporal conflicts, downlink availability, storage trajectory) without access to solver internals. It evaluates each imaging candidate independently and selects the one with fewest blocking reasons.

Target performance (paper-reported numbers as benchmarks):
- Soundness: 15/15 checks passed
- Counterfactual validity: 7/7
- Stability: Jaccard = 1.0
- Core size: avg 2.1, median 2.0, max 3
- Non-causal attribution: 0% (baseline: 29%)
- Incomplete conjunctions: 0% (baseline: 100%)

## Evaluation Protocol

### Test Instance Construction

Construct a scheduling instance with the following characteristics:
- **Constellation**: 3 SAR satellites with real two-line element (TLE) orbital parameters:
  - Two spacecraft at ~53° inclination (cannot reach polar ground stations)
  - One spacecraft at ~97.7° sun-synchronous orbit (polar coverage)
- **Ground station**: Single polar station (Svalbard-like, ~78°N). The 53° inclination spacecraft cannot reach it.
- **Storage**: 8.0 GB capacity, initial 80% full (1.6 GB free)
- **Order size**: 1.8 GB per order (exceeds free storage alone)
- **Orders**: 10 imaging orders placed on verified ground tracks
- **Window**: 12-hour simulation horizon
- **Pass generation**: Via orbital propagation (Skyfield/SGP4). 38 passes total (34 imaging + 4 downlink)

This design produces structural asymmetry: orders on the 53° spacecraft are blocked by missing downlink, while orders on the sun-synchronous spacecraft are blocked by storage overflow.

### Expected Outcome

Of 10 orders: 1 scheduled, 2 rejected by optimality trade-offs, 7 constraint-infeasible. The 7 infeasible orders yield structured rejection explanations.

### Rejection Explanation Artifacts

For each rejected order, the evaluated system must produce an explanation artifact
that identifies the blocking model facts or the objective trade-off responsible
for rejection. The artifact must be checkable against the scheduling model and
must expose enough structured information for the evaluator to test soundness,
minimality, counterfactual validity, and stability. The evaluation does not
prescribe how a submitted system obtains these artifacts.

### Soundness Verification

For each infeasibility explanation:
1. Set-level check: verify the cited blocking facts are jointly sufficient to explain infeasibility under the scheduling model.
2. Per-item check: verify each cited item is necessary by testing whether relaxing it restores a feasible witness.

### Counterfactual Testing

For each infeasibility explanation, derive a correction based on the constraint kinds cited:
- STORAGE UPPER BOUND cited → add storage capacity
- NO DOWNLINK cited → insert a synthetic downlink pass
Apply to cloned instance, re-solve, verify the order becomes schedulable.

### Stability Testing

Re-run scheduling with 8 different solver random seeds. Compare explanation item sets across all 28 seed pairs using Jaccard similarity. Ideal: Jaccard = 1.0.

### Baseline Comparison

Run the post-hoc baseline on the same instance. Compare its explanations against independently checked solver-model ground truth. Measure non-causal attribution rate and incomplete conjunction rate.
