import type { Call } from "./api-types";

export type PurposeCategory =
  | "Callback"
  | "Appointment"
  | "Reschedule / Cancellation"
  | "General enquiry"
  | "Emergency"
  | "Others";

export type OthersBreakdown = {
  dropOffs: number;
  staffMessages: number;
  billing: number;
  spam: number;
  other: number;
};

export type PurposeChartCounts = {
  counts: Record<PurposeCategory, number>;
  othersBreakdown: OthersBreakdown;
};

function normalize(value: string | null | undefined) {
  return (value || "").toLowerCase().trim();
}

function hasText(value: unknown) {
  return typeof value === "string" && value.trim().length > 0;
}

function hasStaffMessageDetail(call: Call) {
  const analysis = call.structured_analysis;
  return (
    hasText(analysis?.staffMessageDetail) ||
    hasText(analysis?.reasonForVisit) ||
    hasText(call.reason_for_visit) ||
    hasText(analysis?.existingAppointmentDateTime) ||
    hasText(call.existing_appointment_datetime)
  );
}

export function purposeChartCounts(calls: Call[]): PurposeChartCounts {
  const counts: Record<PurposeCategory, number> = {
    Callback: 0,
    Appointment: 0,
    "Reschedule / Cancellation": 0,
    "General enquiry": 0,
    Emergency: 0,
    Others: 0,
  };
  const othersBreakdown: OthersBreakdown = {
    dropOffs: 0,
    staffMessages: 0,
    billing: 0,
    spam: 0,
    other: 0,
  };

  for (const call of calls) {
    switch (normalize(call.call_purpose)) {
      case "callback_request":
        counts.Callback += 1;
        break;
      case "appointment_request":
        counts.Appointment += 1;
        break;
      case "rescheduling":
      case "cancellation":
        counts["Reschedule / Cancellation"] += 1;
        break;
      case "general_inquiry":
        counts["General enquiry"] += 1;
        break;
      case "emergency":
        counts.Emergency += 1;
        break;
      case "staff_message":
        if (hasStaffMessageDetail(call)) {
          counts.Others += 1;
          othersBreakdown.staffMessages += 1;
        } else {
          counts.Callback += 1;
        }
        break;
      case "billing":
        counts.Others += 1;
        othersBreakdown.billing += 1;
        break;
      case "spam":
        counts.Others += 1;
        othersBreakdown.spam += 1;
        break;
      case "":
        counts.Others += 1;
        othersBreakdown.dropOffs += 1;
        break;
      default:
        counts.Others += 1;
        othersBreakdown.other += 1;
        break;
    }
  }

  return { counts, othersBreakdown };
}

export function othersBreakdownLabel(breakdown: OthersBreakdown) {
  const parts: string[] = [];
  if (breakdown.dropOffs > 0) {
    parts.push(
      `${breakdown.dropOffs} drop-off${breakdown.dropOffs === 1 ? "" : "s"}`
    );
  }
  if (breakdown.staffMessages > 0) {
    parts.push(
      `${breakdown.staffMessages} staff message${
        breakdown.staffMessages === 1 ? "" : "s"
      }`
    );
  }
  if (breakdown.billing > 0) parts.push(`${breakdown.billing} billing`);
  if (breakdown.spam > 0) parts.push(`${breakdown.spam} spam`);
  if (breakdown.other > 0) parts.push(`${breakdown.other} other`);
  return parts.length > 0 ? `Others: ${parts.join(" · ")}` : undefined;
}
