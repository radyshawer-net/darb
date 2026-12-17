# Security Policy & Hardening — Darb

**Darb** is a competitive programming analytics and practice platform built by team **LOGICORE** for the **BATU ICPC 2026 Hackathon**.

This document outlines the security controls implemented across the repository, application, and deployment stack.

---

## 1. Secrets & Repository Hygiene
- All credentials (`SECRET_KEY`, `GITHUB_CLIENT_ID`, `GITHUB_SECRET`, database passwords) are loaded strictly from environment variables (`.env`), never hardcoded in source control.
- `.env` is excluded via `.gitignore`; production and development use separate OAuth credentials.
- **Secret Scanning:** Verified with `gitleaks detect --source . -v` (13 commits scanned, **0 leaks found**).

## 2. Authentication & Session Security
- **Passwordless Authentication:** Powered by `django-allauth` using GitHub OAuth (POST-only initiation) and one-time email sign-in codes.
- **CSRF Protection:** All state-changing `POST` forms enforce Django's `{% csrf_token %}`.
- **Production Cookie & Transport Hardening (ready for HTTPS cutover):**
  - `DEBUG = False`
  - `SECURE_SSL_REDIRECT = True`
  - `SESSION_COOKIE_SECURE = True`
  - `CSRF_COOKIE_SECURE = True`
  - HSTS enabled (`SECURE_HSTS_SECONDS`)

## 3. Reverse Proxy & Security Headers (`deploy/nginx.conf`)
- `server_tokens off;` — hides Nginx version fingerprint.
- `X-Content-Type-Options: nosniff` — prevents MIME-type sniffing.
- `X-Frame-Options: DENY` — prevents clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin` — limits referrer leakage.
- `Content-Security-Policy`:
  ```nginx
  default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self' [https://github.com](https://github.com);
