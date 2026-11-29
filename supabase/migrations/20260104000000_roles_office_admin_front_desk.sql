-- Tighten staff roles to exactly two values: Office_Admin and Front_Desk.
--
-- Why: Saket's decision 2026-11-27. The live production constraint before
-- this migration allowed 'Front_desk', 'Office_manager', 'President'
-- (added directly in production via the SQL editor, not from the repo).
-- The repo's 20260101000000 migration defines profiles.role as free text,
-- and the design schema lists lowercase 'front_desk' / 'manager' - neither
-- matches production. This migration makes the repo match production.
--
-- This file only changes the rule. It does not retag any profile and holds
-- no names: the profiles that existed in production were retagged there by
-- hand. Before applying this to any other database, make sure every row's
-- role is already 'Office_Admin', 'Front_Desk' or null; otherwise adding the
-- constraint fails and nothing changes. It is safe to run more than once.
--
-- Roles decide which pages and endpoints a person may use: the office admin
-- overview and its two endpoints check for Office_Admin in the backend. No
-- row-level security policy reads the role, so the database itself still
-- treats every staff profile alike. The dashboard header shows the role string
-- as stored.
--
-- Apply to production with this file's SQL in the Supabase SQL editor, or
-- with `supabase db push` if the project is linked.

begin;

alter table public.profiles
  drop constraint if exists profiles_role_check;

alter table public.profiles
  add constraint profiles_role_check
  check (role in ('Office_Admin', 'Front_Desk'));

commit;
