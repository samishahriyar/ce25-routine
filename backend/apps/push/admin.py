from django.contrib import admin

from .models import PushDevice


@admin.register(PushDevice)
class PushDeviceAdmin(admin.ModelAdmin):
    list_display = ("section", "subsection", "active", "last_seen")
    list_filter = ("section", "subsection", "active")
    readonly_fields = ("token", "created_at", "last_seen")
