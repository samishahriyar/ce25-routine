from django.db import models
from django.db.models import Q

from apps.core.models import BaseAuditModel


class Section(models.Model):
    code = models.CharField(max_length=4, unique=True)  # A, B, C
    name = models.CharField(max_length=32)  # Section A, Section B, Section C
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]

    def __str__(self) -> str:
        return self.name


class Subsection(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="subsections")
    number = models.PositiveSmallIntegerField()  # 1 or 2
    label = models.CharField(max_length=8, unique=True)  # A1, A2, B1, B2, C1, C2

    class Meta:
        ordering = ["section__order", "number"]
        constraints = [
            models.UniqueConstraint(fields=["section", "number"], name="unique_section_subsection"),
        ]

    def __str__(self) -> str:
        return self.label


class Course(BaseAuditModel):
    TYPE_THEORY = "theory"
    TYPE_SESSIONAL = "sessional"
    TYPE_CHOICES = [
        (TYPE_THEORY, "Theory"),
        (TYPE_SESSIONAL, "Sessional"),
    ]

    code = models.CharField(max_length=32)
    title = models.CharField(max_length=200, blank=True, default="")
    course_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default=TYPE_THEORY)

    class Meta:
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["code"],
                condition=Q(is_deleted=False),
                name="unique_active_course_code",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code}" + (f" — {self.title}" if self.title else "")
