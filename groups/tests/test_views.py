"""Groups: who can see what. Needs the database:

    docker compose -f deploy/docker-compose.yml exec web python manage.py test groups
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from groups.models import Group, GroupMember

User = get_user_model()


def make_user(email, role=Role.STUDENT, handle=""):
    return User.objects.create(
        email=email, role=role, cf_handle=handle, cf_verified=bool(handle),
    )


class GroupViewsTests(TestCase):
    def setUp(self):
        self.coach = make_user("coach@example.com", role=Role.COACH)
        self.other_coach = make_user("other@example.com", role=Role.COACH)
        self.student = make_user("student@example.com", handle="ramezkhaled77")
        self.no_handle = make_user("new@example.com")

    def test_student_cannot_open_groups_page(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("groups")).status_code, 403)

    def test_coach_creates_group(self):
        self.client.force_login(self.coach)
        response = self.client.post(reverse("groups"), {"name": "Level 1"})
        group = Group.objects.get(coach=self.coach)
        self.assertRedirects(response, reverse("group_detail", args=[group.pk]))
        self.assertEqual(group.name, "Level 1")

    def test_empty_name_is_refused(self):
        self.client.force_login(self.coach)
        self.client.post(reverse("groups"), {"name": "   "})
        self.assertFalse(Group.objects.exists())

    def test_other_coach_gets_404(self):
        group = Group.objects.create(coach=self.coach, name="Mine")
        self.client.force_login(self.other_coach)
        self.assertEqual(self.client.get(reverse("group_detail", args=[group.pk])).status_code, 404)

    def test_join_needs_verified_handle(self):
        group = Group.objects.create(coach=self.coach, name="G")
        self.client.force_login(self.no_handle)
        url = reverse("join", args=[group.invite_code])
        self.assertContains(self.client.get(url), "/handle/start/")
        self.client.post(url)
        self.assertFalse(GroupMember.objects.exists())

    def test_verified_student_joins_once(self):
        group = Group.objects.create(coach=self.coach, name="G")
        self.client.force_login(self.student)
        url = reverse("join", args=[group.invite_code])
        self.assertRedirects(self.client.post(url), reverse("me"), fetch_redirect_response=False)
        self.client.post(url)
        member = GroupMember.objects.get(group=group)
        self.assertEqual(member.handle, "ramezkhaled77")
        self.assertEqual(GroupMember.objects.count(), 1)

    def test_bad_invite_code_is_404(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("join", args=["nope"])).status_code, 404)

    def test_coach_sees_member_and_student_page(self):
        group = Group.objects.create(coach=self.coach, name="G")
        GroupMember.objects.create(group=group, user=self.student, handle="ramezkhaled77")
        self.client.force_login(self.coach)
        self.assertContains(self.client.get(reverse("group_detail", args=[group.pk])), "ramezkhaled77")
        url = reverse("group_student", args=[group.pk, "ramezkhaled77"])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_other_coach_cannot_see_student_page(self):
        group = Group.objects.create(coach=self.coach, name="G")
        GroupMember.objects.create(group=group, user=self.student, handle="ramezkhaled77")
        self.client.force_login(self.other_coach)
        url = reverse("group_student", args=[group.pk, "ramezkhaled77"])
        self.assertEqual(self.client.get(url).status_code, 404)


    def test_coach_cannot_join_own_group(self):
        self.coach.cf_handle, self.coach.cf_verified = "coachhandle", True
        self.coach.save()
        group = Group.objects.create(coach=self.coach, name="G")
        self.client.force_login(self.coach)
        url = reverse("join", args=[group.invite_code])
        self.assertContains(self.client.get(url), reverse("group_detail", args=[group.pk]))
        self.client.post(url)
        self.assertFalse(GroupMember.objects.exists())
