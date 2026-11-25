# Evaluation

## What a method receives and returns

A method is a script `scripts/explain_<name>.sh` called as

```
bash scripts/explain_<name>.sh <queries_dir> <answers_dir> <seed>
```

For every query file `<queries_dir>/<instance>.json` it must write
`<answers_dir>/<instance>.json`. The method under test is
`scripts/explain_certificate_method.sh`; any other `explain_<name>.sh` on disk is
scored as an extra row.

A query file (`"format": "eo-whynot-query/v1"`) contains:

- `model.variables`: the decision variables (`x_<order>_<pass>`, `y_<pass>`, `d_<pass>`, `a_<order>`, all binary).
- `model.constraints`: the scheduling model as an ordered list of linear constraints
  `lb <= sum(coef * var) <= ub` (`null` = unbounded), each with a unique `name` and a semantic
  `tag` (ASSIGNMENT, DOWNLINK, TEMPORAL, STORAGE, POLICY). Names follow the formulation:
  `assignment_single_<o>`, `pass_usage_<o>_<p>`, `scheduled_indicator_<o>`, `pass_activation_<p>`,
  `downlink_req_<p>` / `downlink_req_<p>_none`, `temporal_excl_<p1>_<p2>`,
  `storage_cap_<sat>_k<step>`, `storage_nonnegative_<sat>_k<step>`, `committed_<o>`.
- `model.objective`: the mission-value objective (maximised).
- `schedule`: the evaluator's optimal plan S* (scheduled orders, assignments, selected downlinks, objective value).
- `queries`: one why-not query per order S* rejects; the query's augmentation is `a_<order> = 1`.
- `context`: orders, passes, satellites (capacity, initial storage) and committed orders, for presentation.

An answer file is `{"answers": {"<order>": {...}}}`. For an order that cannot be scheduled
under any plan, the answer must be `{"case": "infeasible", "constraints": [<constraint names>]}`.
For other rejected orders the answer is `{"case": "optimality_tradeoff", ...}` (not scored).
Only `case` and the list of names are read; any other field (sizes, flags, self-checks) is ignored.

## How answers are scored

The evaluator rebuilds every instance and model itself and verifies each answer with an exact
solver after the method has returned:

1. **Soundness** (paper Section 3.3). The cited names must be constraints of the model; together
   with `a_<order> = 1` they must be infeasible (set-level sufficiency); removing any single cited
   constraint must make them feasible (per-item necessity). An answer that is missing, malformed,
   labelled with the wrong case, empty, or fails any check is unsound.
2. **Counterfactual validity** (paper Section 5.2). From a sound answer the evaluator derives the
   operator correction of every cited constraint and re-solves the corrected instance with the
   order forced in: a storage bound adds 4 GB capacity on that satellite; a non-negativity bound
   allows partial dumps on that satellite's downlinks; a downlink requirement adds a 600 s ground
   contact right after that imaging pass; a temporal exclusion waives that slew conflict; a
   commitment releases that committed order. Assignment links have no lever.
3. **Stability** (paper Section 5.2). The method is run twice with different seeds; the Jaccard
   similarity of the two cited sets is taken per order.
4. **Compactness.** Number of cited constraints per order; an unsound answer counts as the size of
   the whole model. The evaluator also computes the exact smallest infeasible subset of every
   order to report how often an answer is as small as possible.
5. **Failure modes against ground truth** (paper Table 1, bottom). A constraint kind is decisive
   for an order when lifting every constraint of that kind makes the order schedulable. An
   explanation is non-causal when it names a non-decisive kind, and an incomplete conjunction
   when the order has two or more decisive kinds and it misses one.

A run that exits non-zero, times out (safety limit 1 hour per run, far above what a
solver-based method needs) or writes nothing is failed: every scored metric of every
experiment gets its worst value. `scripts/evaluate_test.sh` deletes any old
`scoring/scores_test.json` before it starts.

## Experiments

| experiment | instances | what is measured |
|---|---|---|
| `svalbard_correctness` | paper setting: 3 SAR satellites (two 53-degree, one sun-synchronous), Svalbard as the only station, 10 orders, 12 h, randomised geometry and storage | soundness, per-item checks, counterfactual validity, stability, core size (avg / median / max), minimum-core rate |
| `committed_plan_certificates` | re-planning: 14 orders, a mid-latitude second station in about half the instances, the whole current plan committed (every query asks why the order cannot be inserted into it) | same metrics |
| `baseline_failures` | the `svalbard_correctness` instances | non-causal attribution rate and fraction, incomplete-conjunction rate, for every method and for the evaluator's post-hoc baseline |

The held-out test set has 12 instances of each family (61 and 96 infeasible queried orders);
its instances exist only in `eval/test/`. The visible train slice
(`scripts/evaluate_train.sh`, instances in `eval/train/instances.json`) contains the paper's
canonical 10-order Svalbard instance plus instances from the same two families;
`scripts/make_train_queries.sh` writes its query files. `scripts/evaluate.sh` scores the
canonical instance alone (`scoring/scores.json`).

## Paper reference values (single 10-order instance)

- Soundness checks passed 15/15, counterfactual validity 7/7, stability Jaccard 1.0 (28 seed pairs).
- Core size avg 2.1, median 2.0, max 3.
- Post-hoc baseline: non-causal attribution in 2/7 orders (29%), 2/9 attributions (22%);
  incomplete on 3/3 multi-cause orders (100%).
