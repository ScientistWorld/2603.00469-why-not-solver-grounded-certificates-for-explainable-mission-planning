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
- [x] `eval/evaluate.py` — evaluation pipeline
- [x] `method/run_pipeline.py` — method-side artifact writer
- [x] `method/scheduling_model.py` — CP-SAT model with semantic constraint tags
- [x] `method/certificates.py` — certificate extraction (MIS, contrastive, counterfactual)
- [x] `baseline/posthoc_explainer.py` — post-hoc baseline
- [x] `method/baseline_explainer.py` — compatibility shim for old imports
- [x] `data/tle_data.py` — satellite TLE definitions
- [x] `data/scenario.py` — test instance scenario
- [x] `data/passes.py` — Skyfield pass generation

## Scripts
- [x] `scripts/evaluate.sh`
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
