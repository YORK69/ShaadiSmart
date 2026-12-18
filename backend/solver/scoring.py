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
    # Per unit: tuple of (family_idx, member_count) for families with >= 2 members
    unit_family_weights: tuple[tuple[tuple[int, int], ...], ...]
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
    unit_family_lists: list[list[tuple[int, int]]] = [
        [] for _ in range(len(unit_guests))
    ]
    max_family_penalty = 0.0
    for fam_name in sorted(family_map):
        total_members = family_sizes[fam_name]
        if total_members < 2:
            continue
        fam_idx = len(family_groups_list)
        unit_weights = tuple(sorted(family_map[fam_name].items()))
        family_groups_list.append((fam_name, total_members, unit_weights))
        for u_idx, member_count in unit_weights:
            unit_family_lists[u_idx].append((fam_idx, member_count))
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
        unit_family_weights=tuple(tuple(items) for items in unit_family_lists),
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


class LocalSearchScorer:
    """Maintains incremental per-family state for O(1) move and swap deltas."""

    def __init__(
        self,
        prepared: PreparedPreferences,
        unit_to_table: Sequence[int],
        config: SolverConfig,
    ) -> None:
        self._direct = prepared.unit_table_direct_penalty
        self._unit_families = prepared.unit_family_weights
        self._split_w = config.family_split_penalty
        self._iso_w = config.family_isolated_penalty

        self._family_counts: list[dict[int, int]] = []
        self._family_used: list[int] = []
        self._family_isolated: list[int] = []
        self._family_penalties: list[float] = []

        self.direct_penalty = 0.0
        for u_idx, t_idx in enumerate(unit_to_table):
            self.direct_penalty += self._direct[u_idx][t_idx]

        family_penalty_total = 0.0
        for _, _, unit_weights in prepared.family_groups:
            counts: dict[int, int] = {}
            for u_idx, member_count in unit_weights:
                t_idx = unit_to_table[u_idx]
                counts[t_idx] = counts.get(t_idx, 0) + member_count

            used = len(counts)
            isolated = sum(1 for c in counts.values() if c == 1) if used > 1 else 0
            fam_pen = (
                0.0
                if used <= 1
                else (used - 1) * self._split_w + isolated * self._iso_w
            )
            self._family_counts.append(counts)
            self._family_used.append(used)
            self._family_isolated.append(isolated)
            self._family_penalties.append(fam_pen)
            family_penalty_total += fam_pen

        self.family_penalty_total = family_penalty_total

    @property
    def total_penalty(self) -> float:
        """Current total soft-preference penalty."""
        return self.direct_penalty + self.family_penalty_total

    def _family_two_table_update(
        self, fam_idx: int, t_a: int, delta_a: int, t_b: int, delta_b: int
    ) -> tuple[float, int, int, float]:
        """Compute updated (delta, used, isolated, new_pen) for two distinct tables."""
        counts = self._family_counts[fam_idx]
        old_a = counts.get(t_a, 0)
        old_b = counts.get(t_b, 0)
        new_a = old_a + delta_a
        new_b = old_b + delta_b

        new_used = (
            self._family_used[fam_idx]
            + ((1 if new_a > 0 else 0) - (1 if old_a > 0 else 0))
            + ((1 if new_b > 0 else 0) - (1 if old_b > 0 else 0))
        )
        # Every family in family_groups has >= 2 members, so isolated is always 0 when used <= 1.
        new_iso_raw = (
            self._family_isolated[fam_idx]
            - (1 if old_a == 1 else 0)
            - (1 if old_b == 1 else 0)
            + (1 if new_a == 1 else 0)
            + (1 if new_b == 1 else 0)
        )
        new_iso = 0 if new_used <= 1 else new_iso_raw
        new_pen = (
            0.0
            if new_used <= 1
            else (new_used - 1) * self._split_w + new_iso * self._iso_w
        )

        return new_pen - self._family_penalties[fam_idx], new_used, new_iso, new_pen

    def _apply_two_table_change(
        self, fam_idx: int, t_a: int, delta_a: int, t_b: int, delta_b: int
    ) -> None:
        if delta_a == 0 and delta_b == 0:
            return
        _, new_used, new_iso, new_pen = self._family_two_table_update(
            fam_idx, t_a, delta_a, t_b, delta_b
        )
        counts = self._family_counts[fam_idx]
        for t_idx, d in ((t_a, delta_a), (t_b, delta_b)):
            if d == 0:
                continue
            updated = counts.get(t_idx, 0) + d
            if updated <= 0:
                counts.pop(t_idx, None)
            else:
                counts[t_idx] = updated

        self.family_penalty_total += new_pen - self._family_penalties[fam_idx]
        self._family_used[fam_idx] = new_used
        self._family_isolated[fam_idx] = new_iso
        self._family_penalties[fam_idx] = new_pen

    def move_delta(self, u_idx: int, old_t: int, new_t: int) -> float:
        """Return exact penalty change for moving ``u_idx`` from ``old_t`` to ``new_t``."""
        direct_row = self._direct[u_idx]
        delta = direct_row[new_t] - direct_row[old_t]
        for fam_idx, cnt in self._unit_families[u_idx]:
            fam_delta, _, _, _ = self._family_two_table_update(
                fam_idx, old_t, -cnt, new_t, cnt
            )
            delta += fam_delta
        return delta

    def apply_move(self, u_idx: int, old_t: int, new_t: int) -> float:
        """Commit a single-unit move and return the updated total penalty."""
        direct_row = self._direct[u_idx]
        self.direct_penalty += direct_row[new_t] - direct_row[old_t]
        for fam_idx, cnt in self._unit_families[u_idx]:
            self._apply_two_table_change(fam_idx, old_t, -cnt, new_t, cnt)
        return self.total_penalty

    def _swap_family_deltas(
        self, u1: int, u2: int
    ) -> list[tuple[int, int, int]]:
        """Aggregate net (fam_idx, delta_at_t1, delta_at_t2) changes for a swap."""
        fw1 = self._unit_families[u1]
        fw2 = self._unit_families[u2]
        if not fw1 and not fw2:
            return []
        if len(fw1) <= 1 and len(fw2) <= 1:
            if not fw1:
                f2, c2 = fw2[0]
                return [(f2, c2, -c2)]
            if not fw2:
                f1, c1 = fw1[0]
                return [(f1, -c1, c1)]
            f1, c1 = fw1[0]
            f2, c2 = fw2[0]
            if f1 == f2:
                diff = c2 - c1
                return [] if diff == 0 else [(f1, diff, -diff)]
            return [(f1, -c1, c1), (f2, c2, -c2)]

        # General multi-family units: aggregate net counts per family.
        deltas: dict[int, list[int]] = {}
        for f, c in fw1:
            entry = deltas.get(f)
            if entry is None:
                deltas[f] = [-c, c]
            else:
                entry[0] -= c
                entry[1] += c
        for f, c in fw2:
            entry = deltas.get(f)
            if entry is None:
                deltas[f] = [c, -c]
            else:
                entry[0] += c
                entry[1] -= c
        return [
            (f, d1, d2) for f, (d1, d2) in deltas.items() if d1 != 0 or d2 != 0
        ]

    def swap_delta(self, u1: int, t1: int, u2: int, t2: int) -> float:
        """Return exact penalty change for swapping ``u1`` (at ``t1``) and ``u2`` (at ``t2``)."""
        d1 = self._direct[u1]
        d2 = self._direct[u2]
        delta = (d1[t2] - d1[t1]) + (d2[t1] - d2[t2])
        for fam_idx, delta_t1, delta_t2 in self._swap_family_deltas(u1, u2):
            fam_delta, _, _, _ = self._family_two_table_update(
                fam_idx, t1, delta_t1, t2, delta_t2
            )
            delta += fam_delta
        return delta

    def apply_swap(self, u1: int, t1: int, u2: int, t2: int) -> float:
        """Commit a two-unit swap and return the updated total penalty."""
        d1 = self._direct[u1]
        d2 = self._direct[u2]
        self.direct_penalty += (d1[t2] - d1[t1]) + (d2[t1] - d2[t2])
        for fam_idx, delta_t1, delta_t2 in self._swap_family_deltas(u1, u2):
            self._apply_two_table_change(fam_idx, t1, delta_t1, t2, delta_t2)
        return self.total_penalty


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
