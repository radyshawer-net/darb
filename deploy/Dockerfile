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

COPY . /app/
RUN tailwindcss -i static/css/input.css -o static/css/app.css --minify
# Build the translation files (.po -> .mo). DEBUG=true only for this one command,
# so settings load without a secret key; nothing here reaches the running app.
RUN DJANGO_DEBUG=true python manage.py compilemessages

EXPOSE 8000
