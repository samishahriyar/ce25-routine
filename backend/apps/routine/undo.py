from datetime import time

from apps.academics.models import Course, Section
from apps.core.undo import register_undo_handler
from apps.core.utils import bump_resource_version

from .models import RoutineChange, RoutineSlot


def _parse_time(val):
    if not val:
        return None
    h, m = str(val).split(":")[:2]
    return time(int(h), int(m))


def _undo_routine_slot(entry, user):
    obj = RoutineSlot.all_objects.get(pk=int(entry.object_id))
    if entry.action == "create":
        obj.soft_delete(user)
        bump_resource_version("routine_regular", "routine_changes")
        return "Removed routine block."
    if entry.action == "soft_delete":
        obj.restore(user)
        bump_resource_version("routine_regular", "routine_changes")
        return "Restored routine block."
    if entry.action == "update" and entry.before:
        b = entry.before
        obj.section = Section.objects.get(code=b["section"])
        obj.weekday = b["weekday"]
        obj.start_period = b["start_period"]
        obj.span = b["span"]
        obj.course = Course.all_objects.get(pk=b["course"]) if b.get("course") else None
        obj.label = b.get("label", "")
        obj.audience = b["audience"]
        obj.room = b.get("room", "")
        obj.start_time = _parse_time(b["start_time"])
        obj.end_time = _parse_time(b["end_time"])
        obj.updated_by = user
        obj.version += 1
        obj.save()
        bump_resource_version("routine_regular", "routine_changes")
        return "Reverted routine block."
    raise ValueError("Cannot undo this routine block action.")


def _undo_routine_change(entry, user):
    if entry.action == "reschedule" and entry.after:
        cancel_id = entry.after.get("cancel_id")
        add_id = entry.after.get("add_id")
        for cid in (cancel_id, add_id):
            if cid:
                ch = RoutineChange.all_objects.filter(pk=int(cid)).first()
                if ch and not ch.is_deleted:
                    ch.soft_delete(user)
        bump_resource_version("routine_changes")
        return "Undid reschedule (removed linked cancel & add)."

    obj = RoutineChange.all_objects.get(pk=int(entry.object_id))
    if entry.action in {"create", "cancel_day"}:
        obj.soft_delete(user)
        bump_resource_version("routine_changes")
        return "Undid routine change."
    if entry.action == "soft_delete":
        obj.restore(user)
        bump_resource_version("routine_changes")
        return "Restored routine change."
    if entry.action == "update" and entry.before:
        b = entry.before
        obj.note = b.get("note", obj.note)
        obj.room = b.get("room", obj.room)
        if b.get("start_period"):
            obj.start_period = b["start_period"]
        if b.get("span"):
            obj.span = b["span"]
        if b.get("start_time"):
            obj.start_time = _parse_time(b["start_time"])
        if b.get("end_time"):
            obj.end_time = _parse_time(b["end_time"])
        obj.updated_by = user
        obj.version += 1
        obj.save()
        bump_resource_version("routine_changes")
        return "Reverted routine change."
    raise ValueError("Cannot undo this routine change action.")


register_undo_handler("RoutineSlot", _undo_routine_slot)
register_undo_handler("RoutineChange", _undo_routine_change)
