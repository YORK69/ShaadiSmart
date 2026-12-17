"""Data models and configuration types for the ShaadiSmart seating optimizer."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Sequence


class SolverStatus(str, Enum):
    """Outcome status of a seating optimization run."""

    SUCCESS = "success"
    INFEASIBLE = "infeasible"
    INVALID_INPUT = "invalid_input"
    SEARCH_BUDGET_EXHAUSTED = "no_solution_found_within_search_budget"


def _safe_tuple(value: object) -> object:
    """Coerce non-string iterable collections to tuples; leave invalid types for validation."""
    if isinstance(value, (str, bytes, dict)):
        return value
    if hasattr(value, "__iter__"):
        return tuple(value)  # type: ignore[arg-type]
    return value


@dataclass(frozen=True)
class Guest:
    """Represents a wedding guest and their seating constraints/preferences."""

    id: str
    name: str
    family_group: str | None = None
    accessibility_requirements: Sequence[str] = ()
    preferred_table_id: str | None = None
    preferred_area: str | None = None
    allowed_table_ids: Sequence[str] | None = None
    excluded_table_ids: Sequence[str] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "accessibility_requirements",
            _safe_tuple(self.accessibility_requirements),
        )
        if self.allowed_table_ids is not None:
            object.__setattr__(
                self,
                "allowed_table_ids",
                _safe_tuple(self.allowed_table_ids),
            )
        object.__setattr__(
            self,
            "excluded_table_ids",
            _safe_tuple(self.excluded_table_ids),
        )


@dataclass(frozen=True)
class Table:
    """Represents a seating table with capacity and accessibility/area metadata."""

    id: str
    name: str
    capacity: int
    accessibility_features: Sequence[str] = ()
    area: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "accessibility_features",
            _safe_tuple(self.accessibility_features),
        )


@dataclass(frozen=True)
class SeatingProblem:
    """Complete problem specification passed to the seating optimizer."""

    guests: Sequence[Guest]
    tables: Sequence[Table]
    must_sit_together: Sequence[Sequence[str]] = ()
    must_sit_apart: Sequence[tuple[str, str]] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "guests", _safe_tuple(self.guests))
        object.__setattr__(self, "tables", _safe_tuple(self.tables))
        together = _safe_tuple(self.must_sit_together)
        if isinstance(together, tuple):
            together = tuple(_safe_tuple(group) for group in together)
        object.__setattr__(self, "must_sit_together", together)
        apart = _safe_tuple(self.must_sit_apart)
        if isinstance(apart, tuple):
            apart = tuple(_safe_tuple(pair) for pair in apart)
        object.__setattr__(self, "must_sit_apart", apart)


@dataclass(frozen=True)
class SolverConfig:
    """Tunable parameters and search budgets for the seating optimizer."""

    max_restarts: int = 25
    max_local_search_steps: int = 500
    max_exact_search_nodes: int = 20_000
    time_budget_ms: float = 2_000.0
    seed: int | None = 42
    family_split_penalty: float = 4.0
    family_isolated_penalty: float = 1.5
    preferred_table_penalty: float = 3.0
    preferred_area_penalty: float = 2.0


@dataclass(frozen=True)
class HardConstraintViolation:
    """Describes a single hard constraint violation found during validation."""

    constraint_type: str
    message: str
    guest_ids: tuple[str, ...] = ()
    table_id: str | None = None


@dataclass(frozen=True)
class SoftPreferenceSummary:
    """Breakdown of soft preference satisfaction for a valid seating plan."""

    total_penalty: float
    max_possible_penalty: float
    family_group_splits: int
    family_groups_kept_together: int
    total_family_groups: int
    preferred_table_satisfied: int
    preferred_table_total: int
    preferred_area_satisfied: int
    preferred_area_total: int
    details: tuple[str, ...] = ()


@dataclass
class OptimizationResult:
    """Final output returned by the ShaadiSmart seating optimizer."""

    status: SolverStatus
    assignments: dict[str, str] = field(default_factory=dict)
    table_assignments: dict[str, tuple[str, ...]] = field(default_factory=dict)
    optimization_score: float = 0.0
    execution_time_ms: float = 0.0
    hard_constraint_violations: list[HardConstraintViolation] = field(
        default_factory=list
    )
    soft_preference_summary: SoftPreferenceSummary | None = None
    warnings: list[str] = field(default_factory=list)
    explanation: str = ""
