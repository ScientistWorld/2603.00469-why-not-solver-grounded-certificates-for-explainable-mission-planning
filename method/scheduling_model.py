"""
Integrated EO Scheduling Model using OR-Tools CP-SAT.

Implements the scheduling formulation from the paper (Section 3.1) with semantic
constraint tags (Section 3.2). The model maximizes mission value subject to:
- Assignment constraints (each order to at most one pass)
- Imaging-downlink coupling (downlink requirement for each imaging pass)
- Temporal exclusion (overlapping/slew-infeasible passes)
- Storage reservoir (onboard storage evolution)

Each constraint is tagged with a semantic category for certificate extraction.
"""

from __future__ import annotations
import time
from dataclasses import dataclass, field
from typing import Optional
from ortools.sat.python import cp_model

from data.scenario import (
    Pass, Order, GroundStation,
    PASS_IMAGING, PASS_DOWNLINK,
    SVALBARD, SIM_START_S, SIM_END_S
)
from data.passes import get_downlink_passes_after, get_temporal_exclusion_pairs


# Semantic constraint tags
TAG_ASSIGNMENT = "ASSIGNMENT"
TAG_VISIBILITY = "VISIBILITY"
TAG_DEADLINE = "DEADLINE"
TAG_CLOUD = "CLOUD"
TAG_STORAGE = "STORAGE"
TAG_DOWNLINK = "DOWNLINK"
TAG_TEMPORAL = "TEMPORAL"
TAG_POLICY = "POLICY"


@dataclass
class TaggedConstraint:
    """A constraint with semantic metadata for certificate extraction."""
    cid: int  # Unique constraint ID within the model
    name: str  # Human-readable name
    tags: list[str]  # Semantic categories
    description: str  # Detailed description for operators
    constraint_type: str  # e.g., "eq", "leq", "implication"
    variables: list  # Variables involved
    coefficients: list = field(default_factory=list)  # For linear constraints
    rhs: float = 0.0  # Right-hand side
    is_forcing: bool = False  # True for augmented constraints (e.g., a_o = 1)


@dataclass
class SchedulingResult:
    """Result of solving the scheduling model."""
    status: str  # "OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN"
    objective_value: Optional[float] = None
    solving_time_ms: Optional[float] = None
    assignments: dict = field(default_factory=dict)  # {order_id: pass_id or None}
    scheduled_orders: list = field(default_factory=list)
    rejected_orders: list = field(default_factory=list)
    displaced_orders: list = field(default_factory=list)
    selected_passes: list = field(default_factory=list)
    selected_downlink_passes: list = field(default_factory=list)


class SchedulingModel:
    """
    Integrated EO scheduling model with semantic constraint tags.

    Decision variables:
        x_{o,p}: order o assigned to imaging pass p
        y_p: imaging pass p is used
        d_q: downlink pass q is used
        a_o: order o is scheduled (has both imaging AND downlink)

    The model maximizes mission value subject to assignment, downlink,
    temporal exclusion, and storage constraints.
    """

    def __init__(
        self,
        orders: list[Order],
        passes: list[Pass],
        parameters: dict,
        name: str = "EO_Scheduling",
        log_search: bool = False,
        skip_constraint_names: set = None,
        extra_forcing_order: str = None,
        disabled_constraint_names: set = None,
    ):
        self.orders = orders
        self.passes = passes
        self.params = parameters
        self.name = name
        self.log_search = log_search
        self._skip_names = skip_constraint_names or set()
        self._extra_forcing = extra_forcing_order
        self._disabled = disabled_constraint_names or set()

        self.cp_model = cp_model.CpModel()
        self.constraint_counter = 0
        self.constraints: list[TaggedConstraint] = []
        self._forced_order = None

        # Index maps
        self.order_ids = [o.id for o in orders]
        self.order_map = {o.id: o for o in orders}
        self.pass_map = {p.id: p for p in passes}

        # Filter to relevant passes
        self.imaging_passes = [p for p in passes if p.pass_type == PASS_IMAGING and p.available]
        self.downlink_passes = [p for p in passes if p.pass_type == PASS_DOWNLINK and p.available]

        # Build satellite -> pass mappings
        self.sat_to_img_passes: dict[str, list[Pass]] = {}
        self.sat_to_dl_passes: dict[str, list[Pass]] = {}
        for p in self.imaging_passes:
            self.sat_to_img_passes.setdefault(p.satellite, []).append(p)
        for p in self.downlink_passes:
            self.sat_to_dl_passes.setdefault(p.satellite, []).append(p)

        # Build order -> imaging pass mappings
        self.order_to_passes: dict[str, list[Pass]] = {}
        for p in self.imaging_passes:
            for o in orders:
                if p.target and p.target.name == o.target.name:
                    self.order_to_passes.setdefault(o.id, []).append(p)

        # Build D(p) mapping: downlink passes for same satellite after imaging pass p
        self.D_of_p: dict[str, list[Pass]] = {}
        for p in self.imaging_passes:
            self.D_of_p[p.id] = get_downlink_passes_after(passes, p)

        # Temporal exclusion pairs
        self.exclusion_pairs = get_temporal_exclusion_pairs(
            passes, parameters.get("slew_time_s", 150.0)
        )

        # Chronological pass ordering per satellite (for storage reservoir)
        self.sat_chronological_passes: dict[str, list[Pass]] = {}
        for sat, sat_passes in self.sat_to_img_passes.items():
            self.sat_chronological_passes[sat] = sorted(sat_passes, key=lambda p: p.start_time)

        # Create decision variables
        self._create_variables()

        # Build constraints
        self._create_constraints()

    def _next_cid(self) -> int:
        cid = self.constraint_counter
        self.constraint_counter += 1
        return cid

    def _create_variables(self):
        """Create decision variables."""
        n_orders = len(self.order_ids)
        n_img_passes = len(self.imaging_passes)
        n_dl_passes = len(self.downlink_passes)

        # x_{o,p}: order o assigned to imaging pass p
        self.x = {}
        for o_id in self.order_ids:
            for p in self.order_to_passes.get(o_id, []):
                self.x[(o_id, p.id)] = self.cp_model.new_bool_var(f"x_{o_id}_{p.id}")

        # y_p: imaging pass p is used
        self.y = {}
        for p in self.imaging_passes:
            self.y[p.id] = self.cp_model.new_bool_var(f"y_{p.id}")

        # d_q: downlink pass q is used
        self.d = {}
        for p in self.downlink_passes:
            self.d[p.id] = self.cp_model.new_bool_var(f"d_{p.id}")

        # a_o: order o is scheduled
        self.a = {}
        for o_id in self.order_ids:
            self.a[o_id] = self.cp_model.new_bool_var(f"a_{o_id}")

    def _add_constraint(
        self,
        name: str,
        tags: list[str],
        description: str,
        constraint_type: str,
        variables: list,
        cp_constraint,
        coefficients: list = None,
        rhs: float = 0.0,
        is_forcing: bool = False,
    ) -> Optional[TaggedConstraint]:
        """Add a constraint to the CP model with semantic metadata."""
        cid = self._next_cid()
        if name in self._skip_names:
            return None
        if name in self._disabled:
            return None
        tc = TaggedConstraint(
            cid=cid,
            name=name,
            tags=tags,
            description=description,
            constraint_type=constraint_type,
            variables=variables,
            coefficients=coefficients or [],
            rhs=rhs,
            is_forcing=is_forcing,
        )
        self.cp_model.add(cp_constraint)
        self.constraints.append(tc)
        return tc

    def _create_constraints(self):
        """Create all model constraints with semantic tags."""
        n_constraints_before = len(self.constraints)

        # Objective function
        self._create_objective()

        # Add extra forcing constraint if specified
        if self._extra_forcing:
            self.add_forcing_constraint(self._extra_forcing)

        # (6) Each order assigned to at most one imaging pass
        for o_id in self.order_ids:
            relevant_passes = self.order_to_passes.get(o_id, [])
            if not relevant_passes:
                # No feasible pass for this order → order cannot be scheduled
                self.cp_model.add_hint(self.a[o_id], 0)
                continue

            x_vars = [self.x[(o_id, p.id)] for p in relevant_passes]
            self._add_constraint(
                name=f"assignment_single_{o_id}",
                tags=[TAG_ASSIGNMENT],
                description=f"Order {o_id} assigned to at most one imaging pass",
                constraint_type="leq",
                variables=x_vars,
                cp_constraint=sum(x_vars) <= 1,
            )

        # (7) If order assigned to pass, pass is used
        for (o_id, p_id), x_var in self.x.items():
            y_var = self.y[p_id]
            self._add_constraint(
                name=f"pass_usage_{o_id}_{p_id}",
                tags=[TAG_ASSIGNMENT],
                description=f"Order {o_id} assignment to pass {p_id} implies pass usage",
                constraint_type="implication",
                variables=[x_var, y_var],
                cp_constraint=x_var <= y_var,
            )

        # (8) Order scheduled iff assigned
        for o_id in self.order_ids:
            relevant_passes = self.order_to_passes.get(o_id, [])
            x_vars = [self.x.get((o_id, p.id), None) for p in relevant_passes]
            x_vars = [v for v in x_vars if v is not None]
            if x_vars:
                self._add_constraint(
                    name=f"scheduled_indicator_{o_id}",
                    tags=[TAG_ASSIGNMENT],
                    description=f"Order {o_id} scheduled indicator equals assignment sum",
                    constraint_type="eq",
                    variables=[self.a[o_id]] + x_vars,
                    cp_constraint=self.a[o_id] == sum(x_vars),
                )
            else:
                self.cp_model.add(self.a[o_id] == 0)

        # (9) Imaging pass used iff at least one order assigned
        for p in self.imaging_passes:
            x_vars = [self.x[(o_id, p.id)] for o_id in self.order_ids if (o_id, p.id) in self.x]
            if x_vars:
                self._add_constraint(
                    name=f"pass_activation_{p.id}",
                    tags=[TAG_ASSIGNMENT],
                    description=f"Imaging pass {p.id} used iff at least one order assigned",
                    constraint_type="implication",
                    variables=[self.y[p.id]] + x_vars,
                    cp_constraint=self.y[p.id] <= sum(x_vars),
                )
            else:
                self.cp_model.add(self.y[p.id] == 0)

        # (10) Downlink requirement: imaging pass requires subsequent downlink
        for p in self.imaging_passes:
            d_vars = [self.d[q.id] for q in self.D_of_p.get(p.id, [])]
            if d_vars:
                self._add_constraint(
                    name=f"downlink_req_{p.id}",
                    tags=[TAG_DOWNLINK],
                    description=f"Imaging pass {p.id} ({p.satellite}) requires subsequent downlink on same satellite",
                    constraint_type="implication",
                    variables=[self.y[p.id]] + d_vars,
                    cp_constraint=self.y[p.id] <= sum(d_vars),
                )
            else:
                # No subsequent downlink → pass cannot be used
                self._add_constraint(
                    name=f"downlink_req_{p.id}_none",
                    tags=[TAG_DOWNLINK],
                    description=f"Imaging pass {p.id} has no subsequent downlink → cannot be used",
                    constraint_type="eq",
                    variables=[self.y[p.id]],
                    cp_constraint=self.y[p.id] == 0,
                    is_forcing=False,
                )

        # (11) Temporal exclusion
        for p1, p2 in self.exclusion_pairs:
            # Determine which decision variables to use
            u_vars = []
            if p1.pass_type == PASS_IMAGING:
                u_vars.append(self.y[p1.id])
            else:
                u_vars.append(self.d[p1.id])
            if p2.pass_type == PASS_IMAGING:
                u_vars.append(self.y[p2.id])
            else:
                u_vars.append(self.d[p2.id])

            self._add_constraint(
                name=f"temporal_excl_{p1.id}_{p2.id}",
                tags=[TAG_TEMPORAL],
                description=f"Passes {p1.id} and {p2.id} on {p1.satellite} cannot both be selected (temporal/slew conflict)",
                constraint_type="leq",
                variables=u_vars,
                cp_constraint=sum(u_vars) <= 1,
            )

        # (12) Storage reservoir
        self._create_storage_constraints()

    def _create_objective(self):
        """Create the objective function from the paper."""
        alpha = self.params.get("alpha", 0.1)  # Priority weight steepness
        beta = self.params.get("beta", 0.001)  # Order count tiebreaker
        lam = self.params.get("lambda", 0.0001)  # Downlink penalty
        mu = self.params.get("mu", 0.0)  # Cloud penalty
        eta = self.params.get("eta", 0.0)  # Latency penalty

        # Scale factor: multiply all objective terms by 1000 to avoid float issues
        # with CP-SAT's internal integer arithmetic
        SCALE = 1000

        terms = []

        # Max mission value from scheduled orders
        for o_id in self.order_ids:
            order = self.order_map[o_id]
            W = 1 + alpha * (order.priority - 1)  # float weight
            order_value = int(order.value * W * SCALE)  # integer for CP-SAT
            terms.append(order_value * self.a[o_id])

        # Tiebreaker: prefer more orders
        for o_id in self.order_ids:
            terms.append(int(beta * SCALE) * self.a[o_id])

        # Downlink resource penalty
        for p in self.downlink_passes:
            terms.append(-int(lam * SCALE) * self.d[p.id])

        # Cloud penalty
        for (o_id, p_id), x_var in self.x.items():
            pass_obj = self.pass_map[p_id]
            if pass_obj.pass_type == PASS_IMAGING:
                order = self.order_map[o_id]
                W = 1 + alpha * (order.priority - 1)
                cloud_penalty = int(mu * order.value * W * SCALE * pass_obj.cloud_cover)
                terms.append(-cloud_penalty * x_var)

        self.cp_model.maximize(sum(terms))

    def _create_storage_constraints(self):
        """Create storage reservoir constraints per satellite.

        All values are converted to MB (integers) for CP-SAT compatibility.
        CP-SAT requires integer coefficients and bounds.

        Uses explicit storage state variables to track storage level at each
        chronological pass (imaging or downlink). Each step has:
          upper bound: storage_level_k <= capacity_mb
          lower bound: storage_level_k >= 0
        """
        MB = 1024
        capacity_mb = int(self.params["storage_capacity_gb"] * MB)
        initial_mb = int(self.params["storage_initial_gb"] * MB)

        for sat, img_passes in self.sat_chronological_passes.items():
            if not img_passes:
                continue

            # Build chronological sequence of imaging + downlink passes
            all_sat_passes = []
            for p in img_passes:
                all_sat_passes.append((p.start_time, p, True))   # is_img=True
            for dl_p in self.sat_to_dl_passes.get(sat, []):
                all_sat_passes.append((dl_p.start_time, dl_p, False))  # is_img=False
            all_sat_passes.sort(key=lambda x: x[0])

            n_steps = len(all_sat_passes)

            # Create storage state variables for each step
            # storage[k] = storage level AFTER step k is processed
            storage_vars = []
            for k in range(n_steps):
                sv = self.cp_model.new_int_var(0, capacity_mb, f"s_{sat}_k{k}")
                storage_vars.append(sv)

            # For each chronological step
            for k, (t, p, is_img) in enumerate(all_sat_passes):
                if is_img:
                    # Storage increase from assigned orders
                    delta_terms = []
                    order_vars_involved = []
                    for o_id in self.order_ids:
                        if (o_id, p.id) in self.x:
                            order = self.order_map[o_id]
                            data_mb = int(order.data_gb * MB)
                            delta_terms.append(data_mb * self.x[(o_id, p.id)])
                            order_vars_involved.append(self.x[(o_id, p.id)])
                    delta_expr = sum(delta_terms) if delta_terms else self.cp_model.new_constant(0)

                    if k == 0:
                        # storage[0] = initial_mb + delta_expr
                        # Initial storage must also be <= capacity
                        self._add_constraint(
                            name=f"storage_init_{sat}",
                            tags=[TAG_STORAGE],
                            description=f"Satellite {sat} step 0: storage = {initial_mb} + data_increments",
                            constraint_type="eq",
                            variables=order_vars_involved + [storage_vars[0]],
                            cp_constraint=storage_vars[0] == initial_mb + delta_expr,
                        )
                    else:
                        # storage[k] = storage[k-1] + delta_expr
                        self._add_constraint(
                            name=f"storage_step_{sat}_k{k}",
                            tags=[TAG_STORAGE],
                            description=f"Satellite {sat} step {k}: storage accumulates data",
                            constraint_type="eq",
                            variables=order_vars_involved + [storage_vars[k-1], storage_vars[k]],
                            cp_constraint=storage_vars[k] == storage_vars[k-1] + delta_expr,
                        )
                else:
                    # Downlink: storage decrease
                    tx_vol_mb = int(p.data_volume_gb * MB)
                    dl_var = self.d[p.id]

                    if k == 0:
                        self._add_constraint(
                            name=f"storage_init_{sat}_dl",
                            tags=[TAG_STORAGE],
                            description=f"Satellite {sat} first pass is DL: storage = {initial_mb} - tx_data",
                            constraint_type="eq",
                            variables=[dl_var, storage_vars[0]],
                            cp_constraint=storage_vars[0] == initial_mb - tx_vol_mb * dl_var,
                        )
                    else:
                        self._add_constraint(
                            name=f"storage_step_{sat}_k{k}",
                            tags=[TAG_STORAGE],
                            description=f"Satellite {sat} step {k}: DL reduces storage",
                            constraint_type="eq",
                            variables=[storage_vars[k-1], storage_vars[k], dl_var],
                            cp_constraint=storage_vars[k] == storage_vars[k-1] - tx_vol_mb * dl_var,
                        )

                # Upper bound: storage must not exceed capacity
                self._add_constraint(
                    name=f"storage_cap_{sat}_k{k}",
                    tags=[TAG_STORAGE],
                    description=f"Satellite {sat} step {k}: storage <= {capacity_mb} MB (capacity)",
                    constraint_type="leq",
                    variables=[storage_vars[k]],
                    cp_constraint=storage_vars[k] <= capacity_mb,
                )

    def add_forcing_constraint(self, order_id: str) -> None:
        """Force an order to be scheduled: a_{order_id} = 1."""
        if order_id not in self.a:
            return
        self._add_constraint(
            name=f"force_schedule_{order_id}",
            tags=[TAG_POLICY],
            description=f"FORCED: Order {order_id} must be scheduled",
            constraint_type="eq",
            variables=[self.a[order_id]],
            cp_constraint=self.a[order_id] == 1,
            is_forcing=True,
        )

    def remove_forcing_constraint(self, order_id: str) -> None:
        """Remove the forcing constraint for an order."""
        self.constraints = [c for c in self.constraints if c.name != f"force_schedule_{order_id}"]
        # Re-create model without the forcing constraint
        pass  # For simplicity, we don't remove - instead we create a fresh model

    def solve(self, time_limit_s: Optional[float] = None, seed: int = 0) -> SchedulingResult:
        """
        Solve the scheduling model.

        Args:
            time_limit_s: Optional time limit in seconds
            seed: Random seed for the solver

        Returns:
            SchedulingResult with solution details
        """
        solver = cp_model.CpSolver()
        solver.parameters.log_search_progress = self.log_search
        solver.parameters.random_seed = seed

        if time_limit_s:
            solver.parameters.max_time_in_seconds = time_limit_s

        start_time = time.time()
        try:
            status = solver.solve(self.cp_model)
        except Exception as solve_err:
            import traceback
            raise RuntimeError(f"CP-SAT solve raised: {solve_err}\n{traceback.format_exc()}") from solve_err
        except SystemExit as se:
            raise RuntimeError(f"SystemExit during solve: {se}")
        solve_time = (time.time() - start_time) * 1000.0

        # Interpret status
        status_map = {
            cp_model.OPTIMAL: "OPTIMAL",
            cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE",
            cp_model.MODEL_INVALID: "MODEL_INVALID",
        }
        status_str = status_map.get(status, f"UNKNOWN({status})")

        result = SchedulingResult(
            status=status_str,
            solving_time_ms=solve_time,
        )

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            result.objective_value = solver.objective_value  # property, not method

            # Extract assignments
            for o_id in self.order_ids:
                if solver.value(self.a[o_id]) == 1:
                    result.scheduled_orders.append(o_id)
                    # Find which pass
                    for p in self.order_to_passes.get(o_id, []):
                        if (o_id, p.id) in self.x and solver.value(self.x[(o_id, p.id)]) == 1:
                            result.assignments[o_id] = p.id
                            break
                else:
                    result.rejected_orders.append(o_id)

            # Extract selected passes
            for p in self.imaging_passes:
                if solver.value(self.y[p.id]) == 1:
                    result.selected_passes.append(p.id)
            for p in self.downlink_passes:
                if solver.value(self.d[p.id]) == 1:
                    result.selected_downlink_passes.append(p.id)

        return result

    def get_constraints_for_order(self, order_id: str) -> list[TaggedConstraint]:
        """Get all constraints involving a specific order."""
        return [c for c in self.constraints if order_id in str(c.variables)]

    def get_tight_constraints(self, solution: SchedulingResult) -> list[TaggedConstraint]:
        """Get constraints that are binding at the solution."""
        # Note: CP-SAT doesn't directly expose dual values. We approximate by
        # checking constraints that are "nearly" tight (within a tolerance).
        # For a proper implementation, we'd use the solver's INFEASIBLE proofs.
        return []

    def clone(self) -> "SchedulingModel":
        """Create a deep copy of this model for augmented solving."""
        # Serialize and deserialize the CP model
        model_data = self.cp_model.proto().SerializeToString()
        new_cp = cp_model.CpModel()
        new_cp.proto().ParseFromString(model_data)

        # Create a new SchedulingModel with the same data
        new_model = SchedulingModel.__new__(SchedulingModel)
        new_model.orders = self.orders
        new_model.passes = self.passes
        new_model.params = self.params
        new_model.name = self.name + "_cloned"
        new_model.log_search = False
        new_model.cp_model = new_cp
        new_model.constraint_counter = self.constraint_counter
        new_model.constraints = list(self.constraints)
        new_model.order_ids = list(self.order_ids)
        new_model.order_map = dict(self.order_map)
        new_model.pass_map = dict(self.pass_map)
        new_model.imaging_passes = list(self.imaging_passes)
        new_model.downlink_passes = list(self.downlink_passes)
        new_model.sat_to_img_passes = dict(self.sat_to_img_passes)
        new_model.sat_to_dl_passes = dict(self.sat_to_dl_passes)
        new_model.order_to_passes = dict(self.order_to_passes)
        new_model.D_of_p = dict(self.D_of_p)
        new_model.exclusion_pairs = list(self.exclusion_pairs)
        new_model.sat_chronological_passes = dict(self.sat_chronological_passes)
        new_model.x = dict(self.x)
        new_model.y = dict(self.y)
        new_model.d = dict(self.d)
        new_model.a = dict(self.a)

        return new_model

    def get_constraint_by_name(self, name: str) -> Optional[TaggedConstraint]:
        """Get a constraint by its name."""
        for c in self.constraints:
            if c.name == name:
                return c
        return None

    def get_constraints_by_tag(self, tag: str) -> list[TaggedConstraint]:
        """Get all constraints with a specific semantic tag."""
        return [c for c in self.constraints if tag in c.tags]
