
"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  getCalls,
  getFollowUpTasks,
  getMe,
  getOfficeSettings,
  getTaskHistory,
  hasStoredSession,
  logout,
  updateFollowUpTaskStatus,
} from "@/lib/api-client";
import {
  APP_ROUTES,
  HTTP_STATUS,
  LOGIN_URL_SESSION_EXPIRED,
} from "@/lib/api-constants";
import type {
  Call,
  FollowUpTask,
  PeriodQuery,
  Profile,
  TaskStatusHistoryEntry,
} from "@/lib/api-types";
import type { Period } from "@/lib/api-types";

type FollowUpRow = {
  task: FollowUpTask | null;
  call: Call | null;
  missing: boolean;
};

const TIME_ZONE = "America/Toronto";
const PAGE_SIZE = 10;

const TASK_TYPE_FILTER_OPTIONS: [string, string][] = [
  ["all", "All types"],
  ["appointment_request", "Appointment"],
  ["rescheduling", "Reschedule"],
  ["cancellation", "Cancel"],
  ["emergency", "Emergency"],
  ["billing", "Billing"],
  ["staff_message", "Staff message"],
  ["callback_request", "Callback"],
  ["general_inquiry", "General inquiry"],
  ["other", "Other"],
];

const PRIORITY_FILTER_OPTIONS: [string, string][] = [
  ["all", "All priorities"],
  ["urgent", "Urgent"],
  ["high", "High"],
  ["medium", "Medium"],
  ["low", "Low"],
];

const STATUS_FILTER_OPTIONS: [string, string][] = [
  ["active", "Active only"],
  ["all", "All statuses"],
  ["to-do", "To-Do"],
  ["in progress", "In Progress"],
  ["complete", "Complete"],
  ["task missing", "Task missing"],
];

const TASK_STATUS_CHOICES = ["To-Do", "In Progress", "Complete"] as const;


const PRIORITY_RANK: Record<string, number> = {
  urgent: 0,
  high: 1,
  medium: 2,
  normal: 2,
  low: 3,
};

// --------------------------------------------------
// Date helpers
// --------------------------------------------------

function formatDateTime(value: string | null | undefined) {
  if (!value) return "Not available";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Not available";

  return date.toLocaleString("en-CA", {
    timeZone: TIME_ZONE,
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function formatDuration(seconds: number | null) {
  if (seconds === null || seconds === undefined) {
    return "—";
  }

  const safeSeconds = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(safeSeconds / 60);
  const remainingSeconds = safeSeconds % 60;

  return `${minutes}m ${remainingSeconds}s`;
}

// --------------------------------------------------
// Normalization and business logic
// --------------------------------------------------

function normalize(value: string | null | undefined) {
  return (value || "").toLowerCase().trim();
}

function displayValue(value: string | null | undefined) {
  if (!value || !value.trim()) return "Not provided";
  return value;
}

function isConsentGranted(call: Call) {
  return normalize(call.consent_status) === "granted";
}

function isActiveTask(status: string) {
  const normalized = normalize(status);

  return [
    "new",
    "to-do",
    "todo",
    "in progress",
  ].includes(normalized);
}

function isToDoTask(status: string) {
  const normalized = normalize(status);

  return [
    "new",
    "to-do",
    "todo",
  ].includes(normalized);
}

function isInProgressTask(status: string) {
  return normalize(status) === "in progress";
}

function isAppointmentRequest(call: Call) {
  return normalize(call.call_purpose) === "appointment_request";
}

function isFollowUpCall(call: Call) {
  return call.requires_follow_up === true;
}

function isLimitedConsent(call: Call) {
  return !isConsentGranted(call);
}

// Use the caller-provided patient name.
// Do not substitute a system-supplied caller name.
function getCallDisplayName(
  call: Call,
  _task?: FollowUpTask | null
) {
  return call.patient_name?.trim() || "Not provided";
}

// The caller-provided number takes precedence.
// If not provided, use the incoming Vapi number.
function getCallDisplayPhone(
  call: Call,
  _task?: FollowUpTask | null
) {
  return (
    call.patient_phone?.trim() ||
    call.caller_phone?.trim() ||
    "Not available"
  );
}

function getPriorityRank(priority: string | null | undefined) {
  return PRIORITY_RANK[normalize(priority)] ?? 3;
}

function formatPurpose(value: string | null | undefined) {
  if (!value) return "Not specified";

  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function getTaskType(call: Call | null) {
  if (!call) return "Other";

  const purpose = normalize(call.call_purpose);

  const labels: Record<string, string> = {
    appointment_request: "Appointment",
    rescheduling: "Reschedule",
    cancellation: "Cancel",
    emergency: "Emergency",
    billing: "Billing",
    staff_message: "Staff message",
    callback_request: "Callback",
    general_inquiry: "General inquiry",
    other: "Other",
  };

  return labels[purpose] || formatPurpose(purpose);
}

function getCallSummary(
  call: Call | null,
  task: FollowUpTask | null
) {
  return (
    call?.summary ||
    task?.description ||
    task?.title ||
    "No summary available"
  );
}

function getFollowUpAction(
  call: Call | null,
  task: FollowUpTask | null
) {
  return task?.description || "No follow-up action specified";
}

// Name of the staff member behind a change. A change always has an actor when
// an id is present, even if their profile has no name.
const UNNAMED_STAFF = "Staff member";

function getModifierName(
  id: string | null | undefined,
  name: string | null | undefined
) {
  if (!id) return "";
  return name?.trim() || UNNAMED_STAFF;
}

// "Name, date" for the last staff change. Empty until staff change the task.
function formatModifiedBy(task: FollowUpTask | null | undefined) {
  if (!task) return "";

  const name = getModifierName(task.updated_by, task.updated_by_name);
  if (!name) return "";

  return `${name}, ${formatDateTime(task.updated_at)}`;
}

// --------------------------------------------------
// Pagination helper
// --------------------------------------------------

function Pagination({
  page,
  totalItems,
  onPageChange,
}: {
  page: number;
  totalItems: number;
  onPageChange: (page: number) => void;
}) {
  const totalPages = Math.max(
    1,
    Math.ceil(totalItems / PAGE_SIZE)
  );

  const startItem =
    totalItems === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;

  const endItem = Math.min(
    page * PAGE_SIZE,
    totalItems
  );

  return (
    <div className="flex flex-col items-center justify-between gap-3 border-t border-slate-200 px-5 py-4 sm:flex-row">
      <p className="text-xs text-slate-500">
        Showing {startItem}–{endItem} of {totalItems}
      </p>

      <div className="flex items-center gap-2">
        <button
          onClick={() => onPageChange(Math.max(1, page - 1))}
          disabled={page <= 1}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Previous
        </button>

        <span className="px-2 text-xs font-medium text-slate-600">
          Page {page} of {totalPages}
        </span>

        <button
          onClick={() =>
            onPageChange(Math.min(totalPages, page + 1))
          }
          disabled={page >= totalPages}
          className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}

// --------------------------------------------------
// Dashboard
// --------------------------------------------------

export default function DashboardPage() {
  const router = useRouter();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [calls, setCalls] = useState<Call[]>([]);
  const [tasks, setTasks] = useState<FollowUpTask[]>([]);

  const [profile, setProfile] = useState<Profile | null>(null);
  const [practiceName, setPracticeName] = useState("Dental Office");

  const [period, setPeriod] = useState<Period>("24h");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");

  const [selectedCall, setSelectedCall] = useState<Call | null>(null);
  const [updatingTaskId, setUpdatingTaskId] = useState<number | null>(null);

  // Follow-up table filters
  const [nameFilter, setNameFilter] = useState("");
  const [phoneFilter, setPhoneFilter] = useState("");
  const [purposeFilter, setPurposeFilter] = useState("all");
  const [summaryFilter, setSummaryFilter] = useState("");
  const [actionFilter, setActionFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("active");

  // All Calls search
  const [callSearch, setCallSearch] = useState("");

  // Independent pagination for all three tables
  const [followUpPage, setFollowUpPage] = useState(1);
  const [consentPage, setConsentPage] = useState(1);
  const [allCallsPage, setAllCallsPage] = useState(1);

  // --------------------------------------------------
  // Load dashboard data
  // --------------------------------------------------

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      if (!hasStoredSession()) {
        setCalls([]);
        setTasks([]);
        setProfile(null);
        router.replace(LOGIN_URL_SESSION_EXPIRED);
        return;
      }

      const [profileResult, settingsResult] = await Promise.all([
        getMe(),
        getOfficeSettings(),
      ]);

      setProfile(profileResult);

      setPracticeName(
        settingsResult.practice_name || "Dental Office"
      );

      if (period === "custom" && (!customStart || !customEnd)) {
        setCalls([]);
        setTasks([]);
        return;
      }

      // YYYY-MM-DD strings compare correctly as text.
      if (period === "custom" && customStart > customEnd) {
        setCalls([]);
        setTasks([]);
        setError("The start date cannot be after the end date.");
        return;
      }

      // The backend resolves the period into a time range.
      const query: PeriodQuery =
        period === "custom"
          ? { period, start_date: customStart, end_date: customEnd }
          : { period };

      // Tasks come back only for calls where AI consent was granted.
      const [loadedCalls, loadedTasks] = await Promise.all([
        getCalls(query),
        getFollowUpTasks(query),
      ]);

      setCalls(loadedCalls);
      setTasks(loadedTasks);

    } catch (err: unknown) {
      console.error("Dashboard loading error:", err);

      // The session could not be refreshed: send the user to sign in again.
      if (err instanceof ApiError && err.status === HTTP_STATUS.unauthorized) {
        router.replace(LOGIN_URL_SESSION_EXPIRED);
        return;
      }

      setError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Unable to load dashboard data."
      );
    } finally {
      setLoading(false);
    }
  }, [period, customStart, customEnd, router]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  // Reset pagination when the reporting period changes.
  useEffect(() => {
    setFollowUpPage(1);
    setConsentPage(1);
    setAllCallsPage(1);
  }, [period, customStart, customEnd]);

  // Reset follow-up pagination when any filter changes.
  useEffect(() => {
    setFollowUpPage(1);
  }, [
    nameFilter,
    phoneFilter,
    purposeFilter,
    summaryFilter,
    actionFilter,
    priorityFilter,
    statusFilter,
  ]);

  // Reset All Calls pagination when the search changes.
  useEffect(() => {
    setAllCallsPage(1);
  }, [callSearch]);

  // --------------------------------------------------
  // Lookup maps
  // --------------------------------------------------

  const callById = useMemo(() => {
    const result = new Map<number, Call>();

    for (const call of calls) {
      result.set(call.id, call);
    }

    return result;
  }, [calls]);

  // Tasks are already ordered newest first.
  // Keep the newest task for each call.
  const taskByCallId = useMemo(() => {
    const result = new Map<number, FollowUpTask>();

    for (const task of tasks) {
      if (
        task.call_id !== null &&
        !result.has(task.call_id)
      ) {
        result.set(task.call_id, task);
      }
    }

    return result;
  }, [tasks]);

  const selectedTask = selectedCall
    ? taskByCallId.get(selectedCall.id) ?? null
    : null;

  // --------------------------------------------------
  // Consent-based call groups
  // --------------------------------------------------

  const grantedCalls = useMemo(
    () => calls.filter(isConsentGranted),
    [calls]
  );

  const limitedConsentCalls = useMemo(
    () => calls.filter(isLimitedConsent),
    [calls]
  );

  // --------------------------------------------------
  // Task calculations
  // --------------------------------------------------

  const activeTasks = useMemo(
    () => tasks.filter((task) => isActiveTask(task.status)),
    [tasks]
  );

  const toDoTasks = useMemo(
    () => activeTasks.filter((task) => isToDoTask(task.status)),
    [activeTasks]
  );

  const inProgressTasks = useMemo(
    () =>
      activeTasks.filter((task) =>
        isInProgressTask(task.status)
      ),
    [activeTasks]
  );

  const activeTaskCallIds = useMemo(
    () =>
      new Set(
        activeTasks
          .map((task) => task.call_id)
          .filter((id): id is number => id !== null)
      ),
    [activeTasks]
  );

  const callsWithTasks = useMemo(
    () =>
      new Set(
        tasks
          .map((task) => task.call_id)
          .filter((id): id is number => id !== null)
      ),
    [tasks]
  );

  const activeAppointmentRequests = useMemo(
    () =>
      grantedCalls.filter(
        (call) =>
          isAppointmentRequest(call) &&
          activeTaskCallIds.has(call.id)
      ).length,
    [grantedCalls, activeTaskCallIds]
  );

  const followUpTasksForPeriod = useMemo(
    () =>
      tasks.filter(
        (task) =>
          task.call_id !== null &&
          callById.has(task.call_id)
      ),
    [tasks, callById]
  );

  // --------------------------------------------------
  // Find calls missing their required task
  // --------------------------------------------------

  const callsMissingTasks = useMemo(
    () =>
      grantedCalls.filter(
        (call) =>
          isFollowUpCall(call) &&
          !callsWithTasks.has(call.id)
      ),
    [grantedCalls, callsWithTasks]
  );

  // --------------------------------------------------
  // Follow-up table rows
  // --------------------------------------------------

  const followUpRows = useMemo(() => {
    const rows: FollowUpRow[] = [
      ...followUpTasksForPeriod.map((task) => ({
        task,
        call:
          task.call_id !== null
            ? callById.get(task.call_id) || null
            : null,
        missing: false,
      })),

      ...callsMissingTasks.map((call) => ({
        task: null,
        call,
        missing: true,
      })),
    ];

    return rows
      .filter(({ task, call }) => {
        const callerName = getCallDisplayName(
          call || ({} as Call),
          task
        );

        const callerPhone = call
          ? getCallDisplayPhone(call, task)
          : task?.caller_phone || "";

        const callerMatches =
          callerName
            .toLowerCase()
            .includes(nameFilter.toLowerCase().trim());

        const phoneMatches =
          callerPhone
            .toLowerCase()
            .includes(phoneFilter.toLowerCase().trim());

        const purpose = normalize(call?.call_purpose);
        const purposeMatches =
          purposeFilter === "all" ||
          purpose === purposeFilter;

        const summary = getCallSummary(call, task);
        const summaryMatches =
          summary
            .toLowerCase()
            .includes(summaryFilter.toLowerCase().trim());

        const action = getFollowUpAction(call, task);
        const actionMatches =
          action
            .toLowerCase()
            .includes(actionFilter.toLowerCase().trim());

        const priority = normalize(
          task?.priority || call?.priority || "Low"
        );

        const priorityMatches =
          priorityFilter === "all" ||
          priority === priorityFilter;

        const status = normalize(
          task?.status || "Task missing"
        );

        let statusMatches = false;

        if (statusFilter === "all") {
          statusMatches = true;
        } else if (statusFilter === "active") {
          statusMatches =
            isActiveTask(status) ||
            status === "task missing";
        } else if (statusFilter === "to-do") {
          statusMatches = [
            "to-do",
            "todo",
            "new",
          ].includes(status);
        } else if (statusFilter === "in progress") {
          statusMatches = status === "in progress";
        } else if (statusFilter === "complete") {
          statusMatches =
            status === "complete" ||
            status === "completed";
        } else if (statusFilter === "task missing") {
          statusMatches = status === "task missing";
        }

        return (
          callerMatches &&
          phoneMatches &&
          purposeMatches &&
          summaryMatches &&
          actionMatches &&
          priorityMatches &&
          statusMatches
        );
      })
      .sort((a, b) => {
        const priorityA = getPriorityRank(
          a.task?.priority || a.call?.priority
        );

        const priorityB = getPriorityRank(
          b.task?.priority || b.call?.priority
        );

        if (priorityA !== priorityB) {
          return priorityA - priorityB;
        }

        const dateA = new Date(
          a.task?.created_at ||
          a.call?.created_at ||
          0
        ).getTime();

        const dateB = new Date(
          b.task?.created_at ||
          b.call?.created_at ||
          0
        ).getTime();

        return dateB - dateA;
      });
  }, [
    followUpTasksForPeriod,
    callsMissingTasks,
    callById,
    nameFilter,
    phoneFilter,
    purposeFilter,
    summaryFilter,
    actionFilter,
    priorityFilter,
    statusFilter,
  ]);

  const paginatedFollowUpRows = useMemo(
    () =>
      followUpRows.slice(
        (followUpPage - 1) * PAGE_SIZE,
        followUpPage * PAGE_SIZE
      ),
    [followUpRows, followUpPage]
  );

  // --------------------------------------------------
  // Consent table pagination
  // --------------------------------------------------

  const paginatedConsentCalls = useMemo(
    () =>
      limitedConsentCalls.slice(
        (consentPage - 1) * PAGE_SIZE,
        consentPage * PAGE_SIZE
      ),
    [limitedConsentCalls, consentPage]
  );

  // --------------------------------------------------
  // All calls table
  // --------------------------------------------------

  // This table includes all granted-consent calls, including
  // calls that also have follow-up tasks.
  const allCalls = useMemo(() => {
    const query = callSearch.toLowerCase().trim();
    if (!query) return grantedCalls;
    const queryDigits = query.replace(/\D/g, "");
    return grantedCalls.filter((call) => {
      const text = [
        call.patient_name,
        call.caller_name,
        call.summary,
        call.reason_for_visit,
        call.service_requested,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (text.includes(query)) return true;
      // Phone numbers may be stored with spaces, dashes or a country
      // code, so match on digits once the query has at least 3 of them.
      if (queryDigits.length >= 3) {
        const phones = [call.patient_phone, call.caller_phone]
          .filter(Boolean)
          .join(" ")
          .replace(/\D/g, "");
        if (phones.includes(queryDigits)) return true;
      }
      return false;
    });
  }, [grantedCalls, callSearch]);

  const paginatedAllCalls = useMemo(
    () =>
      allCalls.slice(
        (allCallsPage - 1) * PAGE_SIZE,
        allCallsPage * PAGE_SIZE
      ),
    [allCalls, allCallsPage]
  );

  // --------------------------------------------------
  // Sign out
  // --------------------------------------------------

  async function handleSignOut() {
    try {
      await logout();
    } catch {
      // The local session is cleared either way (see logout()).
    }

    router.replace(APP_ROUTES.login);
  }

  // --------------------------------------------------
  // Update task status
  // --------------------------------------------------

  async function updateTaskStatus(
    task: FollowUpTask,
    newStatus: string
  ) {
    setUpdatingTaskId(task.id);
    setError("");

    try {
      // The backend validates the status, stamps completion time and
      // mirrors the status onto the call (Complete -> Resolved).
      await updateFollowUpTaskStatus(task.id, newStatus);

      await loadDashboard();

    } catch (err: unknown) {
      console.error("Task update error:", err);

      setError(
        err instanceof Error
          ? err.message
          : "Unable to update task."
      );

      await loadDashboard();

    } finally {
      setUpdatingTaskId(null);
    }
  }

  // --------------------------------------------------
  // Summary calculations
  // --------------------------------------------------

  const totalCallMinutes = useMemo(() => {
    const totalSeconds = calls.reduce(
      (total, call) =>
        total + (call.call_duration_seconds || 0),
      0
    );

    return Math.round((totalSeconds / 60) * 10) / 10;
  }, [calls]);

  // --------------------------------------------------
  // UI
  // --------------------------------------------------

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <div className="mx-auto max-w-7xl px-4 pb-8 sm:px-6 lg:px-8">

        {/* Digital Orbit navy header */}
        <header className="-mx-4 -mt-8 mb-8 bg-[#080F20] px-4 pt-10 pb-6 text-white shadow-md sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
         <div className="mx-auto flex max-w-7xl flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-semibold text-[#8DB8FF]">
                After-Hours Call Dashboard
              </p>

              <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
                {practiceName}
              </h1>

              <p className="mt-1 text-sm text-slate-300">
                Call activity and follow-up overview
              </p>
            </div>

            <div className="flex w-full items-center gap-3 sm:w-auto">
              <div className="mr-auto text-left sm:mr-0 sm:text-right">
                <p className="text-sm font-semibold text-white">
                  {profile?.full_name || "Office user"}
                </p>

                <p className="text-xs capitalize text-slate-300">
                  {profile?.role || "Team member"}
                </p>
              </div>

              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-[#367EE9] to-[#7159E8] font-semibold text-white">
                {(profile?.full_name || "U")
                  .charAt(0)
                  .toUpperCase()}
              </div>

              <button
                onClick={handleSignOut}
                className="rounded-lg border border-white/30 px-3 py-2 text-sm font-medium text-white transition hover:bg-white/10"
              >
                Sign out
              </button>
            </div>
          </div>
        </header>

        {/* Reporting period */}
        <section className="mb-6 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-800">
                Reporting period
              </h2>

              <p className="mt-1 text-xs text-slate-500">
                All dashboard figures and tables use this period.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
              {(
                [
                  ["24h", "Last 24 hours"],
                  ["week", "Last 7 days"],
                  ["month", "This month"],
                  ["custom", "Custom"],
                ] as [Period, string][]
              ).map(([value, label]) => (
                <button
                  key={value}
                  onClick={() => setPeriod(value)}
                  className={`rounded-lg px-3 py-2 text-sm font-medium transition ${
                    period === value
                      ? "bg-gradient-to-r from-[#367EE9] to-[#7159E8] text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {period === "custom" && (
            <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:flex-wrap sm:items-end sm:gap-4">
              <label className="block w-full sm:w-auto">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  Start date
                </span>

                <input
                  type="date"
                  value={customStart}
                  onChange={(e) => setCustomStart(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:w-auto"
                />
              </label>

              <label className="block w-full sm:w-auto">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  End date
                </span>

                <input
                  type="date"
                  value={customEnd}
                  min={customStart || undefined}
                  onChange={(e) => setCustomEnd(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:w-auto"
                />
              </label>

              <button
                onClick={loadDashboard}
                disabled={!customStart || !customEnd || loading}
                className="w-full rounded-lg bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
              >
                Apply dates
              </button>
            </div>
          )}
        </section>

        {/* Error */}
        {error && (
          <div className="mb-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
            Loading dashboard...
          </div>
        ) : (
          <>
            {/* Summary cards */}
            <section className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <SummaryCard
                label="Total calls"
                value={calls.length}
                description="Calls in selected period"
                color="blue"
              />

              <SummaryCard
                label="Appointment requests"
                value={activeAppointmentRequests}
                description="With a task to do or in progress"
                color="purple"
              />

              <ActiveTaskCard
                total={activeTasks.length}
                toDo={toDoTasks.length}
                inProgress={inProgressTasks.length}
              />

              <SummaryCard
                label="Total call minutes"
                value={totalCallMinutes}
                description="Combined duration in selected period"
                color="amber"
              />
            </section>

            {/* Follow-up Tasks */}
            <section className="mb-8 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <div className="border-b border-slate-200 px-5 py-4">
                <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
                  <div>
                    <h2 className="font-semibold text-slate-900">
                      Follow-up Tasks
                    </h2>

                    <p className="mt-1 text-xs text-slate-500">
                      Review, filter, and update tasks requiring attention.
                    </p>
                  </div>

                  <span className="w-fit rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">
                    {followUpRows.length} items
                  </span>
                </div>
              </div>
              <div className="hidden w-full overflow-hidden xl:block">
                  <table className="w-full table-fixed divide-y divide-slate-200">
                    <colgroup>
                      <col style={{ width: "11%" }} />
                      <col style={{ width: "11%" }} />
                      <col style={{ width: "10%" }} />
                      <col style={{ width: "13%" }} />
                      <col style={{ width: "25%" }} />
                      <col style={{ width: "8%" }} />
                      <col style={{ width: "12%" }} />
                      <col style={{ width: "10%" }} />
                    </colgroup>
              <thead className="bg-slate-50">
                    <tr>
                      <FilterHeader
                        label="Caller name"
                        type="text"
                        value={nameFilter}
                        onChange={setNameFilter}
                        placeholder="Search name..."
                      />

                      <FilterHeader
                        label="Phone number"
                        type="text"
                        value={phoneFilter}
                        onChange={setPhoneFilter}
                        placeholder="Search phone..."
                      />

                      <FilterHeader
                        label="Task type"
                        type="select"
                        value={purposeFilter}
                        onChange={setPurposeFilter}
                        options={TASK_TYPE_FILTER_OPTIONS}
                      />

                      <FilterHeader
                        label="Call summary"
                        type="text"
                        value={summaryFilter}
                        onChange={setSummaryFilter}
                        placeholder="Search summary..."
                      />

                      <FilterHeader
                        label="Follow-up action"
                        type="text"
                        value={actionFilter}
                        onChange={setActionFilter}
                        placeholder="Search action..."
                      />

                      <FilterHeader
                        label="Priority"
                        type="select"
                        value={priorityFilter}
                        onChange={setPriorityFilter}
                        options={PRIORITY_FILTER_OPTIONS}
                      />

                      <FilterHeader
                        label="Task status"
                        type="select"
                        value={statusFilter}
                        onChange={setStatusFilter}
                        options={STATUS_FILTER_OPTIONS}
                      />

                      <th className="px-4 py-3 text-left align-top text-xs font-semibold uppercase text-slate-500">
                        Modified by
                      </th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-100">
                    {paginatedFollowUpRows.map(({ task, call }) => {
                      const priority =
                        task?.priority ||
                        call?.priority ||
                        "Low";

                      const status =
                        task?.status || "Task missing";

                      const action = getFollowUpAction(call, task);

                      return (
                        <tr
                          key={
                            task
                              ? `task-${task.id}`
                              : `missing-${call?.id}`
                          }
                          className="hover:bg-slate-50"
                        >
                          {/* Caller name */}
                          <td className="px-5 py-4">
                            <p className="break-words text-sm font-medium text-slate-800">
                              {call
                                ? getCallDisplayName(call, task)
                                : "Not provided"}
                            </p>
                          </td>

                          {/* Caller phone */}
                          <td className="whitespace-nowrap px-5 py-4 text-sm text-slate-700">
                            {call
                              ? getCallDisplayPhone(call, task)
                              : task?.caller_phone || "Not available"}
                          </td>

                          {/* Task type */}
                          <td className="px-3 py-4 text-sm text-slate-700">
                            {getTaskType(call)}
                          </td>

                          {/* Summary */}
                          <td className="px-3 py-4">
                          <p className="whitespace-normal break-words text-sm text-slate-700">
                              {getCallSummary(call, task)}
                          </p>
                        </td>

                          {/* Follow-up action */}
                          <td className="max-w-xs px-5 py-4">
                          <p className="whitespace-normal break-words text-sm text-slate-700">
                              {action}
                            </p>

                            {call && (
                              <button
                                onClick={() => setSelectedCall(call)}
                                className="mt-2 text-xs font-semibold text-blue-700 hover:underline"
                              >
                                View details
                              </button>
                            )}
                          </td>

                          {/* Priority */}
                          <td className="px-3 py-4">
                            <PriorityBadge priority={priority} />
                          </td>

                          {/* Task status */}
                          <td className="whitespace-nowrap px-5 py-4">
                            <TaskStatusControl
                              task={task}
                              status={status}
                              updating={updatingTaskId === task?.id}
                              onChange={updateTaskStatus}
                            />
                          </td>

                          {/* Modified by: empty until staff change the task */}
                          <td className="px-4 py-4">
                            <ModifiedBy task={task} />
                          </td>
                        </tr>
                      );
                    })}

                    {followUpRows.length === 0 && (
                      <tr>
                        <td
                          colSpan={8}
                          className="px-5 py-10 text-center text-sm text-slate-500"
                        >
                          No follow-up items match your filters.
                        </td>
                      </tr>
                    )}

                    {followUpRows.length > 0 &&
                      paginatedFollowUpRows.length === 0 && (
                        <tr>
                          <td
                            colSpan={8}
                            className="px-5 py-10 text-center text-sm text-slate-500"
                          >
                            No items on this page.
                          </td>
                        </tr>
                      )}
                  </tbody>
                </table>
              </div>

              {/* Phones, tablets and small laptops: filters + one card per follow-up */}
              <div className="xl:hidden">
                <details className="border-b border-slate-200 bg-slate-50 px-4 py-3">
                  <summary className="cursor-pointer text-sm font-semibold text-slate-700">
                    Filters
                  </summary>

                  <div className="mt-3 grid grid-cols-1 gap-3">
                    <FilterField label="Caller name" type="text" value={nameFilter} onChange={setNameFilter} placeholder="Search name..." />
                    <FilterField label="Phone number" type="text" value={phoneFilter} onChange={setPhoneFilter} placeholder="Search phone..." />
                    <FilterField label="Task type" type="select" value={purposeFilter} onChange={setPurposeFilter} options={TASK_TYPE_FILTER_OPTIONS} />
                    <FilterField label="Call summary" type="text" value={summaryFilter} onChange={setSummaryFilter} placeholder="Search summary..." />
                    <FilterField label="Follow-up action" type="text" value={actionFilter} onChange={setActionFilter} placeholder="Search action..." />
                    <FilterField label="Priority" type="select" value={priorityFilter} onChange={setPriorityFilter} options={PRIORITY_FILTER_OPTIONS} />
                    <FilterField label="Task status" type="select" value={statusFilter} onChange={setStatusFilter} options={STATUS_FILTER_OPTIONS} />
                  </div>
                </details>

                <ul className="divide-y divide-slate-100">
                  {paginatedFollowUpRows.map(({ task, call }) => (
                    <FollowUpCard
                      key={task ? `task-${task.id}` : `missing-${call?.id}`}
                      task={task}
                      call={call}
                      updating={updatingTaskId === task?.id}
                      onStatusChange={updateTaskStatus}
                      onView={setSelectedCall}
                    />
                  ))}
                </ul>

                {followUpRows.length === 0 && (
                  <p className="px-5 py-10 text-center text-sm text-slate-500">
                    No follow-up items match your filters.
                  </p>
                )}
              </div>

              <Pagination
                page={followUpPage}
                totalItems={followUpRows.length}
                onPageChange={setFollowUpPage}
              />
            </section>

            {/* Consent declined / not granted */}
            <section className="mb-8 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <div className="flex flex-col justify-between gap-2 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center">
                <div>
                  <h2 className="font-semibold text-slate-900">
                    Consent Declined
                  </h2>

                  <p className="mt-1 text-xs text-slate-500">
                    Limited call records where AI consent was not granted.
                  </p>
                </div>

                <span className="w-fit rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                  {limitedConsentCalls.length} calls
                </span>
              </div>

              <ul className="divide-y divide-slate-100 md:hidden">
                {paginatedConsentCalls.map((call) => (
                  <li key={call.id} className="px-4 py-4">
                    <p className="break-words text-sm font-semibold text-slate-900">
                      {getCallDisplayName(call)}
                    </p>
                    <PhoneText value={getCallDisplayPhone(call)} />
                  </li>
                ))}

                {limitedConsentCalls.length === 0 && (
                  <li className="px-5 py-10 text-center text-sm text-slate-500">
                    No calls without granted consent in this period.
                  </li>
                )}
              </ul>

              <div className="hidden overflow-x-auto md:block">
                <table className="min-w-full divide-y divide-slate-200">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Caller name
                      </th>

                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Caller phone number
                      </th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-100">
                    {paginatedConsentCalls.map((call) => (
                      <tr
                        key={call.id}
                        className="hover:bg-slate-50"
                      >
                        <td className="whitespace-nowrap px-5 py-4 text-sm font-medium text-slate-800">
                          {getCallDisplayName(call)}
                        </td>

                        <td className="whitespace-nowrap px-5 py-4 text-sm text-slate-700">
                          {getCallDisplayPhone(call)}
                        </td>
                      </tr>
                    ))}

                    {limitedConsentCalls.length === 0 && (
                      <tr>
                        <td
                          colSpan={2}
                          className="px-5 py-10 text-center text-sm text-slate-500"
                        >
                          No calls without granted consent in this period.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <Pagination
                page={consentPage}
                totalItems={limitedConsentCalls.length}
                onPageChange={setConsentPage}
              />
            </section>

            {/* All Calls */}
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              <div className="flex flex-col justify-between gap-2 border-b border-slate-200 px-5 py-4 sm:flex-row sm:items-center">
                <div>
                  <h2 className="font-semibold text-slate-900">
                    All Calls
                  </h2>

                  <p className="mt-1 text-xs text-slate-500">
                    All calls where AI consent was granted.
                  </p>
                </div>

                <span className="w-fit rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
                  {callSearch.trim() === ""
                    ? `${grantedCalls.length} calls`
                    : `${allCalls.length} of ${grantedCalls.length} calls`}
                </span>
              </div>

              <div className="border-b border-slate-200 px-5 py-3">
                <label className="block">
                  <span className="sr-only">Search all calls</span>
                  <input
                    type="search"
                    value={callSearch}
                    onChange={(e) => setCallSearch(e.target.value)}
                    placeholder="Search by name, phone, summary, or reason…"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none placeholder:text-slate-400 focus:border-[#367EE9] focus:ring-1 focus:ring-[#367EE9] sm:max-w-md"
                  />
                </label>
                {callSearch.trim() !== "" && (
                  <p className="mt-2 text-xs text-slate-500">
                    {allCalls.length} of {grantedCalls.length} calls match.{" "}
                    <button
                      type="button"
                      onClick={() => setCallSearch("")}
                      className="font-semibold text-blue-700 hover:underline"
                    >
                      Clear search
                    </button>
                  </p>
                )}
              </div>

              <ul className="divide-y divide-slate-100 md:hidden">
                {paginatedAllCalls.map((call) => (
                  <li key={call.id} className="px-4 py-4">
                    <p className="break-words text-sm font-semibold text-slate-900">
                      {getCallDisplayName(call)}
                    </p>
                    <PhoneText value={getCallDisplayPhone(call)} />

                    <p className="mt-2 line-clamp-3 break-words text-sm text-slate-700">
                      {call.summary || "No summary available"}
                    </p>

                    <button
                      onClick={() => setSelectedCall(call)}
                      className="mt-2 text-xs font-semibold text-blue-700 hover:underline"
                    >
                      View details
                    </button>
                  </li>
                ))}

                {allCalls.length === 0 && (
                  <li className="px-5 py-10 text-center text-sm text-slate-500">
                    {callSearch.trim() === ""
                      ? "No calls with granted consent in this period."
                      : "No calls match your search."}
                  </li>
                )}
              </ul>

              <div className="hidden overflow-x-auto md:block">
                <table className="min-w-full divide-y divide-slate-200">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Caller name
                      </th>

                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Caller phone number
                      </th>

                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Call summary
                      </th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-100">
                    {paginatedAllCalls.map((call) => (
                      <tr
                        key={call.id}
                        className="hover:bg-slate-50"
                      >
                        <td className="whitespace-nowrap px-5 py-4 text-sm font-medium text-slate-800">
                          {getCallDisplayName(call)}
                        </td>

                        <td className="whitespace-nowrap px-5 py-4 text-sm text-slate-700">
                          {getCallDisplayPhone(call)}
                        </td>

                        <td className="max-w-xl px-5 py-4">
                          <p className="line-clamp-3 text-sm text-slate-700">
                            {call.summary || "No summary available"}
                          </p>

                          <button
                            onClick={() => setSelectedCall(call)}
                            className="mt-2 text-xs font-semibold text-blue-700 hover:underline"
                          >
                            View details
                          </button>
                        </td>
                      </tr>
                    ))}

                    {allCalls.length === 0 && (
                      <tr>
                        <td
                          colSpan={3}
                          className="px-5 py-10 text-center text-sm text-slate-500"
                        >
                          {callSearch.trim() === ""
                            ? "No calls with granted consent in this period."
                            : "No calls match your search."}
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              <Pagination
                page={allCallsPage}
                totalItems={allCalls.length}
                onPageChange={setAllCallsPage}
              />
            </section>
          </>
        )}
      </div>

      {/* Call details popup */}
      {selectedCall && isConsentGranted(selectedCall) && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 sm:items-center sm:p-4"
          onClick={() => setSelectedCall(null)}
        >
          <div
            className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-t-2xl bg-white shadow-xl sm:max-h-[90vh] sm:rounded-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-4 sm:px-6">
              <div>
                <h2 className="text-lg font-bold">
                  Call details
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  {formatDateTime(selectedCall.created_at)}
                </p>
              </div>

              <button
                onClick={() => setSelectedCall(null)}
                className="rounded-lg px-3 py-2 text-sm text-slate-500 hover:bg-slate-100"
              >
                Close
              </button>
            </div>

            <div className="space-y-6 p-4 sm:p-6">
              <DetailSection title="Call information">
                <Detail label="Caller name">
                  {getCallDisplayName(selectedCall)}
                </Detail>

                <Detail label="Caller phone">
                  {getCallDisplayPhone(selectedCall)}
                </Detail>

                <Detail label="Call purpose">
                  {displayValue(selectedCall.call_purpose)}
                </Detail>

                <Detail label="Call status">
                  {displayValue(selectedCall.call_status)}
                </Detail>

                <Detail label="Call duration">
                  {formatDuration(
                    selectedCall.call_duration_seconds
                  )}
                </Detail>

                <Detail label="AI consent">
                  {displayValue(selectedCall.consent_status)}
                </Detail>
              </DetailSection>

              <DetailSection title="Patient information">
                <Detail label="Patient name">
                  {displayValue(selectedCall.patient_name)}
                </Detail>

                <Detail label="Patient phone">
                  {displayValue(selectedCall.patient_phone)}
                </Detail>

                <Detail label="Patient type">
                  {displayValue(selectedCall.patient_type)}
                </Detail>

                <Detail label="Caller relationship">
                  {displayValue(
                    selectedCall.caller_relationship
                  )}
                </Detail>
              </DetailSection>

              <DetailSection title="Appointment information">
                <Detail label="Service requested">
                  {displayValue(
                    selectedCall.service_requested
                  )}
                </Detail>

                <Detail label="Reason for visit">
                  {displayValue(
                    selectedCall.reason_for_visit
                  )}
                </Detail>

                <Detail label="Preferred appointment">
                  {displayValue(
                    selectedCall.preferred_appointment_datetime
                  )}
                </Detail>

                <Detail label="Existing appointment">
                  {displayValue(
                    selectedCall.existing_appointment_datetime
                  )}
                </Detail>

                <Detail label="Appointment change">
                  {displayValue(
                    selectedCall.appointment_change_type
                  )}
                </Detail>

                <Detail label="Preferred callback time">
                  {displayValue(
                    selectedCall.preferred_callback_time
                  )}
                </Detail>
              </DetailSection>

              <DetailSection title="Follow-up information">
                <Detail label="Requires follow-up">
                  {selectedCall.requires_follow_up ? "Yes" : "No"}
                </Detail>

                <Detail label="Priority">
                  {displayValue(
                    selectedTask?.priority || selectedCall.priority
                  )}
                </Detail>

                <Detail label="Follow-up reason">
                  {displayValue(
                    selectedCall.follow_up_reason
                  )}
                </Detail>

                <Detail label="Suggested action">
                  {displayValue(
                    selectedCall.suggested_action
                  )}
                </Detail>

                <Detail label="Modified by">
                  {formatModifiedBy(selectedTask)}
                </Detail>
              </DetailSection>

              {selectedTask && (
                <TaskHistorySection
                  key={selectedTask.id}
                  taskId={selectedTask.id}
                />
              )}

              {selectedCall.summary && (
                <div>
                  <h3 className="mb-2 text-sm font-semibold">
                    Call summary
                  </h3>

                  <p className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-6 text-slate-700">
                    {selectedCall.summary}
                  </p>
                </div>
              )}

              {selectedCall.transcript && (
                <div>
                  <h3 className="mb-2 text-sm font-semibold">
                    Transcript
                  </h3>

                  <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-xs leading-5 text-slate-700">
                    {selectedCall.transcript}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

// --------------------------------------------------
// Reusable components
// --------------------------------------------------

function SummaryCard({
  label,
  value,
  description,
  color,
}: {
  label: string;
  value: string | number;
  description: string;
  color: "blue" | "purple" | "amber";
}) {
  const colorStyles = {
    blue: "border-blue-200 bg-blue-50 text-blue-900",
    purple: "border-purple-200 bg-purple-50 text-purple-900",
    amber: "border-amber-200 bg-amber-50 text-amber-900",
  };

  const valueStyles = {
    blue: "text-blue-950",
    purple: "text-purple-950",
    amber: "text-amber-950",
  };

  return (
    <div
      className={`rounded-xl border p-5 shadow-sm ${colorStyles[color]}`}
    >
      <p className="text-sm font-semibold opacity-75">
        {label}
      </p>

      <p
        className={`mt-2 text-3xl font-bold tracking-tight ${valueStyles[color]}`}
      >
        {value}
      </p>

      <p className="mt-2 text-xs opacity-75">
        {description}
      </p>
    </div>
  );
}

function ActiveTaskCard({
  total,
  toDo,
  inProgress,
}: {
  total: number;
  toDo: number;
  inProgress: number;
}) {
  return (
    <div className="rounded-xl border border-blue-200 bg-blue-50 p-5 shadow-sm">
      <p className="text-sm font-semibold text-blue-900">
        Active follow-up tasks
      </p>

      <p className="mt-2 text-3xl font-bold tracking-tight text-blue-950">
        {total}
      </p>

      <p className="mt-1 text-xs text-blue-800">
        Tasks currently requiring attention
      </p>

      <div className="mt-4 grid grid-cols-2 gap-2">
        <div className="rounded-lg border border-blue-200 bg-white p-3">
          <p className="text-xs font-medium text-blue-700">
            To-Do
          </p>

          <p className="mt-1 text-xl font-bold text-blue-900">
            {toDo}
          </p>
        </div>

        <div className="rounded-lg border border-orange-200 bg-white p-3">
          <p className="text-xs font-medium text-orange-700">
            In Progress
          </p>

          <p className="mt-1 text-xl font-bold text-orange-900">
            {inProgress}
          </p>
        </div>
      </div>
    </div>
  );
}

type FilterFieldProps = {
  label: string;
  type: "text" | "select";
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  options?: [string, string][];
};

// 16px text on phones stops iOS from zooming the page when a field is focused.
const FILTER_INPUT_CLASS =
  "mt-2 block w-full rounded-md border border-slate-300 bg-white px-2 py-2 text-base font-normal normal-case text-slate-700 outline-none focus:border-[#367EE9] focus:ring-1 focus:ring-[#367EE9] sm:text-xs";

function FilterField({
  label,
  type,
  value,
  onChange,
  placeholder,
  options,
}: FilterFieldProps) {
  return (
    <label className="block text-xs font-semibold uppercase text-slate-500">
      <span>{label}</span>

      {type === "text" ? (
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          className={FILTER_INPUT_CLASS}
        />
      ) : (
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className={FILTER_INPUT_CLASS}
        >
          {(options || []).map(([optionValue, optionLabel]) => (
            <option key={optionValue} value={optionValue}>
              {optionLabel}
            </option>
          ))}
        </select>
      )}
    </label>
  );
}

function FilterHeader(props: FilterFieldProps) {
  return (
    <th className="min-w-44 px-4 py-3 text-left align-top">
      <FilterField {...props} />
    </th>
  );
}

function TaskStatusControl({
  task,
  status,
  updating,
  onChange,
}: {
  task: FollowUpTask | null;
  status: string;
  updating: boolean;
  onChange: (task: FollowUpTask, newStatus: string) => void;
}) {
  if (!task) {
    return (
      <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800">
        {status}
      </span>
    );
  }

  return (
    <select
      value={task.status}
      disabled={updating}
      onChange={(e) => onChange(task, e.target.value)}
      className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-base font-medium text-slate-700 disabled:opacity-50 sm:text-xs"
    >
      {TASK_STATUS_CHOICES.map((choice) => (
        <option key={choice} value={choice}>
          {choice}
        </option>
      ))}
    </select>
  );
}

// Shows a phone number; a real number becomes a tap-to-call link.
function PhoneText({ value }: { value: string }) {
  const dialable = value.replace(/[^\d+]/g, "");
  const isNumber = dialable.replace(/\D/g, "").length >= 5;

  return isNumber ? (
    <a
      href={`tel:${dialable}`}
      className="mt-1 block text-sm font-medium text-blue-700 underline-offset-2 hover:underline"
    >
      {value}
    </a>
  ) : (
    <p className="mt-1 text-sm text-slate-600">{value}</p>
  );
}

function FollowUpCard({
  task,
  call,
  updating,
  onStatusChange,
  onView,
}: {
  task: FollowUpTask | null;
  call: Call | null;
  updating: boolean;
  onStatusChange: (task: FollowUpTask, newStatus: string) => void;
  onView: (call: Call) => void;
}) {
  const priority = task?.priority || call?.priority || "Low";
  const status = task?.status || "Task missing";

  return (
    <li className="space-y-3 px-4 py-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="break-words text-sm font-semibold text-slate-900">
            {call ? getCallDisplayName(call, task) : "Not provided"}
          </p>

          <p className="mt-0.5 text-xs text-slate-500">
            {getTaskType(call)}
          </p>
        </div>

        <PriorityBadge priority={priority} />
      </div>

      <PhoneText
        value={
          call
            ? getCallDisplayPhone(call, task)
            : task?.caller_phone || "Not available"
        }
      />

      <div>
        <p className="text-xs font-medium text-slate-500">Summary</p>
        <p className="mt-0.5 break-words text-sm text-slate-700">
          {getCallSummary(call, task)}
        </p>
      </div>

      <div>
        <p className="text-xs font-medium text-slate-500">
          Follow-up action
        </p>
        <p className="mt-0.5 break-words text-sm text-slate-700">
          {getFollowUpAction(call, task)}
        </p>
      </div>

      <div>
        <p className="text-xs font-medium text-slate-500">Modified by</p>
        <div className="mt-0.5">
          <ModifiedBy task={task} />
        </div>
      </div>

      <div className="flex items-center justify-between gap-3">
        {call ? (
          <button
            onClick={() => onView(call)}
            className="text-sm font-semibold text-blue-700 hover:underline"
          >
            View details
          </button>
        ) : (
          <span />
        )}

        <TaskStatusControl
          task={task}
          status={status}
          updating={updating}
          onChange={onStatusChange}
        />
      </div>
    </li>
  );
}

// Who last changed the task and when. Renders nothing until staff change it.
function ModifiedBy({ task }: { task: FollowUpTask | null }) {
  const name = task
    ? getModifierName(task.updated_by, task.updated_by_name)
    : "";

  if (!task || !name) return null;

  return (
    <>
      <p className="break-words text-sm font-medium text-slate-800">
        {name}
      </p>

      <p className="mt-0.5 text-xs text-slate-500">
        {formatDateTime(task.updated_at)}
      </p>
    </>
  );
}

// Audit trail of a task's status changes, loaded when the popup opens.
// The list stays empty when the status has never been changed.
function TaskHistorySection({ taskId }: { taskId: number }) {
  const router = useRouter();

  const [entries, setEntries] = useState<TaskStatusHistoryEntry[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;

    getTaskHistory(taskId)
      .then((loaded) => {
        if (!cancelled) setEntries(loaded);
      })
      .catch((err: unknown) => {
        if (cancelled) return;

        if (
          err instanceof ApiError &&
          err.status === HTTP_STATUS.unauthorized
        ) {
          router.replace(LOGIN_URL_SESSION_EXPIRED);
          return;
        }

        setFailed(true);
      });

    return () => {
      cancelled = true;
    };
  }, [taskId, router]);

  return (
    <section>
      <h3 className="mb-3 text-sm font-semibold text-slate-900">
        Status history
      </h3>

      {failed && (
        <p className="text-sm text-red-700">
          Could not load the status history.
        </p>
      )}

      {entries.length > 0 && (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {entries.map((entry) => (
            <li key={entry.id} className="px-4 py-3">
              <p className="text-sm font-medium text-slate-800">
                {entry.from_status
                  ? `${entry.from_status} → ${entry.to_status}`
                  : entry.to_status}
              </p>

              <p className="mt-0.5 text-xs text-slate-500">
                {[
                  getModifierName(
                    entry.changed_by,
                    entry.changed_by_name
                  ),
                  formatDateTime(entry.changed_at),
                ]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function PriorityBadge({ priority }: { priority: string }) {
  const normalized = normalize(priority);

  const styles =
    normalized === "urgent" || normalized === "high"
      ? "bg-red-50 text-red-700"
      : normalized === "low"
        ? "bg-slate-100 text-slate-600"
        : "bg-blue-50 text-blue-700";

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-semibold ${styles}`}
    >
      {priority || "Low"}
    </span>
  );
}

function DetailSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section>
      <h3 className="mb-3 text-sm font-semibold text-slate-900">
        {title}
      </h3>

      <div className="grid grid-cols-1 gap-4 rounded-lg border border-slate-200 p-4 sm:grid-cols-2">
        {children}
      </div>
    </section>
  );
}

function Detail({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div>
      <p className="text-xs font-medium text-slate-500">
        {label}
      </p>

      <p className="mt-1 break-words text-sm text-slate-800">
        {children}
      </p>
    </div>
  );
}

