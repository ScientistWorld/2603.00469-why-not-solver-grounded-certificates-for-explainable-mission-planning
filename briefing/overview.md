# Overview

- **Paper ID:** 2603.00469
- **Title:** Why Not? Solver-Grounded Certificates for Explainable Mission Planning
- **Domain:** Explainable AI / Operations Research / Satellite Scheduling
- **TL;DR:** Earth observation satellite scheduling needs transparent explanations for scheduling decisions. This paper proposes deriving explanations directly from the constraint optimizer's model as verifiable certificates, instead of using post-hoc explanation layers that can misattribute causes.

## Short Summary

This paper addresses explainability for integrated Earth observation satellite scheduling, where imaging decisions couple with downlink planning and onboard storage. Operators need to understand why requests were selected, rejected, or what would make rejected requests schedulable. The paper proposes a faithfulness-first approach: every explanation is a **certificate** — a compact subset of constraints from the optimization model itself — rather than a post-hoc rationalization. For rejected orders, this yields minimal infeasible subsets of constraints. For selected orders, it identifies tight constraints and contrastive trade-offs. For what-if queries, it solves an inverse optimization problem to find minimal corrections. Evaluated on a structurally designed test instance, certificates achieve perfect soundness (15/15), counterfactual validity (7/7), and stability (Jaccard=1.0), while a post-hoc baseline produces non-causal attributions in 29% of cases and misses constraint conjunctions in 100% of multi-cause rejections.

## Key Results

- **Soundness**: 15/15 cited-constraint checks passed across 7 infeasibility certificates
- **Counterfactual validity**: 7/7 corrections derived from certificates restore schedulability
- **Stability**: Jaccard similarity = 1.0 across all 28 solver seed pairs
- **Core size**: average 2.1, median 2.0, maximum 3 constraints per certificate
- **Baseline comparison**: 29% non-causal attribution rate, 100% incomplete conjunction rate on multi-cause rejections
- **Scalability**: under 15s for typical 25-50 order batches; about 14 minutes for the 200-order stress case
