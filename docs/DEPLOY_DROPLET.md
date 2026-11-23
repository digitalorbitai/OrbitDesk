# Deploy on a DigitalOcean Droplet (by IP address)

Goal: run the whole app on one small Droplet and open it at `http://<droplet-ip>`.
The database stays on a hosted Supabase project.

```
Browser ──► Droplet :80 ──► Caddy ──┬─► /api/*, /health, /docs  ──► backend (FastAPI)
                                    └─► everything else          ──► frontend (Next.js)
                                                backend ──► hosted Supabase
```

The site and the API share one address, so there are no CORS or API-URL settings to juggle.

> **Read this first.** A bare IP means plain **HTTP**: passwords and tokens travel unencrypted.
> Use it only with test data. Before any real patient data or real calls, add a domain and HTTPS
> (see "Next: domain and HTTPS"). Vapi most likely requires an HTTPS webhook URL too, so real call
> reports will need that step (check Vapi's docs).

Estimated cost: Droplet about $6/month (1 GB), Supabase free tier $0 for testing
(it pauses after about a week of inactivity; use Pro, about $25/month, for real use). Check current prices.

## 1. Set up Supabase (hosted)

1. Create a project at <https://supabase.com> and note the **project ref**, the **URL**, the **publishable (anon) key** and the **service-role key** (Project Settings, API).
2. From your laptop, in the repo root, create the tables:

   ```bash
   npx supabase login
   npx supabase link --project-ref <your-project-ref>
   npx supabase db push
   ```

   This applies `supabase/migrations/`. It does **not** load `supabase/seed.sql` (never run that seed on a real project: it creates a user with a known password).
   If the project already has tables, compare first with `npx supabase db pull` instead of pushing.
3. Create a staff login: Supabase, **Authentication, Users, Add user** (tick auto-confirm). Copy the new user's **UID**.
4. In the SQL editor, create the staff profile and practice name (replace the placeholders):

   ```sql
   insert into public.profiles (id, full_name, role)
   values ('<user-uid>', 'Your Name', 'receptionist');

   insert into public.office_settings (practice_name) values ('Your Practice');
   ```

   Without a `profiles` row, sign-in returns 403 by design.

## 2. Create the Droplet

1. DigitalOcean, **Create, Droplets**: Ubuntu 24.04 LTS, Basic, the 1 GB regular option (about $6/month), a region close to your users (and acceptable for your data-protection rules).
2. Authentication: **SSH key** (add yours). Do not use a password.
3. Note the Droplet's public IP, used as `<droplet-ip>` below.

## 3. Prepare the server

```bash
ssh root@<droplet-ip>
```

Add swap, because building the frontend needs more than 1 GB of memory:

```bash
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

Firewall (SSH and web only):

```bash
ufw allow OpenSSH && ufw allow 80/tcp && ufw --force enable
```

Install Docker:

```bash
apt-get update && apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sh
```

## 4. Get the code (skip if you build on your laptop; see below)

```bash
git clone -b migration-to-python https://github.com/kabrasaket/dental-receptionist-dashboard.git /opt/dental
cd /opt/dental/deploy
```

(If the repository is private, clone with a deploy key or a personal access token. Switch `-b` to your main branch once merged.)

## 5. Configure

```bash
cp .env.example .env
nano .env
```

Fill in:

| Variable | Value |
|---|---|
| `SUPABASE_URL` | your project URL |
| `SUPABASE_PUBLISHABLE_KEY` | the publishable (anon) key |
| `SUPABASE_SERVICE_ROLE_KEY` | the service-role key (secret; stays on the server) |
| `VAPI_WEBHOOK_SECRET` | a long random string: `openssl rand -hex 32` |
| `CORS_ALLOWED_ORIGINS` | `http://<droplet-ip>` |
| `HTTP_PORT` | `80` |

`.env` is gitignored. Never commit it.

## 6. Start

```bash
docker compose up -d --build
```

The first build takes several minutes. Then check:

```bash
docker compose ps
curl http://localhost/health
```

## 7. Use it

- App: `http://<droplet-ip>` (goes to the sign-in page; sign in with the user from step 1).
- API docs: `http://<droplet-ip>/docs`.
- Health: `http://<droplet-ip>/health`.

A new Supabase project has no calls yet, so the dashboard starts empty. Calls appear when Vapi posts reports to `http://<droplet-ip>/api/vapi/webhook` with header `Authorization: Bearer <VAPI_WEBHOOK_SECRET>`.

## Build on your laptop instead (nothing installed on the Droplet)

Use this if the Droplet is bare and you would rather not build there. The server only needs Docker.
Skip steps 3 (swap) and 4 (git clone) above; still do the firewall and the Docker install.

**Important:** Apple Silicon Macs build `arm64` images by default, but Droplets are `amd64`.
Always pass `--platform linux/amd64`, or the containers fail on the Droplet with `exec format error`.
Building for another architecture is slower on your Mac (several minutes).

1. On your laptop, in the repo's `deploy/` folder, build the two images:

   ```bash
   docker buildx build --platform linux/amd64 -t dental-backend:latest --load ../backend
   ```

   ```bash
   docker buildx build --platform linux/amd64 -t dental-frontend:latest --build-arg NEXT_PUBLIC_API_BASE_URL="" --load ../frontend
   ```

2. Send the images to the Droplet (no registry needed; the first transfer is a few hundred MB):

   ```bash
   docker save dental-backend:latest dental-frontend:latest | gzip | ssh root@<droplet-ip> "gunzip | docker load"
   ```

3. Create the folder on the Droplet and copy the three small files it needs:

   ```bash
   ssh root@<droplet-ip> "mkdir -p /opt/dental"
   ```

   ```bash
   scp docker-compose.prod.yml Caddyfile .env.example root@<droplet-ip>:/opt/dental/
   ```

4. On the Droplet, configure and start:

   ```bash
   ssh root@<droplet-ip>
   cd /opt/dental && cp .env.example .env && nano .env     # fill in as in step 5
   docker compose -f docker-compose.prod.yml up -d
   docker compose -f docker-compose.prod.yml ps
   ```

**To update later:** rebuild on your laptop (step 1), run the `docker save ... | ssh ...` command again (step 2), then on the Droplet run `docker compose -f docker-compose.prod.yml up -d` (it recreates the containers with the new images).

A container registry (DigitalOcean Container Registry or Docker Hub, private) is the tidier option once you update often: `docker push` from your laptop, `docker pull` on the Droplet. It adds a login step and possibly a small cost.

## Everyday operations

```bash
cd /opt/dental/deploy
docker compose logs -f backend      # backend logs (also: frontend, proxy)
docker compose restart backend
git pull && docker compose up -d --build    # update to the latest code
docker compose down                 # stop everything
```

## Next: domain and HTTPS

1. Buy a domain and add an **A record** pointing to `<droplet-ip>`.
2. Allow HTTPS: `ufw allow 443/tcp`.
3. In `deploy/Caddyfile` change the first line from `:80 {` to `your.domain.com {`, and in `deploy/docker-compose.yml` add `- "443:443"` under the proxy's `ports`.
4. Set `CORS_ALLOWED_ORIGINS=https://your.domain.com` in `.env`, then `docker compose up -d --build`.

Caddy then gets and renews a free certificate automatically. Use `https://your.domain.com/api/vapi/webhook` in Vapi.

## Hardening checklist (before real data)

- HTTPS in place; SSH key login only; `ufw` enabled.
- Droplet backups on (about 20% extra) and Supabase Pro (daily backups).
- Row-level security confirmed on in Supabase.
- Consider closing public access to `/docs` (remove it from the `@backend` line in the Caddyfile).
- Confirm lawful basis, retention and hosting region with your DPO or Legal: call data is personal and may include health information.

## Troubleshooting

| Symptom | Check |
|---|---|
| Page does not load | `ufw status` allows 80; `docker compose ps` shows all three running |
| `/health` fails | `docker compose logs backend` |
| Login returns "Login failed" | wrong password, or no matching `profiles` row (403 message otherwise) |
| "Supabase configuration missing" | `.env` values empty; `docker compose up -d` again after editing |
| Build killed or very slow | swap not enabled (step 3); try a 2 GB Droplet |
| Free Supabase project stops responding | it paused after inactivity; resume it in the Supabase dashboard |
