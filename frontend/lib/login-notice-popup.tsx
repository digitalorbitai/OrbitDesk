"use client";

import type { Call, Period } from "@/lib/api-types";

// "Calls since your last login" popup (see the idle-logout + login-popup spec).
// The notice itself is one-shot state kept in memory in api-client.ts — never
// localStorage — and is consumed once by the landing page.

/** Start of the reporting period as a UTC timestamp, or null when unknown. */
export function periodStartMs(period: Period, customStart: string): number | null {
  const now = Date.now();
  switch (period) {
    case "today": {
      const parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: "America/Toronto",
        year: "numeric",
        month: "numeric",
        day: "numeric",
      }).formatToParts(new Date());
      const year = Number(parts.find((p) => p.type === "year")?.value ?? 0);
      const month = Number(parts.find((p) => p.type === "month")?.value ?? 0);
      const day = Number(parts.find((p) => p.type === "day")?.value ?? 0);
      return Date.UTC(year, month - 1, day, 5);
    }
    case "pilot":
      return Date.UTC(2026, 11, 23, 23, 30);
    case "24h":
      return now - 24 * 60 * 60 * 1000;
    case "week":
      return now - 7 * 24 * 60 * 60 * 1000;
    case "month": {
      const parts = new Intl.DateTimeFormat("en-CA", {
        timeZone: "America/Toronto",
        year: "numeric",
        month: "numeric",
      }).formatToParts(new Date());
      const year = Number(parts.find((p) => p.type === "year")?.value ?? 0);
      const month = Number(parts.find((p) => p.type === "month")?.value ?? 0);
      // 05:00 UTC is 00:00 EST / 01:00 EDT on the 1st — safely inside the month.
      return Date.UTC(year, month - 1, 1, 5);
    }
    case "custom":
      return customStart ? new Date(`${customStart}T00:00:00`).getTime() : null;
  }
}

/**
 * Breakdown of the calls since the last login, counted from the calls already
 * loaded for the period — or null when the loaded period does not cover the
 * whole window since the previous login. Never guess: when in doubt, the
 * popup shows only the total.
 */
export function loginNoticeBreakdown(
  calls: Call[],
  previousLastLoginAt: string,
  period: Period,
  customStart: string
): { followUp: number; emergency: number } | null {
  const previous = new Date(previousLastLoginAt).getTime();
  if (Number.isNaN(previous)) return null;
  const start = periodStartMs(period, customStart);
  if (start === null || previous < start) return null;
  let followUp = 0;
  let emergency = 0;
  for (const call of calls) {
    const created = call.created_at ? new Date(call.created_at).getTime() : NaN;
    if (Number.isNaN(created) || created <= previous) continue;
    if (call.requires_follow_up === true) followUp += 1;
    if ((call.call_purpose || "").toLowerCase().trim() === "emergency") {
      emergency += 1;
    }
  }
  return { followUp, emergency };
}

export function LoginNoticePopup({
  callsSinceLastLogin,
  followUpCount,
  emergencyCount,
  onViewCalls,
  onDismiss,
}: {
  callsSinceLastLogin: number;
  /** Null when the loaded period does not cover the window: show no breakdown. */
  followUpCount: number | null;
  emergencyCount: number | null;
  onViewCalls: () => void;
  onDismiss: () => void;
}) {
  const breakdown: string[] = [];
  if (followUpCount !== null && followUpCount > 0) {
    breakdown.push(`${followUpCount} need follow-up`);
  }
  if (emergencyCount !== null && emergencyCount > 0) {
    breakdown.push(
      `${emergencyCount} ${emergencyCount === 1 ? "emergency" : "emergencies"}`
    );
  }

  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-label="Calls since your last login"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-sm rounded-md border border-[#E6DFD3] bg-white p-6 shadow-xl">
        <h2 className="text-lg font-semibold text-[#1B2625]">
          {callsSinceLastLogin}{" "}
          {callsSinceLastLogin === 1 ? "call" : "calls"} received by AI since
          your last login
        </h2>
        {breakdown.length > 0 && (
          <p className="mt-2 text-sm text-[#56615F]">{breakdown.join(" · ")}</p>
        )}
        <div className="mt-5 flex gap-3">
          <button
            onClick={onViewCalls}
            autoFocus
            className="flex-1 rounded-[4px] bg-[#0B5F59] px-4 py-2 text-sm font-medium text-white hover:bg-[#084C47] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B5F59]"
          >
            View calls
          </button>
          <button
            onClick={onDismiss}
            className="flex-1 rounded-[4px] border border-[#CFC7B8] bg-white px-4 py-2 text-sm font-medium text-[#1B2625] hover:bg-[#F3EEE6] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B5F59]"
          >
            Dismiss
          </button>
        </div>
      </div>
    </div>
  );
}
