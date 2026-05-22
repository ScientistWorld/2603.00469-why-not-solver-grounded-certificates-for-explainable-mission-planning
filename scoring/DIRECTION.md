# Research Direction

## Research Problem

This benchmark concerns faithful explanations for optimization-based mission
planning. The scientific question is how to explain why satellite imaging orders
were selected or rejected when the decision depends on coupled imaging,
downlink, temporal, and storage constraints.

## Core Contribution

The paper's contribution is to ground explanations in the optimization model
itself, so each explanation can be checked as a certificate over solver
constraints and decision variables. Future work should improve the quality,
coverage, or efficiency of this solver-grounded explanation family.

## Approach Scope

In-scope improvements include better infeasible-subset extraction, more complete
counterfactual correction search, stronger stability handling, improved
semantic aggregation of constraints, and more efficient validation of
certificates.

## Out of Bounds

Post-hoc narrative generation, schedule-state heuristics, or learned models that
predict explanation labels without proving them against the optimization model
are out of scope. Changing the scheduling objective or constraints to make the
instance easier is also out of scope.
