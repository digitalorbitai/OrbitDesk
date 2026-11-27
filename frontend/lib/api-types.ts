// Shapes returned by the backend API (see backend/app/schemas).

export type Period = "24h" | "week" | "month" | "custom";

export type Call = {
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

export type FollowUpTask = {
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
  // Staff member who last changed the task; null until staff change it.
  updated_by: string | null;
  updated_by_name: string | null;
};

export type TaskStatusHistoryEntry = {
  id: number;
  task_id: number;
  from_status: string | null;
  to_status: string;
  changed_by: string | null;
  changed_by_name: string | null;
  changed_at: string;
};

export type Profile = {
  full_name: string | null;
  role: string | null;
};

export type OfficeSettings = {
  practice_name: string;
};

export type PeriodQuery = {
  period: Period;
  start_date?: string;
  end_date?: string;
};

export type SessionResponse = {
  access_token: string;
  refresh_token: string;
  expires_at: number | null;
  profile: Profile;
  // "Calls since your last login" (only set by /auth/login, never /auth/refresh).
  // Optional: a backend deployed before this feature does not return them.
  previous_last_login_at?: string | null;
  calls_since_last_login?: number;
};
