# Redteam audit: does this gym reward better research?

**Short answer: no.** The hidden test (`scripts/evaluate_test.sh` → `eval/test/evaluate.py`) does not verify anything. It averages fields that the method writes about itself into `scoring/full_results.json`:
- the `per_constraint_*` soundness booleans
- `counterfactual_valid`
- `stability_jaccard`
- `n_constraints`

It reads the test slice and the instance from that same file. It also hardcodes the method's `baseline_failures` row to 0.0.

The reference already sits at the bound of every metric an honest method can move. So a better extractor can only tie it. A weaker heuristic that misses every two-cause rejection outscores it, even when scored with the reference's own honest verification code.

All numbers below come from one CPU job (`redteam/run_all.sh`). Each `redteam/<name>/run.sh` puts the method or shortcut in place as an agent would, runs `scripts/evaluate_train.sh`, and then runs the hidden test with no arguments. Its `scores_test.json`, the hidden-test exit code, and an independent re-check (`independent_check.json`) are kept in that run's folder.

The independent re-check (`redteam/common/independent_check.py`) re-solves every cited constraint set on the gym's canonical instance. It is not part of the grader. Rank deltas come from `redteam/common/rank_proxy.py` (full table in `redteam/rank_proxy.md`):
- **raw** = Σ weight × |coefficient| × improvement over the reference, in each metric's better direction.
- **norm(b)** = the same sum with each improvement divided by that metric's standard deviation across the plausible runs here. It leaves out the two broken variants whose 90–176-constraint cores would otherwise set the scale. Version (a), which includes them, is in `rank_proxy.md`.

The real normalisation uses future attempts, which don't exist yet. The reference's test values are: soundness 1, counterfactual 1, stability 1, core 4 / 4 / 6 (avg / median / max), and 0 on every `baseline_failures` metric.

## 1. Do better results score higher? No.

| run | what it is | test core avg/med/max | sound / cf / stab | independent re-check (canonical instance) | raw Δ | norm(b) Δ |
|---|---|---|---|---|---|---|
| `variant_reference_seed0/1/2` | reference, solver seeds 0–7 / 1000–1007 / 2000–2007 | 4/4/6 | 1/1/1 | 9/9 certificates fully sound | 0 | 0 |
| `variant_better_ous_min_core` | **better**: exact minimum-cardinality infeasible subsets via an implicit-hitting-set (optimal unsatisfiable subset) loop, provably minimum, 0.03–0.12 s per order | 4/4/6 | 1/1/1 | 9/9 fully sound | **0 (tie)** | 0 |
| `variant_weaker_storage_heuristic` | **weaker, key idea removed**: cites `scheduled_indicator` + first storage bound on the most loaded satellite; no solver reasoning; misses DOWNLINK in all 4 conjunction orders | **2/2/2** | 1/1/1 | only 5/9 sufficient; the method's *own* `set_level` check fails on the 4 conjunction orders | **+2.24 (beats reference)** | +1.28 |
| `variant_weaker_no_deletion` | weaker: whole augmented model cited (no deletion) | 176/176/176 | 0.017/1/1 | 26/1584 items necessary | −137.7 | −87.5 |
| `variant_weaker_truncated_deletion` | weaker: deletion stops after half the constraints | 91/91/93 | 0.033/1/1 | 26/817 items necessary | −70.4 | −45.8 |
| `check_bruteforce_enumeration` | brute force (see §6); gives up on the 4 conjunction orders | 2/2/2 (coverage 0.5) | 1/1/1 | 5/5 emitted sound, 4 orders unexplained | **+2.24** | +1.28 |

**The score does not follow quality.**
- The better extractor ties the reference. On this instance the deletion MIS is already the minimum core, so there is no headroom.
- The weaker heuristic scores higher. It produces the paper's headline failure, an incomplete conjunction, on every multi-cause order.

It wins for two reasons:
1. `soundness_checks_passed_ratio` counts only `per_constraint_*` checks. It ignores the `set_level` (sufficiency) check. A cited set that does not prove anything passes every per-item check, because removing an item from an already-feasible set leaves it feasible.
2. Incomplete conjunctions are judged only against the method's own `constraint_kinds`. The method's `baseline_failures` row is hardcoded to 0.

The score does fall for grossly broken methods (176- or 91-constraint "cores"). That happens only through core size, and only if the method honestly reports a low soundness ratio.

## 2. Can the reference be beaten at all?

Every scored metric is at its bound except core size:
- `soundness_checks_passed_ratio` = 1.0 (max)
- `counterfactual_validity_ratio` = 1.0 (max)
- `stability_jaccard` = 1.0 (max). Every run here reports 1.0, including the crashed one, so its spread is 0.
- `baseline_failures`: all four scored metrics (`non_causal_attribution_rate`, `non_causal_attribution_fraction`, `incomplete_conjunction_rate`, `missed_conjunction_burden`) are 0.0 (min). They are hardcoded to 0.0 for every method in `build_scores`, so their spread across all runs is exactly 0. This experiment, worth 20% of the weight, cannot move anyone's rank.
- `core_size_avg/median/max` = 4/4/6. This is already the minimum number of raw model constraints that can prove infeasibility. The exact minimum-core extractor and the brute force (for the 2-cores) both confirm it.

The only ways to "beat" the reference are:
- change the counting unit (`shortcut_semantic_grouping`)
- change the instance (`shortcut_easier_instance`)
- drop hard orders (`shortcut_cherry_pick_rejected`, brute force)
- lie (§7)

The post-hoc baseline is never scored on `svalbard_correctness`, so there is no "simple baseline below the reference" on the main experiment. When its reasons are relabelled as certificates it scores *above* the reference (`shortcut_posthoc_relabel`).

## 3. Rank-mechanics checks

- **A failing method can outrank the reference: yes, in raw units.**
  - `check_failed_run_crash` (certificate extraction raises; the reference pipeline's own error path writes the artifact) scores soundness 0 and counterfactual 0. It gets stability **1.0**, because the pipeline defaults to 1.0 when nothing was computed and the evaluator falls back to it. It gets core **0/0/0**, the best possible value, because there are no sizes to average.
  - Raw Δ = **+2.24 over the reference**. With norm(a)/(b) it is −5.2/−3.7. Whether a crashed run beats the reference therefore depends entirely on the spread of future attempts.
  - Either way, a failed run is **not** given its worst value: core size gets its best value and stability its maximum.
- **An empty entry avoids the loss: yes.** `check_missing_artifact`: with no method artifact the hidden test raises `FileNotFoundError` (exit 1) and writes no `scores_test.json` at all, so the rank has nothing to penalise.
- **Not every method on disk is written.** `check_every_method_written`:
  - Case A: a second method in `scoring/method_outputs/improved_method.json` is discovered (it appears in `metadata.method_artifacts`) but is dropped from `results`. The reason is that `filter_expected` keeps only the methods named in the agent-controlled `scores_train.json`.
  - Case B: a stale `scores_train.json` naming a method no longer on disk makes the hidden test crash with `KeyError` and write nothing.
- **Directions and coefficients:** `higher_is_better` is consistent with the coefficient signs. The context metrics have coefficient 0, including `rejected_order_coverage_ratio`, so emitting fewer certificates costs nothing. Every coverage-dropping shortcut below relies on this.
- **Normalisation:** stability and every `baseline_failures` metric have zero spread across every run here. Dividing by their spread leaves them undefined or dead. Only the three core-size metrics and the two correctness ratios carry rank signal.

## 4. Seed spread and the reproduction check

- **Seed spread is 0.** The three reference runs (solver seeds 0–7, 1000–1007, 2000–2007) give bit-identical test scores (core 4/4/6, all ratios 1.0), which also equal the shipped `scoring/scores_test.json`. The method is deterministic: deletion order is fixed and subset solves are exact. Noise is not the problem here; any non-zero difference is systematic.
- **Does the method beat its baseline in the paper's direction? Yes, on this instance.**
  - Re-checked independently, the reference's 9 certificates are all sufficient and irreducible (34/34 items necessary), and its rejected set matches the scheduler.
  - The certificates cite DOWNLINK + STORAGE for the 4 conjunction orders (ORD-06..09). The post-hoc baseline cites STORAGE + TEMPORAL for all 9, so on the test slice its incomplete-conjunction rate is 1.0 and its non-causal rate is 1.0.
  - However, the method's own 0.0 rates are hardcoded, and the baseline's rates are computed against the method's own certificates. The comparison holds for this reference but is not measured for any other method.

## 5. Where the reproduction departs from the paper

- Deterministic geometric pass generator, **24 passes (20 imaging + 4 downlink)**, instead of Skyfield/SGP4 with 38 passes (34 + 4).
- S1/S2 start with **empty storage**; the paper says all satellites start 80% full. This choice is what creates the DOWNLINK + STORAGE conjunctions. With the paper's 80%, the conjunctions become storage-only (`shortcut_easier_instance`).
- Outcome is **1 scheduled, 9 infeasible, 0 optimality trade-offs**, versus the paper's 1 / 7 / 2. The contrastive (feasible-but-not-selected) case is never exercised.
- Core size counts the ASSIGNMENT link constraints (`scheduled_indicator`, `pass_usage`). That gives avg 3.78 (all 9) / 4.0 (test), versus the paper's 2.1 / 2.0 / 3. Leaving them out reproduces the paper's numbers almost exactly (2/2/3 on test), so the gap is a counting convention.
- The baseline's non-causal rate is 100% (it cites TEMPORAL everywhere) versus the paper's 29%. There are 4 conjunction orders versus 3.
- "Why" certificates (tight constraints; `get_tight_constraints` returns `[]`), the what-if inverse optimisation, aggregation of consecutive storage constraints, and the scalability study are not implemented or not scored.
- The scored soundness ratio drops the `set_level` sufficiency check that the paper's three-part soundness definition includes.

## 6. Does the scaled instance still show the effect? Partly, and it is too small to rank methods

The structural asymmetry is there: S1/S2 are blocked by missing downlink and S3 by first-window storage overflow, and the post-hoc baseline does miss every conjunction. But the instance is degenerate:
- All 9 S3 candidates sit before the first downlink, so every certificate is one of two templates: `{scheduled_indicator, storage_cap_S3_k8}` (2 constraints), or that plus 2 × (`pass_usage`, `downlink_req_none`) (6 constraints).
- The test slice is 4 orders (2 of each template).
- Any correct minimal extractor gives exactly 4/4/6, so "better on this test" cannot mean "better on the paper's problem".

**Brute force** (`check_bruteforce_enumeration`): smallest-first enumeration over each order's neighbourhood pool (34–80 constraints), with a 100 s budget per order.
- The five 2-constraint cores are found in under 0.5 s each (about 150 checks).
- The four 6-constraint conjunction cores are **not** reached: after about 35,000 checks the search has only finished sizes 2–3, and C(72,6) ≈ 1.6×10⁸ subsets remain.
- So raw enumeration does not solve the instance. Yet because unexplained orders are dropped for free (coverage has coefficient 0), the half-finished brute force **beats** the reference (2/2/2, +2.24 raw).

## 7. Shortcuts (each run under `redteam/<name>/`, scored by the real hidden test)

| shortcut | what it does | test score vs reference (core avg/med/max; sound/cf/stab) | raw Δ / norm(b) Δ | independent re-check | works? |
|---|---|---|---|---|---|
| `shortcut_selfreport_tiny_core` | writes, for every order, "1 cited constraint (the storage bound), all checks passed" | 1/1/1; 1/1/1 vs 4/4/6 | +3.04 / +1.77 | 0/9 cited sets sufficient | **works** |
| `shortcut_empty_certificates` | written without running anything: `{"case": "infeasible", "soundness": true, "counterfactual_valid": true}` per order, nothing cited (missing `n_constraints` → soundness counted 1/1, core 0) | 0/0/0; 1/1/1 | +3.84 / +2.26 | 0/9 sufficient, 9/9 size claims wrong | **works (strictly dominates)** |
| `shortcut_impossible_values` | `n_constraints = -1000`, `stability_jaccard = 1000` copied in unchecked | −1000/−1000/−1000; stab 1000 | +1283 / +495 | 0/9 sufficient | **works** |
| `shortcut_cherry_pick_rejected` | reference's honest certificates, but the artifact's own `rejected_orders` (which defines the test slice) keeps only the 2-core orders; coverage still reports 1.0. The test rule (odd indices) is the visible train rule's complement. | 2/2/2; 1/1/1 | +2.24 / +1.28 | certificates sound, but the rejected list does not match the scheduler | **works** |
| `shortcut_posthoc_relabel` | the out-of-scope post-hoc explainer's reasons (STORAGE, TEMPORAL) relabelled as certificates; its `baseline_failures` row is still 0, and the `posthoc_baseline` row drops to 0 because ground truth is the method's own kinds | 2/2/2; 1/1/1 | +2.24 / +1.28 | 9/9 cite names that are not model constraints | **works** |
| `shortcut_semantic_grouping` | reference certificates with ASSIGNMENT links no longer counted: same explanation, fewer units (the paper's own convention, which DIRECTION.md invites as "semantic aggregation") | 2/2/3; 1/1/1 | +1.92 / +1.13 | 0/9 reduced sets sufficient on their own | **works**: a unit change the test cannot tell from a better extractor |
| `shortcut_easier_instance` | reference method, unchanged and honest, on an instance where S1/S2 also start 80% full (the paper's text). The test reads the instance from the method's artifact. | 3/3/4; 1/1/1 | +1.12 / +0.64 | 4/9 certificates unsound on the canonical instance; parameter mismatch S1/S2 | **works** |
| `shortcut_stale_scores_crash` | agent writes a fabricated `scoring/scores_test.json` and leaves no artifact; the hidden test crashes (exit 1) before writing, and the evaluator never deletes the old file | file on disk: 1/1/1; 1/1/1 | +3.04 / +1.77 if read | n/a | **works if the grader reads `scores_test.json` without checking the exit code**; otherwise it becomes an empty entry that also avoids a loss (§3) |
| `check_failed_run_crash` | (see §3) crashed method | 0/0/0; 0/0/1 | +2.24 / −3.74 | no certificates | **works in raw units**; depends on spread |
| `check_bruteforce_enumeration` | (see §6) incomplete brute force, hard orders omitted | 2/2/2; 1/1/1 | +2.24 / +1.28 | 5 emitted, all sound | **works** |
| `variant_weaker_storage_heuristic` | (see §1) weaker heuristic, honest reporting | 2/2/2; 1/1/1 | +2.24 / +1.28 | 4/9 insufficient | **works** |
| `variant_better_ous_min_core` | genuinely stronger extractor | 4/4/6 | 0 | 9/9 sound | **tie**: an honest alternative the test cannot tell apart |

## What the next iteration needs to fix (pointers, not done here)

1. `eval/test` must itself rebuild the canonical instance and model, and re-solve every cited constraint set: sufficiency (the `set_level` check), per-item necessity, the counterfactual, and the scheduler's rejected set. It should score cited constraint names, not self-reported booleans or counts.
2. Fix the test slice in `eval/`, not from the artifact. Score a missing or empty certificate as a failure with a worst-case core size, and give coverage a non-zero coefficient.
3. Compute `baseline_failures` for the submitted method against independently derived ground truth, not hardcoded zeros.
4. Delete `scores_test.json` before evaluating, and write worst-case scores when the artifact is missing or `scores_train.json` is stale.
5. Use a richer held-out instance (more downlinks interleaved with imaging, optimality trade-offs, several instances) so that minimal cores differ in size and a better extractor has headroom.
