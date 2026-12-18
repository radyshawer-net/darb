FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    gettext \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Tailwind standalone CLI (no Node). Pinned so every build gives the same CSS.
ADD --chmod=755 https://github.com/tailwindlabs/tailwindcss/releases/download/v4.1.11/tailwindcss-linux-x64 /usr/local/bin/tailwindcss

# The project code. (Dev compose also mounts the folder over this; production uses this copy.)
COPY . /app/

# static/css/app.css is generated, never committed.
RUN tailwindcss -i static/css/input.css -o static/css/app.css --minify

# Build the translation files (.po -> .mo). DEBUG=true only for this one command,
# so settings load without a secret key; nothing here reaches the running app.
RUN DJANGO_DEBUG=true python manage.py compilemessages --ignore=.venv --ignore=venv

# Run as a normal user, not root. staticfiles/ is created here so the named
# volume mounted on it starts owned by this user.
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/staticfiles \
    && chown -R app:app /app
USER app

EXPOSE 8000
