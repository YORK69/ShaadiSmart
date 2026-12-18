import type { ReactNode } from "react";
import { RefreshCw, WifiOff } from "lucide-react";
import { API_BASE_URL } from "../api/client";
import type { AppSection, BackendConnectionState } from "../types/seating";
import { CrestMark } from "./Ornament";

interface LayoutProps {
  activeSection: AppSection;
  onNavigate: (section: AppSection) => void;
  connection: BackendConnectionState;
  onRetryHealth: () => void;
  guestCount: number;
  tableCount: number;
  hasArrangement: boolean;
  children: ReactNode;
}

const NAV_ITEMS: {
  id: AppSection;
  label: string;
  numeral: string;
}[] = [
  { id: "overview", label: "Overview", numeral: "01" },
  { id: "guests", label: "Guests", numeral: "02" },
  { id: "tables", label: "Tables", numeral: "03" },
  { id: "planner", label: "Seating Planner", numeral: "04" },
  { id: "arrangement", label: "Final Arrangement", numeral: "05" },
];

export function Layout({
  activeSection,
  onNavigate,
  connection,
  onRetryHealth,
  guestCount,
  tableCount,
  hasArrangement,
  children,
}: LayoutProps) {
  return (
    <div className="min-h-screen bg-[#F8F4EC] text-[#34302D] flex flex-col">
      {/* Fine burgundy & gold heritage top rule */}
      <div className="h-1 bg-[#6B1F32]" />
      <header className="border-b border-[#E3D6C2] bg-[#FCF9F3]">
        <div className="mx-auto max-w-6xl px-4 sm:px-8">
          <div className="flex flex-col gap-4 py-5 sm:flex-row sm:items-center sm:justify-between sm:py-7">
            <button
              type="button"
              onClick={() => onNavigate("overview")}
              className="flex items-center gap-4 sm:gap-5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-[#6B1F32] rounded-sm cursor-pointer"
            >
              <CrestMark />
              <div className="flex flex-col">
                <span className="font-display text-3xl font-semibold leading-none tracking-[0.02em] text-[#6B1F32] sm:text-[40px]">
                  ShaadiSmart
                </span>
                <span className="mt-1.5 flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.22em] text-[#B08A50] sm:text-xs">
                  <span
                    aria-hidden="true"
                    className="inline-block h-px w-4 bg-[#B08A50]/70"
                  />
                  <span>Wedding Seating Atelier</span>
                </span>
              </div>
            </button>

            <div className="flex items-center self-start sm:self-center gap-2.5">
              {connection.status === "connected" && (
                <span className="inline-flex items-center gap-2 border border-[#DFD2BC] bg-[#F8F4EC] px-2.5 py-1 text-[11px] font-medium text-[#34302D] rounded-sm">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-700" />
                  <span>Solver Connected</span>
                </span>
              )}
              {connection.status === "checking" && (
                <span className="inline-flex items-center gap-1.5 border border-[#E3D6C2] bg-[#F8F4EC] px-2.5 py-1 text-[11px] font-medium text-[#68605A] rounded-sm">
                  <RefreshCw className="h-3 w-3 animate-spin text-[#B08A50]" />
                  <span>Connecting…</span>
                </span>
              )}
              {connection.status === "unavailable" && (
                <div className="inline-flex items-center gap-2 border border-[#6B1F32]/30 bg-[#6B1F32]/5 px-2.5 py-1 text-[11px] text-[#6B1F32] rounded-sm">
                  <WifiOff className="h-3 w-3 shrink-0" />
                  <span className="font-medium">Server Offline</span>
                  <button
                    type="button"
                    onClick={onRetryHealth}
                    className="underline hover:text-[#541726] font-semibold cursor-pointer"
                  >
                    Retry
                  </button>
                </div>
              )}
            </div>
          </div>

          <nav
            aria-label="Primary sections"
            className="-mb-px flex gap-5 overflow-x-auto border-t border-[#ECE2D0]/80"
          >
            {NAV_ITEMS.map((item) => {
              const isActive = activeSection === item.id;
              let countLabel: string | null = null;
              if (item.id === "guests" && guestCount > 0) {
                countLabel = String(guestCount);
              } else if (item.id === "tables" && tableCount > 0) {
                countLabel = String(tableCount);
              } else if (item.id === "arrangement" && hasArrangement) {
                countLabel = "Ready";
              }

              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  aria-current={isActive ? "page" : undefined}
                  className={`inline-flex shrink-0 items-center gap-2 border-b-2 py-2.5 text-[13px] transition-colors cursor-pointer ${
                    isActive
                      ? "border-[#6B1F32] font-semibold text-[#6B1F32]"
                      : "border-transparent font-medium text-[#68605A] hover:border-[#D8B9B3] hover:text-[#34302D]"
                  }`}
                >
                  <span
                    className={`font-display text-xs ${
                      isActive ? "text-[#B08A50] font-semibold" : "text-[#B08A50]/75"
                    }`}
                  >
                    {item.numeral}
                  </span>
                  <span>{item.label}</span>
                  {countLabel ? (
                    <span
                      className={`text-[11px] px-1.5 py-px rounded-sm ${
                        isActive
                          ? "bg-[#6B1F32]/10 text-[#6B1F32]"
                          : "bg-[#EFE6D6] text-[#68605A]"
                      }`}
                    >
                      {countLabel}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-7 sm:px-8 sm:py-9">
        {connection.status === "unavailable" && (
          <div
            role="status"
            className="mb-6 flex flex-wrap items-center justify-between gap-3 border-l-2 border-[#6B1F32] bg-[#FFFDF9] px-4 py-2.5 text-xs text-[#34302D] border border-y-[#E3D6C2] border-r-[#E3D6C2] rounded-sm"
          >
            <div>
              <span className="font-semibold text-[#6B1F32]">
                Backend server unavailable:
              </span>{" "}
              {connection.message}{" "}
              <span className="text-[#68605A]">
                Your edits continue saving locally. Start FastAPI at{" "}
                <code className="bg-[#F8F4EC] px-1 py-0.5 text-[11px]">
                  {API_BASE_URL}
                </code>{" "}
                to generate or validate seating.
              </span>
            </div>
            <button
              type="button"
              onClick={onRetryHealth}
              className="border border-[#6B1F32] px-2.5 py-1 text-[11px] font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] transition-colors rounded-sm cursor-pointer"
            >
              Reconnect
            </button>
          </div>
        )}

        {children}
      </main>

      <footer className="border-t border-[#E3D6C2] bg-[#FCF9F3] py-4 text-[11px] text-[#68605A]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 sm:px-8">
          <span>
            ShaadiSmart · Saved automatically in your browser&apos;s localStorage
          </span>
          <span>API: {API_BASE_URL}</span>
        </div>
      </footer>
    </div>
  );
}
