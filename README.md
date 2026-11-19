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
└── frontend/            Existing Next.js staff dashboard (reads Supabase with the signed-in user)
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

## Frontend (Next.js)

```bash
cd frontend
npm install
cp /dev/null .env.local   # then set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
npm run dev
```

The dashboard, login and connection-test pages are unchanged. The webhook route that used to live in the frontend now lives in the backend.

## Behaviour notes

- Business rules (consent handling, summary text, 48-hour priority, task upsert that keeps staff-managed status) are ported one-to-one and covered by tests.
- AI-supplied appointment date/time strings are parsed leniently; a value with no timezone is treated as UTC (JavaScript used the server's local time).
- The webhook compares the secret in constant time and returns 400 for a non-JSON body (previously 500).
- Call data is personal data; tests use synthetic placeholders only. The priority and follow-up rules should be confirmed by the clinic's compliance owners before go-live, and contacting patients remains a staff decision.
- Not yet tested against a live Supabase project or real Vapi payloads.
