from django.contrib import admin

from .models import RoutineChange, RoutineSlot


@admin.register(RoutineSlot)
class RoutineSlotAdmin(admin.ModelAdmin):
    list_display = ("section", "weekday", "start_period", "span", "course", "label", "audience", "room", "is_deleted")
    list_filter = ("section", "weekday", "audience", "is_deleted")

    def get_queryset(self, request):
        return RoutineSlot.all_objects.all()


@admin.register(RoutineChange)
class RoutineChangeAdmin(admin.ModelAdmin):
    list_display = ("date", "section", "kind", "course", "start_period", "is_holiday_cancel", "is_deleted")
    list_filter = ("section", "kind", "is_holiday_cancel", "is_deleted")

    def get_queryset(self, request):
        return RoutineChange.all_objects.all()
