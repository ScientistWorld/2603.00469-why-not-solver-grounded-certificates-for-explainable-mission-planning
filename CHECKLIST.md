# Reproduction Checklist

## Briefing
- [x] `briefing/problem.md` (method-agnostic)
- [x] `briefing/evaluation.md` (method-agnostic)
- [x] `briefing/method.md`
- [x] `briefing/overview.md`

## Scoring
- [x] `scoring/reference.json` — paper's reported numbers
- [x] Workspace validated via `python validate.py`
- [x] `scoring/scores.json` — reproduced numbers from method-running smoke test
- [x] `scoring/TARGETS.md` — primary, constraint, and baseline-context targets
- [x] `scoring/CONSTRAINTS.md` — what a scientist must hold fixed
- [x] `scoring/DIRECTION.md` — research direction scope for scientist

## Code
- [x] `eval/train/`, `eval/test/` — self-contained problem copies (instances, tagged model, exact verification) and evaluators
- [x] `eval/evaluate.py` — paper-instance evaluation (scores.json)
- [x] `method/certificates.py`, `method/explain.py` — reference: deletion-based MIS (+ contrastive case) over the explicit model
- [x] `scripts/explain_certificate_method.sh` — method interface used by every evaluator
- [x] `baseline/posthoc_explainer.py` — public copy of the post-hoc baseline (the scored copy lives in eval/)
- [x] `data/` — original canonical-instance generator (TLEs, scenario, geometric/Skyfield passes); documentation only
- [x] `HARDENING.md`, `redteam/hardening/` — hardening report and verification job

## Scripts
- [x] `scripts/evaluate.sh`, `scripts/evaluate_train.sh`, `scripts/evaluate_test.sh`, `scripts/make_train_queries.sh`
- [x] `scripts/reproduce.sh`
- [x] `scripts/download.sh`
- [x] `scripts/baseline.sh`
- [x] `scripts/method.sh`
- [x] `scripts/run.sh`

## Environment
- [x] `environment/container.def` + `environment/setup.sh`

## Milestones
- [x] `method_runs` — executes end-to-end without errors
- [x] `core_claim` — minimum experiment supports central claim
- [ ] `core_claim_plus` — additional settings
- [ ] `secondary_claims`
- [ ] `majority`
- [ ] `near_complete`
- [ ] `full`
