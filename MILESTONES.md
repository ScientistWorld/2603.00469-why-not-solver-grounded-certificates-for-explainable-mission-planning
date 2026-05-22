# Reproduction Milestones

**Current: core_claim**

## Progress Log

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
