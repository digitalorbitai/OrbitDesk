

const API_KEY = process.env.VAPI_PRIVATE_API_KEY;
const ASSISTANT_ID = process.env.VAPI_ASSISTANT_ID;

const STRUCTURED_OUTPUT_ID = "c0273a68-cc9a-4a26-8c2e-05957923b236";

if (!API_KEY || !ASSISTANT_ID) {
  throw new Error(
    "Missing VAPI_PRIVATE_API_KEY or VAPI_ASSISTANT_ID in .env.local"
  );
}

const schema = {
  type: "object",
  additionalProperties: false,
  properties: {
    consentStatus: {
      type: "string",
      enum: ["granted", "declined", "withdrawn", "unclear", "not_obtained"],
      description:
        "The caller's consent status for AI transcription and processing. Use granted only after clear affirmative consent. Use declined if the caller refuses, withdrawn if consent is revoked, unclear if the response remains ambiguous, and not_obtained if consent was never established."
    },

    callPurpose: {
      type: "string",
      enum: [
        "appointment_request",
        "cancellation",
        "rescheduling",
        "emergency",
        "billing",
        "general_inquiry",
        "staff_message",
        "callback_request",
        "spam",
        "wrong_number",
        "other"
      ],
      description:
        "The main reason for the call, based on what the caller actually said."
    },

    patientName: {
      type: "string",
      description:
        "The caller's or patient's full name, if provided. Use an empty string if not provided."
    },

    patientPhone: {
      type: "string",
      description:
        "The phone number explicitly provided or confirmed by the caller for follow-up. Do not assume the caller ID is correct. Use an empty string if not provided."
    },

    patientType: {
      type: "string",
      enum: ["new_patient", "existing_patient", "unknown"],
      description:
        "Whether the caller identifies as a new or existing patient. Use unknown if not established."
    },

    callerRelationship: {
      type: "string",
      enum: [
        "self",
        "parent",
        "spouse",
        "caregiver",
        "other",
        "unknown"
      ],
      description:
        "The relationship of the caller to the patient. Use self if the caller is the patient. Use parent, spouse or caregiver where explicitly established. Use other for another identified relationship and unknown if not established."
    },

    serviceRequested: {
      type: "string",
      description:
        "The dental service or treatment the caller asks about or requests. Use an empty string if not applicable or not provided."
    },

    reasonForVisit: {
      type: "string",
      description:
        "The symptoms, dental concern, or reason the patient wants to visit the clinic, based on what the caller actually said. Do not infer a diagnosis. Use an empty string if not provided."
    },

    preferredAppointmentDateTime: {
      type: "string",
      description:
        "The caller's preferred date and time for a new appointment. Capture the date/time as stated, resolving relative dates when possible. Do not put callback times here. Use an empty string if not provided."
    },

    preferredCallbackTime: {
      type: "string",
      description:
        "A specific time or time window the caller explicitly requests for a return call. Do not confuse this with an appointment preference. Use an empty string if not provided."
    },

    existingAppointmentDateTime: {
      type: "string",
      description:
        "The date and time of an existing appointment that the caller wants to cancel or reschedule. Do not put a proposed alternative appointment here. Use an empty string if not provided."
    },

    appointmentChangeType: {
      type: "string",
      enum: ["cancellation", "rescheduling", "not_applicable", "unknown"],
      description:
        "For an existing appointment change, identify whether the caller wants cancellation or rescheduling. Use not_applicable for calls unrelated to appointment changes, and unknown if the intent is unclear."
    }
  },

  required: [
    "consentStatus",
    "callPurpose",
    "patientName",
    "patientPhone",
    "patientType",
    "callerRelationship",
    "serviceRequested",
    "reasonForVisit",
    "preferredAppointmentDateTime",
    "preferredCallbackTime",
    "existingAppointmentDateTime",
    "appointmentChangeType"
  ]
};

async function updateStructuredOutput() {
  const url =
    `https://api.vapi.ai/structured-output/${STRUCTURED_OUTPUT_ID}?schemaOverride=true`;

  const payload = {
    name: "Dental Call Analysis",
    type: "ai",
    assistantIds: [ASSISTANT_ID],
    description:
      "Extracts consent status and factual caller, patient, service and appointment details from dental receptionist calls. Business rules, priority, follow-up decisions and outcome classification are handled by the application.",
    schema
  };

  const response = await fetch(url, {
    method: "PATCH",
    headers: {
      Authorization: `Bearer ${API_KEY}`,
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });

  const responseText = await response.text();

  if (!response.ok) {
    throw new Error(
      `Vapi update failed (${response.status}): ${responseText}`
    );
  }

  const result = JSON.parse(responseText);

  console.log("Structured Output updated successfully.");
  console.log("Name:", result.name);
  console.log("ID:", result.id);
  console.log("Fields:", Object.keys(schema.properties).length);
  console.log("Linked assistant:", ASSISTANT_ID);
}

updateStructuredOutput().catch((error) => {
  console.error(error);
  process.exit(1);
});
