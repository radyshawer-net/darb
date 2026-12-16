# Darb (درب) — backend skeleton

Django 5.2 + PostgreSQL. This is the **skeleton**: the project settings (everything comes from environment variables),
the custom `User` model, the four apps (`accounts`, `codeforces`, `dashboard`, `groups`) and every database table with its
migration. There is no business logic yet; it arrives in small pull requests. The full README replaces this file later.

## Run it on a laptop (without Docker)

```bash
psql -U postgres -c "CREATE USER darb WITH PASSWORD 'choose-a-password' CREATEDB;"
psql -U postgres -c "CREATE DATABASE darb OWNER darb;"
python -m venv venv && source venv/bin/activate     # Windows PowerShell:  venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                                 # then put the same password in POSTGRES_PASSWORD
python manage.py migrate
python manage.py runserver
```

It works when <http://127.0.0.1:8000/admin/login/> shows the Django login page.
(The home page and the login pages arrive in later pull requests, so `/` is a 404 for now.)

## What Docker needs to know (Sameh)

| Topic | Value |
|---|---|
| Base image | `python:3.12-slim` (tested on Python 3.11, 3.12 and 3.13). Use a Debian image, not Alpine |
| Install | `pip install --no-cache-dir -r requirements.txt` — `psycopg[binary]` brings its own libpq, so no `apt` packages are needed |
| Database | PostgreSQL 14 or newer (tested on 16), for example the `postgres:16` image |
| Configuration | environment variables only: `env_file: .env`. Never copy `.env` into an image: put `.env`, `.git`, `venv`, `__pycache__` in `.dockerignore` |
| Inside Compose | `POSTGRES_HOST=db` (the service name). `POSTGRES_DB / USER / PASSWORD` must equal what the `db` service starts with |
| Start order | the app does not retry its first database connection, so give `db` a healthcheck (`pg_isready -U $POSTGRES_USER -d $POSTGRES_DB`) and use `depends_on: db: condition: service_healthy` |
| web, local | `python manage.py migrate && python manage.py runserver 0.0.0.0:8000` with `DJANGO_DEBUG=true` (`.env.example` already says so). Port 8000 |
| web, server | `gunicorn config.wsgi:application --bind 0.0.0.0:8000`, `DJANGO_DEBUG=false`, a long random secret key, the allowed hosts and CSRF origins (all variable names are in `.env.example`), Nginx in front that sends `X-Forwarded-Proto` together with `DJANGO_BEHIND_PROXY=true`; `python manage.py collectstatic --noinput` and let Nginx serve `staticfiles/` |
| worker | `python manage.py cf_sync --loop --interval 60`. The command arrives with pull request 6: add the service when it is merged |
| Hosts | with `DJANGO_DEBUG=true` only `localhost` and `127.0.0.1` are allowed; add other names (for example `web`) to `DJANGO_ALLOWED_HOSTS` |
| Works when | `docker compose exec web python manage.py migrate` prints `Applying ... OK` lines and `http://localhost:8000/admin/login/` shows the login page |

With `DJANGO_DEBUG=false` the site redirects every plain-HTTP request to HTTPS on purpose (it is a requirement of the study),
so a local Compose file must use `DJANGO_DEBUG=true`.

## Where everybody works

| Folder | Owner |
|---|---|
| `config/`, `accounts/`, `codeforces/`, `dashboard/`, `groups/` | Hegazi (Sameh reviews every change to settings and views) |
| `analysis/` (plain Python, no Django; create it next to the apps) | Rady |
| `templates/`, `static/css/` | Salma |
| `static/js/` | Rady |
| `Dockerfile`, `docker-compose.yml`, `deploy/`, `.env.example`, `SECURITY.md` | Sameh |

Only Hegazi creates migrations. Need a new column? Tell him.
