from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .forms import StaffUserChangeForm, StaffUserCreationForm
from .models import HandleVerification, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """This is where the platform admin gives someone the 'coach' role:
    open Users, change the Role column, press Save. No code needed."""

    form = StaffUserChangeForm
    add_form = StaffUserCreationForm
    ordering = ("email",)
    list_display = ("email", "role", "cf_handle", "cf_verified", "is_staff", "is_active")
    list_editable = ("role",)
    list_filter = ("role", "cf_verified", "is_staff", "is_active")
    search_fields = ("email", "cf_handle")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Darb", {"fields": ("role", "cf_handle", "cf_verified")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )


@admin.register(HandleVerification)
class HandleVerificationAdmin(admin.ModelAdmin):
    list_display = ("user", "handle", "problem_key", "status", "started_at")
    list_filter = ("status",)
    search_fields = ("handle", "user__email")
    raw_id_fields = ("user",)
