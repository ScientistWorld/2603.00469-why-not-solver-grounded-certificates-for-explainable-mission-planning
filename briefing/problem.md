# Problem Definition

## Research Question

Earth observation (EO) satellite operators need to understand scheduling decisions: why a request was selected, why it was rejected, and what changes would make a rejected request schedulable. The challenge is that scheduling involves coupled constraints — imaging decisions interact with downlink availability and onboard storage — and these interactions can span multiple constraint types simultaneously.

## Why It Matters

Without transparent scheduling explanations, operators cannot verify that the scheduler respects mission priorities, and they lack recourse when the schedule conflicts with operational judgment. As satellite systems grow more autonomous, trustworthy explanations become essential for operational acceptance.

## Success Criteria

A successful solution must:
- **Be faithful**: Every explanation claim must be verifiable against the actual optimization model (constraints and variables). Explanations must not cite factors that are not actually decisive.
- **Be minimal**: Explanations should cite only the constraints that are actually necessary — no extraneous constraints that obscure the true causes.
- **Be complete**: When multiple constraint types are jointly necessary (e.g., both storage overflow AND missing downlink block an order), all of them must be reported.
- **Be stable**: Explanations must not change when the solver is re-run with different random seeds.
- **Be actionable**: For rejected orders, provide concrete guidance on what could be changed to make the order schedulable.
- **Scale to operational batches**: Explanation generation should remain practical for typical operational workloads.

## The Task in This Gym

The scheduler is fixed: every instance comes with its full scheduling model written out as
an ordered list of named, semantically tagged linear constraints over binary decision
variables, the scheduler's optimal plan, and one why-not query per rejected order. A
solution is a program that answers those queries. For an order that no feasible plan can
include, the answer names the model constraints that explain why. The answers are checked
against the model by the evaluator, on instances the solution has never seen, so an answer
only counts if the named constraints really are a proof. Among correct answers, shorter
explanations, explanations whose implied operator fix actually works, explanations that do
not change between runs, and explanations that name only decisive causes score higher.

Two kinds of instance are used: the paper's setting (a polar ground station that only one of
three satellites can reach, so rejections stem from missing downlinks and full storage), and
re-planning instances where the current plan is committed and the question is why an order
cannot be inserted into it. See `briefing/evaluation.md` for the exact interface and metrics.
