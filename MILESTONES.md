# Reproduction Milestones

**Current: core_claim**

## Progress Log

### [2026-05-22 03:09] - core_claim
- Existing CP-SAT scheduling model runs end-to-end with deletion-based MIS extraction.
- Prior reproduced artifact shows perfect soundness, counterfactual validity, and stability on the structured Svalbard instance, and the post-hoc baseline fails on multi-cause conjunctions.
- Submitting a CPU job to regenerate artifacts after adding missing Table 1 context metrics.

### [2026-05-22 03:09] - core_claim
- Audited the reset workspace and confirmed the implementation is the paper's integrated EO scheduling model plus solver-derived infeasibility explanations, not a surrogate.
- Fixed stale-artifact scoring fallback for attribution-level baseline metrics and removed method leakage from method-agnostic briefing files.
- Re-ran standalone evaluation and validation; reproduced soundness 1.0, counterfactual validity 1.0, stability 1.0, and 100% baseline incomplete-conjunction failures on the structured Svalbard instance.
