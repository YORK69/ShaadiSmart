import { useMemo } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Loader2,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
  XCircle,
} from "lucide-react";
import { EditorialPhoto } from "../components/EditorialPhoto";
import { RoyalDivider } from "../components/Ornament";
import { TableDiagram } from "../components/TableDiagram";
import { WEDDING_IMAGERY } from "../constants/imagery";
import type {
  AppSection,
  Guest,
  SolveResponse,
  Table,
  ValidateResponse,
} from "../types/seating";

interface FinalArrangementViewProps {
  guests: Guest[];
  tables: Table[];
  latestResult: SolveResponse | null;
  manualAssignments: Record<string, string> | null;
  latestValidation: ValidateResponse | null;
  isValidating: boolean;
  validateError: string | null;
  onManualMoveGuest: (guestId: string, tableId: string) => void;
  onResetManualEdits: () => void;
  onRevalidate: () => void;
  onExportJson: () => void;
  onNavigate: (section: AppSection) => void;
}

export function FinalArrangementView({
  guests,
  tables,
  latestResult,
  manualAssignments,
  latestValidation,
  isValidating,
  validateError,
  onManualMoveGuest,
  onResetManualEdits,
  onRevalidate,
  onExportJson,
  onNavigate,
}: FinalArrangementViewProps) {
  const guestById = useMemo(() => {
    const map = new Map<string, Guest>();
    for (const g of guests) map.set(g.id, g);
    return map;
  }, [guests]);

  const activeAssignments = useMemo(() => {
    if (manualAssignments) return manualAssignments;
    if (latestResult?.status === "success") return latestResult.assignments;
    return null;
  }, [manualAssignments, latestResult]);

  const guestsByTable = useMemo(() => {
    const grouped = new Map<string, Guest[]>();
    for (const t of tables) grouped.set(t.id, []);
    if (!activeAssignments) return grouped;

    for (const guest of guests) {
      const tid = activeAssignments[guest.id];
      if (tid && grouped.has(tid)) {
        grouped.get(tid)!.push(guest);
      }
    }
    return grouped;
  }, [tables, guests, activeAssignments]);

  if (!latestResult) {
    return (
      <div className="royal-stationery rounded-sm p-8 sm:p-10">
        <div className="grid grid-cols-1 items-center gap-8 md:grid-cols-12">
          <div className="md:col-span-7 space-y-3">
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Step 04 · Final Arrangement
            </p>
            <h1 className="font-display text-3xl font-semibold text-[#6B1F32]">
              No Seating Plan Generated Yet
            </h1>
            <p className="text-sm leading-relaxed text-[#68605A]">
              Once you add your guests and venue tables, open the Seating Planner and click{" "}
              <strong>Generate Seating</strong> to receive a verified table arrangement from the backend solver.
            </p>
            <div className="pt-2">
              <button
                type="button"
                onClick={() => onNavigate("planner")}
                className="inline-flex items-center gap-2 rounded-sm bg-[#6B1F32] px-5 py-2.5 text-sm font-semibold text-[#F8F4EC] hover:bg-[#541726] cursor-pointer"
              >
                <SlidersHorizontal className="h-4 w-4" />
                <span>Open Seating Planner</span>
              </button>
            </div>
          </div>

          <div className="md:col-span-5">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.receptionTable}
              aspectClassName="aspect-[16/10]"
              showCaption
            />
          </div>
        </div>
      </div>
    );
  }

  const isSuccess = latestResult.status === "success";
  const hasManualEdits = manualAssignments !== null;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#E3D6C2] pb-5">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
            Step 04 · Review &amp; Export
          </p>
          <h1 className="font-display text-2xl font-semibold text-[#6B1F32] sm:text-3xl">
            Final Seating Arrangement
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {activeAssignments && (
            <button
              type="button"
              onClick={onRevalidate}
              disabled={isValidating}
              className="inline-flex items-center gap-2 rounded-sm border border-[#6B1F32] bg-[#FFFDF9] px-4 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] disabled:opacity-50 transition-colors cursor-pointer"
            >
              {isValidating ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>Validating…</span>
                </>
              ) : (
                <>
                  <ShieldCheck className="h-3.5 w-3.5" />
                  <span>Validate Arrangement</span>
                </>
              )}
            </button>
          )}

          <button
            type="button"
            onClick={onExportJson}
            className="inline-flex items-center gap-2 rounded-sm bg-[#6B1F32] px-4 py-2 text-xs font-semibold text-[#F8F4EC] hover:bg-[#541726] transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export JSON</span>
          </button>
        </div>
      </div>

      {/* Editorial Solve Result Summary */}
      <section className="royal-stationery rounded-sm p-6 space-y-5">
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-4">
            <div className="flex items-start gap-3">
              {isSuccess ? (
                <CheckCircle2 className="mt-1 h-5 w-5 shrink-0 text-emerald-700" />
              ) : latestResult.status ===
                "no_solution_found_within_search_budget" ? (
                <AlertTriangle className="mt-1 h-5 w-5 shrink-0 text-[#B08A50]" />
              ) : (
                <XCircle className="mt-1 h-5 w-5 shrink-0 text-[#6B1F32]" />
              )}

              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-2xl font-semibold text-[#34302D]">
                    {latestResult.status === "success"
                      ? "Verified Seating Arrangement"
                      : latestResult.status === "infeasible"
                        ? "No Valid Arrangement Possible"
                        : latestResult.status === "invalid_input"
                          ? "Invalid Problem Input"
                          : "Search Budget Reached Without a Solution"}
                  </h2>
                  <span className="rounded-sm border border-[#B08A50]/50 bg-[#F8F4EC] px-2 py-0.5 text-[11px] font-mono text-[#34302D]">
                    {latestResult.status}
                  </span>
                </div>
                <p className="mt-1 text-sm text-[#68605A]">
                  {latestResult.explanation}
                </p>
              </div>
            </div>

            <dl className="flex flex-wrap gap-8 border-t border-[#E3D6C2] pt-4">
              {isSuccess && (
                <div>
                  <dt className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#68605A]">
                    Optimization Score
                  </dt>
                  <dd className="mt-0.5 font-display text-2xl font-semibold text-[#6B1F32]">
                    {latestResult.optimization_score}
                    <span className="text-sm font-normal text-[#68605A]">
                      /100
                    </span>
                  </dd>
                </div>
              )}

              <div>
                <dt className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#68605A]">
                  Execution Time
                </dt>
                <dd className="mt-0.5 font-display text-2xl font-semibold text-[#34302D]">
                  {latestResult.execution_time_ms}
                  <span className="ml-1 text-sm font-normal text-[#68605A]">
                    ms
                  </span>
                </dd>
              </div>

              {isSuccess && latestResult.soft_preference_summary && (
                <>
                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#68605A]">
                      Families Together
                    </dt>
                    <dd className="mt-0.5 font-display text-2xl font-semibold text-[#34302D]">
                      {
                        latestResult.soft_preference_summary
                          .family_groups_kept_together
                      }
                      <span className="text-sm font-normal text-[#68605A]">
                        /
                        {
                          latestResult.soft_preference_summary
                            .total_family_groups
                        }
                      </span>
                    </dd>
                  </div>

                  <div>
                    <dt className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#68605A]">
                      Area Matches
                    </dt>
                    <dd className="mt-0.5 font-display text-2xl font-semibold text-[#34302D]">
                      {
                        latestResult.soft_preference_summary
                          .preferred_area_satisfied
                      }
                      <span className="text-sm font-normal text-[#68605A]">
                        /
                        {
                          latestResult.soft_preference_summary
                            .preferred_area_total
                        }
                      </span>
                    </dd>
                  </div>
                </>
              )}
            </dl>
          </div>

          <div className="lg:col-span-4">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.receptionTable}
              aspectClassName="aspect-[16/10]"
              showCaption
            />
          </div>
        </div>

        {latestResult.warnings.length > 0 && (
          <div className="border-l-2 border-[#B08A50] bg-[#F8F4EC] px-4 py-3 text-sm">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#34302D]">
              Advisory Warnings
            </p>
            <ul className="mt-1 list-disc pl-5 text-xs text-[#68605A] space-y-1">
              {latestResult.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {latestResult.hard_constraint_violations.length > 0 && (
          <div className="border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 px-4 py-3 text-sm text-[#6B1F32]">
            <p className="text-xs font-semibold uppercase tracking-wider">
              Hard-Constraint Violations
            </p>
            <ul className="mt-1 list-disc pl-5 text-xs space-y-1">
              {latestResult.hard_constraint_violations.map((v, i) => (
                <li key={i}>
                  <strong>{v.constraint_type}:</strong> {v.message}
                </li>
              ))}
            </ul>
          </div>
        )}

        {!isSuccess && (
          <div className="flex flex-wrap gap-3 pt-1">
            <button
              type="button"
              onClick={() => onNavigate("planner")}
              className="rounded-sm border border-[#6B1F32] px-4 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] cursor-pointer"
            >
              Adjust Rules in Seating Planner
            </button>
            <button
              type="button"
              onClick={() => onNavigate("tables")}
              className="rounded-sm border border-[#DFD2BC] px-4 py-2 text-xs font-semibold text-[#34302D] hover:bg-[#F8F4EC] cursor-pointer"
            >
              Adjust Table Capacities
            </button>
          </div>
        )}
      </section>

      {hasManualEdits && (
        <div className="royal-surface rounded-sm border-l-2 border-l-[#B08A50] px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div>
            <strong className="text-[#6B1F32]">
              Manual seat adjustment active:
            </strong>{" "}
            <span className="text-[#68605A]">
              This arrangement has been edited locally. Click{" "}
              <strong>Validate Arrangement</strong> to verify all hard constraints with the backend.
            </span>
          </div>
          <button
            type="button"
            onClick={onResetManualEdits}
            className="inline-flex items-center gap-1.5 rounded-sm border border-[#DFD2BC] bg-[#FFFDF9] px-3 py-1.5 text-xs font-semibold text-[#34302D] hover:bg-[#F8F4EC] cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Revert to Solved Plan</span>
          </button>
        </div>
      )}

      {validateError && (
        <div
          role="alert"
          className="border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 p-4 text-sm text-[#6B1F32]"
        >
          {validateError}
        </div>
      )}

      {latestValidation && (
        <section
          className={`rounded-sm border px-4 py-3.5 text-sm ${
            latestValidation.is_valid
              ? "border-emerald-700/35 bg-emerald-50/70 text-emerald-950"
              : "border-[#6B1F32]/40 bg-[#6B1F32]/5 text-[#6B1F32]"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold">
              <ShieldCheck className="h-4 w-4" />
              <span>
                Independent Backend Validation:{" "}
                {latestValidation.is_valid ? "Valid" : "Invalid"} (
                {latestValidation.status})
              </span>
            </div>
            <span className="text-xs opacity-80">
              Verified in {latestValidation.execution_time_ms} ms
            </span>
          </div>
          <p className="mt-1 text-xs">{latestValidation.explanation}</p>
          {latestValidation.violations.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs space-y-1">
              {latestValidation.violations.map((v, idx) => (
                <li key={idx}>
                  <strong>{v.constraint_type}:</strong> {v.message}
                </li>
              ))}
            </ul>
          )}
          {latestValidation.errors.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs space-y-1">
              {latestValidation.errors.map((err, idx) => (
                <li key={idx}>{err}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      {activeAssignments && (
        <>
          <RoyalDivider />
          <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
            {tables.map((table) => {
              const seated = guestsByTable.get(table.id) ?? [];
              const occupancyPct = Math.min(
                100,
                Math.round((seated.length / Math.max(table.capacity, 1)) * 100)
              );
              const overCapacity = seated.length > table.capacity;

              return (
                <div
                  key={table.id}
                  className="royal-surface rounded-sm p-5 flex flex-col gap-4"
                >
                  <div className="flex items-start justify-between gap-3 border-b border-[#E3D6C2] pb-3">
                    <div>
                      <h3 className="font-display text-xl font-semibold text-[#6B1F32]">
                        {table.name}
                      </h3>
                      <p className="text-xs text-[#68605A]">
                        {table.area ? `${table.area} · ` : ""}
                        {seated.length} of {table.capacity} seats occupied
                      </p>
                    </div>
                    <span
                      className={`rounded-sm px-2 py-0.5 text-xs font-semibold ${
                        overCapacity
                          ? "bg-[#6B1F32] text-[#F8F4EC]"
                          : "bg-[#F8F4EC] border border-[#B08A50]/40 text-[#34302D]"
                      }`}
                    >
                      {seated.length}/{table.capacity}
                    </span>
                  </div>

                  <div className="h-1 w-full overflow-hidden bg-[#E3D6C2]">
                    <div
                      className={`h-full transition-all ${
                        overCapacity ? "bg-red-700" : "bg-[#6B1F32]"
                      }`}
                      style={{ width: `${occupancyPct}%` }}
                    />
                  </div>

                  <TableDiagram table={table} seatedGuests={seated} />

                  {table.accessibility_features.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {table.accessibility_features.map((feat) => (
                        <span
                          key={feat}
                          className="rounded-sm border border-[#B08A50]/45 bg-[#FFFDF9] px-2 py-0.5 text-[11px] text-[#34302D]"
                        >
                          {feat}
                        </span>
                      ))}
                    </div>
                  )}

                  {seated.length === 0 ? (
                    <p className="border-t border-dashed border-[#E3D6C2] pt-3 text-center text-xs text-[#68605A]">
                      No guests assigned to this table.
                    </p>
                  ) : (
                    <ul className="divide-y divide-[#E3D6C2] border-t border-[#E3D6C2]">
                      {seated.map((guest) => {
                        const original = guestById.get(guest.id);
                        return (
                          <li
                            key={guest.id}
                            className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                          >
                            <div>
                              <span className="font-medium text-[#34302D]">
                                {guest.name}
                              </span>
                              {original?.family_group && (
                                <span className="ml-2 text-xs text-[#68605A]">
                                  {original.family_group}
                                </span>
                              )}
                              {original &&
                                original.accessibility_requirements.length >
                                  0 && (
                                  <span className="ml-2 rounded-sm bg-[#D8B9B3]/35 px-1.5 py-0.5 text-[11px] text-[#6B1F32]">
                                    {original.accessibility_requirements.join(
                                      ", "
                                    )}
                                  </span>
                                )}
                            </div>

                            <select
                              aria-label={`Assign ${guest.name} to table`}
                              value={activeAssignments[guest.id] ?? table.id}
                              onChange={(e) =>
                                onManualMoveGuest(guest.id, e.target.value)
                              }
                              className="rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2 py-1 text-xs text-[#34302D] focus:border-[#6B1F32] focus:outline-none"
                            >
                              {tables.map((optTable) => (
                                <option key={optTable.id} value={optTable.id}>
                                  {optTable.name}
                                </option>
                              ))}
                            </select>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </div>
              );
            })}
          </section>
        </>
      )}
    </div>
  );
}
