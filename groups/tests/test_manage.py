# Group management: rename, delete, new invite link, remove a student, leave.
#   docker compose -f deploy/docker-compose.yml exec web python manage.py test groups
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from groups.models import Group, GroupMember
from groups.tests.test_views import make_user


class GroupManageTests(TestCase):
    def setUp(self):
        self.coach = make_user("coach@example.com", role=Role.COACH)
        self.other_coach = make_user("other@example.com", role=Role.COACH)
        self.student = make_user("student@example.com", handle="ramezkhaled77")
        self.group = Group.objects.create(coach=self.coach, name="Level 1")
        GroupMember.objects.create(group=self.group, user=self.student, handle="ramezkhaled77")

    def url(self, name, *args):
        return reverse(name, args=[self.group.pk, *args])

    def test_coach_renames_group(self):
        self.client.force_login(self.coach)
        response = self.client.post(self.url("group_edit"), {"name": "Level 2"})
        self.assertRedirects(response, self.url("group_detail"), fetch_redirect_response=False)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Level 2")

    def test_rename_refuses_empty_name(self):
        self.client.force_login(self.coach)
        response = self.client.post(self.url("group_edit"), {"name": "   "})
        self.assertEqual(response.status_code, 400)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Level 1")

    def test_get_only_shows_a_confirmation(self):
        self.client.force_login(self.coach)
        for name, args in [("group_delete", ()), ("group_reset_invite", ()),
                           ("group_remove_member", ("ramezkhaled77",))]:
            self.assertEqual(self.client.get(self.url(name, *args)).status_code, 200)
        self.assertTrue(Group.objects.filter(pk=self.group.pk).exists())
        self.assertEqual(GroupMember.objects.count(), 1)

    def test_coach_deletes_group_but_not_the_students(self):
        self.client.force_login(self.coach)
        response = self.client.post(self.url("group_delete"))
        self.assertRedirects(response, reverse("groups"), fetch_redirect_response=False)
        self.assertFalse(Group.objects.exists())
        self.assertFalse(GroupMember.objects.exists())
        self.student.refresh_from_db()
        self.assertTrue(self.student.cf_verified)

    def test_new_invite_link_kills_the_old_one(self):
        old = self.group.invite_code
        self.client.force_login(self.coach)
        self.client.post(self.url("group_reset_invite"))
        self.group.refresh_from_db()
        self.assertNotEqual(self.group.invite_code, old)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("join", args=[old])).status_code, 404)

    def test_coach_removes_student(self):
        self.client.force_login(self.coach)
        self.client.post(self.url("group_remove_member", "RAMEZKHALED77"))
        self.assertFalse(GroupMember.objects.exists())

    def test_other_coach_gets_404_everywhere(self):
        self.client.force_login(self.other_coach)
        for name, args in [("group_edit", ()), ("group_delete", ()), ("group_reset_invite", ()),
                           ("group_remove_member", ("ramezkhaled77",))]:
            response = self.client.post(self.url(name, *args), {"name": "hacked"})
            self.assertEqual(response.status_code, 404)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Level 1")
        self.assertEqual(GroupMember.objects.count(), 1)

    def test_student_cannot_manage_group(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.url("group_delete")).status_code, 404)
        self.assertTrue(Group.objects.exists())

    def test_student_leaves_group(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url("group_leave"))
        self.assertRedirects(response, reverse("me"), fetch_redirect_response=False)
        self.assertFalse(GroupMember.objects.exists())

    def test_non_member_cannot_leave(self):
        outsider = make_user("out@example.com", handle="tourist")
        self.client.force_login(outsider)
        self.assertEqual(self.client.post(self.url("group_leave")).status_code, 404)
        self.assertEqual(GroupMember.objects.count(), 1)
