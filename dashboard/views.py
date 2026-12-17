from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from analysis.service import get_student_analysis


@login_required
def me(request):
    """Student dashboard. Three states, all in one template:
    no verified handle -> "link your handle", not synced yet -> "preparing",
    otherwise -> weakest topics, problems and chart."""
    user = request.user
    if not (user.cf_verified and user.cf_handle):
        return render(request, "dashboard/me.html", {"needs_handle": True})

    analysis = get_student_analysis(user.cf_handle)  # None until the first sync creates the profile
    return render(request, "dashboard/me.html", {"needs_handle": False, "analysis": analysis})
