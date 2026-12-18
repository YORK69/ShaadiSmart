"""AWS Lambda handler for the ShaadiSmart seating optimization engine.

Uses only the Python standard library and the pure-stdlib ``solver`` package so
the Lambda deployment artifact remains self-contained with zero third-party
runtime dependencies.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from solver import (  # noqa: E402
    Guest,
    OptimizationResult,
    SeatingProblem,
    SolverConfig,
    SolverStatus,
    Table,
    optimize_seating,
    validate_arrangement,
)
from solver.validation import validate_problem_inputs  # noqa: E402

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)

_GUEST_KEYS = frozenset(
    {
        "id",
        "name",
        "family_group",
        "accessibility_requirements",
        "preferred_table_id",
        "preferred_area",
        "allowed_table_ids",
        "excluded_table_ids",
    }
)
_TABLE_KEYS = frozenset(
    {"id", "name", "capacity", "accessibility_features", "area"}
)
_PROBLEM_KEYS = frozenset(
    {"guests", "tables", "must_sit_together", "must_sit_apart"}
)
_SOLVE_KEYS = _PROBLEM_KEYS | frozenset({"config", "action"})
_CONFIG_KEYS = frozenset(
    {
        "max_restarts",
        "max_local_search_steps",
        "max_exact_search_nodes",
        "time_budget_ms",
        "seed",
        "family_split_penalty",
        "family_isolated_penalty",
        "preferred_table_penalty",
        "preferred_area_penalty",
    }
)


def _invalid_solve_response(message: str, start_time: float) -> dict[str, Any]:
    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    return {
        "status": SolverStatus.INVALID_INPUT.value,
        "assignments": {},
        "table_assignments": {},
        "optimization_score": 0.0,
        "execution_time_ms": elapsed_ms,
        "hard_constraint_violations": [],
        "soft_preference_summary": None,
        "warnings": [],
        "explanation": f"Invalid problem input: {message}",
    }


def _invalid_validate_response(
    errors: list[str], warnings: list[str], start_time: float
) -> dict[str, Any]:
    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    return {
        "is_valid": False,
        "status": "invalid_input",
        "execution_time_ms": elapsed_ms,
        "violations": [],
        "warnings": warnings,
        "errors": errors,
        "explanation": "Invalid problem input: " + " ".join(errors),
    }


def _parse_guest(raw: Any, index: int) -> Guest:
    if not isinstance(raw, dict):
        raise ValueError(f"Guest at index {index} must be an object.")
    extra = sorted(set(raw.keys()) - _GUEST_KEYS)
    if extra:
        raise ValueError(f"Guest at index {index} has unexpected field(s): {extra}.")
    for required in ("id", "name"):
        if required not in raw:
            raise ValueError(f"Guest at index {index} is missing required field '{required}'.")
    return Guest(
        id=raw["id"],
        name=raw["name"],
        family_group=raw.get("family_group"),
        accessibility_requirements=raw.get("accessibility_requirements", ()),
        preferred_table_id=raw.get("preferred_table_id"),
        preferred_area=raw.get("preferred_area"),
        allowed_table_ids=raw.get("allowed_table_ids"),
        excluded_table_ids=raw.get("excluded_table_ids", ()),
    )


def _parse_table(raw: Any, index: int) -> Table:
    if not isinstance(raw, dict):
        raise ValueError(f"Table at index {index} must be an object.")
    extra = sorted(set(raw.keys()) - _TABLE_KEYS)
    if extra:
        raise ValueError(f"Table at index {index} has unexpected field(s): {extra}.")
    for required in ("id", "name", "capacity"):
        if required not in raw:
            raise ValueError(f"Table at index {index} is missing required field '{required}'.")
    return Table(
        id=raw["id"],
        name=raw["name"],
        capacity=raw["capacity"],
        accessibility_features=raw.get("accessibility_features", ()),
        area=raw.get("area"),
    )


def _parse_problem(raw: Any) -> SeatingProblem:
    if not isinstance(raw, dict):
        raise ValueError("Problem payload must be a JSON object.")
    for required in ("guests", "tables"):
        if required not in raw:
            raise ValueError(f"Missing required field '{required}'.")
    raw_guests = raw["guests"]
    raw_tables = raw["tables"]
    if not isinstance(raw_guests, list):
        raise ValueError("Field 'guests' must be a list.")
    if not isinstance(raw_tables, list):
        raise ValueError("Field 'tables' must be a list.")

    guests = [_parse_guest(item, idx) for idx, item in enumerate(raw_guests)]
    tables = [_parse_table(item, idx) for idx, item in enumerate(raw_tables)]
    return SeatingProblem(
        guests=guests,
        tables=tables,
        must_sit_together=raw.get("must_sit_together", ()),
        must_sit_apart=raw.get("must_sit_apart", ()),
    )


def _parse_config(raw: Any) -> SolverConfig | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Field 'config' must be an object or null.")
    extra = sorted(set(raw.keys()) - _CONFIG_KEYS)
    if extra:
        raise ValueError(f"Solver config has unexpected field(s): {extra}.")
    defaults = SolverConfig()
    return SolverConfig(
        max_restarts=raw.get("max_restarts", defaults.max_restarts),
        max_local_search_steps=raw.get(
            "max_local_search_steps", defaults.max_local_search_steps
        ),
        max_exact_search_nodes=raw.get(
            "max_exact_search_nodes", defaults.max_exact_search_nodes
        ),
        time_budget_ms=raw.get("time_budget_ms", defaults.time_budget_ms),
        seed=raw.get("seed", defaults.seed),
        family_split_penalty=raw.get(
            "family_split_penalty", defaults.family_split_penalty
        ),
        family_isolated_penalty=raw.get(
            "family_isolated_penalty", defaults.family_isolated_penalty
        ),
        preferred_table_penalty=raw.get(
            "preferred_table_penalty", defaults.preferred_table_penalty
        ),
        preferred_area_penalty=raw.get(
            "preferred_area_penalty", defaults.preferred_area_penalty
        ),
    )


def serialize_optimization_result(result: OptimizationResult) -> dict[str, Any]:
    """Serialize ``OptimizationResult`` to the ``SolveResponse`` JSON structure."""
    summary_dict: dict[str, Any] | None = None
    if result.soft_preference_summary is not None:
        s = result.soft_preference_summary
        summary_dict = {
            "total_penalty": s.total_penalty,
            "max_possible_penalty": s.max_possible_penalty,
            "family_group_splits": s.family_group_splits,
            "family_groups_kept_together": s.family_groups_kept_together,
            "total_family_groups": s.total_family_groups,
            "preferred_table_satisfied": s.preferred_table_satisfied,
            "preferred_table_total": s.preferred_table_total,
            "preferred_area_satisfied": s.preferred_area_satisfied,
            "preferred_area_total": s.preferred_area_total,
            "details": list(s.details),
        }

    return {
        "status": result.status.value,
        "assignments": dict(result.assignments),
        "table_assignments": {
            tid: list(gids) for tid, gids in result.table_assignments.items()
        },
        "optimization_score": result.optimization_score,
        "execution_time_ms": result.execution_time_ms,
        "hard_constraint_violations": [
            {
                "constraint_type": v.constraint_type,
                "message": v.message,
                "guest_ids": list(v.guest_ids),
                "table_id": v.table_id,
            }
            for v in result.hard_constraint_violations
        ],
        "soft_preference_summary": summary_dict,
        "warnings": list(result.warnings),
        "explanation": result.explanation,
    }


def _handle_solve(payload: dict[str, Any], start_time: float) -> dict[str, Any]:
    extra = sorted(set(payload.keys()) - _SOLVE_KEYS)
    if extra:
        return _invalid_solve_response(
            f"Unexpected field(s) in solve payload: {extra}.", start_time
        )
    try:
        problem = _parse_problem(payload)
        config = _parse_config(payload.get("config"))
    except ValueError as exc:
        return _invalid_solve_response(str(exc), start_time)

    result = optimize_seating(problem, config)
    logger.info(
        "ShaadiSmart Lambda solve completed: guests=%d tables=%d status=%s time_ms=%.3f",
        len(problem.guests),
        len(problem.tables),
        result.status.value,
        result.execution_time_ms,
    )
    return serialize_optimization_result(result)


def _handle_validate(payload: dict[str, Any], start_time: float) -> dict[str, Any]:
    allowed = frozenset({"action", "problem", "assignments"})
    extra = sorted(set(payload.keys()) - allowed)
    if extra:
        return _invalid_validate_response(
            [f"Unexpected field(s) in validate payload: {extra}."], [], start_time
        )
    if "problem" not in payload or "assignments" not in payload:
        return _invalid_validate_response(
            ["Validate payload must include 'problem' and 'assignments'."],
            [],
            start_time,
        )

    raw_problem = payload["problem"]
    if not isinstance(raw_problem, dict):
        return _invalid_validate_response(
            ["Field 'problem' must be an object."], [], start_time
        )
    extra_problem = sorted(set(raw_problem.keys()) - _PROBLEM_KEYS)
    if extra_problem:
        return _invalid_validate_response(
            [f"Unexpected field(s) in problem: {extra_problem}."], [], start_time
        )

    raw_assignments = payload["assignments"]
    if not isinstance(raw_assignments, dict) or not all(
        isinstance(k, str) and isinstance(v, str)
        for k, v in raw_assignments.items()
    ):
        return _invalid_validate_response(
            ["Field 'assignments' must be a string-to-string mapping."], [], start_time
        )

    try:
        problem = _parse_problem(raw_problem)
    except ValueError as exc:
        return _invalid_validate_response([str(exc)], [], start_time)

    errors, warnings = validate_problem_inputs(problem, SolverConfig())
    if errors:
        return _invalid_validate_response(errors, warnings, start_time)

    report = validate_arrangement(problem, raw_assignments)
    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    explanation = (
        "Arrangement satisfies all hard constraints."
        if report.is_valid
        else f"Arrangement has {len(report.violations)} hard-constraint violation(s)."
    )
    return {
        "is_valid": report.is_valid,
        "status": "valid" if report.is_valid else "invalid",
        "execution_time_ms": elapsed_ms,
        "violations": [
            {
                "constraint_type": v.constraint_type,
                "message": v.message,
                "guest_ids": list(v.guest_ids),
                "table_id": v.table_id,
            }
            for v in report.violations
        ],
        "warnings": warnings,
        "errors": [],
        "explanation": explanation,
    }


def _unwrap_event(event: Any) -> dict[str, Any]:
    if isinstance(event, str):
        parsed = json.loads(event)
        if not isinstance(parsed, dict):
            raise ValueError("Event JSON must decode to an object.")
        return parsed
    if not isinstance(event, dict):
        raise ValueError("Lambda event must be a JSON object.")
    # Support optional API Gateway / Function URL body envelope if supplied.
    if "body" in event and "guests" not in event and "problem" not in event:
        body = event["body"]
        if isinstance(body, str):
            parsed_body = json.loads(body)
            if not isinstance(parsed_body, dict):
                raise ValueError("Request body must decode to a JSON object.")
            return parsed_body
        if isinstance(body, dict):
            return body
    return event


def lambda_handler(event: Any, context: Any = None) -> dict[str, Any]:
    """AWS Lambda entrypoint for ShaadiSmart seating optimization."""
    del context
    start_time = time.perf_counter()
    try:
        payload = _unwrap_event(event)
    except (json.JSONDecodeError, ValueError) as exc:
        return _invalid_solve_response(str(exc), start_time)

    action = payload.get("action", "solve")
    if action == "solve":
        return _handle_solve(payload, start_time)
    if action == "validate":
        return _handle_validate(payload, start_time)
    return _invalid_solve_response(
        f"Unsupported Lambda action '{action}'. Expected 'solve' or 'validate'.",
        start_time,
    )
