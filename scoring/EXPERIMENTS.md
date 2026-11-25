# Experiment Overview

Every experiment is scored on held-out instances by an evaluator that runs the
submitted method itself (`scripts/explain_<name>.sh`) and checks each answer
against its own copy of the scheduling model. Nothing the method reports about
its own answers is trusted; only the answer type and the named constraints are
read. A failed or missing run gets the worst value of every metric.

## svalbard_correctness

The paper's setting. Three SAR satellites, of which only one can reach the single
polar ground station, ten orders over twelve hours, with randomised geometry,
storage levels and order sizes. Rejected orders are blocked by missing downlinks,
full onboard storage, timing conflicts, or a combination. The experiment asks
whether the explanation of each impossible order is a correct proof against the
scheduler's own model, how many model constraints it needs, whether the operator
correction it implies actually makes the order schedulable, and whether it stays
the same when the method is rerun with another seed. It also reports how often an
explanation is as short as any correct explanation can be.

## committed_plan_certificates

Re-planning: fourteen orders, sometimes a second mid-latitude station, and the
whole current plan is committed, so each question is why a rejected order cannot
be inserted into the plan that is already fixed. Rejections now involve committed
acquisitions as well as storage, downlink and timing, and most orders admit
several correct explanations of different lengths. Same measurements as
`svalbard_correctness`. This is the experiment where correct methods differ most:
choosing short, actionable explanations among the many correct ones matters here.

## baseline_failures

The paper's comparison with an optimizer-agnostic explainer that inspects the
current plan. On the `svalbard_correctness` instances, the evaluator determines
for each impossible order which kinds of constraint are decisive (lifting all
constraints of that kind makes the order schedulable). An explanation fails when
it names a kind that is not decisive (non-causal attribution) or, for orders with
several decisive kinds, misses one (incomplete conjunction). Both rates are
reported for every submitted method and for the evaluator's own post-hoc baseline,
which is fixed and identical in every run.
