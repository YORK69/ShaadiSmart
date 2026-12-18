import { useMemo, useState } from "react";
import {
  AlertCircle,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
  Users,
  UserX,
} from "lucide-react";
import { EditorialPhoto } from "../components/EditorialPhoto";
import { RoyalDivider } from "../components/Ornament";
import { WEDDING_IMAGERY } from "../constants/imagery";
import type {
  AppSection,
  BackendConnectionState,
  Guest,
  SolverConfig,
  Table,
} from "../types/seating";

interface SeatingPlannerViewProps {
  guests: Guest[];
  tables: Table[];
  mustSitTogether: string[][];
  mustSitApart: string[][];
  config: SolverConfig;
  connection: BackendConnectionState;
  isSolving: boolean;
  solveError: string | null;
  onAddTogetherGroup: (guestIds: string[]) => void;
  onRemoveTogetherGroup: (index: number) => void;
  onAddApartPair: (pair: [string, string]) => void;
  onRemoveApartPair: (index: number) => void;
  onUpdateConfig: (config: SolverConfig) => void;
  onGenerateSeating: () => void;
  onNavigate: (section: AppSection) => void;
}

export function SeatingPlannerView({
  guests,
  tables,
  mustSitTogether,
  mustSitApart,
  config,
  connection,
  isSolving,
  solveError,
  onAddTogetherGroup,
  onRemoveTogetherGroup,
  onAddApartPair,
  onRemoveApartPair,
  onUpdateConfig,
  onGenerateSeating,
  onNavigate,
}: SeatingPlannerViewProps) {
  const [selectedTogether, setSelectedTogether] = useState<string[]>([]);
  const [togetherError, setTogetherError] = useState<string | null>(null);

  const [apartA, setApartA] = useState("");
  const [apartB, setApartB] = useState("");
  const [apartError, setApartError] = useState<string | null>(null);

  const [showAdvanced, setShowAdvanced] = useState(false);

  const guestNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const g of guests) map.set(g.id, g.name);
    return map;
  }, [guests]);

  const totalCapacity = tables.reduce((sum, t) => sum + t.capacity, 0);
  const accessibilityGuestsCount = guests.filter(
    (g) => g.accessibility_requirements.length > 0
  ).length;

  const canAttemptSolve = guests.length > 0 && tables.length > 0 && !isSolving;

  const toggleTogetherGuest = (guestId: string) => {
    setTogetherError(null);
    setSelectedTogether((prev) =>
      prev.includes(guestId)
        ? prev.filter((id) => id !== guestId)
        : [...prev, guestId]
    );
  };

  const handleAddTogether = () => {
    setTogetherError(null);
    if (selectedTogether.length < 2) {
      setTogetherError("Select at least 2 guests to keep together.");
      return;
    }
    onAddTogetherGroup(selectedTogether);
    setSelectedTogether([]);
  };

  const handleAddApart = () => {
    setApartError(null);
    if (!apartA || !apartB) {
      setApartError("Choose two guests to keep apart.");
      return;
    }
    if (apartA === apartB) {
      setApartError("Please select two different guests.");
      return;
    }
    const alreadyExists = mustSitApart.some(
      ([x, y]) => (x === apartA && y === apartB) || (x === apartB && y === apartA)
    );
    if (alreadyExists) {
      setApartError("These two guests are already marked to sit apart.");
      return;
    }
    onAddApartPair([apartA, apartB]);
    setApartA("");
    setApartB("");
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-6 border-b border-[#E3D6C2] pb-5">
        <div className="flex items-center gap-5">
          <div className="hidden sm:block w-28 shrink-0">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.mandapCanopy}
              aspectClassName="aspect-[4/3]"
            />
          </div>
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Step 03 · Seating Wishes &amp; Rules
            </p>
            <h1 className="font-display text-2xl font-semibold text-[#6B1F32] sm:text-3xl">
              Seating Planner
            </h1>
            <p className="mt-1 text-sm text-[#68605A]">
              Define who must sit together or apart, balance family priorities, and generate your seating chart.
            </p>
          </div>
        </div>
      </div>

      {(guests.length === 0 || tables.length === 0) && (
        <div className="royal-surface rounded-sm p-5 flex flex-wrap items-center justify-between gap-4 border-l-2 border-l-[#6B1F32]">
          <div>
            <p className="text-sm font-semibold text-[#6B1F32]">
              {guests.length === 0
                ? "Add guests before generating seating"
                : "Add tables before generating seating"}
            </p>
            <p className="text-xs text-[#68605A]">
              Both guests and venue tables are required to build a seating plan.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate(guests.length === 0 ? "guests" : "tables")}
            className="rounded-sm border border-[#6B1F32] px-4 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] cursor-pointer"
          >
            {guests.length === 0 ? "Go to Guests" : "Go to Tables"}
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
        {/* Keep guests together */}
        <section className="space-y-4">
          <div className="border-b border-[#E3D6C2] pb-2.5">
            <h2 className="font-display text-xl font-semibold text-[#6B1F32] flex items-center gap-2">
              <Users className="h-4 w-4 text-[#B08A50]" />
              <span>Keep these guests together</span>
            </h2>
            <p className="mt-0.5 text-xs text-[#68605A]">
              Select 2 or more guests who must always share the same table (couples, elders with companions).
            </p>
          </div>

          {togetherError && (
            <div
              role="alert"
              className="border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 px-3 py-2 text-xs text-[#6B1F32]"
            >
              {togetherError}
            </div>
          )}

          {guests.length < 2 ? (
            <p className="text-sm text-[#68605A]">
              Add at least 2 guests to create a together group.
            </p>
          ) : (
            <>
              <div className="max-h-52 overflow-y-auto rounded-sm border border-[#E3D6C2] bg-[#FFFDF9] p-2.5 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {guests.map((guest) => {
                  const checked = selectedTogether.includes(guest.id);
                  return (
                    <label
                      key={guest.id}
                      className={`flex items-center gap-2 rounded-sm px-2 py-1.5 text-sm cursor-pointer transition-colors ${
                        checked
                          ? "bg-[#6B1F32]/10 text-[#6B1F32] font-medium"
                          : "hover:bg-[#F8F4EC]"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleTogetherGuest(guest.id)}
                      />
                      <span className="truncate">{guest.name}</span>
                    </label>
                  );
                })}
              </div>

              <button
                type="button"
                onClick={handleAddTogether}
                className="inline-flex items-center gap-1.5 rounded-sm border border-[#6B1F32] px-3.5 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] transition-colors cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add Together Group ({selectedTogether.length} selected)</span>
              </button>
            </>
          )}

          {mustSitTogether.length > 0 && (
            <ul className="divide-y divide-[#E3D6C2] border-t border-b border-[#E3D6C2]">
              {mustSitTogether.map((group, idx) => (
                <li
                  key={`${group.join("-")}-${idx}`}
                  className="flex items-center justify-between gap-2 py-2.5 text-sm"
                >
                  <span>
                    {group
                      .map((id) => guestNameById.get(id) ?? id)
                      .join(" + ")}
                  </span>
                  <button
                    type="button"
                    onClick={() => onRemoveTogetherGroup(idx)}
                    aria-label="Remove together group"
                    className="rounded-sm p-1 text-[#68605A] hover:text-[#6B1F32] cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Keep guests apart */}
        <section className="space-y-4">
          <div className="border-b border-[#E3D6C2] pb-2.5">
            <h2 className="font-display text-xl font-semibold text-[#6B1F32] flex items-center gap-2">
              <UserX className="h-4 w-4 text-[#B08A50]" />
              <span>Keep these guests apart</span>
            </h2>
            <p className="mt-0.5 text-xs text-[#68605A]">
              Choose pairs of guests who should never be seated at the same table.
            </p>
          </div>

          {apartError && (
            <div
              role="alert"
              className="border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 px-3 py-2 text-xs text-[#6B1F32]"
            >
              {apartError}
            </div>
          )}

          {guests.length < 2 ? (
            <p className="text-sm text-[#68605A]">
              Add at least 2 guests to create a keep-apart pair.
            </p>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="apart-a"
                    className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
                  >
                    First Guest
                  </label>
                  <select
                    id="apart-a"
                    value={apartA}
                    onChange={(e) => {
                      setApartError(null);
                      setApartA(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-2 text-sm focus:border-[#6B1F32] focus:outline-none"
                  >
                    <option value="">Select guest…</option>
                    {guests.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="apart-b"
                    className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
                  >
                    Second Guest
                  </label>
                  <select
                    id="apart-b"
                    value={apartB}
                    onChange={(e) => {
                      setApartError(null);
                      setApartB(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-2 text-sm focus:border-[#6B1F32] focus:outline-none"
                  >
                    <option value="">Select guest…</option>
                    {guests.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="button"
                onClick={handleAddApart}
                className="inline-flex items-center gap-1.5 rounded-sm border border-[#6B1F32] px-3.5 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] transition-colors cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add Keep-Apart Pair</span>
              </button>
            </>
          )}

          {mustSitApart.length > 0 && (
            <ul className="divide-y divide-[#E3D6C2] border-t border-b border-[#E3D6C2]">
              {mustSitApart.map((pair, idx) => (
                <li
                  key={`${pair.join("-")}-${idx}`}
                  className="flex items-center justify-between gap-2 py-2.5 text-sm"
                >
                  <span>
                    {guestNameById.get(pair[0]) ?? pair[0]}{" "}
                    <span className="text-xs font-semibold text-[#6B1F32]">
                      apart from
                    </span>{" "}
                    {guestNameById.get(pair[1]) ?? pair[1]}
                  </span>
                  <button
                    type="button"
                    onClick={() => onRemoveApartPair(idx)}
                    aria-label="Remove apart pair"
                    className="rounded-sm p-1 text-[#68605A] hover:text-[#6B1F32] cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <RoyalDivider />

      {/* Soft preferences */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="font-display text-xl font-semibold text-[#6B1F32]">
              Soft Preference Priorities
            </h2>
            <p className="text-xs text-[#68605A]">
              Guide how strongly the optimizer favors keeping families together and honoring table or area wishes. Hard rules are always enforced.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowAdvanced((v) => !v)}
            className="text-xs font-semibold text-[#6B1F32] hover:underline cursor-pointer"
          >
            {showAdvanced ? "Hide Solver Limits" : "Solver Time & Search Limits"}
          </button>
        </div>

        <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Keep Families Together</span>
              <span className="text-[#6B1F32] font-semibold">
                Weight {config.family_split_penalty}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={10}
              step={0.5}
              value={config.family_split_penalty}
              onChange={(e) =>
                onUpdateConfig({
                  ...config,
                  family_split_penalty: Number(e.target.value),
                })
              }
              className="mt-2 w-full accent-[#6B1F32]"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Preferred Table Match</span>
              <span className="text-[#6B1F32] font-semibold">
                Weight {config.preferred_table_penalty}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={10}
              step={0.5}
              value={config.preferred_table_penalty}
              onChange={(e) =>
                onUpdateConfig({
                  ...config,
                  preferred_table_penalty: Number(e.target.value),
                })
              }
              className="mt-2 w-full accent-[#6B1F32]"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs font-medium">
              <span>Preferred Area Match</span>
              <span className="text-[#6B1F32] font-semibold">
                Weight {config.preferred_area_penalty}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={10}
              step={0.5}
              value={config.preferred_area_penalty}
              onChange={(e) =>
                onUpdateConfig({
                  ...config,
                  preferred_area_penalty: Number(e.target.value),
                })
              }
              className="mt-2 w-full accent-[#6B1F32]"
            />
          </div>
        </div>

        {showAdvanced && (
          <div className="grid grid-cols-1 gap-4 border-t border-[#E3D6C2] pt-4 sm:grid-cols-3">
            <div>
              <label
                htmlFor="cfg-time-budget"
                className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#34302D]"
              >
                Time Budget (ms)
              </label>
              <input
                id="cfg-time-budget"
                type="number"
                min={50}
                max={30000}
                step={100}
                value={config.time_budget_ms}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  if (Number.isFinite(val) && val > 0) {
                    onUpdateConfig({ ...config, time_budget_ms: val });
                  }
                }}
                className="mt-1 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="cfg-restarts"
                className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#34302D]"
              >
                Optimization Restarts
              </label>
              <input
                id="cfg-restarts"
                type="number"
                min={1}
                max={200}
                value={config.max_restarts}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  if (Number.isInteger(val) && val >= 1) {
                    onUpdateConfig({ ...config, max_restarts: val });
                  }
                }}
                className="mt-1 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="cfg-nodes"
                className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[#34302D]"
              >
                Exact Search Node Limit
              </label>
              <input
                id="cfg-nodes"
                type="number"
                min={0}
                max={100000}
                step={500}
                value={config.max_exact_search_nodes}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  if (Number.isInteger(val) && val >= 0) {
                    onUpdateConfig({ ...config, max_exact_search_nodes: val });
                  }
                }}
                className="mt-1 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-sm"
              />
            </div>
          </div>
        )}
      </section>

      {/* Review & Generate */}
      <section className="royal-stationery rounded-sm p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Ready to Compose
            </p>
            <h2 className="font-display text-2xl font-semibold text-[#6B1F32]">
              Review &amp; Generate Seating
            </h2>
            <p className="mt-0.5 text-sm text-[#68605A]">
              {guests.length} guest(s) · {totalCapacity} seat(s) across{" "}
              {tables.length} table(s) · {mustSitTogether.length} together group(s) ·{" "}
              {mustSitApart.length} apart pair(s) · {accessibilityGuestsCount} guest(s) with accessibility needs.
            </p>
          </div>

          <button
            type="button"
            onClick={onGenerateSeating}
            disabled={!canAttemptSolve}
            className="inline-flex items-center gap-2 rounded-sm bg-[#6B1F32] px-6 py-3 text-sm font-semibold text-[#F8F4EC] hover:bg-[#541726] disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
          >
            {isSolving ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Generating Seating…</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-[#D9C39E]" />
                <span>Generate Seating</span>
              </>
            )}
          </button>
        </div>

        {connection.status === "unavailable" && (
          <p className="text-xs text-[#6B1F32]">
            Note: The backend health check failed. Ensure the FastAPI server is running before clicking Generate Seating.
          </p>
        )}

        {solveError && (
          <div
            role="alert"
            className="flex items-start gap-2.5 border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 p-3.5 text-sm text-[#6B1F32]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{solveError}</span>
          </div>
        )}
      </section>
    </div>
  );
}
