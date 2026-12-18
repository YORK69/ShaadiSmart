"""Reproducible Phase 5 benchmark harness for the ShaadiSmart seating solver.

Dataset generation assumptions:
1. Venue tables use realistic wedding banquet capacities of 8, 10, or 12 seats,
   provisioned with ~12% spare total capacity over the target guest count.
2. Tables are distributed across four venue areas ("Mandap Front",
   "Courtyard", "Sangeet Lawn", "Quiet Alcove") with realistic accessibility
   features ("wheelchair", "step_free", "quiet") on designated tables.
3. Guests are generated in family/friend groups of 4-10 members and first
   placed into a planted feasible seating partition that respects table
   capacities and guest accessibility requirements (~12% of guests have an
   accessibility need, matched only to tables providing that feature).
4. Must-sit-together pairs/triples (~15% of guests) are sampled exclusively
   among guests sharing the same planted table; must-sit-apart pairs (~8%
   of guest count) are sampled exclusively across different planted tables.
   Every generated dataset is independently verified as feasible via
   ``validate_arrangement`` before benchmarking begins.
5. Each dataset size (50, 150, 300, 500) is solved 3 times using the default
   ``SolverConfig`` parameters (``time_budget_ms=2000.0``, ``max_restarts=25``,
   ``max_local_search_steps=500``, ``max_exact_search_nodes=20000``) with
   controlled solver seeds (101, 202, 303).

Usage:
    python backend/scripts/benchmark_solver.py
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from solver import (  # noqa: E402
    Guest,
    SeatingProblem,
    SolverConfig,
    SolverStatus,
    Table,
    optimize_seating,
    validate_arrangement,
)

DATASET_SIZES: tuple[int, ...] = (50, 150, 300, 500)
DEFAULT_SEEDS: tuple[int, ...] = (101, 202, 303)
AREAS: tuple[str, ...] = (
    "Mandap Front",
    "Courtyard",
    "Sangeet Lawn",
    "Quiet Alcove",
)


@dataclass(frozen=True)
class BenchmarkDataset:
    """Generated synthetic wedding problem with dataset metadata."""

    guest_count: int
    problem: SeatingProblem
    planted_assignments: dict[str, str]
    family_count: int


@dataclass(frozen=True)
class RunRecord:
    """Measured outcome of a single solver run."""

    guest_count: int
    table_count: int
    total_capacity: int
    together_groups: int
    apart_pairs: int
    seed: int
    status: str
    solver_execution_time_ms: float
    wall_time_ms: float
    optimization_score: float
    assigned_guests: int
    validation_passed: bool
    validation_violation_count: int
    warning_count: int
    explanation: str


def _build_tables(guest_count: int, rng: random.Random) -> list[Table]:
    """Create realistic banquet tables with ~12% spare capacity."""
    target_capacity = max(guest_count, int(round(guest_count * 1.12)))
    tables: list[Table] = []
    current_cap = 0
    idx = 0

    while current_cap < target_capacity:
        idx += 1
        capacity = rng.choice((8, 10, 12))
        area = AREAS[(idx - 1) % len(AREAS)]

        features: list[str] = []
        if idx % 4 == 1:
            features = ["wheelchair", "step_free"]
        elif idx % 4 == 2:
            features = ["step_free"]
        elif idx % 4 == 0:
            features = ["quiet", "step_free"]

        tables.append(
            Table(
                id=f"t_{idx}",
                name=f"Table {idx}",
                capacity=capacity,
                accessibility_features=features,
                area=area,
            )
        )
        current_cap += capacity

    return tables


def generate_synthetic_dataset(
    guest_count: int, dataset_seed: int = 2026
) -> BenchmarkDataset:
    """Generate a deterministic, verified-feasible wedding seating dataset."""
    rng = random.Random(dataset_seed + guest_count)
    tables = _build_tables(guest_count, rng)

    # Plant guests across tables up to capacity using realistic family clusters.
    remaining_cap = {t.id: t.capacity for t in tables}
    planted_table_guests: dict[str, list[str]] = {t.id: [] for t in tables}
    planted_assignments: dict[str, str] = {}
    guests: list[Guest] = []

    family_idx = 0
    guest_idx = 0
    table_ids = [t.id for t in tables]
    table_by_id = {t.id: t for t in tables}

    while guest_idx < guest_count:
        family_idx += 1
        family_name = f"Family_{family_idx}"
        group_size = min(rng.randint(4, 10), guest_count - guest_idx)

        # Find tables with room for members of this family.
        for _ in range(group_size):
            guest_idx += 1
            gid = f"g_{guest_idx}"

            # Prefer keeping members on a table where this family already has seats.
            existing_family_tables = [
                tid
                for tid in table_ids
                if remaining_cap[tid] > 0
                and any(
                    guests_item_id in planted_table_guests[tid]
                    for guests_item_id in (
                        g.id for g in guests if g.family_group == family_name
                    )
                )
            ]
            available_tables = [tid for tid in table_ids if remaining_cap[tid] > 0]
            chosen_tid = (
                existing_family_tables[0]
                if existing_family_tables
                else rng.choice(available_tables)
            )
            chosen_table = table_by_id[chosen_tid]

            # Assign accessibility requirement only if the planted table supports it.
            acc_reqs: list[str] = []
            if chosen_table.accessibility_features and rng.random() < 0.25:
                acc_reqs = [rng.choice(list(chosen_table.accessibility_features))]

            pref_area: str | None = None
            if chosen_table.area and rng.random() < 0.45:
                pref_area = chosen_table.area

            pref_table: str | None = None
            if rng.random() < 0.15:
                pref_table = chosen_tid

            guests.append(
                Guest(
                    id=gid,
                    name=f"Guest {guest_idx}",
                    family_group=family_name,
                    accessibility_requirements=acc_reqs,
                    preferred_table_id=pref_table,
                    preferred_area=pref_area,
                )
            )
            remaining_cap[chosen_tid] -= 1
            planted_table_guests[chosen_tid].append(gid)
            planted_assignments[gid] = chosen_tid

    # Build must-sit-together groups (pairs/triples) strictly within planted tables.
    must_sit_together: list[tuple[str, ...]] = []
    used_in_together: set[str] = set()
    target_together_guests = max(2, int(round(guest_count * 0.16)))

    shuffled_tables = list(table_ids)
    rng.shuffle(shuffled_tables)
    for tid in shuffled_tables:
        if len(used_in_together) >= target_together_guests:
            break
        occupants = [
            gid for gid in planted_table_guests[tid] if gid not in used_in_together
        ]
        rng.shuffle(occupants)
        if len(occupants) >= 3 and rng.random() < 0.3:
            group = tuple(occupants[:3])
            must_sit_together.append(group)
            used_in_together.update(group)
        elif len(occupants) >= 2:
            group = tuple(occupants[:2])
            must_sit_together.append(group)
            used_in_together.update(group)

    # Build must-sit-apart pairs strictly across different planted tables.
    must_sit_apart: list[tuple[str, str]] = []
    seen_apart: set[tuple[str, str]] = set()
    target_apart_pairs = max(2, int(round(guest_count * 0.08)))
    all_guest_ids = [g.id for g in guests]

    attempts = 0
    while len(must_sit_apart) < target_apart_pairs and attempts < target_apart_pairs * 20:
        attempts += 1
        g1 = rng.choice(all_guest_ids)
        g2 = rng.choice(all_guest_ids)
        if g1 == g2:
            continue
        if planted_assignments[g1] == planted_assignments[g2]:
            continue
        key = (g1, g2) if g1 < g2 else (g2, g1)
        if key in seen_apart:
            continue
        seen_apart.add(key)
        must_sit_apart.append((g1, g2))

    problem = SeatingProblem(
        guests=guests,
        tables=tables,
        must_sit_together=must_sit_together,
        must_sit_apart=must_sit_apart,
    )

    planted_check = validate_arrangement(problem, planted_assignments)
    if not planted_check.is_valid:
        raise RuntimeError(
            f"Synthetic dataset for {guest_count} guests failed planted feasibility "
            f"check: {planted_check.violations}"
        )

    return BenchmarkDataset(
        guest_count=guest_count,
        problem=problem,
        planted_assignments=planted_assignments,
        family_count=family_idx,
    )


def run_benchmark(
    sizes: tuple[int, ...] = DATASET_SIZES,
    seeds: tuple[int, ...] = DEFAULT_SEEDS,
) -> list[RunRecord]:
    """Run benchmarks across all configured dataset sizes and seeds."""
    records: list[RunRecord] = []

    for size in sizes:
        dataset = generate_synthetic_dataset(size)
        total_capacity = sum(t.capacity for t in dataset.problem.tables)

        for seed in seeds:
            config = SolverConfig(seed=seed)
            wall_start = time.perf_counter()
            result = optimize_seating(dataset.problem, config)
            wall_ms = round((time.perf_counter() - wall_start) * 1000.0, 3)

            if result.status == SolverStatus.SUCCESS:
                report = validate_arrangement(dataset.problem, result.assignments)
                validation_passed = report.is_valid
                violation_count = len(report.violations)
            else:
                validation_passed = False
                violation_count = len(result.hard_constraint_violations)

            records.append(
                RunRecord(
                    guest_count=size,
                    table_count=len(dataset.problem.tables),
                    total_capacity=total_capacity,
                    together_groups=len(dataset.problem.must_sit_together),
                    apart_pairs=len(dataset.problem.must_sit_apart),
                    seed=seed,
                    status=result.status.value,
                    solver_execution_time_ms=result.execution_time_ms,
                    wall_time_ms=wall_ms,
                    optimization_score=result.optimization_score,
                    assigned_guests=len(result.assignments),
                    validation_passed=validation_passed,
                    validation_violation_count=violation_count,
                    warning_count=len(result.warnings),
                    explanation=result.explanation,
                )
            )

    return records


def print_report(records: list[RunRecord]) -> None:
    """Print detailed per-run records and a summary table."""
    default_cfg = SolverConfig()
    print("ShaadiSmart Phase 5 Solver Benchmark")
    print("=" * 96)
    print(
        f"Default SolverConfig: time_budget_ms={default_cfg.time_budget_ms}, "
        f"max_restarts={default_cfg.max_restarts}, "
        f"max_local_search_steps={default_cfg.max_local_search_steps}, "
        f"max_exact_search_nodes={default_cfg.max_exact_search_nodes}"
    )
    print()

    print("Individual Runs:")
    header = (
        f"{'Guests':>6}  {'Tables':>6}  {'Cap':>5}  {'Tog':>4}  {'Apt':>4}  "
        f"{'Seed':>4}  {'Status':<10}  {'Solver(ms)':>10}  {'Wall(ms)':>9}  "
        f"{'Score':>6}  {'Assigned':>8}  {'Valid':>5}"
    )
    print(header)
    print("-" * len(header))
    for r in records:
        print(
            f"{r.guest_count:>6}  {r.table_count:>6}  {r.total_capacity:>5}  "
            f"{r.together_groups:>4}  {r.apart_pairs:>4}  {r.seed:>4}  "
            f"{r.status:<10}  {r.solver_execution_time_ms:>10.3f}  "
            f"{r.wall_time_ms:>9.3f}  {r.optimization_score:>6.2f}  "
            f"{r.assigned_guests:>8}  {str(r.validation_passed):>5}"
        )

    print()
    print("Summary By Dataset Size:")
    sum_header = (
        f"{'Guests':>6}  {'Runs':>4}  {'Success':>7}  {'Valid':>5}  "
        f"{'Avg Solver(ms)':>14}  {'Min(ms)':>9}  {'Max(ms)':>9}  {'Avg Score':>9}"
    )
    print(sum_header)
    print("-" * len(sum_header))

    sizes_seen = sorted({r.guest_count for r in records})
    for size in sizes_seen:
        group = [r for r in records if r.guest_count == size]
        times = [r.solver_execution_time_ms for r in group]
        scores = [r.optimization_score for r in group if r.status == "success"]
        success_count = sum(1 for r in group if r.status == "success")
        valid_count = sum(1 for r in group if r.validation_passed)
        avg_score = statistics.mean(scores) if scores else 0.0
        print(
            f"{size:>6}  {len(group):>4}  {success_count:>7}  {valid_count:>5}  "
            f"{statistics.mean(times):>14.3f}  {min(times):>9.3f}  "
            f"{max(times):>9.3f}  {avg_score:>9.2f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run ShaadiSmart Phase 5 seating solver benchmarks."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output benchmark records as JSON instead of formatted tables.",
    )
    args = parser.parse_args()

    records = run_benchmark()
    if args.json:
        print(json.dumps([asdict(r) for r in records], indent=2))
    else:
        print_report(records)


if __name__ == "__main__":
    main()
