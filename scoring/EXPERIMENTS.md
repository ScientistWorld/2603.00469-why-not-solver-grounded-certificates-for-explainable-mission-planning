# Experiment Overview

## svalbard_correctness

Evaluates whether rejected orders in the structured Svalbard scheduling instance
receive explanations that are faithful to the scheduler, remain small enough to
inspect, become valid under the proposed operational changes, and do not vary
across solver seeds.

## baseline_failures

Compares the explanation outputs against an optimizer-agnostic baseline on the
same rejected orders, measuring whether the baseline adds non-causal reasons or
misses necessary multi-cause diagnoses. It also records the attribution-level
non-causal fraction and the number of multi-cause cases so future agents can
interpret rates against their denominators.
