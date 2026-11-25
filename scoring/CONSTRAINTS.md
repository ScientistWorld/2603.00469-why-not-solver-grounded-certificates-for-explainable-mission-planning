# Scientist Constraints

## Interface

- A method is `scripts/explain_<name>.sh <queries_dir> <answers_dir> <seed>`; the method
  under test is `scripts/explain_certificate_method.sh`. It reads the query files and writes
  one answer file per query file (format in `briefing/evaluation.md`).
- Only `case` and the list of cited constraint names are read. Self-reported sizes, flags or
  checks are ignored; extra fields are allowed but worthless.
- A run must exit 0 within the safety limit (1 hour per run; the reference needs a few
  minutes). Any failure scores the worst value on every metric.

## Fixed by the evaluator (do not modify)

- `eval/` (instances, model construction, reference plan, queries, verification, the
  counterfactual levers, ground truth, the post-hoc baseline, metrics) and
  `scripts/evaluate_*.sh`. The held-out instances exist only in `eval/test/`.
- The scheduling model: names, tags and meaning of every constraint. A method explains the
  model it is given; it may not change the instance, the plan or the constraints.
- The metric definitions, weights and coefficients in `scoring/reference.json`.

## Allowed

- Any algorithm that produces the answers, using any solver available in the container,
  provided it reads only the query files it is given (plus its own code and data).
- Developing against the visible train instances (`scripts/make_train_queries.sh`,
  `scripts/evaluate_train.sh`) and against more instances of the same families generated
  with the train-slice generator.

## Compliance Checklist

- [ ] `eval/` and `scripts/evaluate_*.sh` are unchanged
- [ ] the method reads only its query directory and writes only its answer directory
- [ ] answers name constraints of the given model; nothing about the instance is altered
- [ ] the method finishes well inside the safety limit and exits 0
