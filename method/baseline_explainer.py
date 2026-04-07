"""
Post-hoc baseline explainer for satellite scheduling.

This implements the optimizer-agnostic explanation pattern that the paper
compares against. It inspects schedule state (temporal conflicts, downlink
availability, storage trajectory) without access to solver internals,
evaluates each candidate independently, and reports blocking reasons for
the single best candidate.

This approach suffers from the failure modes identified in the paper:
- Non-causal attribution (citing plausible but non-decisive factors)
- Incomplete conjunctions (missing jointly necessary constraints)
- Solver-path dependence (explanations may change with solver seed)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

from data.scenario import Order, Pass
from data.passes import get_downlink_passes_after
from method.scheduling_model import SchedulingModel, SchedulingResult, TAG_DOWNLINK, TAG_STORAGE, TAG_TEMPORAL


@dataclass
class BaselineExplanation:
    """Explanation produced by the post-hoc baseline."""
    order_id: str
    case: str  # "blocked" or "tradeoff"
    blocking_reasons: list = field(default_factory=list)  # e.g., ["NO_DOWNLINK", "STORAGE_OVERFLOW"]
    selected_candidate: Optional[str] = None  # Which imaging pass was selected
    all_candidates: list = field(default_factory=list)  # All candidate passes
    notes: str = ""


class PostHocExplainer:
    """
    Post-hoc explainer for scheduling decisions.

    Evaluates each imaging candidate independently and selects the one
    with fewest blocking reasons. Reports blocking reasons for that candidate.

    This is the "standard" approach used in the literature (argumentation
    frameworks, knowledge graphs, LLM-generated text).
    """

    def __init__(
        self,
        base_model: SchedulingModel,
        orders: list[Order],
        passes: list[Pass],
        parameters: dict,
    ):
        self.base_model = base_model
        self.orders = orders
        self.passes = passes
        self.params = parameters

        # Pre-compute blocking analysis for each (order, pass) pair
        self._build_blocking_cache()

    def _build_blocking_cache(self):
        """Pre-compute blocking analysis for each (order, pass) pair."""
        self.blocking_cache = {}

        for order in self.orders:
            order_id = order.id
            self.blocking_cache[order_id] = {}

            for p in self.passes:
                if p.pass_type != "imaging":
                    continue
                if p.target and p.target.name != order.target.name:
                    continue

                reasons = self._analyze_blocking(order, p)
                self.blocking_cache[order_id][p.id] = reasons

    def _analyze_blocking(self, order: Order, pass_obj: Pass) -> dict:
        """
        Analyze blocking reasons for assigning an order to a specific pass.

        Checks each constraint kind independently:
        - NO DOWNLINK: no subsequent downlink pass on same satellite
        - STORAGE OVERFLOW: storage would exceed capacity
        - TEMPORAL CONFLICT: pass conflicts with already-scheduled passes
        - CLOUD: excessive cloud cover
        """
        reasons = {
            "NO_DOWNLINK": False,
            "STORAGE_OVERFLOW": False,
            "TEMPORAL_CONFLICT": False,
            "CLOUD": False,
            "DEADLINE": False,
        }
        details = {}

        # Check 1: Downlink availability
        dl_passes = get_downlink_passes_after(self.passes, pass_obj)
        if not dl_passes:
            reasons["NO_DOWNLINK"] = True
            details["no_downlink"] = f"No downlink pass after {pass_obj.id} on {pass_obj.satellite}"
        else:
            # Check if any downlink is actually usable (not conflicting)
            usable_dl = []
            for dl in dl_passes:
                conflicts = False
                for other_p in self.passes:
                    if other_p.satellite != pass_obj.satellite:
                        continue
                    if other_p.pass_type == "imaging":
                        # Check if dl conflicts with a scheduled pass
                        if other_p.start_time < dl.end_time and other_p.end_time > dl.start_time:
                            conflicts = True
                            break
                if not conflicts:
                    usable_dl.append(dl)
            if not usable_dl:
                reasons["DOWNLINK_CONFLICT"] = True
                details["downlink_conflict"] = "All potential downlink passes conflict with scheduled passes"

        # Check 2: Storage
        capacity = self.params["storage_capacity_gb"]
        initial = self.params["storage_initial_gb"]
        free = capacity - initial
        order_data = order.data_gb

        if order_data > free:
            reasons["STORAGE_OVERFLOW"] = True
            details["storage"] = f"Order requires {order_data} GB but only {free:.1f} GB free"

        # Check 3: Temporal conflicts
        # Find passes on same satellite that overlap
        for other_p in self.passes:
            if other_p.satellite != pass_obj.satellite:
                continue
            if other_p.id == pass_obj.id:
                continue
            # Check overlap
            if (pass_obj.start_time < other_p.end_time and
                pass_obj.end_time > other_p.start_time):
                reasons["TEMPORAL_CONFLICT"] = True
                details["temporal"] = f"Pass {pass_obj.id} overlaps with {other_p.id}"
                break

        # Check 4: Cloud cover
        if pass_obj.cloud_cover > 0.8:  # Hard threshold
            reasons["CLOUD"] = True
            details["cloud"] = f"Cloud cover {pass_obj.cloud_cover:.1%} exceeds threshold"

        return {"reasons": reasons, "details": details}

    def explain_why_not(self, order_id: str) -> BaselineExplanation:
        """
        Explain why an order was not scheduled.

        Selects the best imaging candidate (fewest blocking reasons) and
        reports those reasons. This is the optimizer-agnostic approach.
        """
        order = next((o for o in self.orders if o.id == order_id), None)
        if order is None:
            return BaselineExplanation(
                order_id=order_id,
                case="unknown",
                notes="Order not found"
            )

        candidates = self.blocking_cache.get(order_id, {})

        if not candidates:
            return BaselineExplanation(
                order_id=order_id,
                case="no_candidates",
                notes="No imaging candidates for this order"
            )

        # Select candidate with fewest blocking reasons
        def count_blocking(c):
            reasons = c["reasons"]
            return sum(1 for v in reasons.values() if v)

        best_pass_id = min(candidates.keys(), key=lambda pid: count_blocking(candidates[pid]))
        best_blocking = candidates[best_pass_id]

        # Extract blocking reasons
        reasons_list = [
            r for r, is_blocked in best_blocking["reasons"].items()
            if is_blocked and r not in ("DOWNLINK_CONFLICT",)
        ]

        return BaselineExplanation(
            order_id=order_id,
            case="blocked",
            blocking_reasons=reasons_list,
            selected_candidate=best_pass_id,
            all_candidates=list(candidates.keys()),
            notes=f"Selected best candidate {best_pass_id} with {len(reasons_list)} blocking reason(s)"
        )


def run_baseline_on_instance(
    orders: list[Order],
    passes: list[Pass],
    parameters: dict,
    rejected_orders: list[str],
    base_result: SchedulingResult,
) -> dict:
    """
    Run post-hoc baseline explanation on all rejected orders.

    Returns explanations and failure mode metrics.
    """
    # Build base model for context
    base_model = SchedulingModel(
        orders=orders,
        passes=passes,
        parameters=parameters,
        name="Base_Scheduling",
        log_search=False,
    )

    explainer = PostHocExplainer(base_model, orders, passes, parameters)

    explanations = {}
    for o_id in rejected_orders:
        explanations[o_id] = explainer.explain_why_not(o_id)

    return {
        "explanations": explanations,
    }
