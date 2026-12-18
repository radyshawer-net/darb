# Security Policy & Hardening — Darb

**Darb** is a competitive programming analytics and practice platform built by team **LOGICORE** for the **BATU ICPC 2026 Hackathon**.

This document outlines the security controls implemented across the repository, application, and deployment stack.

---

## 1. Secrets & Repository Hygiene
- All credentials (`SECRET_KEY`, `GITHUB_CLIENT_ID`, `GITHUB_SECRET`, database passwords) are loaded strictly from environment variables (`.env`), never hardcoded in source control.
- `.env` is excluded via `.gitignore` and `.dockerignore`; production and development use separate OAuth credentials.
- **Secret Scanning:** Verified with `gitleaks detect --source . -v` (**21 commits scanned, 0 leaks found**).

## 2. Authentication & Session Security
- **Passwordless Authentication:** Powered by `django-allauth` using GitHub OAuth (POST-only initiation) and one-time email sign-in codes.
- **CSRF Protection:** All state-changing `POST` forms enforce Django's `{% csrf_token %}`.
- **Safe Redirects:** Redirect targets (`next`) are validated with `url_has_allowed_host_and_scheme` to prevent open-redirect vulnerabilities.
- **Production Cookie & Transport Hardening (ready for HTTPS cutover on `teamrady.xyz`):**
  - `DEBUG = False`
  - `SECURE_SSL_REDIRECT = True`
  - `SESSION_COOKIE_SECURE = True`
  - `CSRF_COOKIE_SECURE = True`
  - HSTS enabled (`SECURE_HSTS_SECONDS`)

## 3. Authorization & IDOR Protection
- **Strict Ownership Scoping:** Group management and student analysis views scope queries to `coach=request.user` (`_own_group_or_404`).
- **Non-Enumerable Responses:** Attempts to access another coach's group or student return **`404 Not Found`** instead of `403 Forbidden`.
- **Dashboard Isolation:** The student dashboard (`/me/`) reads strictly from the authenticated user's verified `cf_handle` (`@login_required`).

## 4. Input Validation, Verification & Rate Limiting
- **Handle Validation:** Enforced via strict regex (`^[A-Za-z0-9_.\-]{3,24}$`) and canonical handle verification against the Codeforces public API.
- **Handle Ownership Proof:** Single active pending attempt per user requiring a `COMPILATION_ERROR` on a randomly selected problem (`secrets.choice`) within a 5-minute window.
- **Race-Condition Safety:** Handle binding runs inside `transaction.atomic()` with `IntegrityError` handling so two accounts cannot claim the same handle simultaneously.
- **Application Rate Limits (`django-ratelimit`):** Enforced on sensitive endpoints including `/handle/start/` and `/handle/verify/` (`10/m` per user, `block=True`).
- **External API Protection (`cf_api.py`):** Calls to Codeforces use public endpoints only (no credentials), enforce `MIN_GAP_SECONDS = 2.1`, a `30s` request timeout, a single backoff retry on `503`/limit exceeded, and a max of 5 handles per worker sync run. User-facing pages never call Codeforces directly.

## 5. Reverse Proxy & Security Headers (`deploy/nginx.conf`)
- `server_tokens off;` — hides Nginx version fingerprint.
- `X-Content-Type-Options: nosniff` — prevents MIME-type sniffing.
- `X-Frame-Options: DENY` — prevents clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin` — limits referrer leakage.
- `Content-Security-Policy` (external JS files like `verify-timer.js` are kept CSP-compliant):
  ```nginx
  default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self' [https://github.com](https://github.com);
