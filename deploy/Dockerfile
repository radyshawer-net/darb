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

COPY . /app/
# Build the translation files (.po -> .mo). DEBUG=true only for this one command,
# so settings load without a secret key; nothing here reaches the running app.
RUN DJANGO_DEBUG=true python manage.py compilemessages

EXPOSE 8000
