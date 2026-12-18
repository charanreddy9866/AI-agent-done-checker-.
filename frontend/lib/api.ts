import type {
  ApiToken,
  AuditEvent,
  Dashboard,
  Evidence,
  EvidenceKind,
  Session,
  Status,
  Task,
  TaskInput,
  TaskPage,
  User,
  Verification,
  VerificationSummary,
} from "./types";

const BASE = "/api/v1";
let csrfToken = "";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Turns an API error body into a sentence a person can act on. */
export function errorMessage(status: number, body: unknown): string {
  const detail = typeof body === "object" && body !== null && "detail" in body ? body.detail : undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0] as { loc?: unknown[]; msg?: string };
    const field = loc?.filter((part) => typeof part === "string" && part !== "body").join(" ");
    return `${field ? `${field.replaceAll("_", " ")}: ` : ""}${(msg ?? "Not valid").replace(/^Value error, /, "")}`;
  }
  return `The server answered with an error (${status}). Try again.`;
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The server cannot be reached. Check your connection and try again.");
  }
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, data));
  return data as T;
}

async function session(request: Promise<Session>): Promise<User> {
  const result = await request;
  csrfToken = result.csrf_token;
  return result.user;
}

const id = encodeURIComponent;

export const api = {
  me: () => session(call("GET", "/auth/me")),
  login: (email: string, password: string) => session(call("POST", "/auth/login", { email, password })),
  register: (email: string, password: string) => session(call("POST", "/auth/register", { email, password })),
  logout: () => call<void>("POST", "/auth/logout"),
  tokens: () => call<ApiToken[]>("GET", "/auth/tokens"),
  createToken: (name: string) => call<ApiToken & { token: string }>("POST", "/auth/tokens", { name }),
  deleteToken: (token: string) => call<void>("DELETE", `/auth/tokens/${id(token)}`),

  dashboard: () => call<Dashboard>("GET", "/dashboard"),
  tasks: (filter: { q: string; status: Status | ""; page: number }) => {
    const query = new URLSearchParams({ page: String(filter.page) });
    if (filter.q) query.set("q", filter.q);
    if (filter.status) query.set("status", filter.status);
    return call<TaskPage>("GET", `/tasks?${query}`);
  },
  task: (task: string) => call<Task>("GET", `/tasks/${id(task)}`),
  createTask: (input: TaskInput) => call<Task>("POST", "/tasks", input),
  updateTask: (task: string, input: TaskInput) => call<Task>("PATCH", `/tasks/${id(task)}`, input),
  deleteTask: (task: string) => call<void>("DELETE", `/tasks/${id(task)}`),
  suggest: (description: string, expected_outcome: string) =>
    call<{ source: "rules" | "ai"; criteria: string[] }>("POST", "/criteria/suggest", {
      description,
      expected_outcome,
    }),
  submitResult: (task: string, agent_name: string, agent_response: string) =>
    call<Task>("PUT", `/tasks/${id(task)}/result`, { agent_name, agent_response }),

  addText: (task: string, kind: EvidenceKind, name: string, content: string) =>
    call<Evidence>("POST", `/tasks/${id(task)}/evidence`, { kind, name, content }),
  addUrl: (task: string, name: string, url: string) =>
    call<Evidence>("POST", `/tasks/${id(task)}/evidence/url`, { name, url }),
  upload: (task: string, kind: EvidenceKind, file: File) => {
    const form = new FormData();
    form.set("kind", kind);
    form.set("file", file);
    return call<Evidence>("POST", `/tasks/${id(task)}/evidence/upload`, form);
  },
  deleteEvidence: (task: string, evidence: string) =>
    call<void>("DELETE", `/tasks/${id(task)}/evidence/${id(evidence)}`),
  evidenceLink: (task: string, evidence: string) =>
    `${BASE}/tasks/${id(task)}/evidence/${id(evidence)}/content`,

  verify: (task: string) => call<Verification>("POST", `/tasks/${id(task)}/verify`),
  history: (task: string) => call<VerificationSummary[]>("GET", `/tasks/${id(task)}/verifications`),
  verification: (verification: string) => call<Verification>("GET", `/verifications/${id(verification)}`),
  exportLink: (verification: string, format: "json" | "pdf") =>
    `${BASE}/verifications/${id(verification)}/export?format=${format}`,

  users: () => call<User[]>("GET", "/admin/users"),
  updateUser: (user: string, change: { role?: string; is_active?: boolean }) =>
    call<User>("PATCH", `/admin/users/${id(user)}`, change),
  audit: () => call<AuditEvent[]>("GET", "/admin/audit"),
};

export const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : "Something went wrong. Try again.";
