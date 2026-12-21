// Typed client for the backend API. Handles the bearer token and a single
// automatic refresh when the access token has expired.

import {
  API_BASE_URL,
  API_PATHS,
  ERROR_MESSAGES,
  HTTP_STATUS,
  SESSION_STORAGE_KEYS,
} from "@/lib/api-constants";
import type {
  Call,
  FollowUpTask,
  OfficeSettings,
  PeriodQuery,
  AuditLogEntry,
  ClinicRole,
  ClinicUser,
  Profile,
  SessionResponse,
  TemporaryPasswordResponse,
  TaskStatusHistoryEntry,
} from "@/lib/api-types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// ---------------------------------------------------------------- tokens --

function readStorage(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string | null) {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    // Storage unavailable (private mode): the session lasts until reload.
  }
}

export function hasStoredSession(): boolean {
  return readStorage(SESSION_STORAGE_KEYS.accessToken) !== null;
}

function storeSession(session: SessionResponse) {
  writeStorage(SESSION_STORAGE_KEYS.accessToken, session.access_token);
  writeStorage(SESSION_STORAGE_KEYS.refreshToken, session.refresh_token);
}

export function clearSession() {
  writeStorage(SESSION_STORAGE_KEYS.accessToken, null);
  writeStorage(SESSION_STORAGE_KEYS.refreshToken, null);
}

// ------------------------------------------------------- login notice --

// One-shot "calls since your last login" notice, kept in memory only — never
// in localStorage, so it cannot survive a sign-out, a second device or a
// shared computer. The landing page takes it once; anything after that
// (period changes, data refreshes, navigating between /dashboard and /admin)
// must not show it again.
export type LoginNotice = {
  previousLastLoginAt: string | null;
  callsSinceLastLogin: number;
};

let loginNotice: LoginNotice | null = null;

export function setLoginNotice(notice: LoginNotice | null) {
  loginNotice = notice;
}

export function takeLoginNotice(): LoginNotice | null {
  const notice = loginNotice;
  loginNotice = null;
  return notice;
}

// --------------------------------------------------------------- requests --

type RequestOptions = {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  query?: Record<string, string | undefined>;
  authenticated?: boolean;
};

function buildUrl(path: string, query?: RequestOptions["query"]): string {
  const url = new URL(path, API_BASE_URL || window.location.origin);

  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== "") url.searchParams.set(key, value);
  }

  return url.toString();
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = {};

  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  const token = readStorage(SESSION_STORAGE_KEYS.accessToken);
  if (options.authenticated !== false && token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  return fetch(buildUrl(path, options.query), {
    method: options.method ?? "GET",
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
}

let refreshInFlight: Promise<boolean> | null = null;

// Shared so concurrent requests trigger only one refresh.
function refreshSession(): Promise<boolean> {
  refreshInFlight ??= (async () => {
    const refreshToken = readStorage(SESSION_STORAGE_KEYS.refreshToken);
    if (!refreshToken) return false;

    const response = await send(API_PATHS.refresh, {
      method: "POST",
      body: { refresh_token: refreshToken },
      authenticated: false,
    });
    if (!response.ok) return false;

    storeSession((await response.json()) as SessionResponse);
    return true;
  })().finally(() => {
    refreshInFlight = null;
  });

  return refreshInFlight;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options);

  if (
    response.status === HTTP_STATUS.unauthorized &&
    options.authenticated !== false &&
    (await refreshSession())
  ) {
    response = await send(path, options);
  }

  if (!response.ok) {
    if (response.status === HTTP_STATUS.unauthorized && options.authenticated !== false) {
      clearSession();
    }

    const payload = (await response.json().catch(() => null)) as { error?: string } | null;
    throw new ApiError(
      response.status,
      payload?.error ??
        (response.status === HTTP_STATUS.unauthorized
          ? ERROR_MESSAGES.sessionExpired
          : ERROR_MESSAGES.requestFailed)
    );
  }

  if (response.status === HTTP_STATUS.noContent) return undefined as T;
  return (await response.json()) as T;
}

// -------------------------------------------------------------- endpoints --

export async function login(email: string, password: string): Promise<SessionResponse> {
  const session = await request<SessionResponse>(API_PATHS.login, {
    method: "POST",
    body: { email, password },
    authenticated: false,
  });

  storeSession(session);
  return session;
}

export async function logout(): Promise<void> {
  try {
    await request<void>(API_PATHS.logout, { method: "POST" });
  } finally {
    clearSession();
  }
}

export const getMe = () => request<Profile>(API_PATHS.me);

export const getOfficeSettings = () => request<OfficeSettings>(API_PATHS.officeSettings);

export const getCalls = (query: PeriodQuery) =>
  request<Call[]>(API_PATHS.calls, { query });

export const getFollowUpTasks = (query: PeriodQuery) =>
  request<FollowUpTask[]>(API_PATHS.followUpTasks, { query });

export const updateFollowUpTaskStatus = (taskId: number, status: string) =>
  request<FollowUpTask>(`${API_PATHS.followUpTasks}/${taskId}/status`, {
    method: "PATCH",
    body: { status },
  });

export const getTaskHistory = (taskId: number) =>
  request<TaskStatusHistoryEntry[]>(`${API_PATHS.followUpTasks}/${taskId}/history`);

/** Status changes in the reporting period, newest first, across all tasks. */
export const getTaskHistoryInPeriod = (query: PeriodQuery) =>
  request<TaskStatusHistoryEntry[]>(`${API_PATHS.followUpTasks}/history`, { query });

/** Open follow-up tasks whose due date has passed, as of right now. */
export const getOverdueTasks = () =>
  request<FollowUpTask[]>(`${API_PATHS.followUpTasks}/overdue`);

export const checkApiHealth = () =>
  request<{ status: string }>(API_PATHS.health, { authenticated: false });


export const changePassword = (currentPassword: string, newPassword: string) =>
  request<void>(API_PATHS.changePassword, {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
  });

export const getClinicUsers = () => request<ClinicUser[]>(API_PATHS.users);

export const createClinicUser = (body: {
  email: string;
  full_name: string;
  role: ClinicRole;
}) =>
  request<TemporaryPasswordResponse>(API_PATHS.users, { method: "POST", body });

export const updateClinicUser = (
  userId: string,
  body: { full_name?: string; role?: ClinicRole; is_active?: boolean }
) =>
  request<ClinicUser>(`${API_PATHS.users}/${userId}`, { method: "PATCH", body });

export const issueTemporaryPassword = (userId: string) =>
  request<TemporaryPasswordResponse>(`${API_PATHS.users}/${userId}/temporary-password`, {
    method: "POST",
  });

export const getAuditLogs = () => request<AuditLogEntry[]>(API_PATHS.auditLogs);
