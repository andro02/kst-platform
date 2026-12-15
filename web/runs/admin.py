"""Django admin: browse stored datasets and runs at /admin/ (read-only)."""

from django.contrib import admin

from .models import Dataset, PipelineRun, StepRun


class ReadOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Dataset)
class DatasetAdmin(ReadOnly):
    list_display = ("name", "kind", "size", "source", "uploaded_at", "content_hash")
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
    list_display = ("created_at", "status", "failed_step")
    list_filter = ("status",)
    inlines = [StepRunInline]
