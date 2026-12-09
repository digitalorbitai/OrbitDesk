# orbitDesk demo launch checklist — 2026-12-09

Demo number bought by Saket 2026-12-09: **+1 (365) 397-9662** (E.164 `+13653979662`, Ontario 365 overlay).
App: `orbitdesk-demo/` (local MVP, tests 5/5 per README). Not deployed yet.

## Config to set
- `DEMO_PHONE_NUMBER=+13653979662`
- `VAPI_ASSISTANT_ID=<demo assistant id, once created>`
- `ADMIN_TOKEN=<strong token>` before any public exposure

## Order of operations
1. Host app behind HTTPS at `desk.digitalorbit.ca` (DNS + reverse proxy), routes `/demo`, `/api/...`, `/mission-control/...`.
2. Create Vapi demo assistant: first message uses `{{business_name}}`; add the two apiRequest tools in `vapi/`; enable end-of-call-report to `https://desk.digitalorbit.ca/api/vapi/end-of-call`.
3. Import the Twilio number into Vapi (Phone Numbers → import from Twilio; enter Twilio Account SID/Auth Token in Vapi only — never in chat/repo).
4. On the Vapi phone number: set Server URL to `https://desk.digitalorbit.ca/api/vapi/assistant-request` and leave `assistantId`/`squadId` unassigned, so Vapi sends `assistant-request` and our server returns the assistant + `business_name` variable (Vapi docs: phone number needs a server URL and no assistantId/squadId; respond within 7.5s).
5. Test: submit form with own mobile → call +1 (365) 397-9662 from that mobile → personalized greeting; call from an unregistered number → generic fallback; book a dummy slot; confirm lead + call summary in Mission Control.

## Fix before step 2 (found 2026-12-09)
- `vapi/book-demo-appointment-tool.json` sends `date` + `time` + `name` + `phone`, but `app.py:book_demo()` requires `starts_at` (ISO datetime) and raises `starts_at is required` otherwise. Align the tool schema to send `starts_at` exactly as returned by `check_demo_availability` (plus optional `service`, `lead_id`, `caller_phone`), or teach `book_demo()` to accept date+time. Re-run tests after the change.

## Before public launch
CAPTCHA on form, Vapi webhook credential/signature verification, DB backups, privacy notice, SQLite → Postgres (`schema.sql`).
