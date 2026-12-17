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
