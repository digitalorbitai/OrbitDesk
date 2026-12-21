-- orbitDesk schema/configuration for the DigitalOrbit Supabase project
-- (zhmdpldfwbgshkjsacri), prepared 2026-12-21 for the Dr. Sonia Sharma pilot.
--
-- Scope: schema/configuration ONLY. This file creates no seed/test data, no
-- Auth users, no clinic profiles and no passwords. It touches no public.*
-- object, so OrbitSales objects in public are left alone.
--
-- Idempotent: safe to review and re-run. Existing orbitdesk rows are not
-- deleted or rewritten by this file (apart from constraint/policy/function
-- replacement). Run it in the Supabase SQL Editor or via the Management API
-- only after the inventory/backup steps in docs/CUTOVER_DIGITALORBIT.md.
--
-- Auth is project-wide in Supabase. Clinic access therefore requires an
-- active orbitdesk.profiles row; an OrbitSales-only Auth user has no clinic
-- access. is_internal_super_admin is scoped to this schema only.

begin;

create schema if not exists orbitdesk;
comment on schema orbitdesk is
  'orbitDesk (Dr. Sonia Sharma pilot) tables. Separate from OrbitSales/public.';

-- No anonymous access to the schema. Authenticated users still need RLS
-- policies below; service_role is used only by the backend server.
revoke all on schema orbitdesk from public;
revoke all on schema orbitdesk from anon;
grant usage on schema orbitdesk to authenticated;
grant usage on schema orbitdesk to service_role;

-- ---------------------------------------------------------------- profiles --
create table if not exists orbitdesk.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text,
  full_name text,
  role text,
  is_active boolean not null default true,
  must_change_password boolean not null default false,
  is_internal_super_admin boolean not null default false,
  last_login_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table orbitdesk.profiles
  add column if not exists email text,
  add column if not exists full_name text,
  add column if not exists role text,
  add column if not exists is_active boolean not null default true,
  add column if not exists must_change_password boolean not null default false,
  add column if not exists is_internal_super_admin boolean not null default false,
  add column if not exists last_login_at timestamptz,
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

alter table orbitdesk.profiles
  drop constraint if exists profiles_role_check;
alter table orbitdesk.profiles
  add constraint profiles_role_check check (
    (is_internal_super_admin and role is null)
    or (not is_internal_super_admin and role in ('Office_Admin', 'Front_Desk'))
  );

create unique index if not exists profiles_email_lower_unique
  on orbitdesk.profiles (lower(email)) where email is not null;
create unique index if not exists profiles_one_internal_super_admin
  on orbitdesk.profiles (is_internal_super_admin)
  where is_internal_super_admin;

-- ----------------------------------------------------------- office settings --
-- Configuration table only. No practice row is inserted here; the cutover
-- runbook creates/verifies the single non-sensitive practice_name row.
create table if not exists orbitdesk.office_settings (
  id bigint generated always as identity primary key,
  practice_name text not null
);

-- ------------------------------------------------------------------- calls --
create table if not exists orbitdesk.calls (
  id bigint generated always as identity primary key,
  vapi_call_id text not null unique,
  caller_phone text,
  caller_name text,
  original_name text,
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

alter table orbitdesk.calls
  add column if not exists original_name text;
create index if not exists calls_created_at_idx
  on orbitdesk.calls (created_at desc);
create index if not exists calls_vapi_call_id_idx
  on orbitdesk.calls (vapi_call_id);

comment on column orbitdesk.calls.original_name is
  'caller_name as received, kept only when it was converted to Latin letters (e.g. from Devanagari).';

-- ------------------------------------------------------------ follow-up tasks --
create table if not exists orbitdesk.follow_up_tasks (
  id bigint generated always as identity primary key,
  call_id bigint not null unique references orbitdesk.calls (id) on delete cascade,
  title text not null,
  description text,
  caller_name text,
  original_name text,
  caller_phone text,
  priority text not null default 'Normal',
  status text not null default 'To-Do',
  assigned_to text,
  due_at timestamptz,
  completed_at timestamptz,
  updated_by uuid,
  updated_by_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table orbitdesk.follow_up_tasks
  add column if not exists original_name text,
  add column if not exists updated_by uuid,
  add column if not exists updated_by_name text;
create index if not exists follow_up_tasks_due_at_idx
  on orbitdesk.follow_up_tasks (due_at);
create index if not exists follow_up_tasks_status_idx
  on orbitdesk.follow_up_tasks (status);

comment on column orbitdesk.follow_up_tasks.original_name is
  'caller_name as received, kept only when it was converted to Latin letters (e.g. from Devanagari).';

-- ------------------------------------------------------- task status history --
create table if not exists orbitdesk.task_status_history (
  id bigint generated always as identity primary key,
  task_id bigint not null references orbitdesk.follow_up_tasks (id) on delete cascade,
  from_status text,
  to_status text not null,
  changed_by uuid,
  changed_by_name text,
  changed_at timestamptz not null default now()
);
create index if not exists task_status_history_task_id_changed_at_idx
  on orbitdesk.task_status_history (task_id, changed_at desc);

-- -------------------------------------------------------- security audit logs --
create table if not exists orbitdesk.security_audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid references auth.users (id) on delete set null,
  actor_email text,
  event_type text not null,
  target_user_id uuid references auth.users (id) on delete set null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table orbitdesk.security_audit_logs
  drop constraint if exists security_audit_logs_event_type_check;
alter table orbitdesk.security_audit_logs
  add constraint security_audit_logs_event_type_check check (event_type in (
    'login_succeeded', 'login_failed', 'logout', 'user_created', 'user_updated',
    'user_inactivated', 'user_reactivated', 'temporary_password_issued',
    'password_changed', 'pdf_downloaded'
  ));

create index if not exists security_audit_logs_created_at_idx
  on orbitdesk.security_audit_logs (created_at desc);
create index if not exists security_audit_logs_actor_idx
  on orbitdesk.security_audit_logs (actor_id, created_at desc);
create index if not exists security_audit_logs_target_idx
  on orbitdesk.security_audit_logs (target_user_id, created_at desc);

-- ---------------------------------------------------------------- functions --
-- Active orbitDesk profile (clinic role or internal super-admin). SECURITY
-- DEFINER so RLS policies can check profiles without recursive policy checks.
create or replace function orbitdesk.is_active_staff() returns boolean
language sql stable security definer
set search_path = orbitdesk, auth, pg_temp as $$
  select exists (
    select 1 from orbitdesk.profiles
    where id = auth.uid() and is_active
  );
$$;

create or replace function orbitdesk.is_clinic_admin() returns boolean
language sql stable security definer
set search_path = orbitdesk, auth, pg_temp as $$
  select exists (
    select 1 from orbitdesk.profiles
    where id = auth.uid() and is_active and role = 'Office_Admin'
      and not is_internal_super_admin
  );
$$;

create or replace function orbitdesk.is_internal_super_admin() returns boolean
language sql stable security definer
set search_path = orbitdesk, auth, pg_temp as $$
  select exists (
    select 1 from orbitdesk.profiles
    where id = auth.uid() and is_active and is_internal_super_admin
  );
$$;

create or replace function orbitdesk.set_updated_at() returns trigger
language plpgsql
set search_path = orbitdesk, pg_temp as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

-- Stamp who last changed a task from the signed-in user; service-role webhook
-- writes (auth.uid() is null) never overwrite the previous staff modifier.
create or replace function orbitdesk.stamp_task_modifier() returns trigger
language plpgsql security definer
set search_path = orbitdesk, auth, pg_temp as $$
declare
  actor uuid := auth.uid();
begin
  if actor is not null then
    new.updated_by := actor;
    new.updated_by_name := (
      select full_name from orbitdesk.profiles where id = actor
    );
  elsif tg_op = 'UPDATE' then
    new.updated_by := old.updated_by;
    new.updated_by_name := old.updated_by_name;
  else
    new.updated_by := null;
    new.updated_by_name := null;
  end if;
  return new;
end;
$$;

create or replace function orbitdesk.log_task_status_change() returns trigger
language plpgsql security definer
set search_path = orbitdesk, auth, pg_temp as $$
declare
  actor uuid := auth.uid();
begin
  if new.status is distinct from old.status then
    insert into orbitdesk.task_status_history (
      task_id, from_status, to_status, changed_by, changed_by_name
    ) values (
      new.id, old.status, new.status, actor,
      case when actor is not null
        then (select full_name from orbitdesk.profiles where id = actor)
      end
    );
  end if;
  return null;
end;
$$;

revoke all on function orbitdesk.is_active_staff() from public, anon;
revoke all on function orbitdesk.is_clinic_admin() from public, anon;
revoke all on function orbitdesk.is_internal_super_admin() from public, anon;
grant execute on function orbitdesk.is_active_staff() to authenticated, service_role;
grant execute on function orbitdesk.is_clinic_admin() to authenticated, service_role;
grant execute on function orbitdesk.is_internal_super_admin() to authenticated, service_role;

-- ----------------------------------------------------------------- triggers --
drop trigger if exists profiles_set_updated_at on orbitdesk.profiles;
create trigger profiles_set_updated_at
  before update on orbitdesk.profiles
  for each row execute function orbitdesk.set_updated_at();

drop trigger if exists calls_set_updated_at on orbitdesk.calls;
create trigger calls_set_updated_at
  before update on orbitdesk.calls
  for each row execute function orbitdesk.set_updated_at();

drop trigger if exists follow_up_tasks_set_updated_at on orbitdesk.follow_up_tasks;
create trigger follow_up_tasks_set_updated_at
  before update on orbitdesk.follow_up_tasks
  for each row execute function orbitdesk.set_updated_at();

drop trigger if exists follow_up_tasks_stamp_modifier on orbitdesk.follow_up_tasks;
create trigger follow_up_tasks_stamp_modifier
  before insert or update on orbitdesk.follow_up_tasks
  for each row execute function orbitdesk.stamp_task_modifier();

drop trigger if exists follow_up_tasks_log_status_change on orbitdesk.follow_up_tasks;
create trigger follow_up_tasks_log_status_change
  after update on orbitdesk.follow_up_tasks
  for each row execute function orbitdesk.log_task_status_change();

-- --------------------------------------------------------------- RLS/grants --
alter table orbitdesk.profiles enable row level security;
alter table orbitdesk.office_settings enable row level security;
alter table orbitdesk.calls enable row level security;
alter table orbitdesk.follow_up_tasks enable row level security;
alter table orbitdesk.task_status_history enable row level security;
alter table orbitdesk.security_audit_logs enable row level security;

-- Start from no direct table access, then grant the minimum the backend needs
-- when acting as the signed-in user. The service role bypasses RLS and is
-- server-side only.
revoke all on all tables in schema orbitdesk from public, anon, authenticated;
revoke all on all sequences in schema orbitdesk from public, anon, authenticated;

grant select on orbitdesk.profiles to authenticated;
grant select on orbitdesk.office_settings to authenticated;
grant select, update on orbitdesk.calls to authenticated;
grant select, update on orbitdesk.follow_up_tasks to authenticated;
grant select on orbitdesk.task_status_history to authenticated;
-- No grant on security_audit_logs to authenticated/anon.

grant all on all tables in schema orbitdesk to service_role;
grant all on all sequences in schema orbitdesk to service_role;

-- Profiles: a user may read only their own orbitDesk profile (including when
-- inactive, so the API can return the inactive-account error). No direct
-- insert/update/delete for authenticated users; user administration goes
-- through the backend service role after API authorization.
drop policy if exists "own profile" on orbitdesk.profiles;
create policy "own profile" on orbitdesk.profiles
  for select to authenticated
  using (id = auth.uid());

drop policy if exists "staff read settings" on orbitdesk.office_settings;
create policy "staff read settings" on orbitdesk.office_settings
  for select to authenticated
  using (orbitdesk.is_active_staff());

drop policy if exists "staff read calls" on orbitdesk.calls;
create policy "staff read calls" on orbitdesk.calls
  for select to authenticated
  using (orbitdesk.is_active_staff());

drop policy if exists "staff update calls" on orbitdesk.calls;
create policy "staff update calls" on orbitdesk.calls
  for update to authenticated
  using (orbitdesk.is_active_staff())
  with check (orbitdesk.is_active_staff());

drop policy if exists "staff read tasks" on orbitdesk.follow_up_tasks;
create policy "staff read tasks" on orbitdesk.follow_up_tasks
  for select to authenticated
  using (orbitdesk.is_active_staff());

drop policy if exists "staff update tasks" on orbitdesk.follow_up_tasks;
create policy "staff update tasks" on orbitdesk.follow_up_tasks
  for update to authenticated
  using (orbitdesk.is_active_staff())
  with check (orbitdesk.is_active_staff());

drop policy if exists "staff read task history" on orbitdesk.task_status_history;
create policy "staff read task history" on orbitdesk.task_status_history
  for select to authenticated
  using (orbitdesk.is_active_staff());

-- security_audit_logs intentionally has no anon/authenticated policies.
-- Only the backend service role can read/write it, and the API additionally
-- requires the internal super-admin for reads.

commit;
