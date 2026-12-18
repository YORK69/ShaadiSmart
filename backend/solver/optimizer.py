"""Core seating optimization engine for ShaadiSmart."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from .models import (
    Guest,
    OptimizationResult,
    SeatingProblem,
    SolverConfig,
    SolverStatus,
    Table,
)
from .scoring import (
    LocalSearchScorer,
    PreparedPreferences,
    build_soft_preference_summary,
    prepare_preferences,
)
from .union_find import UnionFind
from .validation import (
    is_table_eligible_for_guest,
    validate_arrangement,
    validate_problem_inputs,
)


@dataclass(frozen=True)
class _SeatingUnit:
    """Internal atomic group of must-sit-together guests."""

    index: int
    guests: tuple[Guest, ...]
    guest_ids: tuple[str, ...]
    size: int
    eligible_table_indices: tuple[int, ...]
    eligible_table_set: frozenset[int]
    feature_eligible_table_indices: tuple[int, ...]
    family_groups: frozenset[str]


def _elapsed_ms(start_time: float) -> float:
    return round((time.perf_counter() - start_time) * 1000.0, 3)


def _build_units_and_conflicts(
    problem: SeatingProblem,
) -> tuple[list[_SeatingUnit], list[frozenset[int]], str | None]:
    """Merge must-sit-together guests via Union-Find and build conflict graph.

    Returns ``(units, conflicts, contradiction_message)``.
    """
    guest_ids = [g.id for g in problem.guests]
    guest_by_id = {g.id: g for g in problem.guests}
    uf = UnionFind(guest_ids)

    for group in problem.must_sit_together:
        if len(group) < 2:
            continue
        anchor = group[0]
        for other in group[1:]:
            uf.union(anchor, other)

    raw_groups = uf.groups()
    units: list[_SeatingUnit] = []
    unit_of_guest: dict[str, int] = {}

    for u_idx, group_ids in enumerate(raw_groups):
        group_guests = tuple(guest_by_id[gid] for gid in group_ids)
        size = len(group_guests)
        feature_eligible: list[int] = []
        eligible: list[int] = []

        for t_idx, table in enumerate(problem.tables):
            all_eligible = all(
                is_table_eligible_for_guest(guest, table)[0]
                for guest in group_guests
            )
            if all_eligible:
                feature_eligible.append(t_idx)
                if table.capacity >= size:
                    eligible.append(t_idx)

        families = frozenset(
            g.family_group.strip()
            for g in group_guests
            if g.family_group and g.family_group.strip()
        )
        units.append(
            _SeatingUnit(
                index=u_idx,
                guests=group_guests,
                guest_ids=tuple(group_ids),
                size=size,
                eligible_table_indices=tuple(eligible),
                eligible_table_set=frozenset(eligible),
                feature_eligible_table_indices=tuple(feature_eligible),
                family_groups=families,
            )
        )
        for gid in group_ids:
            unit_of_guest[gid] = u_idx

    conflict_sets: list[set[int]] = [set() for _ in units]
    for g1, g2 in problem.must_sit_apart:
        u1 = unit_of_guest[g1]
        u2 = unit_of_guest[g2]
        if u1 == u2:
            if g1 == g2:
                return (
                    units,
                    [],
                    f"Guest '{g1}' cannot be required to sit apart from themselves.",
                )
            return (
                units,
                [],
                f"Contradictory constraints: guests '{g1}' and '{g2}' must sit "
                "together (directly or transitively) and also must sit apart.",
            )
        conflict_sets[u1].add(u2)
        conflict_sets[u2].add(u1)

    return units, [frozenset(c) for c in conflict_sets], None


def _check_static_infeasibility(
    problem: SeatingProblem,
    units: list[_SeatingUnit],
    conflicts: list[frozenset[int]],
) -> str | None:
    """Detect clear, provable infeasibility before running search."""
    total_guests = len(problem.guests)
    total_capacity = sum(t.capacity for t in problem.tables)
    if total_capacity < total_guests:
        return (
            f"Insufficient total table capacity ({total_capacity}) for "
            f"{total_guests} guest(s)."
        )

    max_table_cap = max((t.capacity for t in problem.tables), default=0)

    for unit in units:
        if not unit.feature_eligible_table_indices:
            return (
                f"Seating unit {list(unit.guest_ids)} has no table satisfying its "
                "combined accessibility or table eligibility requirements."
            )
        if not unit.eligible_table_indices:
            if unit.size > max_table_cap:
                return (
                    f"Forced-together group {list(unit.guest_ids)} has size "
                    f"{unit.size}, exceeding maximum table capacity ({max_table_cap})."
                )
            return (
                f"Forced-together group {list(unit.guest_ids)} (size {unit.size}) "
                "has no eligible table with enough capacity."
            )

    # Check units that are restricted to a single eligible table.
    forced_by_table: dict[int, list[_SeatingUnit]] = {}
    for unit in units:
        if len(unit.eligible_table_indices) == 1:
            forced_by_table.setdefault(unit.eligible_table_indices[0], []).append(unit)

    for t_idx, forced_units in forced_by_table.items():
        table = problem.tables[t_idx]
        required_seats = sum(u.size for u in forced_units)
        if required_seats > table.capacity:
            return (
                f"Table '{table.id}' (capacity {table.capacity}) is the only "
                f"eligible table for {required_seats} guest(s)."
            )
        for i, u1 in enumerate(forced_units):
            for u2 in forced_units[i + 1 :]:
                if u2.index in conflicts[u1.index]:
                    return (
                        f"Conflicting units {list(u1.guest_ids)} and "
                        f"{list(u2.guest_ids)} are both only eligible for table "
                        f"'{table.id}'."
                    )

    # Check greedy conflict cliques against the union of their eligible tables.
    ordered_by_degree = sorted(
        units, key=lambda u: (-len(conflicts[u.index]), u.index)
    )
    for start_unit in ordered_by_degree:
        if not conflicts[start_unit.index]:
            continue
        clique: list[_SeatingUnit] = [start_unit]
        candidates = sorted(
            (units[idx] for idx in conflicts[start_unit.index]),
            key=lambda u: (-len(conflicts[u.index]), u.index),
        )
        for cand in candidates:
            if all(cand.index in conflicts[member.index] for member in clique):
                clique.append(cand)
        union_tables: set[int] = set()
        for member in clique:
            union_tables.update(member.eligible_table_indices)
        if len(clique) > len(union_tables):
            return (
                f"A conflict clique of {len(clique)} seating units requires at "
                f"least {len(clique)} distinct tables, but only "
                f"{len(union_tables)} eligible table(s) exist for them."
            )

    return None


def _table_has_conflict(
    unit_idx: int,
    table_units: set[int],
    conflicts: list[frozenset[int]],
) -> bool:
    return not conflicts[unit_idx].isdisjoint(table_units)


def _greedy_construct(
    units: list[_SeatingUnit],
    conflicts: list[frozenset[int]],
    tables: tuple[Table, ...],
    prepared: PreparedPreferences,
    config: SolverConfig,
    rng: random.Random | None,
) -> list[int] | None:
    """Place the most constrained units first using a greedy heuristic."""
    num_units = len(units)
    num_tables = len(tables)
    remaining_cap = [t.capacity for t in tables]
    table_units: list[set[int]] = [set() for _ in range(num_tables)]
    unit_to_table = [-1] * num_units
    family_on_table: dict[int, set[str]] = {t: set() for t in range(num_tables)}

    if rng is None:
        order = sorted(
            units,
            key=lambda u: (
                len(u.eligible_table_indices),
                -len(conflicts[u.index]),
                -u.size,
                u.index,
            ),
        )
    else:
        order = sorted(
            units,
            key=lambda u: (
                len(u.eligible_table_indices),
                -len(conflicts[u.index]) + rng.uniform(-0.75, 0.75),
                -u.size,
                rng.random(),
            ),
        )

    direct = prepared.unit_table_direct_penalty

    for unit in order:
        u_idx = unit.index
        candidates = [
            t_idx
            for t_idx in unit.eligible_table_indices
            if remaining_cap[t_idx] >= unit.size
            and not _table_has_conflict(u_idx, table_units[t_idx], conflicts)
        ]
        if not candidates:
            return None

        scored_candidates: list[tuple[float, int, int]] = []
        for t_idx in candidates:
            fam_overlap = len(unit.family_groups & family_on_table[t_idx])
            soft_score = (
                direct[u_idx][t_idx]
                - fam_overlap * config.family_split_penalty
            )
            # Prefer leaving tighter or cleaner fit secondarily.
            leftover = remaining_cap[t_idx] - unit.size
            if rng is not None:
                soft_score += rng.uniform(0.0, 0.5)
            scored_candidates.append((soft_score, leftover, t_idx))

        scored_candidates.sort()
        if rng is None or len(scored_candidates) == 1:
            chosen_table = scored_candidates[0][2]
        else:
            top_k = min(3, len(scored_candidates))
            # Bias toward the best candidate while keeping exploration alive.
            chosen_table = (
                scored_candidates[0][2]
                if rng.random() < 0.7
                else scored_candidates[rng.randrange(top_k)][2]
            )

        unit_to_table[u_idx] = chosen_table
        remaining_cap[chosen_table] -= unit.size
        table_units[chosen_table].add(u_idx)
        family_on_table[chosen_table].update(unit.family_groups)

    return unit_to_table


def _bounded_exact_search(
    units: list[_SeatingUnit],
    conflicts: list[frozenset[int]],
    tables: tuple[Table, ...],
    prepared: PreparedPreferences,
    config: SolverConfig,
    deadline: float,
) -> tuple[list[int] | None, bool]:
    """Run bounded backtracking with MRV and forward checking.

    Returns ``(unit_to_table_or_none, budget_exhausted)``.
    If ``unit_to_table_or_none`` is ``None`` and ``budget_exhausted`` is ``False``,
    the search proved no valid seating arrangement exists.
    """
    num_units = len(units)
    num_tables = len(tables)
    if config.max_exact_search_nodes == 0 or time.perf_counter() >= deadline:
        return None, True

    assigned = [-1] * num_units
    remaining_cap = [t.capacity for t in tables]
    table_units: list[set[int]] = [set() for _ in range(num_tables)]
    nodes_visited = 0
    budget_exhausted = False
    direct = prepared.unit_table_direct_penalty

    def backtrack(placed_count: int) -> bool:
        nonlocal nodes_visited, budget_exhausted

        if placed_count == num_units:
            return True

        if (
            nodes_visited >= config.max_exact_search_nodes
            or time.perf_counter() >= deadline
        ):
            budget_exhausted = True
            return False

        nodes_visited += 1

        # Forward checking: compute valid tables for every unassigned unit.
        best_unit = -1
        best_domain: list[int] = []
        best_key: tuple[int, int, int, int] | None = None
        forced_size_by_table: dict[int, int] = {}
        forced_units_by_table: dict[int, list[int]] = {}

        for u_idx, unit in enumerate(units):
            if assigned[u_idx] != -1:
                continue

            domain = [
                t_idx
                for t_idx in unit.eligible_table_indices
                if remaining_cap[t_idx] >= unit.size
                and not _table_has_conflict(u_idx, table_units[t_idx], conflicts)
            ]
            domain_len = len(domain)
            if domain_len == 0:
                return False

            if domain_len == 1:
                only_table = domain[0]
                forced_size_by_table[only_table] = (
                    forced_size_by_table.get(only_table, 0) + unit.size
                )
                if forced_size_by_table[only_table] > remaining_cap[only_table]:
                    return False
                prev_forced = forced_units_by_table.setdefault(only_table, [])
                for other_u in prev_forced:
                    if other_u in conflicts[u_idx]:
                        return False
                prev_forced.append(u_idx)

            key = (domain_len, -len(conflicts[u_idx]), -unit.size, u_idx)
            if best_key is None or key < best_key:
                best_key = key
                best_unit = u_idx
                best_domain = domain

        # Order candidate tables by direct preference penalty, then capacity fit.
        unit_obj = units[best_unit]
        best_domain.sort(
            key=lambda t_idx: (
                direct[best_unit][t_idx],
                remaining_cap[t_idx] - unit_obj.size,
                t_idx,
            )
        )

        for t_idx in best_domain:
            assigned[best_unit] = t_idx
            remaining_cap[t_idx] -= unit_obj.size
            table_units[t_idx].add(best_unit)

            if backtrack(placed_count + 1):
                return True

            table_units[t_idx].remove(best_unit)
            remaining_cap[t_idx] += unit_obj.size
            assigned[best_unit] = -1

            if budget_exhausted:
                return False

        return False

    found = backtrack(0)
    if found:
        return assigned, False
    return None, budget_exhausted


def _improve_with_local_search(
    initial_assignment: list[int],
    units: list[_SeatingUnit],
    conflicts: list[frozenset[int]],
    tables: tuple[Table, ...],
    prepared: PreparedPreferences,
    config: SolverConfig,
    deadline: float,
    rng: random.Random | None,
) -> tuple[list[int], float]:
    """Reduce soft preference penalties using valid single-unit moves and swaps."""
    current = list(initial_assignment)
    num_units = len(units)
    num_tables = len(tables)

    remaining_cap = [t.capacity for t in tables]
    table_units: list[set[int]] = [set() for _ in range(num_tables)]
    for u_idx, t_idx in enumerate(current):
        remaining_cap[t_idx] -= units[u_idx].size
        table_units[t_idx].add(u_idx)

    scorer = LocalSearchScorer(prepared, current, config)
    if scorer.total_penalty <= 0.0 or config.max_local_search_steps == 0:
        return current, scorer.total_penalty

    unit_indices = list(range(num_units))

    if num_units <= 25:
        # Small instances: exhaustive best-improvement per step.
        for _ in range(config.max_local_search_steps):
            if scorer.total_penalty <= 0.0 or time.perf_counter() >= deadline:
                break

            if rng is not None:
                rng.shuffle(unit_indices)

            # (kind, a, b, delta)
            best_move: tuple[str, int, int, float] | None = None

            for u_idx in unit_indices:
                if time.perf_counter() >= deadline:
                    break
                u_obj = units[u_idx]
                old_t = current[u_idx]
                for new_t in u_obj.eligible_table_indices:
                    if new_t == old_t or remaining_cap[new_t] < u_obj.size:
                        continue
                    delta = scorer.move_delta(u_idx, old_t, new_t)
                    if delta >= -1e-9:
                        continue
                    if best_move is not None and delta >= best_move[3]:
                        continue
                    if _table_has_conflict(u_idx, table_units[new_t], conflicts):
                        continue
                    best_move = ("move", u_idx, new_t, delta)

            for pos_a in range(num_units):
                if time.perf_counter() >= deadline:
                    break
                u1 = unit_indices[pos_a]
                t1 = current[u1]
                u1_obj = units[u1]

                for pos_b in range(pos_a + 1, num_units):
                    u2 = unit_indices[pos_b]
                    t2 = current[u2]
                    if t1 == t2:
                        continue
                    u2_obj = units[u2]

                    if t2 not in u1_obj.eligible_table_set:
                        continue
                    if t1 not in u2_obj.eligible_table_set:
                        continue
                    if remaining_cap[t1] + u1_obj.size < u2_obj.size:
                        continue
                    if remaining_cap[t2] + u2_obj.size < u1_obj.size:
                        continue

                    delta = scorer.swap_delta(u1, t1, u2, t2)
                    if delta >= -1e-9:
                        continue
                    if best_move is not None and delta >= best_move[3]:
                        continue

                    # Check conflicts excluding the swapped partner at each target table.
                    if any(v != u2 and v in conflicts[u1] for v in table_units[t2]):
                        continue
                    if any(v != u1 and v in conflicts[u2] for v in table_units[t1]):
                        continue
                    best_move = ("swap", u1, u2, delta)

            if best_move is None:
                break

            kind, a, b, _ = best_move
            if kind == "move":
                old_t = current[a]
                current[a] = b
                remaining_cap[old_t] += units[a].size
                remaining_cap[b] -= units[a].size
                table_units[old_t].remove(a)
                table_units[b].add(a)
                scorer.apply_move(a, old_t, b)
            else:
                t1 = current[a]
                t2 = current[b]
                current[a] = t2
                current[b] = t1
                remaining_cap[t1] += units[a].size - units[b].size
                remaining_cap[t2] += units[b].size - units[a].size
                table_units[t1].remove(a)
                table_units[t1].add(b)
                table_units[t2].remove(b)
                table_units[t2].add(a)
                scorer.apply_swap(a, t1, b, t2)

        return current, scorer.total_penalty

    # Larger instances: sweep-based first-improvement avoiding index-0 restarts.
    steps_taken = 0
    while (
        steps_taken < config.max_local_search_steps
        and scorer.total_penalty > 0.0
        and time.perf_counter() < deadline
    ):
        if rng is not None:
            rng.shuffle(unit_indices)

        sweep_improved = False

        # 1. Single-unit move sweep
        for u_idx in unit_indices:
            if (
                steps_taken >= config.max_local_search_steps
                or time.perf_counter() >= deadline
            ):
                break
            u_obj = units[u_idx]
            old_t = current[u_idx]
            for new_t in u_obj.eligible_table_indices:
                if new_t == old_t or remaining_cap[new_t] < u_obj.size:
                    continue
                delta = scorer.move_delta(u_idx, old_t, new_t)
                if delta >= -1e-9:
                    continue
                if _table_has_conflict(u_idx, table_units[new_t], conflicts):
                    continue

                current[u_idx] = new_t
                remaining_cap[old_t] += u_obj.size
                remaining_cap[new_t] -= u_obj.size
                table_units[old_t].remove(u_idx)
                table_units[new_t].add(u_idx)
                scorer.apply_move(u_idx, old_t, new_t)
                steps_taken += 1
                sweep_improved = True
                break

        # 2. Two-unit swap sweep across distinct tables
        for pos_a in range(num_units):
            if (
                steps_taken >= config.max_local_search_steps
                or scorer.total_penalty <= 0.0
                or time.perf_counter() >= deadline
            ):
                break
            u1 = unit_indices[pos_a]
            t1 = current[u1]
            u1_obj = units[u1]

            for pos_b in range(pos_a + 1, num_units):
                if steps_taken >= config.max_local_search_steps:
                    break
                u2 = unit_indices[pos_b]
                t2 = current[u2]
                if t1 == t2:
                    continue
                u2_obj = units[u2]

                if t2 not in u1_obj.eligible_table_set:
                    continue
                if t1 not in u2_obj.eligible_table_set:
                    continue
                if remaining_cap[t1] + u1_obj.size < u2_obj.size:
                    continue
                if remaining_cap[t2] + u2_obj.size < u1_obj.size:
                    continue

                delta = scorer.swap_delta(u1, t1, u2, t2)
                if delta >= -1e-9:
                    continue

                if any(v != u2 and v in conflicts[u1] for v in table_units[t2]):
                    continue
                if any(v != u1 and v in conflicts[u2] for v in table_units[t1]):
                    continue

                current[u1] = t2
                current[u2] = t1
                remaining_cap[t1] += u1_obj.size - u2_obj.size
                remaining_cap[t2] += u2_obj.size - u1_obj.size
                table_units[t1].remove(u1)
                table_units[t1].add(u2)
                table_units[t2].remove(u2)
                table_units[t2].add(u1)
                scorer.apply_swap(u1, t1, u2, t2)
                steps_taken += 1
                sweep_improved = True
                break

        if not sweep_improved:
            break

    return current, scorer.total_penalty


def _materialize_assignments(
    problem: SeatingProblem,
    units: list[_SeatingUnit],
    unit_to_table: list[int],
) -> tuple[dict[str, str], dict[str, tuple[str, ...]]]:
    """Convert unit-level table indices into guest and table assignment maps."""
    raw_guest_table: dict[str, str] = {}
    for u_idx, t_idx in enumerate(unit_to_table):
        table_id = problem.tables[t_idx].id
        for gid in units[u_idx].guest_ids:
            raw_guest_table[gid] = table_id

    assignments = {
        guest.id: raw_guest_table[guest.id] for guest in problem.guests
    }
    by_table: dict[str, list[str]] = {table.id: [] for table in problem.tables}
    for guest in problem.guests:
        by_table[assignments[guest.id]].append(guest.id)

    table_assignments = {tid: tuple(gids) for tid, gids in by_table.items()}
    return assignments, table_assignments


def optimize_seating(
    problem: SeatingProblem,
    config: SolverConfig | None = None,
) -> OptimizationResult:
    """Solve the ShaadiSmart wedding seating optimization problem."""
    start_time = time.perf_counter()
    active_config = config if config is not None else SolverConfig()

    errors, warnings = validate_problem_inputs(problem, active_config)
    if errors:
        return OptimizationResult(
            status=SolverStatus.INVALID_INPUT,
            execution_time_ms=_elapsed_ms(start_time),
            warnings=warnings,
            explanation="Invalid problem input: " + " ".join(errors),
        )

    if len(problem.guests) == 0:
        if len(problem.tables) == 0:
            warnings.append("No guests or tables provided.")
        else:
            warnings.append("No guests provided; returning empty seating arrangement.")
        summary, score = build_soft_preference_summary(
            prepare_preferences((), problem.tables, active_config),
            (),
            active_config,
        )
        return OptimizationResult(
            status=SolverStatus.SUCCESS,
            assignments={},
            table_assignments={t.id: () for t in problem.tables},
            optimization_score=score,
            execution_time_ms=_elapsed_ms(start_time),
            soft_preference_summary=summary,
            warnings=warnings,
            explanation="No guests to seat; returned an empty valid arrangement.",
        )

    units, conflicts, contradiction_msg = _build_units_and_conflicts(problem)
    if contradiction_msg is not None:
        return OptimizationResult(
            status=SolverStatus.INFEASIBLE,
            execution_time_ms=_elapsed_ms(start_time),
            warnings=warnings,
            explanation=contradiction_msg,
        )

    static_infeasible_msg = _check_static_infeasibility(problem, units, conflicts)
    if static_infeasible_msg is not None:
        return OptimizationResult(
            status=SolverStatus.INFEASIBLE,
            execution_time_ms=_elapsed_ms(start_time),
            warnings=warnings,
            explanation=static_infeasible_msg,
        )

    prepared = prepare_preferences(
        [u.guests for u in units], problem.tables, active_config
    )
    deadline = start_time + (active_config.time_budget_ms / 1000.0)
    rng = random.Random(active_config.seed)

    best_unit_to_table: list[int] | None = None
    best_penalty = float("inf")
    greedy_failures = 0
    max_greedy_failures_before_exact = min(active_config.max_restarts, 10)

    for restart_idx in range(active_config.max_restarts):
        if time.perf_counter() >= deadline:
            break
        if (
            best_unit_to_table is None
            and greedy_failures >= max_greedy_failures_before_exact
        ):
            break

        restart_rng = None if restart_idx == 0 else rng
        candidate = _greedy_construct(
            units, conflicts, problem.tables, prepared, active_config, restart_rng
        )
        if candidate is None:
            greedy_failures += 1
            continue

        improved, penalty = _improve_with_local_search(
            candidate,
            units,
            conflicts,
            problem.tables,
            prepared,
            active_config,
            deadline,
            restart_rng,
        )
        if best_unit_to_table is None or penalty < best_penalty - 1e-9:
            best_unit_to_table = improved
            best_penalty = penalty
            if best_penalty <= 0.0:
                break

    # Fall back to bounded exact search when greedy construction found no solution.
    if best_unit_to_table is None:
        exact_solution, budget_exhausted = _bounded_exact_search(
            units, conflicts, problem.tables, prepared, active_config, deadline
        )
        if exact_solution is None:
            if not budget_exhausted:
                return OptimizationResult(
                    status=SolverStatus.INFEASIBLE,
                    execution_time_ms=_elapsed_ms(start_time),
                    warnings=warnings,
                    explanation=(
                        "Exact search explored all valid branches and proved no "
                        "seating arrangement can satisfy all hard constraints."
                    ),
                )
            return OptimizationResult(
                status=SolverStatus.SEARCH_BUDGET_EXHAUSTED,
                execution_time_ms=_elapsed_ms(start_time),
                warnings=warnings,
                explanation=(
                    "No valid seating arrangement was found within the configured "
                    "search budget. Problem feasibility remains unproven."
                ),
            )

        best_unit_to_table, best_penalty = _improve_with_local_search(
            exact_solution,
            units,
            conflicts,
            problem.tables,
            prepared,
            active_config,
            deadline,
            rng,
        )

    assignments, table_assignments = _materialize_assignments(
        problem, units, best_unit_to_table
    )
    validation = validate_arrangement(problem, assignments)
    if not validation.is_valid:
        warnings.append(
            "Internal solver candidate failed independent hard-constraint validation."
        )
        return OptimizationResult(
            status=SolverStatus.SEARCH_BUDGET_EXHAUSTED,
            execution_time_ms=_elapsed_ms(start_time),
            hard_constraint_violations=validation.violations,
            warnings=warnings,
            explanation=(
                "Candidate arrangement failed independent validation and was "
                "rejected to guarantee no invalid arrangement is returned."
            ),
        )

    summary, score = build_soft_preference_summary(
        prepared, best_unit_to_table, active_config
    )
    explanation = (
        f"Seated {len(problem.guests)} guest(s) across {len(problem.tables)} "
        f"table(s) in {len(units)} seating unit(s) with zero hard-constraint "
        f"violations and optimization score {score}/100.0 "
        f"(total penalty {summary.total_penalty})."
    )
    return OptimizationResult(
        status=SolverStatus.SUCCESS,
        assignments=assignments,
        table_assignments=table_assignments,
        optimization_score=score,
        execution_time_ms=_elapsed_ms(start_time),
        hard_constraint_violations=[],
        soft_preference_summary=summary,
        warnings=warnings,
        explanation=explanation,
    )
