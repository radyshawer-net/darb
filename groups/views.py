"""Coach groups: create a group, share its invite link, follow its students.

    /groups/                              coach: list + create         (students get 403)
    /groups/<id>/                         that group's coach only      (anyone else gets 404)
    /groups/<id>/students/<handle>/       that group's coach only      (reuses the student dashboard)
    /join/<invite_code>/                  verified student: confirm + join
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count, Max
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit

from accounts.models import Role
from analysis.service import get_student_analysis
from codeforces.models import Submission

from .models import Group, GroupMember

MAX_GROUPS_PER_COACH = 20
MAX_NAME_LENGTH = 100


def _is_coach(user) -> bool:
    return getattr(user, "role", None) == Role.COACH


def _own_group_or_404(request, group_id: int) -> Group:
    # Filtering by coach means another coach's group looks exactly like a missing one (404, not 403).
    return get_object_or_404(Group, pk=group_id, coach=request.user)


@login_required
@ratelimit(key="user", rate="30/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def groups_home(request):
    if not _is_coach(request.user):
        return render(request, "groups/index.html", {"not_coach": True}, status=403)

    mine = Group.objects.filter(coach=request.user)
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        if not name or len(name) > MAX_NAME_LENGTH:
            messages.error(request, _("اكتب اسم للمجموعة (لحد 100 حرف)."))
        elif mine.count() >= MAX_GROUPS_PER_COACH:
            messages.error(request, _("وصلت للحد الأقصى من المجموعات."))
        else:
            group = Group.objects.create(coach=request.user, name=name)
            messages.success(request, _("المجموعة اتعملت. ابعت لينك الدعوة للطلبة."))
            return redirect("group_detail", group_id=group.pk)
        return redirect("groups")

    groups = mine.annotate(n_members=Count("memberships")).order_by("-created_at")
    return render(request, "groups/index.html", {"groups": groups})


@login_required
def group_detail(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    members = list(group.memberships.order_by("handle"))
    handles = [m.handle for m in members]
    last_active = dict(
        Submission.objects.filter(handle__in=handles)
        .values_list("handle")
        .annotate(last=Max("created_at"))
    )
    rows = [
        {"member": m, "analysis": get_student_analysis(m.handle), "last_active": last_active.get(m.handle)}
        for m in members
    ]
    invite_url = request.build_absolute_uri(reverse("join", args=[group.invite_code]))
    return render(request, "groups/detail.html", {"group": group, "rows": rows, "invite_url": invite_url})


@login_required
def group_student(request, group_id: int, handle: str):
    group = _own_group_or_404(request, group_id)
    member = get_object_or_404(GroupMember, group=group, handle__iexact=handle)
    return render(request, "dashboard/me.html", {
        "needs_handle": False,
        "analysis": get_student_analysis(member.handle),
        "coach_view": True,
        "group": group,
    })


@login_required
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def join(request, code: str):
    group = Group.objects.filter(invite_code=code).first()
    if group is None:
        raise Http404

    user = request.user
    if group.coach_id == user.pk:
        # A coach following their own group should not appear in it as a student.
        return render(request, "groups/join.html", {"group": group, "own_group": True})

    if not (user.cf_verified and user.cf_handle):
        return render(request, "groups/join.html", {"group": group, "needs_handle": True})

    already = GroupMember.objects.filter(group=group, user=user).exists()
    if request.method == "POST" and not already:
        try:
            GroupMember.objects.create(group=group, user=user, handle=user.cf_handle)
        except IntegrityError:  # double click: the unique constraint already has the row
            pass
        messages.success(request, _("انضميت لمجموعة %(name)s.") % {"name": group.name})
        return redirect("me")

    return render(request, "groups/join.html", {"group": group, "already": already})
