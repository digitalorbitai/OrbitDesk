# User management and security audit

## Roles

- Clinic users have exactly one of two roles: `Office_Admin` (Office Management/Admin) or `Front_Desk`.
- Kavita and Mr. Sharma are intended to be the two clinic `Office_Admin` users. No real accounts are created by the migration or seed.
- Saket's internal Digital Orbit super-admin is **not** a third clinic role. It is stored as `profiles.is_internal_super_admin = true` with `profiles.role = null`.
- Clinic user list/update/temporary-password endpoints exclude internal super-admin profiles, so clinic admins cannot see or modify the super-admin through the API.
- At most one internal super-admin profile is allowed by the migration's partial unique index.

## Temporary passwords and password policy

- Clinic admins cannot choose or directly reset another user's password.
- Creating a user or issuing a temporary password generates a 16-character temporary password server-side and returns it once to the admin.
- The profile is marked `must_change_password = true`. Login succeeds only far enough to reach the change-password screen; dashboard APIs return 403 until the password is changed.
- The replacement password must be at least 12 characters and include uppercase, lowercase, a number and a symbol. It must differ from the temporary/current password.
- Local Supabase config now sets `minimum_password_length = 12` and `password_requirements = "lower_upper_letters_digits_symbols"`. The hosted project must be configured to match before deployment; local config does not change a hosted project.

## Password hashing

The application never stores a plaintext password or its own password hash. Password creation, verification and change are delegated to Supabase Auth. Supabase's password-security documentation states that Supabase Auth stores bcrypt password hashes with a random salt in `auth.users.encrypted_password` (the column name is historical; it is a hash, not reversible encryption): https://supabase.com/docs/guides/auth/password-security

The local development seed independently uses PostgreSQL `crypt(..., gen_salt('bf'))`, which is bcrypt, for its synthetic user. Do not use the seed in any real project.

## Audit log

`security_audit_logs` records login success/failure, logout, user creation/update/inactivation/reactivation, temporary-password issuance, password change, and the future `pdf_downloaded` event. Passwords and tokens are never written to audit metadata.

The table has RLS enabled and no anon/authenticated policies. Only the backend service role can access it, and `GET /api/v1/users/audit-logs` additionally requires the internal super-admin. Clinic admins and front-desk users cannot read audit logs.

PDF transcript download is not implemented yet. `record_pdf_download()` in `backend/app/services/audit_service.py` is the required hook for that future endpoint.

## Deployment order (not performed by this local change)

Target decision (Dec 21, 2026): move Dr. Sonia Sharma/orbitDesk to the
DigitalOrbit Supabase project `zhmdpldfwbgshkjsacri`, schema/configuration
only, in the dedicated `orbitdesk` Postgres schema with strict RLS. The
backend pins every Supabase PostgREST client to that schema with
`ClientOptions(schema="orbitdesk")` and refuses `public`.

Use `docs/CUTOVER_DIGITALORBIT.md` for the full inventory, backup, DDL,
exposed-schema, hosted Auth policy, user-creation, Vapi, smoke-test and
rollback checklist. The single idempotent migration is
`supabase/migrations/20260107000000_orbitdesk_digitalorbit_schema.sql`.
It creates no users, passwords, seed data or test data and touches no
`public.*` OrbitSales objects.

Users are created first at cutover with generated temporary passwords and
forced first-login change. After that, any signed-in user can update their
own password anytime from `/profile` by entering their current password;
the backend re-authenticates, enforces the same strength policy, clears
`must_change_password`, and audit-logs `password_changed`.
