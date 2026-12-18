"""Automated tests for the ShaadiSmart Phase 2 seating optimization engine."""

from __future__ import annotations

from solver import (
    Guest,
    SeatingProblem,
    SolverConfig,
    SolverStatus,
    Table,
    UnionFind,
    optimize_seating,
    validate_arrangement,
)


def _assert_valid_success(problem: SeatingProblem, result) -> None:
    """Verify status is success and independent validation passes cleanly."""
    assert result.status == SolverStatus.SUCCESS, result.explanation
    assert result.hard_constraint_violations == []
    assert result.execution_time_ms >= 0.0
    assert result.soft_preference_summary is not None
    assert 0.0 <= result.optimization_score <= 100.0
    assert result.explanation

    report = validate_arrangement(problem, result.assignments)
    assert report.is_valid, f"Independent validation failed: {report.violations}"


def test_union_find_merges_transitively() -> None:
    uf = UnionFind(["a", "b", "c", "d"])
    uf.union("a", "b")
    uf.union("b", "c")
    assert uf.find("a") == uf.find("c")
    assert uf.find("a") != uf.find("d")
    assert uf.groups() == [["a", "b", "c"], ["d"]]


def test_basic_valid_seating() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="Asha", family_group="Bride"),
            Guest(id="g2", name="Vikram", family_group="Bride"),
            Guest(id="g3", name="Neha", family_group="Groom"),
            Guest(id="g4", name="Arjun", family_group="Groom"),
        ],
        tables=[
            Table(id="t1", name="Marigold", capacity=2, area="Stage"),
            Table(id="t2", name="Rose", capacity=2, area="Garden"),
        ],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert len(result.assignments) == 4
    assert result.assignments["g1"] == result.assignments["g2"]
    assert result.assignments["g3"] == result.assignments["g4"]
    assert result.optimization_score == 100.0


def test_empty_guests_returns_clean_success() -> None:
    problem = SeatingProblem(
        guests=[],
        tables=[Table(id="t1", name="Head Table", capacity=6)],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert result.assignments == {}
    assert result.warnings


def test_capacity_limits_respected() -> None:
    problem = SeatingProblem(
        guests=[Guest(id=f"g{i}", name=f"Guest {i}") for i in range(1, 10)],
        tables=[
            Table(id="t1", name="T1", capacity=3),
            Table(id="t2", name="T2", capacity=3),
            Table(id="t3", name="T3", capacity=3),
        ],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    for table in problem.tables:
        assert len(result.table_assignments[table.id]) <= table.capacity


def test_must_sit_together_transitive_groups() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="Priya"),
            Guest(id="g2", name="Rahul"),
            Guest(id="g3", name="Simran"),
            Guest(id="g4", name="Dev"),
            Guest(id="g5", name="Tara"),
        ],
        tables=[
            Table(id="t1", name="Small", capacity=2),
            Table(id="t2", name="Large", capacity=3),
        ],
        must_sit_together=[("g1", "g2"), ("g2", "g3")],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert result.assignments["g1"] == result.assignments["g2"] == result.assignments["g3"]
    assert result.assignments["g1"] == "t2"


def test_must_sit_apart_constraints() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="Rival A"),
            Guest(id="g2", name="Rival B"),
            Guest(id="g3", name="Rival C"),
            Guest(id="g4", name="Neutral"),
        ],
        tables=[
            Table(id="t1", name="T1", capacity=2),
            Table(id="t2", name="T2", capacity=2),
            Table(id="t3", name="T3", capacity=2),
        ],
        must_sit_apart=[("g1", "g2"), ("g2", "g3"), ("g1", "g3")],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert len({result.assignments["g1"], result.assignments["g2"], result.assignments["g3"]}) == 3


def test_accessibility_restrictions_and_combined_unit_requirements() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="Dadi", accessibility_requirements=["Wheelchair"]),
            Guest(id="g2", name="Nana", accessibility_requirements=["quiet"]),
            Guest(id="g3", name="Karan"),
            Guest(id="g4", name="Zoya"),
        ],
        tables=[
            Table(id="t1", name="Near Band", capacity=4, accessibility_features=["wheelchair"]),
            Table(id="t2", name="Quiet Lawn", capacity=4, accessibility_features=["quiet"]),
            Table(
                id="t3",
                name="Accessible Corner",
                capacity=2,
                accessibility_features=["wheelchair", "quiet"],
            ),
        ],
        must_sit_together=[("g1", "g2")],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert result.assignments["g1"] == "t3"
    assert result.assignments["g2"] == "t3"


def test_conflicting_constraints_proven_infeasible() -> None:
    # Transitive together (g1-g2-g3) conflicts with apart (g1, g3).
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="A"),
            Guest(id="g2", name="B"),
            Guest(id="g3", name="C"),
        ],
        tables=[
            Table(id="t1", name="T1", capacity=3),
            Table(id="t2", name="T2", capacity=3),
        ],
        must_sit_together=[("g1", "g2"), ("g2", "g3")],
        must_sit_apart=[("g1", "g3")],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INFEASIBLE
    assert result.assignments == {}
    assert "Contradictory constraints" in result.explanation


def test_insufficient_capacity_proven_infeasible() -> None:
    problem = SeatingProblem(
        guests=[Guest(id=f"g{i}", name=f"Guest {i}") for i in range(5)],
        tables=[
            Table(id="t1", name="T1", capacity=2),
            Table(id="t2", name="T2", capacity=2),
        ],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INFEASIBLE
    assert "Insufficient total table capacity" in result.explanation


def test_oversized_forced_together_group_proven_infeasible() -> None:
    problem = SeatingProblem(
        guests=[Guest(id=f"g{i}", name=f"Guest {i}") for i in range(5)],
        tables=[
            Table(id="t1", name="T1", capacity=3),
            Table(id="t2", name="T2", capacity=3),
        ],
        must_sit_together=[("g0", "g1", "g2", "g3")],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INFEASIBLE
    assert "exceeding maximum table capacity" in result.explanation


def test_exact_search_proves_bin_packing_infeasibility() -> None:
    # Total capacity is 9 >= 8 guests, and no conflicts exist,
    # but 4 forced pairs of size 2 cannot pack into 3 tables of capacity 3.
    problem = SeatingProblem(
        guests=[Guest(id=f"g{i}", name=f"Guest {i}") for i in range(8)],
        tables=[
            Table(id="t1", name="T1", capacity=3),
            Table(id="t2", name="T2", capacity=3),
            Table(id="t3", name="T3", capacity=3),
        ],
        must_sit_together=[
            ("g0", "g1"),
            ("g2", "g3"),
            ("g4", "g5"),
            ("g6", "g7"),
        ],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INFEASIBLE
    assert result.assignments == {}


def _six_cycle_greedy_trap_problem() -> SeatingProblem:
    """6-cycle on three 2-seat tables where greedy soft preferences hit a dead end."""
    return SeatingProblem(
        guests=[
            Guest(id="g0", name="G0", preferred_table_id="t1"),
            Guest(id="g1", name="G1", preferred_table_id="t2"),
            Guest(id="g2", name="G2", preferred_table_id="t2"),
            Guest(id="g3", name="G3", preferred_table_id="t3"),
            Guest(id="g4", name="G4", preferred_table_id="t1"),
            Guest(id="g5", name="G5", preferred_table_id="t3"),
        ],
        tables=[
            Table(id="t1", name="T1", capacity=2),
            Table(id="t2", name="T2", capacity=2),
            Table(id="t3", name="T3", capacity=2),
        ],
        must_sit_apart=[
            ("g0", "g1"),
            ("g0", "g2"),
            ("g1", "g3"),
            ("g2", "g4"),
            ("g3", "g5"),
            ("g4", "g5"),
        ],
    )


def test_exact_search_solves_when_greedy_fails() -> None:
    problem = _six_cycle_greedy_trap_problem()
    # With max_restarts=1, greedy hits the 6-cycle dead end and exact search solves it.
    result = optimize_seating(problem, SolverConfig(max_restarts=1, seed=1))
    _assert_valid_success(problem, result)


def test_search_budget_exhaustion_is_not_reported_as_infeasible() -> None:
    problem = _six_cycle_greedy_trap_problem()
    tiny_budget = SolverConfig(
        max_restarts=1,
        max_exact_search_nodes=3,
        seed=1,
    )
    exhausted = optimize_seating(problem, tiny_budget)
    assert exhausted.status == SolverStatus.SEARCH_BUDGET_EXHAUSTED
    assert exhausted.status.value == "no_solution_found_within_search_budget"
    assert exhausted.assignments == {}
    assert "remains unproven" in exhausted.explanation

    # Confirm the exact same problem IS solvable with a normal budget.
    solved = optimize_seating(problem, SolverConfig(max_restarts=1, seed=1))
    _assert_valid_success(problem, solved)


def test_soft_preferences_and_local_search_optimization() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="A1", family_group="Sharma", preferred_table_id="t1"),
            Guest(id="g2", name="A2", family_group="Sharma", preferred_area="Stage"),
            Guest(id="g3", name="B1", family_group="Patel", preferred_table_id="t2"),
            Guest(id="g4", name="B2", family_group="Patel", preferred_area="Garden"),
            Guest(id="g5", name="C1", preferred_area="Garden"),
            Guest(id="g6", name="C2", preferred_table_id="t1"),
        ],
        tables=[
            Table(id="t1", name="Stage VIP", capacity=3, area="Stage"),
            Table(id="t2", name="Garden Terrace", capacity=3, area="Garden"),
        ],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert result.optimization_score == 100.0
    summary = result.soft_preference_summary
    assert summary is not None
    assert summary.total_penalty == 0.0
    assert summary.family_groups_kept_together == 2
    assert summary.family_group_splits == 0
    assert summary.preferred_table_satisfied == 3
    assert summary.preferred_area_satisfied == 3


def test_reproducibility_with_fixed_seed_and_warnings_for_unmet_soft_prefs() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(
                id="g1",
                name="Ananya",
                accessibility_requirements=["wheelchair"],
                preferred_table_id="t2",
                preferred_area="Rooftop",
            ),
            Guest(id="g2", name="Rohan", preferred_table_id="unknown_table"),
        ],
        tables=[
            Table(
                id="t1",
                name="Ground Hall",
                capacity=2,
                accessibility_features=["wheelchair"],
                area="Hall",
            ),
            Table(id="t2", name="Balcony", capacity=2, area="Balcony"),
        ],
    )
    r1 = optimize_seating(problem, SolverConfig(seed=123))
    r2 = optimize_seating(problem, SolverConfig(seed=123))
    _assert_valid_success(problem, r1)
    _assert_valid_success(problem, r2)
    assert r1.assignments == r2.assignments
    assert r1.assignments["g1"] == "t1"
    assert len(r1.warnings) == 3


def test_realistic_wedding_scenario_passes_independent_validation() -> None:
    guests = [
        Guest(id="g1", name="Bride Mom", family_group="Bride", accessibility_requirements=["step_free"], preferred_area="Stage"),
        Guest(id="g2", name="Bride Dad", family_group="Bride", preferred_area="Stage"),
        Guest(id="g3", name="Bride Sis", family_group="Bride"),
        Guest(id="g4", name="Bride Bro", family_group="Bride"),
        Guest(id="g5", name="Groom Mom", family_group="Groom", accessibility_requirements=["wheelchair"], preferred_area="Stage"),
        Guest(id="g6", name="Groom Dad", family_group="Groom", preferred_area="Stage"),
        Guest(id="g7", name="Groom Bro", family_group="Groom"),
        Guest(id="g8", name="Groom Cousin", family_group="Groom"),
        Guest(id="g9", name="Friend 1", family_group="College", preferred_area="DanceFloor"),
        Guest(id="g10", name="Friend 2", family_group="College", preferred_area="DanceFloor"),
        Guest(id="g11", name="Friend 3", family_group="College", preferred_area="DanceFloor"),
        Guest(id="g12", name="Friend 4", family_group="College", preferred_area="DanceFloor"),
        Guest(id="g13", name="Uncle A", family_group="Extended", accessibility_requirements=["quiet"]),
        Guest(id="g14", name="Aunt A", family_group="Extended", accessibility_requirements=["quiet"]),
        Guest(id="g15", name="Colleague 1", family_group="Work"),
        Guest(id="g16", name="Colleague 2", family_group="Work"),
    ]
    tables = [
        Table(id="t1", name="Stage Left", capacity=4, accessibility_features=["step_free"], area="Stage"),
        Table(id="t2", name="Stage Right", capacity=4, accessibility_features=["wheelchair", "step_free"], area="Stage"),
        Table(id="t3", name="Dance Table", capacity=4, area="DanceFloor"),
        Table(id="t4", name="Quiet Alcove", capacity=4, accessibility_features=["quiet", "step_free"], area="Garden"),
    ]
    problem = SeatingProblem(
        guests=guests,
        tables=tables,
        must_sit_together=[("g1", "g2"), ("g5", "g6"), ("g13", "g14")],
        must_sit_apart=[("g1", "g13"), ("g9", "g15")],
    )
    result = optimize_seating(problem)
    _assert_valid_success(problem, result)
    assert result.assignments["g5"] == "t2"
    assert result.assignments["g6"] == "t2"
    assert result.assignments["g13"] == "t4"
    assert result.assignments["g14"] == "t4"
    assert result.optimization_score >= 85.0


def test_invalid_candidate_is_never_returned_as_success(monkeypatch) -> None:
    import solver.optimizer as opt_mod

    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="A"),
            Guest(id="g2", name="B"),
        ],
        tables=[
            Table(id="t1", name="T1", capacity=1),
            Table(id="t2", name="T2", capacity=1),
        ],
        must_sit_apart=[("g1", "g2")],
    )

    # Simulate a hypothetical solver bug placing both guests at table 0.
    monkeypatch.setattr(
        opt_mod,
        "_greedy_construct",
        lambda *args, **kwargs: [0, 0],
    )
    monkeypatch.setattr(
        opt_mod,
        "_improve_with_local_search",
        lambda assignment, *args, **kwargs: (assignment, 0.0),
    )

    result = opt_mod.optimize_seating(problem)
    assert result.status != SolverStatus.SUCCESS
    assert result.assignments == {}
    assert len(result.hard_constraint_violations) > 0


def test_large_family_across_small_number_of_tables_scoring_normalization() -> None:
    from solver.scoring import build_soft_preference_summary, prepare_preferences

    # 10 family members across 3 tables: max splits = 2, max isolated tables = 2.
    # Worst-case distribution (1 + 1 + 8) yields exactly 2 splits and 2 isolated tables.
    guests = [
        Guest(id=f"g{i}", name=f"Family {i}", family_group="Kapoor")
        for i in range(10)
    ]
    tables = [
        Table(id="t1", name="T1", capacity=8),
        Table(id="t2", name="T2", capacity=8),
        Table(id="t3", name="T3", capacity=8),
    ]
    config = SolverConfig(family_split_penalty=4.0, family_isolated_penalty=1.5)
    units = [[g] for g in guests]
    prepared = prepare_preferences(units, tables, config)

    # Must not assume 10 isolated members when only 3 tables exist (max is 3 - 1 = 2).
    expected_max_penalty = 2 * 4.0 + 2 * 1.5
    assert prepared.max_possible_penalty == expected_max_penalty

    worst_case_unit_to_table = [0, 1] + [2] * 8
    summary, score = build_soft_preference_summary(
        prepared, worst_case_unit_to_table, config
    )
    assert summary.total_penalty == expected_max_penalty
    assert score == 0.0


def test_local_search_stops_on_deadline_during_single_unit_moves(monkeypatch) -> None:
    import solver.optimizer as opt_mod
    from solver.scoring import prepare_preferences

    # 4 units of size 1 across 2 tables of capacity 4; initial placement splits
    # both families so local search enters the single-unit move loop.
    guests = [
        Guest(id="g0", name="G0", family_group="F1", preferred_table_id="t1"),
        Guest(id="g1", name="G1", family_group="F1", preferred_table_id="t1"),
        Guest(id="g2", name="G2", family_group="F2", preferred_table_id="t2"),
        Guest(id="g3", name="G3", family_group="F2", preferred_table_id="t2"),
    ]
    tables = [
        Table(id="t1", name="T1", capacity=4),
        Table(id="t2", name="T2", capacity=4),
    ]
    problem = SeatingProblem(guests=guests, tables=tables)
    units, conflicts, contradiction = opt_mod._build_units_and_conflicts(problem)
    assert contradiction is None

    config = SolverConfig(max_local_search_steps=50, time_budget_ms=1000.0, seed=1)
    prepared = prepare_preferences([u.guests for u in units], problem.tables, config)

    # Deliberately suboptimal valid assignment: all 4 guests on the wrong tables.
    suboptimal = [1, 1, 0, 0]
    calls = 0

    def fake_perf_counter() -> float:
        nonlocal calls
        calls += 1
        # Allow outer loop check + first unit check, then hit deadline on 2nd unit.
        return 0.0 if calls <= 2 else 2.0

    monkeypatch.setattr(opt_mod.time, "perf_counter", fake_perf_counter)

    result_assignment, _ = opt_mod._improve_with_local_search(
        suboptimal,
        units,
        conflicts,
        problem.tables,
        prepared,
        config,
        deadline=1.0,
        rng=None,
    )
    # Stopped early inside single-unit moves (without scanning all 4 units/swaps).
    assert calls == 4
    materialized, _ = opt_mod._materialize_assignments(problem, units, result_assignment)
    assert validate_arrangement(problem, materialized).is_valid


def test_incremental_scorer_matches_reference_for_moves_and_swaps() -> None:
    import math
    import random

    from solver.scoring import (
        LocalSearchScorer,
        evaluate_total_penalty,
        prepare_preferences,
    )

    # Mix single-family units, multi-family merged units, and table/area preferences.
    guests = [
        Guest(id="g0", name="G0", family_group="FamA", preferred_table_id="t0"),
        Guest(id="g1", name="G1", family_group="FamA"),
        Guest(id="g2", name="G2", family_group="FamB", preferred_area="Garden"),
        Guest(id="g3", name="G3", family_group="FamA"),
        Guest(id="g4", name="G4", family_group="FamA"),
        Guest(id="g5", name="G5", family_group="FamB"),
        Guest(id="g6", name="G6", family_group="FamB", preferred_table_id="t2"),
        Guest(id="g7", name="G7", family_group="FamC"),
        Guest(id="g8", name="G8", family_group="FamC"),
        Guest(id="g9", name="G9", preferred_area="Stage"),
    ]
    tables = [
        Table(id="t0", name="T0", capacity=10, area="Stage"),
        Table(id="t1", name="T1", capacity=10, area="Garden"),
        Table(id="t2", name="T2", capacity=10, area="Courtyard"),
    ]
    # Unit 0 has 2 FamA + 1 FamB (multi-family unit); Unit 1 has 2 FamA (same-family unequal swap vs Unit 0/Unit 2).
    unit_guests = [
        [guests[0], guests[1], guests[2]],
        [guests[3], guests[4]],
        [guests[5]],
        [guests[6]],
        [guests[7], guests[8]],
        [guests[9]],
    ]
    config = SolverConfig(
        family_split_penalty=4.0,
        family_isolated_penalty=1.5,
        preferred_table_penalty=3.0,
        preferred_area_penalty=2.0,
    )
    prepared = prepare_preferences(unit_guests, tables, config)
    unit_to_table = [0, 1, 2, 0, 1, 2]
    scorer = LocalSearchScorer(prepared, unit_to_table, config)

    assert math.isclose(
        scorer.total_penalty,
        evaluate_total_penalty(prepared, unit_to_table, config),
        abs_tol=1e-9,
    )

    rng = random.Random(77)
    num_units = len(unit_guests)
    num_tables = len(tables)

    for _ in range(60):
        if rng.random() < 0.5:
            u = rng.randrange(num_units)
            old_t = unit_to_table[u]
            new_t = rng.choice([t for t in range(num_tables) if t != old_t])
            delta = scorer.move_delta(u, old_t, new_t)

            trial = list(unit_to_table)
            trial[u] = new_t
            expected_total = evaluate_total_penalty(prepared, trial, config)
            assert math.isclose(
                scorer.total_penalty + delta, expected_total, abs_tol=1e-9
            )

            actual_total = scorer.apply_move(u, old_t, new_t)
            unit_to_table[u] = new_t
            assert math.isclose(actual_total, expected_total, abs_tol=1e-9)
        else:
            u1, u2 = rng.sample(range(num_units), 2)
            t1, t2 = unit_to_table[u1], unit_to_table[u2]
            if t1 == t2:
                continue
            delta = scorer.swap_delta(u1, t1, u2, t2)

            trial = list(unit_to_table)
            trial[u1] = t2
            trial[u2] = t1
            expected_total = evaluate_total_penalty(prepared, trial, config)
            assert math.isclose(
                scorer.total_penalty + delta, expected_total, abs_tol=1e-9
            )

            actual_total = scorer.apply_swap(u1, t1, u2, t2)
            unit_to_table[u1] = t2
            unit_to_table[u2] = t1
            assert math.isclose(actual_total, expected_total, abs_tol=1e-9)


def test_max_local_search_steps_zero_is_preserved_for_large_instances() -> None:
    import solver.optimizer as opt_mod
    from solver.scoring import evaluate_total_penalty, prepare_preferences

    # 30 units (> 25) so sweep-based first-improvement path is exercised.
    guests = [
        Guest(
            id=f"g{i}",
            name=f"Guest {i}",
            family_group=f"Fam{i // 5}",
            preferred_table_id=f"t{i // 10}",
        )
        for i in range(30)
    ]
    tables = [
        Table(id="t0", name="T0", capacity=12),
        Table(id="t1", name="T1", capacity=12),
        Table(id="t2", name="T2", capacity=12),
    ]
    problem = SeatingProblem(guests=guests, tables=tables)
    units, conflicts, contradiction = opt_mod._build_units_and_conflicts(problem)
    assert contradiction is None

    config_zero = SolverConfig(max_local_search_steps=0, seed=1)
    prepared = prepare_preferences([u.guests for u in units], problem.tables, config_zero)

    # Deliberately rotated assignment with suboptimal penalty.
    initial = [(i + 1) % 3 for i in range(30)]
    expected_pen = evaluate_total_penalty(prepared, initial, config_zero)
    out, out_pen = opt_mod._improve_with_local_search(
        initial,
        units,
        conflicts,
        problem.tables,
        prepared,
        config_zero,
        deadline=1e12,
        rng=None,
    )
    assert out == initial
    assert out_pen == expected_pen

    # With steps enabled, sweep-based search reduces penalty and stays valid.
    config_active = SolverConfig(max_local_search_steps=200, seed=1)
    improved, improved_pen = opt_mod._improve_with_local_search(
        initial,
        units,
        conflicts,
        problem.tables,
        prepared,
        config_active,
        deadline=1e12,
        rng=None,
    )
    assert improved_pen < expected_pen
    materialized, _ = opt_mod._materialize_assignments(problem, units, improved)
    assert validate_arrangement(problem, materialized).is_valid

