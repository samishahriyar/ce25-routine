from rest_framework import serializers

from apps.academics.models import Course, Section

from .constants import audience_label, times_for_period_span
from .models import RoutineChange, RoutineSlot


class RoutineSlotSerializer(serializers.ModelSerializer):
    section = serializers.SlugRelatedField(slug_field="code", queryset=Section.objects.all())
    section_code = serializers.CharField(source="section.code", read_only=True)
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all(), allow_null=True, required=False)
    course_code = serializers.CharField(source="course.code", read_only=True, default="")
    course_title = serializers.CharField(source="course.title", read_only=True, default="")
    course_type = serializers.CharField(source="course.course_type", read_only=True, default="reserved")
    audience_label = serializers.SerializerMethodField()
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    span = serializers.IntegerField(required=False, min_value=1, max_value=9)

    class Meta:
        model = RoutineSlot
        fields = [
            "id",
            "section",
            "section_code",
            "weekday",
            "start_period",
            "span",
            "course",
            "course_code",
            "course_title",
            "course_type",
            "label",
            "audience",
            "audience_label",
            "room",
            "start_time",
            "end_time",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_audience_label(self, obj) -> str:
        return audience_label(obj.section.code, obj.audience)

    def validate(self, attrs):
        course = attrs.get("course", getattr(self.instance, "course", None))
        label = attrs.get("label", getattr(self.instance, "label", "")) or ""
        start_period = attrs.get("start_period", getattr(self.instance, "start_period", 1))
        span = attrs.get("span")
        if span is None:
            if self.instance is not None:
                span = self.instance.span
            else:
                span = 3 if (course and course.course_type == Course.TYPE_SESSIONAL) else 1
        if start_period + span - 1 > 9:
            raise serializers.ValidationError({"span": "Period span exceeds the 9th period (4:00-4:50)."})

        default_start, default_end = times_for_period_span(start_period, span)
        start_time = attrs.get("start_time") or getattr(self.instance, "start_time", None) or default_start
        end_time = attrs.get("end_time") or getattr(self.instance, "end_time", None) or default_end
        if end_time <= start_time:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        if not course and not label.strip():
            raise serializers.ValidationError("Select a course or enter a label for a reserved block.")

        attrs["span"] = span
        attrs["label"] = label.strip()
        attrs["room"] = (attrs.get("room", getattr(self.instance, "room", "")) or "").strip()
        attrs["start_time"] = start_time
        attrs["end_time"] = end_time
        return attrs


class RoutineChangeSerializer(serializers.ModelSerializer):
    section = serializers.SlugRelatedField(slug_field="code", queryset=Section.objects.all())
    section_code = serializers.CharField(source="section.code", read_only=True)
    course = serializers.PrimaryKeyRelatedField(queryset=Course.objects.all(), allow_null=True, required=False)
    course_code = serializers.CharField(source="course.code", read_only=True, default="")
    course_title = serializers.CharField(source="course.title", read_only=True, default="")
    cancelled_slot = serializers.PrimaryKeyRelatedField(queryset=RoutineSlot.objects.all(), allow_null=True, required=False)
    cancelled_slot_summary = serializers.SerializerMethodField()
    audience_label = serializers.SerializerMethodField()
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    start_period = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=9)
    span = serializers.IntegerField(required=False, min_value=1, max_value=9)

    class Meta:
        model = RoutineChange
        fields = [
            "id",
            "section",
            "section_code",
            "date",
            "kind",
            "cancelled_slot",
            "cancelled_slot_summary",
            "course",
            "course_code",
            "course_title",
            "label",
            "start_period",
            "span",
            "audience",
            "audience_label",
            "room",
            "start_time",
            "end_time",
            "note",
            "is_holiday_cancel",
            "linked_change",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at", "linked_change"]

    def get_audience_label(self, obj) -> str:
        return audience_label(obj.section.code, obj.audience)

    def get_cancelled_slot_summary(self, obj):
        slot = obj.cancelled_slot
        if not slot:
            return None
        return {
            "id": slot.id,
            "display_code": slot.course.code if slot.course else (slot.label or "Reserved"),
            "start_period": slot.start_period,
            "span": slot.span,
            "start_time": slot.start_time.strftime("%H:%M"),
            "end_time": slot.end_time.strftime("%H:%M"),
            "room": slot.room,
            "audience": slot.audience,
            "audience_label": audience_label(slot.section.code, slot.audience),
        }

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", RoutineChange.KIND_CANCEL))
        cancelled_slot = attrs.get("cancelled_slot", getattr(self.instance, "cancelled_slot", None))
        is_holiday = attrs.get("is_holiday_cancel", getattr(self.instance, "is_holiday_cancel", False))
        course = attrs.get("course", getattr(self.instance, "course", None))
        label = (attrs.get("label", getattr(self.instance, "label", "")) or "").strip()
        room = (attrs.get("room", getattr(self.instance, "room", "")) or "").strip()
        note = (attrs.get("note", getattr(self.instance, "note", "")) or "").strip()

        if kind == RoutineChange.KIND_CANCEL:
            if not is_holiday and not cancelled_slot:
                raise serializers.ValidationError("Select a regular class slot to cancel or mark as whole-day cancel.")
            if cancelled_slot and not is_holiday:
                attrs["course"] = cancelled_slot.course
                attrs["label"] = cancelled_slot.label
                attrs["start_period"] = cancelled_slot.start_period
                attrs["span"] = cancelled_slot.span
                attrs["audience"] = cancelled_slot.audience
                attrs["room"] = room or cancelled_slot.room
                attrs["start_time"] = cancelled_slot.start_time
                attrs["end_time"] = cancelled_slot.end_time
        else:
            start_period = attrs.get("start_period", getattr(self.instance, "start_period", None))
            if not start_period:
                raise serializers.ValidationError({"start_period": "Start period is required for an added class."})
            span = attrs.get("span")
            if span is None:
                span = 3 if (course and course.course_type == Course.TYPE_SESSIONAL) else 1
            if start_period + span - 1 > 9:
                raise serializers.ValidationError({"span": "Period span exceeds the 9th period (4:00-4:50)."})
            default_start, default_end = times_for_period_span(start_period, span)
            st = attrs.get("start_time") or getattr(self.instance, "start_time", None) or default_start
            et = attrs.get("end_time") or getattr(self.instance, "end_time", None) or default_end
            if et <= st:
                raise serializers.ValidationError({"end_time": "End time must be after start time."})
            if not course and not label:
                raise serializers.ValidationError("Select a course or enter a label for an added/reserved block.")
            attrs["span"] = span
            attrs["start_time"] = st
            attrs["end_time"] = et
            attrs["label"] = label
            attrs["room"] = room

        attrs["note"] = note
        return attrs
