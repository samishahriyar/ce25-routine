from django.contrib import admin

from .models import CT, Notice


@admin.register(CT)
class CTAdmin(admin.ModelAdmin):
    list_display = ("course", "date", "start_time", "status", "room", "is_deleted")
    list_filter = ("status", "sections", "is_deleted")
    filter_horizontal = ("sections",)

    def get_queryset(self, request):
        return CT.all_objects.all()


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "pinned", "created_at", "last_notified_at", "is_deleted")
    list_filter = ("pinned", "target_sections", "is_deleted")
    filter_horizontal = ("target_sections",)

    def get_queryset(self, request):
        return Notice.all_objects.all()
