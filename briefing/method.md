# Paper's Method

How the paper approaches the problem, i.e. the paper's core contributions.

## Key Contribution

The paper proposes **certificate-based explanations** for EO satellite scheduling. Instead of building post-hoc explanation layers that can diverge from the actual optimization model, every explanation is a **certificate** derived directly from the optimization model itself: a compact, verifiable subset of constraints and variable bindings.

## Approach

### 1. Integrated EO Scheduling Model

The scheduling problem is formulated as a mixed-integer program (MIP) using OR-Tools CP-SAT. Decision variables include:
- `x_{o,p}`: order o assigned to imaging pass p
- `y_p`: imaging pass p is used
- `d_q`: downlink pass q is used
- `a_o`: order o is scheduled

The model includes assignment constraints (each order to at most one pass), pass-usage linking, imaging-downlink coupling (downlink requirement for each imaging pass), temporal exclusion (overlapping passes), and a storage reservoir (onboard storage evolution across passes). All constraints carry semantic tags: VISIBILITY, DEADLINE, CLOUD, STORAGE, DOWNLINK, TEMPORAL, ENERGY, POLICY.

In this gym the model is part of the problem: the evaluator builds it and hands it to the
method as an explicit list of named, tagged constraints (see `briefing/evaluation.md`). The
reference implementation (`method/certificates.py`, entry point `method/explain.py`, run by
`scripts/explain_certificate_method.sh`) works on that list.

### 2. Why-Not Certificates (Rejected Orders)

For a rejected order `a`, the method creates an augmented problem `M_a` by adding constraint `a_a = 1` (forcing the order to be scheduled).

**Case 1 — infeasible**: No feasible schedule exists with `a`. The explanation is a **Minimal Infeasible Subset (MIS)** — an irreducible set of constraints that together prove infeasibility. The MIS is computed via a **deletion-based algorithm**: iterate over each constraint, temporarily remove it, solve, and retain only those constraints where removal restores feasibility. The remaining set is the MIS. The reference visits the constraints once, in the order the model lists them, and decides every subset with an exact CP-SAT solve (one worker, no time limit, one enforcement literal per constraint so a subset check is a solve under assumptions). The result is irreducible but not necessarily the smallest infeasible subset.

**Case 2 — feasible but not selected**: A schedule with `a` exists but was not chosen. The explanation is a **contrastive certificate**: the orders displaced by forcing `a` in, with objective differences. Minimality is ensured by checking each displaced order individually.

### 3. Why Certificates (Selected Orders)

For a scheduled order `a`, the explanation has two parts:
- **Tight constraints**: binding constraints from the model involving `a`'s decision variables (e.g., storage reservoir tight, temporal exclusion binding)
- **Contrastive dominance**: alternative orders that could have been scheduled instead of `a`, with value differences

### 4. What-If Certificates (Counterfactuals)

For a rejected order `a`, solve an **inverse problem**: find the cheapest set of parameter modifications that makes `a` schedulable. The change space includes: cloud-cover thresholds, ground-station availability, storage reserve margins, priority weights. Each parameter has an operational cost. The solution is validated by re-solving the full model with the corrected parameters.

### 5. Post-hoc Baseline

The baseline implements the optimizer-agnostic explanation pattern: inspect schedule state (temporal conflicts, downlink availability, storage trajectory) for each order's best imaging candidate, and report blocking reasons. It evaluates candidates independently and selects the one with fewest blocking reasons. This cannot reason about joint constraint structure across candidates.

## Main Claims

1. **Perfect soundness**: All cited constraints in certificates pass formal soundness verification
2. **Perfect counterfactual validity**: All corrections derived from certificate constraint kinds restore schedulability
3. **Perfect stability**: Identical explanations across all solver seeds
4. **Baseline failure**: Post-hoc explanations produce 29% non-causal attributions and 100% incomplete conjunctions on multi-cause rejections
5. **Practical scalability**: Sub-second latency for typical operational batches (25-50 orders)
