# Research Direction

## Research Problem

Faithful explanations for optimization-based mission planning: why was a satellite
imaging order rejected, when the decision depends on coupled imaging, downlink,
temporal, storage and policy constraints?

## Core Contribution

The paper grounds every explanation in the optimization model itself, so each
explanation is a certificate that can be checked against the solver's constraints.
Future work should improve the quality of such checkable explanations.

## Where There Is Room

- **Compactness among correct explanations.** On re-planning instances an order usually
  has many correct explanations of different lengths; the reference finds the shortest
  one for about three quarters of them.
- **Actionability.** The operator correction implied by an explanation does not always
  make the order schedulable, even when another correct explanation's correction would.
- **Decisiveness.** An explanation can name a kind of constraint that is not decisive
  for the order while another correct explanation names only decisive kinds.
- **Stability.** Explanations must not change with the solver seed.

These goals can conflict (the shortest explanation is not always the most actionable);
the score combines them with the coefficients in `scoring/reference.json`.

## Out of Bounds

Post-hoc narrative generation, schedule-state heuristics or learned predictors whose
answers are not proofs against the model (they fail verification and score the worst
values); changing the scheduling model, the instances or the evaluator; reading anything
other than the query files at test time.
