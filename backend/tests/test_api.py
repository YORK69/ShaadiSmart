"""API tests for the ShaadiSmart FastAPI backend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app
from solver import (
    Guest,
    HardConstraintViolation,
    OptimizationResult,
    SeatingProblem,
    SolverStatus,
    Table,
    validate_arrangement,
)

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "shaadismart-api",
        "version": "0.1.0",
    }


def test_cors_allows_local_vite_frontend() -> None:
    preflight = client.options(
        "/solve",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_solve_endpoint_success() -> None:
    payload = {
        "guests": [
            {
                "id": "g1",
                "name": "Asha",
                "family_group": "Bride",
                "accessibility_requirements": ["wheelchair"],
                "preferred_area": "Stage",
            },
            {
                "id": "g2",
                "name": "Vikram",
                "family_group": "Bride",
                "preferred_area": "Stage",
            },
            {"id": "g3", "name": "Rohan", "family_group": "Groom"},
            {"id": "g4", "name": "Meera", "family_group": "Groom"},
        ],
        "tables": [
            {
                "id": "t1",
                "name": "Stage VIP",
                "capacity": 2,
                "accessibility_features": ["wheelchair"],
                "area": "Stage",
            },
            {"id": "t2", "name": "Garden", "capacity": 2, "area": "Garden"},
        ],
        "must_sit_together": [["g1", "g2"]],
        "must_sit_apart": [["g1", "g3"]],
    }
    response = client.post("/solve", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["hard_constraint_violations"] == []
    assert body["execution_time_ms"] >= 0.0
    assert body["optimization_score"] == 100.0
    assert body["soft_preference_summary"] is not None
    assert body["assignments"]["g1"] == "t1"
    assert body["assignments"]["g2"] == "t1"

    # Cross-check returned assignments independently using the domain validator.
    problem = SeatingProblem(
        guests=[Guest(**g) for g in payload["guests"]],
        tables=[Table(**t) for t in payload["tables"]],
        must_sit_together=payload["must_sit_together"],
        must_sit_apart=[tuple(p) for p in payload["must_sit_apart"]],  # type: ignore[misc]
    )
    assert validate_arrangement(problem, body["assignments"]).is_valid


def test_solve_endpoint_preserves_infeasible_status() -> None:
    payload = {
        "guests": [
            {"id": "g1", "name": "A"},
            {"id": "g2", "name": "B"},
        ],
        "tables": [
            {"id": "t1", "name": "T1", "capacity": 2},
            {"id": "t2", "name": "T2", "capacity": 2},
        ],
        "must_sit_together": [["g1", "g2"]],
        "must_sit_apart": [["g1", "g2"]],
    }
    response = client.post("/solve", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "infeasible"
    assert body["assignments"] == {}
    assert body["execution_time_ms"] >= 0.0
    assert "Contradictory constraints" in body["explanation"]


def test_solve_endpoint_preserves_search_budget_exhausted_status() -> None:
    payload = {
        "guests": [
            {"id": "g0", "name": "G0", "preferred_table_id": "t1"},
            {"id": "g1", "name": "G1", "preferred_table_id": "t2"},
            {"id": "g2", "name": "G2", "preferred_table_id": "t2"},
            {"id": "g3", "name": "G3", "preferred_table_id": "t3"},
            {"id": "g4", "name": "G4", "preferred_table_id": "t1"},
            {"id": "g5", "name": "G5", "preferred_table_id": "t3"},
        ],
        "tables": [
            {"id": "t1", "name": "T1", "capacity": 2},
            {"id": "t2", "name": "T2", "capacity": 2},
            {"id": "t3", "name": "T3", "capacity": 2},
        ],
        "must_sit_apart": [
            ["g0", "g1"],
            ["g0", "g2"],
            ["g1", "g3"],
            ["g2", "g4"],
            ["g3", "g5"],
            ["g4", "g5"],
        ],
        "config": {
            "max_restarts": 1,
            "max_exact_search_nodes": 3,
            "seed": 1,
        },
    }
    response = client.post("/solve", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "no_solution_found_within_search_budget"
    assert body["assignments"] == {}
    assert body["execution_time_ms"] >= 0.0


def test_solve_endpoint_invalid_constraints_returns_422_with_invalid_input_status() -> None:
    duplicate_guest_payload = {
        "guests": [
            {"id": "g1", "name": "A"},
            {"id": "g1", "name": "B"},
        ],
        "tables": [{"id": "t1", "name": "T1", "capacity": 4}],
    }
    resp1 = client.post("/solve", json=duplicate_guest_payload)
    assert resp1.status_code == 422
    body1 = resp1.json()
    assert body1["status"] == "invalid_input"
    assert "Duplicate guest ID" in body1["explanation"]

    unknown_ref_payload = {
        "guests": [{"id": "g1", "name": "A"}],
        "tables": [{"id": "t1", "name": "T1", "capacity": 2}],
        "must_sit_together": [["g1", "missing"]],
    }
    resp2 = client.post("/solve", json=unknown_ref_payload)
    assert resp2.status_code == 422
    assert resp2.json()["status"] == "invalid_input"


def test_solve_endpoint_malformed_json_missing_fields_and_bad_types() -> None:
    malformed = client.post(
        "/solve",
        content=b"{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 422

    missing_guests = client.post("/solve", json={"tables": []})
    assert missing_guests.status_code == 422

    bad_bool_capacity = client.post(
        "/solve",
        json={
            "guests": [{"id": "g1", "name": "A"}],
            "tables": [{"id": "t1", "name": "T1", "capacity": True}],
        },
    )
    assert bad_bool_capacity.status_code == 422

    extra_field = client.post(
        "/solve",
        json={"guests": [], "tables": [], "unexpected": 1},
    )
    assert extra_field.status_code == 422


def test_solve_endpoint_never_reports_violated_result_as_success(monkeypatch) -> None:
    import api.main as api_main

    def fake_optimize_seating(*args, **kwargs):
        return OptimizationResult(
            status=SolverStatus.SUCCESS,
            assignments={"g1": "t1"},
            table_assignments={"t1": ("g1",)},
            optimization_score=100.0,
            execution_time_ms=1.0,
            hard_constraint_violations=[
                HardConstraintViolation(
                    constraint_type="capacity_exceeded",
                    message="Simulated violation",
                    guest_ids=("g1",),
                    table_id="t1",
                )
            ],
        )

    monkeypatch.setattr(api_main, "optimize_seating", fake_optimize_seating)
    response = client.post(
        "/solve",
        json={
            "guests": [{"id": "g1", "name": "A"}],
            "tables": [{"id": "t1", "name": "T1", "capacity": 1}],
        },
    )
    assert response.status_code == 500
    body = response.json()
    assert body["status"] != "success"
    assert body["assignments"] == {}
    assert len(body["hard_constraint_violations"]) == 1


def test_validate_endpoint_valid_and_invalid_arrangements() -> None:
    problem_payload = {
        "guests": [
            {"id": "g1", "name": "A", "accessibility_requirements": ["wheelchair"]},
            {"id": "g2", "name": "B"},
            {"id": "g3", "name": "C"},
        ],
        "tables": [
            {"id": "t1", "name": "T1", "capacity": 2, "accessibility_features": ["wheelchair"]},
            {"id": "t2", "name": "T2", "capacity": 2},
        ],
        "must_sit_together": [["g1", "g2"]],
        "must_sit_apart": [["g1", "g3"]],
    }

    valid_resp = client.post(
        "/validate",
        json={
            "problem": problem_payload,
            "assignments": {"g1": "t1", "g2": "t1", "g3": "t2"},
        },
    )
    assert valid_resp.status_code == 200
    valid_body = valid_resp.json()
    assert valid_body["is_valid"] is True
    assert valid_body["status"] == "valid"
    assert valid_body["violations"] == []

    invalid_resp = client.post(
        "/validate",
        json={
            "problem": problem_payload,
            "assignments": {"g1": "t2", "g2": "t1", "g3": "t2"},
        },
    )
    assert invalid_resp.status_code == 200
    invalid_body = invalid_resp.json()
    assert invalid_body["is_valid"] is False
    assert invalid_body["status"] == "invalid"
    violation_types = {v["constraint_type"] for v in invalid_body["violations"]}
    assert {
        "must_sit_together_split",
        "must_sit_apart_same_table",
        "accessibility_unmet",
    } <= violation_types


def test_validate_endpoint_rejects_invalid_problem_inputs() -> None:
    resp = client.post(
        "/validate",
        json={
            "problem": {
                "guests": [{"id": "g1", "name": "A"}, {"id": "g1", "name": "B"}],
                "tables": [{"id": "t1", "name": "T1", "capacity": 2}],
            },
            "assignments": {"g1": "t1"},
        },
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["is_valid"] is False
    assert body["status"] == "invalid_input"
    assert len(body["errors"]) >= 1


def test_solve_endpoint_lambda_mode_end_to_end_with_mocked_boto3(
    monkeypatch,
) -> None:
    import io
    import json
    from lambda_handler import lambda_handler

    captured: dict[str, object] = {}

    class FakeLambdaClient:
        def invoke(self, **kwargs):
            captured["kwargs"] = kwargs
            event = json.loads(kwargs["Payload"].decode("utf-8"))
            result = lambda_handler(event)
            return {
                "StatusCode": 200,
                "Payload": io.BytesIO(json.dumps(result).encode("utf-8")),
            }

    monkeypatch.setenv("SHAADISMART_EXECUTION_MODE", "lambda")
    monkeypatch.setenv("SHAADISMART_LAMBDA_ENDPOINT_URL", "http://127.0.0.1:3001")
    monkeypatch.setenv("SHAADISMART_LAMBDA_FUNCTION_NAME", "ShaadiSmartSolverFunction")
    monkeypatch.setattr(
        "api.lambda_client._get_lambda_client",
        lambda endpoint_url, region_name, timeout_seconds: FakeLambdaClient(),
    )

    resp = client.post(
        "/solve",
        json={
            "guests": [
                {"id": "g1", "name": "Aarav", "preferred_table_id": "t1"},
                {"id": "g2", "name": "Diya", "preferred_table_id": "t1"},
            ],
            "tables": [{"id": "t1", "name": "Mandap", "capacity": 2}],
            "must_sit_together": [["g1", "g2"]],
            "config": {"seed": 11},
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["assignments"] == {"g1": "t1", "g2": "t1"}
    assert body["hard_constraint_violations"] == []
    assert captured["kwargs"]["FunctionName"] == "ShaadiSmartSolverFunction"
    assert captured["kwargs"]["InvocationType"] == "RequestResponse"


def test_solve_endpoint_lambda_mode_preserves_422_for_invalid_input(
    monkeypatch,
) -> None:
    monkeypatch.setenv("SHAADISMART_EXECUTION_MODE", "lambda")
    monkeypatch.setattr(
        "api.main.invoke_solve_lambda",
        lambda payload: {
            "status": "invalid_input",
            "assignments": {},
            "table_assignments": {},
            "optimization_score": 0.0,
            "execution_time_ms": 1.2,
            "hard_constraint_violations": [],
            "soft_preference_summary": None,
            "warnings": [],
            "explanation": "Invalid problem input: Duplicate guest ID.",
        },
    )

    resp = client.post(
        "/solve",
        json={
            "guests": [{"id": "g1", "name": "A"}],
            "tables": [{"id": "t1", "name": "T1", "capacity": 1}],
        },
    )
    assert resp.status_code == 422
    assert resp.json()["status"] == "invalid_input"


def test_solve_endpoint_lambda_mode_rejects_violated_success_result(
    monkeypatch,
) -> None:
    monkeypatch.setenv("SHAADISMART_EXECUTION_MODE", "lambda")
    monkeypatch.setattr(
        "api.main.invoke_solve_lambda",
        lambda payload: {
            "status": "success",
            "assignments": {"g1": "t1", "g2": "t1"},
            "table_assignments": {"t1": ["g1", "g2"]},
            "optimization_score": 100.0,
            "execution_time_ms": 2.0,
            "hard_constraint_violations": [],
            "soft_preference_summary": None,
            "warnings": [],
            "explanation": "Simulated tampered success.",
        },
    )

    resp = client.post(
        "/solve",
        json={
            "guests": [
                {"id": "g1", "name": "A"},
                {"id": "g2", "name": "B"},
            ],
            "tables": [
                {"id": "t1", "name": "T1", "capacity": 2},
                {"id": "t2", "name": "T2", "capacity": 2},
            ],
            "must_sit_apart": [["g1", "g2"]],
        },
    )
    assert resp.status_code == 500
    body = resp.json()
    assert body["status"] == "no_solution_found_within_search_budget"
    assert body["assignments"] == {}
    assert len(body["hard_constraint_violations"]) >= 1


def test_solve_endpoint_lambda_mode_handles_unreachable_endpoint_and_bad_mode(
    monkeypatch,
) -> None:
    from botocore.exceptions import EndpointConnectionError

    class FailingLambdaClient:
        def invoke(self, **kwargs):
            raise EndpointConnectionError(endpoint_url="http://127.0.0.1:3001")

    monkeypatch.setenv("SHAADISMART_EXECUTION_MODE", "lambda")
    monkeypatch.setenv("SHAADISMART_LAMBDA_ENDPOINT_URL", "http://127.0.0.1:3001")
    monkeypatch.setattr(
        "api.lambda_client._get_lambda_client",
        lambda endpoint_url, region_name, timeout_seconds: FailingLambdaClient(),
    )

    unreachable_resp = client.post(
        "/solve",
        json={
            "guests": [{"id": "g1", "name": "A"}],
            "tables": [{"id": "t1", "name": "T1", "capacity": 1}],
        },
    )
    assert unreachable_resp.status_code == 503
    assert "Could not reach local Lambda endpoint" in unreachable_resp.json()["detail"]

    monkeypatch.setenv("SHAADISMART_EXECUTION_MODE", "invalid_mode")
    bad_mode_resp = client.post(
        "/solve",
        json={
            "guests": [{"id": "g1", "name": "A"}],
            "tables": [{"id": "t1", "name": "T1", "capacity": 1}],
        },
    )
    assert bad_mode_resp.status_code == 500
    assert "Unsupported SHAADISMART_EXECUTION_MODE" in bad_mode_resp.json()["detail"]


def test_invoke_solve_lambda_rejects_empty_endpoint_url(monkeypatch) -> None:
    import pytest
    from api.lambda_client import LambdaInvocationError, invoke_solve_lambda

    monkeypatch.setenv("SHAADISMART_LAMBDA_ENDPOINT_URL", "")
    with pytest.raises(LambdaInvocationError) as exc_info:
        invoke_solve_lambda({"guests": [], "tables": []})
    assert exc_info.value.status_code == 503
