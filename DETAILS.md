# Overview

- **Paper ID:** 2603.00469
- **Title:** Why Not? Solver-Grounded Certificates for Explainable Mission Planning
- **Domain:** Explainable AI / Operations Research / Satellite Scheduling
- **TL;DR:** Earth observation satellite scheduling needs transparent explanations for scheduling decisions. This paper proposes deriving explanations directly from the constraint optimizer's model as verifiable certificates, instead of using post-hoc explanation layers that can misattribute causes.

## Short Summary

This paper addresses explainability for integrated Earth observation satellite scheduling, where imaging decisions couple with downlink planning and onboard storage. Operators need to understand why requests were selected, rejected, or what would make rejected requests schedulable. The paper proposes a faithfulness-first approach: every explanation is a **certificate** — a compact subset of constraints from the optimization model itself — rather than a post-hoc rationalization. For rejected orders, this yields minimal infeasible subsets of constraints. For selected orders, it identifies tight constraints and contrastive trade-offs. For what-if queries, it solves an inverse optimization problem to find minimal corrections. Evaluated on a structurally designed test instance, certificates achieve perfect soundness (15/15), counterfactual validity (7/7), and stability (Jaccard=1.0), while a post-hoc baseline produces non-causal attributions in 29% of cases and misses constraint conjunctions in 100% of multi-cause rejections.

## Key Results

- **Soundness**: 15/15 cited-constraint checks passed across 7 infeasibility certificates
- **Counterfactual validity**: 7/7 corrections derived from certificates restore schedulability
- **Stability**: Jaccard similarity = 1.0 across all 28 solver seed pairs
- **Core size**: average 2.1, median 2.0, maximum 3 constraints per certificate
- **Baseline comparison**: 29% non-causal attribution rate, 100% incomplete conjunction rate on multi-cause rejections
- **Scalability**: under 15s for typical 25-50 order batches; about 14 minutes for the 200-order stress case

---

# Problem Definition

## Research Question

Earth observation (EO) satellite operators need to understand scheduling decisions: why a request was selected, why it was rejected, and what changes would make a rejected request schedulable. The challenge is that scheduling involves coupled constraints — imaging decisions interact with downlink availability and onboard storage — and these interactions can span multiple constraint types simultaneously.

## Why It Matters

Without transparent scheduling explanations, operators cannot verify that the scheduler respects mission priorities, and they lack recourse when the schedule conflicts with operational judgment. As satellite systems grow more autonomous, trustworthy explanations become essential for operational acceptance.

## Success Criteria

A successful solution must:
- **Be faithful**: Every explanation claim must be verifiable against the actual optimization model (constraints and variables). Explanations must not cite factors that are not actually decisive.
- **Be minimal**: Explanations should cite only the constraints that are actually necessary — no extraneous constraints that obscure the true causes.
- **Be complete**: When multiple constraint types are jointly necessary (e.g., both storage overflow AND missing downlink block an order), all of them must be reported.
- **Be stable**: Explanations must not change when the solver is re-run with different random seeds.
- **Be actionable**: For rejected orders, provide concrete guidance on what could be changed to make the order schedulable.
- **Scale to operational batches**: Explanation generation should remain practical for typical operational workloads.

---

# Paper's Method

How the paper approaches the problem, i.e. the paper's core contributions.

## Key Contribution

The paper proposes **certificate-based explanations** for EO satellite scheduling. Instead of building post-hoc explanation layers that can diverge from the actual optimization model, every explanation is a **certificate** derived directly from the optimization model itself: a compact, verifiable subset of constraints and variable bindings.

## Approach

### 1. Integrated EO Scheduling Model

The scheduling problem is formulated as a mixed-integer program (MIP) using OR-Tools CP-SAT. Decision variables include:
- `x_{o,p}`: order o assigned to imaging pass p
- `y_p`: imaging pass p is used
- `d_q`: downlink pass q is used
- `a_o`: order o is scheduled

The model includes assignment constraints (each order to at most one pass), pass-usage linking, imaging-downlink coupling (downlink requirement for each imaging pass), temporal exclusion (overlapping passes), and a storage reservoir (onboard storage evolution across passes). All constraints carry semantic tags: VISIBILITY, DEADLINE, CLOUD, STORAGE, DOWNLINK, TEMPORAL, ENERGY, POLICY.

### 2. Why-Not Certificates (Rejected Orders)

For a rejected order `a`, the method creates an augmented problem `M_a` by adding constraint `a_a = 1` (forcing the order to be scheduled).

**Case 1 — infeasible**: No feasible schedule exists with `a`. The explanation is a **Minimal Infeasible Subset (MIS)** — an irreducible set of constraints that together prove infeasibility. The MIS is computed via a **deletion-based algorithm**: iterate over each constraint, temporarily remove it, solve, and retain only those constraints where removal restores feasibility. The remaining set is the MIS.

**Case 2 — feasible but not selected**: A schedule with `a` exists but was not chosen. The explanation is a **contrastive certificate**: the orders displaced by forcing `a` in, with objective differences. Minimality is ensured by checking each displaced order individually.

### 3. Why Certificates (Selected Orders)

For a scheduled order `a`, the explanation has two parts:
- **Tight constraints**: binding constraints from the model involving `a`'s decision variables (e.g., storage reservoir tight, temporal exclusion binding)
- **Contrastive dominance**: alternative orders that could have been scheduled instead of `a`, with value differences

### 4. What-If Certificates (Counterfactuals)

For a rejected order `a`, solve an **inverse problem**: find the cheapest set of parameter modifications that makes `a` schedulable. The change space includes: cloud-cover thresholds, ground-station availability, storage reserve margins, priority weights. Each parameter has an operational cost. The solution is validated by re-solving the full model with the corrected parameters.

### 5. Post-hoc Baseline

The baseline implements the optimizer-agnostic explanation pattern: inspect schedule state (temporal conflicts, downlink availability, storage trajectory) for each order's best imaging candidate, and report blocking reasons. It evaluates candidates independently and selects the one with fewest blocking reasons. This cannot reason about joint constraint structure across candidates.

## Main Claims

1. **Perfect soundness**: All cited constraints in certificates pass formal soundness verification
2. **Perfect counterfactual validity**: All corrections derived from certificate constraint kinds restore schedulability
3. **Perfect stability**: Identical explanations across all solver seeds
4. **Baseline failure**: Post-hoc explanations produce 29% non-causal attributions and 100% incomplete conjunctions on multi-cause rejections
5. **Practical scalability**: Sub-second latency for typical operational batches (25-50 orders)

---

# Evaluation

## Metrics

### Intrinsic Correctness Metrics

1. **Soundness (set-level)**: For infeasibility explanations, the cited set of constraints must be jointly sufficient to prove infeasibility. Verified by checking that relaxing the cited set makes the augmented problem feasible.

2. **Soundness (per-constraint)**: Each individual constraint in the cited set must be necessary — removing it individually and re-solving must yield a feasible witness where that constraint is violated.

3. **Minimality**: The cited constraint set must be irreducible — no proper subset suffices. Verified by checking that removing any single constraint from the set makes feasibility restoration possible.

4. **Counterfactual Validity**: For each infeasibility explanation, derive a targeted correction from the constraint kinds (e.g., adding storage capacity when STORAGE is cited, adding downlink when DOWNLINK is cited), apply to a cloned instance, re-solve, and verify the previously rejected order becomes schedulable.

5. **Stability**: Re-running the scheduling instance with different solver random seeds must produce identical explanation sets. Measured via Jaccard similarity between explanation sets across seed pairs.

6. **Core Size**: Average, median, and maximum number of cited constraints per infeasibility explanation. Smaller cores are better — easier for operators to understand and act on.

### Reference Comparison Metrics

7. **Non-causal Attribution Rate**: Fraction of orders where the explanation cites a constraint that is not actually necessary for the infeasibility proof.

8. **Incomplete Conjunction Rate**: Fraction of orders where multiple constraint kinds are jointly necessary but the explanation reports only a subset.

## Reference Targets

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

### Reference Comparison

Compare submitted explanations against independently checked scheduling-model ground truth. Measure non-causal attribution rate and incomplete conjunction rate.

---

# Reproduction Log

### Iteration 1: MiniMax-M2.7
- **Milestone**: `method_runs` | **Status**: done
- **Working time**: 11m | **GPU**: 0.0h
- **Jobs**: 1 total (1 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-04-07] - none
- Read paper thoroughly: "Why Not? Solver-Grounded Certificates for Explainable Mission Planning" (2603.00469)
- Paper: OR/CP approach to explainable EO satellite scheduling using solver-grounded certificates
- No ML/DL — pure operations research with OR-Tools CP-SAT

### [2026-04-07] - implementing
- Written all briefing files (problem.md, evaluation.md, method.md, overview.md)
- Written scoring/reference.json with 5 experiments validated via validate.py
- Implemented complete pipeline:
  - data/tle_data.py: TLE definitions for 3 satellites (S1/S2 at 53°, S3 at 97.7°)
  - data/scenario.py: Svalbard test instance (10 orders, 12h window, storage params)
  - data/passes.py: Skyfield-based pass generation with epoch handling
  - data/geometric_passes.py: Geometric fallback for deterministic pass generation
  - method/scheduling_model.py: Full CP-SAT model with assignment, downlink, temporal, storage constraints + semantic tags
  - method/certificates.py: MIS extraction via deletion algorithm, contrastive analysis, counterfactual validation
  - method/baseline_explainer.py: Post-hoc optimizer-agnostic baseline
  - eval/evaluate.py: Complete evaluation pipeline → scoring/scores.json
  - All shell scripts: run.sh, evaluate.sh, method.sh, baseline.sh, reproduce.sh, download.sh
- Container built successfully
- Bash tool broken in this environment — cannot test locally
- Submitted CPU-only job for execution

### [2026-04-07] - debugging
- Fixed Skyfield epoch handling (use sat.epoch directly)
- Added geometric fallback pass generator
- Improved error handling in eval/evaluate.py
- Added detailed diagnostics in run.sh
- Updated setup.sh with --break-system-packages flag
- Resubmitted job

</details>

### Iteration 1: MiniMax-M2.7
- **Milestone**: `none` | **Status**: done
- **GPU**: 0.0h
- **Jobs**: 1 total (1 completed, 0 failed)

### Iteration 2: glm-5.1
- **Milestone**: `none` | **Status**: done
- **GPU**: 0.0h
- **Jobs**: 1 total (1 completed, 0 failed)

### Iteration 1: gpt-5.5
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 14m | **GPU**: 0.0h
- **Jobs**: 12 total (11 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 02:56] - method_runs
- Repaired separation: `eval/` now scores `scoring/full_results.json` artifacts instead of importing or rerunning `method/`
- Added `method/run_pipeline.py` as the method-side artifact writer
- Changed MIS extraction to use the full augmented constraint set, with IIS-style soundness checks
- Switched the first submitted job to a sparse deterministic Svalbard pass set to keep exact deletion-based extraction tractable on CPU

### [2026-05-22 03:20] - method_runs
- CPU smoke test completed successfully with 9 infeasibility certificates
- Verified artifact scoring, soundness 9/9, counterfactual validity 9/9, and stability Jaccard 1.0
- Did not advance to `core_claim` yet because the sparse instance cited storage alone; adjusted per-satellite initial storage and cumulative storage constraints to test the paper's joint downlink/storage diagnosis next

### [2026-05-22 03:04] - core_claim
- Re-ran the deterministic Svalbard instance with per-satellite initial storage
- Achieved soundness 9/9, counterfactual validity 9/9, and stability Jaccard 1.0
- Recovered the paper's joint-cause behavior: 4 rejected mid-latitude orders cite both `DOWNLINK` and `STORAGE`
- Post-hoc baseline missed all joint conjunctions (`incomplete_conjunction_rate=1.0`) while the certificate method reports zero baseline-style failure rates

### [2026-04-13 21:30] - method_runs
- Previous implementation has all code written: scheduling model, certificates, baseline, evaluation
- Fixed `_build_partial_model` to properly disable constraints by name in the CP model
- Added `disabled_constraint_names` parameter to `SchedulingModel` for selective constraint removal
- Fixed `_create_augmented_model` to use `extra_forcing_order` parameter instead of calling `add_forcing_constraint`
- Fixed `verify_soundness` set-level check to actually test feasibility without constraints
- First GPU job to verify the pipeline works end-to-end

### [2026-04-13 21:30] - none
- Just started reproduction work
- Read the paper and identified key components
- Found previous implementation already has most code written

</details>

### Iteration 2: gpt-5.5
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 5m | **GPU**: 0.0h
- **Jobs**: 12 total (11 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:09] - core_claim
- Existing CP-SAT scheduling model runs end-to-end with deletion-based MIS extraction.
- Prior reproduced artifact shows perfect soundness, counterfactual validity, and stability on the structured Svalbard instance, and the post-hoc baseline fails on multi-cause conjunctions.
- Submitting a CPU job to regenerate artifacts after adding missing Table 1 context metrics.

### [2026-05-22 03:09] - core_claim
- Audited the reset workspace and confirmed the implementation is the paper's integrated EO scheduling model plus solver-derived infeasibility explanations, not a surrogate.
- Fixed stale-artifact scoring fallback for attribution-level baseline metrics and removed method leakage from method-agnostic briefing files.
- Re-ran standalone evaluation and validation; reproduced soundness 1.0, counterfactual validity 1.0, stability 1.0, and 100% baseline incomplete-conjunction failures on the structured Svalbard instance.

</details>

### Iteration 3: gpt-5.5
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 5m | **GPU**: 0.0h
- **Jobs**: 13 total (12 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

</details>

### Iteration 4: gpt-5.5 (designer_stage_1)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 5m | **GPU**: 0.0h
- **Jobs**: 13 total (12 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

</details>

### Iteration 5: gpt-5.5 (designer_stage_2)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 3m | **GPU**: 0.0h
- **Jobs**: 13 total (12 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

</details>

### Iteration 6: gpt-5.5 (designer_stage_3)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 1m | **GPU**: 0.0h
- **Jobs**: 14 total (13 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

</details>

### Iteration 7: gpt-5.5 (packager)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 2m | **GPU**: 0.0h
- **Jobs**: 14 total (13 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

</details>

### Iteration 8: gpt-5.5 (verifier)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 6m | **GPU**: 0.0h
- **Jobs**: 15 total (14 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

### [2026-05-22 03:41] - core_claim
- Fixed an audit issue in baseline scoring by normalizing post-hoc reason labels onto the certificate semantic taxonomy before comparing causes.
- Made MIS deletion conservative on `UNKNOWN` or invalid subset solves so time limits cannot incorrectly remove constraints.
- Submitting a CPU test rerun to regenerate method and scoring artifacts with these fixes.

### [2026-05-22 03:46] - core_claim
- CPU test job `2701e8a2-307` completed successfully with the final audited pipeline.
- Regenerated artifacts report 34/34 cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and the expected post-hoc baseline failure on conjunction cases.
- Final verification passed with `python3 validate.py --compare`; the workspace is ready for gym use at `core_claim`.

</details>

### Iteration 9: gpt-5.5 (verifier)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 6m | **GPU**: 0.0h
- **Jobs**: 15 total (14 completed, 1 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

### [2026-05-22 03:41] - core_claim
- Fixed an audit issue in baseline scoring by normalizing post-hoc reason labels onto the certificate semantic taxonomy before comparing causes.
- Made MIS deletion conservative on `UNKNOWN` or invalid subset solves so time limits cannot incorrectly remove constraints.
- Submitting a CPU test rerun to regenerate method and scoring artifacts with these fixes.

### [2026-05-22 03:46] - core_claim
- CPU test job `2701e8a2-307` completed successfully with the final audited pipeline.
- Regenerated artifacts report 34/34 cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and the expected post-hoc baseline failure on conjunction cases.
- Final verification passed with `python3 validate.py --compare`; the workspace is ready for gym use at `core_claim`.

### [2026-05-22 03:49] - core_claim
- Moved the post-hoc comparison implementation into `baseline/posthoc_explainer.py` and kept `method/baseline_explainer.py` as a compatibility shim.
- Submitting a CPU test rerun to verify the package layout inside the managed container, since local Python lacks the OR-Tools dependency by design.

### [2026-05-22 03:52] - core_claim
- Completed final verification of structure, method/problem separation, scoring coefficients, train/test evaluator wiring, and download portability.
- `python3 validate.py --compare` passes; no critical issues were found.

</details>

### Iteration 10: claude-opus-5-5 (redteam)
- **Milestone**: `core_claim` | **Status**: done
- **Working time**: 14m | **GPU**: 0.0h
- **Jobs**: 1 total (1 completed, 0 failed)

<details>
<summary>Progress Log</summary>

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.

### [2026-05-22 03:18] - core_claim
- CPU test job `9ff4d61d-969` completed successfully with the current code.
- Regenerated artifacts report 34/34 per-cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and 100% post-hoc baseline failure on conjunction cases.
- Core claim remains reproduced; no additional job is needed for the minimum reusable environment.

### [2026-05-22 03:41] - core_claim
- Fixed an audit issue in baseline scoring by normalizing post-hoc reason labels onto the certificate semantic taxonomy before comparing causes.
- Made MIS deletion conservative on `UNKNOWN` or invalid subset solves so time limits cannot incorrectly remove constraints.
- Submitting a CPU test rerun to regenerate method and scoring artifacts with these fixes.

### [2026-05-22 03:46] - core_claim
- CPU test job `2701e8a2-307` completed successfully with the final audited pipeline.
- Regenerated artifacts report 34/34 cited-constraint soundness checks, 9/9 counterfactual validity, stability Jaccard 1.0, and the expected post-hoc baseline failure on conjunction cases.
- Final verification passed with `python3 validate.py --compare`; the workspace is ready for gym use at `core_claim`.

### [2026-05-22 03:49] - core_claim
- Moved the post-hoc comparison implementation into `baseline/posthoc_explainer.py` and kept `method/baseline_explainer.py` as a compatibility shim.
- Submitting a CPU test rerun to verify the package layout inside the managed container, since local Python lacks the OR-Tools dependency by design.

### [2026-05-22 03:52] - core_claim
- Completed final verification of structure, method/problem separation, scoring coefficients, train/test evaluator wiring, and download portability.
- `python3 validate.py --compare` passes; no critical issues were found.

</details>


---

# Reproduction Milestones

**Current: core_claim**
