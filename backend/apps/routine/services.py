from datetime import date, datetime, time, timedelta

from django.apps import apps
from django.conf import settings

from apps.academics.models import Section
from apps.core.models import AppSettings

from .constants import (
    DAYS,
    GRID_TO_DAY_NAME,
    PERIODS,
    audience_label,
    audiences_overlap,
    normalize_requested_week,
    periods_overlap,
    python_weekday_to_grid,
    times_for_period_span,
    times_overlap,
)
from .models import RoutineChange, RoutineSlot


def serialize_block(
    *,
    block_id: str,
    section_code: str,
    source_type: str,
    source_id: int,
    weekday: int,
    block_date: date | None,
    start_period: int,
    span: int,
    course,
    label: str,
    audience: str,
    room: str,
    start_time: time,
    end_time: time,
    state: str,
    note: str,
    version: int,
    change_id: int | None = None,
    linked_change_id: int | None = None,
    is_holiday_cancel: bool = False,
) -> dict:
    return {
        "block_id": block_id,
        "source_type": source_type,  # "regular" | "change"
        "source_id": source_id,
        "change_id": change_id,
        "linked_change_id": linked_change_id,
        "section": section_code,
        "weekday": weekday,
        "date": block_date.isoformat() if block_date else None,
        "start_period": start_period,
        "span": span,
        "course_id": course.id if course else None,
        "course_code": course.code if course else "",
        "course_title": course.title if course else "",
        "course_type": course.course_type if course else "reserved",
        "label": label or "",
        "display_code": course.code if course else (label or "Label"),
        "audience": audience,
        "audience_label": audience_label(section_code, audience),
        "room": room or "",
        "start_time": start_time.strftime("%H:%M") if start_time else "",
        "end_time": end_time.strftime("%H:%M") if end_time else "",
        "state": state,  # "regular" | "unchanged" | "added" | "cancelled"
        "note": note or "",
        "is_holiday_cancel": is_holiday_cancel,
        "version": version,
    }


def find_regular_slot_conflicts(
    *,
    section: Section,
    weekday: int,
    start_period: int,
    span: int,
    audience: str,
    room: str,
    start_time: time,
    end_time: time,
    is_label_only: bool = False,
    exclude_id: int | None = None,
) -> tuple[list[str], list[str]]:
    """Return (blocking_errors, non_blocking_room_warnings).

    Ordinary labels (`course=None`, e.g., "Reserved for CT") are not active classes
    and never block or conflict with classes.
    """
    if is_label_only:
        return [], []

    errors: list[str] = []
    warnings: list[str] = []

    same_day = RoutineSlot.objects.filter(weekday=weekday, course__isnull=False).select_related("section", "course")
    if exclude_id is not None:
        same_day = same_day.exclude(pk=exclude_id)

    clean_room = room.strip().lower()

    for other in same_day:
        overlap = periods_overlap(start_period, span, other.start_period, other.span) or times_overlap(
            start_time, end_time, other.start_time, other.end_time
        )
        if not overlap:
            continue
        other_name = other.course.code if other.course else (other.label or "Label")
        if other.section_id == section.id and audiences_overlap(audience, other.audience):
            errors.append(
                f"Overlaps with {other_name} ({audience_label(other.section.code, other.audience)}, "
                f"P{other.start_period}" + (f"-P{other.start_period + other.span - 1}" if other.span > 1 else "") + ")."
            )
        elif (
            clean_room
            and other.section_id != section.id
            and other.room.strip().lower() == clean_room
        ):
            warnings.append(
                f"Room '{room.strip()}' is also used by Section {other.section.code} ({other_name}) at this time."
            )

    return errors, warnings


def find_change_add_conflicts(
    *,
    section: Section,
    target_date: date,
    start_period: int,
    span: int,
    audience: str,
    room: str,
    start_time: time,
    end_time: time,
    is_label_only: bool = False,
    exclude_change_id: int | None = None,
    ignore_cancelled_slot_id: int | None = None,
) -> tuple[list[str], list[str]]:
    """Check conflicts against effective active classes for a specific date.

    Ordinary labels (`course=None`) are ignored and never block classes.
    """
    if is_label_only:
        return [], []

    errors: list[str] = []
    warnings: list[str] = []
    grid_wd = python_weekday_to_grid(target_date.weekday())
    if grid_wd is None:
        return ["Selected date falls on Thursday or Friday (off day)."], []

    day_changes = RoutineChange.objects.filter(date=target_date).select_related("section", "course", "cancelled_slot")
    if exclude_change_id is not None:
        day_changes = day_changes.exclude(pk=exclude_change_id)

    cancelled_slot_ids: set[int] = set()
    holiday_sections: set[int] = set()
    for ch in day_changes:
        if ch.kind == RoutineChange.KIND_CANCEL:
            if ch.is_holiday_cancel:
                holiday_sections.add(ch.section_id)
            elif ch.cancelled_slot_id:
                cancelled_slot_ids.add(ch.cancelled_slot_id)
    if ignore_cancelled_slot_id is not None:
        cancelled_slot_ids.add(ignore_cancelled_slot_id)

    clean_room = room.strip().lower()

    # Check against active regular course slots on this weekday (skip ordinary labels)
    regular_slots = RoutineSlot.objects.filter(weekday=grid_wd, course__isnull=False).select_related("section", "course")
    for slot in regular_slots:
        if slot.section_id in holiday_sections or slot.id in cancelled_slot_ids:
            continue
        overlap = periods_overlap(start_period, span, slot.start_period, slot.span) or times_overlap(
            start_time, end_time, slot.start_time, slot.end_time
        )
        if not overlap:
            continue
        name = slot.course.code
        if slot.section_id == section.id and audiences_overlap(audience, slot.audience):
            errors.append(f"Overlaps with {name} ({audience_label(section.code, slot.audience)}) on {target_date}.")
        elif clean_room and slot.section_id != section.id and slot.room.strip().lower() == clean_room:
            warnings.append(f"Room '{room.strip()}' is also used by Section {slot.section.code} ({name}) on {target_date}.")

    # Check against already added active course classes on this date
    for ch in day_changes:
        if ch.kind != RoutineChange.KIND_ADD or not ch.course_id or not ch.start_period or not ch.start_time or not ch.end_time:
            continue
        overlap = periods_overlap(start_period, span, ch.start_period, ch.span) or times_overlap(
            start_time, end_time, ch.start_time, ch.end_time
        )
        if not overlap:
            continue
        name = ch.course.code
        if ch.section_id == section.id and audiences_overlap(audience, ch.audience):
            errors.append(f"Overlaps with added class {name} ({audience_label(section.code, ch.audience)}) on {target_date}.")
        elif clean_room and ch.section_id != section.id and ch.room.strip().lower() == clean_room:
            warnings.append(f"Room '{room.strip()}' is also used by Section {ch.section.code} ({name}) on {target_date}.")

    return errors, warnings


def _get_cts_for_date_range(section: Section, start_date: date, end_date: date) -> list[dict]:
    if not apps.is_installed("apps.notices"):
        return []
    try:
        CT = apps.get_model("notices", "CT")
    except LookupError:
        return []
    cts = (
        CT.objects.filter(sections=section, date__gte=start_date, date__lte=end_date)
        .select_related("course")
        .prefetch_related("sections")
        .order_by("date", "start_time")
    )
    default_dur = settings.CT_DEFAULT_DURATION_MINUTES
    out = []
    for ct in cts:
        dur = ct.duration_minutes or default_dur
        start_dt = datetime.combine(ct.date, ct.start_time)
        end_dt = start_dt + timedelta(minutes=dur)
        matched_period = 1
        for p in PERIODS:
            p_start = datetime.strptime(p["start"], "%H:%M").time()
            p_end = datetime.strptime(p["end"], "%H:%M").time()
            if ct.start_time < p_end and p_start < end_dt.time():
                matched_period = p["number"]
                break
        out.append(
            {
                "id": ct.id,
                "course_id": ct.course_id,
                "course_code": ct.course.code,
                "course_title": ct.course.title,
                "sections": sorted(s.code for s in ct.sections.all()),
                "date": ct.date.isoformat(),
                "start_time": ct.start_time.strftime("%H:%M"),
                "end_time": end_dt.time().strftime("%H:%M"),
                "duration_minutes": ct.duration_minutes,
                "effective_duration_minutes": dur,
                "period": matched_period,
                "room": ct.room,
                "syllabus": ct.syllabus,
                "note": ct.note,
                "status": ct.status,
            }
        )
    return out


def build_regular_routine(section: Section) -> dict:
    slots = (
        RoutineSlot.objects.filter(section=section)
        .select_related("course")
        .order_by("weekday", "start_period", "audience")
    )
    blocks = [
        serialize_block(
            block_id=f"reg-{s.id}",
            section_code=section.code,
            source_type="regular",
            source_id=s.id,
            weekday=s.weekday,
            block_date=None,
            start_period=s.start_period,
            span=s.span,
            course=s.course,
            label=s.label,
            audience=s.audience,
            room=s.room,
            start_time=s.start_time,
            end_time=s.end_time,
            state="regular",
            note="",
            version=s.version,
        )
        for s in slots
    ]
    return {
        "section": section.code,
        "section_name": section.name,
        "days": DAYS,
        "periods": PERIODS,
        "blocks": blocks,
    }


def build_week_routine(section: Section, requested_start: date | None, today: date) -> dict:
    solo = AppSettings.get_solo()
    week_start = normalize_requested_week(requested_start, today, solo.term_start_date)
    week_end = week_start + timedelta(days=4)  # Sat..Wed

    slots = list(
        RoutineSlot.objects.filter(section=section)
        .select_related("course")
        .order_by("weekday", "start_period", "audience")
    )
    slots_by_weekday: dict[int, list[RoutineSlot]] = {i: [] for i in range(5)}
    for slot in slots:
        slots_by_weekday[slot.weekday].append(slot)

    changes = list(
        RoutineChange.objects.filter(section=section, date__gte=week_start, date__lte=week_end)
        .select_related("course", "cancelled_slot", "linked_change")
        .order_by("date", "start_period", "id")
    )
    changes_by_date: dict[date, list[RoutineChange]] = {}
    for ch in changes:
        changes_by_date.setdefault(ch.date, []).append(ch)

    cts_in_week = _get_cts_for_date_range(section, week_start, week_end)
    cts_by_date: dict[str, list[dict]] = {}
    for ct in cts_in_week:
        cts_by_date.setdefault(ct["date"], []).append(ct)

    days_payload = []
    for day_meta in DAYS:
        offset = day_meta["index"]
        d = week_start + timedelta(days=offset)
        day_changes = changes_by_date.get(d, [])
        holiday_change = next(
            (c for c in day_changes if c.kind == RoutineChange.KIND_CANCEL and c.is_holiday_cancel),
            None,
        )
        cancelled_map: dict[int, RoutineChange] = {
            c.cancelled_slot_id: c
            for c in day_changes
            if c.kind == RoutineChange.KIND_CANCEL and c.cancelled_slot_id is not None
        }

        day_blocks = []
        for slot in slots_by_weekday[offset]:
            cancel_ch = cancelled_map.get(slot.id) or holiday_change
            # Ordinary labels (course is None) are not cancelled by whole-day holiday unless explicitly cancelled
            if cancel_ch is not None and (slot.course_id is not None or slot.id in cancelled_map):
                day_blocks.append(
                    serialize_block(
                        block_id=f"d-{d.isoformat()}-reg-{slot.id}",
                        section_code=section.code,
                        source_type="regular",
                        source_id=slot.id,
                        weekday=offset,
                        block_date=d,
                        start_period=slot.start_period,
                        span=slot.span,
                        course=slot.course,
                        label=slot.label,
                        audience=slot.audience,
                        room=slot.room,
                        start_time=slot.start_time,
                        end_time=slot.end_time,
                        state="cancelled",
                        note=cancel_ch.note,
                        version=cancel_ch.version,
                        change_id=cancel_ch.id,
                        linked_change_id=cancel_ch.linked_change_id,
                        is_holiday_cancel=bool(cancel_ch.is_holiday_cancel),
                    )
                )
            else:
                day_blocks.append(
                    serialize_block(
                        block_id=f"d-{d.isoformat()}-reg-{slot.id}",
                        section_code=section.code,
                        source_type="regular",
                        source_id=slot.id,
                        weekday=offset,
                        block_date=d,
                        start_period=slot.start_period,
                        span=slot.span,
                        course=slot.course,
                        label=slot.label,
                        audience=slot.audience,
                        room=slot.room,
                        start_time=slot.start_time,
                        end_time=slot.end_time,
                        state="unchanged",
                        note="",
                        version=slot.version,
                    )
                )

        for ch in day_changes:
            if ch.kind == RoutineChange.KIND_ADD and ch.start_period:
                st, et = ch.start_time, ch.end_time
                if not st or not et:
                    st, et = times_for_period_span(ch.start_period, ch.span)
                day_blocks.append(
                    serialize_block(
                        block_id=f"d-{d.isoformat()}-chg-{ch.id}",
                        section_code=section.code,
                        source_type="change",
                        source_id=ch.id,
                        weekday=offset,
                        block_date=d,
                        start_period=ch.start_period,
                        span=ch.span,
                        course=ch.course,
                        label=ch.label,
                        audience=ch.audience,
                        room=ch.room,
                        start_time=st,
                        end_time=et,
                        state="added",
                        note=ch.note,
                        version=ch.version,
                        change_id=ch.id,
                        linked_change_id=ch.linked_change_id,
                    )
                )

        day_blocks.sort(key=lambda b: (b["start_period"], b["audience"], b["state"] == "cancelled"))
        days_payload.append(
            {
                "weekday": offset,
                "name": day_meta["name"],
                "short": day_meta["short"],
                "date": d.isoformat(),
                "is_holiday": holiday_change is not None,
                "holiday_note": holiday_change.note if holiday_change else "",
                "holiday_change_id": holiday_change.id if holiday_change else None,
                "blocks": day_blocks,
                "cts": cts_by_date.get(d.isoformat(), []),
            }
        )

    return {
        "section": section.code,
        "section_name": section.name,
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat(),
        "term_start_date": solo.term_start_date.isoformat() if solo.term_start_date else None,
        "periods": PERIODS,
        "has_any_regular_slots": bool(slots),
        "days": days_payload,
    }


def compute_free_slots(
    *,
    target_date: date,
    sections: list[Section],
    subsection: str = "all",
    window_start: int = 1,
    window_end: int = 9,
    min_span: int = 1,
    ignore_labels: bool = True,
) -> dict:
    grid_wd = python_weekday_to_grid(target_date.weekday())
    if grid_wd is None:
        return {
            "date": target_date.isoformat(),
            "day_name": target_date.strftime("%A"),
            "is_off_day": True,
            "disclaimer": "Probable. Room availability not checked.",
            "free_periods": [],
            "free_windows": [],
            "reserved_labels": {},
        }

    busy_periods: dict[int, list[str]] = {p: [] for p in range(1, 10)}
    reserved_labels: dict[int, list[str]] = {p: [] for p in range(1, 10)}

    for section in sections:
        day_changes = list(
            RoutineChange.objects.filter(section=section, date=target_date).select_related("course", "cancelled_slot")
        )
        is_holiday = any(c.kind == RoutineChange.KIND_CANCEL and c.is_holiday_cancel for c in day_changes)
        cancelled_ids = {
            c.cancelled_slot_id
            for c in day_changes
            if c.kind == RoutineChange.KIND_CANCEL and c.cancelled_slot_id is not None
        }

        if not is_holiday:
            slots = RoutineSlot.objects.filter(section=section, weekday=grid_wd).select_related("course")
            for s in slots:
                if s.id in cancelled_ids:
                    continue
                if subsection in {"sub1", "sub2"} and not audiences_overlap(subsection, s.audience):
                    continue
                if s.course_id is None:
                    # Ordinary label (e.g. "Reserved for CT") — record note, optionally treat as free
                    lbl = s.label or "Label"
                    for p in range(s.start_period, min(9, s.start_period + s.span - 1) + 1):
                        reserved_labels[p].append(f"{section.code}: {lbl}")
                        if not ignore_labels:
                            busy_periods[p].append(f"{audience_label(section.code, s.audience)}: {lbl}")
                    continue
                name = s.course.code
                for p in range(s.start_period, min(9, s.start_period + s.span - 1) + 1):
                    busy_periods[p].append(f"{audience_label(section.code, s.audience)}: {name}")

        for ch in day_changes:
            if ch.kind != RoutineChange.KIND_ADD or not ch.start_period:
                continue
            if subsection in {"sub1", "sub2"} and not audiences_overlap(subsection, ch.audience):
                continue
            if ch.course_id is None:
                lbl = ch.label or "Label"
                for p in range(ch.start_period, min(9, ch.start_period + ch.span - 1) + 1):
                    reserved_labels[p].append(f"{section.code}: {lbl}")
                    if not ignore_labels:
                        busy_periods[p].append(f"{audience_label(section.code, ch.audience)}: {lbl} (Added)")
                continue
            name = ch.course.code
            for p in range(ch.start_period, min(9, ch.start_period + ch.span - 1) + 1):
                busy_periods[p].append(f"{audience_label(section.code, ch.audience)}: {name} (Added)")

        # Include scheduled CTs
        for ct in _get_cts_for_date_range(section, target_date, target_date):
            if ct["status"] != "scheduled":
                continue
            ct_start = datetime.strptime(ct["start_time"], "%H:%M").time()
            ct_end = datetime.strptime(ct["end_time"], "%H:%M").time()
            for p_meta in PERIODS:
                p_s = datetime.strptime(p_meta["start"], "%H:%M").time()
                p_e = datetime.strptime(p_meta["end"], "%H:%M").time()
                if times_overlap(ct_start, ct_end, p_s, p_e):
                    busy_periods[p_meta["number"]].append(f"{section.code}: {ct['course_code']} CT")

    free_nums = [p for p in range(window_start, window_end + 1) if not busy_periods[p]]
    free_periods = [PERIODS[p - 1] for p in free_nums]

    free_windows = []
    for start_p in range(window_start, window_end - min_span + 2):
        span_range = list(range(start_p, start_p + min_span))
        if all(not busy_periods[p] for p in span_range):
            st, et = times_for_period_span(start_p, min_span)
            labels_in_window = sorted({lbl for p in span_range for lbl in reserved_labels[p]})
            free_windows.append(
                {
                    "start_period": start_p,
                    "end_period": start_p + min_span - 1,
                    "span": min_span,
                    "start_time": st.strftime("%H:%M"),
                    "end_time": et.strftime("%H:%M"),
                    "labels": labels_in_window,
                }
            )

    return {
        "date": target_date.isoformat(),
        "day_name": GRID_TO_DAY_NAME[grid_wd],
        "is_off_day": False,
        "sections": [s.code for s in sections],
        "subsection": subsection,
        "disclaimer": "Probable. Room availability not checked.",
        "free_periods": free_periods,
        "free_windows": free_windows,
        "reserved_labels": {
            str(p): reserved_labels[p]
            for p in range(window_start, window_end + 1)
            if reserved_labels[p]
        },
        "busy_breakdown": {
            str(p): busy_periods[p]
            for p in range(window_start, window_end + 1)
            if busy_periods[p]
        },
    }
