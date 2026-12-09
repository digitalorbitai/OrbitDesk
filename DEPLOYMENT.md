# Deploying desk.digitalorbit.ca (DigitalOcean Droplet, Docker)

One Caddy proxy fronts three services on a single Droplet:

| Route | Service | What it is |
|---|---|---|
| `/` | frontend (Next.js) | orbitDesk product landing page, CTA to `/demo` |
| `/login` | frontend | Customer sign-in |
| `/dashboard` | frontend | Paying-customer dashboard |
| `/demo`, `/api/leads`, `/api/vapi/*`, `/api/tools/*`, `/mission-control/*`, `/api/mission-control/*`, `/healthz` | demo (Python, `orbitdesk-demo/`) | Demo form, Vapi webhooks/tools, Mission Control demo leads |
| `/api/*` (everything else), `/health`, `/docs` | backend (FastAPI) | Dashboard API |

Routing lives in `deploy/Caddyfile`; the stack is `deploy/docker-compose.prod.yml`.
The demo routes are matched **before** the backend `/api/*` rule — keep that order.

## 1. DNS

At the digitalorbit.ca DNS host, add:

- Type `A`, Name/Host `desk`, Value `<Droplet public IPv4>`, TTL 300 (or Auto).
- Add `AAAA` only if the Droplet has working public IPv6; otherwise omit it.

Wait until `desk.digitalorbit.ca` resolves to the Droplet before first start,
so Caddy can issue the HTTPS certificate. Ports 80 and 443 must be open
(firewall + DigitalOcean cloud firewall if used).

## 2. Get the code and images

```bash
git clone -b migration-to-python https://github.com/kabrasaket/OrbitDesk.git
cd OrbitDesk/deploy
```

The demo service builds from this checkout (`../orbitdesk-demo`), so a full
clone is required — copying only the `deploy/` folder is not enough anymore.

`backend` and `frontend` images (`dental-backend`, `dental-frontend`) are
still built elsewhere and loaded on the Droplet as before
(see `docs/DEPLOY_DROPLET.md`). **Rebuild and reload the frontend image** so
it contains the new landing page at `/` and the updated `/login` UI.

## 3. Environment (`deploy/.env`)

```bash
cp .env.example .env
# edit .env — never commit it
```

Required values:

- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY` — as before.
- `VAPI_WEBHOOK_SECRET` — as before.
- `SITE_ADDRESS=desk.digitalorbit.ca` — enables automatic HTTPS in Caddy.
- `CORS_ALLOWED_ORIGINS=https://desk.digitalorbit.ca`
- `APP_VERSION` — image tag to run (default `latest`).
- `DEMO_PHONE_NUMBER=+13653979662` — demo number revealed after the form.
- `VAPI_ASSISTANT_ID=6b9570a6-4c72-4852-9c5f-7c00776d73ae` — Vapi demo assistant.
- `ADMIN_TOKEN` — **required**, protects Mission Control demo leads.
  Generate with `openssl rand -hex 32`. Compose refuses to start without it.

## 4. Start / update

```bash
cd OrbitDesk/deploy
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f proxy demo frontend backend
```

Update later: `git pull`, reload rebuilt backend/frontend images if changed,
then re-run the `up -d --build` command. Demo leads persist in the
`orbitdesk_data` volume — never `docker compose down -v` unless wiping leads.
Back the volume up regularly (see `orbitdesk-demo/README.md`).

## 5. Verify

```bash
curl -I https://desk.digitalorbit.ca/          # landing page
curl -I https://desk.digitalorbit.ca/login     # sign-in
curl -I https://desk.digitalorbit.ca/dashboard # dashboard (redirects to login if signed out)
curl -I https://desk.digitalorbit.ca/demo      # demo form
curl -fsS https://desk.digitalorbit.ca/healthz # demo service health
curl -fsS https://desk.digitalorbit.ca/health  # backend health
```

Then in a browser: open `/`, click **Try the demo**, submit the form with a
real phone number, and confirm the demo number is revealed.

## 6. Vapi switch (only after HTTPS above works)

The demo number +1 (365) 397-9662 is currently assigned directly to the
orbitDesk Demo assistant in Vapi, so calls get the generic greeting. For
caller-ID personalization (business-name greeting):

1. Vapi → Phone Numbers → +13653979662.
2. Set Server URL to `https://desk.digitalorbit.ca/api/vapi/assistant-request`.
3. Remove/unassign the fixed assistant so Vapi sends `assistant-request`;
   the endpoint returns the assistant ID + business-name variables.
4. Confirm the assistant's end-of-call server URL is
   `https://desk.digitalorbit.ca/api/vapi/end-of-call` and its tools point to
   `https://desk.digitalorbit.ca/api/tools/check-availability` and
   `https://desk.digitalorbit.ca/api/tools/book-demo-appointment`.
5. Test end to end: submit `/demo` form, call from the same phone, verify the
   business-name greeting, dummy-calendar booking, and the lead/call appearing
   in Mission Control:
   `https://desk.digitalorbit.ca/mission-control/leads` (needs `ADMIN_TOKEN`).
