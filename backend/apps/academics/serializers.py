from rest_framework import serializers

from .models import Course, Section, Subsection


class SubsectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subsection
        fields = ["id", "number", "label"]


class SectionSerializer(serializers.ModelSerializer):
    subsections = SubsectionSerializer(many=True, read_only=True)

    class Meta:
        model = Section
        fields = ["id", "code", "name", "order", "subsections"]


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = [
            "id",
            "code",
            "title",
            "course_type",
            "version",
            "created_at",
            "updated_at",
            "is_deleted",
        ]
        read_only_fields = ["created_at", "updated_at", "is_deleted"]

    def validate_code(self, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise serializers.ValidationError("Course code is required.")
        qs = Course.objects.filter(code__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An active course with this code already exists.")
        return cleaned

    def validate_title(self, value: str) -> str:
        return value.strip()
