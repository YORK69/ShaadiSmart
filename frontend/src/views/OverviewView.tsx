import { useRef, useState } from "react";
import {
  ArrowRight,
  Download,
  FileUp,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { EditorialPhoto } from "../components/EditorialPhoto";
import { RoyalDivider } from "../components/Ornament";
import { WEDDING_IMAGERY } from "../constants/imagery";
import type { AppSection, WorkspaceState } from "../types/seating";

interface OverviewViewProps {
  workspace: WorkspaceState;
  onNavigate: (section: AppSection) => void;
  onLoadSample: () => void;
  onClearWorkspace: () => void;
  onImportJson: (text: string) => void;
  onExportJson: () => void;
}

export function OverviewView({
  workspace,
  onNavigate,
  onLoadSample,
  onClearWorkspace,
  onImportJson,
  onExportJson,
}: OverviewViewProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [importSuccess, setImportSuccess] = useState<string | null>(null);

  const guestCount = workspace.guests.length;
  const tableCount = workspace.tables.length;
  const totalCapacity = workspace.tables.reduce((sum, t) => sum + t.capacity, 0);
  const constraintCount =
    workspace.must_sit_together.length + workspace.must_sit_apart.length;
  const familyGroups = new Set(
    workspace.guests.map((g) => g.family_group).filter(Boolean)
  ).size;

  const latestResult = workspace.latestResult;
  const hasSolvedSuccess = latestResult?.status === "success";

  let nextStepTitle = "Begin Your Wedding Seating Plan";
  let nextStepDesc =
    "Curate your guest list with family ties and accessibility notes, arrange your venue tables, and let the ShaadiSmart solver craft a harmonious seating plan.";
  let nextStepLabel = "Add Your First Guests";
  let nextSection: AppSection = "guests";

  if (guestCount > 0 && tableCount === 0) {
    nextStepTitle = "Prepare Your Reception Tables";
    nextStepDesc =
      "Your guest list is underway. Next, configure the tables in your mandap hall or reception lawn with seat counts and accessibility features.";
    nextStepLabel = "Configure Tables";
    nextSection = "tables";
  } else if (guestCount > 0 && tableCount > 0 && !hasSolvedSuccess) {
    nextStepTitle = "Review Wishes & Generate Seating";
    nextStepDesc =
      "Confirm who must sit together or apart, set family grouping priorities, and run the solver for a verified table arrangement.";
    nextStepLabel = "Open Seating Planner";
    nextSection = "planner";
  } else if (hasSolvedSuccess) {
    nextStepTitle = "Your Seating Arrangement Is Ready";
    nextStepDesc =
      "Inspect each table diagram, verify any last-minute manual seat adjustments with the backend, and export your final plan.";
    nextStepLabel = "View Final Arrangement";
    nextSection = "arrangement";
  }

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setImportError(null);
    setImportSuccess(null);
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      onImportJson(text);
      setImportSuccess(`Imported "${file.name}" successfully.`);
    } catch (err) {
      setImportError(
        err instanceof Error ? err.message : "Failed to import JSON file."
      );
    } finally {
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-9">
      {/* Editorial Hero Split */}
      <section className="royal-stationery rounded-sm p-6 sm:p-8 lg:p-10">
        <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-7">
            <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-[#B08A50]">
              Royal Wedding Seating Atelier
            </p>
            <h1 className="font-display text-3xl font-semibold leading-tight text-[#6B1F32] sm:text-[34px]">
              {nextStepTitle}
            </h1>
            <p className="max-w-xl text-sm leading-relaxed text-[#68605A]">
              {nextStepDesc}
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <button
                type="button"
                onClick={() => onNavigate(nextSection)}
                className="inline-flex items-center gap-2 rounded-sm bg-[#6B1F32] px-5 py-2.5 text-sm font-semibold text-[#F8F4EC] hover:bg-[#541726] transition-colors cursor-pointer"
              >
                <span>{nextStepLabel}</span>
                <ArrowRight className="h-4 w-4" />
              </button>

              {guestCount === 0 && (
                <button
                  type="button"
                  onClick={onLoadSample}
                  className="inline-flex items-center gap-1.5 text-sm font-medium text-[#6B1F32] underline decoration-[#B08A50] underline-offset-4 hover:text-[#541726] cursor-pointer"
                >
                  <Sparkles className="h-3.5 w-3.5 text-[#B08A50]" />
                  <span>Explore with a Sample Wedding</span>
                </button>
              )}
            </div>
          </div>

          <div className="lg:col-span-5">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.ceremonyHero}
              aspectClassName="aspect-[16/11]"
              priority
              showCaption
            />
          </div>
        </div>

        {/* Single unified ledger strip instead of 4 boxy cards */}
        <div className="mt-8 border-t border-[#E3D6C2] pt-6">
          <dl className="grid grid-cols-2 gap-y-5 sm:grid-cols-4 sm:divide-x sm:divide-[#E3D6C2]">
            <div className="sm:pr-5">
              <dt className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#68605A]">
                Guests Listed
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold text-[#34302D]">
                {guestCount}
              </dd>
              <dd className="text-xs text-[#68605A]">
                {familyGroups > 0
                  ? `${familyGroups} family/group${familyGroups === 1 ? "" : "s"}`
                  : "No families assigned"}
              </dd>
            </div>

            <div className="sm:px-5">
              <dt className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#68605A]">
                Tables &amp; Seats
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold text-[#34302D]">
                {tableCount}
                <span className="ml-1.5 text-sm font-normal text-[#68605A]">
                  ({totalCapacity} seats)
                </span>
              </dd>
              <dd className="text-xs text-[#68605A]">
                {guestCount > 0 && totalCapacity < guestCount ? (
                  <span className="font-medium text-[#6B1F32]">
                    {guestCount - totalCapacity} seat(s) short
                  </span>
                ) : (
                  "Ready for seating"
                )}
              </dd>
            </div>

            <div className="sm:px-5">
              <dt className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#68605A]">
                Seating Rules
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold text-[#34302D]">
                {constraintCount}
              </dd>
              <dd className="text-xs text-[#68605A]">
                {workspace.must_sit_together.length} together ·{" "}
                {workspace.must_sit_apart.length} apart
              </dd>
            </div>

            <div className="sm:pl-5">
              <dt className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#68605A]">
                Plan Status
              </dt>
              <dd className="mt-1 font-display text-2xl font-semibold text-[#34302D]">
                {latestResult
                  ? latestResult.status === "success"
                    ? "Verified"
                    : latestResult.status === "infeasible"
                      ? "Infeasible"
                      : latestResult.status === "invalid_input"
                        ? "Input Error"
                        : "Budget Reached"
                  : "Not Generated"}
              </dd>
              <dd className="text-xs text-[#68605A]">
                {hasSolvedSuccess
                  ? `Score ${latestResult.optimization_score}/100 · ${latestResult.execution_time_ms} ms`
                  : "Run solver when ready"}
              </dd>
            </div>
          </dl>
        </div>
      </section>

      <RoyalDivider />

      {/* Two open editorial columns below */}
      <section className="grid grid-cols-1 gap-10 lg:grid-cols-12">
        <div className="lg:col-span-6 space-y-4">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Planning Sequence
            </p>
            <h2 className="font-display text-2xl font-semibold text-[#6B1F32]">
              Ceremony to Reception Workflow
            </h2>
          </div>

          <ol className="divide-y divide-[#E3D6C2] border-t border-b border-[#E3D6C2]">
            {[
              {
                num: "01",
                label: "Curate the Guest Registry",
                done: guestCount > 0,
                detail:
                  guestCount > 0
                    ? `${guestCount} guest(s) saved`
                    : "Names, family circles, and elder accessibility needs",
                section: "guests" as AppSection,
              },
              {
                num: "02",
                label: "Configure Venue Tables",
                done: tableCount > 0 && totalCapacity >= guestCount,
                detail:
                  tableCount > 0
                    ? `${tableCount} table(s) · ${totalCapacity} seats`
                    : "Mandap front, lawn seating, and step-free tables",
                section: "tables" as AppSection,
              },
              {
                num: "03",
                label: "Set Seating Wishes & Rules",
                done: guestCount > 0 && tableCount > 0,
                detail:
                  constraintCount > 0
                    ? `${constraintCount} rule(s) active`
                    : "Keep couples together and avoid awkward pairings",
                section: "planner" as AppSection,
              },
              {
                num: "04",
                label: "Review & Export Arrangement",
                done: hasSolvedSuccess,
                detail: hasSolvedSuccess
                  ? `Verified plan with 0 hard-constraint violations`
                  : "Inspect table diagrams and export JSON",
                section: "arrangement" as AppSection,
              },
            ].map((step) => (
              <li
                key={step.num}
                className="flex items-center justify-between gap-4 py-3.5"
              >
                <div className="flex items-baseline gap-3.5">
                  <span
                    className={`font-display text-base font-semibold ${
                      step.done ? "text-[#6B1F32]" : "text-[#B08A50]"
                    }`}
                  >
                    {step.num}
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-[#34302D]">
                      {step.label}
                    </p>
                    <p className="text-xs text-[#68605A]">{step.detail}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate(step.section)}
                  className="shrink-0 text-xs font-semibold text-[#6B1F32] hover:underline underline-offset-4 cursor-pointer"
                >
                  Open
                </button>
              </li>
            ))}
          </ol>
        </div>

        <div className="lg:col-span-6 space-y-5">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Venue Atmosphere &amp; Backup
            </p>
            <h2 className="font-display text-2xl font-semibold text-[#6B1F32]">
              Heritage Details &amp; Data Controls
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.mandapCanopy}
              aspectClassName="aspect-[16/10]"
              showCaption
            />
            <EditorialPhoto
              photo={WEDDING_IMAGERY.marigoldGarland}
              aspectClassName="aspect-[16/10]"
              showCaption
            />
          </div>

          <p className="text-xs leading-relaxed text-[#68605A]">
            All guest lists, tables, and constraints stay saved in this browser&apos;s{" "}
            <code className="bg-[#FCF9F3] px-1 py-0.5 border border-[#E3D6C2] rounded-sm">
              localStorage
            </code>
            . Export a JSON copy before major edits or load the sample wedding to test the solver.
          </p>

          {importError && (
            <div
              role="alert"
              className="border-l-2 border-[#6B1F32] bg-[#FFFDF9] px-3 py-2 text-xs text-[#6B1F32]"
            >
              {importError}
            </div>
          )}
          {importSuccess && (
            <div
              role="status"
              className="border-l-2 border-emerald-700 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-900"
            >
              {importSuccess}
            </div>
          )}

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={onLoadSample}
              className="inline-flex items-center gap-1.5 rounded-sm border border-[#B08A50] bg-[#FFFDF9] px-3.5 py-2 text-xs font-semibold text-[#34302D] hover:bg-[#FCF9F3] transition-colors cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5 text-[#B08A50]" />
              <span>Load Sample Wedding</span>
            </button>

            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              onChange={handleFileChange}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-sm border border-[#DFD2BC] bg-[#FFFDF9] px-3.5 py-2 text-xs font-medium text-[#34302D] hover:bg-[#FCF9F3] transition-colors cursor-pointer"
            >
              <FileUp className="h-3.5 w-3.5 text-[#6B1F32]" />
              <span>Import JSON</span>
            </button>

            <button
              type="button"
              onClick={onExportJson}
              disabled={guestCount === 0 && tableCount === 0}
              className="inline-flex items-center gap-1.5 rounded-sm border border-[#DFD2BC] bg-[#FFFDF9] px-3.5 py-2 text-xs font-medium text-[#34302D] hover:bg-[#FCF9F3] disabled:opacity-45 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              <Download className="h-3.5 w-3.5 text-[#6B1F32]" />
              <span>Export JSON</span>
            </button>

            {(guestCount > 0 || tableCount > 0) && (
              <button
                type="button"
                onClick={onClearWorkspace}
                className="inline-flex items-center gap-1.5 rounded-sm border border-[#6B1F32]/30 px-3.5 py-2 text-xs font-medium text-[#6B1F32] hover:bg-[#6B1F32]/5 transition-colors cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Clear All</span>
              </button>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
