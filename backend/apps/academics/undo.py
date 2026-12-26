from apps.core.undo import register_undo_handler
from apps.core.utils import bump_resource_version

from .models import Course


def _bump_course_dependents():
    bump_resource_version("courses", "routine_regular", "routine_changes", "cts")


def _undo_course(entry, user):
    obj = Course.all_objects.get(pk=int(entry.object_id))
    if entry.action == "create":
        obj.soft_delete(user)
        _bump_course_dependents()
        return f"Removed course {obj.code}."
    if entry.action == "soft_delete":
        if Course.objects.filter(code__iexact=obj.code).exclude(pk=obj.pk).exists():
            raise ValueError(f"Another active course already uses code {obj.code}.")
        obj.restore(user)
        _bump_course_dependents()
        return f"Restored course {obj.code}."
    if entry.action == "update" and entry.before:
        code = entry.before.get("code", obj.code)
        if Course.objects.filter(code__iexact=code).exclude(pk=obj.pk).exists():
            raise ValueError(f"Another active course already uses code {code}.")
        obj.code = code
        obj.title = entry.before.get("title", obj.title)
        obj.course_type = entry.before.get("course_type", obj.course_type)
        obj.updated_by = user
        obj.version += 1
        obj.save()
        _bump_course_dependents()
        return f"Reverted course {obj.code}."
    raise ValueError("Cannot undo this course action.")


register_undo_handler("Course", _undo_course)
