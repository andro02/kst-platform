"""Django admin: browse stored datasets and runs at /admin/ (read-only)."""

from django.contrib import admin

from .models import ApiToken, Dataset, PipelineRun, SavedPipeline, StepRun


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Dataset)
class DatasetAdmin(ReadOnly):
    exclude = ("content", "respondent_labels")        # students' names are for the owner only
    list_display = ("name", "owner", "kind", "size", "source", "uploaded_at", "content_hash")
    list_filter = ("kind", "source")
    exclude = ("content",)


class StepRunInline(admin.TabularInline):
    model = StepRun
    fields = ("position", "step_id", "analysis_id", "package", "params", "input_hashes")
    readonly_fields = fields
    extra = 0
    can_delete = False


@admin.register(PipelineRun)
class PipelineRunAdmin(ReadOnly):
    list_display = ("created_at", "owner", "status", "failed_step")
    list_filter = ("status",)
    inlines = [StepRunInline]


@admin.register(SavedPipeline)
class SavedPipelineAdmin(ReadOnly):
    list_display = ("name", "owner", "updated_at")


@admin.register(ApiToken)
class ApiTokenAdmin(ReadOnly):
    list_display = ("user", "created_at")
    exclude = ("key",)
