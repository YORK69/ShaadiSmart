import { useState } from "react";
import { Armchair, ArrowRight, Pencil, Plus, Trash2, X } from "lucide-react";
import { EditorialPhoto } from "../components/EditorialPhoto";
import { TableDiagram } from "../components/TableDiagram";
import { WEDDING_IMAGERY } from "../constants/imagery";
import {
  COMMON_ACCESSIBILITY_OPTIONS,
  type AppSection,
  type Table,
} from "../types/seating";

interface TablesViewProps {
  tables: Table[];
  guestCount: number;
  onSaveTable: (table: Table, isEdit: boolean) => void;
  onDeleteTable: (tableId: string) => void;
  onNavigate: (section: AppSection) => void;
}

interface TableFormState {
  name: string;
  capacity: string;
  area: string;
  accessibility_features: string[];
  customFeature: string;
}

function emptyTableForm(): TableFormState {
  return {
    name: "",
    capacity: "8",
    area: "",
    accessibility_features: [],
    customFeature: "",
  };
}

function generateTableId(name: string, existingIds: Set<string>): string {
  const base = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 18);
  const prefix = base ? `t_${base}` : "table";
  if (!existingIds.has(prefix)) return prefix;
  let counter = 2;
  while (existingIds.has(`${prefix}_${counter}`)) {
    counter += 1;
  }
  return `${prefix}_${counter}`;
}

export function TablesView({
  tables,
  guestCount,
  onSaveTable,
  onDeleteTable,
  onNavigate,
}: TablesViewProps) {
  const [form, setForm] = useState<TableFormState>(emptyTableForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const totalCapacity = tables.reduce((sum, t) => sum + t.capacity, 0);
  const remainingDelta = totalCapacity - guestCount;

  const toggleFeature = (label: string) => {
    setForm((prev) => {
      const exists = prev.accessibility_features.some(
        (f) => f.toLowerCase() === label.toLowerCase()
      );
      return {
        ...prev,
        accessibility_features: exists
          ? prev.accessibility_features.filter(
              (f) => f.toLowerCase() !== label.toLowerCase()
            )
          : [...prev.accessibility_features, label],
      };
    });
  };

  const addCustomFeature = () => {
    const trimmed = form.customFeature.trim();
    if (!trimmed) return;
    if (
      !form.accessibility_features.some(
        (f) => f.toLowerCase() === trimmed.toLowerCase()
      )
    ) {
      setForm((prev) => ({
        ...prev,
        accessibility_features: [...prev.accessibility_features, trimmed],
        customFeature: "",
      }));
    } else {
      setForm((prev) => ({ ...prev, customFeature: "" }));
    }
  };

  const startEdit = (table: Table) => {
    setEditingId(table.id);
    setFormError(null);
    setForm({
      name: table.name,
      capacity: String(table.capacity),
      area: table.area ?? "",
      accessibility_features: [...table.accessibility_features],
      customFeature: "",
    });
  };

  const resetForm = () => {
    setEditingId(null);
    setForm(emptyTableForm());
    setFormError(null);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const trimmedName = form.name.trim();
    if (!trimmedName) {
      setFormError("Please enter a table name.");
      return;
    }

    const capNum = Number(form.capacity);
    if (!Number.isInteger(capNum) || capNum < 1 || capNum > 50) {
      setFormError("Seat capacity must be a whole number between 1 and 50.");
      return;
    }

    const existingIds = new Set(tables.map((t) => t.id));
    const finalId = editingId ?? generateTableId(trimmedName, existingIds);

    const pendingFeature = form.customFeature.trim();
    const features = [...form.accessibility_features];
    if (
      pendingFeature &&
      !features.some((f) => f.toLowerCase() === pendingFeature.toLowerCase())
    ) {
      features.push(pendingFeature);
    }

    onSaveTable(
      {
        id: finalId,
        name: trimmedName,
        capacity: capNum,
        accessibility_features: features,
        area: form.area.trim() || null,
      },
      editingId !== null
    );
    resetForm();
  };

  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-center justify-between gap-6 border-b border-[#E3D6C2] pb-5">
        <div className="flex items-center gap-5">
          <div className="hidden sm:block w-32 shrink-0">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.receptionTable}
              aspectClassName="aspect-[4/3]"
            />
          </div>
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Step 02 · Venue Layout
            </p>
            <h1 className="font-display text-2xl font-semibold text-[#6B1F32] sm:text-3xl">
              Reception Tables &amp; Seating Capacity
            </h1>
            <p className="mt-1 text-sm text-[#68605A]">
              {totalCapacity} seat{totalCapacity === 1 ? "" : "s"} across{" "}
              {tables.length} table{tables.length === 1 ? "" : "s"} for{" "}
              {guestCount} guest{guestCount === 1 ? "" : "s"}
              {guestCount > 0 ? (
                <span
                  className={`ml-2 font-medium ${
                    remainingDelta >= 0 ? "text-emerald-800" : "text-[#6B1F32]"
                  }`}
                >
                  (
                  {remainingDelta >= 0
                    ? `${remainingDelta} spare`
                    : `${Math.abs(remainingDelta)} short`}
                  )
                </span>
              ) : null}
              .
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onNavigate("planner")}
          className="inline-flex items-center gap-2 rounded-sm border border-[#6B1F32] px-4 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] transition-colors cursor-pointer"
        >
          <span>Continue to Seating Planner</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <form
          onSubmit={handleSubmit}
          className="royal-stationery rounded-sm p-5 lg:col-span-5 h-fit space-y-4"
        >
          <div className="flex items-center justify-between border-b border-[#E3D6C2] pb-3">
            <h2 className="font-display text-xl font-semibold text-[#6B1F32] flex items-center gap-2">
              <Armchair className="h-4 w-4 text-[#B08A50]" />
              <span>{editingId ? "Edit Table" : "Add Table"}</span>
            </h2>
            {editingId && (
              <button
                type="button"
                onClick={resetForm}
                className="text-xs font-medium text-[#68605A] hover:text-[#34302D] cursor-pointer"
              >
                Cancel
              </button>
            )}
          </div>

          {formError && (
            <div
              role="alert"
              className="border-l-2 border-[#6B1F32] bg-[#6B1F32]/5 px-3 py-2 text-xs font-medium text-[#6B1F32]"
            >
              {formError}
            </div>
          )}

          <div>
            <label
              htmlFor="table-name"
              className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
            >
              Table Name <span className="text-[#6B1F32]">*</span>
            </label>
            <input
              id="table-name"
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Marigold Pavilion"
              className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-3 py-2 text-sm focus:border-[#6B1F32] focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="table-capacity"
                className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
              >
                Seat Capacity <span className="text-[#6B1F32]">*</span>
              </label>
              <input
                id="table-capacity"
                type="number"
                min={1}
                max={50}
                required
                value={form.capacity}
                onChange={(e) => setForm({ ...form, capacity: e.target.value })}
                className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-3 py-2 text-sm focus:border-[#6B1F32] focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="table-area"
                className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
              >
                Venue Area
              </label>
              <input
                id="table-area"
                type="text"
                value={form.area}
                onChange={(e) => setForm({ ...form, area: e.target.value })}
                placeholder="e.g. Mandap Front"
                className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-3 py-2 text-sm focus:border-[#6B1F32] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <span className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]">
              Accessibility &amp; Features
            </span>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {COMMON_ACCESSIBILITY_OPTIONS.map((option) => {
                const active = form.accessibility_features.some(
                  (f) => f.toLowerCase() === option.toLowerCase()
                );
                return (
                  <button
                    key={option}
                    type="button"
                    onClick={() => toggleFeature(option)}
                    aria-pressed={active}
                    className={`rounded-sm border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer ${
                      active
                        ? "border-[#6B1F32] bg-[#6B1F32] text-[#F8F4EC]"
                        : "border-[#D8C9B2] bg-[#FFFDF9] text-[#34302D] hover:border-[#B08A50]"
                    }`}
                  >
                    {option}
                  </button>
                );
              })}
            </div>

            {form.accessibility_features.filter(
              (f) =>
                !COMMON_ACCESSIBILITY_OPTIONS.some(
                  (c) => c.toLowerCase() === f.toLowerCase()
                )
            ).length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {form.accessibility_features
                  .filter(
                    (f) =>
                      !COMMON_ACCESSIBILITY_OPTIONS.some(
                        (c) => c.toLowerCase() === f.toLowerCase()
                      )
                  )
                  .map((custom) => (
                    <span
                      key={custom}
                      className="inline-flex items-center gap-1 rounded-sm bg-[#D8B9B3]/40 px-2 py-0.5 text-xs text-[#6B1F32]"
                    >
                      {custom}
                      <button
                        type="button"
                        onClick={() => toggleFeature(custom)}
                        aria-label={`Remove ${custom}`}
                        className="cursor-pointer"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
              </div>
            )}

            <div className="mt-2 flex gap-2">
              <input
                type="text"
                value={form.customFeature}
                onChange={(e) =>
                  setForm({ ...form, customFeature: e.target.value })
                }
                placeholder="Add custom feature"
                className="flex-1 rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-xs focus:border-[#6B1F32] focus:outline-none"
              />
              <button
                type="button"
                onClick={addCustomFeature}
                className="rounded-sm border border-[#B08A50] px-2.5 py-1.5 text-xs font-medium text-[#34302D] hover:bg-[#F8F4EC] cursor-pointer"
              >
                Add
              </button>
            </div>
          </div>

          <button
            type="submit"
            className="w-full inline-flex items-center justify-center gap-2 rounded-sm bg-[#6B1F32] px-4 py-2.5 text-sm font-semibold text-[#F8F4EC] hover:bg-[#541726] transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            <span>{editingId ? "Save Table Changes" : "Add Table"}</span>
          </button>
        </form>

        <div className="lg:col-span-7">
          {tables.length === 0 ? (
            <div className="border-t border-b border-dashed border-[#B08A50]/60 py-10 text-center">
              <p className="font-display text-xl font-semibold text-[#6B1F32]">
                No Tables Added Yet
              </p>
              <p className="mt-1 text-sm text-[#68605A]">
                Add your reception tables on the left with seat capacities and accessibility tags.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
              {tables.map((table) => (
                <div
                  key={table.id}
                  className="royal-surface rounded-sm p-4 flex flex-col justify-between gap-3"
                >
                  <div className="flex items-start justify-between gap-2 border-b border-[#E3D6C2] pb-2.5">
                    <div>
                      <h3 className="font-display text-lg font-semibold text-[#34302D]">
                        {table.name}
                      </h3>
                      <p className="text-xs text-[#68605A]">
                        {table.capacity} seat{table.capacity === 1 ? "" : "s"}
                        {table.area ? ` · ${table.area}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => startEdit(table)}
                        aria-label={`Edit ${table.name}`}
                        className="rounded-sm p-1 text-[#68605A] hover:bg-[#F8F4EC] hover:text-[#6B1F32] cursor-pointer"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          if (editingId === table.id) resetForm();
                          onDeleteTable(table.id);
                        }}
                        aria-label={`Delete ${table.name}`}
                        className="rounded-sm p-1 text-[#68605A] hover:bg-[#6B1F32]/10 hover:text-[#6B1F32] cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  <TableDiagram table={table} seatedGuests={[]} compact />

                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {table.accessibility_features.length > 0 ? (
                      table.accessibility_features.map((feat) => (
                        <span
                          key={feat}
                          className="rounded-sm border border-[#B08A50]/45 bg-[#FFFDF9] px-2 py-0.5 text-[11px] text-[#34302D]"
                        >
                          {feat}
                        </span>
                      ))
                    ) : (
                      <span className="text-[11px] text-[#68605A]">
                        Standard seating
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
