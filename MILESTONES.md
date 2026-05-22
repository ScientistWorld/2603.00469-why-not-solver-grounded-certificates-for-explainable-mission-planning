# Reproduction Milestones

**Current: core_claim**

## Progress Log

### [2026-05-22 03:14] - core_claim
- Verified the implemented CP-SAT integrated EO scheduling model, semantic constraint tags, deletion-based MIS extraction, counterfactual re-solving, stability checks, and post-hoc baseline comparison.
- Latest completed compute job `c2ee3010-48c` ran `scripts/run.sh` successfully with 24 generated passes, 1 scheduled order, 9 rejected orders, and 9 infeasibility certificates.
- Reproduced the paper's central claim on the structured Svalbard instance: certificate explanations passed soundness, counterfactual validity, and stability checks, while the post-hoc baseline missed all multi-cause conjunction cases.

### [2026-05-22 03:14] - core_claim
- Added audit fixes for the latency objective term, per-cited-constraint soundness aggregation, and context-only count metrics.
- Submitting a CPU test rerun to regenerate artifacts with these fixes while preserving the already reached `core_claim` milestone.
