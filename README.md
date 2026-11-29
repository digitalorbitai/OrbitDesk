# Dental AI Receptionist

```
.
├── backend/             Python (FastAPI): Vapi end-of-call webhook, Vapi management script
│   ├── app/
│   │   ├── main.py              application entry point
│   │   ├── api/routes/          HTTP layer (vapi_webhook.py)
│   │   ├── services/            use cases (call_report_service.py)
│   │   ├── repositories/        database access (call_repository.py)
│   │   ├── schemas/             typed models: vapi payload, db records, responses
│   │   ├── domain/              enums.py, call_rules.py (pure rules), messages.py (wording)
│   │   └── core/                config.py, constants.py, error_messages.py, database.py
│   ├── scripts/             manage_vapi_structured_output.py
│   └── tests/               unit/ and integration/
├── frontend/            Next.js staff dashboard (talks only to the backend API)
└── supabase/            Local database: config, schema migration, synthetic seed data
```

## Run the app locally

Prerequisites: Docker (running), Node.js and npm, Python 3.11+. Open three terminal tabs.

**1. Local database (Supabase)** - from the repo root:

```bash
npx supabase start
```

The first run downloads images and takes a few minutes. It applies the schema (`supabase/migrations`) and the synthetic seed (`supabase/seed.sql`) automatically. Print the local keys with:

```bash
npx supabase status -o env
```

Create `backend/.env` from `backend/.env.example` and fill it in:

| Variable | Local value |
|---|---|
| `SUPABASE_URL` | `API_URL` from the status output (`http://127.0.0.1:54321`) |
| `SUPABASE_PUBLISHABLE_KEY` | `ANON_KEY` from the status output |
| `SUPABASE_SERVICE_ROLE_KEY` | `SERVICE_ROLE_KEY` from the status output |
| `VAPI_WEBHOOK_SECRET` | any random string for local use |

**2. Backend (FastAPI, port 8000)**

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

API documentation: <http://localhost:8000/docs>.

**3. Frontend (Next.js, port 3000)**

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

`.env.local` only needs `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`. If `npm run dev` stops once to show a Next.js upgrade notice, run it again.

**4. Use it**

- Open <http://localhost:3000> (it redirects to the sign-in page).
- Sign in as `staff_001@example.com`. To try the office admin overview, sign in as `admin_001@example.com` (same password); it opens `/admin`. The local-only password is in the first comment of `supabase/seed.sql`.
- Supabase Studio (database admin UI): <http://127.0.0.1:54323>.

Useful commands:

```bash
cd backend && pytest          # backend tests
npx supabase migration up     # apply new migrations to a running local database, keeping its data
npx supabase test db          # database tests (task audit trail triggers)
npx supabase db reset         # wipe the local database and re-seed (loses dashboard changes)
npx supabase stop             # stop local Supabase
```

### Troubleshooting

- **"Port already in use"**: something from an earlier run is still going. Check with `lsof -nP -iTCP:3000,8000,54321 -sTCP:LISTEN`, then stop it with `pkill -f "next dev"`, `pkill -f "uvicorn app.main"` or `npx supabase stop`.
- **Login fails or the backend cannot reach the database**: check that Supabase is running and that `backend/.env` holds the keys from step 1. The password must be copied exactly from `seed.sql` (case-sensitive).
- **Browser shows a network/CORS error**: the frontend must run on <http://localhost:3000>, or add its address to `CORS_ALLOWED_ORIGINS` in `backend/.env`.
- **Next.js upgrade notice / security warning**: this project uses Next.js 16.4.2, which reports a known vulnerability. Upgrading has not been done.

### Who creates the tables and the data

| What | Created by |
|---|---|
| Tables, indexes and row-level security policies | `supabase/migrations/20260101000000_initial_schema.sql`, applied by the Supabase CLI on `supabase start` / `db reset`. The backend never creates or changes tables. |
| Test calls, tasks, practice name, staff user and profile (local only) | `supabase/seed.sql`, applied by the CLI on a fresh local database |
| Real `calls` and `follow_up_tasks` rows | The backend, when Vapi posts an end-of-call report to `POST /api/vapi/webhook` |
| Task status changes (and the matching call status) | Staff in the dashboard, via `PATCH /api/v1/follow-up-tasks/{id}/status` |
| `updated_by` / `updated_by_name` on a task and the `task_status_history` rows | The database itself (triggers in `20260102000000_task_audit_trail.sql`), from the signed-in user's token. The app never sets them, and they stay empty for changes with no staff user (for example the call webhook). |
| Names in Latin letters, and `original_name` | The backend, when it saves a call: a name in Devanagari is stored as Latin letters in `caller_name` / `patient_name` and the text as received goes in `original_name` (`20260103000000_original_name.sql` adds the column). |
| Staff login accounts | Supabase Authentication (created in Supabase, or by the local seed) |
| Staff `profiles` rows and the `office_settings` practice name | Created by hand in Supabase; no API creates them |

The local migration is reconstructed from how the code uses the tables. Compare it with the production schema (`npx supabase link` then `npx supabase db pull`) before relying on it. Never apply `seed.sql` to a real project: it creates a fake user with a known password.

### Connecting a real Supabase project

Only configuration changes:

1. Copy the project URL, publishable (anon) key and service-role key from Supabase (Project Settings, API) into `backend/.env`. The frontend needs nothing new.
2. Make sure the schema matches: `npx supabase link --project-ref <ref>` then `npx supabase db pull` for an existing project, or `npx supabase db push` for a new one (review the migration and policies first).
3. Create real staff users in Supabase Authentication and add a `profiles` row for each, with the same `id`. Without a profile, login returns 403 by design.
4. Point Vapi's server URL at the deployed backend's `/api/vapi/webhook` with the same `VAPI_WEBHOOK_SECRET`.
5. When deployed, set `CORS_ALLOWED_ORIGINS` (backend) to the frontend's address and `NEXT_PUBLIC_API_BASE_URL` (frontend) to the backend's address.

Before using real data: confirm row-level security is enabled in production, keep `.env` files out of git, and never put the service-role key in the frontend. Real calls contain patient details and possibly health information, so check lawful basis, retention and storage location with your DPO or Legal.

## Deploy

The app runs on a DigitalOcean Droplet with Docker Compose + Caddy (HTTPS) and a hosted Supabase project. Images are built on your laptop and sent to the Droplet, so the Droplet only needs Docker.

- **First deployment (step by step):** [docs/DEPLOY_QUICKSTART.md](docs/DEPLOY_QUICKSTART.md)
- **Background and options:** [docs/DEPLOY_DROPLET.md](docs/DEPLOY_DROPLET.md)
- **Files:** `deploy/` (compose, Caddyfile, env template), `backend/Dockerfile`, `frontend/Dockerfile`

### Upgrading a deployed version

Each release gets a version tag. The previous version stays on the Droplet, so you can roll back in seconds.
Full steps, including database migrations and cleanup: [Upgrade to a new version](docs/DEPLOY_QUICKSTART.md#upgrade-to-a-new-version).

From the project root on your laptop:

```bash
git pull
export VERSION=1.1.0     # new number each release
export DROPLET_IP=<droplet-ip>
```

```bash
docker buildx build --platform linux/amd64 -t dental-backend:$VERSION --load backend
docker buildx build --platform linux/amd64 -t dental-frontend:$VERSION --build-arg NEXT_PUBLIC_API_BASE_URL="" --load frontend
docker save dental-backend:$VERSION dental-frontend:$VERSION | gzip | ssh root@$DROPLET_IP "gunzip | docker load"
```

The first time you use versions, also copy the updated compose file (`scp deploy/docker-compose.prod.yml root@$DROPLET_IP:/opt/dental/`); an older copy ignores `APP_VERSION`.

On the Droplet, set `APP_VERSION` in `/opt/dental/.env` to the new version and restart:

```bash
cd /opt/dental
sed -i 's/^APP_VERSION=.*/APP_VERSION=1.1.0/' .env    # or add the line if it is missing
docker compose -f docker-compose.prod.yml up -d
```

To roll back, set `APP_VERSION` to the previous version and run the same `up -d`.
A release that adds a file under `supabase/migrations/` needs `npx supabase db push` first (never the seed).

## Backend (Python / FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env     # fill in values; never commit .env
pytest
uvicorn app.main:app --reload --port 8000
```

- Webhook: `POST /api/vapi/webhook` with `Authorization: Bearer <VAPI_WEBHOOK_SECRET>` (same path as before; point the Vapi server URL at the backend host). Health: `GET /health`.
- Vapi structured output management: `python -m scripts.manage_vapi_structured_output list | update | delete-duplicate`.
- The service-role key is used only here, server-side.

## API

Interactive documentation (every endpoint, field and error response) is served by the running backend at **http://localhost:8000/docs** (Swagger UI) and `/redoc`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login` | Sign in; returns access/refresh tokens and the staff profile |
| POST | `/api/v1/auth/refresh` | Exchange a refresh token for a new session |
| POST | `/api/v1/auth/logout` | Sign out |
| GET | `/api/v1/auth/me` | Signed-in staff profile |
| GET | `/api/v1/office-settings` | Practice name |
| GET | `/api/v1/calls?period=24h\|week\|month\|custom` | Calls in a reporting period (`start_date`/`end_date` for `custom`) |
| GET | `/api/v1/follow-up-tasks?period=...` | Follow-up tasks for consented calls in the period |
| PATCH | `/api/v1/follow-up-tasks/{id}/status` | Set `To-Do` / `In Progress` / `Complete` |
| GET | `/api/v1/follow-up-tasks/{id}/history` | Status changes of a task, newest first, with who made each (empty list if never changed) |
| POST | `/api/vapi/webhook` | Vapi end-of-call report (Bearer `VAPI_WEBHOOK_SECRET`) |
| GET | `/health` | Health check |

Dashboard endpoints need `Authorization: Bearer <access_token>`. They query Supabase **as the signed-in staff member** (publishable key + their token), so row-level security still applies; the service-role key is used only by the webhook. Errors are always `{"error": "<message>"}`.

Each task also carries `updated_by` and `updated_by_name`: the staff member who last changed it, shown as "Modified by" in the dashboard. Both are `null` until a staff member changes the task, and the dashboard then shows the field empty.

**Names in Devanagari.** When a caller's name arrives in Devanagari (Hindi, Marathi, Nepali), the backend saves a Latin spelling in `caller_name` and `patient_name` (राहुल शर्मा becomes Rahul Sharma) and keeps the text as received in `original_name` on both calls and tasks. `original_name` is `null` when the name was already in Latin letters, and the raw AI output in `structured_analysis` is never changed. The conversion (`backend/app/domain/names.py`) uses the `indic-transliteration` library plus rules for the "a" Hindi leaves silent, nukta letters and common endings (Singh, -preet, -wal). It runs inside the backend, so names are not sent to any outside service. It is a best guess: a name can have several valid Latin spellings (Ram/Rama, Deepak/Dipak), so staff should confirm the spelling on the call, and `original_name` shows what the caller gave. If a name cannot be converted it is saved as received. Rows saved before this feature keep their Devanagari name until the same call report is received again.

## Frontend (Next.js)

```bash
cd frontend
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_BASE_URL (default http://localhost:8000)
npm run dev
```

The frontend no longer talks to Supabase. All calls go through `lib/api-client.ts` to the backend (paths in `lib/api-constants.ts`, response types in `lib/api-types.ts`). The access token is kept in `localStorage` (as supabase-js did) and refreshed automatically once on a 401. Set `CORS_ALLOWED_ORIGINS` in the backend for any other frontend origin.

## Behaviour notes

- Business rules (consent handling, summary text, 48-hour priority, task upsert that keeps staff-managed status) are ported one-to-one and covered by tests.
- AI-supplied appointment date/time strings are parsed leniently; a value with no timezone is treated as UTC (JavaScript used the server's local time).
- Reporting periods (month start, custom dates) are now resolved by the backend in the America/Toronto time zone; previously they used the browser's time zone.
- The webhook compares the secret in constant time and returns 400 for a non-JSON body (previously 500).
- Call data is personal data; tests use synthetic placeholders only. The priority and follow-up rules should be confirmed by the clinic's compliance owners before go-live, and contacting patients remains a staff decision.
- Tested against a local Supabase (sign-in, row-level security, calls, tasks, status updates). Not yet tested against a hosted Supabase project or real Vapi payloads.
