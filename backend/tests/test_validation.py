"""Tests for input validation and independent arrangement verification."""

from __future__ import annotations

from solver import (
    Guest,
    SeatingProblem,
    SolverConfig,
    SolverStatus,
    Table,
    optimize_seating,
    validate_arrangement,
)


def _sample_problem() -> SeatingProblem:
    return SeatingProblem(
        guests=[
            Guest(id="g1", name="Aarav", accessibility_requirements=["wheelchair"]),
            Guest(id="g2", name="Diya"),
            Guest(id="g3", name="Kabir"),
            Guest(id="g4", name="Meera", excluded_table_ids=["t2"]),
        ],
        tables=[
            Table(id="t1", name="Lotus", capacity=2, accessibility_features=["wheelchair"]),
            Table(id="t2", name="Jasmine", capacity=2),
        ],
        must_sit_together=[("g1", "g2")],
        must_sit_apart=[("g1", "g3")],
    )


def test_empty_guest_id_rejected() -> None:
    problem = SeatingProblem(
        guests=[Guest(id="", name="Unnamed"), Guest(id="g2", name="Riya")],
        tables=[Table(id="t1", name="Main", capacity=4)],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INVALID_INPUT
    assert result.assignments == {}
    assert "empty or invalid ID" in result.explanation


def test_whitespace_guest_id_rejected() -> None:
    problem = SeatingProblem(
        guests=[Guest(id="   ", name="Blank")],
        tables=[Table(id="t1", name="Main", capacity=2)],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INVALID_INPUT


def test_duplicate_guest_ids_rejected() -> None:
    problem = SeatingProblem(
        guests=[
            Guest(id="g1", name="Rohan"),
            Guest(id="g1", name="Sanya"),
        ],
        tables=[Table(id="t1", name="Main", capacity=4)],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INVALID_INPUT
    assert "Duplicate guest ID" in result.explanation


def test_unknown_guest_in_constraints_rejected() -> None:
    problem = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[Table(id="t1", name="Main", capacity=2)],
        must_sit_together=[("g1", "missing_guest")],
    )
    result = optimize_seating(problem)
    assert result.status == SolverStatus.INVALID_INPUT
    assert "missing_guest" in result.explanation

    problem_apart = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[Table(id="t1", name="Main", capacity=2)],
        must_sit_apart=[("g1", "ghost")],
    )
    result_apart = optimize_seating(problem_apart)
    assert result_apart.status == SolverStatus.INVALID_INPUT
    assert "ghost" in result_apart.explanation


def test_invalid_table_and_config_rejected() -> None:
    bad_cap = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[Table(id="t1", name="Main", capacity=0)],
    )
    assert optimize_seating(bad_cap).status == SolverStatus.INVALID_INPUT

    dup_table = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[
            Table(id="t1", name="A", capacity=2),
            Table(id="t1", name="B", capacity=2),
        ],
    )
    assert optimize_seating(dup_table).status == SolverStatus.INVALID_INPUT

    valid_problem = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[Table(id="t1", name="A", capacity=2)],
    )
    bad_config = SolverConfig(max_restarts=0)
    assert optimize_seating(valid_problem, bad_config).status == SolverStatus.INVALID_INPUT


def test_solver_config_rejects_nan_infinity_floats_bools_and_negatives() -> None:
    problem = SeatingProblem(
        guests=[Guest(id="g1", name="Rohan")],
        tables=[Table(id="t1", name="Main", capacity=2)],
    )
    invalid_configs = [
        # Floats and booleans in integer fields
        SolverConfig(max_restarts=1.5),  # type: ignore[arg-type]
        SolverConfig(max_restarts=True),  # type: ignore[arg-type]
        SolverConfig(max_local_search_steps=10.0),  # type: ignore[arg-type]
        SolverConfig(max_local_search_steps=False),  # type: ignore[arg-type]
        SolverConfig(max_exact_search_nodes=5.5),  # type: ignore[arg-type]
        SolverConfig(max_exact_search_nodes=True),  # type: ignore[arg-type]
        SolverConfig(seed=3.14),  # type: ignore[arg-type]
        SolverConfig(seed=True),  # type: ignore[arg-type]
        # Negative integer fields
        SolverConfig(max_local_search_steps=-1),
        SolverConfig(max_exact_search_nodes=-5),
        # NaN, infinity, zero, negative, bool in time_budget_ms
        SolverConfig(time_budget_ms=float("nan")),
        SolverConfig(time_budget_ms=float("inf")),
        SolverConfig(time_budget_ms=float("-inf")),
        SolverConfig(time_budget_ms=0.0),
        SolverConfig(time_budget_ms=-10.0),
        SolverConfig(time_budget_ms=True),  # type: ignore[arg-type]
        # NaN, infinity, negative in penalty weights
        SolverConfig(family_split_penalty=float("nan")),
        SolverConfig(family_isolated_penalty=float("inf")),
        SolverConfig(preferred_table_penalty=float("-inf")),
        SolverConfig(preferred_area_penalty=-0.5),
        SolverConfig(family_split_penalty=-1.0),
    ]
    for cfg in invalid_configs:
        result = optimize_seating(problem, cfg)
        assert result.status == SolverStatus.INVALID_INPUT, f"Expected INVALID_INPUT for {cfg}"


def test_optional_string_fields_and_collections_return_clean_invalid_input() -> None:
    tables = [Table(id="t1", name="Main", capacity=4)]
    bad_problems = [
        SeatingProblem(
            guests=[Guest(id="g1", name="A", family_group=123)],  # type: ignore[arg-type]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", preferred_area=["Hall"])],  # type: ignore[arg-type]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", preferred_table_id="")],
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", preferred_table_id=99)],  # type: ignore[arg-type]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", accessibility_requirements="wheelchair")],  # type: ignore[arg-type]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", accessibility_requirements=[123])],  # type: ignore[list-item]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", accessibility_requirements=[""])],
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", allowed_table_ids="t1")],  # type: ignore[arg-type]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A", excluded_table_ids=[123])],  # type: ignore[list-item]
            tables=tables,
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A")],
            tables=[Table(id="t1", name="Main", capacity=2, area=42)],  # type: ignore[arg-type]
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A")],
            tables=[Table(id="t1", name="Main", capacity=2, accessibility_features=[None])],  # type: ignore[list-item]
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A"), Guest(id="g2", name="B")],
            tables=tables,
            must_sit_together=[("g1", ["g2"])],  # type: ignore[list-item]
        ),
        SeatingProblem(
            guests=[Guest(id="g1", name="A"), Guest(id="g2", name="B")],
            tables=tables,
            must_sit_apart=[("g1", 2)],  # type: ignore[list-item]
        ),
    ]
    for bad_problem in bad_problems:
        result = optimize_seating(bad_problem)
        assert result.status == SolverStatus.INVALID_INPUT
        assert result.assignments == {}
        assert result.explanation.startswith("Invalid problem input:")


def test_independent_validator_detects_all_hard_violations() -> None:
    problem = _sample_problem()

    # Valid assignment first
    valid_report = validate_arrangement(
        problem, {"g1": "t1", "g2": "t1", "g3": "t2", "g4": "t2"}
    )
    # g4 excludes t2 -> should flag table_ineligible!
    assert not valid_report.is_valid
    assert any(v.constraint_type == "table_ineligible" for v in valid_report.violations)

    # Unassigned guest + unknown guest + unknown table
    missing_report = validate_arrangement(
        problem, {"g1": "t1", "g2": "t1", "extra": "t2", "g4": "t99"}
    )
    assert not missing_report.is_valid
    types = {v.constraint_type for v in missing_report.violations}
    assert {"unassigned_guest", "unknown_guest", "unknown_table"} <= types

    # Capacity exceeded + must_sit_apart violation
    overloaded_report = validate_arrangement(
        problem, {"g1": "t1", "g2": "t1", "g3": "t1", "g4": "t1"}
    )
    assert not overloaded_report.is_valid
    types = {v.constraint_type for v in overloaded_report.violations}
    assert "capacity_exceeded" in types
    assert "must_sit_apart_same_table" in types

    # Must-sit-together split + accessibility unmet
    split_access_report = validate_arrangement(
        problem, {"g1": "t2", "g2": "t1", "g3": "t1", "g4": "t1"}
    )
    assert not split_access_report.is_valid
    types = {v.constraint_type for v in split_access_report.violations}
    assert "must_sit_together_split" in types
    assert "accessibility_unmet" in types
