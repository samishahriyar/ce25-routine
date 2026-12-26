from datetime import datetime, timedelta

from django.conf import settings
from rest_framework import serializers

from apps.academics.models import Course, Section
from apps.core.utils import DHAKA_TZ, now_dhaka

from .models import CT, Notice
from .services import is_ct_past, validate_attachment


class CTSerializer(serializers.ModelSerializer):
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all())
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    sections = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Section.objects.all(),
        many=True,
    )
    start_iso = serializers.SerializerMethodField()
    countdown_starts_iso = serializers.SerializerMethodField()
    effective_duration_minutes = serializers.SerializerMethodField()
    is_past = serializers.SerializerMethodField()
    day_name = serializers.SerializerMethodField()

    class Meta:
        model = CT
        fields = [
            "id",
            "course",
            "course_code",
            "course_title",
            "sections",
            "date",
            "day_name",
            "start_time",
            "duration_minutes",
            "effective_duration_minutes",
            "start_iso",
            "countdown_starts_iso",
            "room",
            "syllabus",
            "note",
            "status",
            "is_past",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_sections(self, value):
        if not value:
            raise serializers.ValidationError("Select at least one section.")
        return value

    def validate_duration_minutes(self, value):
        if value is not None and (value < 5 or value > 240):
            raise serializers.ValidationError("Duration must be between 5 and 240 minutes.")
        return value

    def get_effective_duration_minutes(self, obj) -> int:
        return obj.duration_minutes or settings.CT_DEFAULT_DURATION_MINUTES

    def get_start_iso(self, obj) -> str:
        return datetime.combine(obj.date, obj.start_time, tzinfo=DHAKA_TZ).isoformat()

    def get_countdown_starts_iso(self, obj) -> str:
        start_dt = datetime.combine(obj.date, obj.start_time, tzinfo=DHAKA_TZ)
        return (start_dt - timedelta(hours=24)).isoformat()

    def get_is_past(self, obj) -> bool:
        return is_ct_past(obj, now_dhaka())

    def get_day_name(self, obj) -> str:
        return obj.date.strftime("%A")


class NoticeSerializer(serializers.ModelSerializer):
    target_sections = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Section.objects.all(),
        many=True,
    )
    attachment = serializers.FileField(write_only=True, required=False, allow_null=True)
    remove_attachment = serializers.BooleanField(write_only=True, required=False, default=False)
    attachment_url = serializers.SerializerMethodField()
    last_notified_by_username = serializers.CharField(
        source="last_notified_by.username", read_only=True, default=None
    )
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = Notice
        fields = [
            "id",
            "title",
            "body",
            "target_sections",
            "pinned",
            "attachment",
            "remove_attachment",
            "attachment_url",
            "attachment_original_name",
            "attachment_content_type",
            "last_notified_at",
            "last_notified_by_username",
            "notify_in_progress",
            "created_by_username",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "attachment_url",
            "attachment_original_name",
            "attachment_content_type",
            "last_notified_at",
            "last_notified_by_username",
            "notify_in_progress",
            "created_by_username",
            "created_at",
            "updated_at",
        ]

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Notice title is required.")
        return cleaned

    def validate_target_sections(self, value):
        if not value:
            raise serializers.ValidationError("Select at least one target section.")
        return value

    def validate_attachment(self, value):
        if value is None:
            return None
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            orig_name, mime = validate_attachment(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        self._validated_attachment_meta = (orig_name, mime)
        return value

    def get_attachment_url(self, obj):
        if obj.attachment:
            return f"/api/v1/notices/{obj.id}/attachment/"
        return None

    def create(self, validated_data):
        validated_data.pop("remove_attachment", False)
        sections = validated_data.pop("target_sections", [])
        attachment_meta = getattr(self, "_validated_attachment_meta", None)
        if attachment_meta:
            validated_data["attachment_original_name"], validated_data["attachment_content_type"] = attachment_meta
        notice = Notice.objects.create(**validated_data)
        notice.target_sections.set(sections)
        return notice

    def update(self, instance, validated_data):
        remove_attachment = validated_data.pop("remove_attachment", False)
        sections = validated_data.pop("target_sections", None)
        new_attachment = validated_data.get("attachment")
        attachment_meta = getattr(self, "_validated_attachment_meta", None)

        if remove_attachment and instance.attachment:
            instance.attachment.delete(save=False)
            instance.attachment = None
            instance.attachment_original_name = ""
            instance.attachment_content_type = ""
            validated_data.pop("attachment", None)
        elif new_attachment and attachment_meta:
            if instance.attachment:
                instance.attachment.delete(save=False)
            instance.attachment_original_name, instance.attachment_content_type = attachment_meta

        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if sections is not None:
            instance.target_sections.set(sections)
        return instance
