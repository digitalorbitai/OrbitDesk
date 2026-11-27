-- Tighten staff roles to exactly two values: Office_Admin and Front_Desk.
--
-- Why: Saket's decision 2026-11-27. The live production constraint before
-- this migration allowed 'Front_desk', 'Office_manager', 'President'
-- (added directly in production via the SQL editor, not from the repo).
-- The repo's 20260101000000 migration defines profiles.role as free text,
-- and the design schema lists lowercase 'front_desk' / 'manager' — neither
-- matches production. This migration makes the repo match production.
--
-- Roles are labels only: no RLS policy references role and
-- current_user_role() does not exist in production. The dashboard header
-- renders the role string verbatim.
--
-- Apply to production with this file's SQL in the Supabase SQL editor, or
-- with `supabase db push` if the project is linked. The data updates below
-- retag the three existing profiles; adjust the name matches if the rows
-- spell names differently.

begin;

alter table public.profiles
  drop constraint if exists profiles_role_check;

update public.profiles
  set role = 'Office_Admin'
  where full_name ilike '%rakesh%sharma%';

update public.profiles
  set role = 'Front_Desk'
  where full_name ilike '%dheeraj%surve%';

update public.profiles
  set role = 'Front_Desk'
  where full_name ilike '%test%user%';

alter table public.profiles
  add constraint profiles_role_check
  check (role in ('Office_Admin', 'Front_Desk'));

commit;
