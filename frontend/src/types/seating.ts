export type SolverStatus =
  | "success"
  | "infeasible"
  | "invalid_input"
  | "no_solution_found_within_search_budget";

export interface Guest {
  id: string;
  name: string;
  family_group: string | null;
  accessibility_requirements: string[];
  preferred_table_id: string | null;
  preferred_area: string | null;
  allowed_table_ids: string[] | null;
  excluded_table_ids: string[];
}

export interface Table {
  id: string;
  name: string;
  capacity: number;
  accessibility_features: string[];
  area: string | null;
}

export interface SolverConfig {
  max_restarts: number;
  max_local_search_steps: number;
  max_exact_search_nodes: number;
  time_budget_ms: number;
  seed: number | null;
  family_split_penalty: number;
  family_isolated_penalty: number;
  preferred_table_penalty: number;
  preferred_area_penalty: number;
}

export interface SeatingProblemPayload {
  guests: Guest[];
  tables: Table[];
  must_sit_together: string[][];
  must_sit_apart: string[][];
}

export interface SolveRequest extends SeatingProblemPayload {
  config?: SolverConfig | null;
}

export interface HardConstraintViolation {
  constraint_type: string;
  message: string;
  guest_ids: string[];
  table_id: string | null;
}

export interface SoftPreferenceSummary {
  total_penalty: number;
  max_possible_penalty: number;
  family_group_splits: number;
  family_groups_kept_together: number;
  total_family_groups: number;
  preferred_table_satisfied: number;
  preferred_table_total: number;
  preferred_area_satisfied: number;
  preferred_area_total: number;
  details: string[];
}

export interface SolveResponse {
  status: SolverStatus;
  assignments: Record<string, string>;
  table_assignments: Record<string, string[]>;
  optimization_score: number;
  execution_time_ms: number;
  hard_constraint_violations: HardConstraintViolation[];
  soft_preference_summary: SoftPreferenceSummary | null;
  warnings: string[];
  explanation: string;
}

export interface ValidateRequest {
  problem: SeatingProblemPayload;
  assignments: Record<string, string>;
}

export interface ValidateResponse {
  is_valid: boolean;
  status: "valid" | "invalid" | "invalid_input";
  execution_time_ms: number;
  violations: HardConstraintViolation[];
  warnings: string[];
  errors: string[];
  explanation: string;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
}

export type BackendConnectionState =
  | { status: "checking" }
  | { status: "connected"; health: HealthResponse }
  | { status: "unavailable"; message: string };

export type AppSection =
  | "overview"
  | "guests"
  | "tables"
  | "planner"
  | "arrangement";

export interface WorkspaceState {
  guests: Guest[];
  tables: Table[];
  must_sit_together: string[][];
  must_sit_apart: string[][];
  config: SolverConfig;
  latestResult: SolveResponse | null;
  manualAssignments: Record<string, string> | null;
  latestValidation: ValidateResponse | null;
}

export const DEFAULT_SOLVER_CONFIG: SolverConfig = {
  max_restarts: 25,
  max_local_search_steps: 500,
  max_exact_search_nodes: 20000,
  time_budget_ms: 2000,
  seed: 42,
  family_split_penalty: 4,
  family_isolated_penalty: 1.5,
  preferred_table_penalty: 3,
  preferred_area_penalty: 2,
};

export const COMMON_ACCESSIBILITY_OPTIONS = [
  "Wheelchair",
  "Step-free",
  "Quiet seating",
  "Near exit",
] as const;
