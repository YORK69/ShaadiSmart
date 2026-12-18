import type {
  HealthResponse,
  SolveRequest,
  SolveResponse,
  ValidateRequest,
  ValidateResponse,
} from "../types/seating";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export class ApiClientError extends Error {
  readonly statusCode: number | null;
  readonly isNetworkError: boolean;

  constructor(
    message: string,
    options?: { statusCode?: number | null; isNetworkError?: boolean }
  ) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = options?.statusCode ?? null;
    this.isNetworkError = options?.isNetworkError ?? false;
  }
}

function formatFastApiValidationDetail(detail: unknown): string {
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (item && typeof item === "object") {
          const rec = item as Record<string, unknown>;
          const loc = Array.isArray(rec.loc) ? rec.loc.join(".") : "";
          const msg = typeof rec.msg === "string" ? rec.msg : "Invalid value";
          return loc ? `${loc}: ${msg}` : msg;
        }
        return String(item);
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }
  return "The server could not process the request payload.";
}

async function requestJson<T>(
  path: string,
  init: RequestInit,
  options?: { allow422Body?: boolean; timeoutMs?: number }
): Promise<{ status: number; data: T }> {
  const controller = new AbortController();
  const timeoutMs = options?.timeoutMs ?? 15000;
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
    });
  } catch (err) {
    window.clearTimeout(timer);
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError(
        "The request timed out while waiting for the ShaadiSmart backend.",
        { isNetworkError: true }
      );
    }
    throw new ApiClientError(
      `Cannot reach the ShaadiSmart backend at ${API_BASE_URL}. Please ensure the FastAPI server is running.`,
      { isNetworkError: true }
    );
  } finally {
    window.clearTimeout(timer);
  }

  let parsed: unknown = null;
  try {
    parsed = await response.json();
  } catch {
    throw new ApiClientError(
      `Server returned a non-JSON response (HTTP ${response.status}).`,
      { statusCode: response.status }
    );
  }

  if (response.ok) {
    return { status: response.status, data: parsed as T };
  }

  if (
    options?.allow422Body &&
    response.status === 422 &&
    parsed &&
    typeof parsed === "object" &&
    "status" in parsed
  ) {
    return { status: response.status, data: parsed as T };
  }

  if (parsed && typeof parsed === "object" && "detail" in parsed) {
    const detailMsg = formatFastApiValidationDetail(
      (parsed as { detail: unknown }).detail
    );
    throw new ApiClientError(detailMsg, { statusCode: response.status });
  }

  if (
    parsed &&
    typeof parsed === "object" &&
    "explanation" in parsed &&
    typeof (parsed as { explanation: unknown }).explanation === "string"
  ) {
    throw new ApiClientError(
      (parsed as { explanation: string }).explanation,
      { statusCode: response.status }
    );
  }

  throw new ApiClientError(`Request failed with HTTP ${response.status}.`, {
    statusCode: response.status,
  });
}

export async function checkBackendHealth(): Promise<HealthResponse> {
  const { data } = await requestJson<HealthResponse>(
    "/health",
    { method: "GET" },
    { timeoutMs: 4000 }
  );
  return data;
}

export async function solveSeatingApi(
  payload: SolveRequest
): Promise<SolveResponse> {
  const timeoutMs = Math.max(10000, (payload.config?.time_budget_ms ?? 2000) + 5000);
  const { data } = await requestJson<SolveResponse>(
    "/solve",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { allow422Body: true, timeoutMs }
  );
  return data;
}

export async function validateSeatingApi(
  payload: ValidateRequest
): Promise<ValidateResponse> {
  const { data } = await requestJson<ValidateResponse>(
    "/validate",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    { allow422Body: true, timeoutMs: 8000 }
  );
  return data;
}
