// Backend API configuration. Every call from the UI goes through these.

// Empty string = same origin as the page (used when a reverse proxy serves the
// frontend and the API together). Unset = local development backend.
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export const API_PATHS = {
  health: "/health",
  login: "/api/v1/auth/login",
  refresh: "/api/v1/auth/refresh",
  logout: "/api/v1/auth/logout",
  me: "/api/v1/auth/me",
  officeSettings: "/api/v1/office-settings",
  calls: "/api/v1/calls",
  followUpTasks: "/api/v1/follow-up-tasks",
  users: "/api/v1/users",
  auditLogs: "/api/v1/users/audit-logs",
  changePassword: "/api/v1/auth/change-password",
} as const;

// Pages of this app.
export const APP_ROUTES = {
  login: "/login",
  dashboard: "/dashboard",
  admin: "/admin",
  adminUsers: "/admin/users",
  changePassword: "/change-password",
  profile: "/profile",
} as const;

// Query string used to tell the sign-in page why the user was sent back.
export const LOGIN_REDIRECT = {
  reasonParam: "reason",
  sessionExpired: "expired",
  idle: "idle",
  passwordUpdated: "password-updated",
} as const;

export const LOGIN_URL_SESSION_EXPIRED = `${APP_ROUTES.login}?${LOGIN_REDIRECT.reasonParam}=${LOGIN_REDIRECT.sessionExpired}`;
export const LOGIN_URL_IDLE = `${APP_ROUTES.login}?${LOGIN_REDIRECT.reasonParam}=${LOGIN_REDIRECT.idle}`;
export const LOGIN_URL_PASSWORD_UPDATED = `${APP_ROUTES.login}?${LOGIN_REDIRECT.reasonParam}=${LOGIN_REDIRECT.passwordUpdated}`;

export const SESSION_STORAGE_KEYS = {
  accessToken: "dental.accessToken",
  refreshToken: "dental.refreshToken",
} as const;

export const HTTP_STATUS = {
  noContent: 204,
  unauthorized: 401,
} as const;

export const ERROR_MESSAGES = {
  requestFailed: "The request could not be completed.",
  sessionExpired: "Your session has expired. Please log in again.",
  idleLogout: "You were signed out after 30 minutes of inactivity.",
  passwordUpdated:
    "Your password has been updated. Please close this tab and login using your new credentials.",
} as const;
