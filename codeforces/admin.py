from django.contrib import admin

from .models import CFProfile, Problem, Submission


@admin.register(CFProfile)
class CFProfileAdmin(admin.ModelAdmin):
    list_display = ("handle", "rating", "max_rating", "last_synced_at", "refresh_requested_at")
    search_fields = ("handle",)
    readonly_fields = ("rating_history",)


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    list_display = ("problem_key", "name", "rating", "solved_count")
    search_fields = ("problem_key", "name")
    list_filter = ("rating",)
    show_full_result_count = False  # avoids a slow COUNT(*) on a big table


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("handle", "problem_key", "verdict", "created_at")
    search_fields = ("handle__handle", "problem_key")
    list_filter = ("verdict",)
    raw_id_fields = ("handle",)
    show_full_result_count = False
