# Deploy to a bare Droplet: step by step

Every command below is run **from the project root** on your laptop unless it says
"on the Droplet". The Droplet only needs Docker; you build the images on your laptop.
Longer explanations: [DEPLOY_DROPLET.md](DEPLOY_DROPLET.md).

> Steps 1-6 serve plain HTTP on a bare IP: use test data only. Step 7 turns on HTTPS.

Set your Droplet's IP once per terminal tab (replace it with yours):

```bash
export DROPLET_IP=167.99.179.168
```

## 1. Supabase (hosted), once

```bash
npx supabase login
npx supabase link --project-ref <your-project-ref>
npx supabase db push
```

Then in the Supabase dashboard: **Authentication, Users, Add user** (auto-confirm) and copy the user's UID.
In the SQL editor (never run `supabase/seed.sql` on a real project):

```sql
insert into public.profiles (id, full_name, role) values ('<user-uid>', 'Your Name', 'receptionist');
insert into public.office_settings (practice_name) values ('Your Practice');
```

Keep these three values handy (Project Settings, API): project **URL**, **publishable (anon) key**, **service-role key**.

## 2. Prepare the Droplet, once

```bash
ssh root@$DROPLET_IP
```

On the Droplet:

```bash
apt-get update && apt-get install -y ca-certificates curl
curl -fsSL https://get.docker.com | sh
ufw allow OpenSSH && ufw allow 80/tcp && ufw --force enable
mkdir -p /opt/dental
exit
```

## 3. Build the images on your laptop

Docker Desktop must be running. `--platform linux/amd64` is required (Apple Silicon builds arm64 by default, which fails on the Droplet).

```bash
docker buildx build --platform linux/amd64 -t dental-backend:latest --load backend
```

```bash
docker buildx build --platform linux/amd64 -t dental-frontend:latest --build-arg NEXT_PUBLIC_API_BASE_URL="" --load frontend
```

Both lines must print `amd64`:

```bash
docker image inspect dental-backend:latest dental-frontend:latest --format '{{.RepoTags}} {{.Architecture}}'
```

## 4. Send the images and config

```bash
docker save dental-backend:latest dental-frontend:latest | gzip | ssh root@$DROPLET_IP "gunzip | docker load"
```

```bash
scp deploy/docker-compose.prod.yml deploy/Caddyfile deploy/.env.example root@$DROPLET_IP:/opt/dental/
```

## 5. Configure and start (on the Droplet)

```bash
ssh root@$DROPLET_IP
cd /opt/dental
cp .env.example .env && chmod 600 .env
nano .env
```

Fill in `.env`:

| Variable | Value |
|---|---|
| `SUPABASE_URL` | your project URL |
| `SUPABASE_PUBLISHABLE_KEY` | publishable (anon) key |
| `SUPABASE_SERVICE_ROLE_KEY` | service-role key (secret) |
| `VAPI_WEBHOOK_SECRET` | output of `openssl rand -hex 32` |
| `CORS_ALLOWED_ORIGINS` | `http://<your droplet ip>` |
| `HTTP_PORT` | `80` |

Start and check:

```bash
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml ps
curl http://localhost/health
```

`ps` should show backend, frontend and proxy running, and `curl` should print `{"status":"ok"}`.

## 6. Use it

Open `http://<droplet-ip>` and sign in with the user from step 1. The dashboard starts empty (a new database has no calls). API docs: `http://<droplet-ip>/docs`.

## 7. Turn on HTTPS (dashboard and API together)

HTTPS needs a hostname; browsers will not trust a certificate for a bare IP. Caddy gets and renews a free
Let's Encrypt certificate by itself once the hostname points at the Droplet. The dashboard and the API share
one address, so both become `https://` at the same time, and the frontend needs no rebuild.

**Pick a hostname**

- **Your own domain (best).** Buy one, then add an **A record** `app` -> `167.99.179.168` (DigitalOcean
  Networking, Domains is free, or use your registrar's DNS). Hostname: `app.yourdomain.com`.
- **Free, for testing: sslip.io.** The name `167-99-179-168.sslip.io` already resolves to your IP, with no
  setup. It shares Let's Encrypt rate limits with everyone who uses it, so it may occasionally fail; do not
  use it for production.

```bash
export SITE_HOST=app.yourdomain.com        # or 167-99-179-168.sslip.io
```

**Open the firewall and send the updated files** (from the project root)

```bash
ssh root@$DROPLET_IP "ufw allow 443/tcp && ufw allow 443/udp"
```

```bash
scp deploy/docker-compose.prod.yml deploy/Caddyfile root@$DROPLET_IP:/opt/dental/
```

Keep port 80 open: Caddy uses it to prove you own the hostname and to redirect `http://` to `https://`.

**Switch it on (on the Droplet)**

```bash
ssh root@$DROPLET_IP
cd /opt/dental
nano .env
```

Set these two lines (use your hostname), then save with Ctrl+O, Enter, Ctrl+X:

```
SITE_ADDRESS=app.yourdomain.com
CORS_ALLOWED_ORIGINS=https://app.yourdomain.com
```

```bash
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml logs proxy | grep -i -E "certificate|obtained|error"
```

Within a minute the log should say a certificate was obtained.

**Check (from your laptop)**

```bash
curl -I https://$SITE_HOST/health
curl -I http://$SITE_HOST/health
```

The first returns `200`; the second returns a redirect to `https://`. Open `https://<hostname>` in the browser and
sign in. API docs: `https://<hostname>/docs`.

**Then**

- Set Vapi's server URL to `https://<hostname>/api/vapi/webhook` with the same `VAPI_WEBHOOK_SECRET`.
- Certificates renew automatically; they are stored in a Docker volume, so restarts and updates keep them.
- Optional hardening: add an HSTS header in the Caddyfile once you are sure HTTPS works.

| Symptom | Fix |
|---|---|
| Browser warns "not secure" / no certificate | `docker compose -f docker-compose.prod.yml logs proxy`; usually DNS not pointing at the Droplet yet (`dig +short $SITE_HOST` must print the IP) or port 80/443 blocked |
| "too many certificates" | Let's Encrypt rate limit (common with sslip.io): wait, or use your own domain |
| Page works on http but not https | `ufw status` must allow 443; check `SITE_ADDRESS` has no `http://` or trailing slash |
| Sign-in works but API calls fail | `CORS_ALLOWED_ORIGINS` must be the exact `https://` address |

## Upgrade to a new version

Use this every time you release a change. Each release gets a version tag, so the previous version stays on
the Droplet and you can roll back in seconds. All commands run from the **project root** on your laptop unless
they say "on the Droplet".

**1. Get the code you want to release and pick a version**

```bash
git pull
export VERSION=1.1.0        # use a new number each release, e.g. 1.2.0, or a date like 2026-11-30
```

**2. If the release changes the database, apply it first**

Only when the release adds a new file under `supabase/migrations/`. Review it, then:

```bash
npx supabase link --project-ref <your-project-ref>
npx supabase db push
```

Back up (or check Supabase backups) before changing a live database. Never run `supabase/seed.sql`.

The "Modified by" release adds `supabase/migrations/20260102000000_task_audit_trail.sql` (new columns, a history table and triggers). Compare your live schema first (`npx supabase db pull`), because the local migrations were reconstructed from the code. The change is additive, so the previous app version keeps working if you roll back.

The "Latin names" release adds `supabase/migrations/20260103000000_original_name.sql` (an `original_name` column on `calls` and `follow_up_tasks`; safe to run twice). **Apply it before starting the new backend**: the new backend writes that column, so saving a call fails until it exists. You can also paste the file into the Supabase SQL Editor instead of using `db push`; if you use `db push` later, run `npx supabase migration repair --status applied 20260103000000` first.

**3. Build both images for the Droplet's CPU type** (Docker Desktop must be running)

```bash
docker buildx build --platform linux/amd64 -t dental-backend:$VERSION -t dental-backend:latest --load backend
```

```bash
docker buildx build --platform linux/amd64 -t dental-frontend:$VERSION -t dental-frontend:latest --build-arg NEXT_PUBLIC_API_BASE_URL="" --load frontend
```

Both must print `amd64`:

```bash
docker image inspect dental-backend:$VERSION dental-frontend:$VERSION --format '{{.RepoTags}} {{.Architecture}}'
```

If the frontend build stops with a Next.js security notice, run the same command again.

**4. Send the new images** (the old ones stay on the Droplet)

```bash
docker save dental-backend:$VERSION dental-frontend:$VERSION | gzip | ssh root@$DROPLET_IP "gunzip | docker load"
```

**The first time you use versions, copy the updated compose file**, because an older copy on the Droplet always runs `latest` and ignores `APP_VERSION`. Do the same whenever a release changes `deploy/docker-compose.prod.yml` or `deploy/Caddyfile`:

```bash
scp deploy/docker-compose.prod.yml deploy/Caddyfile root@$DROPLET_IP:/opt/dental/
```

**5. Switch the Droplet to the new version (on the Droplet)**

```bash
ssh root@$DROPLET_IP
cd /opt/dental
grep -q '^APP_VERSION=' .env && sed -i 's/^APP_VERSION=.*/APP_VERSION=1.1.0/' .env || echo 'APP_VERSION=1.1.0' >> .env
docker compose -f docker-compose.prod.yml up -d
```

(Replace `1.1.0` with your version. The first upgrade adds the `APP_VERSION` line to `.env`; the version running before
that was `latest`.) Compose recreates only the containers whose image changed; the proxy and its certificate stay.

**6. Check**

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml images
curl https://<your-hostname>/health
```

`images` lists the version each container runs. Then open the site, hard-refresh the browser (Cmd+Shift+R) and sign in.
If something looks wrong: `docker compose -f docker-compose.prod.yml logs --tail 50 backend` (also `frontend`, `proxy`).

**7. Roll back if needed (on the Droplet)**

Point `APP_VERSION` at the previous version and restart. This takes seconds, because the old images are still there:

```bash
cd /opt/dental
sed -i 's/^APP_VERSION=.*/APP_VERSION=<previous-version>/' .env
docker compose -f docker-compose.prod.yml up -d
```

If the previous version was the first deployment, use `latest`. A database migration is **not** undone by a rollback; write a
reverse migration, or restore from a backup, if you need to undo schema changes.

**8. Clean up old versions now and then (on the Droplet)**

Keep the last two or three versions for rollback. List what is there, then remove one you no longer need:

```bash
docker images --format '{{.Repository}}:{{.Tag}}  {{.Size}}' | grep dental
docker image rm dental-backend:1.0.0 dental-frontend:1.0.0
```

(`docker image rm` refuses to remove an image that is in use.)

**Only changed the config?** For an `.env` change run `docker compose -f docker-compose.prod.yml up -d` on the Droplet. For a
Caddyfile change, `scp` it and run `docker compose -f docker-compose.prod.yml restart proxy`. No rebuild is needed.

## If something fails

| Symptom | Fix |
|---|---|
| `docker: command not found` on the Droplet | Step 2 not done |
| `exec format error` in logs | Image built for the wrong CPU; redo step 3 with `--platform linux/amd64` |
| `scp: No such file or directory` | Run it from the project root; make sure `/opt/dental` exists (step 2) |
| Page does not load | `ufw status` should allow 80; `docker compose -f docker-compose.prod.yml ps` |
| Logs | `docker compose -f docker-compose.prod.yml logs -f backend` (also `frontend`, `proxy`) |
| "Supabase configuration missing" | Empty values in `.env`; fix, then run `up -d` again |
| Sign-in fails | Wrong password, or no matching `profiles` row |
| Stop everything | `docker compose -f docker-compose.prod.yml down` |

## Before real patient data

HTTPS in place (step 7), switch SSH to key login (disable password login), turn on backups, and confirm lawful basis, retention and hosting region with your DPO or Legal.
