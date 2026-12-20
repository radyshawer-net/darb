from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from analysis.service import get_student_analysis
from codeforces.models import CFProfile
from groups.models import GroupMember


@login_required
def me(request):
    """Student dashboard. Three states, all in one template:
    no verified handle -> "link your handle", not synced yet -> "preparing",
    otherwise -> weakest topics, problems and chart."""
    user = request.user
    if not (user.cf_verified and user.cf_handle):
        return render(request, "dashboard/me.html", {"needs_handle": True})

    analysis = get_student_analysis(user.cf_handle)  # None until the first sync creates the profile
    memberships = GroupMember.objects.filter(user=user).select_related("group").order_by("group__name")
    return render(request, "dashboard/me.html", {
        "needs_handle": False, "analysis": analysis, "memberships": list(memberships),
        "ai_enabled": bool(settings.AI_API_KEY),
    })


@login_required
@never_cache
def me_status(request):
    """JSON for the live 'Analysing' page (static/js/first-sync.js).
    queued = the worker has not started this handle, fetching = it is syncing, ready = open the dashboard."""
    user = request.user
    if not (user.cf_verified and user.cf_handle):
        return JsonResponse({"state": "no_handle"})
    profile = CFProfile.objects.filter(handle__iexact=user.cf_handle).first()
    if profile is None:
        state = "queued"
    elif profile.is_syncing:
        state = "fetching"
    else:
        state = "ready"
    return JsonResponse({"state": state})
