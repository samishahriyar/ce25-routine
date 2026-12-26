import uuid
from pathlib import Path

from django.conf import settings
from django.db import models

from apps.academics.models import Course, Section
from apps.core.models import BaseAuditModel


def notice_attachment_path(instance, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".bin"
    return f"notices/{uuid.uuid4().hex}{ext}"


class CT(BaseAuditModel):
    STATUS_SCHEDULED = "scheduled"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, "Scheduled"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="cts")
    sections = models.ManyToManyField(Section, related_name="cts")
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    duration_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    room = models.CharField(max_length=64, blank=True, default="")
    syllabus = models.TextField(blank=True, default="")
    note = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_SCHEDULED)

    class Meta:
        ordering = ["date", "start_time", "id"]
        verbose_name = "Class Test (CT)"
        verbose_name_plural = "Class Tests (CTs)"

    def __str__(self) -> str:
        return f"{self.course.code} CT on {self.date}"


class Notice(BaseAuditModel):
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True, default="")
    target_sections = models.ManyToManyField(Section, related_name="notices")
    pinned = models.BooleanField(default=False, db_index=True)
    attachment = models.FileField(upload_to=notice_attachment_path, null=True, blank=True)
    attachment_original_name = models.CharField(max_length=255, blank=True, default="")
    attachment_content_type = models.CharField(max_length=100, blank=True, default="")
    last_notified_at = models.DateTimeField(null=True, blank=True)
    last_notified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notices_notified",
    )
    notify_in_progress = models.BooleanField(default=False)

    class Meta:
        ordering = ["-pinned", "-created_at", "-id"]

    def __str__(self) -> str:
        return self.title
