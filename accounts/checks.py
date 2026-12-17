"""
Extra checks that run with `python manage.py check --deploy`.

They catch mistakes that Django itself cannot know about, and that are easy for a beginner to make
on the first deployment (everything "works", but nobody can log in).
"""
from django.conf import settings
from django.core.checks import Tags, Warning, register

# Backends that never deliver an email to a real inbox.
NOT_REAL_EMAIL_BACKENDS = ("console.EmailBackend", "locmem.EmailBackend", "dummy.EmailBackend", "filebased.EmailBackend")


@register(Tags.security, deploy=True)
def a_login_method_must_actually_work(app_configs, **kwargs):
    """Students log in with GitHub or with a one-time code sent by email. If email only goes to
    the server's terminal and GitHub is not configured either, nobody can log in."""
    email_works = not settings.EMAIL_BACKEND.endswith(NOT_REAL_EMAIL_BACKENDS)
    github_works = bool(settings.SOCIALACCOUNT_PROVIDERS.get("github", {}).get("APPS"))
    if email_works or github_works:
        return []
    return [
        Warning(
            "Nobody will be able to log in: login codes are not emailed "
            f"(EMAIL_BACKEND is {settings.EMAIL_BACKEND!r}) and GitHub login is not configured.",
            hint="Set EMAIL_HOST / EMAIL_HOST_USER / EMAIL_HOST_PASSWORD, or GITHUB_CLIENT_ID / GITHUB_SECRET, "
            "in the server's .env (see .env.example).",
            id="darb.W001",
        )
    ]
