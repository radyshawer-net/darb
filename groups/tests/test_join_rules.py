# Joining rules: closed groups, member limit, coach approval.
#   docker compose -f deploy/docker-compose.yml exec web python manage.py test groups
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from groups.models import Group, GroupMember
from groups.tests.test_views import make_user

APPROVED, PENDING = GroupMember.Status.APPROVED, GroupMember.Status.PENDING


class JoinRulesTests(TestCase):
    def setUp(self):
        self.coach = make_user("coach@example.com", role=Role.COACH)
        self.other_coach = make_user("other@example.com", role=Role.COACH)
        self.student = make_user("student@example.com", handle="ramezkhaled77")
        self.second = make_user("second@example.com", handle="tourist")
        self.group = Group.objects.create(coach=self.coach, name="G")

    def join(self, user):
        self.client.force_login(user)
        return self.client.post(reverse("join", args=[self.group.invite_code]))

    def url(self, name, *args):
        return reverse(name, args=[self.group.pk, *args])

    def test_closed_group_refuses_new_students(self):
        self.group.accepting_members = False
        self.group.save()
        self.join(self.student)
        self.assertFalse(GroupMember.objects.exists())

    def test_full_group_refuses_new_students(self):
        self.group.max_members = 1
        self.group.save()
        self.join(self.second)
        self.join(self.student)
        self.assertEqual(GroupMember.objects.count(), 1)

    def test_approval_keeps_request_hidden_until_approved(self):
        self.group.require_approval = True
        self.group.save()
        self.join(self.student)
        self.assertEqual(GroupMember.objects.get().status, PENDING)
        self.client.force_login(self.coach)
        response = self.client.get(self.url("group_detail"))
        self.assertEqual(response.context["rows"], [])
        self.assertEqual(len(response.context["pending"]), 1)
        self.assertEqual(self.client.get(self.url("group_student", "ramezkhaled77")).status_code, 404)

    def test_coach_approves_request(self):
        GroupMember.objects.create(group=self.group, user=self.student, handle="ramezkhaled77", status=PENDING)
        self.client.force_login(self.coach)
        self.client.post(self.url("group_approve_member", "ramezkhaled77"))
        self.assertEqual(GroupMember.objects.get().status, APPROVED)
        self.assertEqual(self.client.get(self.url("group_student", "ramezkhaled77")).status_code, 200)

    def test_approve_respects_member_limit(self):
        self.group.max_members = 1
        self.group.save()
        GroupMember.objects.create(group=self.group, user=self.second, handle="tourist")
        GroupMember.objects.create(group=self.group, user=self.student, handle="ramezkhaled77", status=PENDING)
        self.client.force_login(self.coach)
        self.client.post(self.url("group_approve_member", "ramezkhaled77"))
        self.assertEqual(GroupMember.objects.get(user=self.student).status, PENDING)

    def test_other_coach_cannot_approve_or_toggle(self):
        GroupMember.objects.create(group=self.group, user=self.student, handle="ramezkhaled77", status=PENDING)
        self.client.force_login(self.other_coach)
        self.assertEqual(self.client.post(self.url("group_approve_member", "ramezkhaled77")).status_code, 404)
        self.assertEqual(self.client.post(self.url("group_toggle_join")).status_code, 404)
        self.assertEqual(GroupMember.objects.get().status, PENDING)
        self.group.refresh_from_db()
        self.assertTrue(self.group.accepting_members)

    def test_toggle_join_is_post_only(self):
        self.client.force_login(self.coach)
        self.assertEqual(self.client.get(self.url("group_toggle_join")).status_code, 405)
        self.client.post(self.url("group_toggle_join"))
        self.group.refresh_from_db()
        self.assertFalse(self.group.accepting_members)
        self.client.post(self.url("group_toggle_join"))
        self.group.refresh_from_db()
        self.assertTrue(self.group.accepting_members)

    def test_settings_save_limit_and_flags(self):
        self.client.force_login(self.coach)
        self.client.post(self.url("group_edit"), {
            "name": "G2", "max_members": "30", "accepting_members": "on", "require_approval": "on",
        })
        self.group.refresh_from_db()
        self.assertEqual((self.group.name, self.group.max_members), ("G2", 30))
        self.assertTrue(self.group.accepting_members and self.group.require_approval)

    def test_settings_refuse_bad_limit(self):
        self.client.force_login(self.coach)
        for bad in ["0", "501", "abc", "-3"]:
            response = self.client.post(self.url("group_edit"), {"name": "G", "max_members": bad})
            self.assertEqual(response.status_code, 400, bad)
        self.group.refresh_from_db()
        self.assertIsNone(self.group.max_members)

    def test_groups_list_counts_approved_only(self):
        GroupMember.objects.create(group=self.group, user=self.student, handle="ramezkhaled77", status=PENDING)
        self.client.force_login(self.coach)
        group = self.client.get(reverse("groups")).context["groups"][0]
        self.assertEqual((group.n_members, group.n_pending), (0, 1))
