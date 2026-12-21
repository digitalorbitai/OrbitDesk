-- User management for the Dr. Sonia Sharma pilot.
-- Clinic roles remain exactly Office_Admin and Front_Desk. The internal
-- Digital Orbit super-admin is a separate flag with role NULL, so it is not a
-- third clinic role and clinic user queries exclude it.
-- Apply to the dental Supabase project only, after confirming existing
-- profile emails/roles. This migration does not create Kavita, Mr. Sharma,
-- Saket, or any other real user.

begin;

alter table public.profiles
  add column if not exists email text,
  add column if not exists is_active boolean not null default true,
  add column if not exists must_change_password boolean not null default false,
  add column if not exists is_internal_super_admin boolean not null default false,
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

update public.profiles set email = lower(email) where email is not null;

create unique index if not exists profiles_email_lower_unique
  on public.profiles (lower(email)) where email is not null;

alter table public.profiles drop constraint if exists profiles_role_check;
alter table public.profiles add constraint profiles_role_check check (
  (is_internal_super_admin and role is null)
  or (not is_internal_super_admin and role in ('Office_Admin', 'Front_Desk'))
);

-- At most one internal super-admin profile in this single-clinic deployment.
create unique index if not exists profiles_one_internal_super_admin
  on public.profiles (is_internal_super_admin)
  where is_internal_super_admin;

create table if not exists public.security_audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_id uuid references auth.users(id) on delete set null,
  actor_email text,
  event_type text not null check (event_type in (
    'login_succeeded','login_failed','logout','user_created','user_updated',
    'user_inactivated','user_reactivated','temporary_password_issued',
    'password_changed','pdf_downloaded'
  )),
  target_user_id uuid references auth.users(id) on delete set null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists security_audit_logs_created_at_idx
  on public.security_audit_logs (created_at desc);
create index if not exists security_audit_logs_actor_idx
  on public.security_audit_logs (actor_id, created_at desc);
create index if not exists security_audit_logs_target_idx
  on public.security_audit_logs (target_user_id, created_at desc);

alter table public.security_audit_logs enable row level security;
-- Intentionally no authenticated/anon policies: only the backend service role
-- can read/write audit logs, and the API additionally requires super-admin.

-- Inactive profiles lose direct dashboard data access as defence in depth.
create or replace function public.is_practice_staff() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.profiles
    where id = auth.uid() and is_active
  );
$$;

commit;
