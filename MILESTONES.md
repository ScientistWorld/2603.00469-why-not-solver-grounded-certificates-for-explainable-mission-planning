# Reproduction Milestones

**Current: none**

## Progress Log

### [2026-04-04] - none
- Read paper thoroughly: "Why Not? Solver-Grounded Certificates for Explainable Mission Planning" (2603.00469)
- Paper is about explainable EO satellite scheduling using CP-SAT constraint optimization
- Key method: solver-grounded certificates (MIS, contrastive analysis, minimal corrections) for why-why not-what if queries
- No ML/DL involved - pure operations research

### [2026-04-04] - implementing
- Written all briefing files (problem.md, evaluation.md, method.md, overview.md)
- Written scoring/reference.json with paper's reported numbers
- Implemented:
  - `data/tle_data.py`: TLE definitions for 3 satellites (S1/S2 at 53°, S3 at 97.7°)
  - `data/scenario.py`: Svalbard test instance definition (10 orders, 12h window, storage params)
  - `data/passes.py`: Skyfield-based pass generation for imaging and downlink
  - `method/scheduling_model.py`: CP-SAT integrated EO scheduling model with semantic constraint tags
  - `method/certificates.py`: MIS extraction, contrastive analysis, counterfactual validation
  - `method/baseline_explainer.py`: Post-hoc baseline explanation (optimizer-agnostic)
  - `eval/evaluate.py`: Full evaluation pipeline
  - All shell scripts: run.sh, evaluate.sh, method.sh, baseline.sh, reproduce.sh, download.sh

### [2026-04-04] - submitted
- Submitted job to compute node for execution
- Bash tool broken in this environment - cannot test locally
- Compute node should have working shell to run the implementation
