
import { createClient } from "@supabase/supabase-js";
import { NextRequest, NextResponse } from "next/server";

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
const supabaseSecretKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
const webhookSecret = process.env.VAPI_WEBHOOK_SECRET;

const STRUCTURED_OUTPUT_ID =
  "c0273a68-cc9a-4a26-8c2e-05957923b236";

// --------------------------------------------------
// 1. HELPER FUNCTIONS
// --------------------------------------------------

function asText(value: unknown): string | null {
  if (typeof value === "string" && value.trim()) {
    return value.trim();
  }

  if (typeof value === "number") {
    return String(value);
  }

  return null;
}

function normalizeConsent(value: unknown): string {
  const consent = asText(value)?.toLowerCase();

  const validStatuses = [
    "granted",
    "declined",
    "withdrawn",
    "unclear",
    "not_obtained",
  ];

  return consent && validStatuses.includes(consent)
    ? consent
    : "not_obtained";
}

// --------------------------------------------------
// 2. GENERATE CALL SUMMARY
// --------------------------------------------------

function buildCallSummary(data: {
  callPurpose: string | null;
  patientType: string | null;
  callerRelationship: string | null;
  serviceRequested: string | null;
  reasonForVisit: string | null;
  preferredAppointmentDateTime: string | null;
  preferredCallbackTime: string | null;
  existingAppointmentDateTime: string | null;
  appointmentChangeType: string | null;
}): string {
  const patient =
    data.patientType === "new_patient"
      ? "New patient"
      : data.patientType === "existing_patient"
        ? "Existing patient"
        : "Patient";

  switch (data.callPurpose) {
    case "appointment_request":
      return `${patient} looking to book an appointment.`;

    case "rescheduling":
      return `${patient} looking to reschedule an appointment.`;

    case "cancellation":
      return `${patient} looking to cancel an appointment.`;

    case "callback_request":
      return "Caller requesting a callback.";

    case "emergency":
      return "Patient reporting a dental emergency.";

    case "billing":
      return "Caller enquiring about billing.";

    case "staff_message":
      return "Caller leaving a message for clinic staff.";

    default:
      return "Caller contacted the clinic with a general inquiry.";
  }
}

function buildFollowUpAction(data: {
  callPurpose: string | null;
  serviceRequested: string | null;
  preferredAppointmentDateTime: string | null;
  preferredCallbackTime: string | null;
  existingAppointmentDateTime: string | null;
  suggestedAction: string;
}): string {
  const service = data.serviceRequested?.trim();
  const appointment = data.preferredAppointmentDateTime?.trim();
  const existingAppointment = data.existingAppointmentDateTime?.trim();
  const callbackTime = data.preferredCallbackTime?.trim();

  switch (data.callPurpose) {
    case "appointment_request":
      return `Contact the patient to arrange ${
        service
          ? `a ${service.toLowerCase()} appointment`
          : "an appointment"
      }${appointment ? ` for ${appointment}` : ""}.`;

    case "rescheduling":
      return `Contact the patient to reschedule their existing appointment${
        existingAppointment
          ? ` currently scheduled for ${existingAppointment}`
          : ""
      }${appointment ? ` to ${appointment}` : ""}.`;

    case "cancellation":
      return `Contact the patient to process cancellation of their existing appointment${
        existingAppointment
          ? ` scheduled for ${existingAppointment}`
          : ""
      }.`;

    case "callback_request":
      return `Return the patient's call${
        callbackTime ? ` at ${callbackTime}` : ""
      } and address their request.`;

    case "emergency":
      return "Contact the patient promptly regarding their reported dental emergency.";

    case "staff_message":
      return "Review the patient's message and forward it to the appropriate clinic staff member.";

    case "billing":
      return "Contact the patient to address their billing inquiry.";

    default:
      return data.suggestedAction || "Review the call and determine the appropriate follow-up action.";
  }
}

// --------------------------------------------------
// 3. BUSINESS DECISIONS
// --------------------------------------------------

function getBusinessDecision(
  callPurpose: string | null,
  preferredAppointmentDateTime: string | null,
  existingAppointmentDateTime: string | null,
  startedAt: string | null
) {
  const callTime = startedAt
    ? new Date(startedAt).getTime()
    : NaN;

  function isWithin48Hours(dateTime: string | null): boolean {
    const appointmentTime = dateTime
      ? new Date(dateTime).getTime()
      : NaN;

    return (
      Number.isFinite(appointmentTime) &&
      Number.isFinite(callTime) &&
      appointmentTime >= callTime &&
      appointmentTime - callTime <= 48 * 60 * 60 * 1000
    );
  }

  const preferredWithin48Hours =
    isWithin48Hours(preferredAppointmentDateTime);

  const existingWithin48Hours =
    isWithin48Hours(existingAppointmentDateTime);

  if (callPurpose === "emergency") {
    return {
      requiresFollowUp: true,
      priority: "high",
      taskPriority: "High",
      followUpReason: "Dental emergency requiring clinic attention",
      suggestedAction: "Review the emergency request and contact the caller promptly",
    };
  }

  if (
    callPurpose === "appointment_request" ||
    callPurpose === "rescheduling" ||
    callPurpose === "cancellation"
  ) {
    const highPriority =
      callPurpose === "appointment_request"
        ? preferredWithin48Hours
        : callPurpose === "rescheduling"
          ? preferredWithin48Hours || existingWithin48Hours
          : existingWithin48Hours;

    return {
      requiresFollowUp: true,
      priority: highPriority ? "high" : "medium",
      taskPriority: highPriority ? "High" : "Normal",
      followUpReason:
        callPurpose === "appointment_request"
          ? "Patient requested an appointment"
          : callPurpose === "rescheduling"
            ? "Patient requested appointment rescheduling"
            : "Patient requested appointment cancellation",
      suggestedAction: highPriority
        ? "Contact the patient promptly regarding the appointment within 48 hours"
        : callPurpose === "cancellation"
          ? "Review and process the cancellation request"
          : "Contact the patient to coordinate an appointment",
    };
  }

  const decisions: Record<string, {
    requiresFollowUp: boolean;
    priority: string;
    taskPriority: string;
    followUpReason: string | null;
    suggestedAction: string;
  }> = {
    callback_request: {
      requiresFollowUp: true,
      priority: "medium",
      taskPriority: "Normal",
      followUpReason: "Caller requested a callback",
      suggestedAction: "Return the caller's phone call",
    },
    staff_message: {
      requiresFollowUp: true,
      priority: "medium",
      taskPriority: "Normal",
      followUpReason: "Caller left a message for clinic staff",
      suggestedAction: "Review the call details and respond to the caller",
    },
    billing: {
      requiresFollowUp: true,
      priority: "low",
      taskPriority: "Low",
      followUpReason: "Billing inquiry requires staff review",
      suggestedAction: "Review the billing inquiry and respond if necessary",
    },
  };

  return decisions[callPurpose ?? ""] ?? {
    requiresFollowUp: false,
    priority: "low",
    taskPriority: "Low",
    followUpReason: null,
    suggestedAction: "No staff follow-up indicated by the call purpose",
  };
}

// --------------------------------------------------
// 4. WEBHOOK
// --------------------------------------------------

export async function POST(request: NextRequest) {
  try {
    let durationSeconds: number | null = null;

    // Authenticate webhook.
    const authorization = request.headers.get("authorization");

    if (
      !webhookSecret ||
      authorization !== `Bearer ${webhookSecret}`
    ) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401 }
      );
    }

    if (!supabaseUrl || !supabaseSecretKey) {
      return NextResponse.json(
        { error: "Supabase configuration missing" },
        { status: 500 }
      );
    }

    const body = await request.json();
    const message = body.message;

    // Only process completed call reports.

    if (message?.type !== "end-of-call-report") {
      return NextResponse.json({
        received: true,
        ignored: true,
      });
    }

    const call = message.call ?? {};
    const customer = call.customer ?? {};
    const phoneNumber = call.phoneNumber ?? {};
    const artifact = message.artifact ?? {};

    const vapiCallId = call.id;

    if (!vapiCallId) {
      return NextResponse.json(
        { error: "Missing Vapi call ID" },
        { status: 400 }
      );
    }

    // --------------------------------------------------
    // 5. EXTRACT STRUCTURED OUTPUT
    // --------------------------------------------------

    const structuredOutputs =
      call.artifact?.structuredOutputs ??
      artifact.structuredOutputs ??
      {};

    const structuredOutput =
      structuredOutputs[STRUCTURED_OUTPUT_ID];

    const structured = structuredOutput?.result ?? null;

    const hasStructuredOutput =
      structured !== null &&
      typeof structured === "object" &&
      !Array.isArray(structured);

    if (!hasStructuredOutput) {
      console.warn(
        "Structured Output missing:",
        vapiCallId
      );
    }

    // Extract consent first.
    // No affirmative consent means minimal processing only.

    const consentStatus = normalizeConsent(
      hasStructuredOutput
        ? structured.consentStatus
        : null
    );

    const consentGranted = consentStatus === "granted";

    // --------------------------------------------------
    // 6. CONNECT TO SUPABASE
    // --------------------------------------------------

    const supabase = createClient(
      supabaseUrl,
      supabaseSecretKey,
      {
        auth: {
          persistSession: false,
          autoRefreshToken: false,
        },
      }
    );

    // Caller ID only.
    // Do not use AI-extracted patientPhone without consent.

    const callerPhone =
      asText(customer.number) ??
      asText(call.from);

    const startedAt =
      message.startedAt ??
      call.startedAt ??
      call.createdAt ??
      null;

    const endedAt =
      message.endedAt ??
      call.endedAt ??
      null;

    // Calculate duration once, before the consent decision.
    // This value is available to both storage paths.

    if (startedAt && endedAt) {
      const start = new Date(startedAt).getTime();
      const end = new Date(endedAt).getTime();

      if (
        Number.isFinite(start) &&
        Number.isFinite(end) &&
        end >= start
      ) {
        durationSeconds = Math.round(
          (end - start) / 1000
        );
      }
    }

    // --------------------------------------------------
    // 7. MINIMAL STORAGE: NO AFFIRMATIVE CONSENT
    // --------------------------------------------------

    if (!consentGranted) {
      console.log(
        `Minimal storage applied. Consent: ${consentStatus}`,
        vapiCallId
      );

      // Save only caller phone and call date/time,
      // plus the internal Vapi ID for deduplication.

      const declinedPatientName = asText(structured?.patientName);
      const declinedPatientPhone = asText(structured?.patientPhone);

      const minimalCallRecord = {
        vapi_call_id: vapiCallId,

        // Original number received by Vapi
        caller_phone: callerPhone,

        // Caller-provided details, if available
        caller_name: declinedPatientName ?? "Not provided",
        patient_name: declinedPatientName ?? "Not provided",
        patient_phone: declinedPatientPhone,

        call_started_at: startedAt,

        // Preserve the actual consent decision
        consent_status: consentStatus,

        // No additional call information for declined consent
        patient_type: null,
        caller_relationship: null,
        call_duration_seconds: durationSeconds,
        call_status: null,
        call_type: null,
        summary: null,
        transcript: null,
        follow_up_status: "Not applicable",
        call_purpose: null,
        service_requested: null,
        reason_for_visit: null,
        preferred_appointment_datetime: null,
        preferred_callback_time: null,
        existing_appointment_datetime: null,
        appointment_change_type: null,
        appointment_outcome: null,
        requires_follow_up: null,
        follow_up_reason: null,
        priority: null,
        suggested_action: null,
        structured_analysis: null,
        updated_at: new Date().toISOString(),
      };

      const { data: savedCall, error: saveError } =
        await supabase
          .from("calls")
          .upsert(minimalCallRecord, {
            onConflict: "vapi_call_id",
          })
          .select("id, vapi_call_id")
          .single();

      if (saveError || !savedCall) {
        console.error(
          "Minimal call save failed:",
          saveError?.message
        );

        return NextResponse.json(
          { error: "Could not save minimal call record" },
          { status: 500 }
        );
      }

      // Remove any existing task associated with this call.
      // This also prevents previously stored patient details
      // from remaining in the follow-up task table.

      const { error: deleteTaskError } = await supabase
        .from("follow_up_tasks")
        .delete()
        .eq("call_id", savedCall.id);

      if (deleteTaskError) {
        console.error(
          "Existing task cleanup failed:",
          deleteTaskError.message
        );

        return NextResponse.json(
          {
            error: "Call saved, but existing task cleanup failed",
            callId: savedCall.id,
          },
          { status: 500 }
        );
      }

      console.log(
        "Minimal call record saved. No follow-up task created:",
        savedCall.id
      );

      return NextResponse.json({
        success: true,
        callId: savedCall.id,
        consentStatus,
        minimalStorage: true,
        storedFields: ["caller_phone", "call_started_at"],
        requiresFollowUp: false,
        taskCreated: false,
      });
    }

    // --------------------------------------------------
    // 8. FULL PROCESSING: CONSENT GRANTED
    // --------------------------------------------------

    const callPurpose = asText(structured.callPurpose);
    const patientName = asText(structured.patientName);
    const patientPhone = asText(structured.patientPhone);
    const patientType = asText(structured.patientType);

    const callerRelationship = asText(
      structured.callerRelationship
    );

    const serviceRequested = asText(
      structured.serviceRequested
    );

    const reasonForVisit = asText(
      structured.reasonForVisit
    );

    const preferredAppointmentDateTime = asText(
      structured.preferredAppointmentDateTime
    );

    const preferredCallbackTime = asText(
      structured.preferredCallbackTime
    );

    const existingAppointmentDateTime = asText(
      structured.existingAppointmentDateTime
    );

    const appointmentChangeType = asText(
      structured.appointmentChangeType
    );

    const callerName =
      patientName ??
      asText(customer.name) ??
      "Unknown caller";

    const transcript =
      asText(artifact.transcript) ??
      asText(call.artifact?.transcript);

    // Generate summary.

    const summary = buildCallSummary({
      callPurpose,
      patientType,
      callerRelationship,
      serviceRequested,
      reasonForVisit,
      preferredAppointmentDateTime,
      preferredCallbackTime,
      existingAppointmentDateTime,
      appointmentChangeType,
    });

    // Determine business decisions.

    const businessDecision = getBusinessDecision(
      callPurpose,
      preferredAppointmentDateTime,
      existingAppointmentDateTime,
      startedAt
    );

    const requiresFollowUp =
      businessDecision.requiresFollowUp;

    const priority = businessDecision.priority;
    const taskPriority = businessDecision.taskPriority;

    const followUpReason =
      businessDecision.followUpReason;

    const suggestedAction =
      businessDecision.suggestedAction;

    // --------------------------------------------------
    // 9. CALL METADATA
    // --------------------------------------------------

    // Duration was already calculated before the consent check.
    // Do not calculate it again here.

    const callType =
      asText(call.direction) ??
      (phoneNumber.number ? "inbound" : null);

    // --------------------------------------------------
    // 10. CHECK EXISTING CALL
    // --------------------------------------------------

    const { data: existingCall, error: lookupError } =
      await supabase
        .from("calls")
        .select("id, follow_up_status")
        .eq("vapi_call_id", vapiCallId)
        .maybeSingle();

    if (lookupError) {
      console.error(
        "Call lookup failed:",
        lookupError.message
      );

      return NextResponse.json(
        { error: "Could not check existing call" },
        { status: 500 }
      );
    }

    const previousStatus =
      existingCall?.follow_up_status;

    let followUpStatus: string;

    if (
      previousStatus === "In Progress" ||
      previousStatus === "Resolved"
    ) {
      followUpStatus = previousStatus;
    } else if (requiresFollowUp) {
      followUpStatus = "New";
    } else {
      followUpStatus = "Not applicable";
    }

    // --------------------------------------------------
    // 11. SAVE FULL CALL RECORD
    // --------------------------------------------------

    const callRecord = {
      vapi_call_id: vapiCallId,

      caller_name: callerName,
      caller_phone: callerPhone,

      patient_name: patientName,
      patient_phone: patientPhone,
      patient_type: patientType,
      caller_relationship: callerRelationship,

      consent_status: consentStatus,

      call_started_at: startedAt,
      call_duration_seconds: durationSeconds,

      // endedReason is not a call status.
      call_status: call.status ?? "completed",

      call_type: callType,

      summary,
      transcript,

      follow_up_status: followUpStatus,

      call_purpose: callPurpose,
      service_requested: serviceRequested,
      reason_for_visit: reasonForVisit,

      preferred_appointment_datetime:
        preferredAppointmentDateTime,

      preferred_callback_time:
        preferredCallbackTime,

      existing_appointment_datetime:
        existingAppointmentDateTime,

      appointment_change_type:
        appointmentChangeType,

      appointment_outcome: null,

      requires_follow_up: requiresFollowUp,
      follow_up_reason: followUpReason,
      priority,
      suggested_action: suggestedAction,

      structured_analysis: structured,

      updated_at: new Date().toISOString(),
    };

    const { data: savedCall, error: callError } =
      await supabase
        .from("calls")
        .upsert(callRecord, {
          onConflict: "vapi_call_id",
        })
        .select("id, vapi_call_id")
        .single();

    if (callError || !savedCall) {
      console.error(
        "Call save failed:",
        callError?.message
      );

      return NextResponse.json(
        { error: "Could not save call" },
        { status: 500 }
      );
    }

    console.log("Call saved:", savedCall.id);

    // --------------------------------------------------
    // 12. CREATE OR UPDATE FOLLOW-UP TASK
    // --------------------------------------------------

    if (requiresFollowUp) {
      const taskTitle = `Follow up: ${
        callPurpose ??
        serviceRequested ??
        "Patient request"
      }`;

      const taskDescription = buildFollowUpAction({
        callPurpose,
        serviceRequested,
        preferredAppointmentDateTime,
        preferredCallbackTime,
        existingAppointmentDateTime,
        suggestedAction,
      });

      const taskRecord = {
        call_id: savedCall.id,
        title: taskTitle,
        description: taskDescription,
        caller_name: callerName,
        caller_phone: patientPhone ?? callerPhone,
        priority: taskPriority,
        status: "To-Do",
        due_at: null,
      };

      // Unique constraint on call_id prevents duplicate tasks.

      const { error: insertError } = await supabase
        .from("follow_up_tasks")
        .upsert(taskRecord, {
          onConflict: "call_id",
          ignoreDuplicates: true,
        });

      if (insertError) {
        console.error(
          "Follow-up task insert failed:",
          insertError.message
        );

        return NextResponse.json(
          {
            error: "Call saved, but task creation failed",
            callId: savedCall.id,
          },
          { status: 500 }
        );
      }

      // Update task details without resetting staff-managed
      // status, assignee or completion date.

      const { error: updateError } = await supabase
        .from("follow_up_tasks")
        .update({
          title: taskTitle,
          description: taskDescription,
          caller_name: callerName,
          caller_phone: patientPhone ?? callerPhone,
          priority: taskPriority,
          updated_at: new Date().toISOString(),
        })
        .eq("call_id", savedCall.id);

      if (updateError) {
        console.error(
          "Follow-up task update failed:",
          updateError.message
        );

        return NextResponse.json(
          {
            error: "Call saved, but task update failed",
            callId: savedCall.id,
          },
          { status: 500 }
        );
      }

      console.log(
        "Follow-up task saved:",
        savedCall.id
      );
    } else {
      console.log(
        "No follow-up required:",
        savedCall.id
      );
    }

    // --------------------------------------------------
    // 13. RETURN SUCCESS
    // --------------------------------------------------

    return NextResponse.json({
      success: true,
      callId: savedCall.id,
      vapiCallId: savedCall.vapi_call_id,
      consentStatus,
      minimalStorage: false,
      requiresFollowUp,
      taskCreatedOrUpdated: requiresFollowUp,
      structuredOutputReceived: hasStructuredOutput,
    });

  } catch (error) {
    console.error("Vapi webhook error:", error);

    return NextResponse.json(
      { error: "Webhook processing failed" },
      { status: 500 }
    );
  }
}
