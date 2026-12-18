"""FastAPI application for the ShaadiSmart wedding seating optimizer.

Stateless HTTP layer exposing health, solve, and validation endpoints over the
independent ``backend/solver`` package. Designed to run locally with Uvicorn
and remain compatible with future ASGI-to-AWS Lambda adapters (e.g. Mangum)
without deploying any cloud resources now.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from solver import (  # noqa: E402
    SolverConfig,
    SolverStatus,
    optimize_seating,
    validate_arrangement,
)
from solver.validation import validate_problem_inputs  # noqa: E402

from .lambda_client import (  # noqa: E402
    LambdaInvocationError,
    get_execution_mode,
    invoke_solve_lambda,
)
from .schemas import (  # noqa: E402
    HardConstraintViolationSchema,
    HealthResponse,
    SolveRequest,
    SolveResponse,
    ValidateRequest,
    ValidateResponse,
    to_solver_config,
    to_solver_problem,
)

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _get_cors_origins() -> list[str]:
    raw = os.getenv("SHAADISMART_CORS_ORIGINS", "").strip()
    if not raw:
        return list(DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    application = FastAPI(
        title="ShaadiSmart Seating API",
        description="REST API for wedding seating optimization and constraint validation.",
        version="0.1.0",
        root_path=os.getenv("SHAADISMART_ROOT_PATH", ""),
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.get("/health", response_model=HealthResponse, tags=["health"])
    def health_check() -> HealthResponse:
        """Return service health status."""
        return HealthResponse(
            status="ok",
            service="shaadismart-api",
            version=application.version,
        )

    @application.post(
        "/solve",
        response_model=SolveResponse,
        responses={422: {"model": SolveResponse}},
        tags=["seating"],
    )
    def solve_seating(payload: SolveRequest) -> SolveResponse | JSONResponse:
        """Optimize wedding seating for the supplied guests, tables, and constraints."""
        problem = to_solver_problem(payload)

        try:
            mode = get_execution_mode()
        except LambdaInvocationError as exc:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": str(exc)},
            )

        if mode == "lambda":
            try:
                raw_lambda_result = invoke_solve_lambda(payload.model_dump())
                response = SolveResponse.model_validate(raw_lambda_result)
            except LambdaInvocationError as exc:
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"detail": str(exc)},
                )
            except Exception as exc:
                return JSONResponse(
                    status_code=502,
                    content={"detail": f"Invalid response from local Lambda: {exc}"},
                )

            if response.status == SolverStatus.SUCCESS:
                report = validate_arrangement(problem, response.assignments)
                if response.hard_constraint_violations or not report.is_valid:
                    violations = (
                        response.hard_constraint_violations
                        or [
                            HardConstraintViolationSchema.from_domain(v)
                            for v in report.violations
                        ]
                    )
                    rejected = SolveResponse(
                        status=SolverStatus.SEARCH_BUDGET_EXHAUSTED,
                        assignments={},
                        table_assignments={},
                        optimization_score=0.0,
                        execution_time_ms=response.execution_time_ms,
                        hard_constraint_violations=violations,
                        soft_preference_summary=None,
                        warnings=list(response.warnings),
                        explanation=(
                            "Lambda result failed independent validation and was rejected."
                        ),
                    )
                    return JSONResponse(status_code=500, content=rejected.model_dump())
        else:
            config = to_solver_config(payload.config)
            result = optimize_seating(problem, config)

            # Defense-in-depth: never return a successful status with violations.
            if result.status == SolverStatus.SUCCESS and result.hard_constraint_violations:
                response = SolveResponse.from_domain(result)
                response.status = SolverStatus.SEARCH_BUDGET_EXHAUSTED
                response.assignments = {}
                response.table_assignments = {}
                response.optimization_score = 0.0
                response.explanation = (
                    "Result rejected because hard-constraint violations were present."
                )
                return JSONResponse(status_code=500, content=response.model_dump())

            response = SolveResponse.from_domain(result)

        if response.status == SolverStatus.INVALID_INPUT:
            return JSONResponse(status_code=422, content=response.model_dump())
        return response

    @application.post(
        "/validate",
        response_model=ValidateResponse,
        responses={422: {"model": ValidateResponse}},
        tags=["seating"],
    )
    def validate_seating(
        payload: ValidateRequest,
    ) -> ValidateResponse | JSONResponse:
        """Independently validate a proposed guest-to-table assignment."""
        start_time = time.perf_counter()
        problem = to_solver_problem(payload.problem)
        errors, warnings = validate_problem_inputs(problem, SolverConfig())
        if errors:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
            response = ValidateResponse(
                is_valid=False,
                status="invalid_input",
                execution_time_ms=elapsed_ms,
                violations=[],
                warnings=warnings,
                errors=errors,
                explanation="Invalid problem input: " + " ".join(errors),
            )
            return JSONResponse(status_code=422, content=response.model_dump())

        report = validate_arrangement(problem, payload.assignments)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        explanation = (
            "Arrangement satisfies all hard constraints."
            if report.is_valid
            else f"Arrangement has {len(report.violations)} hard-constraint violation(s)."
        )
        return ValidateResponse(
            is_valid=report.is_valid,
            status="valid" if report.is_valid else "invalid",
            execution_time_ms=elapsed_ms,
            violations=[
                HardConstraintViolationSchema.from_domain(v)
                for v in report.violations
            ],
            warnings=warnings,
            errors=[],
            explanation=explanation,
        )

    return application


app = create_app()
