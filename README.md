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
└── frontend/            Next.js staff dashboard (talks only to the backend API)
```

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
| POST | `/api/vapi/webhook` | Vapi end-of-call report (Bearer `VAPI_WEBHOOK_SECRET`) |
| GET | `/health` | Health check |

Dashboard endpoints need `Authorization: Bearer <access_token>`. They query Supabase **as the signed-in staff member** (publishable key + their token), so row-level security still applies; the service-role key is used only by the webhook. Errors are always `{"error": "<message>"}`.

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
- Not yet tested against a live Supabase project or real Vapi payloads.
