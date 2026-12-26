from datetime import date, time

from apps.academics.models import Course, Section
from apps.core.undo import register_undo_handler
from apps.core.utils import bump_resource_version

from .models import CT, Notice


def _undo_ct(entry, user):
    obj = CT.all_objects.get(pk=int(entry.object_id))
    if entry.action == "create":
        obj.soft_delete(user)
        bump_resource_version("cts", "routine_changes")
        return "Removed CT."
    if entry.action == "soft_delete":
        obj.restore(user)
        bump_resource_version("cts", "routine_changes")
        return "Restored CT."
    if entry.action == "update" and entry.before:
        b = entry.before
        if b.get("course"):
            obj.course = Course.all_objects.get(pk=b["course"])
        if b.get("date"):
            obj.date = date.fromisoformat(b["date"])
        if b.get("start_time"):
            obj.start_time = time.fromisoformat(b["start_time"])
        obj.duration_minutes = b.get("duration_minutes")
        obj.room = b.get("room", obj.room)
        obj.syllabus = b.get("syllabus", obj.syllabus)
        obj.note = b.get("note", obj.note)
        obj.status = b.get("status", obj.status)
        if b.get("sections"):
            obj.sections.set(Section.objects.filter(code__in=b["sections"]))
        obj.updated_by = user
        obj.version += 1
        obj.save()
        bump_resource_version("cts", "routine_changes")
        return "Reverted CT."
    raise ValueError("Cannot undo this CT action.")


def _undo_notice(entry, user):
    obj = Notice.all_objects.get(pk=int(entry.object_id))
    if entry.action == "create":
        obj.soft_delete(user)
        bump_resource_version("notices")
        return "Removed notice."
    if entry.action == "soft_delete":
        obj.restore(user)
        bump_resource_version("notices")
        return "Restored notice."
    if entry.action == "update" and entry.before:
        b = entry.before
        obj.title = b.get("title", obj.title)
        obj.body = b.get("body", obj.body)
        obj.pinned = b.get("pinned", obj.pinned)
        if b.get("target_sections"):
            obj.target_sections.set(Section.objects.filter(code__in=b["target_sections"]))
        obj.updated_by = user
        obj.version += 1
        obj.save()
        bump_resource_version("notices")
        return "Reverted notice."
    raise ValueError("Cannot undo this notice action.")


register_undo_handler("CT", _undo_ct)
register_undo_handler("Notice", _undo_notice)
