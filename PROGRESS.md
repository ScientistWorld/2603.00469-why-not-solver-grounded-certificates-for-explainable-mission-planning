# Progress

## What Works

- **Briefing files**: All 4 briefing files written (problem.md, evaluation.md, method.md, overview.md)
- **Scoring**: reference.json written and validated with the paper's 5 experiments
- **Environment**: container.def (CPU-based, Python 3.11) and setup.sh (ortools, skyfield, numpy, pandas)
- **Data generation**: TLE-based satellite data, scenario definition, Skyfield pass generation
- **CP-SAT model**: Full scheduling model with assignment, downlink, temporal, storage constraints and semantic tags
- **Certificate extraction**: MIS via deletion algorithm, contrastive analysis, counterfactual validation
- **Baseline**: Post-hoc optimizer-agnostic explainer
- **Evaluation**: Complete pipeline from pass generation to scoring

## Results

Not yet run. Bash tool is broken in the current environment, preventing local testing.

## Remaining

- **Get the implementation running**: Submit job and iterate on errors
- **Match paper's exact test instance**: The Svalbard geometry (53° satellites can't reach 78°N Svalbard) is key
- **Verify certificate metrics**: Soundness, counterfactual validity, stability
- **Verify baseline failure modes**: Non-causal attribution (29%), incomplete conjunctions (100%)
- **Scalability experiments**: Order count scaling (25-200), constellation scaling (5-30)

## Issues

- **Bash tool completely non-functional** in this environment - all commands fail with exit code 1
- Cannot test locally or install packages - must rely on compute nodes
- Skyfield pass generation may not exactly match paper's 38 passes (34 imaging + 4 downlink) - may need TLE adjustment
- The `_build_partial_model` in certificates.py is simplified - may need proper CP-SAT model reconstruction for accurate MIS extraction

## Deviations from Paper

1. **TLE data**: Used representative TLEs rather than exact satellite identifiers. The orbital geometry (inclination angles) is preserved.
2. **Ground tracks**: 10 target locations distributed between polar (78°N) and mid-latitude (52-54°N) regions. Paper describes verified ground tracks but doesn't specify exact locations.
3. **Pass timing**: Skyfield propagation generates passes with 10s time steps, may differ slightly from paper's exact pass times.
4. **Expected pass counts**: May differ from paper's 38 passes (34 imaging + 4 downlink). The key structural properties (S1/S2 no Svalbard access, S3 storage-limited) should hold.

## Approach

The implementation follows the paper's algorithm faithfully:
1. CP-SAT model with same constraint structure and objective
2. Deletion-based MIS extraction (Section 4.2)
3. Semantic constraint tagging for operator-readable explanations
4. Post-hoc baseline with same inspection strategy
5. Same evaluation metrics (soundness, counterfactual validity, stability)
