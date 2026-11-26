# Backlog: missing features by priority

Status: nothing below is built yet. Tick items as they are done.
Privacy and retention items need decisions from the DPO / Legal first.

## Urgent (before real patient calls)

- [ ] Alerts for urgent calls (emergency / high priority) by email, SMS or Slack
- [ ] Keep failed webhook reports (raw payload) and replay them, so no call is lost
- [ ] Security hardening: login rate limiting, security headers (HSTS, CSP), hide `/docs`, upgrade Next.js (known vulnerability), SSH key-only login, own domain instead of sslip.io
- [ ] Backups (Droplet and database) plus uptime and error monitoring
- [ ] Live refresh of the dashboard (new calls appear without a reload)
- [ ] Confirm row-level security policies in the real Supabase project
- [x] Audit trail for task changes: who last changed a task ("Modified by") and a status history (migration `20260102000000_task_audit_trail.sql`)
- [x] Names given in Devanagari are saved in Latin letters, with the original kept in `original_name` (migration `20260103000000_original_name.sql`)
- [ ] Audit log of who viewed call details and transcripts, and data retention / erasure rules for it and the status history (DPO / Legal decide the rules)

## Medium

- [ ] Show `original_name` in the dashboard next to the Latin name, and convert Devanagari names already stored (one-off script)

- [ ] CI: run backend tests and build the Docker images on every push
- [ ] Staff user management: invite users, password reset, "forgot password"
- [ ] Roles and permissions (the `role` field exists but is unused)
- [ ] Task assignment and due dates (columns exist, no screen or API)
- [ ] Notes and outcome on a call or task (`appointment_outcome` is never filled)
- [ ] Server-side pagination (the call list is capped at 2,000 and filtered in the browser)
- [ ] Handle consent withdrawn after the call
- [ ] Frontend automated tests
- [ ] Deploy automation and a documented key-rotation / restore process

## Low

- [ ] Search across all dates; CSV export and print view
- [ ] Reports and trends (calls by hour, response time)
- [ ] Appointment-system integration
- [ ] Call recording playback
- [ ] Multi-clinic support
- [ ] Accessibility and mobile review of the dashboard
