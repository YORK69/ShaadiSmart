"""Unit tests for the pure-stdlib ShaadiSmart AWS Lambda handler."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from api.schemas import SolveResponse, ValidateResponse  # noqa: E402
from lambda_handler import lambda_handler, serialize_optimization_result  # noqa: E402
from solver import Guest, SeatingProblem, SolverConfig, Table, optimize_seating  # noqa: E402


def _sample_solve_event() -> dict:
    return {
        "guests": [
            {
                "id": "g1",
                "name": "Aarav Sharma",
                "family_group": "Sharma",
                "accessibility_requirements": ["wheelchair"],
                "preferred_table_id": "t1",
                "preferred_area": "stage",
            },
            {
                "id": "g2",
                "name": "Diya Sharma",
                "family_group": "Sharma",
                "preferred_area": "stage",
            },
            {
                "id": "g3",
                "name": "Rohan Verma",
                "family_group": "Verma",
            },
        ],
        "tables": [
            {
                "id": "t1",
                "name": "Mandap Front",
                "capacity": 2,
                "accessibility_features": ["wheelchair"],
                "area": "stage",
            },
            {
                "id": "t2",
                "name": "Garden Lawn",
                "capacity": 2,
                "area": "garden",
            },
        ],
        "must_sit_together": [["g1", "g2"]],
        "must_sit_apart": [["g1", "g3"]],
        "config": {"seed": 42, "time_budget_ms": 500.0},
    }


def test_lambda_handler_solve_success_matches_solve_response_schema() -> None:
    event = _sample_solve_event()
    result = lambda_handler(event)

    parsed = SolveResponse.model_validate(result)
    assert parsed.status.value == "success"
    assert set(parsed.assignments.keys()) == {"g1", "g2", "g3"}
    assert parsed.assignments["g1"] == "t1"
    assert parsed.assignments["g2"] == "t1"
    assert parsed.assignments["g3"] == "t2"
    assert parsed.hard_constraint_violations == []
    assert parsed.soft_preference_summary is not None
    assert parsed.execution_time_ms >= 0.0


def test_lambda_handler_unwraps_json_string_and_body_envelope() -> None:
    event = _sample_solve_event()
    from_string = lambda_handler(json.dumps(event))
    assert from_string["status"] == "success"

    from_body_str = lambda_handler({"body": json.dumps(event)})
    assert from_body_str["status"] == "success"

    from_body_dict = lambda_handler({"body": event})
    assert from_body_dict["status"] == "success"


def test_lambda_handler_infeasible_problem() -> None:
    event = {
        "guests": [
            {"id": "g1", "name": "Guest 1"},
            {"id": "g2", "name": "Guest 2"},
        ],
        "tables": [
            {"id": "t1", "name": "Table 1", "capacity": 2},
            {"id": "t2", "name": "Table 2", "capacity": 2},
        ],
        "must_sit_together": [["g1", "g2"]],
        "must_sit_apart": [["g1", "g2"]],
    }
    result = lambda_handler(event)

    parsed = SolveResponse.model_validate(result)
    assert parsed.status.value == "infeasible"
    assert parsed.assignments == {}


def test_lambda_handler_invalid_inputs() -> None:
    bad_json = lambda_handler("{not-valid-json")
    assert bad_json["status"] == "invalid_input"

    non_dict = lambda_handler(["g1"])
    assert non_dict["status"] == "invalid_input"

    missing_tables = lambda_handler({"guests": []})
    assert missing_tables["status"] == "invalid_input"
    assert "tables" in missing_tables["explanation"]

    unexpected_guest_field = lambda_handler(
        {
            "guests": [{"id": "g1", "name": "Aarav", "unknown_field": 1}],
            "tables": [{"id": "t1", "name": "T1", "capacity": 2}],
        }
    )
    assert unexpected_guest_field["status"] == "invalid_input"
    assert "unknown_field" in unexpected_guest_field["explanation"]

    unexpected_top_field = lambda_handler(
        {
            "guests": [],
            "tables": [],
            "extra": "nope",
        }
    )
    assert unexpected_top_field["status"] == "invalid_input"

    unsupported_action = lambda_handler({"action": "delete_everything"})
    assert unsupported_action["status"] == "invalid_input"
    assert "Unsupported Lambda action" in unsupported_action["explanation"]


def test_lambda_handler_validate_action_valid_and_invalid_arrangements() -> None:
    problem = {
        "guests": [
            {"id": "g1", "name": "Guest 1"},
            {"id": "g2", "name": "Guest 2"},
        ],
        "tables": [{"id": "t1", "name": "Table 1", "capacity": 2}],
        "must_sit_together": [],
        "must_sit_apart": [["g1", "g2"]],
    }

    invalid_resp = lambda_handler(
        {
            "action": "validate",
            "problem": problem,
            "assignments": {"g1": "t1", "g2": "t1"},
        }
    )
    parsed_invalid = ValidateResponse.model_validate(invalid_resp)
    assert parsed_invalid.is_valid is False
    assert parsed_invalid.status == "invalid"
    assert len(parsed_invalid.violations) >= 1

    valid_problem = {
        "guests": [{"id": "g1", "name": "Guest 1"}],
        "tables": [{"id": "t1", "name": "Table 1", "capacity": 1}],
    }
    valid_resp = lambda_handler(
        {
            "action": "validate",
            "problem": valid_problem,
            "assignments": {"g1": "t1"},
        }
    )
    parsed_valid = ValidateResponse.model_validate(valid_resp)
    assert parsed_valid.is_valid is True
    assert parsed_valid.status == "valid"
    assert parsed_valid.violations == []


def test_lambda_handler_validate_action_rejects_bad_payload() -> None:
    missing = lambda_handler({"action": "validate", "problem": {}})
    assert missing["is_valid"] is False
    assert missing["status"] == "invalid_input"

    bad_assignments = lambda_handler(
        {
            "action": "validate",
            "problem": {
                "guests": [{"id": "g1", "name": "A"}],
                "tables": [{"id": "t1", "name": "T1", "capacity": 1}],
            },
            "assignments": {"g1": 123},
        }
    )
    assert bad_assignments["is_valid"] is False
    assert bad_assignments["status"] == "invalid_input"


def test_serialize_optimization_result_parity() -> None:
    problem = SeatingProblem(
        guests=[Guest(id="g1", name="A"), Guest(id="g2", name="B")],
        tables=[Table(id="t1", name="T1", capacity=2)],
    )
    domain_result = optimize_seating(problem, SolverConfig(seed=7))
    serialized = serialize_optimization_result(domain_result)
    schema_model = SolveResponse.from_domain(domain_result)
    assert serialized == schema_model.model_dump(mode="json")
