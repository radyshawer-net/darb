"""AI buttons: a hint for a suggested problem (student) and a lesson plan (coach).
POST + CSRF. With JavaScript (static/js/ai.js) the answer comes back as JSON; without it, as a toast."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from analysis import ai
from analysis.service import get_student_analysis
from codeforces.models import Problem
from groups.models import GroupMember
from groups.views import _own_group_or_404, summarize_group


def _reply(request, *, back: str, text: str = "", error: str = "", status: int = 503):
    if "application/json" in request.headers.get("Accept", ""):
        if error:
            return JsonResponse({"error": error}, status=status)
        return JsonResponse({"text": text})
    (messages.error if error else messages.info)(request, error or text)
    return redirect(back)


def _busy():
    return _("مش قادرين نجيب ده دلوقتي، جرّب كمان شوية.")


@login_required
@require_POST
@ratelimit(key="user", rate="30/h", method="POST", block=False)
def ai_hint(request, key: str, level: int):
    if not ai.enabled() or level not in (1, 2, 3):
        raise Http404
    user = request.user
    if not (user.cf_verified and user.cf_handle):
        raise Http404
    analysis = get_student_analysis(user.cf_handle)
    # Only problems Darb suggested to this student: nothing typed by the user reaches the AI.
    if not analysis or key not in {r.key for r in analysis.recommendations}:
        raise Http404
    problem = Problem.objects.filter(problem_key=key).first()
    if problem is None:
        raise Http404
    back = reverse("me")
    if getattr(request, "limited", False):
        return _reply(request, back=back, error=_("طلبات كتير. جرّب كمان شوية."), status=429)
    try:
        text = ai.problem_hint(problem, level, get_language())
    except ai.AIUnavailable:
        return _reply(request, back=back, error=_busy())
    return _reply(request, back=back, text=text)


@login_required
@require_POST
@ratelimit(key="user", rate="20/h", method="POST", block=False)
def ai_lesson_plan(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    if not ai.enabled():
        raise Http404
    back = reverse("group_detail", args=[group.pk])
    if getattr(request, "limited", False):
        return _reply(request, back=back, error=_("طلبات كتير. جرّب كمان شوية."), status=429)
    members = group.memberships.filter(status=GroupMember.Status.APPROVED)
    analyses = [get_student_analysis(m.handle) for m in members]
    summary = summarize_group([{"analysis": a, "solved_week": 0, "last_active": None} for a in analyses])
    suggestion = summary["suggestion"]
    if not suggestion:
        return _reply(request, back=back, error=_("لسه مفيش بيانات كفاية لاقتراح"), status=409)
    ratings = sorted(a.rating for a in analyses if a and not a.syncing)
    problems = list(
        Problem.objects.filter(tags__contains=[suggestion["tag"]],
                               rating__gte=suggestion["lo"], rating__lte=suggestion["hi"])
        .order_by("-solved_count")[:8]
    )
    try:
        text = ai.lesson_plan(tag=suggestion["tag"], lo=suggestion["lo"], hi=suggestion["hi"],
                              count=suggestion["count"], total=summary["total"], ratings=ratings,
                              problems=problems, lang=get_language())
    except ai.AIUnavailable:
        return _reply(request, back=back, error=_busy())
    return _reply(request, back=back, text=text)
