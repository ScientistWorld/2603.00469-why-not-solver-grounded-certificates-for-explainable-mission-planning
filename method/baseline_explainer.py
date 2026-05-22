"""Compatibility shim for the post-hoc baseline implementation.

The baseline belongs in ``baseline/`` so future agents can distinguish paper
method code from comparison methods. Existing scripts that import the old path
continue to work through this re-export.
"""

from baseline.posthoc_explainer import BaselineExplanation, PostHocExplainer, run_baseline_on_instance

__all__ = ["BaselineExplanation", "PostHocExplainer", "run_baseline_on_instance"]
