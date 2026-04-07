# Reproduction Milestones

**Current: none**

## Progress Log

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
