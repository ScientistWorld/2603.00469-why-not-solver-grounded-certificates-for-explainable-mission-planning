# data/

Original definition of the paper's canonical Svalbard instance: TLE placeholders
(`tle_data.py`), the scenario (`scenario.py`), the deterministic geometric pass
generator (`geometric_passes.py`), optional Skyfield propagation (`passes.py`) and the
generated pass list (`passes.json`).

The evaluators do not import this folder: `eval/train/problem.py` and
`eval/test/problem.py` each embed their own copy of the canonical instance and of the
randomised instance families, so that nothing a method can edit changes how it is scored.
Use `scripts/make_train_queries.sh` to get the exact inputs a method receives.
