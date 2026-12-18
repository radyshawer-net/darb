# Deploying Darb to the VPS

Runbook for the Simafri VPS (`ssh darb`, Ubuntu 24.04, Docker + Compose already installed).
Follow the steps in order. Every step says how to check it worked.

> ⚠️ Never run `docker compose ... down -v` on the server: `-v` deletes the database.
> ⚠️ Never commit `.env`, never paste it in a chat or a screenshot.
> ⚠️ The server is wiped on **23 December**. The code lives on GitHub; nothing important may live only on the server.

---

## 0. Before you start

| Need | Why | Who |
|---|---|---|
| Answer from the organizers: are ports **80/443 forwarded on IPv4**? | Without it nobody outside can open the site | Sameh / Rady |
| A **production GitHub OAuth app** ("Darb (prod)") with callback `http://<HOST>/accounts/github/login/callback/` | The local app only allows `127.0.0.1` / `localhost` | Rady (repo owner) |
| SMTP for email codes (optional for the trial) | Without SMTP, emails only go to the logs, so **only GitHub login works** | Hegazi / Sameh |

`<HOST>` = `46.105.38.83` (or `46.105.38.83:<PORT>` if the organizers forward a different port), later `teamrady.xyz`.

---

## 1. Get the code

```bash
ssh darb
mkdir -p /opt && cd /opt
git clone https://github.com/radyshawer-net/darb.git
cd darb
git log --oneline -1        # note this commit: it is the version you are deploying
```

## 2. Create `.env` on the server

```bash
cp .env.example .env
chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # -> DJANGO_SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(24))"   # -> POSTGRES_PASSWORD
nano .env
```

Set these keys (values shown are the ones to use; `<...>` are secrets you paste in, never share them):

```ini
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=<generated above>
DJANGO_ALLOWED_HOSTS=46.105.38.83,teamrady.xyz,www.teamrady.xyz
# Scheme is required. Add :<PORT> to the IP entry if the site is reached on a port other than 80.
DJANGO_CSRF_TRUSTED_ORIGINS=http://46.105.38.83,http://teamrady.xyz,http://www.teamrady.xyz

# No HTTPS yet: these MUST stay off, or the site redirects to https and breaks.
DJANGO_SECURE_SSL_REDIRECT=false
DJANGO_SECURE_COOKIES=false
DJANGO_HSTS_SECONDS=0
DJANGO_BEHIND_PROXY=true

POSTGRES_DB=darb
POSTGRES_USER=darb
POSTGRES_PASSWORD=<generated above>
POSTGRES_HOST=db
POSTGRES_PORT=5432

GITHUB_CLIENT_ID=<prod OAuth app client id>
GITHUB_SECRET=<prod OAuth app secret>

# Optional: real emails (login codes). Leave EMAIL_HOST empty to print emails to the logs.
EMAIL_HOST=
EMAIL_PORT=587
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
EMAIL_USE_TLS=true
DEFAULT_FROM_EMAIL=Darb <no-reply@teamrady.xyz>

AI_ENABLED=false
```

Check: `grep -c '=' .env` shows the keys, and `ls -l .env` shows `-rw-------`.

## 3. Build and start

```bash
docker compose -f deploy/docker-compose.prod.yml up -d --build
```

The first build takes a few minutes (2 GB RAM + swap is enough). Then:

```bash
docker compose -f deploy/docker-compose.prod.yml ps
docker compose -f deploy/docker-compose.prod.yml logs --tail 40 web
```

Expected: `db` is `healthy`, `web` / `nginx` / `worker` are `Up`, and the web log ends with gunicorn `Listening at: http://0.0.0.0:8000`.
`Unknown command: 'sync_cf'` in the worker log is fine until Hegazi's `sync_cf` is merged.

## 4. Check it from the server itself

```bash
curl -s -o /dev/null -w "%{http_code}\n" -H "Host: 46.105.38.83" http://localhost/           # 200
curl -sI -H "Host: 46.105.38.83" http://localhost/ | grep -i content-security               # CSP header present
curl -s -o /dev/null -w "%{http_code}\n" -H "Host: 46.105.38.83" http://localhost/static/css/app.css   # 200
curl -s -o /dev/null -w "%{http_code}\n" -H "Host: 46.105.38.83" http://localhost/accounts/login/      # 200
```

## 5. Admin account, site name, coach accounts

```bash
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py createsuperuser
```

Site name used in emails (only if `django.contrib.sites` is installed):

```bash
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py shell -c \
"from django.contrib.sites.models import Site; Site.objects.update_or_create(id=1, defaults={'domain': 'teamrady.xyz', 'name': 'Darb'})"
```

Make the mentor a coach **after they have logged in once**:

```bash
docker compose -f deploy/docker-compose.prod.yml exec web python manage.py shell -c \
"from django.contrib.auth import get_user_model as U; print(U().objects.filter(email__iexact='MENTOR_EMAIL').update(role='coach'))"
```

It must print `1`.

## 6. Check it from outside

Open `http://<HOST>/` in a browser (and on a phone on mobile data):

- [ ] Home page in Arabic, fonts and logo load
- [ ] ع / EN switch works (no 403)
- [ ] Login with GitHub works and comes back logged in
- [ ] `/me/` opens
- [ ] F12 → Console: **no** `Content-Security-Policy` / `Refused to` errors

If ports 80/443 are **not** forwarded yet, test through an SSH tunnel (testing only):

```bash
ssh -p 22909 -L 8080:localhost:80 root@46.105.38.83
# then add localhost to DJANGO_ALLOWED_HOSTS and http://localhost:8080 to DJANGO_CSRF_TRUSTED_ORIGINS,
# restart web, and open http://localhost:8080 on your laptop
```

## 7. Updating (every deploy after the first)

```bash
cd /opt/darb
docker compose -f deploy/docker-compose.prod.yml exec db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > ~/backup-$(date +%F-%H%M).sql
git pull
docker compose -f deploy/docker-compose.prod.yml up -d --build
docker compose -f deploy/docker-compose.prod.yml logs --tail 40 web
```

## 8. Rolling back

```bash
git log --oneline -5
git checkout <last good commit>
docker compose -f deploy/docker-compose.prod.yml up -d --build
# when fixed on main: git checkout main && git pull && up -d --build
```

Restore a database backup only if a migration broke data (ask the team first):

```bash
cat ~/backup-XXXX.sql | docker compose -f deploy/docker-compose.prod.yml exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `400 Bad Request` | Host not in `DJANGO_ALLOWED_HOSTS` | Add it, then `up -d --force-recreate web` |
| `403 CSRF verification failed` | Origin (with port) missing from `DJANGO_CSRF_TRUSTED_ORIGINS`, or secure cookies on over http | Fix `.env`, recreate web |
| Redirects to `https://` and fails | `DJANGO_SECURE_SSL_REDIRECT` not `false` | Set it to `false`, recreate web |
| CSS / fonts 404 | collectstatic failed | `logs web`; check the `static_volume` |
| `502 Bad Gateway` | web container down | `logs --tail 80 web` |
| `500` on `/me/` | cache table missing or migration error | `logs web`; `exec web python manage.py createcachetable` |
| GitHub: `redirect_uri is not associated` | Callback URL of the prod OAuth app ≠ `<HOST>` | Fix the callback URL on GitHub |
| Login code never arrives | No SMTP (`EMAIL_HOST` empty): codes are only in `logs web` | Use GitHub login, or set SMTP |

`.env` changes need `docker compose -f deploy/docker-compose.prod.yml up -d --force-recreate web worker`.
