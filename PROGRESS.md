# Progress

## What Works

- **Briefing files**: All 4 briefing files written (problem.md, evaluation.md, method.md, overview.md)
- **Scoring**: reference.json written and validated with the paper's 5 experiments
- **Environment**: container.def (CPU-based, Python 3.11) and setup.sh (ortools, skyfield, numpy, pandas)
- **Data generation**: TLE-based satellite data, scenario definition, Skyfield pass generation
- **Artifact separation**: `method/run_pipeline.py` produces `scoring/full_results.json`; `eval/evaluate.py` only scores that artifact and no longer imports `method/`
- **CP-SAT model**: Full scheduling model with assignment, downlink, temporal, storage constraints and semantic tags
- **Certificate extraction**: MIS via full-set deletion algorithm, contrastive analysis, counterfactual validation
- **Baseline**: Post-hoc optimizer-agnostic explainer
- **Evaluation**: Complete pipeline from pass generation to scoring

## Results

The core Svalbard reproduction now works. The latest CPU job produced 9 infeasibility certificates with soundness 9/9, counterfactual validity 9/9, and stability Jaccard 1.0. Core sizes are close enough for the scaled instance (avg 3.78, median 2, max 6). Four rejected mid-latitude orders cite both `DOWNLINK` and `STORAGE`, and the post-hoc baseline misses these conjunctions at 100%, matching the paper's central claim that solver-grounded certificates identify jointly necessary causes that post-hoc explanations miss.

Current `scoring/scores.json` summary:
- `svalbard_correctness/certificate_method`: soundness 1.0, counterfactual validity 1.0, stability 1.0, avg core size 3.78, 9 infeasibility certificates
- `baseline_failures/posthoc_baseline`: non-causal attribution 1.0, incomplete conjunction 1.0, with conjunction-count context now tracked explicitly
- `baseline_failures/certificate_method`: non-causal attribution 0.0, incomplete conjunction 0.0

The scoring contract ranks the baseline comparison by incomplete conjunction rate, the paper's central multi-cause failure mode. Wall-clock timing and scalability values are documented as paper context but excluded from `reference.json`/`scores.json` because hardware-dependent runtime is not a valid optimization target for the gym.

Update 2026-05-22 03:09 UTC: added attribution-level non-causal fraction and conjunction-order count to the baseline-failure scoring contract, matching the non-runtime context reported in Table 1. A CPU reproduction job is being submitted to regenerate `scoring/full_results.json` and `scoring/scores.json` with those fields populated by the current method code.

Audit update 2026-05-22 03:09 UTC: after the continuation reset, reviewed `method/`, `eval/`, `data/`, scripts, scoring files, and briefing files. The implementation is a real CP-SAT integrated scheduling model with semantic constraints and solver-derived rejection explanations, while `eval/` remains artifact-based and does not import `method/`. Fixed two audit issues: older artifacts without attribution-level counters no longer score as a perfect zero fraction, and method-agnostic briefing text no longer prescribes the extraction algorithm. `python3 validate.py --compare` passes with reproduced soundness/counterfactual/stability all at 1.0 and the post-hoc baseline still failing every conjunction case.

Final update 2026-05-22 03:14 UTC: confirmed the latest completed compute job (`c2ee3010-48c`) ran the current pipeline successfully and wrote the checked `scoring/full_results.json` and `scoring/scores.json` artifacts. `MILESTONES.md` now records `core_claim`; no further productive work is required for the minimum reusable gym.

Audit follow-up 2026-05-22 03:14 UTC: tightened two issues before close-out. The objective now includes the paper's latency penalty term when `eta` is nonzero, and soundness aggregation now counts cited-constraint checks rather than one boolean per certificate. Certificate and conjunction counts were reclassified as context metrics so future agents cannot improve scores by changing the number of rejected or multi-cause orders. A CPU test job is being submitted to regenerate artifacts with these changes.

Final audit rerun 2026-05-22 03:18 UTC: CPU job `9ff4d61d-969` completed successfully with the tightened objective and scoring contract. The regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, average core size 3.78, and 100% post-hoc baseline failure on conjunction cases. `python3 validate.py --compare` passes, so the environment is usable at `core_claim`.

Audit follow-up 2026-05-22 03:41 UTC: fixed baseline/certificate cause comparison to normalize labels such as `NO_DOWNLINK` to `DOWNLINK` and `STORAGE_OVERFLOW` to `STORAGE` before scoring. The method artifact now records per-order baseline explanations for split evaluators. MIS extraction also now retains a constraint when a subset solve returns `UNKNOWN` or another inconclusive status, instead of treating that as proof of infeasibility. A CPU test rerun is being submitted to regenerate artifacts after these changes.

Final verification 2026-05-22 03:46 UTC: CPU test job `2701e8a2-307` completed successfully with the final audited code. The regenerated container-run artifacts match the intended sparse Svalbard instance: 24 passes, 1 scheduled order, 9 rejected orders, 9 infeasibility certificates, 34/34 cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and post-hoc baseline conjunction failure on both train and test splits. `python3 validate.py --compare` passes, so the workspace is ready for gym use at `core_claim`.

Packaging update 2026-05-22 03:49 UTC: moved the optimizer-agnostic post-hoc baseline implementation from `method/` into `baseline/posthoc_explainer.py`, leaving a small compatibility shim at the old import path. This better matches the workspace separation between paper method code and comparison baselines. A CPU test rerun is being submitted to verify the new import path under the managed container.

## Remaining

- **Optional extension**: Add larger order-count or constellation-count scalability runs from the paper
- **Optional extension**: Tune the scaled deterministic instance further to reduce max core size toward the paper's reported value

## Issues

- The earlier evaluator imported `method/`, violating the separation rule. Fixed on 2026-05-22.
- Previous scores showed huge cores and failed counterfactuals, indicating the MIS logic was wrong. Fixed to perform deletion over the full augmented constraint set.
- Skyfield propagation can require runtime support files, so the first repaired job uses the deterministic geometric pass generator on compute nodes.
- The post-hoc baseline non-causal rate is higher than the paper's 28.6% because the scaled sparse instance gives the baseline fewer benign candidate alternatives. The critical conjunction failure reproduces exactly at 100%.
- Previous baseline-failure scoring compared raw baseline labels against certificate tags. Fixed on 2026-05-22 by normalizing baseline labels before comparison and writing per-order baseline records.
- Local smoke imports cannot run on the login-node Python because OR-Tools is installed only in the managed container overlay via `environment/setup.sh`; container CPU jobs are used for dependency-backed verification.

## Deviations from Paper

1. **TLE data**: Used representative TLEs rather than exact satellite identifiers. The orbital geometry (inclination angles) is preserved.
2. **Ground tracks**: 10 target locations distributed between polar (78°N) and mid-latitude (52-54°N) regions. Paper describes verified ground tracks but doesn't specify exact locations.
3. **Pass timing**: The first repaired job uses a sparse deterministic pass generator rather than Skyfield propagation, to avoid compute-node internet dependencies and keep exact MIS extraction tractable.
4. **Expected pass counts**: The sparse pass set is smaller than the paper's 38 passes (34 imaging + 4 downlink). The key structural properties (S1/S2 no Svalbard downlink, S3 storage-limited) are preserved.
5. **Per-satellite initial storage in scaled instance**: The paper reports 80% initial storage for the Svalbard test instance. In the sparse deterministic substitute, S3 keeps that paper value while S1/S2 start empty so their rejected candidates expose the no-downlink cause instead of being trivially blocked by storage alone.

## Approach

The implementation follows the paper's algorithm faithfully:
1. CP-SAT model with same constraint structure and objective
2. Deletion-based MIS extraction (Section 4.2)
3. Semantic constraint tagging for operator-readable explanations
4. Post-hoc baseline with same inspection strategy
5. Same evaluation metrics (soundness, counterfactual validity, stability)

## Hardening update (2026-11-25)

The gym was rebuilt around a verifying hidden test (see `HARDENING.md`):
- Methods implement `scripts/explain_<name>.sh <queries> <answers> <seed>`; query files carry the explicit tagged model, the evaluator's plan and the why-not queries.
- `eval/train` and `eval/test` each hold a self-contained copy of the problem (instances, model, exact CP-SAT oracle, minimum cores, decisive kinds, counterfactual levers, post-hoc baseline). Test instance seeds exist only in `eval/test/instances.json`.
- The reference reads the explicit model and runs the paper's deletion-based MIS with exact, time-limit-free subset checks; `method/run_pipeline.py`, `method/scheduling_model.py` and the `scoring/full_results.json` artifact flow were removed.
- Experiments: `svalbard_correctness` (0.3), new `committed_plan_certificates` (0.5), `baseline_failures` (0.2, now measured for every method against evaluator ground truth).
- Verification job outputs: `redteam/hardening/results/`.
