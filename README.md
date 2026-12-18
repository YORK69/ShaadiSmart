# ShaadiSmart

**ShaadiSmart** is an intelligent Indian wedding seating planner and constraint optimization engine built for **AWS Winter Hacks 2026**. It pairs a Python heuristic seating solver and FastAPI backend with a traditional Indian wedding stationery-inspired React UI, with opt-in local AWS Lambda execution via AWS SAM CLI and Docker.

> **Important Note on AWS Execution:** ShaadiSmart currently runs its AWS Lambda solver **locally** via AWS SAM CLI (`sam local start-lambda`) and Docker emulation. No AWS cloud resources (cloud Lambda, API Gateway, DynamoDB, Cognito, or AWS Amplify) are deployed by this repository.

---

## Table of Contents

1. [Problem Statement & Target Users](#1-problem-statement--target-users)
2. [How ShaadiSmart Solves the Problem](#2-how-shaadismart-solves-the-problem)
3. [Implemented Features & Scope Boundaries](#3-implemented-features--scope-boundaries)
4. [Technology Stack](#4-technology-stack)
5. [Architecture](#5-architecture)
6. [Seating Optimization Algorithm](#6-seating-optimization-algorithm)
7. [Benchmark Results (50 to 500 Guests)](#7-benchmark-results-50-to-500-guests)
8. [AWS SAM Local Execution](#8-aws-sam-local-execution)
9. [Windows Local Setup & Installation](#9-windows-local-setup--installation)
10. [API Reference](#10-api-reference)
11. [Testing & Verification](#11-testing--verification)
12. [Limitations & Future Work](#12-limitations--future-work)
13. [Project Structure](#13-project-structure)
14. [Hackathon Context & Credits](#14-hackathon-context--credits)

---

## 1. Problem Statement & Target Users

Indian weddings often host 150 to 500+ guests across multi-generational families, close friend circles, VIP relatives, and guests with accessibility needs. Planning table seating manually in spreadsheets quickly becomes error-prone: keeping one pair together accidentally separates another family, violates a table's wheelchair accessibility requirement, exceeds table capacity, or places guests with interpersonal conflicts at the same table.

**Target users:**
- Families and couples coordinating their own sangeet, reception, or mandap dining layouts.
- Wedding planners and hospitality coordinators managing complex table-eligibility, accessibility, and seating constraints without writing code.

---

## 2. How ShaadiSmart Solves the Problem

ShaadiSmart separates **hard rules that must never break** from **soft preferences that should be respected as much as possible**:

- **Hard Constraints (Strictly Enforced):**
  1. Every guest is assigned to exactly one table.
  2. No table exceeds its seat capacity.
  3. All `must_sit_together` guests (directly or transitively connected) share the same table.
  4. `must_sit_apart` pairs never share a table.
  5. Guest accessibility requirements (for example, `wheelchair`, `step_free`, `quiet`) must be a subset of the assigned table's features.
  6. Per-guest `allowed_table_ids` and `excluded_table_ids` eligibility rules are respected.
- **Soft Preferences (Penalty-Minimized):**
  - Keeping members of the same `family_group` consolidated across fewer tables (`family_split_penalty`, `family_isolated_penalty`).
  - Seating guests at their `preferred_table_id` (`preferred_table_penalty`).
  - Seating guests in their `preferred_area` (`preferred_area_penalty`).
- **Independent Verification:** Every returned arrangement passes an independent hard-constraint validator (`validate_arrangement`) before `success` is ever reported.

---

## 3. Implemented Features & Scope Boundaries

### Implemented
- **Five-step React workspace:** Overview, Guests, Tables, Seating Planner, and Final Arrangement.
- **Guest & Table management:** Add/edit/delete guests and tables, search/filter guests, assign family groups, set accessibility requirements/features, define venue areas, and load a built-in sample wedding workspace.
- **Constraint builder:** Plain-language constraint configuration (`Keep these guests together`, `Keep these guests apart`) plus optional solver tuning and penalty weights.
- **Custom visual seating diagrams:** Interactive table-by-table SVG round-table diagrams showing occupancy and seated guests.
- **Manual post-solve editing & re-validation:** Reassign individual guests to different tables directly in Final Arrangement and validate edits against `POST /validate`.
- **Browser persistence & portability:** Automatic `localStorage` persistence (`shaadismart_workspace_v1`) and JSON workspace import/export.
- **Stateless FastAPI layer (`backend/api/`):** Exposes `GET /health`, `POST /solve`, and `POST /validate` with strict Pydantic v2 validation and CORS for local Vite origins.
- **Pure-stdlib Python solver (`backend/solver/`):** Runs identically in-process (`local` mode) or inside a local Docker Lambda container (`lambda` mode via AWS SAM CLI + `boto3`).

### Current Scope Boundaries (Not Implemented)
- No persistent database, user accounts, or multi-user authentication.
- No live AWS cloud deployment (`template.yaml` targets local SAM emulation; cloud deployment is future work).
- Heuristic optimization does not guarantee a mathematically global optimum for large instances (details in Section 6 and Section 12).

---

## 4. Technology Stack

| Layer | Technologies Used |
| --- | --- |
| **Frontend** | React 19, TypeScript 5.7, Vite 6, Tailwind CSS v4 (`@tailwindcss/vite`), Lucide React |
| **Backend API** | Python (tested locally on 3.14.6), FastAPI, Pydantic v2, Uvicorn, HTTPX |
| **Optimization Engine** | Pure Python standard library (`dataclasses`, `random`, `time`, `math`) — zero external solver libraries |
| **Local AWS Integration** | `boto3` (`1.35+`), AWS SAM CLI, Docker (`public.ecr.aws/lambda/python:3.13-rapid-x86_64`), `python3.13` Lambda runtime |
| **Testing & Benchmarking** | `pytest`, FastAPI `TestClient`, custom reproducible benchmark harness (`backend/scripts/benchmark_solver.py`) |

---

## 5. Architecture

ShaadiSmart uses a decoupled frontend, stateless API layer, and self-contained solver engine. In default mode (`SHAADISMART_EXECUTION_MODE=local`), FastAPI executes `backend/solver` directly in-process. When `SHAADISMART_EXECUTION_MODE=lambda` is enabled, FastAPI invokes `ShaadiSmartSolverFunction` through `boto3` against the local AWS SAM endpoint (`http://127.0.0.1:3001`), running the exact same pure-stdlib solver inside a local Docker Lambda runtime.

```mermaid
flowchart LR
    U["Planner Browser (React + Vite :5173)<br/>localStorage + JSON Import/Export"] -->|HTTP JSON| API["FastAPI Backend (:8000)<br/>Schemas + CORS + Independent Validation"]

    API -->|"mode = local (default)"| S1["In-Process Solver<br/>backend/solver/"]
    API -->|"mode = lambda (opt-in)<br/>boto3 local SigV4"| SAM["AWS SAM Local Endpoint (:3001)<br/>Docker: python3.13 Lambda Container"]
    SAM --> LH["backend/lambda_handler.py<br/>Pure-Stdlib Adapter"]
    LH --> S2["Packaged Solver<br/>backend/solver/"]
```

---

## 6. Seating Optimization Algorithm

The solver pipeline in `backend/solver/` prioritizes hard-constraint correctness and clear infeasibility reporting over ad-hoc heuristics:

1. **Input Validation (`validation.py`):** Checks non-empty unique guest and table IDs, positive integer table capacities, valid constraint references, non-string collections, and finite/non-negative/integer `SolverConfig` fields. Invalid inputs return `status="invalid_input"` cleanly.
2. **Union-Find Grouping (`union_find.py`):** Uses path compression and union-by-rank to transitively merge `must_sit_together` guests into atomic seating units (`_SeatingUnit`) and computes each unit's intersection of eligible tables.
3. **Conflict Graph & Static Feasibility Checks (`optimizer.py`):** Maps `must_sit_apart` pairs onto unit-level conflict edges. Immediately proves `status="infeasible"` when a forced-together unit contains conflicting guests, total capacity is smaller than total guests, a unit exceeds the largest eligible table, or a conflict clique requires more distinct tables than exist in its combined eligible tables.
4. **Constrained-First Greedy Initial Allocation (`_greedy_construct`):** Sorts units by fewest eligible tables, highest conflict degree, and largest unit size, then assigns each unit to a conflict-free eligible table that minimizes immediate preference/family penalties.
5. **Randomized Restarts (`max_restarts=25`):** Restart `0` runs deterministically; restarts `1..N` perturb unit ordering and candidate table tie-breaking using a seeded PRNG (`seed=42` default) to explore alternative basins.
6. **Incremental Local Search (`_improve_with_local_search`, `scoring.py`):** Reduces soft-preference penalties using valid single-unit moves and two-unit swaps evaluated against `LocalSearchScorer` (maintaining incremental per-family table counts without recomputing the entire arrangement on each candidate check). Uses exhaustive best-improvement for `<= 25` units and sweep-based first-improvement for larger instances, bounded by `max_local_search_steps=500` and `time_budget_ms=2000.0`.
7. **Bounded Exact Search Fallback (`_bounded_exact_search`):** When greedy restarts cannot find any valid placement, the solver runs MRV + forward-checking backtracking capped by `max_exact_search_nodes=20000` and the time deadline. Exhausting all branches proves `status="infeasible"`; hitting the node or time cap honestly returns `status="no_solution_found_within_search_budget"` instead of claiming impossibility.
8. **Independent Final Validation (`validate_arrangement`):** Re-verifies every guest, table capacity, must-sit-together unit, must-sit-apart pair, accessibility match, and table allow/exclude rule on the final assignment map before returning `status="success"`. When running in `lambda` mode, FastAPI performs this check a second time on the Lambda response payload.

> **Optimization Guarantee Note:** The solver uses heuristic search (greedy construction, randomized restarts, and bounded local search) paired with exact bounded backtracking for feasibility fallback. It guarantees **zero hard-constraint violations** for every `success` result, but it **does not guarantee a globally optimal soft-preference score**.

---

## 7. Benchmark Results (50 to 500 Guests)

The largest scenario tested in this repository is **500 guests**. Synthetic datasets are generated deterministically by `backend/scripts/benchmark_solver.py` using `SolverConfig` defaults (`time_budget_ms=2000.0`, `max_restarts=25`, `max_local_search_steps=500`, `max_exact_search_nodes=20000`) across three controlled seeds (`101`, `202`, `303`). Each synthetic wedding uses banquet tables of 8, 10, or 12 seats (~12% spare capacity), four venue areas, accessibility needs on ~12% of guests, family groups of 4–10, together groups covering ~16% of guests, and apart pairs equal to ~8% of guest count, verified feasible via `validate_arrangement` before solving.

### Reconciling Phase 5 Baseline vs. Current Post-Optimization Solver (`benchmark_solver.py`)

In Phase 5 (commit `552e198`), `LocalSearchScorer` added incremental penalty deltas and sweep-based first-improvement local search without altering hard constraints or the `2000.0 ms` time budget:

| Guests | Tables (Seats) | Together / Apart | Pre-Opt Phase 5 Avg Time (ms) | Current Avg Solver Time (ms) | Current Min / Max Time (ms) | Valid Success | Avg Score (0–100) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **50** | 6 (64 seats) | 4 / 4 | 553 | 106.04 | 105.40 / 107.30 | 3 / 3 | 93.79 |
| **150** | 17 (168 seats) | 10 / 12 | 2001 | 909.78 | 823.71 / 1017.72 | 3 / 3 | 87.44 |
| **300** | 34 (340 seats) | 21 / 24 | 2001 | 2001.31 | 2000.91 / 2001.86 | 3 / 3 | 85.33 |
| **500** | 58 (560 seats) | 34 / 40 | 2003 | 2001.78 | 2001.58 / 2002.09 | 3 / 3 | 83.35 |

**Per-seed scores (`benchmark_solver.py`, current repository):**
- **50 guests:** `93.46` (`101`), `94.44` (`202`), `93.46` (`303`)
- **150 guests:** `87.70` (`101`), `87.60` (`202`), `87.02` (`303`)
- **300 guests:** `86.13` (`101`), `85.53` (`202`), `84.32` (`303`)
- **500 guests:** `83.28` (`101`), `83.39` (`202`), `83.38` (`303`)

**Why timings and scores behave this way:**
- **50 & 150 guests:** Incremental delta evaluation removed full-plan penalty recomputation on every candidate move/swap, allowing all restarts and local-search sweeps to complete well before the `2000.0 ms` limit (`553 ms -> 106.04 ms` for 50 guests; `2001 ms -> 909.78 ms` for 150 guests).
- **300 & 500 guests:** Even with faster scoring, 25 restarts paired with two-unit swap sweeps typically reach the `2000.0 ms` time limit while continuing to explore and improve candidate arrangements, keeping wall time bounded near ~2 seconds.

### Real AWS SAM Local Docker End-to-End Verification (`seed=101`, `127.0.0.1:3001`)

Measured through `FastAPI (lambda mode) -> boto3 -> AWS SAM Local Docker (python3.13)` followed by independent validation via `POST /validate`:

| Guests | Tables | Solver Status | Assigned Guests | Independent Validation | Solver Time (ms) | End-to-End Wall Time (ms) | Score (0–100) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **150** | 17 | `success` | 150 / 150 | PASS (0 violations) | 706.78 | 2540.04 | 87.70 |
| **300** | 34 | `success` | 300 / 300 | PASS (0 violations) | 2001.60 | 3849.31 | 86.13 |
| **500** | 58 | `success` | 500 / 500 | PASS (0 violations) | 2001.45 | 3842.25 | 83.68 |

*Note on host vs. Docker differences (`seed=101`):* At 150 guests (which finishes under budget), host Python `3.14.6` (`1017.72 ms`) and the SAM `python3.13` Docker image (`706.78 ms`) differ in raw runtime speed/CPU conditions while reaching the exact same deterministic score (`87.70`). At 500 guests, both reach the `2000.0 ms` wall-clock deadline (`time.perf_counter()`), so the number of local-search swaps completed before cutoff differs slightly (`83.28` on host vs. `83.68` in Docker).

---

## 8. AWS SAM Local Execution

`template.yaml` defines `ShaadiSmartSolverFunction`:
- **Runtime:** `python3.13` (`Timeout: 10`, `MemorySize: 256`)
- **CodeUri:** `backend/` with `backend/.samignore` excluding `api/`, `tests/`, `scripts/`, and `requirements.txt`
- **Handler:** `lambda_handler.lambda_handler` (depends strictly on Python stdlib + `backend/solver/`)

`backend/api/lambda_client.py` configures `boto3` using environment variables:

| Environment Variable | Default | Purpose |
| --- | --- | --- |
| `SHAADISMART_EXECUTION_MODE` | `local` | Set to `lambda` to route `POST /solve` to the SAM local endpoint |
| `SHAADISMART_LAMBDA_ENDPOINT_URL` | `http://127.0.0.1:3001` | Local SAM Lambda URL (empty value is rejected with HTTP `503`) |
| `SHAADISMART_LAMBDA_FUNCTION_NAME` | `ShaadiSmartSolverFunction` | Target SAM function name |
| `SHAADISMART_LAMBDA_REGION` | `ap-south-1` | Region configured on the `boto3` client |
| `SHAADISMART_LAMBDA_TIMEOUT_SECONDS` | `15.0` | HTTP read timeout for `boto3` Lambda calls |

Because SAM Local requires non-empty AWS SigV4 credentials when `boto3` signs local requests, `lambda_client.py` passes placeholder values (`local-sam-key` / `local-sam-secret`) that only target the configured local endpoint and do not grant access to any AWS account.

---

## 9. Windows Local Setup & Installation

### Prerequisites
- **Python 3.11+** (verified on Python `3.14.6`)
- **Node.js 20+** and **npm**
- **Optional (for SAM Local Lambda mode only):** Docker Desktop (WSL 2 engine running) and AWS SAM CLI (`sam`)

### Option A: Standard Local Mode (FastAPI In-Process Solver + React)

1. **Clone the repository and enter the project directory:**
   ```powershell
   git clone https://github.com/YORK69/ShaadiSmart.git
   cd ShaadiSmart
   ```
2. **Create a Python virtual environment and install backend dependencies:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend\requirements.txt
   ```
3. **Start the FastAPI backend (Terminal 1):**
   ```powershell
   uvicorn api.main:app --app-dir backend --reload
   ```
   The API listens at `http://127.0.0.1:8000` (interactive docs at `http://127.0.0.1:8000/docs`).
4. **Configure and start the React frontend (Terminal 2):**
   ```powershell
   cd frontend
   Copy-Item .env.example .env.local
   npm install
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

### Option B: Local AWS SAM Lambda Mode (React -> FastAPI -> boto3 -> Docker Lambda)

Ensure Docker Desktop is running, then launch all three processes:

1. **Start the local SAM Lambda emulator (Terminal 1, from repo root):**
   ```powershell
   sam local start-lambda -t template.yaml
   ```
   *(If `sam` is not on your `PATH`, run `& 'C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd' local start-lambda -t template.yaml`.)*
2. **Start FastAPI with `lambda` execution mode enabled (Terminal 2, from repo root with venv active):**
   ```powershell
   $env:SHAADISMART_EXECUTION_MODE = "lambda"
   $env:SHAADISMART_LAMBDA_ENDPOINT_URL = "http://127.0.0.1:3001"
   uvicorn api.main:app --app-dir backend --reload
   ```
3. **Start the Vite frontend (Terminal 3):**
   ```powershell
   cd frontend
   npm run dev
   ```

---

## 10. API Reference

FastAPI uses `extra="forbid"` on request schemas so typos and unexpected fields are rejected early.

### `GET /health`
Returns backend availability and version metadata (`200 OK`):
```json
{
  "status": "ok",
  "service": "shaadismart-api",
  "version": "0.1.0"
}
```

### `POST /solve`
Solves a complete seating problem (`guests`, `tables`, `must_sit_together`, `must_sit_apart`, optional `config`).
- **Response (`200 OK` or `422 Unprocessable Entity`):**
  - Domain/config `invalid_input` returns HTTP `422` with the `SolveResponse` shape below; malformed JSON or Pydantic schema errors (including unknown fields rejected via `extra="forbid"`) return HTTP `422` with `{"detail": [...]}`.
  - `status`: `"success"` | `"infeasible"` | `"invalid_input"` | `"no_solution_found_within_search_budget"`
  - `assignments`: `dict[guest_id, table_id]`
  - `table_assignments`: `dict[table_id, list[guest_id]]`
  - `optimization_score`: `0.0`–`100.0`
  - `execution_time_ms`: solver execution duration in milliseconds
  - `hard_constraint_violations`: list of violations (always `[]` when `status == "success"`)
  - `soft_preference_summary`: breakdown of `total_penalty`, `max_possible_penalty`, `family_group_splits`, `family_groups_kept_together`, `total_family_groups`, `preferred_table_satisfied`, `preferred_table_total`, `preferred_area_satisfied`, `preferred_area_total`, and `details`
  - `warnings` and human-readable `explanation`
- **Lambda Mode Error Codes:** Returns `503` if the SAM endpoint is unreachable or `SHAADISMART_LAMBDA_ENDPOINT_URL` is blank, `502` on malformed/client Lambda errors, and `500` if an invalid configuration mode is set or a returned `success` result fails independent validation.

### `POST /validate`
Independently checks a proposed `assignments` mapping (`dict[guest_id, table_id]`) against a `problem` specification:
- **Response (`200 OK` or `422` when `problem` itself is invalid):**
  - `is_valid`: boolean
  - `status`: `"valid"` | `"invalid"` | `"invalid_input"`
  - `execution_time_ms`, `violations`, `warnings`, `errors`, and `explanation`.

---

## 11. Testing & Verification

Run all verification commands from the repository root (assuming backend Python dependencies and frontend Node packages are installed):

```powershell
# 1. Run complete backend test suite (solver, validation, API, Lambda handler & integration)
python -m pytest backend/tests -v

# 2. Run reproducible solver benchmarks (50, 150, 300, 500 guests x 3 seeds)
python backend/scripts/benchmark_solver.py

# 3. Validate AWS SAM template
sam validate -t template.yaml --lint

# 4. Run frontend TypeScript typecheck and production build
Set-Location frontend
npm run typecheck
npm run build
```

You can also invoke the Lambda container directly for a quick one-shot smoke test without FastAPI:
```powershell
'{"guests":[{"id":"g1","name":"Aarav"},{"id":"g2","name":"Diya"}],"tables":[{"id":"t1","name":"Mandap","capacity":2}],"must_sit_together":[["g1","g2"]]}' | sam local invoke ShaadiSmartSolverFunction -t template.yaml -e -
```

---

## 12. Limitations & Future Work

- **Heuristic Optimality:** Greedy restarts and time-bounded local search yield strong solutions quickly but do not guarantee the global minimum soft-preference penalty on large weddings (`300`–`500+` guests).
- **Fixed Default Search Budget:** Default `time_budget_ms=2000.0` caps optimization runtime at ~2 seconds; very dense constraint graphs above 500 guests may require larger budgets or tuned restart parameters.
- **No Persistent Cloud Storage:** Workspace data lives in browser `localStorage` and JSON files rather than a backend database.
- **Local-Only AWS Integration:** Phase 6 validates Lambda packaging and `boto3` integration strictly through local SAM/Docker emulation; deploying a production serverless stack (e.g., SAM deployment with IAM authentication and cloud persistence) remains future work.
- **Packaging Note for Future `sam build`:** Because `template.yaml` points `CodeUri` to `backend/` (which contains FastAPI/boto3 requirements for the local API server) and host Python (`3.14`) differs from Lambda `python3.13`, `sam local start-lambda` and `sam local invoke` run directly with `backend/.samignore`, whereas future cloud packaging with `sam build` should use `--use-container` with a dedicated solver build manifest.

---

## 13. Project Structure

```text
ShaadiSmart/
├── README.md                         # Project documentation
├── template.yaml                     # AWS SAM template for ShaadiSmartSolverFunction (python3.13)
├── LICENSE                           # MIT License
├── .gitignore
├── docs/                             # Documentation directory
├── backend/
│   ├── .samignore                    # Excludes API, tests, scripts, and dev requirements from Lambda
│   ├── lambda_handler.py             # Pure-stdlib AWS Lambda entrypoint (solve & validate)
│   ├── requirements.txt              # FastAPI, Pydantic, Uvicorn, HTTPX, boto3, pytest
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app, CORS, local/lambda routing, defense-in-depth checks
│   │   ├── schemas.py                # Strict Pydantic request/response schemas & domain converters
│   │   └── lambda_client.py          # boto3 wrapper for SAM Local endpoint invocations
│   ├── solver/
│   │   ├── __init__.py
│   │   ├── models.py                 # Dataclasses & SolverStatus enum
│   │   ├── union_find.py             # Path-compressed Union-Find for must-sit-together groups
│   │   ├── validation.py             # Input validation & independent arrangement verifier
│   │   ├── scoring.py                # Soft-preference summary & incremental LocalSearchScorer
│   │   └── optimizer.py              # Conflict graph, greedy restarts, local search, bounded backtracking
│   ├── scripts/
│   │   └── benchmark_solver.py       # Reproducible benchmark suite (50, 150, 300, 500 guests)
│   └── tests/
│       ├── conftest.py
│       ├── test_solver.py            # Solver unit & invariant tests
│       ├── test_validation.py        # Input & hard-constraint validation tests
│       ├── test_api.py               # FastAPI local & lambda-mode integration tests
│       └── test_lambda.py            # Pure-stdlib Lambda handler & schema parity tests
└── frontend/
    ├── .env.example                  # Default VITE_API_BASE_URL=http://127.0.0.1:8000
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx                   # State management, localStorage sync, backend API calls
        ├── main.tsx
        ├── index.css
        ├── vite-env.d.ts
        ├── api/client.ts             # Typed HTTP client for /health, /solve, /validate
        ├── constants/imagery.ts      # Curated Wikimedia Commons Indian wedding imagery references
        ├── types/seating.ts          # TypeScript interfaces matching backend schemas
        ├── utils/storage.ts          # localStorage persistence, sample workspace, JSON import/export
        ├── components/               # Layout, TableDiagram SVG renderer, EditorialPhoto, Ornament
        └── views/                    # OverviewView, GuestsView, TablesView, SeatingPlannerView, FinalArrangementView
```

---

## 14. Hackathon Context & Credits

- **Event:** AWS Winter Hacks 2026
- **Author:** Soham Bhawari (MIT License — see [LICENSE](LICENSE))
- **Imagery Attribution:** Editorial Indian wedding photographs displayed in the frontend are loaded from Wikimedia Commons (attributed in `frontend/src/constants/imagery.ts`).
