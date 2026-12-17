"""Soft preference scoring and summary generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .models import (
    Guest,
    SoftPreferenceSummary,
    SolverConfig,
    Table,
)
from .validation import normalize_token


@dataclass(frozen=True)
class PreparedPreferences:
    """Pre-indexed soft preferences mapped to seating unit and table indices."""

    num_tables: int
    table_areas: tuple[str | None, ...]
    # Each entry: (family_name, total_members, tuple_of_(unit_idx, member_count))
    family_groups: tuple[tuple[str, int, tuple[tuple[int, int], ...]], ...]
    # Per unit: tuple of (preferred_table_idx_or_-1, guest_count)
    unit_pref_tables: tuple[tuple[tuple[int, int], ...], ...]
    # Per unit: tuple of (normalized_preferred_area, guest_count)
    unit_pref_areas: tuple[tuple[tuple[str, int], ...], ...]
    # Precomputed direct (table + area) penalty per (unit_idx, table_idx)
    unit_table_direct_penalty: tuple[tuple[float, ...], ...]
    preferred_table_total: int
    preferred_area_total: int
    max_possible_penalty: float


def prepare_preferences(
    unit_guests: Sequence[Sequence[Guest]],
    tables: Sequence[Table],
    config: SolverConfig,
) -> PreparedPreferences:
    """Precompute preference structures from seating units and tables."""
    num_tables = len(tables)
    table_idx_by_id = {table.id: idx for idx, table in enumerate(tables)}
    table_areas = tuple(
        normalize_token(t.area) if (t.area and t.area.strip()) else None
        for t in tables
    )

    family_map: dict[str, dict[int, int]] = {}
    family_sizes: dict[str, int] = {}
    unit_pref_tables_list: list[tuple[tuple[int, int], ...]] = []
    unit_pref_areas_list: list[tuple[tuple[str, int], ...]] = []
    pref_table_total = 0
    pref_area_total = 0

    for u_idx, guests in enumerate(unit_guests):
        t_counts: dict[int, int] = {}
        a_counts: dict[str, int] = {}
        for guest in guests:
            if guest.family_group and guest.family_group.strip():
                fam_key = guest.family_group.strip()
                family_sizes[fam_key] = family_sizes.get(fam_key, 0) + 1
                unit_map = family_map.setdefault(fam_key, {})
                unit_map[u_idx] = unit_map.get(u_idx, 0) + 1

            if guest.preferred_table_id is not None:
                pref_table_total += 1
                t_idx = table_idx_by_id.get(guest.preferred_table_id, -1)
                t_counts[t_idx] = t_counts.get(t_idx, 0) + 1

            if guest.preferred_area is not None and guest.preferred_area.strip():
                pref_area_total += 1
                norm_area = normalize_token(guest.preferred_area)
                a_counts[norm_area] = a_counts.get(norm_area, 0) + 1

        unit_pref_tables_list.append(tuple(t_counts.items()))
        unit_pref_areas_list.append(tuple(a_counts.items()))

    # Only families with >= 2 guests can be split or kept together.
    family_groups_list: list[tuple[str, int, tuple[tuple[int, int], ...]]] = []
    max_family_penalty = 0.0
    for fam_name in sorted(family_map):
        total_members = family_sizes[fam_name]
        if total_members < 2:
            continue
        unit_weights = tuple(sorted(family_map[fam_name].items()))
        family_groups_list.append((fam_name, total_members, unit_weights))
        if num_tables >= 2:
            max_splits = min(total_members, num_tables) - 1
            # With more members than tables, at least one table must hold 2+ members.
            max_isolated = (
                total_members
                if total_members <= num_tables
                else num_tables - 1
            )
            max_family_penalty += (
                max_splits * config.family_split_penalty
                + max_isolated * config.family_isolated_penalty
            )

    direct_penalties: list[tuple[float, ...]] = []
    for u_idx in range(len(unit_guests)):
        row: list[float] = []
        pref_tables = unit_pref_tables_list[u_idx]
        pref_areas = unit_pref_areas_list[u_idx]
        for t_idx in range(num_tables):
            p = 0.0
            for pref_t, count in pref_tables:
                if t_idx != pref_t:
                    p += count * config.preferred_table_penalty
            t_area = table_areas[t_idx]
            for pref_a, count in pref_areas:
                if t_area != pref_a:
                    p += count * config.preferred_area_penalty
            row.append(p)
        direct_penalties.append(tuple(row))

    max_possible_penalty = (
        max_family_penalty
        + pref_table_total * config.preferred_table_penalty
        + pref_area_total * config.preferred_area_penalty
    )

    return PreparedPreferences(
        num_tables=num_tables,
        table_areas=table_areas,
        family_groups=tuple(family_groups_list),
        unit_pref_tables=tuple(unit_pref_tables_list),
        unit_pref_areas=tuple(unit_pref_areas_list),
        unit_table_direct_penalty=tuple(direct_penalties),
        preferred_table_total=pref_table_total,
        preferred_area_total=pref_area_total,
        max_possible_penalty=max_possible_penalty,
    )


def evaluate_total_penalty(
    prepared: PreparedPreferences,
    unit_to_table: Sequence[int],
    config: SolverConfig,
) -> float:
    """Compute the exact total soft preference penalty for an assignment."""
    penalty = 0.0

    direct = prepared.unit_table_direct_penalty
    for u_idx, t_idx in enumerate(unit_to_table):
        penalty += direct[u_idx][t_idx]

    split_w = config.family_split_penalty
    iso_w = config.family_isolated_penalty
    for _, _, unit_weights in prepared.family_groups:
        counts_by_table: dict[int, int] = {}
        for u_idx, member_count in unit_weights:
            t_idx = unit_to_table[u_idx]
            counts_by_table[t_idx] = counts_by_table.get(t_idx, 0) + member_count

        num_used = len(counts_by_table)
        if num_used > 1:
            penalty += (num_used - 1) * split_w
            isolated = sum(1 for c in counts_by_table.values() if c == 1)
            penalty += isolated * iso_w

    return penalty


def build_soft_preference_summary(
    prepared: PreparedPreferences,
    unit_to_table: Sequence[int],
    config: SolverConfig,
) -> tuple[SoftPreferenceSummary, float]:
    """Build a detailed ``SoftPreferenceSummary`` and normalized 0-100 score."""
    total_penalty = evaluate_total_penalty(prepared, unit_to_table, config)

    family_splits = 0
    families_kept_together = 0
    details: list[str] = []

    for fam_name, _, unit_weights in prepared.family_groups:
        counts_by_table: dict[int, int] = {}
        for u_idx, member_count in unit_weights:
            t_idx = unit_to_table[u_idx]
            counts_by_table[t_idx] = counts_by_table.get(t_idx, 0) + member_count

        num_used = len(counts_by_table)
        if num_used == 1:
            families_kept_together += 1
        else:
            splits = num_used - 1
            family_splits += splits
            details.append(
                f"Family/group '{fam_name}' is split across {num_used} tables."
            )

    pref_table_satisfied = 0
    for u_idx, t_idx in enumerate(unit_to_table):
        for pref_t, count in prepared.unit_pref_tables[u_idx]:
            if t_idx == pref_t:
                pref_table_satisfied += count

    pref_area_satisfied = 0
    for u_idx, t_idx in enumerate(unit_to_table):
        t_area = prepared.table_areas[t_idx]
        for pref_a, count in prepared.unit_pref_areas[u_idx]:
            if t_area == pref_a:
                pref_area_satisfied += count

    if prepared.max_possible_penalty <= 0.0:
        score = 100.0
    else:
        raw_score = 100.0 * (1.0 - total_penalty / prepared.max_possible_penalty)
        score = round(max(0.0, min(100.0, raw_score)), 2)

    summary = SoftPreferenceSummary(
        total_penalty=round(total_penalty, 4),
        max_possible_penalty=round(prepared.max_possible_penalty, 4),
        family_group_splits=family_splits,
        family_groups_kept_together=families_kept_together,
        total_family_groups=len(prepared.family_groups),
        preferred_table_satisfied=pref_table_satisfied,
        preferred_table_total=prepared.preferred_table_total,
        preferred_area_satisfied=pref_area_satisfied,
        preferred_area_total=prepared.preferred_area_total,
        details=tuple(details),
    )
    return summary, score
