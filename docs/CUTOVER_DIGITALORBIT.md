# orbitDesk cutover to DigitalOrbit Supabase — runbook

Prepared 2026-12-21. Target: complete cutover before the pilot goes live on
the evening of **2026-12-22**.

- Source (rollback): separate dental Supabase project `ibvncowxjoqxrqtfpxou`
- Target: DigitalOrbit Supabase project `zhmdpldfwbgshkjsacri` (Canada Central)
- Scope authorized by Saket: **schema/configuration only**, users created first
  with generated temporary passwords and forced first-login change, dedicated
  `orbitdesk` schema/tables with strict RLS.
- Not authorized in preparation: connecting to/modifying Supabase, deploying,
  creating real users, or deleting test data. Those happen only in the live
  cutover steps below with the access listed at the end.

Migration file (single, idempotent, reviewable):

`supabase/migrations/20260107000000_orbitdesk_digitalorbit_schema.sql`

It creates only `orbitdesk.*` objects. It inserts no seed/test data, no Auth
users, no clinic profiles and no passwords, and it does not touch `public.*`
(OrbitSales). The only configuration row still to create at cutover is the
single non-sensitive `orbitdesk.office_settings.practice_name` row.

## 0. Freeze and ownership

- [ ] Confirm cutover window before Dec 22 evening pilot launch and who is
      operating Supabase, backend/frontend deployment, and Vapi.
- [ ] Freeze clinic configuration/user changes in the old dental project.
- [ ] Confirm exact emails/full names for Saket (internal super-admin),
      Kavita (`Office_Admin`), Mr. Sharma (`Office_Admin`), and any initial
      front-desk users. Do not invent emails.
- [ ] Confirm practice display name for `office_settings.practice_name`.
- [ ] Keep old dental project untouched during cutover; it is the rollback.

## 1. Inventory both projects (read-only)

Run in each project's SQL Editor and save output with the cutover record.
Do not paste keys/passwords into the record.

```sql
-- Schemas and tables
select table_schema, table_name
from information_schema.tables
where table_schema not in ('pg_catalog','information_schema')
order by table_schema, table_name;

-- RLS state and policies
select schemaname, tablename, rowsecurity
from pg_tables
where schemaname not in ('pg_catalog','information_schema')
order by schemaname, tablename;

select schemaname, tablename, policyname, roles, cmd, qual, with_check
from pg_policies
order by schemaname, tablename, policyname;

-- Functions/triggers outside system schemas
select n.nspname as schema, p.proname as function
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname not in ('pg_catalog','information_schema')
order by n.nspname, p.proname;

select event_object_schema, event_object_table, trigger_name
from information_schema.triggers
order by event_object_schema, event_object_table, trigger_name;

-- Auth collision check: emails are project-wide in the target.
-- Review names/emails in the dashboard; do not export password hashes.
select count(*) as auth_users from auth.users;
```

Target-specific checks:

- [ ] Confirm whether an `orbitdesk` schema already exists and, if so, what
      rows it contains. The migration is idempotent but does not delete rows.
- [ ] Confirm OrbitSales objects are in `public` (or record their schema) and
      that no planned `orbitdesk.*` name collides with them.
- [ ] Check whether Saket/Kavita/Mr. Sharma/front-desk emails already exist
      in target Auth (for example as OrbitSales users). If an email already
      exists, do **not** create a second Auth account: link that one Auth
      identity to a new `orbitdesk.profiles` row and issue a temporary
      password through Auth Admin, forcing change at first orbitDesk login.
      Warn the user that the temporary password changes their project-wide
      Supabase Auth password.
- [ ] Record current exposed schemas in Supabase Dashboard → Project
      Settings → API / Data API settings before changing them.

## 2. Backups/exports

- [ ] Old dental project: take/verify a database backup or export schema +
      data (including Auth user list metadata, not password hashes) using
      Supabase backup/`pg_dump` with a direct database connection string kept
      in secure storage. Verify the backup file exists and is non-empty.
- [ ] DigitalOrbit target: take/verify a backup before DDL because OrbitSales
      data shares the project. Verify backup timestamp is after the inventory.
- [ ] Export current backend/frontend environment variable **names** (not
      values) and current Vapi webhook URL/assistant configuration so rollback
      is exact.
- [ ] Store backups/exports in the approved secure location; never commit them.

## 3. Rehearse locally (before live DDL)

- [ ] Run backend tests and frontend build from this clone.
- [ ] If local Supabase/Docker is available, `supabase db reset` locally:
      historical public migrations run first, then
      `20260107000000_orbitdesk_digitalorbit_schema.sql`, then local seed
      (synthetic orbitdesk data only). Verify login/dashboard/profile password
      change locally. Never run `supabase/seed.sql` on a hosted project.
- [ ] Re-run the migration SQL a second time locally to prove idempotency.

## 4. Apply schema to DigitalOrbit

- [ ] In target Supabase SQL Editor (or Management API with an approved token),
      run the full contents of
      `supabase/migrations/20260107000000_orbitdesk_digitalorbit_schema.sql`.
- [ ] Confirm success with no errors. If it fails, stop; do not deploy the new
      backend. The transaction should roll back.
- [ ] Verify objects:

```sql
select table_name
from information_schema.tables
where table_schema = 'orbitdesk'
order by table_name;
-- expect: calls, follow_up_tasks, office_settings, profiles,
--         security_audit_logs, task_status_history

select tablename, rowsecurity from pg_tables where schemaname = 'orbitdesk';
-- expect rowsecurity = true for every table

select count(*) from orbitdesk.profiles;
select count(*) from orbitdesk.calls;
select count(*) from orbitdesk.follow_up_tasks;
select count(*) from orbitdesk.security_audit_logs;
-- expect 0 before user creation / pilot traffic
```

- [ ] Create/verify the single office-settings configuration row (replace the
      practice name only with the confirmed non-sensitive value):

```sql
insert into orbitdesk.office_settings (practice_name)
select 'Dr. Sonia Sharma Dental Centre'
where not exists (select 1 from orbitdesk.office_settings);

select id, practice_name from orbitdesk.office_settings;
```

## 5. Exposed schemas and hosted Auth policy

- [ ] Supabase Dashboard → Project Settings → API / Data API: add
      `orbitdesk` to exposed schemas. Keep existing OrbitSales exposed schemas
      unchanged. Do not expose `auth` or other private schemas.
- [ ] Wait for PostgREST schema cache reload (or use the dashboard/API reload
      control if available), then verify an authenticated request with
      `Accept-Profile: orbitdesk` / `Content-Profile: orbitdesk` reaches
      `orbitdesk.profiles` and returns no rows for a user with no profile.
- [ ] Supabase Dashboard → Authentication → Providers/Policies (password
      policy): set minimum length **12** and require lowercase, uppercase,
      digits and symbols, matching backend validation and local
      `supabase/config.toml`.
- [ ] Confirm email sign-ups are disabled/restricted as intended for a
      staff-only system, and that email confirmation handling matches the
      Auth Admin creation flow (`email_confirm: true` in the backend).
- [ ] Confirm site URL/redirect URLs for the deployed frontend; no password
      reset email flow is required for the pilot temporary-password process.

## 6. Backend/frontend configuration and deploy

Set environment variables on the backend host only (values from secure
storage, never chat/git):

```text
SUPABASE_URL=https://zhmdpldfwbgshkjsacri.supabase.co
SUPABASE_PUBLISHABLE_KEY=<target publishable/anon key>
SUPABASE_SERVICE_ROLE_KEY=<target service-role/secret key, server-side only>
SUPABASE_SCHEMA=orbitdesk
VAPI_WEBHOOK_SECRET=<existing/new secret, server-side only>
CORS_ALLOWED_ORIGINS=<deployed frontend origin>
```

- [ ] Backend refuses any `SUPABASE_SCHEMA` other than `orbitdesk`; verify the
      deployed value is exactly `orbitdesk`.
- [ ] Deploy backend build containing user management, profile password
      update, and `ClientOptions(schema="orbitdesk")` wiring.
- [ ] Deploy frontend build containing `/admin/users`, `/change-password`,
      and `/profile`.
- [ ] Verify `/health`, login page load, and that no service-role key appears
      in frontend bundles, browser network calls, logs, or error messages.
- [ ] Remember: service role bypasses RLS across the whole DigitalOrbit
      project, including OrbitSales. Keep it server-side and rotate it if it
      is ever exposed.

## 7. Create users first (temporary passwords shown once)

Order matters:

1. **Saket internal super-admin first.** There is intentionally no clinic UI
   to create the super-admin. Create the Auth user via Supabase Auth Admin /
   dashboard with a generated temporary password, then insert the profile:

```sql
-- Replace the UUID/email/name with the confirmed Auth user values.
insert into orbitdesk.profiles (
  id, email, full_name, role, is_active,
  must_change_password, is_internal_super_admin
) values (
  '<auth-user-uuid>', '<saket-email-lowercase>', 'Saket Kabra', null, true,
  true, true
)
on conflict (id) do update set
  email = excluded.email,
  full_name = excluded.full_name,
  role = null,
  is_active = true,
  must_change_password = true,
  is_internal_super_admin = true;
```

2. Saket signs in, is forced to `/change-password`, sets a strong password,
   then verifies `/admin/users` and audit logs.
3. **Kavita and Mr. Sharma** as `Office_Admin` through `/admin/users` so the
   system generates each 16-character temporary password and audit-logs
   creation + temporary-password issuance.
4. Initial front-desk users as `Front_Desk` through `/admin/users`.
5. Deliver each temporary password once through the approved secure channel
   to that person only. Do not email/chat passwords in bulk, do not store
   them in the tracker/docs, and do not reuse one temporary password.
6. Each user signs in and is forced to change password before dashboard use.
   After that, every user can update their password anytime from `/profile`
   by entering their current password.

If an email already exists in target Auth, follow the collision note in
step 1: one Auth identity, new orbitdesk profile, temporary password issued
through Auth Admin, forced change, and explicit warning about the shared
project-wide password.

## 8. Vapi webhook cutover

- [ ] Point Vapi end-of-call webhook to the deployed backend webhook URL with
      the configured `VAPI_WEBHOOK_SECRET` authorization.
- [ ] Confirm demo/personalization server URL and assistant configuration are
      unchanged unless separately approved; this migration does not change
      clinic Q&A, hours, services, pricing, or telephony forwarding.
- [ ] Send one synthetic webhook test with no patient data. Verify exactly one
      `orbitdesk.calls` row and, if follow-up is required, one
      `orbitdesk.follow_up_tasks` row. Verify nothing was written to
      `public.calls`/`public.follow_up_tasks`.
- [ ] Delete the synthetic smoke-test rows only if Saket approves test-data
      cleanup; otherwise label/record them in the cutover log.

## 9. Smoke tests (all must pass before pilot launch)

- [ ] OrbitSales-only Auth user (no orbitdesk profile) cannot log in to
      orbitDesk / receives no-staff-profile error.
- [ ] Kavita and Mr. Sharma (`Office_Admin`) forced password change, then
      dashboard + admin + users access.
- [ ] Front-desk user forced password change, dashboard access, no user
      management, no audit-log access.
- [ ] Clinic admin user list does not show Saket super-admin; clinic admin
      cannot modify/deactivate/issue temporary password for super-admin.
- [ ] Saket super-admin can read audit logs; clinic admin/front desk cannot.
- [ ] Profile page: voluntary password update with wrong current password
      fails; same password fails; weak password fails; strong different
      password succeeds and writes `password_changed` audit event.
- [ ] Inactivate a test/front-desk user: login/API access blocked; reactivate
      restores access. Last active clinic admin cannot be demoted/inactivated.
- [ ] Direct PostgREST checks with authenticated token + orbitdesk profile
      headers: own profile readable, other profiles not readable, audit logs
      not readable, calls/tasks readable only with active orbitdesk profile.
- [ ] Synthetic Vapi webhook writes to `orbitdesk` only (step 8).
- [ ] Audit log contains login, user creation, temporary-password issuance,
      password change, inactivation/reactivation events; no passwords/tokens
      in metadata.
- [ ] OrbitSales smoke check still passes in the same project after exposed
      schema/Auth policy changes.

## 10. Pilot launch gate — Dec 22 evening

- [ ] Kavita/Primus forwarding and human handoff numbers/rules confirmed
      separately; do not configure transfer until no-loop confirmation exists.
- [ ] Clinic Q&A/hours/services/Zoom $399 configuration applied only under
      Saket's separate approval.
- [ ] Old test data handling decided by Saket. This schema-only migration did
      not copy old calls/tasks/transcripts into DigitalOrbit.
- [ ] Go/no-go recorded with smoke-test results and rollback owner.

## 11. Rollback

Rollback is configuration-first because the old dental project is untouched:

1. Stop pilot call forwarding / point Vapi webhook back to the previous
   backend configuration.
2. Restore previous backend env (`SUPABASE_URL`, keys, schema behaviour) and
   redeploy previous backend/frontend build.
3. Verify login/dashboard/webhook against the old dental project.
4. Leave `orbitdesk` schema in DigitalOrbit in place for investigation; do
   not drop it during an incident. Dropping it later requires separate
   approval and a fresh backup.
5. If temporary passwords were issued in target Auth for pre-existing
   OrbitSales emails, notify those users: their project-wide password changed
   even if orbitDesk rolls back.

## Access/blockers needed for live execution

- Supabase Dashboard/SQL Editor or Management API access to DigitalOrbit
  project `zhmdpldfwbgshkjsacri` with permission to run DDL, change exposed
  schemas, and change hosted Auth password policy.
- Read/backup access to old dental project `ibvncowxjoqxrqtfpxou` and target
  project backups/exports.
- Target publishable key and service-role/secret key in secure storage for
  backend deployment (never in chat/git).
- Backend/frontend deployment access and environment-variable control.
- Vapi dashboard/API access for webhook cutover and synthetic test.
- Confirmed emails/full names for Saket, Kavita, Mr. Sharma, and initial
  front-desk users; confirmed practice display name.
- Secure one-time delivery channel for temporary passwords.
- Saket approval at live DDL, user-creation, deployment, and pilot-launch
  gates.
