from django.contrib import admin

from .models import Group, GroupMember


class GroupMemberInline(admin.TabularInline):
    model = GroupMember
    extra = 0
    raw_id_fields = ("user",)


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ("name", "coach", "created_at")
    search_fields = ("name", "coach__email")
    raw_id_fields = ("coach",)
    readonly_fields = ("invite_code",)  # shown, never editable by hand
    inlines = [GroupMemberInline]
