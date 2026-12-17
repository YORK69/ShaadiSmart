"""Input validation and independent arrangement verification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from .models import (
    Guest,
    HardConstraintViolation,
    SeatingProblem,
    SolverConfig,
    Table,
)


@dataclass(frozen=True)
class ValidationReport:
    """Result of independently checking a seating arrangement."""

    is_valid: bool
    violations: list[HardConstraintViolation]


def normalize_token(value: str) -> str:
    """Normalize feature or area names for case-insensitive matching."""
    return value.strip().lower()


def normalized_features(values: tuple[str, ...] | list[str]) -> frozenset[str]:
    """Convert raw feature strings into a normalized non-empty frozenset."""
    return frozenset(normalize_token(v) for v in values if v and v.strip())


def is_table_eligible_for_guest(
    guest: Guest, table: Table
) -> tuple[bool, str | None]:
    """Check whether ``table`` satisfies all eligibility rules for ``guest``."""
    required = normalized_features(guest.accessibility_requirements)
    available = normalized_features(table.accessibility_features)
    missing_features = sorted(required - available)
    if missing_features:
        return (
            False,
            f"Table '{table.id}' lacks accessibility feature(s): "
            f"{', '.join(missing_features)}.",
        )

    if guest.allowed_table_ids is not None and table.id not in guest.allowed_table_ids:
        return (
            False,
            f"Table '{table.id}' is not in guest '{guest.id}' allowed tables.",
        )

    if table.id in guest.excluded_table_ids:
        return (
            False,
            f"Table '{table.id}' is excluded for guest '{guest.id}'.",
        )

    return True, None


def validate_problem_inputs(
    problem: SeatingProblem, config: SolverConfig
) -> tuple[list[str], list[str]]:
    """Validate structural integrity of problem inputs and solver configuration.

    Returns ``(errors, warnings)``. Any non-empty ``errors`` list means the
    input cannot be solved and must return ``invalid_input``.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if config.max_restarts < 1:
        errors.append("SolverConfig.max_restarts must be at least 1.")
    if config.max_local_search_steps < 0:
        errors.append("SolverConfig.max_local_search_steps cannot be negative.")
    if config.max_exact_search_nodes < 0:
        errors.append("SolverConfig.max_exact_search_nodes cannot be negative.")
    if config.time_budget_ms <= 0:
        errors.append("SolverConfig.time_budget_ms must be greater than 0.")
    if (
        config.family_split_penalty < 0
        or config.family_isolated_penalty < 0
        or config.preferred_table_penalty < 0
        or config.preferred_area_penalty < 0
    ):
        errors.append("Penalty weights in SolverConfig cannot be negative.")

    guest_by_id: dict[str, Guest] = {}
    for index, guest in enumerate(problem.guests):
        if not isinstance(guest.id, str) or not guest.id.strip():
            errors.append(f"Guest at index {index} has an empty or invalid ID.")
            continue
        if guest.id in guest_by_id:
            errors.append(f"Duplicate guest ID detected: '{guest.id}'.")
            continue
        if not isinstance(guest.name, str) or not guest.name.strip():
            errors.append(f"Guest '{guest.id}' has an empty or invalid name.")
        guest_by_id[guest.id] = guest

    table_by_id: dict[str, Table] = {}
    for index, table in enumerate(problem.tables):
        if not isinstance(table.id, str) or not table.id.strip():
            errors.append(f"Table at index {index} has an empty or invalid ID.")
            continue
        if table.id in table_by_id:
            errors.append(f"Duplicate table ID detected: '{table.id}'.")
            continue
        if not isinstance(table.name, str) or not table.name.strip():
            errors.append(f"Table '{table.id}' has an empty or invalid name.")
        if (
            isinstance(table.capacity, bool)
            or not isinstance(table.capacity, int)
            or table.capacity < 1
        ):
            errors.append(
                f"Table '{table.id}' must have a positive integer capacity."
            )
        table_by_id[table.id] = table

    # Validate explicit table filters on guests.
    for guest in guest_by_id.values():
        if guest.allowed_table_ids is not None:
            for tid in guest.allowed_table_ids:
                if tid not in table_by_id:
                    errors.append(
                        f"Guest '{guest.id}' references unknown table '{tid}' "
                        "in allowed_table_ids."
                    )
        for tid in guest.excluded_table_ids:
            if tid not in table_by_id:
                errors.append(
                    f"Guest '{guest.id}' references unknown table '{tid}' "
                    "in excluded_table_ids."
                )

    # Validate must-sit-together groups.
    for idx, group in enumerate(problem.must_sit_together):
        if len(group) == 0:
            errors.append(f"must_sit_together group at index {idx} is empty.")
            continue
        if len(group) == 1:
            warnings.append(
                f"must_sit_together group at index {idx} contains only one guest "
                f"('{group[0]}') and has no effect."
            )
        for gid in group:
            if gid not in guest_by_id:
                errors.append(
                    f"must_sit_together group at index {idx} references unknown "
                    f"guest ID '{gid}'."
                )

    # Validate must-sit-apart pairs.
    for idx, pair in enumerate(problem.must_sit_apart):
        if len(pair) != 2:
            errors.append(
                f"must_sit_apart entry at index {idx} must contain exactly 2 guest IDs."
            )
            continue
        for gid in pair:
            if gid not in guest_by_id:
                errors.append(
                    f"must_sit_apart pair at index {idx} references unknown "
                    f"guest ID '{gid}'."
                )

    # If there are already hard input errors, return before soft preference checks.
    if errors:
        return errors, warnings

    available_areas = {
        normalize_token(t.area)
        for t in table_by_id.values()
        if t.area and t.area.strip()
    }
    for guest in guest_by_id.values():
        if guest.preferred_table_id is not None:
            pref_table = table_by_id.get(guest.preferred_table_id)
            if pref_table is None:
                warnings.append(
                    f"Guest '{guest.id}' prefers unknown table "
                    f"'{guest.preferred_table_id}'."
                )
            else:
                eligible, reason = is_table_eligible_for_guest(guest, pref_table)
                if not eligible:
                    warnings.append(
                        f"Guest '{guest.id}' prefers ineligible table "
                        f"'{pref_table.id}': {reason}"
                    )

        if guest.preferred_area is not None and guest.preferred_area.strip():
            if normalize_token(guest.preferred_area) not in available_areas:
                warnings.append(
                    f"Guest '{guest.id}' prefers area '{guest.preferred_area}', "
                    "which does not match any table."
                )

    return errors, warnings


def validate_arrangement(
    problem: SeatingProblem, assignments: Mapping[str, str]
) -> ValidationReport:
    """Independently verify all 6 hard constraints on a guest-to-table mapping.

    Does not rely on solver internal data structures (e.g., Union-Find or
    SeatingUnit) so that bugs in optimization logic can always be caught.
    """
    violations: list[HardConstraintViolation] = []
    guest_by_id = {g.id: g for g in problem.guests}
    table_by_id = {t.id: t for t in problem.tables}

    # 1. Every guest is assigned exactly once & assigned tables exist.
    for guest in problem.guests:
        if guest.id not in assignments:
            violations.append(
                HardConstraintViolation(
                    constraint_type="unassigned_guest",
                    message=f"Guest '{guest.id}' ({guest.name}) is not assigned to any table.",
                    guest_ids=(guest.id,),
                )
            )

    table_occupants: dict[str, list[str]] = {t.id: [] for t in problem.tables}
    for guest_id, table_id in assignments.items():
        if guest_id not in guest_by_id:
            violations.append(
                HardConstraintViolation(
                    constraint_type="unknown_guest",
                    message=f"Assignment references unknown guest ID '{guest_id}'.",
                    guest_ids=(guest_id,),
                    table_id=table_id,
                )
            )
            continue
        if table_id not in table_by_id:
            violations.append(
                HardConstraintViolation(
                    constraint_type="unknown_table",
                    message=f"Guest '{guest_id}' is assigned to unknown table '{table_id}'.",
                    guest_ids=(guest_id,),
                    table_id=table_id,
                )
            )
            continue
        table_occupants[table_id].append(guest_id)

    # 2. No table exceeds its capacity.
    for table in problem.tables:
        occupants = table_occupants[table.id]
        if len(occupants) > table.capacity:
            violations.append(
                HardConstraintViolation(
                    constraint_type="capacity_exceeded",
                    message=(
                        f"Table '{table.id}' ({table.name}) has {len(occupants)} guests, "
                        f"exceeding capacity {table.capacity}."
                    ),
                    guest_ids=tuple(occupants),
                    table_id=table.id,
                )
            )

    # 3. Must-sit-together groups share a table.
    for group in problem.must_sit_together:
        if len(group) < 2:
            continue
        assigned_tables = {assignments[gid] for gid in group if gid in assignments}
        if len(assigned_tables) > 1:
            violations.append(
                HardConstraintViolation(
                    constraint_type="must_sit_together_split",
                    message=(
                        f"Must-sit-together group {list(group)} was split across "
                        f"tables {sorted(assigned_tables)}."
                    ),
                    guest_ids=tuple(group),
                )
            )

    # 4. Must-sit-apart pairs never share a table.
    for g1, g2 in problem.must_sit_apart:
        if g1 in assignments and g2 in assignments:
            if assignments[g1] == assignments[g2]:
                violations.append(
                    HardConstraintViolation(
                        constraint_type="must_sit_apart_same_table",
                        message=(
                            f"Must-sit-apart guests '{g1}' and '{g2}' were both "
                            f"assigned to table '{assignments[g1]}'."
                        ),
                        guest_ids=(g1, g2),
                        table_id=assignments[g1],
                    )
                )

    # 5 & 6. Accessibility requirements and table eligibility are respected.
    for guest in problem.guests:
        table_id = assignments.get(guest.id)
        if table_id is None or table_id not in table_by_id:
            continue
        table = table_by_id[table_id]
        required = normalized_features(guest.accessibility_requirements)
        available = normalized_features(table.accessibility_features)
        missing_features = sorted(required - available)
        if missing_features:
            violations.append(
                HardConstraintViolation(
                    constraint_type="accessibility_unmet",
                    message=(
                        f"Guest '{guest.id}' requires {missing_features} which table "
                        f"'{table.id}' does not provide."
                    ),
                    guest_ids=(guest.id,),
                    table_id=table.id,
                )
            )
            continue

        eligible, reason = is_table_eligible_for_guest(guest, table)
        if not eligible:
            violations.append(
                HardConstraintViolation(
                    constraint_type="table_ineligible",
                    message=reason or f"Table '{table.id}' is ineligible for '{guest.id}'.",
                    guest_ids=(guest.id,),
                    table_id=table.id,
                )
            )

    return ValidationReport(is_valid=len(violations) == 0, violations=violations)
