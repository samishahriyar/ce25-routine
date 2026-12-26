from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from apps.core.utils import DHAKA_TZ, now_dhaka
from apps.routine.constants import python_weekday_to_grid, times_overlap
from apps.routine.models import RoutineChange, RoutineSlot

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif"}


def validate_attachment(uploaded_file) -> tuple[str, str]:
    """Validate file size (<= 5 MB), extension, and magic bytes. Returns (safe_original_name, content_type)."""
    if uploaded_file.size > settings.MAX_ATTACHMENT_BYTES:
        raise ValidationError("Attachment must be 5 MB or smaller.")

    orig_name = Path(uploaded_file.name or "file").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only PDF, JPG, PNG, WEBP, or GIF attachments are allowed.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(16)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    detected_mime = None
    if header.startswith(b"%PDF-"):
        detected_mime = "application/pdf"
    elif header.startswith(b"\x89PNG\r\n\x1a\n"):
        detected_mime = "image/png"
    elif header.startswith(b"\xff\xd8\xff"):
        detected_mime = "image/jpeg"
    elif header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        detected_mime = "image/gif"
    elif len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        detected_mime = "image/webp"

    if not detected_mime:
        raise ValidationError("File contents do not match a valid PDF or image format.")

    expected_exts = {
        "application/pdf": {".pdf"},
        "image/png": {".png"},
        "image/jpeg": {".jpg", ".jpeg"},
        "image/gif": {".gif"},
        "image/webp": {".webp"},
    }
    if ext not in expected_exts[detected_mime]:
        raise ValidationError("File extension does not match its actual content type.")

    return orig_name[:255], detected_mime


def is_ct_past(ct, ref_now: datetime | None = None) -> bool:
    now = ref_now or now_dhaka()
    if ct.status == "cancelled":
        # Cancelled CTs stay visible until their original date passes
        return ct.date < now.date()
    dur = ct.duration_minutes or settings.CT_DEFAULT_DURATION_MINUTES
    start_dt = datetime.combine(ct.date, ct.start_time, tzinfo=DHAKA_TZ)
    end_dt = start_dt + timedelta(minutes=dur)
    return end_dt <= now


def find_ct_class_warnings(ct_date, start_time, duration_minutes, sections) -> list[str]:
    """Warn (never block) if a CT overlaps with any class of any selected section."""
    warnings: list[str] = []
    grid_wd = python_weekday_to_grid(ct_date.weekday())
    if grid_wd is None:
        warnings.append("Selected CT date falls on Thursday or Friday (off day).")
        return warnings

    dur = duration_minutes or settings.CT_DEFAULT_DURATION_MINUTES
    ct_end = (datetime.combine(ct_date, start_time) + timedelta(minutes=dur)).time()

    for section in sections:
        day_changes = list(
            RoutineChange.objects.filter(section=section, date=ct_date).select_related("course", "cancelled_slot")
        )
        is_holiday = any(c.kind == RoutineChange.KIND_CANCEL and c.is_holiday_cancel for c in day_changes)
        cancelled_ids = {
            c.cancelled_slot_id
            for c in day_changes
            if c.kind == RoutineChange.KIND_CANCEL and c.cancelled_slot_id is not None
        }
        if not is_holiday:
            # Skip ordinary labels (course is None, e.g., "Reserved for CT") — they are not active classes
            for slot in RoutineSlot.objects.filter(section=section, weekday=grid_wd, course__isnull=False).select_related("course"):
                if slot.id in cancelled_ids:
                    continue
                if times_overlap(start_time, ct_end, slot.start_time, slot.end_time):
                    name = slot.course.code
                    warnings.append(
                        f"Clashes with Section {section.code} {name} "
                        f"({slot.start_time.strftime('%H:%M')}-{slot.end_time.strftime('%H:%M')})."
                    )
        for ch in day_changes:
            if ch.kind == RoutineChange.KIND_ADD and ch.course_id is not None and ch.start_time and ch.end_time:
                if times_overlap(start_time, ct_end, ch.start_time, ch.end_time):
                    name = ch.course.code
                    warnings.append(
                        f"Clashes with Section {section.code} added class {name} "
                        f"({ch.start_time.strftime('%H:%M')}-{ch.end_time.strftime('%H:%M')})."
                    )
    return warnings
