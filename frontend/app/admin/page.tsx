"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  getCalls,
  getFollowUpTasks,
  getMe,
  getOfficeSettings,
  getOverdueTasks,
  getTaskHistoryInPeriod,
  hasStoredSession,
  logout,
  takeLoginNotice,
} from "@/lib/api-client";
import type { LoginNotice } from "@/lib/api-client";
import {
  APP_ROUTES,
  HTTP_STATUS,
  LOGIN_URL_SESSION_EXPIRED,
} from "@/lib/api-constants";
import { formatRoleLabel, isOfficeAdmin } from "@/lib/role-label";
import {
  LoginNoticePopup,
  loginNoticeBreakdown,
} from "@/lib/login-notice-popup";
import { IdleLogoutWarning, useIdleLogout } from "@/lib/use-idle-logout";
import type {
  Call,
  FollowUpTask,
  Period,
  PeriodQuery,
  Profile,
  TaskStatusHistoryEntry,
} from "@/lib/api-types";

// Office-admin overview. Same styling system as the front-desk dashboard
// (navy header, paper background, serif headings, teal accent); the numbers
// are computed live from the same endpoints the front desk uses, plus two
// admin-only endpoints for the staff-activity and overdue panels.
const TIME_ZONE = "America/Toronto";
const SERIF_CLASS = "font-[family-name:var(--font-display)]";
const FOCUS_CLASS =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B5F59]";

// Simple redraw of the Digital Orbit mark (two crossing orbit rings and a
// sparkle). Mirrors frontend/app/dashboard/page.tsx; replace with the real
// logo asset when available.
function ToothMark({ stroke = "#8DB8FF" }: { stroke?: string }) {
  return (
    <svg
      width="30"
      height="30"
      viewBox="0 0 48 48"
      fill="none"
      aria-hidden="true"
    >
      <ellipse
        cx="24"
        cy="24"
        rx="20"
        ry="8"
        stroke={stroke}
        strokeWidth="2"
        transform="rotate(-30 24 24)"
      />
      <ellipse
        cx="24"
        cy="24"
        rx="20"
        ry="8"
        stroke={stroke}
        strokeWidth="2"
        transform="rotate(30 24 24)"
      />
      <path
        d="M24 15 L26.2 21.8 L33 24 L26.2 26.2 L24 33 L21.8 26.2 L15 24 L21.8 21.8 Z"
        fill="#C2D8FF"
      />
    </svg>
  );
}

// --------------------------------------------------
// Normalization (mirrors the front-desk dashboard)
// --------------------------------------------------

function normalize(value: string | null | undefined) {
  return (value || "").toLowerCase().trim();
}

function isToDoTask(status: string) {
  return ["new", "to-do", "todo"].includes(normalize(status));
}

function isInProgressTask(status: string) {
  return normalize(status) === "in progress";
}

function isCompleteTask(status: string) {
  return normalize(status) === "complete";
}

// Saket's five purpose categories. Anything else — general_inquiry, other,
// billing, callback_request, spam, and calls with no answer captured —
// lands in Others, as in the mockup.
type PurposeCategory =
  | "Appointment request"
  | "Reschedule Requests"
  | "Cancellation requests"
  | "Emergencies"
  | "Others";

function purposeCategory(purpose: string | null | undefined): PurposeCategory {
  switch (normalize(purpose)) {
    case "appointment_request":
      return "Appointment request";
    case "rescheduling":
      return "Reschedule Requests";
    case "cancellation":
      return "Cancellation requests";
    case "emergency":
      return "Emergencies";
    default:
      return "Others";
  }
}

// --------------------------------------------------
// Toronto date helpers (for the calls chart)
// --------------------------------------------------

function torontoParts(date: Date) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    hour12: false,
  }).formatToParts(date);
  const get = (type: Intl.DateTimeFormatPartTypes) =>
    Number(parts.find((p) => p.type === type)?.value ?? 0);
  // hour12: false can return 24 at midnight.
  return { year: get("year"), month: get("month"), day: get("day"), hour: get("hour") % 24 };
}

function dayKey(year: number, month: number, day: number) {
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function hourKey(date: Date) {
  const p = torontoParts(date);
  return `${dayKey(p.year, p.month, p.day)}T${String(p.hour).padStart(2, "0")}`;
}

// 17:00 UTC is noon in Toronto in both EST and EDT.
function torontoNoon(year: number, month: number, day: number) {
  return new Date(Date.UTC(year, month - 1, day, 17));
}

function formatHourLabel(date: Date) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: TIME_ZONE,
    hour: "numeric",
    hour12: true,
  }).format(date);
}

function formatDayLabel(date: Date) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "numeric",
  }).format(date);
}

function formatMonthDayLabel(date: Date) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: TIME_ZONE,
    month: "short",
    day: "numeric",
  }).format(date);
}

type ChartBucket = { key: string; label: string; value: number };

// Shown (but never displayed) while the data loads, so that the first render,
// which is also the static prerender, does not read the clock.
const EMPTY_CHART: { title: string; buckets: ChartBucket[] } = {
  title: "",
  buckets: [],
};

// Per-hour bars for 24h, per-day bars otherwise. Daily buckets cover whole
// Toronto calendar days, so the first and last day can hold a call or two
// just outside the exact window — the same approximation as the mockup.
function buildChart(
  calls: Call[],
  period: Period,
  start: string,
  end: string
): { title: string; buckets: ChartBucket[] } {
  const now = new Date();

  if (period === "today" || period === "24h") {
    const buckets: ChartBucket[] = Array.from({ length: 24 }, (_, i) => {
      const at = new Date(now.getTime() - (23 - i) * 60 * 60 * 1000);
      return { key: hourKey(at), label: formatHourLabel(at), value: 0 };
    });
    for (const call of calls) {
      const created = call.created_at ? new Date(call.created_at) : null;
      if (!created || Number.isNaN(created.getTime())) continue;
      const bucket = buckets.find((b) => b.key === hourKey(created));
      if (bucket) bucket.value += 1;
    }
    return { title: period === "today" ? "Calls per hour · today" : "Calls per hour · last 24 hours", buckets };
  }

  const today = torontoParts(now);
  let first: { year: number; month: number; day: number };
  let last = { year: today.year, month: today.month, day: today.day };
  let labelFn = formatDayLabel;
  let title = "Calls per day · last 7 days";
  if (period === "week") {
    const d = new Date(
      Date.UTC(today.year, today.month - 1, today.day) - 7 * 86400000
    );
    first = { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate() };
  } else if (period === "month") {
    first = { year: today.year, month: today.month, day: 1 };
    labelFn = formatMonthDayLabel;
    title = "Calls per day · this month";
  } else if (period === "pilot") {
    first = { year: 2026, month: 12, day: 23 };
    labelFn = formatMonthDayLabel;
    title = "Calls per day · pilot so far";
  } else {
    const [sy, sm, sd] = start.split("-").map(Number);
    const [ey, em, ed] = end.split("-").map(Number);
    first = { year: sy, month: sm, day: sd };
    last = { year: ey, month: em, day: ed };
    labelFn = formatMonthDayLabel;
    title = "Calls per day · custom range";
  }

  const buckets: ChartBucket[] = [];
  for (
    let cursor = new Date(Date.UTC(first.year, first.month - 1, first.day));
    cursor <= new Date(Date.UTC(last.year, last.month - 1, last.day));
    cursor = new Date(cursor.getTime() + 86400000)
  ) {
    const year = cursor.getUTCFullYear();
    const month = cursor.getUTCMonth() + 1;
    const day = cursor.getUTCDate();
    buckets.push({
      key: dayKey(year, month, day),
      label: labelFn(torontoNoon(year, month, day)),
      value: 0,
    });
  }
  for (const call of calls) {
    const created = call.created_at ? new Date(call.created_at) : null;
    if (!created || Number.isNaN(created.getTime())) continue;
    const p = torontoParts(created);
    const bucket = buckets.find((b) => b.key === dayKey(p.year, p.month, p.day));
    if (bucket) bucket.value += 1;
  }
  return { title, buckets };
}

function periodLabel(period: Period) {
  switch (period) {
    case "today":
      return "today";
    case "24h":
      return "last 24 hours";
    case "week":
      return "last 7 days";
    case "month":
      return "this month";
    case "pilot":
      return "pilot so far";
    case "custom":
      return "custom range";
  }
}

function plural(count: number, singular: string, pluralForm?: string) {
  return count === 1 ? singular : pluralForm ?? `${singular}s`;
}

// --------------------------------------------------
// Small presentational pieces
// --------------------------------------------------

function AdminStatCard({
  label,
  value,
  note,
  alert = false,
}: {
  label: string;
  value: string | number;
  note: string;
  alert?: boolean;
}) {
  return (
    <div
      className={`rounded-md border bg-white p-5 ${
        alert ? "border-[#F0C6C6]" : "border-[#E6DFD3]"
      }`}
    >
      <p className="text-sm font-semibold text-[#56615F]">{label}</p>
      <p
        className={`mt-2 text-4xl leading-none ${SERIF_CLASS} ${
          alert ? "text-[#B91C1C]" : "text-[#1B2625]"
        }`}
      >
        {value}
      </p>
      <p className="mt-3 text-xs text-[#56615F]">{note}</p>
    </div>
  );
}

function DonutChart({
  title,
  subtitle,
  segments,
}: {
  title: string;
  subtitle: string;
  segments: { label: string; value: number; color: string }[];
}) {
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  const radius = 70;
  const circumference = 2 * Math.PI * radius;
  const visible = segments.filter((s) => s.value > 0);
  // A small gap between arcs; none when there is a single arc.
  const gap = visible.length > 1 ? 1.5 : 0;
  let offset = 0;

  return (
    <div className="h-full rounded-md border border-[#E6DFD3] bg-white p-5">
      <h3 className={`text-lg text-[#1B2625] ${SERIF_CLASS}`}>{title}</h3>
      <p className="mt-1 text-xs text-[#56615F]">{subtitle}</p>

      <div className="relative mx-auto mt-5 h-[168px] w-[168px]">
        <svg
          width="168"
          height="168"
          viewBox="0 0 168 168"
          role="img"
          aria-label={`${title}: ${total} total`}
          style={{ transform: "rotate(-90deg)" }}
        >
          <circle
            cx="84"
            cy="84"
            r={radius}
            fill="none"
            stroke="#EDE9E1"
            strokeWidth="20"
          />
          {segments.map((seg) => {
            if (seg.value <= 0 || total === 0) return null;
            const length = (seg.value / total) * circumference - gap;
            const arc = (
              <circle
                key={seg.label}
                cx="84"
                cy="84"
                r={radius}
                fill="none"
                stroke={seg.color}
                strokeWidth="20"
                strokeDasharray={`${Math.max(length, 0)} ${
                  circumference - Math.max(length, 0)
                }`}
                strokeDashoffset={-offset}
              />
            );
            offset += (seg.value / total) * circumference;
            return arc;
          })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <p className={`text-4xl leading-none text-[#1B2625] ${SERIF_CLASS}`}>
            {total}
          </p>
          <p className="mt-1 text-xs text-[#56615F]">total</p>
        </div>
      </div>

      <ul className="mt-5 space-y-2">
        {segments.map((seg) => (
          <li key={seg.label} className="flex items-center gap-2 text-sm">
            <span
              className="h-3 w-3 shrink-0 rounded-full"
              style={{ backgroundColor: seg.color }}
            />
            <span className="text-[#1B2625]">{seg.label}</span>
            <span className="ml-auto font-semibold text-[#1B2625]">
              {seg.value}
            </span>
            <span className="w-10 text-right text-xs text-[#56615F]">
              {total > 0 ? `${Math.round((seg.value / total) * 100)}%` : "—"}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// --------------------------------------------------
// Page
// --------------------------------------------------

export default function AdminPage() {
  const router = useRouter();
  const idleLogout = useIdleLogout();
  const [loginNotice, setLoginNotice] = useState<LoginNotice | null>(null);

  // Take the one-shot "calls since your last login" notice from the sign-in.
  // It is consumed once here; period changes and data refreshes do not
  // bring it back.
  useEffect(() => {
    setLoginNotice(takeLoginNotice());
  }, []);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [calls, setCalls] = useState<Call[]>([]);
  const [tasks, setTasks] = useState<FollowUpTask[]>([]);
  const [historyEntries, setHistoryEntries] = useState<TaskStatusHistoryEntry[]>([]);
  const [overdueTasks, setOverdueTasks] = useState<FollowUpTask[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [practiceName, setPracticeName] = useState("Dental Office");
  const [period, setPeriod] = useState<Period>("24h");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");

  const loadAdmin = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      if (!hasStoredSession()) {
        router.replace(LOGIN_URL_SESSION_EXPIRED);
        return;
      }

      const me = await getMe();
      setProfile(me);

      if (me.must_change_password) {
        router.replace(APP_ROUTES.changePassword);
        return;
      }
      // Office_Admin and the internal super-admin may see this page.
      if (!isOfficeAdmin(me.role) && !me.is_internal_super_admin) {
        router.replace(APP_ROUTES.dashboard);
        return;
      }

      const settings = await getOfficeSettings();
      setPracticeName(settings.practice_name || "Dental Office");

      if (period === "custom" && (!customStart || !customEnd)) {
        setCalls([]);
        setTasks([]);
        setHistoryEntries([]);
        setOverdueTasks([]);
        return;
      }

      // YYYY-MM-DD strings compare correctly as text.
      if (period === "custom" && customStart > customEnd) {
        setCalls([]);
        setTasks([]);
        setHistoryEntries([]);
        setOverdueTasks([]);
        setError("The start date cannot be after the end date.");
        return;
      }

      // The backend resolves the period into a time range. Overdue is
      // fetched separately because it is always as of right now, never
      // scoped to the period.
      const query: PeriodQuery =
        period === "custom"
          ? { period, start_date: customStart, end_date: customEnd }
          : { period };

      const [loadedCalls, loadedTasks, loadedHistory, loadedOverdue] =
        await Promise.all([
          getCalls(query),
          getFollowUpTasks(query),
          getTaskHistoryInPeriod(query),
          getOverdueTasks(),
        ]);

      setCalls(loadedCalls);
      setTasks(loadedTasks);
      setHistoryEntries(loadedHistory);
      setOverdueTasks(loadedOverdue);
    } catch (err: unknown) {
      console.error("Admin loading error:", err);

      // The session could not be refreshed: send the user to sign in again.
      if (err instanceof ApiError && err.status === HTTP_STATUS.unauthorized) {
        router.replace(LOGIN_URL_SESSION_EXPIRED);
        return;
      }

      setError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Unable to load admin data."
      );
    } finally {
      setLoading(false);
    }
  }, [period, customStart, customEnd, router]);

  useEffect(() => {
    loadAdmin();
  }, [loadAdmin]);

  async function handleSignOut() {
    await logout();
    router.replace(APP_ROUTES.login);
  }

  // Breakdown for the login popup, from the calls already loaded for the
  // period — null when the period does not cover the window since the
  // previous login, in which case the popup shows only the total.
  const loginNoticeBreakdownValue = useMemo(() => {
    if (!loginNotice || !loginNotice.previousLastLoginAt) return null;
    return loginNoticeBreakdown(
      calls,
      loginNotice.previousLastLoginAt,
      period,
      customStart
    );
  }, [loginNotice, calls, period, customStart]);

  function handleViewLoginNoticeCalls() {
    // The admin page has no All Calls table: go to the front-desk view,
    // which scrolls to it on landing.
    setLoginNotice(null);
    router.push(`${APP_ROUTES.dashboard}#all-calls`);
  }

  // ---- Derived figures (all computed live from the loaded data) ----

  const totalMinutes = useMemo(() => {
    const seconds = calls.reduce(
      (sum, call) => sum + (call.call_duration_seconds ?? 0),
      0
    );
    return Math.round((seconds / 60) * 10) / 10;
  }, [calls]);

  const averageMinutes = useMemo(
    () => (calls.length > 0 ? Math.round((totalMinutes / calls.length) * 10) / 10 : 0),
    [calls, totalMinutes]
  );

  const toDoTasks = useMemo(() => tasks.filter((t) => isToDoTask(t.status)), [tasks]);
  const inProgressTasks = useMemo(
    () => tasks.filter((t) => isInProgressTask(t.status)),
    [tasks]
  );
  const openTasks = useMemo(
    () => tasks.filter((t) => isToDoTask(t.status) || isInProgressTask(t.status)),
    [tasks]
  );

  const purposeCounts = useMemo(() => {
    const counts: Record<PurposeCategory, number> = {
      "Appointment request": 0,
      "Reschedule Requests": 0,
      "Cancellation requests": 0,
      Emergencies: 0,
      Others: 0,
    };
    for (const call of calls) counts[purposeCategory(call.call_purpose)] += 1;
    return counts;
  }, [calls]);

  const statusCounts = useMemo(() => {
    const counts = { "To-Do": 0, "In Progress": 0, Complete: 0 };
    for (const task of tasks) {
      if (isToDoTask(task.status)) counts["To-Do"] += 1;
      else if (isInProgressTask(task.status)) counts["In Progress"] += 1;
      else if (isCompleteTask(task.status)) counts["Complete"] += 1;
    }
    return counts;
  }, [tasks]);

  // Priorities arrive already live-derived from the backend (the same values
  // the front-desk page shows): emergency purpose or an urgent-procedure
  // keyword makes a task Urgent, the rest follow their due date.
  const priorityCounts = useMemo(() => {
    const counts = { Urgent: 0, High: 0, Medium: 0, Low: 0 };
    for (const task of openTasks) {
      const p = normalize(task.priority);
      if (p === "urgent") counts.Urgent += 1;
      else if (p === "high") counts.High += 1;
      else if (p === "medium" || p === "normal") counts.Medium += 1;
      else if (p === "low") counts.Low += 1;
      // Anything else cannot come from the backend and is left out.
    }
    return counts;
  }, [openTasks]);

  const chart = useMemo(
    () =>
      loading
        ? EMPTY_CHART
        : buildChart(calls, period, customStart, customEnd),
    [loading, calls, period, customStart, customEnd]
  );
  const chartMax = Math.max(1, ...chart.buckets.map((bucket) => bucket.value));
  // Staff activity, grouped by staff id — not by the name string. One person
  // can appear under two names (Rakesh Sharma / Mr. Rakesh Sharma); the
  // history rows carry the actor id, and the name shown is the most recent
  // one (the endpoint returns newest first). Staff with no changes in the
  // period do not appear: there is no roster endpoint.
  const staffActivity = useMemo(() => {
    type StaffRow = {
      id: string;
      name: string;
      inProgress: number;
      done: number;
      total: number;
    };
    const byId = new Map<string, StaffRow>();
    const counted = new Set<string>();
    // History is newest first. Count each task once only, under the last
    // staff member who changed it in the period, in the stack for that
    // latest status: currently In Progress shows blue under the last
    // mover, Done shows green under the person who completed it. Rows
    // therefore add up to the number of unique tasks.
    for (const entry of historyEntries) {
      const id = entry.changed_by ?? "unknown";
      const key = `${entry.task_id}`;
      if (counted.has(key)) continue;
      counted.add(key);
      let row = byId.get(id);
      if (!row) {
        row = {
          id,
          name: entry.changed_by_name?.trim() || "Staff member",
          inProgress: 0,
          done: 0,
          total: 0,
        };
        byId.set(id, row);
      }
      if (isInProgressTask(entry.to_status)) row.inProgress += 1;
      if (isCompleteTask(entry.to_status)) row.done += 1;
      row.total = row.inProgress + row.done;
    }
    return [...byId.values()]
      .filter((row) => row.total > 0)
      .sort((a, b) => b.total - a.total || a.name.localeCompare(b.name));
  }, [historyEntries]);
  const staffActivityMax = Math.max(
    1,
    ...staffActivity.map((row) => row.total)
  );

  const periodNote = periodLabel(period);

  return (
    <div className="min-h-screen bg-[#FAF8F5] text-[#1B2625]">
      {idleLogout.showWarning && (
        <IdleLogoutWarning onStaySignedIn={idleLogout.staySignedIn} />
      )}

      {!loading &&
        loginNotice &&
        loginNotice.callsSinceLastLogin > 0 &&
        loginNotice.previousLastLoginAt && (
          <LoginNoticePopup
            callsSinceLastLogin={loginNotice.callsSinceLastLogin}
            followUpCount={loginNoticeBreakdownValue?.followUp ?? null}
            emergencyCount={loginNoticeBreakdownValue?.emergency ?? null}
            onViewCalls={handleViewLoginNoticeCalls}
            onDismiss={() => setLoginNotice(null)}
          />
        )}

      <header className="bg-[#080F20]">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 pt-6 pb-6 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
          <div>
            <p className="flex items-center gap-2 text-sm font-medium tracking-[0.18em] text-[#8DB8FF] uppercase">
              <ToothMark stroke="#8DB8FF" />
              Office overview
            </p>

            <h1 className={`mt-2 text-3xl leading-tight text-white ${SERIF_CLASS}`}>
              {practiceName}
            </h1>

            <p className="mt-1 text-sm text-[#CBD5E1]">
              After-hours calls at a glance — for the office admin
            </p>
          </div>

          <div className="flex w-full items-center gap-3 sm:w-auto">
            <div className="mr-auto text-left sm:mr-0 sm:text-right">
              <p className="text-sm font-semibold text-white">
                {profile?.full_name || "Office user"}
              </p>

              <p className="mt-1">
                <span className="rounded-full bg-[#8DB8FF] px-2 py-0.5 text-xs font-semibold text-[#080F20]">
                  {formatRoleLabel(profile?.role)}
                </span>
              </p>
            </div>

            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-[#367EE9] to-[#7159E8] font-semibold text-white">
              {(profile?.full_name || "U").charAt(0).toUpperCase()}
            </div>

            <button
              onClick={() => router.push(APP_ROUTES.dashboard)}
              className="rounded-[4px] border border-white/30 px-3 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8DB8FF]"
            >
              Front desk view
            </button>

            <button
              onClick={() => router.push(APP_ROUTES.adminUsers)}
              className="rounded-[4px] border border-white/30 px-3 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8DB8FF]"
            >
              Users
            </button>

            <button
              onClick={() => router.push(APP_ROUTES.profile)}
              className="rounded-[4px] border border-white/30 px-3 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8DB8FF]"
            >
              Profile
            </button>

            <button
              onClick={handleSignOut}
              className="rounded-[4px] border border-white/30 px-3 py-2 text-sm font-medium text-white transition hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#8DB8FF]"
            >
              Sign out
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-4 pt-8 pb-8 sm:px-6 lg:px-8">
        {/* Reporting period */}
        <section className="mb-6 rounded-md border border-[#E6DFD3] bg-white p-4">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[#1B2625]">
                Reporting period
              </h2>

              <p className="mt-1 text-xs text-[#56615F]">
                Top figures and charts follow this period. Overdue tasks are
                always as of right now.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
              {(
                [
                  ["24h", "Last 24 hours"],
                  ["week", "Last 7 days"],
                  ["pilot", "Pilot so far"],
                  ["custom", "Custom"],
                ] as [Period, string][]
              ).map(([value, label]) => (
                <button
                  key={value}
                  onClick={() => setPeriod(value)}
                  className={`rounded-[4px] px-3 py-2 text-sm font-medium transition ${FOCUS_CLASS} ${
                    period === value
                      ? "bg-[#0B5F59] text-white"
                      : "border border-[#CFC7B8] bg-white text-[#1B2625] hover:bg-[#F3EEE6]"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {period === "custom" && (
            <div className="mt-4 flex flex-col gap-3 border-t border-[#E6DFD3] pt-4 sm:flex-row sm:flex-wrap sm:items-end sm:gap-4">
              <label className="block w-full sm:w-auto">
                <span className="mb-1 block text-xs font-medium text-[#56615F]">
                  Start date
                </span>

                <input
                  type="date"
                  value={customStart}
                  onChange={(e) => setCustomStart(e.target.value)}
                  className={`w-full rounded-[4px] border border-[#6B7471] bg-white px-3 py-2 text-sm text-[#1B2625] sm:w-auto ${FOCUS_CLASS}`}
                />
              </label>

              <label className="block w-full sm:w-auto">
                <span className="mb-1 block text-xs font-medium text-[#56615F]">
                  End date
                </span>

                <input
                  type="date"
                  value={customEnd}
                  min={customStart || undefined}
                  onChange={(e) => setCustomEnd(e.target.value)}
                  className={`w-full rounded-[4px] border border-[#6B7471] bg-white px-3 py-2 text-sm text-[#1B2625] sm:w-auto ${FOCUS_CLASS}`}
                />
              </label>

              <button
                onClick={loadAdmin}
                disabled={!customStart || !customEnd || loading}
                className={`w-full rounded-[4px] bg-[#0B5F59] px-4 py-2 text-sm font-medium text-white hover:bg-[#084C47] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto ${FOCUS_CLASS}`}
              >
                Apply dates
              </button>
            </div>
          )}
        </section>

        {/* Error */}
        {error && (
          <div className="mb-6 rounded-[2px_4px_4px_2px] border-l-4 border-l-[#B91C1C] bg-[#FCE8E8] p-4 text-sm text-[#991B1B]">
            {error}
          </div>
        )}

        {loading ? (
          <div className="rounded-md border border-[#E6DFD3] bg-white p-12 text-center text-sm text-[#56615F]">
            Loading admin overview...
          </div>
        ) : (
          <>
            {/* Stat cards: all four follow the selected period. */}
            <section className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <AdminStatCard
                label="Calls handled"
                value={calls.length}
                note={
                  calls.length > 0
                    ? `Avg ${averageMinutes} min a call · ${periodNote}`
                    : `No calls · ${periodNote}`
                }
              />
              <AdminStatCard
                label="Open follow-ups"
                value={openTasks.length}
                note={`${toDoTasks.length} to do · ${inProgressTasks.length} in progress · ${periodNote}`}
              />
              <AdminStatCard
                label="Emergencies"
                value={purposeCounts["Emergencies"]}
                note={`Emergency calls · ${periodNote}`}
                alert={purposeCounts["Emergencies"] > 0}
              />
              <AdminStatCard
                label="Call minutes"
                value={totalMinutes}
                note={`Combined duration · ${periodNote}`}
              />
            </section>

            {/* Overdue tasks: always as of now, across every period. */}
            <section className={`mb-8 rounded-md border bg-white p-5 ${overdueTasks.length > 0 ? "border-[#F0C6C6]" : "border-[#E6DFD3]"}`}>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className={`text-xl text-[#1B2625] ${SERIF_CLASS}`}>
                    Overdue tasks · As of now
                  </h2>
                  <p className="mt-1 text-sm text-[#56615F]">
                    {overdueTasks.length > 0
                      ? `${overdueTasks.length} ${plural(overdueTasks.length, "follow-up")} past the due time and still open, including older work outside the selected period.`
                      : "Nothing is past its due time and still open right now."}
                  </p>
                </div>
                <button
                  onClick={() => router.push(`${APP_ROUTES.dashboard}?status=overdue#follow-up-tasks`)}
                  className={`w-fit rounded-[4px] px-4 py-2 text-sm font-medium text-white ${FOCUS_CLASS} ${overdueTasks.length > 0 ? "bg-[#B91C1C] hover:bg-[#991B1B]" : "bg-[#0B5F59] hover:bg-[#084C47]"}`}
                >
                  Review overdue tasks
                </button>
              </div>
            </section>

            {/* Calls chart */}
            <section className="mb-8 rounded-md border border-[#E6DFD3] bg-white p-5">
              <h2 className={`text-xl text-[#1B2625] ${SERIF_CLASS}`}>
                {chart.title}
              </h2>
              <p className="mt-1 text-xs text-[#56615F]">Calls handled · {periodNote}</p>
              <div className="mt-5 flex h-40 items-end gap-1">
                {chart.buckets.map((bucket) => (
                  <div
                    key={bucket.key}
                    className="flex h-full flex-1 flex-col items-center justify-end gap-1"
                  >
                    <span className="text-xs font-semibold text-[#1B2625]">
                      {bucket.value}
                    </span>
                    <div
                      className="w-full max-w-8 rounded-t-sm bg-[#367EE9]"
                      style={{
                        height: `${Math.max((bucket.value / chartMax) * 100, 3)}%`,
                      }}
                    />
                  </div>
                ))}
              </div>
              <div className="mt-2 flex gap-1">
                {chart.buckets.map((bucket, index) => (
                  <span
                    key={bucket.key}
                    className="flex-1 text-center text-[11px] text-[#56615F]"
                  >
                    {chart.buckets.length <= 8 || index % 5 === 0
                      ? bucket.label
                      : ""}
                  </span>
                ))}
              </div>
            </section>

            {/* Donuts and staff activity */}
            <section className="mb-8 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              <DonutChart
                title="Why people called"
                subtitle={`Purpose of calls · ${periodNote}`}
                segments={[
                  { label: "Appointment request", value: purposeCounts["Appointment request"], color: "#367EE9" },
                  { label: "Reschedule Requests", value: purposeCounts["Reschedule Requests"], color: "#7159E8" },
                  { label: "Cancellation requests", value: purposeCounts["Cancellation requests"], color: "#C9A84C" },
                  { label: "Emergencies", value: purposeCounts["Emergencies"], color: "#9B2C2C" },
                  { label: "Others", value: purposeCounts["Others"], color: "#94A3B8" },
                ]}
              />
              <DonutChart
                title="Follow-up status"
                subtitle={`Tasks in the period · ${periodNote}`}
                segments={[
                  { label: "To-Do", value: statusCounts["To-Do"], color: "#367EE9" },
                  { label: "In Progress", value: statusCounts["In Progress"], color: "#7159E8" },
                  { label: "Complete", value: statusCounts["Complete"], color: "#0B5F59" },
                ]}
              />
              <DonutChart
                title="Priority"
                subtitle={`Open follow-ups only · ${periodNote}`}
                segments={[
                  { label: "Urgent", value: priorityCounts.Urgent, color: "#9B2C2C" },
                  { label: "High", value: priorityCounts.High, color: "#DD6B20" },
                  { label: "Medium", value: priorityCounts.Medium, color: "#C9A84C" },
                  { label: "Low", value: priorityCounts.Low, color: "#367EE9" },
                ]}
              />
              {/* Staff activity */}
              <section className="h-full rounded-md border border-[#E6DFD3] bg-white p-5">
                <h2 className={`text-xl text-[#1B2625] ${SERIF_CLASS}`}>
                  Tasks updated by staff · {periodNote}
                </h2>
                <p className="mt-1 text-xs text-[#56615F]">
                  Each task is counted once, under the last person who
                  changed it in the selected period. Only staff who acted
                  appear here.
                </p>
                {staffActivity.length === 0 ? (
                  <p className="mt-5 text-sm text-[#56615F]">
                    No task status changes in this period.
                  </p>
                ) : (
                  <div className="mt-5">
                    <div className="mb-4 flex gap-4 text-xs text-[#56615F]">
                      <span className="flex items-center gap-1.5">
                        <span className="h-2.5 w-2.5 rounded-[3px] bg-[#367EE9]" />
                        In Progress
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="h-2.5 w-2.5 rounded-[3px] bg-[#22A06B]" />
                        Done
                      </span>
                    </div>
                    <ul className="space-y-3">
                      {staffActivity.map((row) => (
                        <li
                          key={row.id}
                          className="grid grid-cols-[92px_minmax(0,1fr)_24px] items-center gap-2"
                        >
                          <p
                            className="truncate text-right text-xs font-semibold text-[#1B2625]"
                            title={row.name}
                          >
                            {row.name}
                          </p>
                          <div
                            className="flex h-6 overflow-hidden rounded-md bg-[#F1ECE2]"
                            role="img"
                            aria-label={`${row.name}: ${row.inProgress} in progress, ${row.done} done`}
                          >
                            {row.inProgress > 0 && (
                              <div
                                className="flex items-center justify-center bg-[#367EE9] text-[11px] font-bold text-white"
                                style={{
                                  width: `${(row.inProgress / staffActivityMax) * 100}%`,
                                }}
                                title={`In Progress: ${row.inProgress}`}
                              >
                                {row.inProgress}
                              </div>
                            )}
                            {row.done > 0 && (
                              <div
                                className="flex items-center justify-center bg-[#22A06B] text-[11px] font-bold text-white"
                                style={{
                                  width: `${(row.done / staffActivityMax) * 100}%`,
                                }}
                                title={`Done: ${row.done}`}
                              >
                                {row.done}
                              </div>
                            )}
                          </div>
                          <p className="text-right text-xs font-bold text-[#1B2625]">
                            {row.total}
                          </p>
                        </li>
                      ))}
                    </ul>
                    <div className="ml-[100px] mr-[32px] mt-2 flex justify-between border-t border-[#E6DFD3] pt-1 text-[11px] text-[#56615F]">
                      <span>0</span>
                      <span>{Math.ceil(staffActivityMax / 2)}</span>
                      <span>
                        {staffActivityMax}{" "}
                        {plural(staffActivityMax, "task")}
                      </span>
                    </div>
                  </div>
                )}
              </section>
            </section>

            <p className="mt-8 text-center text-xs text-[#56615F]">
              Top figures and charts follow the selected period. Overdue
              tasks are always as of right now.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
