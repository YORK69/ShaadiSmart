"""ShaadiSmart Phase 2 wedding seating optimization package."""

from .models import (
    Guest,
    HardConstraintViolation,
    OptimizationResult,
    SeatingProblem,
    SoftPreferenceSummary,
    SolverConfig,
    SolverStatus,
    Table,
)
from .optimizer import optimize_seating
from .union_find import UnionFind
from .validation import ValidationReport, validate_arrangement

__all__ = [
    "Guest",
    "HardConstraintViolation",
    "OptimizationResult",
    "SeatingProblem",
    "SoftPreferenceSummary",
    "SolverConfig",
    "SolverStatus",
    "Table",
    "UnionFind",
    "ValidationReport",
    "optimize_seating",
    "validate_arrangement",
]
