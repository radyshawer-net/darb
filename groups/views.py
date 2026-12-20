"""Coach groups: create a group, share its invite link, follow its students.

    /groups/                              coach: list + create         (students get 403)
    /groups/<id>/                         that group's coach only      (anyone else gets 404)
    /groups/<id>/students/<handle>/       that group's coach only      (reuses the student dashboard)
    /join/<invite_code>/                  verified student: confirm + join
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from collections import Counter
from datetime import timedelta
from statistics import median

from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit

from accounts.models import Role
from analysis.service import get_student_analysis
from codeforces.models import Submission

from .models import Group, GroupMember

MAX_GROUPS_PER_COACH = 20
MAX_NAME_LENGTH = 100
MAX_MEMBERS_LIMIT = 500
ACTIVE_DAYS = 7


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

    approved = Q(memberships__status=GroupMember.Status.APPROVED)
    pending = Q(memberships__status=GroupMember.Status.PENDING)
    groups = mine.annotate(n_members=Count("memberships", filter=approved),
                           n_pending=Count("memberships", filter=pending)).order_by("-created_at")
    return render(request, "groups/index.html", {"groups": groups})


def summarize_group(rows: list[dict], top_tags: int = 4) -> dict:
    """Pure function (easy to test): turns per-student rows into the coach overview.

    rows: [{"analysis": StudentAnalysis|None, "solved_week": int, "last_active": datetime|None}, ...]
    """
    total = len(rows)
    ready = [r["analysis"] for r in rows if r["analysis"] and not r["analysis"].syncing]
    counts = Counter(w.tag for a in ready for w in a.weakest)
    common = [
        {"tag": tag, "count": n, "pct": round(100 * n / total) if total else 0}
        for tag, n in counts.most_common(top_tags)
    ]
    for c in common:
        c["x_end"] = 100 - c["pct"]  # bar start when drawn from the right (RTL)

    suggestion = None
    if common:
        lo = max(800, (int(median(a.rating for a in ready)) // 100) * 100)
        suggestion = {"tag": common[0]["tag"], "count": common[0]["count"], "lo": lo, "hi": lo + 200}

    week_ago = timezone.now() - timedelta(days=ACTIVE_DAYS)
    return {
        "total": total,
        "common": common,
        "suggestion": suggestion,
        "solved_week": sum(r["solved_week"] for r in rows),
        "active_week": sum(1 for r in rows if r["last_active"] and r["last_active"] >= week_ago),
    }


@login_required
def group_detail(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    # Pending requests are never part of the group data (table, overview, student pages).
    members = list(group.memberships.filter(status=GroupMember.Status.APPROVED).order_by("handle"))
    handles = [m.handle for m in members]
    week_ago = timezone.now() - timedelta(days=ACTIVE_DAYS)

    last_active = dict(
        Submission.objects.filter(handle__in=handles)
        .values_list("handle")
        .annotate(last=Max("created_at"))
    )
    solved_week = dict(
        Submission.objects.filter(handle__in=handles, verdict="OK", created_at__gte=week_ago)
        .values_list("handle")
        .annotate(n=Count("problem_key", distinct=True))
    )
    rows = []
    for m in members:
        last = last_active.get(m.handle)
        rows.append({
            "member": m,
            "analysis": get_student_analysis(m.handle),
            "last_active": last,
            "inactive": last is None or last < week_ago,
            "solved_week": solved_week.get(m.handle, 0),
        })
    # Least active first: the coach sees who needs a nudge at the top.
    oldest = timezone.now() - timedelta(days=36500)
    rows.sort(key=lambda r: r["last_active"] or oldest)

    invite_url = request.build_absolute_uri(reverse("join", args=[group.invite_code]))
    return render(request, "groups/detail.html", {
        "group": group, "rows": rows, "invite_url": invite_url, "summary": summarize_group(rows),
        "max_length": MAX_NAME_LENGTH, "max_limit": MAX_MEMBERS_LIMIT,
        "ai_enabled": bool(settings.AI_API_KEY),
        "pending": list(group.memberships.filter(status=GroupMember.Status.PENDING).order_by("joined_at")),
    })


@login_required
def group_student(request, group_id: int, handle: str):
    group = _own_group_or_404(request, group_id)
    member = get_object_or_404(GroupMember, group=group, handle__iexact=handle,
                               status=GroupMember.Status.APPROVED)
    return render(request, "dashboard/me.html", {
        "needs_handle": False,
        "analysis": get_student_analysis(member.handle),
        "coach_view": True,
        "group": group,
    })


def group_is_full(group) -> bool:
    if group.max_members is None:
        return False
    return group.memberships.filter(status=GroupMember.Status.APPROVED).count() >= group.max_members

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

    member = GroupMember.objects.filter(group=group, user=user).first()
    if member is not None:
        state = "pending" if member.status == GroupMember.Status.PENDING else "already"
        return render(request, "groups/join.html", {"group": group, state: True})

    if not group.accepting_members:
        return render(request, "groups/join.html", {"group": group, "closed": True})
    if group_is_full(group):
        return render(request, "groups/join.html", {"group": group, "full": True})

    if request.method == "POST":
        status = GroupMember.Status.PENDING if group.require_approval else GroupMember.Status.APPROVED
        try:
            GroupMember.objects.create(group=group, user=user, handle=user.cf_handle, status=status)
        except IntegrityError:  # double click: the unique constraint already has the row
            pass
        if status == GroupMember.Status.PENDING:
            messages.info(request, _("طلبك اتبعت. هتنضم لما مدرب المجموعة يوافق."))
        else:
            messages.success(request, _("انضميت لمجموعة %(name)s.") % {"name": group.name})
        return redirect("me")

    return render(request, "groups/join.html", {"group": group})
