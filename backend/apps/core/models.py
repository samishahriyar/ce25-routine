from django.conf import settings
from django.db import models
from django.utils import timezone


RESOURCE_NAMES = (
    "sections",
    "courses",
    "routine_regular",
    "routine_changes",
    "cts",
    "notices",
    "settings",
)


class SoftDeleteQuerySet(models.QuerySet):
    def alive(self):
        return self.filter(is_deleted=False)

    def deleted(self):
        return self.filter(is_deleted=True)


class ActiveManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class AllObjectsManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    pass


class BaseAuditModel(models.Model):
    """Shared audit, optimistic-locking version, and soft-delete fields."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_updated",
    )
    version = models.PositiveIntegerField(default=1)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_deleted",
    )

    objects = ActiveManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def soft_delete(self, user=None):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.deleted_by = user if (user and user.is_authenticated) else None
        self.updated_by = self.deleted_by
        self.version = (self.version or 0) + 1
        self.save(
            update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_by", "version", "updated_at"]
        )

    def restore(self, user=None):
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.updated_by = user if (user and user.is_authenticated) else None
        self.version = (self.version or 0) + 1
        self.save(
            update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_by", "version", "updated_at"]
        )


class AppSettings(models.Model):
    """Singleton settings row editable by the superuser."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    term_start_date = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="app_settings_updated",
    )

    class Meta:
        verbose_name = "App Settings"
        verbose_name_plural = "App Settings"

    @classmethod
    def get_solo(cls) -> "AppSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class ResourceVersion(models.Model):
    """Tracks server-side monotonically increasing version per API resource."""

    name = models.CharField(max_length=40, primary_key=True)
    version = models.BigIntegerField(default=1)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} (v{self.version})"


class ActivityLog(models.Model):
    """Audit trail for CR/superuser actions with JSON before/after snapshots."""

    ACTION_CHOICES = [
        ("create", "Create"),
        ("update", "Update"),
        ("soft_delete", "Delete"),
        ("restore", "Restore"),
        ("reschedule", "Reschedule"),
        ("cancel_day", "Cancel Day"),
        ("notify", "Notify"),
        ("reset_password", "Reset Password"),
        ("settings", "Settings"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    action = models.CharField(max_length=24, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=64, db_index=True)
    object_id = models.CharField(max_length=64, blank=True, db_index=True)
    summary = models.CharField(max_length=255)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    reverted_at = models.DateTimeField(null=True, blank=True)
    reverted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reverted_activities",
    )

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"[{self.action}] {self.summary}"


class UniqueVisitor(models.Model):
    """Anonymous device visit tracking (stores only a SHA-256 hash of a random browser ID)."""

    device_hash = models.CharField(max_length=64, unique=True, db_index=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(default=timezone.now, db_index=True)
    visit_count = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-last_seen"]

    def __str__(self) -> str:
        return f"Visitor {self.device_hash[:8]} ({self.visit_count} visits)"


class DailyTraffic(models.Model):
    """Total student page hits aggregated per Dhaka calendar day (daily and all-time totals)."""

    date = models.DateField(primary_key=True)
    hits = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ["-date"]
        verbose_name_plural = "Daily Traffic"

    def __str__(self) -> str:
        return f"{self.date.isoformat()}: {self.hits} hits"


class RateLimitEvent(models.Model):
    """Database-backed rate-limit events (no Redis required)."""

    scope = models.CharField(max_length=32, db_index=True)
    key = models.CharField(max_length=128, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["scope", "key", "created_at"]),
        ]
