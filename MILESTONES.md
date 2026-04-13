# Reproduction Milestones

**Current: method_runs**

## Progress Log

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