from django.db import models

from apps.academics.models import Section


class PushDevice(models.Model):
    """Anonymous FCM device registration (stores no personal data)."""

    SUBSECTION_CHOICES = [
        ("1", "Subsection 1"),
        ("2", "Subsection 2"),
        ("both", "Both Subsections"),
    ]

    token = models.CharField(max_length=512, unique=True)
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="push_devices")
    subsection = models.CharField(max_length=8, choices=SUBSECTION_CHOICES, default="both")
    active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen"]

    def __str__(self) -> str:
        return f"Device ({self.section.code}/{self.subsection}) active={self.active}"
