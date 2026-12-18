import { useMemo, useState } from "react";
import {
  ArrowRight,
  Pencil,
  Plus,
  Search,
  Trash2,
  UserPlus,
  X,
} from "lucide-react";
import { EditorialPhoto } from "../components/EditorialPhoto";
import { WEDDING_IMAGERY } from "../constants/imagery";
import {
  COMMON_ACCESSIBILITY_OPTIONS,
  type AppSection,
  type Guest,
  type Table,
} from "../types/seating";

interface GuestsViewProps {
  guests: Guest[];
  tables: Table[];
  onSaveGuest: (guest: Guest, isEdit: boolean) => void;
  onDeleteGuest: (guestId: string) => void;
  onNavigate: (section: AppSection) => void;
}

interface GuestFormState {
  id: string;
  name: string;
  family_group: string;
  accessibility_requirements: string[];
  customAccessibility: string;
  preferred_table_id: string;
  preferred_area: string;
  excluded_table_ids: string[];
}

function emptyGuestForm(): GuestFormState {
  return {
    id: "",
    name: "",
    family_group: "",
    accessibility_requirements: [],
    customAccessibility: "",
    preferred_table_id: "",
    preferred_area: "",
    excluded_table_ids: [],
  };
}

function generateGuestId(name: string, existingIds: Set<string>): string {
  const base = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 18);
  const prefix = base ? `g_${base}` : "guest";
  if (!existingIds.has(prefix)) return prefix;
  let counter = 2;
  while (existingIds.has(`${prefix}_${counter}`)) {
    counter += 1;
  }
  return `${prefix}_${counter}`;
}

export function GuestsView({
  guests,
  tables,
  onSaveGuest,
  onDeleteGuest,
  onNavigate,
}: GuestsViewProps) {
  const [form, setForm] = useState<GuestFormState>(emptyGuestForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [showRestrictions, setShowRestrictions] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [familyFilter, setFamilyFilter] = useState("ALL");
  const [accessFilter, setAccessFilter] = useState("ALL");

  const familyOptions = useMemo(() => {
    const set = new Set<string>();
    for (const g of guests) {
      if (g.family_group) set.add(g.family_group);
    }
    return Array.from(set).sort();
  }, [guests]);

  const accessOptions = useMemo(() => {
    const set = new Set<string>();
    for (const g of guests) {
      for (const req of g.accessibility_requirements) set.add(req);
    }
    return Array.from(set).sort();
  }, [guests]);

  const availableAreas = useMemo(() => {
    const set = new Set<string>();
    for (const t of tables) {
      if (t.area) set.add(t.area);
    }
    return Array.from(set).sort();
  }, [tables]);

  const filteredGuests = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return guests.filter((g) => {
      if (familyFilter !== "ALL") {
        if (familyFilter === "__NONE__" && g.family_group !== null) return false;
        if (familyFilter !== "__NONE__" && g.family_group !== familyFilter)
          return false;
      }
      if (
        accessFilter !== "ALL" &&
        !g.accessibility_requirements.some(
          (a) => a.toLowerCase() === accessFilter.toLowerCase()
        )
      ) {
        return false;
      }
      if (!q) return true;
      return (
        g.name.toLowerCase().includes(q) ||
        (g.family_group?.toLowerCase().includes(q) ?? false) ||
        (g.preferred_area?.toLowerCase().includes(q) ?? false)
      );
    });
  }, [guests, searchQuery, familyFilter, accessFilter]);

  const toggleAccessibility = (label: string) => {
    setForm((prev) => {
      const exists = prev.accessibility_requirements.some(
        (item) => item.toLowerCase() === label.toLowerCase()
      );
      return {
        ...prev,
        accessibility_requirements: exists
          ? prev.accessibility_requirements.filter(
              (item) => item.toLowerCase() !== label.toLowerCase()
            )
          : [...prev.accessibility_requirements, label],
      };
    });
  };

  const addCustomAccessibility = () => {
    const trimmed = form.customAccessibility.trim();
    if (!trimmed) return;
    if (
      !form.accessibility_requirements.some(
        (a) => a.toLowerCase() === trimmed.toLowerCase()
      )
    ) {
      setForm((prev) => ({
        ...prev,
        accessibility_requirements: [...prev.accessibility_requirements, trimmed],
        customAccessibility: "",
      }));
    } else {
      setForm((prev) => ({ ...prev, customAccessibility: "" }));
    }
  };

  const startEdit = (guest: Guest) => {
    setEditingId(guest.id);
    setFormError(null);
    setShowRestrictions(guest.excluded_table_ids.length > 0);
    setForm({
      id: guest.id,
      name: guest.name,
      family_group: guest.family_group ?? "",
      accessibility_requirements: [...guest.accessibility_requirements],
      customAccessibility: "",
      preferred_table_id: guest.preferred_table_id ?? "",
      preferred_area: guest.preferred_area ?? "",
      excluded_table_ids: [...guest.excluded_table_ids],
    });
  };

  const resetForm = () => {
    setEditingId(null);
    setForm(emptyGuestForm());
    setFormError(null);
    setShowRestrictions(false);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const trimmedName = form.name.trim();
    if (!trimmedName) {
      setFormError("Please enter the guest's full name.");
      return;
    }

    const existingIds = new Set(guests.map((g) => g.id));
    const finalId = editingId ?? generateGuestId(trimmedName, existingIds);

    const pendingCustom = form.customAccessibility.trim();
    const requirements = [...form.accessibility_requirements];
    if (
      pendingCustom &&
      !requirements.some((r) => r.toLowerCase() === pendingCustom.toLowerCase())
    ) {
      requirements.push(pendingCustom);
    }

    const nextGuest: Guest = {
      id: finalId,
      name: trimmedName,
      family_group: form.family_group.trim() || null,
      accessibility_requirements: requirements,
      preferred_table_id: form.preferred_table_id || null,
      preferred_area: form.preferred_area.trim() || null,
      allowed_table_ids: null,
      excluded_table_ids: form.excluded_table_ids.filter(
        (tid) => tid !== form.preferred_table_id
      ),
    };

    onSaveGuest(nextGuest, editingId !== null);
    resetForm();
  };

  const tableNameById = useMemo(() => {
    const map = new Map<string, string>();
    for (const t of tables) map.set(t.id, t.name);
    return map;
  }, [tables]);

  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-center justify-between gap-6 border-b border-[#E3D6C2] pb-5">
        <div className="flex items-center gap-5">
          <div className="hidden sm:block w-28 shrink-0">
            <EditorialPhoto
              photo={WEDDING_IMAGERY.marigoldGarland}
              aspectClassName="aspect-[4/3]"
            />
          </div>
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#B08A50]">
              Step 01 · Guest Registry
            </p>
            <h1 className="font-display text-2xl font-semibold text-[#6B1F32] sm:text-3xl">
              Invited Guests &amp; Family Circles
            </h1>
            <p className="mt-1 text-sm text-[#68605A]">
              Record guests, family groups, elder accessibility needs, and preferred areas.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onNavigate("tables")}
          className="inline-flex items-center gap-2 rounded-sm border border-[#6B1F32] px-4 py-2 text-xs font-semibold text-[#6B1F32] hover:bg-[#6B1F32] hover:text-[#F8F4EC] transition-colors cursor-pointer"
        >
          <span>Continue to Tables</span>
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
              <UserPlus className="h-4 w-4 text-[#B08A50]" />
              <span>{editingId ? "Edit Guest" : "Add Guest"}</span>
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
              htmlFor="guest-name"
              className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
            >
              Full Name <span className="text-[#6B1F32]">*</span>
            </label>
            <input
              id="guest-name"
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Sunita Sharma"
              className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-3 py-2 text-sm text-[#34302D] focus:border-[#6B1F32] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="guest-family"
              className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
            >
              Family or Group
            </label>
            <input
              id="guest-family"
              type="text"
              list="family-group-suggestions"
              value={form.family_group}
              onChange={(e) =>
                setForm({ ...form, family_group: e.target.value })
              }
              placeholder="e.g. Bride Family, College Friends"
              className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-3 py-2 text-sm text-[#34302D] focus:border-[#6B1F32] focus:outline-none"
            />
            <datalist id="family-group-suggestions">
              {familyOptions.map((fam) => (
                <option key={fam} value={fam} />
              ))}
            </datalist>
          </div>

          <div>
            <span className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]">
              Accessibility Requirements
            </span>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {COMMON_ACCESSIBILITY_OPTIONS.map((option) => {
                const active = form.accessibility_requirements.some(
                  (a) => a.toLowerCase() === option.toLowerCase()
                );
                return (
                  <button
                    key={option}
                    type="button"
                    onClick={() => toggleAccessibility(option)}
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

            {form.accessibility_requirements.filter(
              (a) =>
                !COMMON_ACCESSIBILITY_OPTIONS.some(
                  (c) => c.toLowerCase() === a.toLowerCase()
                )
            ).length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {form.accessibility_requirements
                  .filter(
                    (a) =>
                      !COMMON_ACCESSIBILITY_OPTIONS.some(
                        (c) => c.toLowerCase() === a.toLowerCase()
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
                        onClick={() => toggleAccessibility(custom)}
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
                value={form.customAccessibility}
                onChange={(e) =>
                  setForm({ ...form, customAccessibility: e.target.value })
                }
                placeholder="Add custom requirement"
                className="flex-1 rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-xs focus:border-[#6B1F32] focus:outline-none"
              />
              <button
                type="button"
                onClick={addCustomAccessibility}
                className="rounded-sm border border-[#B08A50] px-2.5 py-1.5 text-xs font-medium text-[#34302D] hover:bg-[#F8F4EC] cursor-pointer"
              >
                Add
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="guest-pref-table"
                className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
              >
                Preferred Table
              </label>
              <select
                id="guest-pref-table"
                value={form.preferred_table_id}
                onChange={(e) =>
                  setForm({ ...form, preferred_table_id: e.target.value })
                }
                className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-2 text-sm text-[#34302D] focus:border-[#6B1F32] focus:outline-none"
              >
                <option value="">No specific table</option>
                {tables.map((table) => (
                  <option key={table.id} value={table.id}>
                    {table.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="guest-pref-area"
                className="block text-[11px] font-semibold uppercase tracking-[0.14em] text-[#34302D]"
              >
                Preferred Area
              </label>
              <input
                id="guest-pref-area"
                type="text"
                list="area-suggestions"
                value={form.preferred_area}
                onChange={(e) =>
                  setForm({ ...form, preferred_area: e.target.value })
                }
                placeholder="e.g. Mandap Front"
                className="mt-1.5 w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-2 text-sm text-[#34302D] focus:border-[#6B1F32] focus:outline-none"
              />
              <datalist id="area-suggestions">
                {availableAreas.map((area) => (
                  <option key={area} value={area} />
                ))}
              </datalist>
            </div>
          </div>

          {tables.length > 0 && (
            <div>
              <button
                type="button"
                onClick={() => setShowRestrictions((v) => !v)}
                className="text-xs font-medium text-[#6B1F32] hover:underline cursor-pointer"
              >
                {showRestrictions
                  ? "Hide excluded tables"
                  : "Optional: Exclude specific tables"}
              </button>
              {showRestrictions && (
                <div className="mt-2 flex flex-wrap gap-2.5 rounded-sm border border-[#E3D6C2] bg-[#F8F4EC]/70 p-2.5">
                  {tables.map((t) => {
                    const checked = form.excluded_table_ids.includes(t.id);
                    return (
                      <label
                        key={t.id}
                        className="inline-flex items-center gap-1.5 text-xs text-[#34302D] cursor-pointer"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() =>
                            setForm((prev) => ({
                              ...prev,
                              excluded_table_ids: checked
                                ? prev.excluded_table_ids.filter(
                                    (id) => id !== t.id
                                  )
                                : [...prev.excluded_table_ids, t.id],
                            }))
                          }
                        />
                        <span>{t.name}</span>
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          <button
            type="submit"
            className="w-full inline-flex items-center justify-center gap-2 rounded-sm bg-[#6B1F32] px-4 py-2.5 text-sm font-semibold text-[#F8F4EC] hover:bg-[#541726] transition-colors cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            <span>{editingId ? "Save Guest Changes" : "Add Guest"}</span>
          </button>
        </form>

        {/* Open ledger directory without heavy nested cards */}
        <div className="lg:col-span-7 space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-semibold text-[#6B1F32]">
              Guest Directory
            </h2>
            <span className="text-xs text-[#68605A]">
              Showing {filteredGuests.length} of {guests.length} guest(s)
            </span>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#68605A]" />
              <input
                type="search"
                aria-label="Search guests"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search name or family…"
                className="w-full rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] pl-8 pr-3 py-1.5 text-sm focus:border-[#6B1F32] focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by family group"
              value={familyFilter}
              onChange={(e) => setFamilyFilter(e.target.value)}
              className="rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-sm focus:border-[#6B1F32] focus:outline-none"
            >
              <option value="ALL">All Families / Groups</option>
              {familyOptions.map((fam) => (
                <option key={fam} value={fam}>
                  {fam}
                </option>
              ))}
              <option value="__NONE__">No Family Group</option>
            </select>

            <select
              aria-label="Filter by accessibility requirement"
              value={accessFilter}
              onChange={(e) => setAccessFilter(e.target.value)}
              className="rounded-sm border border-[#D8C9B2] bg-[#FFFDF9] px-2.5 py-1.5 text-sm focus:border-[#6B1F32] focus:outline-none"
            >
              <option value="ALL">All Accessibility Needs</option>
              {accessOptions.map((acc) => (
                <option key={acc} value={acc}>
                  {acc}
                </option>
              ))}
            </select>
          </div>

          {guests.length === 0 ? (
            <div className="border-t border-b border-dashed border-[#B08A50]/60 py-10 text-center">
              <p className="font-display text-xl font-semibold text-[#6B1F32]">
                Your Guest List Is Empty
              </p>
              <p className="mt-1 text-sm text-[#68605A]">
                Add your first guest using the form on the left, or load the sample wedding from Overview.
              </p>
            </div>
          ) : filteredGuests.length === 0 ? (
            <div className="border-t border-b border-[#E3D6C2] py-8 text-center text-sm text-[#68605A]">
              No guests match your current search or filter criteria.
            </div>
          ) : (
            <ul className="divide-y divide-[#E3D6C2] border-t border-b border-[#E3D6C2]">
              {filteredGuests.map((guest) => (
                <li
                  key={guest.id}
                  className="flex items-start justify-between gap-3 py-3.5"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-[#34302D]">
                        {guest.name}
                      </span>
                      {guest.family_group && (
                        <span className="rounded-sm bg-[#D8B9B3]/35 px-2 py-0.5 text-[11px] font-medium text-[#6B1F32]">
                          {guest.family_group}
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap gap-2 text-xs text-[#68605A]">
                      {guest.accessibility_requirements.map((req) => (
                        <span
                          key={req}
                          className="rounded-sm border border-[#B08A50]/45 bg-[#FFFDF9] px-1.5 py-0.5 text-[11px] text-[#34302D]"
                        >
                          Needs: {req}
                        </span>
                      ))}
                      {guest.preferred_table_id && (
                        <span>
                          Prefers table:{" "}
                          <strong className="font-medium text-[#34302D]">
                            {tableNameById.get(guest.preferred_table_id) ??
                              guest.preferred_table_id}
                          </strong>
                        </span>
                      )}
                      {guest.preferred_area && (
                        <span>
                          Prefers area:{" "}
                          <strong className="font-medium text-[#34302D]">
                            {guest.preferred_area}
                          </strong>
                        </span>
                      )}
                      {guest.excluded_table_ids.length > 0 && (
                        <span className="text-[#6B1F32]">
                          Excludes{" "}
                          {guest.excluded_table_ids
                            .map((id) => tableNameById.get(id) ?? id)
                            .join(", ")}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => startEdit(guest)}
                      aria-label={`Edit ${guest.name}`}
                      className="rounded-sm p-1.5 text-[#68605A] hover:bg-[#FCF9F3] hover:text-[#6B1F32] cursor-pointer"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (editingId === guest.id) resetForm();
                        onDeleteGuest(guest.id);
                      }}
                      aria-label={`Delete ${guest.name}`}
                      className="rounded-sm p-1.5 text-[#68605A] hover:bg-[#6B1F32]/10 hover:text-[#6B1F32] cursor-pointer"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
