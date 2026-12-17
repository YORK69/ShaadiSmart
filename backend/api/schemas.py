"""Pydantic request and response schemas for the ShaadiSmart FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from solver import (  # noqa: E402
    Guest,
    HardConstraintViolation,
    OptimizationResult,
    SeatingProblem,
    SoftPreferenceSummary,
    SolverConfig,
    SolverStatus,
    Table,
)


class _StrictRequestModel(BaseModel):
    """Base request model rejecting unexpected extra fields."""

    model_config = ConfigDict(extra="forbid")


class GuestSchema(_StrictRequestModel):
    """Input schema for a single wedding guest."""

    id: str
    name: str
    family_group: str | None = None
    accessibility_requirements: list[str] = Field(default_factory=list)
    preferred_table_id: str | None = None
    preferred_area: str | None = None
    allowed_table_ids: list[str] | None = None
    excluded_table_ids: list[str] = Field(default_factory=list)


class TableSchema(_StrictRequestModel):
    """Input schema for a single seating table."""

    id: str
    name: str
    capacity: StrictInt
    accessibility_features: list[str] = Field(default_factory=list)
    area: str | None = None


class SolverConfigSchema(_StrictRequestModel):
    """Optional solver tuning and search-budget parameters."""

    max_restarts: StrictInt = 25
    max_local_search_steps: StrictInt = 500
    max_exact_search_nodes: StrictInt = 20_000
    time_budget_ms: StrictInt | StrictFloat = 2_000.0
    seed: StrictInt | None = 42
    family_split_penalty: StrictInt | StrictFloat = 4.0
    family_isolated_penalty: StrictInt | StrictFloat = 1.5
    preferred_table_penalty: StrictInt | StrictFloat = 3.0
    preferred_area_penalty: StrictInt | StrictFloat = 2.0


class SeatingProblemSchema(_StrictRequestModel):
    """Complete seating problem specification."""

    guests: list[GuestSchema]
    tables: list[TableSchema]
    must_sit_together: list[list[str]] = Field(default_factory=list)
    must_sit_apart: list[list[str]] = Field(default_factory=list)


class SolveRequest(SeatingProblemSchema):
    """Request body for ``POST /solve``."""

    config: SolverConfigSchema | None = None


class ValidateRequest(_StrictRequestModel):
    """Request body for ``POST /validate``."""

    problem: SeatingProblemSchema
    assignments: dict[str, str]


class HealthResponse(BaseModel):
    """Response body for ``GET /health``."""

    status: Literal["ok"]
    service: str
    version: str


class HardConstraintViolationSchema(BaseModel):
    """Serialized hard-constraint violation."""

    constraint_type: str
    message: str
    guest_ids: list[str] = Field(default_factory=list)
    table_id: str | None = None

    @classmethod
    def from_domain(
        cls, violation: HardConstraintViolation
    ) -> HardConstraintViolationSchema:
        return cls(
            constraint_type=violation.constraint_type,
            message=violation.message,
            guest_ids=list(violation.guest_ids),
            table_id=violation.table_id,
        )


class SoftPreferenceSummarySchema(BaseModel):
    """Serialized soft-preference breakdown."""

    total_penalty: float
    max_possible_penalty: float
    family_group_splits: int
    family_groups_kept_together: int
    total_family_groups: int
    preferred_table_satisfied: int
    preferred_table_total: int
    preferred_area_satisfied: int
    preferred_area_total: int
    details: list[str] = Field(default_factory=list)

    @classmethod
    def from_domain(
        cls, summary: SoftPreferenceSummary
    ) -> SoftPreferenceSummarySchema:
        return cls(
            total_penalty=summary.total_penalty,
            max_possible_penalty=summary.max_possible_penalty,
            family_group_splits=summary.family_group_splits,
            family_groups_kept_together=summary.family_groups_kept_together,
            total_family_groups=summary.total_family_groups,
            preferred_table_satisfied=summary.preferred_table_satisfied,
            preferred_table_total=summary.preferred_table_total,
            preferred_area_satisfied=summary.preferred_area_satisfied,
            preferred_area_total=summary.preferred_area_total,
            details=list(summary.details),
        )


class SolveResponse(BaseModel):
    """Response body for ``POST /solve``."""

    status: SolverStatus
    assignments: dict[str, str] = Field(default_factory=dict)
    table_assignments: dict[str, list[str]] = Field(default_factory=dict)
    optimization_score: float = 0.0
    execution_time_ms: float = 0.0
    hard_constraint_violations: list[HardConstraintViolationSchema] = Field(
        default_factory=list
    )
    soft_preference_summary: SoftPreferenceSummarySchema | None = None
    warnings: list[str] = Field(default_factory=list)
    explanation: str = ""

    @classmethod
    def from_domain(cls, result: OptimizationResult) -> SolveResponse:
        summary = (
            SoftPreferenceSummarySchema.from_domain(result.soft_preference_summary)
            if result.soft_preference_summary is not None
            else None
        )
        return cls(
            status=result.status,
            assignments=dict(result.assignments),
            table_assignments={
                tid: list(gids) for tid, gids in result.table_assignments.items()
            },
            optimization_score=result.optimization_score,
            execution_time_ms=result.execution_time_ms,
            hard_constraint_violations=[
                HardConstraintViolationSchema.from_domain(v)
                for v in result.hard_constraint_violations
            ],
            soft_preference_summary=summary,
            warnings=list(result.warnings),
            explanation=result.explanation,
        )


class ValidateResponse(BaseModel):
    """Response body for ``POST /validate``."""

    is_valid: bool
    status: Literal["valid", "invalid", "invalid_input"]
    execution_time_ms: float
    violations: list[HardConstraintViolationSchema] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    explanation: str


def to_solver_problem(schema: SeatingProblemSchema) -> SeatingProblem:
    """Convert a validated Pydantic seating problem into solver dataclasses."""
    guests = [
        Guest(
            id=g.id,
            name=g.name,
            family_group=g.family_group,
            accessibility_requirements=g.accessibility_requirements,
            preferred_table_id=g.preferred_table_id,
            preferred_area=g.preferred_area,
            allowed_table_ids=g.allowed_table_ids,
            excluded_table_ids=g.excluded_table_ids,
        )
        for g in schema.guests
    ]
    tables = [
        Table(
            id=t.id,
            name=t.name,
            capacity=t.capacity,
            accessibility_features=t.accessibility_features,
            area=t.area,
        )
        for t in schema.tables
    ]
    return SeatingProblem(
        guests=guests,
        tables=tables,
        must_sit_together=schema.must_sit_together,
        must_sit_apart=[tuple(pair) for pair in schema.must_sit_apart],  # type: ignore[misc]
    )


def to_solver_config(schema: SolverConfigSchema | None) -> SolverConfig | None:
    """Convert optional Pydantic config into ``SolverConfig``."""
    if schema is None:
        return None
    return SolverConfig(
        max_restarts=schema.max_restarts,
        max_local_search_steps=schema.max_local_search_steps,
        max_exact_search_nodes=schema.max_exact_search_nodes,
        time_budget_ms=schema.time_budget_ms,
        seed=schema.seed,
        family_split_penalty=schema.family_split_penalty,
        family_isolated_penalty=schema.family_isolated_penalty,
        preferred_table_penalty=schema.preferred_table_penalty,
        preferred_area_penalty=schema.preferred_area_penalty,
    )
