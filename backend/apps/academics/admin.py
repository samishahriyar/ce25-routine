from django.contrib import admin

from .models import Course, Section, Subsection


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "order")


@admin.register(Subsection)
class SubsectionAdmin(admin.ModelAdmin):
    list_display = ("label", "section", "number")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "course_type", "is_deleted", "version")
    list_filter = ("course_type", "is_deleted")
    search_fields = ("code", "title")

    def get_queryset(self, request):
        return Course.all_objects.all()
