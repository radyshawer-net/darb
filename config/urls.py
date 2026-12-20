"""
Route table. It matches the agreed table in the study (section "API shape and pages"):

  /                                    home                      anyone
  /accounts/login/ ...                 allauth                   anyone
  /i18n/setlang/   (POST)              django (language switch)  anyone
  /handle/start/   (GET form, POST)    accounts                  logged in
  /handle/verify/  (POST)              accounts                  logged in
  /me/                                 dashboard                 verified student
  /api/me/stats/ | recommendations/    dashboard (JSON)          verified student
  /api/me/refresh/ (POST)              dashboard (JSON)          verified student
  /groups/ (GET form, POST create)     groups                    coach
  /groups/<id>/                        groups                    that group's coach only (else 404)
  /api/groups/<id>/members/            groups (JSON)             that group's coach only (else 404)
  /groups/<id>/students/<handle>/      groups                    that group's coach only (else 404)
  /join/<invite_code>/ (GET, POST)     groups                    verified student
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from dashboard import views as dashboard_views
from dashboard import ai_views as dashboard_ai
from groups import views as group_views
from groups import manage_views as group_manage
from accounts import views as account_views


urlpatterns = [
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("me/", dashboard_views.me, name="me"),
    path("me/status/", dashboard_views.me_status, name="me_status"),
    path("hints/<str:key>/<int:level>/", dashboard_ai.ai_hint, name="ai_hint"),
    path("groups/<int:group_id>/plan/", dashboard_ai.ai_lesson_plan, name="ai_lesson_plan"),
    path("handle/start/", account_views.handle_start, name="handle_start"),
    path("handle/verify/", account_views.handle_verify, name="handle_verify"),
    path("groups/", group_views.groups_home, name="groups"),
    path("groups/<int:group_id>/", group_views.group_detail, name="group_detail"),
    path("groups/<int:group_id>/students/<str:handle>/", group_views.group_student, name="group_student"),
    path("groups/<int:group_id>/edit/", group_manage.group_edit, name="group_edit"),
    path("groups/<int:group_id>/delete/", group_manage.group_delete, name="group_delete"),
    path("groups/<int:group_id>/invite/reset/", group_manage.group_reset_invite, name="group_reset_invite"),
    path("groups/<int:group_id>/students/<str:handle>/remove/", group_manage.group_remove_member, name="group_remove_member"),
    path("groups/<int:group_id>/leave/", group_manage.group_leave, name="group_leave"),
    path("groups/<int:group_id>/join/toggle/", group_manage.group_toggle_join, name="group_toggle_join"),
    path("groups/<int:group_id>/students/<str:handle>/approve/", group_manage.group_approve_member, name="group_approve_member"),
    path("join/<str:code>/", group_views.join, name="join"),
    path("accounts/", include("allauth.urls")),  # login, logout, GitHub OAuth, email codes
    path("i18n/", include("django.conf.urls.i18n")),  # language switch (ع | EN)
    path(settings.ADMIN_URL, admin.site.urls),
]
