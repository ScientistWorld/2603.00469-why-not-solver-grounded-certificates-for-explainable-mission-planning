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

### [2026-11-25] - core_claim
- Hardening (final iteration): the hidden test now runs every method on disk on 24 held-out instances and re-verifies every cited constraint set against its own model (sufficiency, per-item necessity, counterfactual, stability); failures get worst values.
- Reference (deletion-based MIS, paper Section 4.2) on the paper's canonical instance: 9 sound certificates, counterfactual 9/9, stability 1.0, cores 3.78 / 2 / 6; post-hoc baseline incomplete on every multi-cause order. Held-out: soundness 1.0 on 157 infeasible orders.
- New `committed_plan_certificates` experiment gives headroom: exact minimum cores beat the reference (z = 3.7 per order); every shortcut from REDTEAM.md now scores far below the reference. Details in HARDENING.md.
