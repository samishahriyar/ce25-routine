from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.academics.models import Course, Section
from apps.core.models import BaseAuditModel


class AudienceChoices(models.TextChoices):
    ALL = "all", "Whole Section"
    SUB1 = "sub1", "Subsection 1"
    SUB2 = "sub2", "Subsection 2"


class WeekdayChoices(models.IntegerChoices):
    SATURDAY = 0, "Saturday"
    SUNDAY = 1, "Sunday"
    MONDAY = 2, "Monday"
    TUESDAY = 3, "Tuesday"
    WEDNESDAY = 4, "Wednesday"


class RoutineSlot(BaseAuditModel):
    """Regular weekly class block (static template, unchanged by dated RoutineChange)."""

    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="routine_slots")
    weekday = models.PositiveSmallIntegerField(choices=WeekdayChoices.choices, db_index=True)
    start_period = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(9)])
    span = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(9)])
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="routine_slots",
    )
    label = models.CharField(max_length=80, blank=True, default="")  # Free text for reserved blocks
    audience = models.CharField(max_length=8, choices=AudienceChoices.choices, default=AudienceChoices.ALL)
    room = models.CharField(max_length=64, blank=True, default="")
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["section__order", "weekday", "start_period", "audience"]

    def clean(self):
        if self.start_period + self.span - 1 > 9:
            raise ValidationError("Period span exceeds the 9th period (4:00-4:50).")
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError("End time must be after start time.")
        if not self.course and not self.label.strip():
            raise ValidationError("Select a course or enter a label for a reserved block.")

    def __str__(self) -> str:
        name = self.course.code if self.course else self.label
        return f"{self.section.code} {self.get_weekday_display()} P{self.start_period}+{self.span} {name}"


class RoutineChange(BaseAuditModel):
    """Dated override (cancel or add) applied on a single date without altering RoutineSlot."""

    KIND_CANCEL = "cancel"
    KIND_ADD = "add"
    KIND_CHOICES = [
        (KIND_CANCEL, "Cancel"),
        (KIND_ADD, "Add"),
    ]

    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="routine_changes")
    date = models.DateField(db_index=True)
    kind = models.CharField(max_length=12, choices=KIND_CHOICES)
    cancelled_slot = models.ForeignKey(
        RoutineSlot,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cancellations",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="routine_changes",
    )
    label = models.CharField(max_length=80, blank=True, default="")
    start_period = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(9)],
    )
    span = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(9)],
    )
    audience = models.CharField(max_length=8, choices=AudienceChoices.choices, default=AudienceChoices.ALL)
    room = models.CharField(max_length=64, blank=True, default="")
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True, default="")
    is_holiday_cancel = models.BooleanField(default=False)
    linked_change = models.OneToOneField(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paired_change",
    )

    class Meta:
        ordering = ["date", "section__order", "start_period", "id"]

    def clean(self):
        if self.kind == self.KIND_CANCEL and not self.cancelled_slot and not self.is_holiday_cancel:
            raise ValidationError("A cancel change must reference a regular slot or be marked as a whole-day cancel.")
        if self.kind == self.KIND_ADD:
            if not self.start_period:
                raise ValidationError("Start period is required for an added class.")
            if self.start_period + self.span - 1 > 9:
                raise ValidationError("Period span exceeds the 9th period (4:00-4:50).")
            if not self.course and not self.label.strip():
                raise ValidationError("Select a course or enter a label for an added/reserved block.")
            if self.start_time and self.end_time and self.end_time <= self.start_time:
                raise ValidationError("End time must be after start time.")

    def __str__(self) -> str:
        return f"{self.date} {self.section.code} {self.kind}"
