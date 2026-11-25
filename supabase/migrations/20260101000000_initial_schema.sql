-- LOCAL DEVELOPMENT SCHEMA, reconstructed from how the application uses the tables.
-- Compare with the production schema (supabase db pull) before relying on it.

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  full_name text,
  role text
);

create table public.office_settings (
  id bigint generated always as identity primary key,
  practice_name text not null
);

create table public.calls (
  id bigint generated always as identity primary key,
  vapi_call_id text not null unique,
  caller_phone text,
  caller_name text,
  patient_name text,
  patient_phone text,
  patient_type text,
  caller_relationship text,
  consent_status text,
  call_started_at timestamptz,
  call_duration_seconds integer,
  call_status text,
  call_type text,
  summary text,
  transcript text,
  follow_up_status text not null default 'Not applicable',
  call_purpose text,
  service_requested text,
  reason_for_visit text,
  preferred_appointment_datetime text,
  preferred_callback_time text,
  existing_appointment_datetime text,
  appointment_change_type text,
  appointment_outcome text,
  requires_follow_up boolean,
  follow_up_reason text,
  priority text,
  suggested_action text,
  structured_analysis jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index calls_created_at_idx on public.calls (created_at desc);

create table public.follow_up_tasks (
  id bigint generated always as identity primary key,
  call_id bigint not null unique references public.calls (id) on delete cascade,
  title text not null,
  description text,
  caller_name text,
  caller_phone text,
  priority text not null default 'Normal',
  status text not null default 'To-Do',
  assigned_to text,
  due_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Row-level security: only signed-in users with a staff profile may use the dashboard.
-- The webhook uses the service role, which bypasses RLS.
alter table public.profiles enable row level security;
alter table public.office_settings enable row level security;
alter table public.calls enable row level security;
alter table public.follow_up_tasks enable row level security;

create function public.is_practice_staff() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.profiles where id = auth.uid());
$$;

create policy "own profile" on public.profiles for select to authenticated using (id = auth.uid());
create policy "staff read settings" on public.office_settings for select to authenticated using (public.is_practice_staff());
create policy "staff read calls" on public.calls for select to authenticated using (public.is_practice_staff());
create policy "staff update calls" on public.calls for update to authenticated using (public.is_practice_staff()) with check (public.is_practice_staff());
create policy "staff read tasks" on public.follow_up_tasks for select to authenticated using (public.is_practice_staff());
create policy "staff update tasks" on public.follow_up_tasks for update to authenticated using (public.is_practice_staff()) with check (public.is_practice_staff());
