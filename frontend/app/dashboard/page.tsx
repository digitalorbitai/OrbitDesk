
"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import { supabase } from "@/lib/supabase-client";

type Period = "24h" | "week" | "month" | "custom";

type Call = {
  id: number;
  vapi_call_id: string | null;
  caller_phone: string | null;
  caller_name: string | null;
  call_started_at: string | null;
  created_at: string;
  call_duration_seconds: number | null;
  call_status: string | null;
  call_type: string | null;
  summary: string | null;
  transcript: string | null;
  follow_up_status: string;
  call_purpose: string | null;
  service_requested: string | null;
  preferred_appointment_datetime: string | null;
  preferred_callback_time: string | null;
  requires_follow_up: boolean | null;
  follow_up_reason: string | null;
  priority: string | null;
  suggested_action: string | null;
  structured_analysis: Record<string, unknown> | null;
  consent_status: string | null;
  patient_name: string | null;
  patient_phone: string | null;
  patient_type: string | null;
  caller_relationship: string | null;
  reason_for_visit: string | null;
  existing_appointment_datetime: string | null;
  appointment_change_type: string | null;
};

type FollowUpTask = {
  id: number;
  call_id: number | null;
  title: string;
  description: string | null;
  caller_name: string | null;
  caller_phone: string | null;
  priority: string;
  status: string;
  assigned_to: string | null;
  due_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
};

type Profile = {
  full_name: string;
  role: string;
};

type FollowUpRow = {
  task: FollowUpTask | null;
  call: Call | null;
  missing: boolean;
};

const TIME_ZONE = "America/Toronto";
const PAGE_SIZE = 10;

const PRIORITY_RANK: Record<string, number> = {
  urgent: 0,
  high: 1,
  normal: 2,
  low: 3,
};

// --------------------------------------------------
// Date helpers
// --------------------------------------------------

function getDateRange(
  period: Period,
  customStart: string,
  customEnd: string
) {
  const now = new Date();

  if (period === "24h") {
    return {
      start: new Date(now.getTime() - 24 * 60 * 60 * 1000),
      end: now,
    };
  }

  if (period === "week") {
    const start = new Date(now);
    start.setDate(start.getDate() - 7);

    return { start, end: now };
  }

  if (period === "month") {
    return {
      start: new Date(now.getFullYear(), now.getMonth(), 1),
      end: now,
    };
  }

  if (period === "custom" && customStart && customEnd) {
    return {
      start: new Date(`${customStart}T00:00:00`),
      end: new Date(`${customEnd}T23:59:59.999`),
    };
  }

  return {
    start: new Date(now.getTime() - 24 * 60 * 60 * 1000),
    end: now,
  };
}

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
  return PRIORITY_RANK[normalize(priority)] ?? 2;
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
      const {
        data: { session },
        error: sessionError,
      } = await supabase.auth.getSession();

      if (sessionError) throw sessionError;

      if (!session?.user) {
        setCalls([]);
        setTasks([]);
        setProfile(null);
        setError("Your session has expired. Please log in again.");
        return;
      }

      const user = session.user;

      const [profileResult, settingsResult] = await Promise.all([
        supabase
          .from("profiles")
          .select("full_name, role")
          .eq("id", user.id)
          .maybeSingle(),

        supabase
          .from("office_settings")
          .select("practice_name")
          .limit(1)
          .maybeSingle(),
      ]);

      if (profileResult.error) throw profileResult.error;
      if (settingsResult.error) throw settingsResult.error;

      setProfile(profileResult.data);

      setPracticeName(
        settingsResult.data?.practice_name || "Dental Office"
      );

      if (period === "custom" && (!customStart || !customEnd)) {
        setCalls([]);
        setTasks([]);
        return;
      }

      const range = getDateRange(
        period,
        customStart,
        customEnd
      );

      if (
        Number.isNaN(range.start.getTime()) ||
        Number.isNaN(range.end.getTime())
      ) {
        throw new Error("Invalid reporting dates.");
      }

      if (range.start > range.end) {
        setCalls([]);
        setTasks([]);
        setError("The start date cannot be after the end date.");
        return;
      }

      // Use created_at because existing records may have
      // call_started_at set to NULL.
      const { data: callsData, error: callsError } = await supabase
        .from("calls")
        .select("*")
        .gte("created_at", range.start.toISOString())
        .lte("created_at", range.end.toISOString())
        .order("created_at", { ascending: false })
        .limit(2000);

      if (callsError) throw callsError;

      const loadedCalls = (callsData || []) as Call[];

      // Only granted-consent calls are eligible for detailed
      // AI information and follow-up task display.
      const grantedCalls = loadedCalls.filter(isConsentGranted);

      const grantedCallIds = grantedCalls.map(
        (call) => call.id
      );

      let loadedTasks: FollowUpTask[] = [];

      if (grantedCallIds.length > 0) {
        const { data: tasksData, error: tasksError } =
          await supabase
            .from("follow_up_tasks")
            .select("*")
            .in("call_id", grantedCallIds)
            .order("created_at", { ascending: false });

        if (tasksError) throw tasksError;

        loadedTasks = (tasksData || []) as FollowUpTask[];
      }

      setCalls(loadedCalls);
      setTasks(loadedTasks);

    } catch (err: unknown) {
      console.error("Dashboard loading error:", err);

      setError(
        err instanceof Error
          ? err.message
          : "Unable to load dashboard data."
      );
    } finally {
      setLoading(false);
    }
  }, [period, customStart, customEnd]);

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
          task?.priority || call?.priority || "Normal"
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
  const allCalls = useMemo(
    () => grantedCalls,
    [grantedCalls]
  );

  const paginatedAllCalls = useMemo(
    () =>
      allCalls.slice(
        (allCallsPage - 1) * PAGE_SIZE,
        allCallsPage * PAGE_SIZE
      ),
    [allCalls, allCallsPage]
  );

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
      const normalizedStatus = normalize(newStatus);

      const validStatuses = [
        "To-Do",
        "In Progress",
        "Complete",
      ];

      if (!validStatuses.includes(newStatus)) {
        throw new Error("Invalid task status.");
      }

      const completedAt =
        normalizedStatus === "complete"
          ? new Date().toISOString()
          : null;

      const { error: taskError } = await supabase
        .from("follow_up_tasks")
        .update({
          status: newStatus,
          completed_at: completedAt,
          updated_at: new Date().toISOString(),
        })
        .eq("id", task.id);

      if (taskError) throw taskError;

      if (task.call_id !== null) {
        const callFollowUpStatus =
          normalizedStatus === "complete"
            ? "Resolved"
            : newStatus;

        const { error: callError } = await supabase
          .from("calls")
          .update({
            follow_up_status: callFollowUpStatus,
            updated_at: new Date().toISOString(),
          })
          .eq("id", task.call_id);

        if (callError) throw callError;
      }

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

        {/* Dark blue header */}
        <header className="-mx-4 -mt-8 mb-8 bg-[#102B4E] px-4 pt-10 pb-6 text-white shadow-md sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
         <div className="mx-auto flex max-w-7xl flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-semibold text-emerald-300">
                After-Hours Call Dashboard
              </p>

              <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
                {practiceName}
              </h1>

              <p className="mt-1 text-sm text-slate-300">
                Call activity and follow-up overview
              </p>
            </div>

            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="text-sm font-semibold text-white">
                  {profile?.full_name || "Office user"}
                </p>

                <p className="text-xs capitalize text-slate-300">
                  {profile?.role || "Team member"}
                </p>
              </div>

              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 font-semibold text-emerald-900">
                {(profile?.full_name || "U")
                  .charAt(0)
                  .toUpperCase()}
              </div>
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

            <div className="flex flex-wrap items-center gap-2">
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
                      ? "bg-emerald-700 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {period === "custom" && (
            <div className="mt-4 flex flex-wrap items-end gap-4 border-t border-slate-100 pt-4">
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  Start date
                </span>

                <input
                  type="date"
                  value={customStart}
                  onChange={(e) => setCustomStart(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>

              <label className="block">
                <span className="mb-1 block text-xs font-medium text-slate-600">
                  End date
                </span>

                <input
                  type="date"
                  value={customEnd}
                  min={customStart || undefined}
                  onChange={(e) => setCustomEnd(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </label>

              <button
                onClick={loadDashboard}
                disabled={!customStart || !customEnd || loading}
                className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50"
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
              <div className="w-full overflow-hidden">
                  <table className="w-full table-fixed divide-y divide-slate-200">
                    <colgroup>
                      <col style={{ width: "13%" }} />
                      <col style={{ width: "14%" }} />
                      <col style={{ width: "11%" }} />
                      <col style={{ width: "18%" }} />
                      <col style={{ width: "18%" }} />
                      <col style={{ width: "10%" }} />
                      <col style={{ width: "16%" }} />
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
                        options={[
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
                        ]}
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
                        options={[
                          ["all", "All priorities"],
                          ["urgent", "Urgent"],
                          ["high", "High"],
                          ["normal", "Normal"],
                          ["low", "Low"],
                        ]}
                      />

                      <FilterHeader
                        label="Task status"
                        type="select"
                        value={statusFilter}
                        onChange={setStatusFilter}
                        options={[
                          ["active", "Active only"],
                          ["all", "All statuses"],
                          ["to-do", "To-Do"],
                          ["in progress", "In Progress"],
                          ["complete", "Complete"],
                          ["task missing", "Task missing"],
                        ]}
                      />
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-slate-100">
                    {paginatedFollowUpRows.map(({ task, call }) => {
                      const priority =
                        task?.priority ||
                        call?.priority ||
                        "Normal";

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
                            <p className="text-sm font-medium text-slate-800">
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
                          <td className="px-5 py-4 text-sm text-slate-700">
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
                                className="mt-2 text-xs font-semibold text-emerald-700 hover:underline"
                              >
                                View details
                              </button>
                            )}
                          </td>

                          {/* Priority */}
                          <td className="px-5 py-4">
                            <PriorityBadge priority={priority} />
                          </td>

                          {/* Task status */}
                          <td className="whitespace-nowrap px-5 py-4">
                            {task ? (
                              <select
                                value={task.status}
                                disabled={updatingTaskId === task.id}
                                onChange={(e) =>
                                  updateTaskStatus(
                                    task,
                                    e.target.value
                                  )
                                }
                                className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-xs font-medium text-slate-700 disabled:opacity-50"
                              >
                                <option value="To-Do">
                                  To-Do
                                </option>

                                <option value="In Progress">
                                  In Progress
                                </option>

                                <option value="Complete">
                                  Complete
                                </option>
                              </select>
                            ) : (
                              <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-800">
                                {status}
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}

                    {followUpRows.length === 0 && (
                      <tr>
                        <td
                          colSpan={7}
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
                            colSpan={7}
                            className="px-5 py-10 text-center text-sm text-slate-500"
                          >
                            No items on this page.
                          </td>
                        </tr>
                      )}
                  </tbody>
                </table>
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

              <div className="overflow-x-auto">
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
                  {allCalls.length} calls
                </span>
              </div>

              <div className="overflow-x-auto">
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
                            className="mt-2 text-xs font-semibold text-emerald-700 hover:underline"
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
                          No calls with granted consent in this period.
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
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
          onClick={() => setSelectedCall(null)}
        >
          <div
            className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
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

            <div className="space-y-6 p-6">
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
                  {displayValue(selectedCall.priority)}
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
              </DetailSection>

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
    <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-5 shadow-sm">
      <p className="text-sm font-semibold text-emerald-900">
        Active follow-up tasks
      </p>

      <p className="mt-2 text-3xl font-bold tracking-tight text-emerald-950">
        {total}
      </p>

      <p className="mt-1 text-xs text-emerald-800">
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

function FilterHeader({
  label,
  type,
  value,
  onChange,
  placeholder,
  options,
}: {
  label: string;
  type: "text" | "select";
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  options?: [string, string][];
}) {
  return (
    <th className="min-w-44 px-4 py-3 text-left align-top text-xs font-semibold uppercase text-slate-500">
      <span>{label}</span>

      {type === "text" ? (
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          className="mt-2 block w-full rounded-md border border-slate-300 bg-white px-2 py-2 text-xs font-normal normal-case text-slate-700 outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
        />
      ) : (
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="mt-2 block w-full rounded-md border border-slate-300 bg-white px-2 py-2 text-xs font-normal normal-case text-slate-700 outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
        >
          {(options || []).map(([optionValue, optionLabel]) => (
            <option key={optionValue} value={optionValue}>
              {optionLabel}
            </option>
          ))}
        </select>
      )}
    </th>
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
      {priority || "Normal"}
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
