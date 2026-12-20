"""Linking a Codeforces handle to the logged-in user.

    GET  /handle/start/     step 1 (enter handle) or step 2 (pending attempt: instructions + timer)
    POST /handle/start/     action=start: check the handle, open an attempt | action=cancel
    POST /handle/verify/    look for the Compilation Error; on success mark the user verified
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_http_methods, require_POST
from django_ratelimit.decorators import ratelimit

from codeforces.models import CFProfile

from . import verification as v
from .models import HandleVerification

ERRORS = {  # lazy: translated per request, in the student's language
    "invalid": gettext_lazy("الـ handle لازم يكون من 3 لـ 24 حرف (حروف إنجليزي وأرقام و _ . -)."),
    "not_found": gettext_lazy("الـ handle ده مش موجود على Codeforces. اتأكد من الكتابة."),
    "codeforces_down": gettext_lazy("Codeforces مش بيرد دلوقتي. جرّب كمان دقيقة."),
}


def _safe_next(request) -> str | None:
    nxt = request.POST.get("next") or request.GET.get("next") or request.session.get("handle_next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()},
                                                require_https=request.is_secure()):
        return nxt
    return None


def _pending(user):
    attempt = HandleVerification.objects.filter(user=user, status=HandleVerification.Status.PENDING).first()
    if attempt and attempt.is_expired():
        attempt.status = HandleVerification.Status.EXPIRED
        attempt.save(update_fields=["status"])
        return None
    return attempt


@login_required
@ratelimit(key="user", rate="10/m", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def handle_start(request):
    user = request.user
    nxt = _safe_next(request)
    if nxt:
        request.session["handle_next"] = nxt

    if request.method == "POST":
        action = request.POST.get("action", "start")
        HandleVerification.objects.filter(user=user, status=HandleVerification.Status.PENDING).update(
            status=HandleVerification.Status.CANCELLED)
        if action == "cancel":
            return redirect("handle_start")

        try:
            handle = v.canonical_handle(request.POST.get("handle"))
        except v.HandleError as e:
            return render(request, "accounts/handle.html", {
                "step": 1, "error": ERRORS[str(e)], "typed": request.POST.get("handle", ""),
            }, status=400)
        if user.cf_verified and user.cf_handle.lower() == handle.lower():
            return render(request, "accounts/handle.html", {
                "step": 1, "typed": handle,
                "error": _("ده الـ handle المربوط بحسابك دلوقتي. اكتب handle تاني لو عايز تغيّره."),
            }, status=400)
        if v.handle_taken(handle, user):
            return render(request, "accounts/handle.html", {
                "step": 1, "typed": handle,
                "error": _("الـ handle ده مربوط بحساب تاني على درب. لو ده حسابك، كلّم فريق درب."),
            }, status=400)
        try:
            HandleVerification.objects.create(user=user, handle=handle, problem_key=v.pick_problem())
        except IntegrityError:  # two quick clicks: an attempt is already open
            pass
        return redirect("handle_start")

    attempt = _pending(user)
    if attempt is None:
        return render(request, "accounts/handle.html", {"step": 1})
    return render(request, "accounts/handle.html", {
        "step": 2,
        "attempt": attempt,
        "problem_name": v.VERIFY_PROBLEMS.get(attempt.problem_key, attempt.problem_key),
        "problem_url": v.problem_url(attempt.problem_key),
        "seconds_left": max(0, int((attempt.expires_at - timezone.now()).total_seconds())),
    })


@login_required
@ratelimit(key="user", rate="10/m", method="POST", block=True)
@require_POST
def handle_verify(request):
    user = request.user
    attempt = _pending(user)
    if attempt is None:
        messages.error(request, _("الوقت خلص. ابدأ من الأول وهنديك مسألة جديدة."))
        return redirect("handle_start")

    try:
        ok = v.found_compile_error(attempt.handle, attempt.problem_key, attempt.started_at)
    except v.HandleError as e:
        messages.error(request, ERRORS[str(e)])
        return redirect("handle_start")
    if not ok:
        messages.error(request, _("لسه ملقيناش الـ Compilation Error. اتأكد إنك بعته على نفس المسألة، واستنى ثواني وجرّب تاني."))
        return redirect("handle_start")

    try:
        with transaction.atomic():
            attempt.status = HandleVerification.Status.VERIFIED
            attempt.save(update_fields=["status"])
            user.cf_handle, user.cf_verified = attempt.handle, True
            user.save(update_fields=["cf_handle", "cf_verified"])
            # One Codeforces handle = one Darb account. Drop group rows that no longer match:
            # another account's old row with this handle, and this account's rows with an older handle.
            from groups.models import GroupMember  # local import: accounts must not depend on groups at load time
            GroupMember.objects.filter(handle__iexact=attempt.handle).exclude(user=user).delete()
            # Changing your handle keeps your groups: the rows follow the new handle.
            GroupMember.objects.filter(user=user).exclude(handle__iexact=attempt.handle).update(handle=attempt.handle)
    except IntegrityError:  # someone else verified the same handle a moment ago
        messages.error(request, _("الـ handle ده مربوط بحساب تاني على درب. لو ده حسابك، كلّم فريق درب."))
        return redirect("handle_start")

    # Ask the worker to fetch fresh data now (a brand-new handle is picked up anyway).
    if "refresh_requested_at" in {f.name for f in CFProfile._meta.get_fields()}:
        CFProfile.objects.filter(handle__iexact=attempt.handle).update(refresh_requested_at=timezone.now())

    messages.success(request, _("تمام! الـ handle بقى مربوط بحسابك. بنجهز تحليلك دلوقتي."))
    nxt = _safe_next(request)
    request.session.pop("handle_next", None)
    return redirect(nxt or "me")
