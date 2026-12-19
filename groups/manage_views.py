# Coach manages a group (settings, delete, new invite link, open/close joining, approve or remove
# a student) and a student leaves. Every change is POST + CSRF; GET only shows a form or a
# confirmation page (no JavaScript, CSP-safe). Another coach's group, or a group you are not in, is a 404.
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST
from django_ratelimit.decorators import ratelimit

from .models import GroupMember, generate_invite_code
from .views import MAX_MEMBERS_LIMIT, MAX_NAME_LENGTH, _own_group_or_404, group_is_full


def _confirm(request, *, title, body, button, back, danger=True):
    return render(request, "groups/confirm.html", {
        "title": title, "body": body, "button": button, "back": back, "danger": danger,
    })


def _member_or_404(group, handle, status=None):
    members = GroupMember.objects.filter(group=group, handle__iexact=handle)
    if status:
        members = members.filter(status=status)
    member = members.first()
    if member is None:
        raise Http404
    return member


@login_required
@ratelimit(key="user", rate="30/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def group_edit(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    error = None
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        raw_max = (request.POST.get("max_members") or "").strip()
        max_members = None
        if raw_max:
            max_members = int(raw_max) if raw_max.isdigit() else -1
        if not name or len(name) > MAX_NAME_LENGTH:
            error = _("اكتب اسم للمجموعة (لحد 100 حرف).")
        elif max_members is not None and not 1 <= max_members <= MAX_MEMBERS_LIMIT:
            error = _("أقصى عدد طلبة لازم يكون رقم من 1 لـ 500، أو سيبه فاضي.")
        else:
            group.name = name
            group.max_members = max_members
            group.accepting_members = request.POST.get("accepting_members") == "on"
            group.require_approval = request.POST.get("require_approval") == "on"
            group.save(update_fields=["name", "max_members", "accepting_members", "require_approval"])
            messages.success(request, _("إعدادات المجموعة اتحفظت."))
            return redirect("group_detail", group_id=group.pk)
    return render(request, "groups/edit.html", {
        "group": group, "error": error, "max_length": MAX_NAME_LENGTH, "max_limit": MAX_MEMBERS_LIMIT,
    }, status=400 if error else 200)


@login_required
@ratelimit(key="user", rate="30/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def group_delete(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    if request.method == "POST":
        name = group.name
        group.delete()  # memberships go with it; student accounts and Codeforces data stay
        messages.success(request, _("المجموعة %(name)s اتحذفت.") % {"name": name})
        return redirect("groups")
    return _confirm(
        request,
        title=_("تحذف المجموعة %(name)s؟") % {"name": group.name},
        body=_("هيتشال %(n)s طالب من المجموعة، ولينك الدعوة هيبطّل. حسابات الطلبة وتحليلهم مش هيتأثروا. مينفعش ترجع في الخطوة دي.")
        % {"n": group.memberships.filter(status=GroupMember.Status.APPROVED).count()},
        button=_("احذف المجموعة"),
        back=reverse("group_detail", args=[group.pk]),
    )


@login_required
@ratelimit(key="user", rate="30/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def group_reset_invite(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    if request.method == "POST":
        group.invite_code = generate_invite_code()
        group.save(update_fields=["invite_code"])
        messages.success(request, _("لينك دعوة جديد اتعمل. اللينك القديم مبقاش شغال."))
        return redirect("group_detail", group_id=group.pk)
    return _confirm(
        request,
        title=_("تعمل لينك دعوة جديد؟"),
        body=_("اللينك القديم هيبطّل فورًا، والطلبة اللي في المجموعة هيفضلوا فيها. ابعت اللينك الجديد للي عايزهم بس."),
        button=_("اعمل لينك جديد"),
        back=reverse("group_detail", args=[group.pk]),
        danger=False,
    )


@login_required
@ratelimit(key="user", rate="60/h", method="POST", block=True)
@require_POST
def group_toggle_join(request, group_id: int):
    group = _own_group_or_404(request, group_id)
    group.accepting_members = not group.accepting_members
    group.save(update_fields=["accepting_members"])
    if group.accepting_members:
        messages.success(request, _("الانضمام اتفتح. لينك الدعوة شغال تاني."))
    else:
        messages.success(request, _("الانضمام اتقفل. لينك الدعوة مش هيقبل طلبة جداد."))
    return redirect("group_detail", group_id=group.pk)


@login_required
@ratelimit(key="user", rate="120/h", method="POST", block=True)
@require_POST
def group_approve_member(request, group_id: int, handle: str):
    group = _own_group_or_404(request, group_id)
    member = _member_or_404(group, handle, status=GroupMember.Status.PENDING)
    if group_is_full(group):
        messages.error(request, _("المجموعة كاملة. زوّد أقصى عدد طلبة من الإعدادات الأول."))
    else:
        member.status = GroupMember.Status.APPROVED
        member.status = GroupMember.Status.APPROVED
        member.save(update_fields=["status"])
        messages.success(request, _("%(handle)s انضم للمجموعة.") % {"handle": member.handle})
    return redirect("group_detail", group_id=group.pk)


@login_required
@ratelimit(key="user", rate="60/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def group_remove_member(request, group_id: int, handle: str):
    group = _own_group_or_404(request, group_id)
    member = _member_or_404(group, handle)
    if request.method == "POST":
        member.delete()
        messages.success(request, _("%(handle)s اتشال من المجموعة.") % {"handle": member.handle})
        return redirect("group_detail", group_id=group.pk)
    return _confirm(
        request,
        title=_("تشيل %(handle)s من المجموعة؟") % {"handle": member.handle},
        body=_("مش هيظهر في المجموعة تاني، وحسابه وتحليله مش هيتأثروا. ولو معاه لينك الدعوة يقدر ينضم تاني، فلو عايز تمنعه اعمل لينك دعوة جديد."),
        button=_("شيل الطالب"),
        back=reverse("group_detail", args=[group.pk]),
    )


@login_required
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def group_leave(request, group_id: int):
    member = get_object_or_404(GroupMember, group_id=group_id, user=request.user)
    group = member.group
    if request.method == "POST":
        member.delete()
        messages.success(request, _("خرجت من مجموعة %(name)s.") % {"name": group.name})
        return redirect("me")
    return _confirm(
        request,
        title=_("تخرج من مجموعة %(name)s؟") % {"name": group.name},
        body=_("المدرب مش هيشوف مستواك ولا محاولاتك تاني. تقدر ترجع تاني بلينك الدعوة."),
        button=_("اخرج من المجموعة"),
        back=reverse("me"),
    )
