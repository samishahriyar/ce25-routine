from django.contrib import admin

from .models import ActivityLog, AppSettings, DailyTraffic, ResourceVersion, UniqueVisitor


@admin.register(AppSettings)
class AppSettingsAdmin(admin.ModelAdmin):
    list_display = ("id", "term_start_date", "updated_at", "updated_by")

    def has_add_permission(self, request):
        return not AppSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ResourceVersion)
class ResourceVersionAdmin(admin.ModelAdmin):
    list_display = ("name", "version", "updated_at")
    readonly_fields = ("name", "version", "updated_at")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "model_name", "summary", "reverted_at")
    list_filter = ("action", "model_name")
    search_fields = ("summary", "object_id")
    readonly_fields = ("created_at", "user", "action", "model_name", "object_id", "summary", "before", "after")


@admin.register(UniqueVisitor)
class UniqueVisitorAdmin(admin.ModelAdmin):
    list_display = ("device_hash", "visit_count", "first_seen", "last_seen")
    readonly_fields = ("device_hash", "visit_count", "first_seen", "last_seen")


@admin.register(DailyTraffic)
class DailyTrafficAdmin(admin.ModelAdmin):
    list_display = ("date", "hits")
    readonly_fields = ("date", "hits")
