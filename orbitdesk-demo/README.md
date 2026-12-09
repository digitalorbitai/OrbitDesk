# orbitDesk demo — desk.digitalorbit.ca/demo

Local MVP, Python stdlib only (no pip installs). Form → permanent lead (SQLite,
Postgres-ready schema in `schema.sql`) → reveal demo number → Vapi inbound
`assistant-request` webhook matches caller ID to latest lead for that phone
(no expiry; latest wins) → agent greets with `{{business_name}}`, dummy
Toronto calendar tools, end-of-call stored, Mission Control leads dashboard.

## Run locally
```bash
cd orbitdesk-demo
DEMO_PHONE_NUMBER=+13653979662 VAPI_ASSISTANT_ID=6b9570a6-4c72-4852-9c5f-7c00776d73ae python3 app.py
# http://127.0.0.1:8091/demo
python3 -m unittest discover -s tests -v
```

## Env vars
| Var | Purpose |
|---|---|
| `DEMO_PHONE_NUMBER` | Twilio number revealed after form (placeholder until purchased) |
| `VAPI_ASSISTANT_ID` | Demo assistant returned by assistant-request webhook |
| `DATABASE_PATH` | SQLite path (default `./orbitdesk_demo.db`) |
| `ADMIN_TOKEN` | If set, Mission Control page/API require `X-Admin-Token` header or `?token=` |
| `PORT` | Default 8091 |

## Endpoints
- `GET /demo` — form page
- `POST /api/leads` — {name, business_name, email, phone, consent} → lead + demo number
- `POST /api/vapi/assistant-request` — caller-ID match → assistantId + variableValues
  (`business_name`, `owner_name`, `lead_id`, `is_personalized`, `timezone`); generic fallback if no match
- `POST /api/tools/check-availability` — {date?} → dummy weekday slots (America/Toronto)
- `POST /api/tools/book-demo-appointment` — {starts_at, service?, lead_id?} → demo booking
- `POST /api/vapi/end-of-call` — stores summary/transcript/booking, linked to lead
- `GET /mission-control/leads?demo_number=&source=` — dashboard (filterable)
- `GET /api/mission-control/leads?demo_number=&source=` — JSON

## Deployment steps (not done — needs Saket approval)
1. Buy a Twilio number; import/attach it in Vapi as the demo phone number.
2. Create Vapi demo assistant: first message uses `{{business_name}}`; add API-request
   tools pointing at the two `/api/tools/...` endpoints; enable end-of-call-report
   server message to `/api/vapi/end-of-call`.
3. On the Vapi phone number, set Server URL to `https://desk.digitalorbit.ca/api/vapi/assistant-request`
   and leave assistant unassigned so Vapi sends assistant-request (verify current Vapi
   behaviour at setup; response must be < 7.5s — our lookup is one indexed query).
4. Host app behind HTTPS (reverse proxy), set env vars incl. strong `ADMIN_TOKEN`,
   point DNS `desk.digitalorbit.ca` at host, route `/demo` + `/api/...` + `/mission-control/...`.
5. Before public launch: CAPTCHA on form, webhook signature/credential verification,
   backups, privacy notice, move SQLite → Postgres using `schema.sql`.

## Notes / limits
- Rate limits are in-memory per process (10 lead posts/hr/IP, 120 webhook/min/IP).
- Dummy calendar: weekdays 9,10,11,1,2,3,4 Toronto; one global calendar.
- No secrets in repo; do not commit the .db file (contains lead PII).

## Production deployment (Docker + Caddy)

Prerequisites: Linux server with Docker + Compose plugin, ports 80/443 open,
DNS A record `desk` → server public IPv4 (see below). Caddy obtains HTTPS
automatically once DNS resolves to the server.

```bash
# on the server, in this folder
cp .env.production.example .env.production
# edit .env.production: set a strong ADMIN_TOKEN (openssl rand -hex 32)
docker compose up -d --build
docker compose ps
docker compose logs -f app caddy
curl -fsS https://desk.digitalorbit.ca/healthz
curl -I https://desk.digitalorbit.ca/demo
```

SQLite persists in the `orbitdesk_data` Docker volume (`/data/orbitdesk_demo.db`).
Back it up regularly, e.g.
`docker compose exec app python3 -c "import sqlite3; sqlite3.connect('/data/orbitdesk_demo.db').backup(sqlite3.connect('/data/backup.db'))"`
then copy out with `docker compose cp app:/data/backup.db ./backup.db`.

Update: `git pull` (or copy new files) then `docker compose up -d --build`.
Stop: `docker compose down` (volumes/data retained; never add `-v` unless wiping leads).

### DNS
At the digitalorbit.ca DNS host add:
- Type `A`, Name/Host `desk`, Value `<server public IPv4>`, TTL 300 (or Auto).
- Add `AAAA` only if the server has working public IPv6; otherwise omit it.
Wait for propagation, then start/restart Caddy so it can issue the certificate.

### Vapi phone-number change (only after HTTPS is live)
Number +13653979662 is currently imported in Vapi and assigned directly to the
orbitDesk Demo assistant (6b9570a6-4c72-4852-9c5f-7c00776d73ae). For caller-ID
personalization, after `https://desk.digitalorbit.ca/healthz` works:
1. In Vapi, open Phone Numbers → +13653979662.
2. Set Server URL to `https://desk.digitalorbit.ca/api/vapi/assistant-request`.
3. Remove/unassign the fixed assistant so Vapi sends `assistant-request`;
   our endpoint returns the assistant ID + business-name variables.
4. Confirm assistant end-of-call server URL is
   `https://desk.digitalorbit.ca/api/vapi/end-of-call` and tools point to
   `/api/tools/check-availability` and `/api/tools/book-demo-appointment`.
5. Test: submit form, call from same phone, verify business-name greeting,
   dummy booking, and lead/call in Mission Control.
