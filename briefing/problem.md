# Problem Definition

What problem does this paper address? Write this so that someone with no knowledge of the paper can understand what needs to be solved and how success is measured.

Do NOT describe the paper's method or solution here — only the problem itself. Think about if a future scientist agent try to solve this problem from scratch without knowing what approach the paper took. If you leak the solution, you compromise the benchmark.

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
- **Scale to operational batches**: Certificate extraction must complete in reasonable time (under 15 seconds) for typical operational workloads.
