# Why Not? Solver-Grounded Certificates for Explainable Mission Planning

<!-- scope-note -->
> [!NOTE]
> **Not a full reproduction of the paper.** This environment keeps the paper's core problem at a reduced scale so it is easy to run. It measures an AI scientist's idea and how well it is carried out, not the full research loop.

| This paper | Scientist World, the framework this environment belongs to |
|:---:|:---:|
| <a href="https://arxiv.org/abs/2603.00469"><img alt="This paper on arXiv" src="https://img.shields.io/badge/arXiv-2603.00469-b31b1b?logo=arxiv&logoColor=white"></a> | <a href="https://arxiv.org/abs/2611.08478"><img alt="Scientist World on arXiv" src="https://img.shields.io/badge/arXiv-2611.08478-b31b1b?logo=arxiv&logoColor=white"></a> <a href="https://github.com/zlab-princeton/scientist_world"><img alt="Scientist World code" src="https://img.shields.io/badge/Code-Scientist_World-181717?logo=github&logoColor=white"></a> <a href="https://github.com/zlab-princeton/scientist_world_cli"><img alt="Command line code" src="https://img.shields.io/badge/Code-Command_line-181717?logo=github&logoColor=white"></a> |

| **Paper ID** | [2603.00469](https://arxiv.org/abs/2603.00469) |
|:---|:---|
| **Domain** | Explainable AI / Operations Research / Satellite Scheduling |
| **TL;DR** | Earth observation satellite scheduling needs transparent explanations for scheduling decisions. This paper proposes deriving explanations directly from the constraint optimizer's model as verifiable certificates, instead of using post-hoc explanation layers that can misattribute causes. |

## Summary

This paper addresses explainability for integrated Earth observation satellite scheduling, where imaging decisions couple with downlink planning and onboard storage. Operators need to understand why requests were selected, rejected, or what would make rejected requests schedulable. The paper proposes a faithfulness-first approach: every explanation is a **certificate** — a compact subset of constraints from the optimization model itself — rather than a post-hoc rationalization. For rejected orders, this yields minimal infeasible subsets of constraints. For selected orders, it identifies tight constraints and contrastive trade-offs. For what-if queries, it solves an inverse optimization problem to find minimal corrections. Evaluated on a structurally designed test instance, certificates achieve perfect soundness (15/15), counterfactual validity (7/7), and stability (Jaccard=1.0), while a post-hoc baseline produces non-causal attributions in 29% of cases and misses constraint conjunctions in 100% of multi-cause rejections.

## Problem

Earth observation (EO) satellite operators need to understand scheduling decisions: why a request was selected, why it was rejected, and what changes would make a rejected request schedulable. The challenge is that scheduling involves coupled constraints — imaging decisions interact with downlink availability and onboard storage — and these interactions can span multiple constraint types simultaneously.

## The paper's method

The paper proposes **certificate-based explanations** for EO satellite scheduling. Instead of building post-hoc explanation layers that can diverge from the actual optimization model, every explanation is a **certificate** derived directly from the optimization model itself: a compact, verifiable subset of constraints and variable bindings.

## Key results of the paper

- **Soundness**: 15/15 cited-constraint checks passed across 7 infeasibility certificates
- **Counterfactual validity**: 7/7 corrections derived from certificates restore schedulability
- **Stability**: Jaccard similarity = 1.0 across all 28 solver seed pairs
- **Core size**: average 2.1, median 2.0, maximum 3 constraints per certificate
- **Baseline comparison**: 29% non-causal attribution rate, 100% incomplete conjunction rate on multi-cause rejections

## Run it

```bash
pip install sciworld
sw research 2603.00469 --mode innovate --agent claude-code
sw evaluate 2603.00469
```

## More

The full problem statement, method notes, evaluation protocol and reproduction log are in [DETAILS.md](DETAILS.md).

