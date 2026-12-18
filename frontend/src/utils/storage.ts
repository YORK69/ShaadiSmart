import {
  DEFAULT_SOLVER_CONFIG,
  type Guest,
  type SolveResponse,
  type SolverConfig,
  type Table,
  type WorkspaceState,
} from "../types/seating";

const STORAGE_KEY = "shaadismart_workspace_v1";

export function createEmptyWorkspace(): WorkspaceState {
  return {
    guests: [],
    tables: [],
    must_sit_together: [],
    must_sit_apart: [],
    config: { ...DEFAULT_SOLVER_CONFIG },
    latestResult: null,
    manualAssignments: null,
    latestValidation: null,
  };
}

function isStringArray(val: unknown): val is string[] {
  return Array.isArray(val) && val.every((item) => typeof item === "string");
}

function normalizeGuest(raw: unknown, index: number): Guest {
  if (!raw || typeof raw !== "object") {
    throw new Error(`Guest at index ${index} must be an object.`);
  }
  const g = raw as Record<string, unknown>;
  if (typeof g.id !== "string" || !g.id.trim()) {
    throw new Error(`Guest at index ${index} is missing a valid id.`);
  }
  if (typeof g.name !== "string" || !g.name.trim()) {
    throw new Error(`Guest '${g.id}' is missing a valid name.`);
  }
  if (
    g.family_group !== undefined &&
    g.family_group !== null &&
    typeof g.family_group !== "string"
  ) {
    throw new Error(`Guest '${g.id}' has an invalid family_group.`);
  }
  const access = g.accessibility_requirements ?? [];
  if (!isStringArray(access)) {
    throw new Error(`Guest '${g.id}' accessibility_requirements must be strings.`);
  }
  if (
    g.preferred_table_id !== undefined &&
    g.preferred_table_id !== null &&
    typeof g.preferred_table_id !== "string"
  ) {
    throw new Error(`Guest '${g.id}' has an invalid preferred_table_id.`);
  }
  if (
    g.preferred_area !== undefined &&
    g.preferred_area !== null &&
    typeof g.preferred_area !== "string"
  ) {
    throw new Error(`Guest '${g.id}' has an invalid preferred_area.`);
  }
  const allowed = g.allowed_table_ids ?? null;
  if (allowed !== null && !isStringArray(allowed)) {
    throw new Error(`Guest '${g.id}' allowed_table_ids must be strings or null.`);
  }
  const excluded = g.excluded_table_ids ?? [];
  if (!isStringArray(excluded)) {
    throw new Error(`Guest '${g.id}' excluded_table_ids must be strings.`);
  }

  return {
    id: g.id.trim(),
    name: g.name.trim(),
    family_group:
      typeof g.family_group === "string" && g.family_group.trim()
        ? g.family_group.trim()
        : null,
    accessibility_requirements: access.map((s) => s.trim()).filter(Boolean),
    preferred_table_id:
      typeof g.preferred_table_id === "string" && g.preferred_table_id.trim()
        ? g.preferred_table_id.trim()
        : null,
    preferred_area:
      typeof g.preferred_area === "string" && g.preferred_area.trim()
        ? g.preferred_area.trim()
        : null,
    allowed_table_ids: allowed ? [...allowed] : null,
    excluded_table_ids: [...excluded],
  };
}

function normalizeTable(raw: unknown, index: number): Table {
  if (!raw || typeof raw !== "object") {
    throw new Error(`Table at index ${index} must be an object.`);
  }
  const t = raw as Record<string, unknown>;
  if (typeof t.id !== "string" || !t.id.trim()) {
    throw new Error(`Table at index ${index} is missing a valid id.`);
  }
  if (typeof t.name !== "string" || !t.name.trim()) {
    throw new Error(`Table '${t.id}' is missing a valid name.`);
  }
  if (
    typeof t.capacity !== "number" ||
    !Number.isInteger(t.capacity) ||
    t.capacity < 1
  ) {
    throw new Error(`Table '${t.id}' must have a positive integer capacity.`);
  }
  const features = t.accessibility_features ?? [];
  if (!isStringArray(features)) {
    throw new Error(`Table '${t.id}' accessibility_features must be strings.`);
  }
  if (t.area !== undefined && t.area !== null && typeof t.area !== "string") {
    throw new Error(`Table '${t.id}' has an invalid area.`);
  }

  return {
    id: t.id.trim(),
    name: t.name.trim(),
    capacity: t.capacity,
    accessibility_features: features.map((s) => s.trim()).filter(Boolean),
    area: typeof t.area === "string" && t.area.trim() ? t.area.trim() : null,
  };
}

function normalizeConfig(raw: unknown): SolverConfig {
  if (!raw || typeof raw !== "object") {
    return { ...DEFAULT_SOLVER_CONFIG };
  }
  const c = raw as Record<string, unknown>;
  const intOrDefault = (key: keyof SolverConfig, fallback: number, min: number) => {
    const val = c[key];
    return typeof val === "number" && Number.isInteger(val) && val >= min
      ? val
      : fallback;
  };
  const numOrDefault = (
    key: keyof SolverConfig,
    fallback: number,
    min: number,
    strictPositive = false
  ) => {
    const val = c[key];
    if (typeof val !== "number" || !Number.isFinite(val)) return fallback;
    if (strictPositive ? val <= min : val < min) return fallback;
    return val;
  };

  return {
    max_restarts: intOrDefault("max_restarts", DEFAULT_SOLVER_CONFIG.max_restarts, 1),
    max_local_search_steps: intOrDefault(
      "max_local_search_steps",
      DEFAULT_SOLVER_CONFIG.max_local_search_steps,
      0
    ),
    max_exact_search_nodes: intOrDefault(
      "max_exact_search_nodes",
      DEFAULT_SOLVER_CONFIG.max_exact_search_nodes,
      0
    ),
    time_budget_ms: numOrDefault(
      "time_budget_ms",
      DEFAULT_SOLVER_CONFIG.time_budget_ms,
      0,
      true
    ),
    seed:
      c.seed === null
        ? null
        : typeof c.seed === "number" && Number.isInteger(c.seed)
          ? c.seed
          : DEFAULT_SOLVER_CONFIG.seed,
    family_split_penalty: numOrDefault(
      "family_split_penalty",
      DEFAULT_SOLVER_CONFIG.family_split_penalty,
      0
    ),
    family_isolated_penalty: numOrDefault(
      "family_isolated_penalty",
      DEFAULT_SOLVER_CONFIG.family_isolated_penalty,
      0
    ),
    preferred_table_penalty: numOrDefault(
      "preferred_table_penalty",
      DEFAULT_SOLVER_CONFIG.preferred_table_penalty,
      0
    ),
    preferred_area_penalty: numOrDefault(
      "preferred_area_penalty",
      DEFAULT_SOLVER_CONFIG.preferred_area_penalty,
      0
    ),
  };
}

export function parseImportedWorkspaceJson(text: string): WorkspaceState {
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new Error("The selected file is not valid JSON.");
  }

  if (!raw || typeof raw !== "object") {
    throw new Error("Imported JSON must be an object.");
  }

  const root = raw as Record<string, unknown>;
  const source =
    root.problem && typeof root.problem === "object"
      ? (root.problem as Record<string, unknown>)
      : root;

  if (!Array.isArray(source.guests)) {
    throw new Error("Imported JSON must include a 'guests' array.");
  }
  if (!Array.isArray(source.tables)) {
    throw new Error("Imported JSON must include a 'tables' array.");
  }

  const guests = source.guests.map(normalizeGuest);
  const tables = source.tables.map(normalizeTable);

  const guestIds = new Set<string>();
  for (const guest of guests) {
    if (guestIds.has(guest.id)) {
      throw new Error(`Duplicate guest ID '${guest.id}' in imported JSON.`);
    }
    guestIds.add(guest.id);
  }

  const tableIds = new Set<string>();
  for (const table of tables) {
    if (tableIds.has(table.id)) {
      throw new Error(`Duplicate table ID '${table.id}' in imported JSON.`);
    }
    tableIds.add(table.id);
  }

  const rawTogether = source.must_sit_together ?? [];
  if (!Array.isArray(rawTogether)) {
    throw new Error("'must_sit_together' must be an array of guest ID arrays.");
  }
  const must_sit_together: string[][] = rawTogether.map((group, idx) => {
    if (!isStringArray(group) || group.length < 2) {
      throw new Error(
        `must_sit_together group #${idx + 1} must contain at least 2 guest IDs.`
      );
    }
    for (const gid of group) {
      if (!guestIds.has(gid)) {
        throw new Error(
          `must_sit_together group #${idx + 1} references unknown guest '${gid}'.`
        );
      }
    }
    return [...group];
  });

  const rawApart = source.must_sit_apart ?? [];
  if (!Array.isArray(rawApart)) {
    throw new Error("'must_sit_apart' must be an array of 2-guest pairs.");
  }
  const must_sit_apart: string[][] = rawApart.map((pair, idx) => {
    if (!isStringArray(pair) || pair.length !== 2) {
      throw new Error(
        `must_sit_apart pair #${idx + 1} must contain exactly 2 guest IDs.`
      );
    }
    for (const gid of pair) {
      if (!guestIds.has(gid)) {
        throw new Error(
          `must_sit_apart pair #${idx + 1} references unknown guest '${gid}'.`
        );
      }
    }
    return [...pair];
  });

  const config = normalizeConfig(source.config ?? root.config);

  let latestResult: SolveResponse | null = null;
  if (
    root.latestResult &&
    typeof root.latestResult === "object" &&
    "status" in root.latestResult &&
    "assignments" in root.latestResult
  ) {
    latestResult = root.latestResult as SolveResponse;
  }

  return {
    guests,
    tables,
    must_sit_together,
    must_sit_apart,
    config,
    latestResult,
    manualAssignments: null,
    latestValidation: null,
  };
}

export function loadWorkspaceFromStorage(): WorkspaceState {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (!saved) {
      return createEmptyWorkspace();
    }
    const parsed = parseImportedWorkspaceJson(saved);
    const rawObj = JSON.parse(saved) as Record<string, unknown>;
    if (
      rawObj.manualAssignments &&
      typeof rawObj.manualAssignments === "object" &&
      !Array.isArray(rawObj.manualAssignments)
    ) {
      parsed.manualAssignments = rawObj.manualAssignments as Record<string, string>;
    }
    return parsed;
  } catch {
    return createEmptyWorkspace();
  }
}

export function saveWorkspaceToStorage(state: WorkspaceState): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage quota errors cleanly so UI stays responsive.
  }
}

export function buildExportJson(state: WorkspaceState): string {
  const payload = {
    app: "ShaadiSmart",
    version: 1,
    exportedAt: new Date().toISOString(),
    problem: {
      guests: state.guests,
      tables: state.tables,
      must_sit_together: state.must_sit_together,
      must_sit_apart: state.must_sit_apart,
      config: state.config,
    },
    assignments:
      state.manualAssignments ?? state.latestResult?.assignments ?? null,
    latestResult: state.latestResult,
  };
  return JSON.stringify(payload, null, 2);
}

export function createSampleWeddingWorkspace(): WorkspaceState {
  return {
    guests: [
      {
        id: "g_1",
        name: "Ananya Sharma",
        family_group: "Bride Family",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Mandap Front",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_2",
        name: "Rajesh Sharma",
        family_group: "Bride Family",
        accessibility_requirements: ["Step-free"],
        preferred_table_id: null,
        preferred_area: "Mandap Front",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_3",
        name: "Sunita Sharma",
        family_group: "Bride Family",
        accessibility_requirements: ["Wheelchair", "Step-free"],
        preferred_table_id: null,
        preferred_area: "Mandap Front",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_4",
        name: "Rohan Malhotra",
        family_group: "Groom Family",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Mandap Front",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_5",
        name: "Kavita Malhotra",
        family_group: "Groom Family",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Mandap Front",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_6",
        name: "Dada Ji Malhotra",
        family_group: "Groom Family",
        accessibility_requirements: ["Quiet seating", "Step-free"],
        preferred_table_id: null,
        preferred_area: "Quiet Courtyard",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_7",
        name: "Meera Nair",
        family_group: "College Friends",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Sangeet Lawn",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_8",
        name: "Dev Patel",
        family_group: "College Friends",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Sangeet Lawn",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_9",
        name: "Zoya Khan",
        family_group: "College Friends",
        accessibility_requirements: [],
        preferred_table_id: null,
        preferred_area: "Sangeet Lawn",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
      {
        id: "g_10",
        name: "Chacha Vikram",
        family_group: "Extended Elders",
        accessibility_requirements: ["Quiet seating"],
        preferred_table_id: null,
        preferred_area: "Quiet Courtyard",
        allowed_table_ids: null,
        excluded_table_ids: [],
      },
    ],
    tables: [
      {
        id: "t_1",
        name: "Marigold Pavilion",
        capacity: 4,
        accessibility_features: ["Wheelchair", "Step-free"],
        area: "Mandap Front",
      },
      {
        id: "t_2",
        name: "Rosewood Suite",
        capacity: 4,
        accessibility_features: ["Step-free"],
        area: "Mandap Front",
      },
      {
        id: "t_3",
        name: "Sangeet Verandah",
        capacity: 4,
        accessibility_features: [],
        area: "Sangeet Lawn",
      },
      {
        id: "t_4",
        name: "Lotus Courtyard",
        capacity: 4,
        accessibility_features: ["Quiet seating", "Step-free", "Near exit"],
        area: "Quiet Courtyard",
      },
    ],
    must_sit_together: [
      ["g_2", "g_3"],
      ["g_4", "g_5"],
    ],
    must_sit_apart: [["g_7", "g_10"]],
    config: { ...DEFAULT_SOLVER_CONFIG },
    latestResult: null,
    manualAssignments: null,
    latestValidation: null,
  };
}
