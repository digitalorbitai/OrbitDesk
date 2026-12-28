# orbitDesk login IP tracking and Ontario geo-blocking

## Policy

Production login and session refresh are allowed only when the client IP
geolocates to **Ontario, Canada**. This applies to clinic users and the
Digital Orbit super-admin. Unknown, private/non-public, or unresolvable
locations fail closed. The public login error remains generic and does not
reveal the geographic policy.

Existing access tokens are not rechecked on every API request. They expire
normally; refresh is geo-checked, so an outside-Ontario session cannot keep
renewing itself (except during Saket's temporary travel override).

Every login success/failure and refresh success/block is written to
`orbitdesk.security_audit_logs.metadata` with, when available:

- `ip_address`, `country_code`, `country`, `province`, `state`, `city`
- `user_agent`
- `geo_allowed`, `geo_policy`, `blocked_reason`, `override_used`
- `auth_action` (`login` or `refresh`) and `failure_reason`

Passwords and tokens are never written to audit metadata. Audit logs and the
IP/location display are visible only to the internal super-admin.

## Client IP and proxy trust

Caddy runs on the private Docker network and appends the client address it
observed to `X-Forwarded-For`. The backend trusts forwarded headers only when
the direct peer is private, loopback, or link-local, and then uses the
right-most valid forwarded address (entries to the left can be client-supplied).
If the backend is reached directly from a public peer, forwarded headers are
ignored. The backend port is not published in production compose.

## Configuration

Production `.env` values:

```dotenv
LOGIN_GEO_MODE=ontario
LOGIN_GEO_DB_PATH=/srv/geoip/dbip-city-lite.mmdb
LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL=kabra.skit@gmail.com
LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL=
LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE=worldwide
```

- `LOGIN_GEO_MODE=ontario` is the production default in the backend image.
- `LOGIN_GEO_MODE=off` is only for local development/tests or emergency
  rollback. Invalid modes fail closed as Ontario.
- If the MMDB is missing/corrupt in Ontario mode, login/refresh fail closed;
  `/health` still works and the backend logs the database error.

## Temporary travel override (Saket only)

Before Saket travels outside Ontario, set an expiry with timezone and choose
the narrowest scope that fits the trip. The override applies only to the exact
configured email; clinic users remain Ontario-only.

Canada-only example (other provinces allowed, outside Canada blocked):

```dotenv
LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL=kabra.skit@gmail.com
LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL=2027-01-15T23:59:59-05:00
LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE=canada
```

Worldwide example (outside Canada allowed until expiry):

```dotenv
LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL=kabra.skit@gmail.com
LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL=2027-01-15T23:59:59-05:00
LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE=worldwide
```

Then restart/recreate only the backend so it rereads `.env`, for example from
`/opt/dental/deploy`:

```bash
docker compose -p dental -f docker-compose.prod.yml up -d --no-deps backend
```

Verify `/health`, then test Saket's login from the travel location. After the
expiry timestamp the override stops automatically. Clear
`LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL` after return as cleanup. Invalid, expired,
timezone-less, or wrong-scope override settings fail closed to Ontario.

Important: enable the override **before leaving Ontario** or have someone with
server access enable it; once outside Ontario, Saket cannot log in to change it
himself through the dashboard.

## GeoIP database, attribution, and monthly update

The backend image downloads **DB-IP City Lite** at build time from:

```text
https://download.db-ip.com/free/dbip-city-lite-YYYY-MM.mmdb.gz
```

It tries the current month, then the previous month, checks archive/database
size, records SHA-256 and month in `/srv/geoip/dbip-city-lite.version.txt`,
and installs `/srv/geoip/dbip-city-lite.mmdb`. The MMDB is not committed to
Git.

Attribution: **IP geolocation by DB-IP** — https://db-ip.com — licensed under
**CC BY 4.0** — https://creativecommons.org/licenses/by/4.0/. The same credit
is shown in the super-admin audit-log UI and in
`/srv/geoip/ATTRIBUTION.txt` in the backend image.

Monthly update responsibility: Digital Orbit operations should rebuild and
redeploy the backend image once per month after DB-IP publishes the new file
(usually on the 1st), verify the version file and Ontario/US test lookups, and
keep the previous image for rollback. Rebuilding is preferred over copying a
new MMDB into a running container because the image remains reproducible.

## Rollback

Fastest rollback if legitimate Ontario users are locked out:

1. Set `LOGIN_GEO_MODE=off` in `/opt/dental/deploy/.env`.
2. Recreate only the backend:
   `docker compose -p dental -f docker-compose.prod.yml up -d --no-deps backend`
3. Verify `/health` and login.
4. Investigate the audit metadata before re-enabling Ontario mode.

Alternatively, set `APP_VERSION` back to the previous backend/frontend version
and recreate backend/frontend. Do not roll back the database; this feature
uses the existing audit `metadata` JSONB column and needs no schema change.

## Limitations

IP geolocation is approximate. Mobile carriers, VPNs, corporate gateways,
private relay, newly allocated ranges, and datacenter IPs can resolve to the
wrong province/country. For example, the Toronto Droplet IP resolved to
Langley, British Columbia in the December 2026 DB-IP City Lite database,
while Ontario residential examples resolved to Ontario. Geo-blocking is a
security layer, not proof of physical location, and it does not replace strong
passwords, rate limiting, or account monitoring.
