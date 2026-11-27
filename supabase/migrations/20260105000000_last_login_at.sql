-- Record each staff member's previous sign-in time, so the dashboard can say
-- how many calls the AI received since their last login.
--
-- No backfill: existing rows keep NULL, which means "no previous login" and
-- the login popup is skipped.
--
-- Run in the Supabase SQL editor BEFORE deploying a backend version that
-- reads this column. The login code tolerates a missing column (no popup,
-- sign-in still succeeds), but the popup only works once the column exists.

alter table public.profiles
  add column if not exists last_login_at timestamptz;
