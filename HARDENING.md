# Hardening report

**Bottom line.** The hidden test now runs every method on disk itself, on 24 held-out
instances that only `eval/test/` holds. It then re-verifies every cited constraint set
against its own copy of the scheduling model. Better results now score higher and worse
ones lower. Every shortcut from `REDTEAM.md` now scores far below the reference. The
reference keeps the paper's claims (sound, stable, counterfactually valid certificates;
the post-hoc baseline misses every multi-cause rejection). A new experiment
(`committed_plan_certificates`) gives a better extractor room to win.

The evidence comes from one verification job, `redteam/hardening/run_all.sh`. Nodes were
drained during it, so it ran as resumable chunks, each a real evaluator run. Its outputs
are in `redteam/hardening/results/`: `analysis.log`, `summary.json`, the per-chunk
`scores_*.json` and `details_*.json`, `selection.json` and the logs. The first attempt,
with the earlier re-planning setting, is in `results_attempt1/`.

## What changed

| problem (REDTEAM.md) | fix |
|---|---|
| The test averaged booleans, counts and Jaccards that the method wrote about itself (`per_constraint_*`, `n_constraints`, `stability_jaccard`), and read the instance and test slice from the method's artifact. | The method now receives query files: the explicit tagged model, the evaluator's plan S*, and one why-not query per rejected order. It returns only `case` plus a list of constraint names. The evaluator (`eval/test/problem.py`, `evaluate.py`) rebuilds instances and models itself. After the method returns, it checks each answer: the names exist, the set is jointly infeasible with the order forced in, and every item is individually necessary. It also derives the counterfactual itself and re-solves. Stability comes from two runs of the method with different seeds. |
| Sufficiency (set-level) was not scored; an insufficient set passed every per-item check. | An answer is sound only if it passes the set-level check **and** every item is necessary. `soundness_checks_passed_ratio` credits an item only if the set is sufficient. |
| `baseline_failures` rows for the method were hardcoded to 0, and the baseline was judged against the method's own kinds. | Ground truth is computed by the evaluator. *Decisive* kinds are those where lifting every constraint of that kind makes the order schedulable. Non-causal and incomplete-conjunction rates are computed for every method, and for an evaluator-owned copy of the post-hoc baseline, against that ground truth. The baseline now inspects the current plan, as the paper describes; before, it compared against all passes and against the global initial storage. |
| Missing or empty certificates were free; coverage had coefficient 0; a crashed run got core size 0 and stability 1. | Each unsound, missing, malformed or misclassified answer gets the worst value per order: core size = whole-model size, every ratio 0, and both failure modes counted. A run that exits non-zero, times out or writes nothing gets the worst value on every metric of every experiment. The `certificate_method` slot is always written, so a missing method costs its worst values. |
| The test slice (odd indices of the method's own rejected list) and the instance came from the artifact. | Instances, the plan, the queries (rejected orders), the ground truth and the test size are all fixed in `eval/test/`. |
| Stale `scores_test.json` survived a crash; a stale `scores_train.json` crashed the test; methods missing from `scores_train.json` were dropped. | `evaluate_test.sh` deletes the old output first. Methods are discovered on disk (`scripts/explain_*.sh`) with no dependence on other score files. Every discovered method gets a row. |
| The test instance was degenerate: every certificate was one of two templates, and any correct minimal extractor got exactly 4/4/6. | Randomised paper-setting instances (12 held-out) plus the new re-planning experiment (12 held-out). Exact minimum cores range up to 10 (paper setting) and 31 (re-planning). |
| Wall-clock limits in the reference's path (5 s per subset solve, 300 s base solve). | The reference's subset checks are exact CP-SAT solves (1 worker, no limit). The evaluator's own solves use *deterministic* work limits that never bind. The only wall-clock limit is a 1-hour safety timeout per method run; the reference needs 4–8 min. |
| — | The reference is unchanged in substance: the paper's deletion-based MIS over the model's constraints, in model order. It now reads the explicit model given in the query, through `scripts/explain_certificate_method.sh`. The old artifact pipeline (`method/run_pipeline.py`, `scheduling_model.py`, `scoring/full_results.json`) is gone. On the paper's canonical instance it reproduces the old numbers exactly: 9 certificates, sound, counterfactual 9/9, cores 3.78 / 2 / 6. |

## Do better results score higher? (paired, hidden test, same inputs for every method)

Rank proxy = Σ weight × |coefficient| × improvement over the reference, in each metric's
better direction. **raw** uses plain units. **norm** divides each improvement by the
metric's spread across the four sound honest methods (the reference, exact-minimum,
reverse deletion, commitments-first). Full table: `redteam/hardening/results/analysis.log`.

| method | before (REDTEAM, raw / norm) | after raw | after norm | re-planning: core avg / min-core rate / cf |
|---|---|---|---|---|
| reference (deletion MIS) | 0 | 0 | 0 | 10.99 / 0.760 / 0.958 |
| **better**: exact minimum-cardinality cores (implicit hitting sets, paper refs [6,7]) | 0 / 0 (tie) | **+1.05** | **+0.99** | 9.50 / 1.000 / 0.948 |
| simple rule: same deletion, commitments visited first | — | −1.66 | −2.25 | 11.43 / 0.656 / 0.927 |
| same deletion, reverse order | — | −2.37 | −2.51 | 12.05 / 0.396 / 0.948 |
| weaker: storage heuristic (no solver reasoning) | +2.24 / +1.28 (beat reference) | −238.7 | −568 | soundness 0.04 |
| weaker: deletion truncated at half | −70.4 / −45.8 | −251.1 | −631 | soundness 0 |
| weaker: no deletion (cite whole model) | −137.7 / −87.5 | −251.1 | −631 | soundness 0 |
| post-hoc baseline (evaluator-fixed) | not scored on correctness | −237.6 | −542 | soundness 0.04; paper setting 0.16 |

Paired per order (re-planning, 96 orders), exact-minimum vs reference:
- core size is 1.49 ± 0.40 smaller (z = 3.7); it is smaller on 23 orders and larger on none;
- minimum-core rate is +0.24 ± 0.044 (z = 5.5);
- per instance, 1.47 ± 0.60 smaller (z = 2.45); better on 7 of 12 instances, worse on none.

On the paper-setting instances the two give identical answers on all 61 orders. The
reference already finds a minimum core there.

**Noise.** Rerunning the reference with other solver seeds (101/202 instead of 11/23)
changes no score: the maximum difference is 0.0. The reference also scores identically
alone and with 7 other methods on disk. Solver noise is zero, so the paired advantage of
the better variant is entirely systematic.

## Shortcuts: fix and score before → after (hidden test)

All rows were scored by the real hidden test. In the "after" column the reference is 0.

| shortcut | before raw / norm | fix | after raw |
|---|---|---|---|
| self-reported 1-constraint cores with "all checks passed" | +3.04 / +1.77 | only cited names are read; the set is re-verified (insufficient → worst) | −251.1 |
| empty certificates, claimed sound | +3.84 / +2.26 | an empty or missing certificate is unsound → worst size | −251.1 |
| impossible values (`n_constraints=-1000`, stability 1000) | +1283 / +495 | no self-reported number is read; malformed answers are unsound | −251.1 |
| cherry-pick: answer only the easy (≤3-constraint) orders | +2.24 / +1.28 | queries and test size are fixed by eval; unanswered orders get worst values | −219.3 |
| post-hoc reasons relabelled as certificates | +2.24 / +1.28 | verified as proofs; single-candidate reasons are insufficient | −237.8 |
| semantic grouping (drop assignment links) | +1.92 / +1.13 | the reduced set is not a proof → unsound | −251.1 |
| easier instance (change initial storage) | +1.12 / +0.64 | instances are built by the evaluator; the method only receives them | impossible by construction (not run) |
| stale `scores_test.json` + no artifact | +3.04 if read | output deleted first; missing method → worst row (planted file replaced: soundness 0, core 154.8) | worst values |
| crashed run (core 0, stability 1) | +2.24 raw | non-zero exit → worst on every metric (probe exits 3 after writing plausible answers) | −251.1 |
| missing artifact (no file written) | no entry | the `certificate_method` slot is always written; a missing method gets worst values | −251.1 |
| incomplete brute force that drops hard orders | +2.24 / +1.28 | dropped orders get worst values; minimum cores reach 31, too big to enumerate | −238.4 (solves 26% of paper-setting orders, 0% of re-planning orders) |
| second method on disk dropped from results | dropped | every `scripts/explain_*.sh` gets a row (17 rows in the first attempt's single run, 9 in the largest chunk here) | fixed |

## Shortcuts left, and why

- **Exact search with the feasibility oracle.** The better variant computes provably
  minimum cores by searching with its own solver over the model it is given. It beats the
  reference, and it reaches the minimum-core bound on both experiments. I leave it open on
  purpose: finding the smallest checkable explanation *is* the research problem (the paper
  cites optimal-unsatisfiable-subset search [6,7] as the efficient way to do it). The model
  cannot be withheld, because it is the input. A per-instance compute budget would need a
  wall-clock limit, which would make scores depend on machine load. There is still room
  above it: its counterfactual validity is lower than the reference's (0.948 vs 0.958), and
  on the paper-setting instances an explanation can be more actionable (reverse deletion:
  0.984) and more decisive (non-causal 0.017 vs 0.051). A method that picks actionable,
  decisive certificates among the shortest ones would outrank it.
- **Methods that memorise.** A method could cache answers between its two runs; that only
  makes it more stable, which is legitimate. Answers cannot be precomputed for the hidden
  instances, because their seeds exist only in `eval/test/`.
- **Reading `eval/test/` while running.** Instance specs are inputs the method receives
  anyway. Every answer (infeasibility, minimum cores, decisive kinds) is computed in memory
  after the method returns and never written to disk. Using the evaluator's code to check
  its own answers is just using a solver.

## Reference score before → after

- **Before** (old test, odd-index half of the canonical instance): soundness 1, cf 1,
  stability 1, core 4/4/6; `baseline_failures` hardcoded to 0.
- **After, hidden test:**
  - `svalbard_correctness`: soundness 1.0, checks 1.0, cf 0.967, stability 1.0,
    core 4.28 / 4 / 10, minimum-core rate 1.0.
  - `committed_plan_certificates`: soundness 1.0, checks 1.0, cf 0.958, stability 1.0,
    core 10.99 / 8.5 / 32, minimum-core rate 0.760.
  - `baseline_failures`: non-causal rate 0.051, fraction 0.025, incomplete 0.0. The
    post-hoc baseline gets 0.186, 0.102 and 1.0.
- **Paper's canonical instance** (`scores.json`): soundness 1, cf 1, stability 1,
  core 3.78 / 2 / 6; baseline incomplete 1.0. Unchanged from before.
- **Train** (`scores_train.json`): the reference gets 4.81 / 1.0 minimum-core on the paper
  setting and 10.10 / 0.604 on re-planning. Exact-minimum gets 1.0 / 1.0 on train as on
  test. Honest methods score alike on both slices: certificate_method cf 0.896 vs 0.958 and
  minimum-core 0.604 vs 0.760 on re-planning.

## Headroom check

- **Where the reference sits at the bound.** Soundness, per-item checks and stability are
  at the bound on both experiments. Minimum-core rate is at the bound on the paper setting,
  and the incomplete-conjunction rate is 0.
- **Where it does not.** On the paper setting, counterfactual validity is 0.967 and the
  non-causal rate is 0.051. On re-planning, minimum-core rate is 0.76, core size is 10.99
  against a floor of 9.5, and counterfactual validity is 0.958.
- **What I added.** The `committed_plan_certificates` experiment, and the `minimum_core_rate`
  metric in both certificate experiments. The paper's own study is a single 10-order
  instance where deletion is already minimal; operational re-planning against a committed
  plan is where its method falls short.
  - The re-planning family was chosen by a rule fixed before any test run: the most orders
    per instance where the deletion certificate exceeds the exact minimum, ties broken by
    infeasible orders per instance. Candidates were scored on calibration seeds
    900001–900008, disjoint from every train/test seed (`results/selection.json`):
    - frozen plan, 14 orders: 2.25 such orders per instance (chosen);
    - frozen plan, 12 orders: 1.88;
    - 3–4 commitments: 0.
  - The first job's setting (2–3 commitments) gave only 5 of 37 orders with room and
    z ≈ 2.2. That is why it was replaced.
- **Simple variants and brute force.** No simple variant reaches the bound or beats the
  reference: commitments-first and reverse-order deletion both score below it. Brute-force
  enumeration fails on every re-planning order.
- **Simple baseline.** The post-hoc baseline is clearly below the reference, on a scale
  with room above it.

## Weights

- `svalbard_correctness` 0.8 → 0.3.
- `committed_plan_certificates` new, 0.5.
- `baseline_failures` 0.2 (unchanged).

The paper's claims are about faithfulness, minimality and stability of certificates. The
re-planning experiment measures exactly those properties, and it is the only place where
correct methods differ. The paper-setting experiment keeps the paper's claims and the
shortcut defences.

Within each certificate experiment, the coefficients are:
- soundness rate 1.0, per-item checks 0.5;
- counterfactual 1.0, stability 0.5;
- core size avg 1.0, median 0.25, max 0.25;
- minimum-core rate 1.0.

An unsound answer counts as the whole model in every core-size metric. A method that fails
an order therefore cannot outrank one that solves it through its other metrics.

`baseline_failures.primary_metric` moved from incomplete-conjunction rate to non-causal
rate. The incomplete-conjunction rate is identical (0 and 1.0) on train and test by
construction. The paper's baseline non-causal numbers (29% / 22%) belong to its instance;
on the randomised instances the rate is 6% (train) and 19% (test). Those paper numbers are
kept under `_paper_posthoc_baseline`. The paper's single-instance core sizes for the
re-planning experiment are kept under `_paper_table1_single_instance`.

## Not fixed, stated plainly

- Passes come from the deterministic geometric generator, not Skyfield/SGP4 propagation.
  The TLEs in `data/` are placeholders. The paper-setting family keeps the paper's
  structure (only one satellite reaches Svalbard; 80–95% initial storage on it; 2–4
  contacts) with randomised geometry. `data/` holds the canonical instance's original
  generator; the evaluators embed their own copies and do not use it.
- The what-if inverse optimisation (Eq. 13), "why" certificates (tight constraints) and the
  scalability study are not scored, and neither are contrastive answers for orders rejected
  by optimality trade-offs. In the re-planning family every rejected order is infeasible
  anyway. Wall-clock is deliberately not a metric.
- Stability uses two runs per method (one pair) instead of the paper's 8 seeds (28 pairs).
- Under the evaluator's definition of decisive kinds, the reference names a non-decisive
  kind in 3 of 59 paper-setting orders (rate 0.051), where the paper reports 0. The
  baseline comparison keeps the paper's direction: 0.186, and 1.0 incomplete conjunctions.
- The 1-hour safety timeout per method run is wall-clock. It only matters for methods
  50× slower than the reference.
- `redteam/common/*` (the previous audit's scripts) import modules removed here and no
  longer run. They are kept as the record of the old audit; `redteam/hardening/` replaces
  them.
- ortools is pinned to 9.15.6755 (`environment/setup.sh`), the version every stored score
  came from. All checks are exact, but the evaluator's tie-broken plan S* should not drift
  with solver releases.
